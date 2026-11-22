"""Finite public case and shift exports, independent of the live authority store."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tarfile
import uuid
from xml.etree import ElementTree as ET
from config import pilot_genesis as g
from . import pilot_station_queue as queue, pilot_station_evidence as evidence
from .contracts import digest, require


def checked(project, ref):
    return g.checked_bytes(project,ref)


def assemble(project,db,identity,build,mode):
    files={}
    custody={}
    verified=set()
    visiting=set()
    def put(name,obj):
        data=obj if type(obj) is bytes else g.canonical(obj)
        require(name not in files,'station_export_duplicate_member')
        require(not any(marker in data for marker in (b'Bearer ',b'-----BEGIN PRIVATE KEY',b'"access_token"',b'"refresh_token"')),
                'station_export_private_material')
        files[name]=data
    def body(ref,kind):
        paths={
            'station-witness':r'review/pilot_sessions/[0-9a-f]{32}/child_evidence/preview_shift_witness_[0-9a-f]{64}\.json',
            'station-refusal':r'review/pilot_sessions/[0-9a-f]{32}/child_evidence/preview_station_refusal_[0-9a-f]{64}\.json',
            'public-role-response':r'review/direct_plan_passage/transport_observations/[0-9]+/public_output_[0-9a-f]{32}\.json',
            'public-transport-result':r'review/direct_plan_passage/transport_observations/[0-9]+/result_[0-9a-f]{32}\.json',
            'unknown-disposition':r'state/station_local_dispositions/[0-9a-f]{32}\.json',
            'drs-contribution':r'state/station_work_memory/work/[0-9a-f]{64}\.json',
        }
        require(type(ref)==dict and set(ref)=={'path','sha256','size_bytes'} and
            type(ref['path']) is str and re.fullmatch(paths[kind],ref['path']) and
            type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}',ref['sha256']) and
            type(ref['size_bytes']) is int and 0<ref['size_bytes'],'station_export_ref_shape')
        raw=checked(project,ref)
        member='bodies/'+ref['sha256']+'.json'
        previous=custody.setdefault(ref['path'],dict(ref=ref,kind=kind,member=member))
        require(previous==dict(ref=ref,kind=kind,member=member),'station_export_conflicting_custody')
        if member not in files:
            put(member,raw)
        return raw

    def witness(ref):
        raw=body(ref,'station-witness')
        key=ref['sha256']
        require(key not in visiting,'station_export_cyclic_custody')
        wrapper=json.loads(raw)
        require(wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and wrapper['type']=='builtins.dict','station_export_witness')
        proof=wrapper['body']
        if key in verified:
            return proof
        visiting.add(key)
        for role in proof['roles']:
            public=json.loads(body(role['public_response_ref'],'public-role-response'))
            tr=json.loads(body(role['transport_result_ref'],'public-transport-result'))
            require(public['reservation_id']==tr['reservation_id']==role['host_binding']['observation']['reservation_id'],
                    'station_export_role_custody')
        for node in proof['tree']['nodes'].values():
            memory=node.get('memory')
            if not memory:continue
            ident=memory['record_id']
            require(type(ident) is str and re.fullmatch('[0-9a-f]{64}',ident),'station_export_memory_identity')
            path='state/station_work_memory/work/'+ident+'.json'
            data=g.read(project,path)
            require(digest(data)==memory['record_sha256'],'station_export_memory_binding')
            record=json.loads(body(g.reference(path,data),'drs-contribution'))
            require(record['provenance']==memory['provenance'] and record['content']['return_id']==memory['prior_return'],
                    'station_export_retained_return')
            old=witness(record['provenance']['witness'])
            require(old['tree']['nodes'][record['provenance']['cell']]['return_id']==memory['prior_return'],'station_export_parent_consumption')
        visiting.remove(key);verified.add(key)
        return proof

    if identity:
        material=queue.get(db,identity)
        ids=[r[0] for r in db.execute('SELECT identity FROM requests WHERE shift=? AND window=? AND kind=? AND revision<=? ORDER BY revision',
            (material['shift'],material['window'],material['kind'],material['revision']))] if material['kind']=='AUTOMATIC' else [identity]
        for case in ids:
            req=queue.get(db,case)
            base='incidents/'+case+'/'
            put(base+'observations.json',req['raw'])
            from .exhibition_followup import card,portable
            for item in card(db,case):
                put(base+'measurement-'+item['question']['request']+'.json',portable(project,db,item))
            recovery=db.execute('SELECT r.window,r.revision,r.body,c.exact_bytes FROM station_recoveries r '
                'JOIN captures c USING(shift,scope,window,revision) WHERE r.request=?',(case,)).fetchone()
            if recovery:
                material=json.loads(recovery[2])
                require(digest(recovery[3])==material['observation_sha256'],'station_recovery_capture_changed')
                put(base+'observed-recovery.json',dict(request=case,window=recovery[0],revision=recovery[1],**material))
                put(base+'recovery-observations.json',recovery[3])
            join=db.execute('SELECT operation,task,decision,reason FROM claims WHERE identity=?',(case,)).fetchone()
            put(base+'incident.json',dict(id=case,shift=req['shift'],revision=req['revision'],window=req['window'],
                question=req['question'],changes=req['details'],admission=join))
            if not join:
                continue
            op,task_id,_,_=join
            tasks=json.loads(g.read(project,g.TASKS))['tasks']
            task=tasks.get(task_id,{})
            ledger=json.loads(g.read(project,g.LEDGER))
            attempts=[a for a in ledger['attempts'] if a['owner_operation_id']==op and a['round_binding']['task_id']==task_id]
            put(base+'attempts.json',[{k:a.get(k) for k in ('attempt_id','role','outcome','started_at','finished_at','telemetry')} for a in attempts])
            refusal=queue.refusal_view(db,project,case)
            if refusal:
                failed=json.loads(body(refusal['evidence_ref'],'station-refusal'))['body']
                require(failed['operation']==op and failed['task_id']==task_id and failed['request']==case and
                        failed['reason']==refusal['reason'] and failed['proposal']['attempt']==attempts[-1]['attempt_id']
                        and not task.get('results'), 'station_export_refused_case')
                if failed['status'] == 'STATION_DELIVERY_UNKNOWN':
                    from . import station_unknown
                    disposition = station_unknown.disposition(project, attempts[-1])
                    require(disposition and disposition == failed['disposition'], 'station_export_unknown_disposition')
                    body(disposition['receipt_ref'], 'unknown-disposition')
                put(base+'refusal.json',refusal)
                for role in [*failed['proposal']['accepted_roles'],failed['proposal']]:
                    transport=json.loads(body(role['transport_result_ref'],'public-transport-result'))
                    pub=role.get('public_response_ref')
                    require(pub == transport.get('public_output_ref'), 'station_export_refusal_public_join')
                    if pub is not None:
                        body(pub,'public-role-response')
                    else:
                        require(role is failed['proposal'] and transport['reservation_id']==role['attempt']
                                and transport['role']==role['role'] and transport['error_code']==role['reason']
                                and transport['outcome']==role['outcome'] in ('FAILED','UNKNOWN')
                                and transport['client_http_closed'] and transport['deadline_watchdog_finished']
                                and transport['dispatch_may_have_started'] and
                                transport['terminal_observed'] == (role['outcome']=='FAILED'),
                                'station_export_refusal_transport_only')
            for index,ref in enumerate(task.get('results',())):
                filename=ref['filename']
                require(Path(filename).name==filename,'station_export_result_path')
                require(re.fullmatch(r'[A-Za-z0-9_-]+[.]json',filename),'station_export_result_filename')
                raw=g.read(project,'workspace/owner_documents/output/'+filename)
                require(digest(raw)==ref['sha256'],'station_export_result_hash')
                outcome=json.loads(raw)
                require(outcome['result_id']==ref['result_id'] and outcome['task_id']==task_id,'station_export_result')
                path=base+'result-'+str(index)+'/'
                put(path+'answer.json',outcome)
                require(outcome['proof_ref']['path'].startswith('review/pilot_sessions/'+op.replace('-','')+'/child_evidence/'),'station_export_operation_custody')
                proof=witness(outcome['proof_ref'])
                require(proof['request']['identity']==case and proof['capture'].encode()==req['raw'],'station_export_join')
                put(path+'native-tree.json',proof['tree'])
                put(path+'local-decision.json',proof['final'])
                for role in proof['roles']:
                    name=role['host_binding']['role']
                    require(name in ('orchestrator','architect','critic'),'station_export_role')
                    put(path+name+'-input.json',role['host_binding']['request']['context'].encode())
                    put(path+name+'-references.json',dict(response=role['public_response_ref'],transport=role['transport_result_ref']))
                    transport=json.loads(checked(project,role['transport_result_ref']))
                    put(path+name+'-transport.json',{k:transport.get(k) for k in (
                        'reservation_id','role','outcome','response_id','terminal_observed','stream_body','usage')})
            put(base+'action-events.json',[dict(kind=k,tick=t,utc=u,body=json.loads(b)) for k,t,u,b in
                db.execute("SELECT kind,tick,utc,body FROM exhibition_events WHERE json_extract(body,'$.case')=? ORDER BY seq",(case,))])
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='training_attempts'").fetchone():
                rows=db.execute("SELECT a.id,a.intent,a.state,a.receipt,r.body FROM training_attempts a LEFT JOIN training_receiver r USING(id) "
                    "WHERE EXISTS (SELECT 1 FROM exhibition_events e WHERE e.kind='TRAINING_PROPOSED' AND json_extract(e.body,'$.case')=? "
                    "AND json_extract(e.body,'$.id')=a.id) ORDER BY a.rowid",(case,))
                items=[]
                for aid,intent,status,receipt,received in rows:
                    entry=dict(id=aid,intent=intent,status=status,native=None,receiver=None)
                    if receipt:
                        entry['native']=json.loads(receipt)
                    if received:
                        entry['receiver']=json.loads(received)
                        require(entry['receiver']['identity']==aid and entry['receiver']['case']==case and entry['receiver']['intent']==intent
                                and (entry['native'] is None or entry['native']['readback']==entry['receiver']),'station_export_receiver_case')
                    items.append(entry)
                put(base+'effect-receipts.json',items)
    else:
        plant=json.loads(db.execute('SELECT body FROM exhibition_plant WHERE slot=1').fetchone()[0])
        put('shift.json',{k:plant[k] for k in ('shift','tick','last_utc','speed','paused','controller','episodes')})
        put('incidents.json',[dict(seq=n,id=i,window=w,revision=r,kind=k) for n,i,w,r,k in db.execute(
            'SELECT sequence,identity,window,revision,kind FROM requests WHERE shift=? ORDER BY sequence',(plant['shift'],))])
        # Operational events are projected without instructor internals.
        put('events.json',[dict(sequence=n,kind=k,window=t,utc=u) for n,k,t,u in db.execute(
            'SELECT seq,kind,tick,utc FROM exhibition_events ORDER BY seq')])
        ledger=json.loads(g.read(project,g.LEDGER))
        put('attempts.json',[dict(id=a['attempt_id'],operation=a['owner_operation_id'],role=a['role'],outcome=a['outcome']) for a in ledger['attempts']])
    put('CUSTODY.json',custody)
    put('build.json',dict(build=build,mode=mode,equipment='LOCAL_SYNTHETIC_TRAINING'))
    return files


def archive(files,folder,case):
    stem='INCIDENT' if case else 'SHIFT'
    files=dict(files)
    from . import exhibition_replay
    root=Path(__file__).absolute().parents[1]
    source=g.read(root,'app/exhibition_replay.py')
    require(digest(source)==json.loads(g.read(root,'BUILD.json'))['pins']['app/exhibition_replay.py'],'station_export_verifier_code')
    files['VERIFY.py']=source
    files['START_HERE_EN.txt']=b'Open READ_INCIDENT.xml for the indexed observations, decisions and recorded outcomes.\n'
    index=ET.Element('incident' if case else 'shift',format='radik.exhibition.public.v01')
    for name,raw in sorted(files.items()):
        ET.SubElement(index,'artifact',path=name,sha256=hashlib.sha256(raw).hexdigest(),size_bytes=str(len(raw)))
    files['READ_INCIDENT.xml']=ET.tostring(index,encoding='utf-8',xml_declaration=True)
    files['MANIFEST.json']=g.canonical({k:dict(sha256=digest(v),size_bytes=len(v)) for k,v in sorted(files.items())})
    folder=Path(folder)
    require(folder.resolve(strict=True)==folder and folder.is_dir(),'station_export_destination')
    dest=folder/('RADIK_'+stem+'_'+uuid.uuid4().hex+'.tar.gz')
    partial=dest.with_suffix('.partial')
    with os.fdopen(os.open(partial,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as handle:
        with tarfile.open(mode='w:gz',fileobj=handle) as tar:
            for name,raw in files.items():
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600
                tar.addfile(info,io.BytesIO(raw))
        handle.flush();os.fsync(handle.fileno())
    with tarfile.open(partial,'r:gz') as tar:
        require(len(tar.getmembers())==len(files) and all(m.isfile() and tar.extractfile(m).read()==files[m.name] for m in tar),
                'station_export_readback')
    verified=exhibition_replay.relocated(partial, expected_sizes={name:len(raw) for name,raw in files.items()})
    # Exclusive publication of verified bytes. A failed readback leaves only a private partial.
    os.link(partial,dest,follow_symlinks=False)
    partial.unlink()
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(filename=dest.name,sha256=digest(dest.read_bytes()),members=len(files),verified=verified)

