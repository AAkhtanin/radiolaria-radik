"""Offline administrative close for an already stopped, released exhibition operation."""
from contextlib import contextmanager, closing
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import stat
import uuid

from . import pilot_genesis as g, pilot_layout, pilot_reconciliation
from app import pilot_state, pilot_station_queue, station_shift_grant as shifts

RECORDS = 'review/station_stopped_operations/'
CLOSE_REASON = 'station_shift_not_current'


def _require(condition, reason):
    g.require(condition, 'station_stopped_' + reason)


def _opened(root, name):
    raw = g.read(root, name)
    return json.loads(raw), g.reference(name, raw)


@contextmanager
def _stopped_service(root):
    root = Path(root)
    _require(root.resolve(strict=True) == root, 'data_origin')
    name = root.with_name(root.name + '.service.lock')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        _require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1,
                 'service_lock_origin')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        def bound():
            named = name.lstat()
            _require((info.st_dev,info.st_ino) == (named.st_dev,named.st_ino), 'service_lock_replaced')
        bound()
        yield bound
        bound()
    finally:
        os.close(fd)


def _grant(root, op, op_ref, policy):
    path = root / pilot_station_queue.DB
    _require(path.resolve(strict=True) == path, 'station_database_origin')
    def stamp():
        st = path.lstat()
        _require(st.st_uid == os.getuid() and st.st_nlink == 1 and stat.S_ISREG(st.st_mode)
                 and stat.S_IMODE(st.st_mode) == 0o600, 'station_database_origin')
        _require(not any(os.path.lexists(str(path) + s) for s in ('-wal','-shm','-journal')),
                 'database_has_unsettled_journal')
        return (st.st_dev,st.st_ino,st.st_ctime_ns,st.st_size)
    before = stamp()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        rows = db.execute('SELECT id,shift,operation,body,stopped FROM shift_consents WHERE operation=?',
                          (op['owner_operation_id'],)).fetchall()
        _require(len(rows)==1, 'consent_missing_or_ambiguous')
        grant_id,shift,operation,raw,stopped = rows[0]
        grant = json.loads(raw)
        _require(type(stopped) is int and stopped >= op['opened_at']
                 and grant['version'] in shifts.EXHIBITION_VERSIONS
                 and grant['id'] == grant_id and grant['operation'] == operation == op['owner_operation_id']
                 and grant['operation_ref'] == op_ref and grant['shift'] == shift
                 and grant['scope'] == pilot_station_queue.SCOPE and grant['policy_ref'] == op['policy_ref']
                 and grant['build'] == op['build_id'] and grant['expires'] == policy['expires_at']
                 and grant['owner_choice'] == shifts.WORD, 'consent_not_stopped_by_this_operation')
    _require(stamp()==before, 'station_database_changed')
    return dict(id=grant_id, shift=shift, stopped=stopped, body_sha256=g.digest(raw.encode()))


def _shutdown(root, op, op_ref):
    folder = 'review/pilot_sessions/'+op['owner_operation_id'].replace('-','')+'/'
    parent,p_ref = _opened(root,folder+'receipt.json')
    launch,l_ref = _opened(root,folder+'launch.json')
    failed,f_ref = _opened(root,folder+'first_failure.json')
    claim,c_ref = _opened(root,op_ref['path']+'.started')
    _require(parent.get('schema')=='radik.mac_pilot.parent_receipt.v01'
             and parent.get('status')=='FAILED_CLOSURE_UNCONFIRMED_NO_RETRY'
             and parent.get('owner_operation_id')==op['owner_operation_id']
             and parent.get('operation_ref')==op_ref==launch.get('operation_ref')==claim.get('operation_ref')
             and parent.get('source_build_id')==launch.get('build_id')==op['build_id']
             and parent.get('run_id')==op['run_id'] and parent.get('launch_ref')==l_ref
             and parent.get('run_binding')==l_ref['sha256'] and launch.get('genesis_ref')==op['genesis_ref']
             and launch.get('schema')=='radik.mac_pilot.parent_launch.v02' and launch.get('input_protocol')=='COCKPIT_V01'
             and claim.get('schema')=='radik.pilot_child_claim.v01' and claim.get('automatic_retry') is False
             and launch.get('automatic_retry') is False and parent.get('automatic_retry') is False
             and parent.get('operation_started_ns')==launch.get('started_ns')
             and parent.get('started_utc')==launch.get('started_utc')
             and type(parent.get('parent_pid')) is int and parent['parent_pid']==launch.get('parent_pid')
             and type(parent.get('child_pid')) is int and parent['child_pid']>0 and parent['child_pid']==claim.get('child_pid')
             and parent.get('first_failure')==failed and failed.get('code')==CLOSE_REASON
             and failed.get('phase')=='STAGE08_OWNER_TERMINAL' and failed.get('error_class')=='ValueError',
             'terminal_receipt_join')
    clean=parent.get('cleanup_confirmation') or {}
    _require(all(parent.get(k) is True for k in ('children_reaped','process_group_closed','lock_released',
                    'own_lock_descriptor_closed','operation_pointer_present','primary_failure_persisted'))
             and parent.get('child_exit_code')==clean.get('child_exit_code')==2
             and clean.get('group_present') is False and type(clean.get('child_reap_observed_ns')) is int
             and type(clean.get('group_observed_ns')) is int,
             'shutdown_unconfirmed')
    return dict(parent_receipt=p_ref, launch=l_ref, first_failure=f_ref, started=c_ref)


def _plan(root, op_id):
    _require(str(uuid.UUID(op_id))==op_id, 'invalid_operation_id')
    compact=op_id.replace('-','')
    ptr = dict(schema='radik.normal_active_operation.v02')
    op,op_ref=_opened(root,'state/normal_operations/'+compact+'.json')
    ptr['operation_ref']=op_ref
    actual_ptr = g.read(root,pilot_state.ACTIVE) if (root/pilot_state.ACTIVE).exists() else None
    _require(actual_ptr is None or actual_ptr==g.canonical(ptr), 'different_active_scope_or_open_round')
    path=RECORDS+compact+'/decision.json'
    old=g.read(root,path) if (root/path).exists() else None
    close_path=op_ref['path']+'.closed'
    exists=(root/close_path).exists()
    _require(actual_ptr is not None or (old is not None and exists), 'missing_current_operation')
    _require(not exists or old is not None, 'foreign_close')
    selected,ledger,tasks=pilot_state.snapshot(root)
    pilot_state.operation_material(root,op_ref,ledger,selected)
    _require(g.exhibition_policy(selected['policy']) and ledger.get('active_attempt_id') is None
             and tasks.get('active_task_id') is None, 'open_work')
    shutdown=_shutdown(root,op,op_ref)
    consent=_grant(root,op,op_ref,g.checked_json(root,op['policy_ref']))
    if actual_ptr is None:
        completed=json.loads(old)
        _require('plan' in completed and completed['plan']['operation_ref']==op_ref
                 and completed['plan']['shutdown']==shutdown and completed['plan']['consent']==consent,
                 'completed_provenance')
        proposal=completed['plan']
        body=proposal['close']
        _require(proposal['schema']=='radik.station.stopped_operation_plan.v01' and proposal['operation_id']==op_id
                 and proposal['initial_pointer']==g.reference(pilot_state.ACTIVE,g.canonical(ptr))
                 and proposal['policy_ref']==op['policy_ref'] and body['operation_ref']==op_ref
                 and body['schema']=='radik.normal_operation_close.v02' and body['disposition']=='FAILED_OR_UNKNOWN'
                 and body['active_attempt_id'] is None and body['automatic_retry'] is False
                 and completed==_decision(proposal) and g.read(root,close_path)==g.canonical(body),
                 'completed_close_changed')
        return proposal,'ALREADY_RECORDED'
    op_index,_=_opened(root,pilot_state.OPERATIONS)
    _require(op_index['operations'][-1]==op_ref and op['build_id']==selected['build_id']
             and op['policy_ref']==selected['policy_ref'], 'foreign_operation_or_policy')
    body=dict(schema='radik.normal_operation_close.v02',operation_ref=op_ref,disposition='FAILED_OR_UNKNOWN',
              final_head=ledger['ledger_sha256'],counted=len(ledger['attempts']),active_attempt_id=None,automatic_retry=False)
    proposal=dict(schema='radik.station.stopped_operation_plan.v01',operation_id=op_id,
                  operation_ref=op_ref,shutdown=shutdown,consent=consent,close=body,
                  initial_pointer=g.reference(pilot_state.ACTIVE,actual_ptr),policy_ref=op['policy_ref'],
                  ledger=g.reference(g.LEDGER,g.canonical(ledger)),tasks=g.reference(g.TASKS,g.canonical(tasks)))
    _require(old is None or old==g.canonical(_decision(proposal)), 'conflicting_prior_decision')
    _require(not exists or g.read(root,close_path)==g.canonical(body), 'close_changed')
    return proposal,'PARTIALLY_RECORDED' if old is not None else 'READY'


def _words(plan):
    return 'CLOSE STOPPED '+plan['operation_id']+' '+g.digest(plan)


def _decision(plan):
    return dict(schema='radik.station.stopped_operation_decision.v01',plan=plan,owner_decision=_words(plan))


def _publish(root,name,raw):
    # Publish complete bytes exactly once; a crash before the atomic rename leaves only a staging file.
    if (root/name).exists():
        _require(g.read(root,name)==raw,'publication_conflict')
        return
    with g._parent(root,name,create=True) as (parent,leaf):
        # Temporary files live outside the strictly enumerated normal_operations directory.
        with g._parent(root,RECORDS+'.staging/'+uuid.uuid4().hex,create=True) as (staging,temp):
            fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=staging)
            try:
                with os.fdopen(fd,'wb') as out:
                    out.write(raw);out.flush();os.fsync(out.fileno())
                # Both administrative/service locks are owned, so there is no competing legitimate writer.
                # Rename is atomic even if the process dies before readback; it does not leave a second hard link.
                _require(not os.path.lexists(root/name),'publication_conflict')
                os.rename(temp,leaf,src_dir_fd=staging,dst_dir_fd=parent)
                os.fsync(parent)
                os.fsync(staging)
            finally:
                try:os.unlink(temp,dir_fd=staging)
                except FileNotFoundError:pass
    _require(g.read(root,name)==raw,'publication_failed')


def operate(root,build,op_id=None,*,approve=None):
    from . import pilot_installation
    root=Path(root)
    with _stopped_service(root) as bound, pilot_reconciliation.existing_lock(root) as descriptor:
        pilot_installation.assert_administrative_lock(root,descriptor)
        with pilot_layout.entered(build,root,administrative_lock_fd=descriptor):
            if op_id is None:
                active,_=_opened(root,pilot_state.ACTIVE)
                op=pilot_state.reference(root,active['operation_ref'])
                op_id=op['owner_operation_id']
            plan,state=_plan(root,op_id)
            out=dict(state=state,operation=op_id,plan_sha256=g.digest(plan),disposition=plan['close']['disposition'],
                     charged_attempts=plan['close']['counted'],network_calls=0)
            if approve is None or state=='ALREADY_RECORDED':
                return out
            words=_words(plan)
            _require(approve(words)==words, 'owner_confirmation_required')
            same,_=_plan(root,op_id)
            _require(same==plan,'evidence_changed_before_commit')
            bound()
            pilot_installation.assert_administrative_lock(root,descriptor)
            _publish(root,RECORDS+op_id.replace('-','')+'/decision.json',g.canonical(_decision(plan)))
            _publish(root,plan['operation_ref']['path']+'.closed',g.canonical(plan['close']))
            _require(g.reference(pilot_state.ACTIVE,g.read(root,pilot_state.ACTIVE))==plan['initial_pointer'],'pointer_changed')
            with g._parent(root,pilot_state.ACTIVE) as (parent,leaf):
                os.unlink(leaf,dir_fd=parent);os.fsync(parent)
            final,status=_plan(root,op_id)
            _require(final==plan and status=='ALREADY_RECORDED','final_readback')
            return dict(out,state='RECORDED')
