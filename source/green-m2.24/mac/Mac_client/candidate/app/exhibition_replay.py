"""Read a public exhibition case after moving it to another machine (standard library only)."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
from tempfile import mkdtemp
from xml.etree import ElementTree as ET


def need(condition,reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def data_hash(obj):
    return sha(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())


def check_receiver(receipt,receiver,seal):
    """Join the live dispatcher seal to its exact historical Root and fulfillment evidence."""
    q=receiver['measurement_question']; decision=q['root_decision']; packet=q['authorized_packet']
    native=receipt['native']; root=receipt['root']; payload=native['payload']; result=root['result']
    ev=payload['execution_evidence'];inv=ev['invocation'];output=ev['result']
    need(seal==dict(case=q['case'],id=q['request'],receipt_sha256=data_hash(receipt),packet=packet,
         decision=decision,native_receipt=native['artifact_id']) and receipt['readback']==receiver and
         native['artifact_id']==payload['receipt_ref'] and native['artifact_type']=='EvidenceReceipt' and
         native['authority_class']=='EVIDENCE_ONLY' and native['lifecycle_state']=='RECEIPT_RECORDED'
         and native['parent_refs']==[decision] and result['decision']=='ACCEPT'
         and decision==payload['root_decision_id']==result['decision_id']
         and result['decision_input_id']==root['input']['decision_input_id']
         and root['input']['target_root_id']==result['target_root_id']==native['owner_root_id']==inv['owning_root_id']
         and inv['task_id']==q['task'] and inv['packet_id']==packet and
         inv['candidate_id']==result['selected_candidate_id']==payload['selected_candidate_id']
         and payload['permission_ref']=='permission:station_training:'+receiver['grant_digest']
         and payload['real_world_effects_count']==0 and payload['action_kind']=='mock_action:station_training'
         and inv['input_validation']['valid'] and output['output_validation']['valid']
         and output['invocation_id']==inv['invocation_id'] and output['outcome']=='SUCCEEDED'
         and output['output']==[dict(parameter_name='sha256',value_type='TEXT',value=data_hash(receiver))]
         and inv['inputs']==[dict(parameter_name=n,value_type=t,value=v) for n,t,v in (
             ('case_ref','REFERENCE',q['case']),('intent','TEXT','obtain_measurement'),
             ('result_ref','REFERENCE',q['result']),('window_hash','TEXT',q['window_sha256']))],
         'incident diagnostic native fulfillment')


def verify(folder):
    root=Path(folder).resolve(strict=True)
    manifest=json.loads((root/'MANIFEST.json').read_bytes())
    index=ET.parse(root/'READ_INCIDENT.xml').getroot()
    names={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    need(names==set(manifest)|{'MANIFEST.json'},'incident file set')
    def read(member):
        need(member in manifest and (root/member).resolve(strict=True)==root/member,'incident member')
        raw=(root/member).read_bytes();meta=manifest[member]
        need(len(raw)==meta['size_bytes'] and sha(raw)==meta['sha256'],'incident member digest')
        return raw
    for name in manifest:read(name)
    links={r.attrib['path']:dict(size_bytes=int(r.attrib['size_bytes']),sha256=r.attrib['sha256']) for r in index}
    need(len(index)==len(links) and links=={k:v for k,v in manifest.items() if k!='READ_INCIDENT.xml'},'incident navigation')
    custody=json.loads(read('CUSTODY.json'))
    reached=set()
    def open_ref(ref,kind):
        record=custody[ref['path']]
        need(record['kind']==kind and record['ref']==ref and record['member']=='bodies/'+ref['sha256']+'.json','incident typed custody')
        data=read(record['member'])
        need(len(data)==ref['size_bytes'] and sha(data)==ref['sha256'],'incident custody bytes')
        reached.add(ref['path'])
        return json.loads(data)
    seen=set()
    def verify_proof(ref,visiting):
        w=open_ref(ref,'station-witness')
        need(w['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY','incident witness classification')
        key=ref['sha256'];need(key not in visiting,'incident cycle');w=w['body']
        if key in seen:return w
        for role in w['roles']:
            pub=open_ref(role['public_response_ref'],'public-role-response')
            tr=open_ref(role['transport_result_ref'],'public-transport-result')
            bind=role['host_binding']
            need(tr['role']==bind['role'] and tr['terminal_observed'] and pub['reservation_id']==tr['reservation_id']==bind['observation']['reservation_id']
                 and sha(pub['text'].encode())==pub['text_sha256'] and sha(bind['request']['context'].encode())==pub['context_sha256'],'incident role use')
        for node in w['tree']['nodes'].values():
            mem=node.get('memory')
            if mem:
                name='state/station_work_memory/work/'+mem['record_id']+'.json'
                record=open_ref(custody[name]['ref'],'drs-contribution')
                need(custody[name]['ref']['sha256']==mem['record_sha256'] and record['provenance']==mem['provenance'],'incident DRS source')
                old=verify_proof(record['provenance']['witness'],visiting|{key})
                need(old['tree']['nodes'][record['provenance']['cell']]['return_id']==mem['prior_return'],'incident DRS consumption')
        seen.add(key)
        return w
    def measurement(pack):
        from decimal import Decimal
        row=pack['row'];q=row['question'];ret=row['returned'];end=row['followup']
        receiver=pack['receiver']
        check_receiver(pack['receipt'],receiver,pack['dispatcher_seal'])
        need(q['schema']=='radik.station.measurement_followup.v01' and receiver==pack['receipt']['readback']
             and receiver['measurement_question']==q and data_hash(receiver)==row['ack']['receiver_sha256']
             and q['request']==receiver['identity']==data_hash([q['case'],q['task'],q['window_sha256'],q['result'],'obtain_measurement'])
             and q['case']==receiver['case'] and q['result']==receiver['result'] and q['window_sha256']==receiver['source']
             and q['authorized_packet']==receiver['packet'] and q['root_decision']==receiver['decision']
             and row['ack']['tick']==receiver['precondition_window'],'incident diagnostic request')
        if ret:
            need(ret['case']==q['case'] and ret['request']==q['request'],'incident diagnostic return')
        if pack['sample'] is not None:
            raw=pack['sample'].encode()
            observed=json.loads(raw,parse_float=Decimal)
            latest=observed['rows'][-1];comp=ret['comparison']
            need(sha(raw)==ret['capture_sha256'] and observed['shift_id']==q['shift'] and
                 comp['sample_window']==ret['window']=='W'+str(latest['tick']) and latest['tick']>row['ack']['tick']
                 and latest['acquired_at']==comp['sample_utc'],'incident diagnostic acquisition')
            selected=[]
            for ch in ('flowOut','outletSpot'):
                value,=[v for v in latest['observations'] if v['channel']==ch]
                selected.append(dict({k:v for k,v in value.items() if k!='value'},milli=int(1000*value['value'])))
            need(comp['readings']==selected and comp['requested_target']==q['target'] and comp['returned_target']==dict(
                 asset='P1',point='outlet',quantity='mass_flow',channel='outletSpot',unit='kg/s'),'incident diagnostic basis')
            delta=None
            if q['target']!=comp['returned_target']: outcome='WRONG_QUANTITY'
            elif not all(v['quality']=='current' and v['sequence']==latest['tick'] and v['acquired_at']==latest['acquired_at']
                         for v in selected): outcome='UNAVAILABLE'
            elif selected[0]['origin']==selected[1]['origin']: outcome='SHARED_ORIGIN'
            else:
                delta=selected[1]['milli']-selected[0]['milli']
                outcome='DIFFERS' if delta else 'AGREES'
            need(comp['disposition']==outcome and comp['delta_milli_kg_s']==delta,'incident diagnostic comparison')
        else:
            need(ret is None or ret.get('disposition')=='DECLINED','incident diagnostic missing sample')
        if end:
            need(ret and end['returned_sha256']==data_hash(ret) and end['disposition'] in (
                 'ORIGINAL_NOT_ACCEPTED',ret.get('comparison',ret)['disposition']),'incident diagnostic disposition')
        if pack['record']:
            raw=pack['record'].encode();record=json.loads(raw);ref=end['record'];comp=ret['comparison']
            need(record['content']==dict(target=q['target'],window=ret['window'],disposition=end['disposition'],
                 delta_milli_kg_s=comp['delta_milli_kg_s']) and end['disposition'] in ('AGREES','DIFFERS')
                 and record['record_id']==data_hash([q['schema'],q['request']]) and record['type']==q['schema']
                 and ref==dict(path='state/station_diagnostic_memory/work/'+record['record_id']+'.json',sha256=sha(raw),size_bytes=len(raw))
                 and record['provenance']==dict(case=q['case'],shift=q['shift'],task=q['task'],request=q['request'],
                 answer=end['original_answer'],receiver_sha256=data_hash(receiver),returned_sha256=data_hash(ret)),
                 'incident diagnostic historical evidence')
        else:
            need(not end or end['record'] is None and end['disposition'] not in ('AGREES','DIFFERS'),'incident diagnostic missing record')
        return q

    for name in manifest:
        if re.fullmatch(r'incidents/[0-9a-f]{64}/measurement-[0-9a-f]{64}.json',name):
            pair=json.loads(read(name));pack=pair['current'];q=measurement(pack);row=pack['row']
            base='/'.join(name.split('/')[:2])+'/'
            need(base=='incidents/'+q['case']+'/' and name==base+'measurement-'+q['request']+'.json' and
                 sha(read(base+'observations.json'))==q['window_sha256'],'incident diagnostic original window')
            end=row['followup'] or {}
            if end.get('original_answer'):
                answers=[read(n) for n in manifest if n.startswith(base+'result-') and n.endswith('/answer.json')]
                need(any(json.loads(raw)['result_id']==q['result'] and sha(raw)==end['original_answer']['sha256']
                         for raw in answers),'incident diagnostic accepted answer')
            prior=pair['previous'];cite=end.get('citation')
            need(bool(cite)==bool(prior),'incident diagnostic citation missing')
            if prior:
                old=measurement(prior);last=prior['row']['followup'];content=json.loads(prior['record'])['content']
                need(cite==dict(case=old['case'],request=old['request'],result=old['result'],record=last['record'],
                     historical_only=True,**content) and old['case']!=q['case'] and old['shift']==q['shift']
                     and old['target']==q['target'] and int(content['window'][1:])<int(row['returned']['window'][1:]),
                     'incident diagnostic citation')
        elif re.fullmatch(r'incidents/[0-9a-f]{64}/refusal.json',name):
            card = json.loads(read(name))
            wrapper = open_ref(card['evidence_ref'],'station-refusal')
            need(wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY','incident refusal classification')
            case = wrapper['body']
            attempt = case['proposal']
            need(case['request']==name.split('/')[1] and case['reason']==card['reason']
                 and attempt['attempt']==card['attempt'] and attempt['role']==card['role'], 'incident refusal case')
            if case['status'] == 'STATION_DELIVERY_UNKNOWN':
                receipt = open_ref(case['disposition']['receipt_ref'], 'unknown-disposition')
                need(receipt['request']==case['request'] and receipt['task_id']==case['task_id']
                     and receipt['attempt_id']==attempt['attempt'] and receipt['role']==attempt['role']
                     and receipt['transport']==attempt['transport_result_ref'] and receipt['remote_outcome']=='UNKNOWN'
                     and receipt['charged'] is True and receipt['automatic_retry'] is False
                     and receipt['kind']==receipt['consent']==case['disposition']['kind']=='SHIFT_CONTINUE_INDEPENDENT_CASES',
                     'incident unknown disposition')
            for role in [*attempt['accepted_roles'], attempt]:
                tr = open_ref(role['transport_result_ref'],'public-transport-result')
                pub_ref = role.get('public_response_ref')
                need(pub_ref == tr.get('public_output_ref'), 'incident refusal public reference')
                if pub_ref is None:
                    need(role is attempt and tr['reservation_id']==role['attempt'] and tr['role']==role['role']
                         and tr['error_code']==role['reason'] and tr['outcome']==role['outcome'] in ('FAILED','UNKNOWN')
                         and tr['client_http_closed'] and tr['deadline_watchdog_finished']
                         and tr['dispatch_may_have_started'] and tr['terminal_observed']==(role['outcome']=='FAILED'),
                         'incident terminal transport receipt')
                else:
                    pub = open_ref(pub_ref,'public-role-response')
                    need(pub['reservation_id']==tr['reservation_id'] and sha(pub['text'].encode())==pub['text_sha256'],
                         'incident refusal receipt')
        elif re.fullmatch(r'incidents/[0-9a-f]{64}/result-[0-9]+/answer.json',name):
            result=json.loads(read(name));w=verify_proof(result['proof_ref'],set())
            base=name.split('/result-')[0]+'/'
            need(w['request']['identity']==base.split('/')[1] and w['capture'].encode()==read(base+'observations.json')
                 and w['task_id']==result['task_id'] and w['tree']['return_id']==w['final_material']['root_return'],'incident consumed result')
    need(reached==set(custody),'incident unreferenced custody')
    return dict(files=len(names),witnesses=len(seen),custody=len(reached))


def relocated(archive, *, expected_sizes=None):
    root=Path(mkdtemp(prefix='radik-incident-')).resolve(strict=True)
    written=[]
    directories={root}
    try:
        with tarfile.open(archive,'r:gz') as tar:
            for item in tar:
                p=Path(item.name)
                expected = (item.size <= 32*1024*1024 if expected_sizes is None
                            else expected_sizes.get(item.name) == item.size)
                need(item.isfile() and not p.is_absolute() and '..' not in p.parts and expected,'incident portable member')
                dest=root/p;dest.parent.mkdir(parents=True,exist_ok=True)
                for parent in dest.parents:
                    if not parent.is_relative_to(root):break
                    directories.add(parent)
                with dest.open('xb') as output:
                    written.append(dest)
                    import shutil
                    with tar.extractfile(item) as source:
                        shutil.copyfileobj(source,output)
        return verify(root)
    finally:
        for path in reversed(written):
            need(path.parent.resolve(strict=True)==path.parent and path.is_relative_to(root),'incident cleanup ownership')
            path.unlink()
        for directory in sorted(directories,key=lambda p:len(p.parts),reverse=True):
            need(directory.resolve(strict=True)==directory and directory.is_relative_to(root),'incident cleanup directory')
            directory.rmdir()


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent),sort_keys=True))

