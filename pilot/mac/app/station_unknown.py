"""Versioned, local-only disposition of a charged exhibition request with unknown remote outcome."""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

from config import pilot_genesis as g
from . import pilot_station_queue as queue

BASE = 'review/direct_plan_passage/transport_observations'
RELEASES = 'state/station_local_dispositions'
VERSION = 'radik.station.local_disposition.v01'
CLOSED = 'OWNER_ACKNOWLEDGED_CLOSED_CASE'
SHIFT = 'SHIFT_CONTINUE_INDEPENDENT_CASES'


def _suffix(row):
    attempt = row['attempt_id']
    g.require(re.fullmatch(r'radik-call:[a-f0-9]{32}', attempt), 'station_unknown_attempt_id')
    return attempt.split(':')[1]+'.json'


def _path(row):
    return RELEASES+'/'+_suffix(row)


def _approval(row):
    return 'KEEP REMOTE OUTCOME UNKNOWN '+row['attempt_id']


def _material(project, row, ref=None):
    """Join the exact local stream termination, disabled tools and role/round reservation."""
    g.require(row['outcome']=='UNKNOWN' and row['usage']=='UNKNOWN'
              and row['round_binding']['normal_round_scope']['mode']=='STATION_SHIFT_INVESTIGATION_V02',
              'station_unknown_round')
    suffix='result_'+_suffix(row)
    if ref is None:
        found=[p for p in (Path(project)/BASE).glob('*/'+suffix)]
        g.require(len(found)==1, 'station_unknown_result_count')
        name=str(found[0].relative_to(project))
        ref=g.reference(name,g.read(project,name))
    g.require(re.fullmatch(re.escape(BASE)+r'/[0-9]+/'+re.escape(suffix),ref['path']),
              'station_unknown_result_path')
    t=g.checked_json(project,ref)
    op=g.checked_json(project,row['round_binding']['normal_round_scope']['operation_ref'])
    telemetry=row['telemetry']
    g.require(t['schema']=='radik.direct_plan_role_observation.v01'
              and t['reservation_id']==row['attempt_id'] and t['role']==row['role']
              and op['owner_operation_id']==row['owner_operation_id']
              and t['source_identity_sha256']==op['source_identity_sha256']
              and t['context_sha256']==row['context_sha256']
              and t['response_id']==telemetry['response_id']
              and t['transport_version']==telemetry['transport_version']
              and t['catalog_receipt_sha256']==telemetry['catalog_receipt_sha256']
              and t['wire']['body_sha256']==telemetry['wire_body_sha256']
              and t['wire']['tools_count']==0 and t['wire']['tool_choice']=='none'
              and t['wire']['store'] is False and t['http_retries']==0
              and t['outcome']==t['usage']=='UNKNOWN'
              and t['terminal_observed'] is telemetry['terminal_observed'] is False
              and t['dispatch_may_have_started'] is telemetry['dispatch_may_have_started'] is True
              and t['client_http_closed'] is t['deadline_watchdog_finished'] is True
              and t['completed_output']['role_product_accepted'] is False
              and t.get('proposal_observation') is None,
              'station_unknown_transport_proof')
    return ref


def _closed(project, row):
    scope=row['round_binding']['normal_round_scope']
    op=row['owner_operation_id']
    rc_name='review/pilot_sessions/'+op.replace('-','')+'/receipt.json'
    raw=g.read(project,rc_name)
    rc=json.loads(raw)
    closed=g.checked_json(project,rc['normal_close_ref'])
    g.require(rc['operation_ref']==scope['operation_ref']==closed['operation_ref']
              and rc['normal_close_ref']['path']==scope['operation_ref']['path']+'.closed'
              and rc['owner_operation_id']==op and closed['active_attempt_id']==row['attempt_id']
              and rc['normal_disposition']==closed['disposition']=='FAILED_OR_UNKNOWN'
              and rc['normal_close_verified'] is rc['children_reaped'] is rc['process_group_closed']
              is rc['lock_released'] is True and rc['operation_pointer_present'] is False,
              'station_unknown_closed_proof')
    return g.reference(rc_name,raw)


def _claim(db,row):
    claimed=db.execute("""SELECT r.identity,r.window,c.operation,c.decision,s.body,s.stopped
                    FROM claims c JOIN requests r USING(identity)
                    JOIN shift_deliveries d USING(identity) JOIN shift_consents s ON s.id=d.grant_id
                    WHERE c.task=?""",(row['round_binding']['task_id'],)).fetchall()
    g.require(len(claimed)==1, 'station_unknown_claim')
    identity,window,operation,admitted,raw,stopped=claimed[0]
    grant=json.loads(raw)
    g.require(admitted=='ADMITTED' and operation==grant['operation']==row['owner_operation_id']
              and grant['operation_ref']==row['round_binding']['normal_round_scope']['operation_ref'],
              'station_unknown_claim_join')
    return identity,window,grant,stopped


def _read_claim(project,row):
    path=Path(project)/queue.DB
    g.require(path.resolve(strict=True)==path, 'station_unknown_queue_path')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        return _claim(db,row)


def _summary(row,window):
    return dict(attempt_id=row['attempt_id'],task_id=row['round_binding']['task_id'],
                role=row['role'],window=window)


def find_closed(project, ledger, tasks):
    active=ledger['active_attempt_id']
    if active is None or not ledger['attempts'] or (Path(project)/'state/normal_session_active.json').exists():
        return None
    row=ledger['attempts'][-1]
    if (row['attempt_id']!=active or row['outcome']!='UNKNOWN'
            or row['round_binding']['normal_round_scope']['mode']!='STATION_SHIFT_INVESTIGATION_V02'
            or tasks['active_task_id'] is not None):
        return None
    task=tasks['tasks'][row['round_binding']['task_id']]
    g.require(task['status']=='FAILED' and not task['results'], 'station_unknown_task_closed')
    _material(project,row)
    _closed(project,row)
    _,window,_,_=_read_claim(project,row)
    return dict(_summary(row,window),approval=_approval(row))


def pending(project):
    from . import pilot_state
    if (Path(project)/pilot_state.ACTIVE).exists():
        return None
    ledger=json.loads(g.read(project,g.LEDGER))
    if ledger['active_attempt_id'] is None or not ledger['attempts'] or ledger['attempts'][-1]['outcome']!='UNKNOWN':
        return None
    row=ledger['attempts'][-1]
    receipt=Path(project)/'review/pilot_sessions'/row['owner_operation_id'].replace('-','')/'receipt.json'
    if not receipt.is_file():
        return None
    _,ledger,tasks=pilot_state.snapshot(project)
    return find_closed(project,ledger,tasks)


def _receipt(row, identity, window, grant, kind, result_ref, parent_ref):
    from .station_shift_grant import binding
    return dict(_summary(row,window), schema=VERSION,kind=kind,attempt_sha256=g.digest(g.canonical(row)),
                request=identity,grant=binding(grant),transport=result_ref,parent_close=parent_ref,
                consent=_approval(row) if kind==CLOSED else SHIFT,remote_outcome='UNKNOWN',
                charged=True,automatic_retry=False)


def disposition(project,row):
    """Rejoin the immutable case proof for structural validation and public projection."""
    name=_path(row)
    try:raw=g.read(project,name)
    except FileNotFoundError:return None
    proof=json.loads(raw)
    kind=proof['kind']
    identity,window,grant,_=_read_claim(project,row)
    g.require(kind in (SHIFT,CLOSED) and (kind!=SHIFT or
              grant.get('version')=='radik.station.exhibition_shift.v02' and grant.get('continue_after_unknown') is True),
              'station_unknown_consent')
    expected=_receipt(row,identity,window,grant,kind,_material(project,row,proof['transport']),
                      _closed(project,row) if kind==CLOSED else None)
    g.require(raw==g.canonical(expected),'station_unknown_receipt_join')
    return dict(_summary(row,window),kind=kind,receipt_ref=g.reference(name,raw))


def acknowledged(project,ledger):
    """A staged receipt cannot release an occupied slot until the ledger commit."""
    ids=set()
    for row in ledger['attempts']:
        if row['outcome']=='UNKNOWN' and row['attempt_id']!=ledger['active_attempt_id']:
            g.require(disposition(project,row) is not None,'station_unknown_release_missing')
            ids.add(row['attempt_id'])
    return ids


def _publish(project, name, proof):
    # The ledger lock serializes every publisher. Rename only complete durable
    # evidence; an interrupted temporary write cannot occupy the final filename.
    with g._parent(project,name,create=True) as (directory,leaf):
        temp='.stage-'+uuid.uuid4().hex
        fd=os.open(temp,os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL | os.O_WRONLY,0o600,dir_fd=directory)
        try:
            with os.fdopen(fd,'wb') as stream:
                g.require(stream.write(proof)==len(proof),'station_unknown_short_write')
                stream.flush()
                os.fsync(stream.fileno())
            os.rename(temp,leaf,src_dir_fd=directory,dst_dir_fd=directory)
            os.fsync(directory)
        finally:
            try:os.unlink(temp,dir_fd=directory)
            except FileNotFoundError:pass
    g.require(g.read(project,name)==proof,'station_unknown_published_receipt')


def _release(project,budget,attempt_id,grant_binding,approval):
    from . import station_shift_grant as grants
    # Hold the same SQLite write reservation as shift Stop while checking consent
    # and committing the slot change. The normal role budget retains its own lock.
    with queue.opened(project) as db:
        db.execute('BEGIN IMMEDIATE')
        def change(ledger):
            row=ledger['attempts'][-1]
            g.require(ledger['active_attempt_id']==row['attempt_id']==attempt_id,'station_unknown_changed')
            identity,window,grant,_=_claim(db,row)
            if grant_binding is None:
                taskstate=json.loads(g.read(project,g.TASKS))
                info=find_closed(project,ledger,taskstate)
                g.require(info and approval==info['approval'],'station_unknown_confirm')
                kind,parent=CLOSED,_closed(project,row)
            else:
                g.require(budget._task_round==row['round_binding'] and budget._console_operation and
                          budget._console_operation['owner_operation_id']==row['owner_operation_id'],
                          'station_unknown_live_round')
                grants.current(db,project,grant_binding,identity=identity,task=row['round_binding']['task_id'])
                g.require(grants.binding(grant)==grant_binding and grant.get('continue_after_unknown') is True
                          and grant['version']=='radik.station.exhibition_shift.v02','station_unknown_current_consent')
                kind,parent=SHIFT,None
            ref=_material(project,row)
            proof=g.canonical(_receipt(row,identity,window,grant,kind,ref,parent))
            name=_path(row)
            old=disposition(project,row)
            if old is None:
                _publish(project,name,proof)
                result=dict(_summary(row,window),kind=kind,receipt_ref=g.reference(name,proof))
            else:
                # A crash can fall between the durable proof and the atomic ledger
                # rename. Keep the first proof when fresh consent completes that write.
                g.require(g.read(project,name)==proof or kind==CLOSED and old['kind']==SHIFT,
                          'station_unknown_existing_proof')
                result=old
            ledger['active_attempt_id']=None
            return result
        g.require(getattr(budget,'_pilot_genesis',None) is not None
                  and budget.path==Path(project)/g.LEDGER,'station_unknown_budget_scope')
        return budget._transaction(change)


def release_shift(project,budget,attempt_id,grant_binding):
    g.require(type(grant_binding) is dict,'station_unknown_shift_consent')
    return _release(project,budget,attempt_id,grant_binding,None)


def release_closed(project,attempt_id,*,approval):
    from .budget import TurnBudget
    from config import pilot_installation
    with pilot_installation.administrative_lock(project):
        budget=TurnBudget.for_scope(Path(project),'console')
        return _release(project,budget,attempt_id,None,approval)
