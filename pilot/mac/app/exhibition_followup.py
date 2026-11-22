"""Append-only diagnostic evidence for the local synthetic station."""
import json
import time
from config import pilot_genesis as g
from . import exhibition_domain as domain, pilot_station_queue as queue
from .contracts import digest, require
from .pilot_station_evidence import capture_material

FLOW = dict(asset='P1', point='outlet', quantity='mass_flow', channel='outletSpot', unit='kg/s')
PRESSURE = dict(asset='P1', point='endpoint', quantity='pressure', channel='endPressure', unit='bar')
FORMAT = 'radik.station.measurement_followup.v01'


def tables(db):
    db.execute('''CREATE TABLE IF NOT EXISTS diagnostic_requests(
        id TEXT PRIMARY KEY, case_id TEXT NOT NULL, shift TEXT NOT NULL, task TEXT NOT NULL,
        question TEXT NOT NULL, ack_tick INTEGER NOT NULL, returned TEXT, settled TEXT)''')
    db.execute('CREATE INDEX IF NOT EXISTS diagnostic_by_case ON diagnostic_requests(case_id)')
    db.execute('CREATE INDEX IF NOT EXISTS diagnostic_pending ON diagnostic_requests(shift, ack_tick) WHERE returned IS NULL')


def target(window):
    latest = window['rows'][-1]
    endpoint = next(v for v in latest['observations'] if v['channel']=='endPressure')
    if not queue.current_reading(endpoint, latest):
        return dict(PRESSURE)
    return dict(FLOW)


def enroll(db, job, state, receipt):
    """Run inside the native receiver transaction, with its exact authorized case/result."""
    tables(db)
    case = queue.get(db, job['case'])
    frozen = json.loads(case['raw'])
    requested = target(frozen)
    question = dict(schema=FORMAT, request=job['id'], case=job['case'], task=job['task'],
        result=job['result'], shift=state['shift'], original_window=case['window'], window_sha256=job['window'],
        target=requested, authorized_packet=job['packet'], root_decision=job['decision'],
        provenance='synthetic_training_bench')
    receipt['measurement_question'] = question
    db.execute('INSERT INTO diagnostic_requests(id,case_id,shift,task,question,ack_tick) VALUES(?,?,?,?,?,?)',
        (job['id'],job['case'],state['shift'],job['task'],queue.canonical(question),state['tick']))


def compare(question, window):
    latest = window['rows'][-1]
    readings = domain.basis(window,'outlet_measurement')
    result = dict(returned_target=dict(FLOW), requested_target=question['target'], readings=readings,
        sample_window='W'+str(latest['tick']), sample_utc=latest['acquired_at'], delta_milli_kg_s=None,
        scope='Two synthetic outlet instruments in this sample. Cause and recovery require separate evidence.')
    if question['target'] != FLOW:
        return dict(result, disposition='WRONG_QUANTITY', conclusion='Endpoint pressure remains open.')
    if not all(queue.current_reading(v,latest) and v['acquired_at']==latest['acquired_at'] for v in readings):
        return dict(result, disposition='UNAVAILABLE', conclusion='A fresh pair of outlet readings is unavailable.')
    if readings[0]['origin']==readings[1]['origin']:
        return dict(result, disposition='SHARED_ORIGIN', conclusion='Independent corroboration is unavailable.')
    checked = domain.measure('outlet_measurement',readings)
    require(checked['status']=='INDEPENDENT_OUTLET_COMPARISON' and all(r['unit']=='kg/s' for r in readings),
            'station_measurement_domain')
    delta = checked['value_milli']
    return dict(result, disposition='AGREES' if delta==0 else 'DIFFERS', delta_milli_kg_s=delta,
        conclusion='The independent outlet readings agree at recorded precision.' if delta==0
                   else 'The independent outlet readings disagree at recorded precision.')


def collect(db, observed, raw):
    from .exhibition_service import event
    for identity,case,encoded in db.execute('SELECT id,case_id,question FROM diagnostic_requests '
            'WHERE shift=? AND returned IS NULL AND ack_tick<? ORDER BY rowid',(observed.shift,observed.ordinal)).fetchall():
        question=json.loads(encoded)
        comparison=compare(question,capture_material([dict(raw=raw,sha256=observed.capture_sha256)]))
        body=dict(request=identity,case=case,window=observed.window,revision=observed.revision,
                  capture_sha256=observed.capture_sha256,recorded_at=time.time(),comparison=comparison)
        db.execute('UPDATE diagnostic_requests SET returned=? WHERE id=? AND returned IS NULL',(queue.canonical(body),identity))
        event(db,'ADDITIONAL_OUTLET_MEASUREMENT',observed.ordinal,body)


def decline(db, case, identity, tick):
    from .exhibition_service import event
    row=db.execute('SELECT returned FROM diagnostic_requests WHERE id=? AND case_id=?',(identity,case)).fetchone()
    require(row is not None,'station_measurement_request_missing')
    if row[0]:
        require(json.loads(row[0]).get('disposition')=='DECLINED','station_measurement_already_returned')
        return
    body=dict(case=case,request=identity,disposition='DECLINED',recorded_at=time.time(),tick=tick)
    db.execute('UPDATE diagnostic_requests SET returned=? WHERE id=?',(queue.canonical(body),identity))
    event(db,'MEASUREMENT_DECLINED',tick,body)


def card(db, case):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='diagnostic_requests'").fetchone():
        return []
    if not db.execute('SELECT 1 FROM diagnostic_requests WHERE case_id=? LIMIT 1',(case,)).fetchone():
        return []
    rows=db.execute('SELECT d.id,d.question,d.ack_tick,r.delivered,r.body,d.returned,d.settled '
                    'FROM diagnostic_requests d JOIN training_receiver r USING(id) WHERE d.case_id=? ORDER BY d.rowid',(case,))
    return [dict(question=json.loads(q),ack=dict(id=i,tick=t,recorded_at=utc,receiver_sha256=digest(json.loads(body))),
                 returned=json.loads(ret) if ret else None, followup=json.loads(final) if final else None)
            for i,q,t,utc,body,ret,final in rows]


def checked_receiver(db,q,receipt,receiver):
    from .exhibition_replay import check_receiver
    seal,=[json.loads(row[0]) for row in db.execute("SELECT body FROM exhibition_events WHERE "
        "kind='TRAINING_MEASUREMENT_PROOF' AND json_extract(body,'$.id')=?",(q['request'],))]
    check_receiver(receipt,receiver,seal)
    return seal


def verify_links(project,db,item):
    """Read original task output and typed receiver receipt; verify exact acquisition and calculation."""
    q=item['question']; rid=q['request']
    frozen=queue.get(db,q['case'])
    require(frozen['shift']==q['shift'] and frozen['window']==q['original_window'] and
            digest(frozen['raw'])==q['window_sha256'] and target(json.loads(frozen['raw']))==q['target'],
            'station_measurement_question_join')
    require(rid==digest([q['case'],q['task'],q['window_sha256'],q['result'],'obtain_measurement']),
            'station_measurement_request_identity')
    attempt=db.execute('SELECT a.state,a.receipt,r.body FROM training_attempts a JOIN training_receiver r USING(id) '
                       'WHERE a.id=? AND a.intent=?',(rid,'obtain_measurement')).fetchone()
    require(attempt and attempt[0]=='EXECUTED_READ_BACK','station_measurement_receiver')
    receipt=json.loads(attempt[1]); receiver=json.loads(attempt[2])
    checked_receiver(db,q,receipt,receiver)
    require(receipt['readback']==receiver and receiver['measurement_question']==q and receiver['identity']==rid
        and receiver['result']==q['result'] and receiver['case']==q['case'] and receiver['source']==q['window_sha256']
        and receiver['packet']==q['authorized_packet'] and receiver['decision']==q['root_decision']
        and item['ack']['receiver_sha256']==digest(receiver),'station_measurement_ack_join')
    ret=item['returned']
    require(ret and ret['request']==rid and ret['case']==q['case'],'station_measurement_return_join')
    if 'comparison' in ret:
        capture=db.execute('SELECT exact_bytes FROM captures WHERE shift=? AND scope=? AND window=? AND revision=?',
            (q['shift'],queue.SCOPE,ret['window'],ret['revision'])).fetchone()
        require(capture and digest(capture[0])==ret['capture_sha256'],'station_measurement_capture_changed')
        window=capture_material([dict(raw=capture[0],sha256=ret['capture_sha256'])]); sample=window['rows'][-1]
        require(sample['tick']>item['ack']['tick'] and ret['window']=='W'+str(sample['tick']) and
            window['shift_id']==q['shift'] and compare(q,window)==ret['comparison'],'station_measurement_comparison_changed')
    else:
        require(ret['disposition']=='DECLINED','station_measurement_disposition')
    task=json.loads(g.read(project,g.TASKS))['tasks'][q['task']]
    require(task is not None,'station_measurement_task')
    if task['status']!='COMPLETED':
        return None
    ref,=[r for r in task['results'] if r['result_id']==q['result']]
    require('/' not in ref['filename'],'station_measurement_result_path')
    path='workspace/owner_documents/output/'+ref['filename']
    raw=g.read(project,path)
    require(digest(raw)==ref['sha256'],'station_measurement_result_changed')
    answer=json.loads(raw)
    from .pilot_station_evidence import read_witness
    proof=read_witness(answer['proof_ref'],lambda name:g.read(project,name))
    require(answer['result_id']==q['result'] and answer['task_id']==q['task'] and
        proof['request']['identity']==q['case'] and proof['capture'].encode()==frozen['raw'],
        'station_measurement_original_answer')
    return g.reference(path,raw)


def record_body(item, original):
    q=item['question']; ret=item['returned']; comp=ret['comparison']
    return dict(record_id=digest([FORMAT,q['request']]),layer='work',type=FORMAT,domain='RADIK_SYNTHETIC_STATION',
        status='CHECKED_HISTORICAL_DATA',content=dict(target=q['target'],window=comp['sample_window'],
        disposition=comp['disposition'],delta_milli_kg_s=comp['delta_milli_kg_s']),
        provenance=dict(case=q['case'],shift=q['shift'],task=q['task'],request=q['request'],answer=original,
            receiver_sha256=item['ack']['receiver_sha256'],returned_sha256=digest(ret)),time_envelope=dict(sample_utc=comp['sample_utc']))


def publish(project,db):
    """Idempotent LocalDRS publication, reconciled with the durable SQLite disposition."""
    from . import station_shift_memory as memory
    from .exhibition_service import event,read_state
    with queue.transaction(db):
        for identity,case,encoded in db.execute('SELECT id,case_id,returned FROM diagnostic_requests '
                'WHERE returned IS NOT NULL AND settled IS NULL ORDER BY rowid').fetchall():
            item,=[r for r in card(db,case) if r['question']['request']==identity]
            original=verify_links(project,db,item)
            if original is None:
                status=json.loads(g.read(project,g.TASKS))['tasks'][item['question']['task']]['status']
                if status.startswith('FAILED'):
                    final=dict(disposition='ORIGINAL_NOT_ACCEPTED',original_answer=None,record=None,citation=None,
                               returned_sha256=digest(item['returned']),recorded_at=time.time())
                    db.execute('UPDATE diagnostic_requests SET settled=? WHERE id=?',(queue.canonical(final),identity))
                    event(db,'DIAGNOSTIC_FOLLOWUP',read_state(db)['tick'],dict(case=case,id=identity,**final))
                continue
            q=item['question']; ret=json.loads(encoded)
            outcome=ret.get('comparison',ret)['disposition']
            prior=None; record_ref=None
            if outcome in ('AGREES','DIFFERS'):
                prior=historical(project,db,q['shift'],q['target'],case,ret['comparison']['sample_utc'],ret['window'])
                record_ref=memory.write_diagnostic(project,record_body(item,original))
            final=dict(original_answer=original,disposition=outcome,citation=prior,record=record_ref,
                       returned_sha256=digest(ret),recorded_at=time.time())
            db.execute('UPDATE diagnostic_requests SET settled=? WHERE id=?',(queue.canonical(final),identity))
            event(db,'DIAGNOSTIC_FOLLOWUP',read_state(db)['tick'],dict(case=case,id=identity,**final))


def historical(project,db,shift,target_spec,case,sample_utc,window):
    """A citation carries no present reading or permission. Only strictly earlier samples qualify."""
    from .station_shift_memory import read_diagnostic
    row=db.execute("SELECT case_id,id FROM diagnostic_requests WHERE shift=? AND case_id!=? "
        "AND json_extract(question,'$.target.asset')=? AND json_extract(question,'$.target.channel')=? "
        "AND json_extract(settled,'$.disposition') IN ('AGREES','DIFFERS') "
        "AND CAST(substr(json_extract(returned,'$.window'),2) AS INTEGER)<? "
        "AND json_extract(returned,'$.comparison.sample_utc')<=? ORDER BY CAST(substr(json_extract(returned,'$.window'),2) "
        "AS INTEGER) DESC,rowid DESC LIMIT 1",(shift,case,target_spec['asset'],target_spec['channel'],int(window[1:]),sample_utc)).fetchone()
    if row is None:
        return None
    old,=[v for v in card(db,row[0]) if v['question']['request']==row[1]]
    original=verify_links(project,db,old)
    require(original and old['question']['target']==target_spec and old['followup']['original_answer']==original
        and old['followup']['returned_sha256']==digest(old['returned']),'station_measurement_history_origin')
    record=read_diagnostic(project,old['followup']['record'],record_body(old,original))
    return dict(case=row[0],request=row[1],result=old['question']['result'],record=old['followup']['record'],
                historical_only=True,**record['content'])


def publish_ready(project,db,build=None):
    if not db.execute('SELECT 1 FROM diagnostic_requests WHERE returned IS NOT NULL AND settled IS NULL LIMIT 1').fetchone():
        return
    from config import pilot_layout
    if pilot_layout.current(project) is not None:
        publish(project,db)
    else:
        from config.native_profile_loader import ensure_pilot_data_native
        with pilot_layout.entered(build,project):
            ensure_pilot_data_native(project)
            publish(project,db)


def portable(project,db,item):
    """Attach exact public data and one verified historical citation, without opening earlier citation chains."""
    def pack(row):
        q=row['question'];ret=row['returned'];final=row['followup']
        native,receiver=db.execute('SELECT a.receipt,r.body FROM training_attempts a JOIN training_receiver r USING(id) '
                                   'WHERE a.id=?',(q['request'],)).fetchone()
        body=dict(row=row,receipt=json.loads(native),receiver=json.loads(receiver),sample=None,record=None)
        body['dispatcher_seal']=checked_receiver(db,q,body['receipt'],body['receiver'])
        if ret is None:
            require(final is None,'station_measurement_premature_settlement')
            return body
        original=verify_links(project,db,row)
        if 'comparison' in ret:
            raw,=db.execute('SELECT exact_bytes FROM captures WHERE shift=? AND scope=? AND window=? AND revision=?',
                         (q['shift'],queue.SCOPE,ret['window'],ret['revision'])).fetchone()
            body['sample']=raw.decode()
        if final:
            require(final['original_answer']==original and final['returned_sha256']==digest(ret),'station_measurement_export_original')
            if final['record']:
                expected=record_body(row,original)
                path='state/station_diagnostic_memory/work/'+expected['record_id']+'.json'
                require(final['record']['path']==path,'station_measurement_export_locator')
                record=g.checked_bytes(project,final['record'])
                require(json.loads(record)==expected,'station_measurement_export_record')
                body['record']=record.decode()
        return body
    current=pack(item)
    previous=None
    citation=(item['followup'] or {}).get('citation')
    if citation:
        old,=[r for r in card(db,citation['case']) if r['question']['request']==citation['request']]
        previous=pack(old)
        record=json.loads(previous['record'])
        q=item['question']
        expected=dict(case=old['question']['case'],request=old['question']['request'],result=old['question']['result'],
                      record=old['followup']['record'],historical_only=True,**record['content'])
        require(citation==expected and old['question']['shift']==q['shift'] and old['question']['target']==q['target']
                and old['question']['case']!=q['case'] and int(citation['window'][1:])<int(item['returned']['window'][1:]),
                'station_measurement_export_history')
    return dict(schema=FORMAT,current=current,previous=previous)
