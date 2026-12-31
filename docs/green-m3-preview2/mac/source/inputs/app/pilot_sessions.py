"""Prospective one-use ordinary operations under finite installation consent.

Source approval, local policy, current AUTH and live process admission are
separate joins. A JSON operation is historical material, not a serialized live
session or native controller. The product launcher/profile adapters must enter
the AUTH-only and child contexts explicitly; this module is not a CLI launcher.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
import fcntl
import json
import os
from pathlib import Path
import stat
import threading
import time
import uuid

from config import pilot_genesis as genesis, pilot_layout
from . import pilot_state

_KEY = object()
_AUTH = ContextVar('radik_pilot_auth_preflight', default=None)
_LIVE = ContextVar('radik_live_pilot_session', default=None)
_PARENT = ContextVar('radik_owned_pilot_parent', default=None)
OWNER_LOCK = 'review/direct_plan_passage/owner_start.lock'
RUNTIME_SCOPE = 'RADIK_MAC_PILOT_INFORMATIONAL_V01'
LIFECYCLE_CONTROL = 'RADIK_MAC_PILOT_LIFECYCLE_CONTROL_V01'


def _runtime_basis(project, *, verify_code=True):
    selected = pilot_state.basis(project, require_current=True)
    genesis.require(selected['layout'].mode == 'RUNTIME', 'pilot_administrative_context_not_runtime')
    build = selected['layout'].build
    review = json.loads(build.review_bytes)
    if verify_code:
        genesis.recheck_build(build)
    # Research/DATA build reviews must never become product authority merely
    # because they contain genuine Budget code or the same reviewer name.
    genesis.require(review.get('fixture_only') is False and review.get('runtime_scope') == RUNTIME_SCOPE
                    or review.get('fixture_only') is True and review.get('runtime_scope') == LIFECYCLE_CONTROL,
                    'pilot_runtime_build_not_admitted')
    if review.get('shared_account')=='green.route.comparison.1':
        from . import route_pair_account
        route_pair_account.runtime(project,build)
    if review.get('shared_account')=='green.mixed.home.1':
        from . import mixed_account
        mixed_account.runtime(project,build)
    if review.get('fixture_only') is False:
        from config import pilot_installation
        genesis.require((selected['layout'].data_root / pilot_installation.INDEX).is_file(),
                        'pilot_product_installation_archive_required')
    return selected


def _lock(project, descriptor):
    genesis.require(type(descriptor) is int and descriptor >= 0, 'pilot_owner_lock_descriptor')
    observed = os.fstat(descriptor)
    with genesis._parent(project, OWNER_LOCK) as (parent, leaf):
        named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        genesis.require(stat.S_ISREG(observed.st_mode) and observed.st_nlink == named.st_nlink == 1
            and observed.st_uid == os.getuid() and stat.S_IMODE(observed.st_mode) == 0o600
            and (observed.st_dev, observed.st_ino) == (named.st_dev, named.st_ino), 'pilot_owner_lock_origin')
        probe = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            excluded = False
            try:
                fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                excluded = True
            genesis.require(excluded, 'pilot_owner_lock_released')
            # Exclusion could otherwise belong to a different open description.
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(probe)


@dataclass(frozen=True)
class AuthPreflight:
    project: Path
    descriptor: int
    process_id: int
    thread_id: int
    key: object


@dataclass(frozen=True)
class Session:
    project: Path
    operation_ref_bytes: bytes
    operation_bytes: bytes
    descriptor: int
    process_id: int
    thread_id: int
    key: object


@dataclass(frozen=True)
class ParentOperation:
    project: Path
    operation_ref_bytes: bytes
    descriptor: int
    process_id: int
    thread_id: int
    spawn_started: bool
    key: object
    failed_receipt_bytes: bytes | None = None


@contextmanager
def auth_preflight(project, *, lock_fd):
    project = Path(project)
    genesis.require(_AUTH.get() is None and _LIVE.get() is None, 'pilot_auth_scope_nested')
    _runtime_basis(project)
    _lock(project, lock_fd)
    value = AuthPreflight(project, lock_fd, os.getpid(), threading.get_ident(), _KEY)
    token = _AUTH.set(value)
    try:
        require_action(project, 'AUTH')
        yield value
    finally:
        _AUTH.reset(token)


def current(project):
    value = _LIVE.get()
    if value is None:
        return None
    genesis.require(type(value) is Session and value.key is _KEY and value.project == Path(project)
                    and (value.process_id, value.thread_id) == (os.getpid(), threading.get_ident()),
                    'pilot_session_origin')
    selected = _runtime_basis(project, verify_code=False)
    _lock(project, value.descriptor)
    ref = json.loads(value.operation_ref_bytes)
    genesis.require(genesis.read(project, ref['path']) == value.operation_bytes,
                    'pilot_live_operation_changed')
    _raw, active = pilot_state._json(project, pilot_state.ACTIVE)
    genesis.require(active.get('schema') == 'radik.normal_active_operation.v02'
                    and active.get('operation_ref') == ref
                    and set(active) in ({'schema', 'operation_ref'}, {'schema', 'operation_ref', 'round_ref'})
                    and not (Path(project) / (ref['path'] + '.closed')).exists(), 'pilot_session_not_current')
    claim = json.loads(genesis.read(project, ref['path'] + '.started'))
    genesis.require(claim == dict(schema='radik.pilot_child_claim.v01', operation_ref=ref,
                    child_pid=os.getpid(), automatic_retry=False), 'pilot_session_child_claim')
    selected, ledger, _tasks = pilot_state.snapshot(project, require_current=True)
    operation = pilot_state.operation_material(project, ref, ledger, selected)
    genesis.require(operation['build_id'] == selected['build_id']
        and operation['policy_ref'] == selected['policy_ref']
        and operation['installation_decision_ref'] == selected['installation_decision_ref'],
        'pilot_live_build_or_policy_changed')
    genesis.require(operation['opened_at'] <= int(time.time()), 'pilot_session_clock_rollback')
    return value, operation


def require_action(project, action):
    genesis.require(action in ('AUTH', 'HTTP', 'MODEL'), 'pilot_external_action_not_allowed')
    selected = _runtime_basis(project)
    review = json.loads(selected['layout'].build.review_bytes)
    genesis.require(review.get('runtime_scope') != LIFECYCLE_CONTROL or action == 'AUTH',
                    'pilot_lifecycle_control_no_provider')
    auth = _AUTH.get()
    if auth is not None:
        genesis.require(action == 'AUTH' and type(auth) is AuthPreflight and auth.key is _KEY
            and auth.project == Path(project)
            and (auth.process_id, auth.thread_id) == (os.getpid(), threading.get_ident()),
            'pilot_AUTH_only_scope')
        _runtime_basis(project)
        _lock(project, auth.descriptor)
        return True
    genesis.require(current(project) is not None, 'pilot_live_session_required')
    return True


def reserve_operation(project, *, lock_fd, auth):
    """Called by the parent after preparation and a fresh actual grant check."""
    require_action(project, 'AUTH')
    previous = _PARENT.get()
    genesis.require(previous is None or type(previous) is ParentOperation and previous.failed_receipt_bytes is not None,
                    'pilot_parent_operation_already_created')
    _lock(project, lock_fd)
    from .plan_auth import PlanAuth, PLAN_SCOPES
    genesis.require(type(auth) is PlanAuth and auth.store.root == Path(project), 'pilot_own_installation_AUTH')
    # Use the genuine object, not a caller-supplied eligible flag or receipt.
    receipt = auth.connection_receipt()
    now = int(time.time())
    genesis.require(receipt.get('status') == 'OWN_PLAN_GRANT_VERIFIED'
        and PLAN_SCOPES <= set(receipt.get('scopes', []))
        and receipt.get('issuer_verified') is True
        and receipt.get('issued_client_identity_binding_verified') is True
        and type(receipt.get('expires_at')) is int and receipt['expires_at'] > now + 120,
        'pilot_current_grant_required')
    selected, ledger, tasks = pilot_state.snapshot(project, require_current=True)
    if json.loads(selected['layout'].build.review_bytes).get('shared_account')=='green.mixed.home.1':
        from . import mixed_account
        mixed_account.single_operation(project,selected,ledger,tasks,receipt)
    from . import route_pair_account as paired
    if paired.enabled(selected['layout'].build):
        paired.opening(project,selected,ledger,tasks,receipt)
    genesis.require(ledger['active_attempt_id'] is None, 'pilot_active_or_unknown_no_retry')
    genesis.require(tasks['active_task_id'] is None, 'pilot_interrupted_task_requires_reconciliation')
    genesis.require(not (Path(project) / pilot_state.ACTIVE).exists(), 'pilot_prior_session_not_closed')
    if previous is not None:
        genesis.require(previous is _PARENT.get() and previous.key is _KEY and previous.project==Path(project)
            and (previous.process_id,previous.thread_id)==(os.getpid(),threading.get_ident()),
            'pilot_failed_parent_origin')
        ref = json.loads(previous.operation_ref_bytes)
        close = checked_parent_failure(project, ref, json.loads(previous.failed_receipt_bytes))
        genesis.require(close['counted']==len(ledger['attempts'])
            and close['final_head']==pilot_state._close_head(ledger,close['counted'],close['active_attempt_id']),
            'pilot_failed_parent_unresolved')
        # Only now may the next owner acquire a new operation under this lock.
        _PARENT.set(None)
    # Zero-request informational use remains possible at the cumulative ceiling.
    # Round selection and the actual Budget reservation retain the model limits.
    genesis.require(genesis.personal_policy(selected['policy']) or len(ledger['attempts']) <= selected['policy']['max_cumulative_attempts'],
                    'pilot_cumulative_budget_exhausted')
    operation_id = str(uuid.uuid4())
    scope_name = 'state/stage08_preview_scopes/' + operation_id.replace('-', '') + '.json'
    genesis.require(not genesis.exhibition_policy(selected['policy']) or selected['policy']['max_cumulative_attempts']<=genesis.EXHIBITION_LIMIT,
        'exhibition_owner_policy_reduction_required')
    scope_raw = genesis.canonical(pilot_state.input_scope(operation_id, selected['policy']['max_session_attempts'], exhibition=genesis.exhibition_policy(selected['policy'])))
    operation = dict(schema='radik.normal_operation.v03', owner_operation_id=operation_id,
        run_id=operation_id.replace('-', '')[:12], genesis_ref=selected['genesis_ref'],
        policy_ref=selected['policy_ref'], build_id=selected['build_id'],
        source_identity_sha256=selected['source_identity_sha256'],
        settings_sha256=pilot_state.settings()['settings_sha256'], ledger_head=ledger['ledger_sha256'],
        counted=len(ledger['attempts']), task_state_sha256=genesis.digest(genesis.canonical(tasks)),
        opened_at=now, max_model_attempts=selected['policy']['max_session_attempts'], profile_ref=pilot_state.profile_reference(selected),
        input_scope_ref=genesis.reference(scope_name, scope_raw),
        installation_decision_ref=selected['installation_decision_ref'])
    name = 'state/normal_operations/' + operation_id.replace('-', '') + '.json'
    raw = genesis.canonical(operation)
    # Exact bodies are durable before the current pointer is published. A
    # partial publication is retained and refused, never an implicit retry.
    genesis.exclusive(project, scope_name, scope_raw)
    genesis.exclusive(project, name, raw)
    ref = genesis.reference(name, raw)
    index_path = Path(project) / pilot_state.OPERATIONS
    index = pilot_state._json(project, pilot_state.OPERATIONS)[1] if index_path.exists() else dict(
        schema='radik.pilot_operation_index.v01', operations=[])
    genesis.require(genesis.personal_policy(selected['policy']) or len(index['operations']) < 1024, 'pilot_operation_history_bound')
    updated = dict(schema=index['schema'], operations=index['operations'] + [ref])
    if index_path.exists():
        _replace(project, pilot_state.OPERATIONS, updated)
    else:
        genesis.exclusive(project, pilot_state.OPERATIONS, genesis.canonical(updated))
    genesis.exclusive(project, pilot_state.ACTIVE, genesis.canonical(dict(
        schema='radik.normal_active_operation.v02', operation_ref=ref)))
    _PARENT.set(ParentOperation(Path(project),genesis.canonical(ref),lock_fd,
        os.getpid(),threading.get_ident(),False,_KEY))
    return ref


def mark_spawn_started(project,operation_ref,*,lock_fd):
    value = _PARENT.get()
    genesis.require(type(value) is ParentOperation and value.key is _KEY
        and value.project == Path(project) and value.operation_ref_bytes == genesis.canonical(operation_ref)
        and value.descriptor == lock_fd and not value.spawn_started
        and (value.process_id,value.thread_id) == (os.getpid(),threading.get_ident()),
        'pilot_parent_spawn_origin')
    _lock(project,lock_fd)
    _PARENT.set(ParentOperation(value.project,value.operation_ref_bytes,value.descriptor,
        value.process_id,value.thread_id,True,_KEY))


def forget_completed_parent(project, operation_ref, *, receipt_ref, previous_descriptor):
    """Retire only this process's completed invocation after its final receipt was published."""
    owner = _PARENT.get()
    genesis.require(type(owner) is ParentOperation and owner.key is _KEY and owner.spawn_started
        and owner.project == Path(project) and owner.operation_ref_bytes == genesis.canonical(operation_ref)
        and owner.descriptor == previous_descriptor
        and (owner.process_id, owner.thread_id) == (os.getpid(), threading.get_ident()),
        'pilot_completed_parent_origin')
    operation = json.loads(genesis.checked_bytes(project, operation_ref))
    folder = 'review/pilot_sessions/' + operation['owner_operation_id'].replace('-', '')
    genesis.require(receipt_ref['path'] == folder + '/receipt.json', 'pilot_completed_parent_receipt_path')
    receipt = json.loads(genesis.checked_bytes(project, receipt_ref))
    genesis.require(receipt['operation_ref'] == operation_ref and receipt['status'] == 'PILOT_SESSION_CLOSED'
        and receipt['first_failure'] is None and not receipt.get('cockpit_display_failure')
        and receipt['normal_disposition'] == 'EXITED' and receipt['operation_pointer_present'] is False
        and all(receipt[k] is True for k in ('children_reaped', 'process_group_closed',
            'own_lock_descriptor_closed', 'lock_released', 'normal_close_verified')),
        'pilot_completed_parent_receipt')
    close_ref = receipt['normal_close_ref']
    genesis.require(close_ref['path'] == operation_ref['path'] + '.closed', 'pilot_completed_parent_close_path')
    close = json.loads(genesis.checked_bytes(project, close_ref))
    genesis.require(close['schema'] == 'radik.normal_operation_close.v02' and close['operation_ref'] == operation_ref
        and close['disposition'] == 'EXITED' and close['active_attempt_id'] is None and close['automatic_retry'] is False,
        'pilot_completed_parent_close')
    _PARENT.set(None)


def record_failed_parent(project, operation_ref, *, receipt_ref, previous_descriptor):
    """Keep the live parent pinned to its exact final receipt until the next locked admission."""
    owner = _PARENT.get()
    genesis.require(type(owner) is ParentOperation and owner.key is _KEY and owner.spawn_started
        and owner.failed_receipt_bytes is None and owner.operation_ref_bytes == genesis.canonical(operation_ref)
        and owner.project == Path(project) and owner.descriptor == previous_descriptor
        and (owner.process_id, owner.thread_id) == (os.getpid(), threading.get_ident()),
        'pilot_failed_parent_origin')
    checked_parent_failure(project, operation_ref, receipt_ref)
    _PARENT.set(replace(owner, failed_receipt_bytes=genesis.canonical(receipt_ref)))


def checked_parent_failure(project, operation_ref, receipt_ref):
    operation = json.loads(genesis.checked_bytes(project, operation_ref))
    folder = 'review/pilot_sessions/' + operation['owner_operation_id'].replace('-', '')
    genesis.require(receipt_ref['path'] == folder + '/receipt.json','pilot_failed_parent_receipt_path')
    receipt = json.loads(genesis.checked_bytes(project, receipt_ref))
    genesis.require(receipt['operation_ref'] == operation_ref and receipt['owner_operation_id'] == operation['owner_operation_id']
        and receipt['status'] == 'FAILED_CLOSED_NO_RETRY' and receipt['normal_disposition'] == 'FAILED_OR_UNKNOWN'
        and receipt.get('first_failure') and not receipt.get('cockpit_display_failure')
        and receipt['automatic_retry'] is False and receipt['operation_pointer_present'] is False
        and all(receipt[k] is True for k in ('children_reaped','process_group_closed',
            'own_lock_descriptor_closed','lock_released','normal_close_verified')), 'pilot_failed_parent_receipt')
    close_ref = receipt['normal_close_ref']
    genesis.require(close_ref['path']==operation_ref['path']+'.closed','pilot_failed_parent_close_path')
    close = json.loads(genesis.checked_bytes(project,close_ref))
    genesis.require(close['schema']=='radik.normal_operation_close.v02' and close['operation_ref']==operation_ref
        and close['disposition']=='FAILED_OR_UNKNOWN' and close['automatic_retry'] is False,'pilot_failed_parent_close')
    return close


def close_unstarted_operation(project,operation_ref,*,lock_fd):
    """Only this live producer can prove that it has not attempted a spawn."""
    value = _PARENT.get()
    genesis.require(type(value) is ParentOperation and value.key is _KEY
        and value.project == Path(project) and value.operation_ref_bytes == genesis.canonical(operation_ref)
        and value.descriptor == lock_fd and value.spawn_started is False
        and (value.process_id,value.thread_id) == (os.getpid(),threading.get_ident()),
        'pilot_unstarted_close_requires_live_parent_pre_spawn')
    _lock(project,lock_fd)
    selected,ledger,tasks = pilot_state.snapshot(project)
    operation = pilot_state.operation_material(project,operation_ref,ledger,selected)
    _raw,active = pilot_state._json(project,pilot_state.ACTIVE)
    genesis.require(active == dict(schema='radik.normal_active_operation.v02',operation_ref=operation_ref)
        and not (Path(project)/(operation_ref['path']+'.started')).exists()
        and not (Path(project)/(operation_ref['path']+'.closed')).exists()
        and operation['counted'] == len(ledger['attempts']) and ledger['active_attempt_id'] is None
        and tasks['active_task_id'] is None and operation['task_state_sha256'] == genesis.digest(tasks),
        'pilot_unstarted_close_state_changed')
    body = dict(schema='radik.normal_operation_close.v02',operation_ref=operation_ref,
        disposition='FAILED_OR_UNKNOWN',final_head=ledger['ledger_sha256'],counted=len(ledger['attempts']),
        active_attempt_id=None,automatic_retry=False)
    name = operation_ref['path']+'.closed';raw = genesis.canonical(body)
    genesis.exclusive(project,name,raw)
    with genesis._parent(project,pilot_state.ACTIVE) as (parent,leaf):
        os.unlink(leaf,dir_fd=parent);os.fsync(parent)
    _PARENT.set(None)
    return genesis.reference(name,raw)


@contextmanager
def child_session(project, operation_ref, *, lock_fd):
    """Fresh child-local capability. Consumed claims are never reopened."""
    project = Path(project)
    genesis.require(_LIVE.get() is None and _AUTH.get() is None, 'pilot_session_nested')
    _runtime_basis(project)
    _lock(project, lock_fd)
    selected, ledger, tasks = pilot_state.snapshot(project, require_current=True)
    operation = pilot_state.operation_material(project, operation_ref, ledger, selected)
    genesis.require(operation['counted'] == len(ledger['attempts'])
        and ledger['active_attempt_id'] is None and tasks['active_task_id'] is None
        and operation['task_state_sha256'] == genesis.digest(genesis.canonical(tasks)),
        'pilot_child_preparation_state_changed')
    _raw, active = pilot_state._json(project, pilot_state.ACTIVE)
    genesis.require(active == dict(schema='radik.normal_active_operation.v02', operation_ref=operation_ref)
        and not (project / (operation_ref['path'] + '.closed')).exists(), 'pilot_child_scope_consumed_or_foreign')
    raw = genesis.read(project, operation_ref['path'])
    genesis.exclusive(project, operation_ref['path'] + '.started', genesis.canonical(dict(
        schema='radik.pilot_child_claim.v01', operation_ref=operation_ref,
        child_pid=os.getpid(), automatic_retry=False)))
    value = Session(project, genesis.canonical(operation_ref), raw, lock_fd,
                    os.getpid(), threading.get_ident(), _KEY)
    token = _LIVE.set(value)
    yielded = False
    try:
        current(project)
        yielded = True
        yield value
    except BaseException:
        if not yielded:
            # Initialization has claimed this scope but no caller owns close.
            # The still-live private capability may close administratively;
            # a saved claim/receipt never supplies that authority after restart.
            try:close_operation(project,failed=True)
            except BaseException as closing:
                try:genesis.exclusive(project,'review/pilot_child_failures/'+str(uuid.uuid4())+'.json',
                    genesis.canonical(dict(phase='CHILD_CLAIM_INITIALIZATION',operation_ref=operation_ref,
                        secondary_close_error_class=type(closing).__name__,automatic_retry=False)))
                except BaseException:pass
        raise
    finally:
        # The lifecycle owner must write the durable normal-operation closure and
        # parent reap/group receipt. Detaching this object alone proves neither.
        _LIVE.reset(token)


def _replace(project, name, value):
    """Held-owner-lock mutation; never a multi-file transaction claim."""
    raw = genesis.canonical(value)
    temporary = name + '.pending'
    genesis.exclusive(project, temporary, raw)
    with genesis._parent(project, name) as (parent, leaf):
        os.replace(leaf + '.pending', leaf, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)
    genesis.require(genesis.read(project, name) == raw, 'pilot_state_write_readback_changed')


def prepare_round(project, ledger, binding, *, operation_ref, mode, source_successor_ref=None):
    live = current(project)
    genesis.require(live is not None and source_successor_ref is None, 'pilot_round_live_session_required')
    value, operation = live
    ref = json.loads(value.operation_ref_bytes)
    genesis.require(operation_ref == ref and mode in pilot_state.MODES
        and type(binding) is dict and set(binding) == {'task_id', 'round_id', 'profile',
            'task_spec_sha256', 'dependencies_sha256', 'max_attempts'}
        and binding['max_attempts'] == pilot_state.MODES[mode], 'pilot_round_scope')
    selected, actual_ledger, tasks = pilot_state.snapshot(project, require_current=True)
    genesis.require(actual_ledger == ledger and ledger['active_attempt_id'] is None
        and tasks['active_task_id'] is None, 'pilot_round_preparation_state_changed')
    task = tasks['tasks'][binding['task_id']]
    if json.loads(selected['layout'].build.review_bytes).get('shared_account')=='green.mixed.home.1':
        from . import mixed_wire
        genesis.require(len(tasks['tasks'])==1 and not ledger['attempts'] and binding['max_attempts']==3
            and task['spec']['topic']=='local_informational' and task['spec']['goal']==mixed_wire.FIRST
            and not any(h['kind']=='ROUND_STARTED' for h in task['history']),'mixed_one_round')
    from . import pilot_growth_evidence as growth, pilot_station_evidence as station
    topic = task['spec']['topic']
    from . import bank_tariff_case
    from . import route_pair_account as paired
    genesis.require((mode in paired.MODES.values())==paired.enabled(selected['layout'].build),'pair_mode')
    if mode in paired.MODES.values():
        paired.round_start(project,ledger,task,mode)
    bank_only=json.loads(selected['layout'].build.review_bytes).get('bank_only_tariff')==bank_tariff_case.MODE
    genesis.require((mode==bank_tariff_case.MODE)==(topic==bank_tariff_case.TOPIC)==bank_only,
                    'bank_only_round_scope')
    if bank_only:
        genesis.require(bank_tariff_case.admitted(project) and not ledger['attempts'] and len(tasks['tasks'])==1
            and task['spec']['goal']==bank_tariff_case.GOAL and task['spec']['criterion']==bank_tariff_case.CRITERION
            and not any(h['kind']=='ROUND_STARTED' for h in task['history']), 'bank_single_preview_round')
    genesis.require(station.STATION_MODES.get(mode) ==
        (topic if topic in station.STATION_MODES.values() else None)
        and (mode not in station.STATION_MODES or station.approved(project, connected=mode==station.CONNECTED_MODE)), 'pilot_round_station_not_admitted')
    genesis.require((mode==growth.MODE)==(task['spec']['topic']==growth.TOPIC)
        and (mode!=growth.MODE or growth.approved(project)),'pilot_round_growth_not_admitted')
    genesis.require((mode=='GREEN_FILE_WORK_V01')==(topic=='green_file_investigation_v01') and
                    (mode!='GREEN_FILE_WORK_V01' or json.loads(selected['layout'].build.review_bytes).get('green_file_mode')==mode),
                    'green_file_round_not_admitted')
    if mode==station.SHIFT_MODE:
        genesis.require(json.loads(selected['layout'].build.review_bytes).get('station_shift_mode')==mode,
                       'pilot_shift_build_not_admitted')
    genesis.require(genesis.digest(task['spec']) == binding['task_spec_sha256'], 'pilot_round_task_changed')
    _raw, active = pilot_state._json(project, pilot_state.ACTIVE)
    genesis.require(active == dict(schema='radik.normal_active_operation.v02', operation_ref=ref),
                    'pilot_round_already_active')
    ordinal = sum(event['kind'] == 'ROUND_STARTED' for event in task['history']) + 1
    grant = dict(schema='radik.normal_round_grant.v03', operation_ref=ref,
        owner_operation_id=operation['owner_operation_id'], run_id=operation['run_id'], mode=mode,
        round_binding=dict(binding), history_ordinal=ordinal,
        before_history_sha256=genesis.digest(task['history']), before_task_sequence=tasks['sequence'],
        ledger_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        settings_sha256=pilot_state.settings()['settings_sha256'], issued_at=int(time.time()))
    name = 'state/normal_rounds/' + binding['round_id'].removeprefix('task-round:') + '.json'
    raw = genesis.canonical(grant)
    grant_ref = genesis.reference(name, raw)
    proof = dict(schema='radik.normal_round_binding.v03', grant_ref=grant_ref, operation_ref=ref,
        mode=mode, owner_operation_id=operation['owner_operation_id'], run_id=operation['run_id'],
        history_ordinal=ordinal)
    result = dict(binding, normal_round_scope=proof)
    pilot_state.round_shape(result)
    index_path = Path(project) / pilot_state.INDEX
    if index_path.exists():
        _raw, registry = pilot_state._json(project, pilot_state.INDEX)
    else:
        genesis.require(not any(event['kind'] == 'ROUND_STARTED' for row in tasks['tasks'].values()
            for event in row['history']) and not ledger['attempts'], 'pilot_grant_index_missing')
        registry = dict(schema='radik.normal_grant_index.v02', grants=[])
    genesis.require(grant_ref['path'] not in {row['path'] for row in registry['grants']}
                    and (genesis.personal_policy(selected['policy']) or len(registry['grants']) < 1024), 'pilot_round_replay')
    # If publication stops between these writes, the live-entry reconciliation
    # must refuse the partial grant/index/pointer. No retry regenerates its ID.
    genesis.exclusive(project, name, raw)
    updated = dict(schema=registry['schema'], grants=registry['grants'] + [grant_ref])
    if index_path.exists():
        _replace(project, pilot_state.INDEX, updated)
    else:
        genesis.exclusive(project, pilot_state.INDEX, genesis.canonical(updated))
    _replace(project, pilot_state.ACTIVE, dict(active, round_ref=grant_ref))
    return result


def validate_current_round(project, binding, *, task_state=None, before_begin=False, for_dispatch=False):
    live = current(project)
    genesis.require(live is not None, 'pilot_round_live_session_required')
    value, operation = live
    selected, ledger, actual_tasks = pilot_state.snapshot(project, require_current=True)
    tasks = actual_tasks if task_state is None else task_state
    if for_dispatch:
        genesis.require(type(tasks) is dict and genesis.canonical(tasks) == genesis.canonical(actual_tasks),
                        'pilot_round_dispatch_requires_current_store')
    proof = pilot_state.round_shape(binding)
    genesis.require(proof['operation_ref'] == json.loads(value.operation_ref_bytes), 'pilot_round_foreign_operation')
    grant = pilot_state.round_material(project, binding, ledger, tasks, selected, before_begin=before_begin)
    _raw, active = pilot_state._json(project, pilot_state.ACTIVE)
    genesis.require(active == dict(schema='radik.normal_active_operation.v02',
        operation_ref=proof['operation_ref'], round_ref=proof['grant_ref'])
        and not (Path(project) / (proof['grant_ref']['path'] + '.closed')).exists(), 'pilot_round_not_current')
    if for_dispatch:
        row = tasks['tasks'][binding['task_id']]
        starts = [event for event in row['history'] if event.get('operation_round') == binding]
        genesis.require(not before_begin and tasks['active_task_id'] == binding['task_id']
            and row['status'] == 'RUNNING' and len(starts) == 1
            and not any(event['kind'] in ('ROUND_ACCEPTED', 'ROUND_STOPPED_WITHOUT_RETRY',
                'PROCESS_RESTART_INTERRUPTED', 'ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE', 'CANCELLED')
                for event in row['history'] if event['sequence'] > starts[0]['sequence']),
                'pilot_round_dispatch_closed')
    return grant


def reservation_context(project, ledger, binding, *, operation):
    """The real Budget transaction calls this on its current locked preimage."""
    live = current(project)
    genesis.require(live is not None, 'pilot_live_session_required')
    _value, admitted = live
    # A real reservation is a code-use boundary. Read-only settings/history
    # getters use admitted immutable material, not this current source decision.
    _runtime_basis(project)
    genesis.require(type(operation) is dict and all(operation.get(key) == admitted[key]
        for key in ('owner_operation_id', 'run_id')), 'pilot_budget_operation_changed')
    validate_current_round(project, binding, for_dispatch=True)
    selected, actual, _tasks = pilot_state.snapshot(project, require_current=True)
    genesis.require(actual == ledger, 'pilot_budget_preimage_changed')
    personal = genesis.personal_policy(selected['policy'])
    if personal:
        from . import home_owner_work
        run = home_owner_work.ACTIVE.get()
        genesis.require(run and run[0] == project and run[1]['operation'] == admitted['owner_operation_id']
                        and run[1]['decision']['policy_ref'] == admitted['policy_ref']
                        and genesis.personal_home(selected['layout'].build), 'personal_home_approval_required')
    return dict(personal=personal, session_limit=admitted['max_model_attempts'], exhibition=genesis.exhibition_policy(selected['policy']),
                cumulative_limit=selected['policy']['max_cumulative_attempts'],
                session_operation_id=admitted['owner_operation_id'], session_counted=admitted['counted'])


def _closing_owner(project):
    """Ownership for administrative close, not refreshed execution permission."""
    value = _LIVE.get()
    genesis.require(type(value) is Session and value.key is _KEY and value.project == Path(project)
        and (value.process_id, value.thread_id) == (os.getpid(), threading.get_ident()), 'pilot_session_close_origin')
    _lock(project, value.descriptor)
    ref = json.loads(value.operation_ref_bytes)
    genesis.require(genesis.read(project, ref['path']) == value.operation_bytes, 'pilot_close_operation_changed')
    _raw, active = pilot_state._json(project, pilot_state.ACTIVE)
    genesis.require(active.get('operation_ref') == ref
        and active.get('schema') == 'radik.normal_active_operation.v02', 'pilot_close_not_current')
    raw, ledger = pilot_state._json(project, genesis.LEDGER)
    operation = json.loads(value.operation_bytes)
    genesis.require(ledger.get('version') == 'radik.console_turn_ledger.v06'
        and ledger.get('genesis_ref') == operation['genesis_ref']
        and ledger.get('ledger_sha256') == genesis.digest({k: v for k, v in ledger.items() if k != 'ledger_sha256'}),
        'pilot_close_ledger_changed')
    return value, ref, active, ledger


def finish_round(project, binding):
    _value, operation_ref, active, ledger = _closing_owner(project)
    selected, checked_ledger, tasks = pilot_state.snapshot(project)
    genesis.require(checked_ledger == ledger, 'pilot_close_ledger_changed')
    proof = pilot_state.round_shape(binding)
    genesis.require(proof['operation_ref'] == operation_ref and active.get('round_ref') == proof['grant_ref'],
                    'pilot_close_round_changed')
    pilot_state.round_material(project, binding, ledger, tasks, selected)
    genesis.require(pilot_state.terminal_round(tasks, binding), 'pilot_close_task_not_terminal')
    body = dict(schema='radik.normal_round_close.v02', grant_ref=proof['grant_ref'],
        final_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        active_attempt_id=ledger['active_attempt_id'], automatic_retry=False)
    name = proof['grant_ref']['path'] + '.closed'
    raw = genesis.canonical(body)
    genesis.exclusive(project, name, raw)
    _replace(project, pilot_state.ACTIVE,
        dict(schema='radik.normal_active_operation.v02', operation_ref=operation_ref))
    return genesis.reference(name, raw)


def close_operation(project, *, failed=False):
    _value, ref, active, ledger = _closing_owner(project)
    selected, checked_ledger, tasks = pilot_state.snapshot(project)
    genesis.require(type(failed) is bool and checked_ledger == ledger, 'pilot_close_ledger_changed')
    genesis.require(set(active) == {'schema', 'operation_ref'}, 'pilot_close_round_still_active')
    _raw, tasks = pilot_state._json(project, genesis.TASKS)
    disposition = 'FAILED_OR_UNKNOWN' if failed or ledger['active_attempt_id'] is not None \
        or tasks['active_task_id'] is not None else 'EXITED'
    body = dict(schema='radik.normal_operation_close.v02', operation_ref=ref, disposition=disposition,
        final_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        active_attempt_id=ledger['active_attempt_id'], automatic_retry=False)
    name = ref['path'] + '.closed'
    raw = genesis.canonical(body)
    genesis.exclusive(project, name, raw)
    with genesis._parent(project, pilot_state.ACTIVE) as (parent, leaf):
        os.unlink(leaf, dir_fd=parent)
        os.fsync(parent)
    parent = _PARENT.get()
    if type(parent) is ParentOperation and parent.operation_ref_bytes == genesis.canonical(ref):
        _PARENT.set(None)
    return genesis.reference(name, raw)


def abort_round_before_start(project, binding):
    _value, operation_ref, active, ledger = _closing_owner(project)
    proof = pilot_state.round_shape(binding)
    genesis.require(proof['operation_ref'] == operation_ref and active.get('round_ref') == proof['grant_ref']
        and ledger['active_attempt_id'] is None
        and not any(row['round_binding']['round_id'] == binding['round_id'] for row in ledger['attempts']),
        'pilot_abort_has_request_or_foreign_round')
    _raw, tasks = pilot_state._json(project, genesis.TASKS)
    genesis.require(not any(event.get('operation_round') == binding
        for event in tasks['tasks'][binding['task_id']]['history']), 'pilot_abort_round_already_started')
    body = dict(schema='radik.normal_round_abort.v02', grant_ref=proof['grant_ref'],
        disposition='ABORTED_BEFORE_START', final_head=ledger['ledger_sha256'],
        counted=len(ledger['attempts']), active_attempt_id=None, automatic_retry=False)
    name = proof['grant_ref']['path'] + '.closed'
    raw = genesis.canonical(body)
    genesis.exclusive(project, name, raw)
    _replace(project, pilot_state.ACTIVE,
        dict(schema='radik.normal_active_operation.v02', operation_ref=operation_ref))
    return genesis.reference(name, raw)
