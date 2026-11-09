"""Explicit process-local Stage08 selection; historical records confer no power.

Source bytes live in the admitted candidate checkout. The authoritative console
ledger and task history stay in the owned project. Nothing in this module installs
code, changes the globally selected profile, acknowledges UNKNOWN or creates AUTH.
"""
from dataclasses import dataclass
import fcntl
import hashlib
from contextvars import ContextVar
import json
import os
from pathlib import Path
import re
import stat
import time
import types

REAL_PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = 'review/stage08_full_minimal_stand_passage/candidate_checkout'
PASSAGE = CANDIDATE + '/review/stage08_full_minimal_stand_passage/v01'
MANIFEST = PASSAGE + '/profile_manifest_successor_21.json'
HISTORICAL_MANIFESTS = {
    PASSAGE + '/profile_manifest_successor_20.json':
        'fdeecb1680084f8ebc054f2aec66de190a3f60e6990730a722d83d970fb6aab4',
    PASSAGE + '/profile_manifest_successor_19.json':
        '652c56500862feaac0ff118f9ba102942f5c91dc6edfd5444413e48e276d66cc',
    PASSAGE + '/profile_manifest_successor_18.json':
        '2d72b8b354cadfd92d4288c6838fee6e04ded96a266c9b84aed461f1947be55a',
    PASSAGE + '/profile_manifest_successor_17.json':
        'a15b1a63817eeaa32c9db8c0d0264c20ac244076e36bd292bec88b80aa5b438f',
    PASSAGE + '/profile_manifest_successor_15_02.json':
        '3536a74aa2b4ac51817797e2ec81e9300445262f173a1074f8d1d954c84901bc',
    PASSAGE + '/profile_manifest_successor_13.json':
        'f73f87860f127d21db273653f1166e29a3ad914ece13b55768dcdbe75b3cddf0',
    PASSAGE + '/profile_manifest_successor_10.json':
        'fe479f479d9703cfaca5cb02253718b7a84f4dcfdf43f8c90ed922e4bd6a9247',
    PASSAGE + '/profile_manifest_successor_06.json':
        'a1ba81dfb99baa535b94ab4fc47ac5210f4f9d499894caa4075010d194b3fed8',
    PASSAGE + '/profile_manifest_successor_05.json':
        '9c1f6213c27fd30ba0c34a04e2e1084386c2987d67040d1e75c5b97e910f2f7f',
}
ADMISSION = PASSAGE + '/owner_admission_successor_21.json'
REVIEWER = '/root/step2a_recovery_reviewer'
HISTORICAL_REVIEWER = '/root/stage07_recovery_reviewer'
HISTORICAL_REVIEWERS = {
    PASSAGE + '/profile_manifest_successor_20.json': '/root/step2a_recovery_reviewer',
    PASSAGE + '/profile_manifest_successor_19.json': '/root/step2a_recovery_reviewer',
    PASSAGE + '/profile_manifest_successor_18.json': '/root/hop7_reviewer',
}
PROFILE = 'stage08_connected_finite_minimal_stand_v01'
OPERATION = 'ca402276-577f-4ec9-abff-7ebe0af3f4ca'
RUN_ID = 'ca402276577f'
OWNER_LOCK = 'review/direct_plan_passage/owner_start.lock'
RESERVATION = 'state/stage08_operations/' + OPERATION.replace('-', '') + '.json'
_ACTIVE = None
_KEY = object()
ACK_ATTEMPT = 'radik-call:394c4d77d5d04590bbff91f24ce2a80a'
BOUND_ACK_MODE = 'EXPLICIT_SELECTED_UNKNOWN_V02'


_PREPARED_READ_OBSERVER = ContextVar('radik_prepared_config_stage08_profile_py', default=None)

def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def owned(project, relative):
    project = Path(project)
    require(project.is_absolute() and project.resolve(strict=True) == project
        and type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/')),
        'stage08_owned_path')
    path = project
    for part in relative.split('/'):
        path /= part
        require(not path.is_symlink(), 'stage08_symlink')
    require(path.resolve().is_relative_to(project), 'stage08_owned_path')
    return path


def read(project, relative, cap=64 * 1024 * 1024):
    path = owned(project, relative)
    before = path.stat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        and before.st_size <= cap and len(raw) == before.st_size
        and identity(before) == identity(opened) == identity(after), 'stage08_regular_bound')
    prepared_observer = _PREPARED_READ_OBSERVER.get()
    if prepared_observer is not None:
        prepared_observer._observe_read(project, relative, raw)
    return raw


def reference(project, ref):
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}
        and re.fullmatch('[0-9a-f]{64}', ref['sha256'])
        and type(ref['size_bytes']) is int, 'stage08_reference_shape')
    raw = read(project, ref['path'])
    require(digest(raw) == ref['sha256'] and len(raw) == ref['size_bytes'], 'stage08_reference_changed')
    return json.loads(raw)


def verify_inventory(project, inventory_ref):
    inventory = reference(project, inventory_ref)
    require(type(inventory.get('files')) is list and 1 <= len(inventory['files']) <= 8192,
        'stage08_inventory_shape')
    seen = set()
    platform = Path('/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14')
    for item in inventory['files']:
        path = Path(item['path'])
        path = path if path.is_absolute() else Path(project)/path
        require(path not in seen and path.resolve(strict=True) == path and not path.is_symlink()
            and (path.is_relative_to(project) or path.is_relative_to(platform))
            and not set(path.parts).intersection(('private','.codex','.aws','Arena','arena')),
            'stage08_inventory_path')
        seen.add(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 64*1024*1024,
                'stage08_inventory_file_bound')
            raw = stream.read(info.st_size+1)
        require(len(raw) == info.st_size == item['size_bytes'] and digest(raw) == item['sha256'],
            'stage08_inventory_file_changed')
    return inventory


def load_profile(project, profile_ref, *, verify_sources=False):
    relative = profile_ref.get('path')
    historical = relative in HISTORICAL_MANIFESTS
    require(Path(project) == REAL_PROJECT and (relative == MANIFEST or historical),
        'stage08_profile_location')
    require(not historical or not verify_sources, 'stage08_historical_profile_not_current_authority')
    # Existing normal-operation records allow the size field to be omitted.
    raw = read(project, relative)
    require(digest(raw) == profile_ref.get('sha256')
        and (not historical or digest(raw) == HISTORICAL_MANIFESTS[relative])
        and ('size_bytes' not in profile_ref or profile_ref['size_bytes'] == len(raw)),
        'stage08_profile_changed')
    manifest = json.loads(raw)
    require(manifest.get('schema') == 'radik.stage08.profile.v01'
        and manifest.get('profile_id') == PROFILE
        and manifest.get('source_root') == CANDIDATE
        and manifest.get('state_root') == str(REAL_PROJECT)
        and manifest.get('task_state_path') == 'workspace/owner_documents/state/dynamic_tasks.json'
        and manifest.get('modes') == dict(COLD=3, MEMORY_ONLY=0, NATIVE_CONTINUE=0, INFORMATIONAL_DELTA=3),
        'stage08_profile_scope')
    source = reference(project, manifest['source_review_ref'])
    auth = reference(project, manifest['auth_source_review_ref'])
    admission = reference(project, manifest['source_admission_ref'])
    source_status = ('SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_CHECKS'
        if _ACTIVE is not None and _ACTIVE.mode in ('SOURCE', 'ISOLATED_NATIVE_SEAM') else
        'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION')
    reviewer = HISTORICAL_REVIEWERS.get(relative, HISTORICAL_REVIEWER) if historical else REVIEWER
    require(source.get('reviewer') == auth.get('reviewer') == reviewer
        and source.get('author') != reviewer and auth.get('author') != reviewer
        and source.get('status') in (source_status, 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION')
        and auth.get('status') == 'SOURCE_ACCEPTED_FOR_OWNER_AUTH_PREFLIGHT'
        and source.get('pins') == source.get('code_pins') == manifest['pins']
        and auth.get('pins') == manifest['auth_pins']
        and all(manifest['pins'].get(p) == h for p, h in auth['pins'].items())
        and digest(auth['pins']) == manifest['auth_source_identity_sha256']
        and source.get('transition_contract') == 'DYNAMIC_INFORMATIONAL_O_A_E_WORK_C_V28'
        and admission.get('schema') == 'radik.stage08.source_admission.v01'
        and admission.get('source_review_ref') == manifest['source_review_ref']
        and admission.get('owner_execution_allowed') is False
        and admission.get('production_SAVE_allowed') is False,
        'stage08_independent_source_admission')
    pins = manifest['pins']
    required = {CANDIDATE + '/' + p for p in ('config/launch.py', 'config/stage08_profile.py',
        'config/stage08_refresh.py', 'config/plan_auth_only.py',
        'config/application_profile_gate.py', 'app/stage08_entry.py', 'app/stage08_session.py',
        'app/stage08_effect.py', 'app/budget.py', 'app/runtime.py',
        'review/transport/direct_plan_gate.py')}
    require(type(pins) is dict and required <= set(pins) and len(pins) <= 4096,
        'stage08_source_closure')
    historical_inventory = reference(project, manifest['historical_source_inventory_ref'])
    require(type(historical_inventory.get('files')) is dict, 'stage08_historical_inventory')
    if verify_sources:
        for relative, pin in pins.items():
            require(digest(read(project, relative)) == pin, 'stage08_source_changed')
        for ref in historical_inventory['files'].values():
            require(digest(read(project, ref['path'])) == ref['sha256'], 'stage08_history_changed')
        verify_inventory(project, manifest['source_inventory_ref'])
    return dict(profile_ref={k: profile_ref[k] for k in ('path', 'sha256')},
        manifest=manifest, runtime_review=source, auth_review=auth, admission=admission,
        rehearsal_context=None, stage08=True)


@dataclass(frozen=True)
class Context:
    project: Path
    selected: dict
    owner_admission: dict
    admission_ref: dict
    lock_fd: int
    started_ns: int
    deadline_ns: int | None
    started_utc: int
    run_binding: str
    mode: str
    evidence_directory: str
    _key: object
    ack_receipt_ref: dict | None = None

    def __post_init__(self):
        require(self._key is _KEY, 'stage08_context_origin')
        object.__setattr__(self, '_selected_bytes', canonical(self.selected))

    @property
    def save_consent(self):
        return self.owner_admission['save_consent']

    @property
    def refresh_consent(self):
        return self.owner_admission.get('refresh_consent')

    @property
    def source_root(self):
        return self.project / CANDIDATE


def _lock(project, fd):
    require(type(fd) is int and fd >= 0, 'stage08_owner_lock_required')
    opened = os.fstat(fd)
    expected = owned(project, OWNER_LOCK).stat()
    require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1
        and (opened.st_dev, opened.st_ino) == (expected.st_dev, expected.st_ino),
        'stage08_owner_lock_identity')
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def validate_refresh_policy(project, selected, admission, consent):
    reference_value = admission.get('refresh_policy_ref')
    require(type(reference_value) is dict and reference_value == selected['manifest'].get('refresh_policy_ref')
        and type(consent) is str and re.fullmatch('[0-9a-f]{64}', consent)
        and admission.get('refresh_consent') == consent == reference_value.get('sha256'),
        'stage08_explicit_refresh_consent_required')
    relative = CANDIDATE + '/config/stage08_refresh.py'
    source = read(project, relative)
    require(digest(source) == selected['manifest']['pins'].get(relative), 'stage08_refresh_source_changed')
    module = types.ModuleType('stage08_shared_refresh_policy')
    module.__file__ = str(owned(project, relative))
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
    return module.read_policy(project, reference_value, owner_operation_id=admission['owner_operation_id'],
        operation_seconds=admission['limits']['operation_seconds'], consent=consent)


def validate_elapsed_limits(limits, *, admission_schema='radik.stage08.owner_admission.v01'):
    require(admission_schema in ('radik.stage08.owner_admission.v01',
        'radik.stage08.owner_admission.v02'), 'stage08_owner_limit_version')
    expected = dict(clock_mode='ELAPSED_ONLY', operation_seconds=None, native_seconds=None,
        early_checkpoint_seconds=None, semantic_idle_seconds=None,
        model_seconds=(6000 if admission_schema == 'radik.stage08.owner_admission.v02' else 600), cleanup_seconds=30)
    require(type(limits) is dict and limits == expected
        and type(limits['model_seconds']) is int and type(limits['cleanup_seconds']) is int,
        'stage08_owner_budget_bounds')


def elapsed_only(project):
    """Only an exact current exam or regular-v02 context omits local cutoffs."""
    context = current(project)
    if context is None or context.mode != 'OWNER' or context.owner_admission['limits'].get('clock_mode') != 'ELAPSED_ONLY':
        return False
    if context.owner_admission.get('session_mode') == 'INTERACTIVE':
        require(context.owner_admission.get('schema') == 'radik.stage08.regular_admission.v02',
            'stage08_regular_elapsed_admission')
        from config.stage08_regular import validate_elapsed_limits as regular_limits
        regular_limits(context.owner_admission['limits'])
    else:
        validate_elapsed_limits(context.owner_admission['limits'], admission_schema=context.owner_admission['schema'])
    require(context.deadline_ns is None, 'stage08_elapsed_clock_binding')
    require_eligible(project)
    return True


def _owner_ack_module(project, selected):
    """Load only exact reviewed ACK source; state inspection is stdlib-only."""
    relative = CANDIDATE + '/app/console_continuation.py'
    source = read(project, relative)
    require(digest(source) == selected['manifest']['pins'].get(relative), 'stage08_ACK_source_changed')
    module = types.ModuleType('stage08_shared_ack')
    module.__file__ = str(owned(project, relative))
    module.__package__ = 'app'
    exec(compile(source, module.__file__, 'exec', dont_inherit=True), module.__dict__)
    return module


def owner_ack_state(project, selected, admission, *, phase, receipt_ref=None):
    """Bind historical ACK origin separately from the latest closed predecessor."""
    require(phase in ('BEFORE_ACK', 'AFTER_ACK'), 'stage08_ACK_phase')
    if admission.get('ack_mode') == BOUND_ACK_MODE:
        proposal_ref, review_ref = admission.get('ack_proposal_ref'), admission.get('ack_review_ref')
        require(type(proposal_ref) is dict and type(review_ref) is dict
            and admission.get('ack_consent') == proposal_ref.get('sha256'), 'stage08_ACK_admission_binding')
        proposal = reference(project, proposal_ref)
        module = _owner_ack_module(project, selected)
        require(proposal.get('schema') == module.STAGE08_BOUND_PROPOSAL_VERSION
            and proposal.get('selected_attempt_id') == admission.get('ack_selected_attempt_id')
            and proposal.get('before_ledger_ref') == admission['baseline_console_ledger_ref']
            and proposal.get('before_task_state_ref') == admission['baseline_task_state_ref']
            and proposal.get('baseline_count') == admission['baseline_console_count']
            and proposal.get('baseline_unknown_count') == admission['baseline_unknown_count']
            and proposal.get('owner_reservation_ref') == admission['predecessor_reservation_ref']
            and proposal.get('owner_receipt_ref') == admission['predecessor_receipt_ref']
            and proposal.get('normal_closed_ref') == admission['predecessor_normal_closed_ref'],
            'stage08_bound_ACK_baseline_binding')
        arguments = dict(owner_operation_id=admission['owner_operation_id'], run_id=admission['run_id'],
            source_identity_sha256=digest(selected['manifest']['pins']),
            auth_source_identity_sha256=selected['manifest']['auth_source_identity_sha256'],
            profile_ref=admission['profile_ref'])
        if phase == 'BEFORE_ACK':
            require(receipt_ref is None, 'stage08_bound_ACK_entry_receipt_argument')
            state = module.stage08_bound_entry_state(project, proposal_ref, review_ref, **arguments)
        else:
            state = module.stage08_ack_state(project, proposal_ref, review_ref,
                phase='AFTER_ACK', receipt_ref=receipt_ref, **arguments)
        require(state['selected_attempt_id'] == admission['ack_selected_attempt_id']
            and state['counted'] == admission['baseline_console_count']
            and len(state['unknown_attempt_ids']) == admission['baseline_unknown_count']
            and state['active_attempt_id'] == (admission['ack_selected_attempt_id'] if state['phase'] == 'BEFORE_ACK' else None),
            'stage08_bound_ACK_state_binding')
        return state
    if admission.get('ack_mode') == 'ALREADY_ACKNOWLEDGED':
        require(admission.get('ack_selected_attempt_id') == ACK_ATTEMPT
            and admission.get('ack_consent') is None
            and (receipt_ref is None or receipt_ref == admission['ack_receipt_ref']),
            'stage08_existing_ACK_admission_binding')
        module = _owner_ack_module(project, selected)
        state = module.stage08_acknowledged_state(project, admission['ack_proposal_ref'],
            admission['ack_review_ref'], admission['ack_receipt_ref'],
            admission['baseline_console_ledger_ref'], admission['baseline_task_state_ref'])
        origin_fields = ('ack_origin_owner_operation_id', 'ack_origin_run_id')
        if any(key in admission for key in origin_fields):
            require(all(key in admission for key in origin_fields)
                and type(admission['ack_origin_owner_operation_id']) is str
                and re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',
                    admission['ack_origin_owner_operation_id'])
                and type(admission['ack_origin_run_id']) is str
                and re.fullmatch('[0-9a-f]{12}', admission['ack_origin_run_id'])
                and state['historical_owner_operation_id'] == admission['ack_origin_owner_operation_id']
                and state['historical_run_id'] == admission['ack_origin_run_id'],
                'stage08_existing_ACK_origin_binding')
        else:
            # Older admissions deliberately bound these two historical roles together.
            require(state['historical_owner_operation_id'] == admission['predecessor_operation_id'],
                'stage08_existing_ACK_state_binding')
        require(state['receipt_ref'] == admission['ack_receipt_ref']
            and state['historical_owner_operation_id'] != admission['owner_operation_id']
            and state['historical_run_id'] != admission['run_id']
            and state['counted'] == admission['baseline_console_count'] == 79
            and state['active_attempt_id'] is None
            and state['historical_operation_allowance_reused'] is False,
            'stage08_existing_ACK_state_binding')
        return state
    proposal_ref, review_ref = admission.get('ack_proposal_ref'), admission.get('ack_review_ref')
    require(type(proposal_ref) is dict and type(review_ref) is dict
        and admission.get('ack_selected_attempt_id') == ACK_ATTEMPT
        and admission.get('ack_consent') == proposal_ref.get('sha256'), 'stage08_ACK_admission_binding')
    proposal = reference(project, proposal_ref)
    reference(project, review_ref)
    require(proposal.get('before_ledger_ref') == admission['baseline_console_ledger_ref'],
        'stage08_ACK_baseline_binding')
    module = _owner_ack_module(project, selected)
    state = module.stage08_ack_state(project, proposal_ref, review_ref, phase=phase,
        owner_operation_id=admission['owner_operation_id'], run_id=admission['run_id'],
        source_identity_sha256=digest(selected['manifest']['pins']),
        auth_source_identity_sha256=selected['manifest']['auth_source_identity_sha256'],
        profile_ref=admission['profile_ref'], receipt_ref=receipt_ref)
    require(state['phase'] == phase and state['selected_attempt_id'] == ACK_ATTEMPT
        and state['counted'] == admission['baseline_console_count'] == 79
        and state['owner_operation_id'] == admission['owner_operation_id']
        and state['run_id'] == admission['run_id']
        and state['active_attempt_id'] == (ACK_ATTEMPT if phase == 'BEFORE_ACK' else None),
        'stage08_ACK_state_binding')
    return state


def apply_owner_ack(project, selected, admission, *, lock_fd, ack_unknown, ack_consent):
    """One explicit owner ACK after AUTH, before any Stage08 reservation."""
    _lock(project, lock_fd)
    require(admission.get('ack_mode') != 'ALREADY_ACKNOWLEDGED', 'stage08_ACK_already_recorded')
    require(ack_unknown == admission['ack_selected_attempt_id']
        and (admission.get('ack_mode') == BOUND_ACK_MODE or ack_unknown == ACK_ATTEMPT)
        and ack_consent == admission['ack_consent'] == admission['ack_proposal_ref']['sha256'],
        'stage08_explicit_ACK_consent_required')
    require(not owned(project, RESERVATION).exists(), 'stage08_ACK_before_owner_reservation')
    state = owner_ack_state(project, selected, admission, phase='BEFORE_ACK')
    require(state['phase'] == 'BEFORE_ACK', 'stage08_ACK_already_recorded')
    module = _owner_ack_module(project, selected)
    result = module.apply_typed(project, admission['ack_proposal_ref'],
        review_ref=admission['ack_review_ref'], owner_lock_fd=lock_fd,
        owner_operation_id=admission['owner_operation_id'], run_id=admission['run_id'],
        source_identity_sha256=digest(selected['manifest']['pins']),
        auth_source_identity_sha256=selected['manifest']['auth_source_identity_sha256'])
    receipt = result['receipt_ref']; raw = read(project, receipt['path'])
    require(digest(raw) == receipt['sha256'], 'stage08_ACK_generated_receipt_changed')
    exact_receipt = dict(path=receipt['path'], sha256=receipt['sha256'], size_bytes=len(raw))
    owner_ack_state(project, selected, admission, phase='AFTER_ACK', receipt_ref=exact_receipt)
    return exact_receipt


def validate_owner_admission(project, admission_ref, *, consent, refresh_consent=None,
        ledger_phase='BEFORE_ACK', ack_receipt_ref=None):
    """Canonical static owner gate shared by the parent and real child prepare.

The v02 command review requires owner_operation_id exactly. Historical v01
operation_id-only records remain evidence and cannot authorize this successor.
This function imports no application and creates no reservation or authority.
"""
    require(Path(project) == REAL_PROJECT and admission_ref.get('path') == ADMISSION,
        'stage08_owner_admission_path')
    admission = reference(project, admission_ref)
    compact = OPERATION.replace('-', '')
    review = reference(project, admission['command_review_ref'])
    require(review.get('schema') == 'radik.stage08.owner_command_review.v02'
        and review.get('owner_operation_id') == OPERATION and 'operation_id' not in review,
        'stage08_owner_command_identity')
    require(admission.get('schema') in ('radik.stage08.owner_admission.v01', 'radik.stage08.owner_admission.v02')
        and admission.get('status') == 'SOURCE_ADMITTED_FOR_EXPLICIT_OWNER_COMMAND'
        and admission.get('owner_operation_id') == OPERATION and admission.get('run_id') == RUN_ID
        and admission.get('session_mode', 'EXAM_INPUT') == 'EXAM_INPUT'
        and admission.get('source_preparation_executes_owner') is False
        and admission.get('automatic_retry') is False
        and all(type(admission.get(key)) is int and admission[key] == value
            for key, value in (('max_model_attempts', 9), ('max_E', 1), ('max_successful_SAVE', 1)))
        and type(consent) is str and re.fullmatch('[0-9a-f]{64}', consent)
        and admission.get('save_consent') == consent == admission.get('save_scope_ref', {}).get('sha256'),
        'stage08_owner_admission_scope')
    workspace = 'workspace/stage08_' + compact
    require(admission.get('evidence_directory') == 'review/stage08_full_minimal_stand_passage/v01/owner_actual/' + compact
        and admission.get('terminal_directory') == 'review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/' + compact
        and admission.get('peer_directory') == workspace + '/peer'
        and admission.get('save_root_id') == 'root:radik:stage08:' + compact,
        'stage08_owner_resource_binding')
    limits = admission['limits']
    validate_elapsed_limits(limits, admission_schema=admission['schema'])
    scope = reference(project, admission['save_scope_ref'])
    require(admission['save_scope_ref']['path'] == 'review/stage08_full_minimal_stand_passage/v01/save_scope_successor_21.json'
        and scope == dict(schema='radik.stage08.single_save_scope.v02', mode='OWNER_STAGE08',
            operation_id=compact, root_id=admission['save_root_id'], output_directory=workspace + '/output',
            target='accepted_live_' + RUN_ID + '.txt', quota_directory='state/stage08_save_operations/' + compact,
            material_type='text/plain; charset=utf-8', max_bytes=262144,
            adapter_id='mock_adapter:radik_owned_output', validity_basis='CURRENT_ACCEPTED_RESULT_AND_ISSUERS',
            maximum_dispatch_attempts=1, overwrite=False, automatic_retry=False),
        'stage08_owner_exact_SAVE_scope')
    selected = load_profile(project, admission['profile_ref'], verify_sources=True)
    validate_refresh_policy(project, selected, admission, refresh_consent)
    require(review.get('schema') == 'radik.stage08.owner_command_review.v02'
        and review.get('reviewer') == REVIEWER and type(review.get('author')) is str
        and bool(review['author'].strip()) and review['author'] != REVIEWER
        and review.get('status') == 'STAGE08_OWNER_COMMAND_SOURCE_READY'
        and review.get('owner_operation_id') == OPERATION and 'operation_id' not in review
        and review.get('admission_path') == admission_ref['path']
        and review.get('profile_ref') == admission['profile_ref']
        and review.get('source_review_ref') == selected['manifest']['source_review_ref']
        and review.get('auth_source_review_ref') == selected['manifest']['auth_source_review_ref']
        and review.get('limits') == limits
        and all(review.get(key) == admission[key] for key in
            ('max_model_attempts', 'max_E', 'max_successful_SAVE', 'save_consent', 'save_scope_ref', 'return_review_ref',
                'refresh_policy_ref', 'refresh_consent', 'ack_proposal_ref', 'ack_review_ref',
                'ack_selected_attempt_id', 'ack_consent'))
        and all(review.get(key) == admission.get(key) for key in
            ('ack_mode', 'ack_receipt_ref', 'baseline_task_state_ref', 'predecessor_normal_closed_ref',
                'ack_origin_owner_operation_id', 'ack_origin_run_id', 'baseline_unknown_count'))
        and review.get('automatic_retry') is False and review.get('AUTH_refresh_allowed') == dict(
            policy_ref=admission['refresh_policy_ref'], maximum_refresh_attempts=2, maximum_refresh_seconds=60,
            within_existing_operation_deadline=False, operation_clock_mode='ELAPSED_ONLY',
            before_owner_reservation=True, shared_parent_child_allowance=True)
        and review.get('owner_admission_binding_sha256') == digest({k: v for k, v in admission.items()
            if k != 'command_review_ref'}), 'stage08_owner_command_independent_review')
    predecessor = admission.get('predecessor_operation_id')
    require(type(predecessor) is str and re.fullmatch(
        '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', predecessor)
        and predecessor != OPERATION, 'stage08_predecessor_identity')
    predecessor_compact = predecessor.replace('-', '')
    receipt_ref = admission['predecessor_receipt_ref']
    reservation_ref = admission['predecessor_reservation_ref']
    require(receipt_ref['path'] == 'review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/'
            + predecessor_compact + '/receipt.json'
        and reservation_ref['path'] == 'state/stage08_operations/' + predecessor_compact + '.json',
        'stage08_predecessor_reference_scope')
    receipt = reference(project, receipt_ref)
    reservation = reference(project, reservation_ref)
    require(reservation.get('state') == 'CLOSED' and reservation.get('receipt_ref') == receipt_ref
        and reservation.get('retry_allowed') is False
        and receipt.get('automatic_retry') is False and receipt.get('first_failure') is not None,
        'stage08_predecessor_failed_history_required')
    if admission.get('ack_mode') in ('ALREADY_ACKNOWLEDGED', BOUND_ACK_MODE):
        closed_ref = admission['predecessor_normal_closed_ref']
        require(closed_ref['path'] == 'state/normal_operations/' + predecessor_compact + '.json.closed',
            'stage08_predecessor_normal_close_path')
        closed = reference(project, closed_ref)
        require(closed.get('schema') == 'radik.normal_operation_close.v01'
            and closed.get('owner_operation_id') == predecessor
            and closed.get('run_id') == predecessor_compact[:12]
            and closed.get('disposition') == 'FAILED_OR_UNKNOWN'
            and closed.get('counted') == admission['baseline_console_count']
            and closed.get('active_attempt_id') == (admission['ack_selected_attempt_id']
                if admission.get('ack_mode') == BOUND_ACK_MODE else None)
            and closed.get('operation_ref', {}).get('path') == 'state/normal_operations/' + predecessor_compact + '.json',
            'stage08_predecessor_normal_close_required')
        opening_raw = read(project, closed['operation_ref']['path'])
        opening = json.loads(opening_raw)
        require(digest(opening_raw) == closed['operation_ref']['sha256']
            and opening.get('owner_operation_id') == predecessor
            and opening.get('run_id') == predecessor_compact[:12], 'stage08_predecessor_normal_opening_changed')
    before = reference(project, admission['baseline_console_ledger_ref'])
    bound_ack = admission.get('ack_mode') == BOUND_ACK_MODE
    require(admission.get('ack_mode') in (None, 'ALREADY_ACKNOWLEDGED', BOUND_ACK_MODE)
        and type(admission['baseline_console_count']) is int
        and len(before['attempts']) == admission['baseline_console_count']
        and (admission['baseline_console_count'] > 0 and type(admission['baseline_unknown_count']) is int
            and admission['baseline_unknown_count'] > 0
            and sum(row['outcome'] == 'UNKNOWN' for row in before['attempts']) == admission['baseline_unknown_count']
            if bound_ack else admission['baseline_console_count'] == 79)
        and before['active_attempt_id'] == (admission['ack_selected_attempt_id'] if bound_ack else
            None if admission.get('ack_mode') == 'ALREADY_ACKNOWLEDGED' else ACK_ATTEMPT),
        'stage08_owner_before_ACK_baseline')
    owner_ack_state(project, selected, admission, phase=ledger_phase, receipt_ref=ack_receipt_ref)
    require(not owned(project, 'state/normal_session_active.json').exists(), 'stage08_owner_active_operation')
    return admission, selected


def prepare(admission_ref, *, consent, lock_fd, started_ns, deadline_ns, started_utc, run_binding,
        refresh_consent=None, ack_unknown=None, ack_consent=None, ack_receipt_ref=None,
        regular=False):
    """Bind explicit owner arguments after the bootstrap pins have been checked."""
    global _ACTIVE
    require(_ACTIVE is None and type(regular) is bool
        and (regular or admission_ref.get('path') == ADMISSION)
        and type(consent) is str and re.fullmatch('[0-9a-f]{64}', consent),
        'stage08_explicit_owner_consent_required')
    admission = reference(REAL_PROJECT, admission_ref)
    regular_binding = None
    if regular:
        require(refresh_consent is None and ack_unknown is None and ack_consent is None
            and ack_receipt_ref is None, 'stage08_regular_refresh_or_ACK_not_admitted')
        from config.stage08_regular import validate
        regular_binding = validate(admission, admission_ref,
            read_ref=lambda ref: reference(REAL_PROJECT, ref), read_bytes=lambda name: read(REAL_PROJECT, name),
            now=int(time.time()))
    require(admission.get('save_consent') == consent
        and admission['save_scope_ref']['sha256'] == consent, 'stage08_current_SAVE_consent')
    reference(REAL_PROJECT, admission['save_scope_ref'])
    if regular:
        selected = load_profile(REAL_PROJECT, admission['profile_ref'], verify_sources=True)
        review = reference(REAL_PROJECT, admission['command_review_ref'])
        require(review.get('source_review_ref') == selected['manifest']['source_review_ref'],
            'stage08_regular_source_review_binding')
    else:
        if admission.get('ack_mode') == 'ALREADY_ACKNOWLEDGED':
            require(ack_unknown is None and ack_consent is None
                and ack_receipt_ref == admission.get('ack_receipt_ref'),
                'stage08_child_existing_ACK_required')
        else:
            require(ack_unknown == admission.get('ack_selected_attempt_id')
                and (admission.get('ack_mode') == BOUND_ACK_MODE or ack_unknown == ACK_ATTEMPT)
                and ack_consent == admission.get('ack_consent')
                and type(ack_receipt_ref) is dict, 'stage08_child_explicit_ACK_required')
        admission, selected = validate_owner_admission(REAL_PROJECT, admission_ref, consent=consent,
            refresh_consent=refresh_consent, ledger_phase='AFTER_ACK', ack_receipt_ref=ack_receipt_ref)
    limits = admission['limits']
    regular_elapsed = regular and admission.get('schema') == 'radik.stage08.regular_admission.v02'
    if regular_elapsed:
        from config.stage08_regular import validate_elapsed_limits as regular_limits
        regular_limits(limits)
    elif regular:
        require(0 < limits['operation_seconds'] <= 7800 and 0 < limits['native_seconds'] <= 3600
            and 0 < limits['model_seconds'] <= 600 and limits['cleanup_seconds'] == 30,
            'stage08_owner_budget_bounds')
    else:
        validate_elapsed_limits(limits, admission_schema=admission['schema'])
    now = time.monotonic_ns()
    clock_valid = (type(deadline_ns) is int and deadline_ns == started_ns + int(limits['operation_seconds'] * 1e9)
        and now < deadline_ns) if regular and not regular_elapsed and type(started_ns) is int else \
            deadline_ns is None and (not regular or regular_elapsed)
    require(type(started_ns) is int and type(started_utc) is int
        and clock_valid and started_ns <= now
        and abs((time.time() - started_utc) - (now - started_ns) / 1e9) < 5
        and re.fullmatch('[0-9a-f]{64}', run_binding), 'stage08_owner_clock')
    _lock(REAL_PROJECT, lock_fd)
    reservation = json.loads(read(REAL_PROJECT,
        RESERVATION if regular_binding is None else regular_binding['reservation']))
    require(reservation.get('admission_ref') == admission_ref
        and reservation.get('run_binding') == run_binding
        and reservation.get('state') == 'RESERVED'
        and reservation.get('operation_started_ns') == started_ns
        and (regular or reservation.get('ack_receipt_ref') == ack_receipt_ref),
        'stage08_consumed_reservation_required')
    _ACTIVE = Context(REAL_PROJECT, selected, admission, admission_ref, lock_fd,
        started_ns, deadline_ns, started_utc, run_binding, 'OWNER', admission['evidence_directory'], _KEY,
        ack_receipt_ref)
    require_eligible(REAL_PROJECT)
    return _ACTIVE


def current(project=None):
    if _ACTIVE is None:
        return None
    require(_ACTIVE._key is _KEY and (project is None or Path(project) == _ACTIVE.project),
        'stage08_context_project')
    return _ACTIVE


def project_for_sources(default):
    return Path(default) if _ACTIVE is None else _ACTIVE.project


def selected(project):
    context = current(project)
    if context is None:
        return None
    require(canonical(context.selected) == context._selected_bytes,
        'stage08_selected_material_changed')
    # The accepted source graph is process-local material, not current power.
    # Ordinary getters do not rehash the interpreter installation. Transport
    # calls verify_selected_sources before preparing an external request.
    return json.loads(context._selected_bytes)


def verify_selected_sources(project):
    context = current(project)
    if context is None:
        return None
    value = load_profile(project, context.selected['profile_ref'], verify_sources=True)
    require(canonical(value) == context._selected_bytes, 'stage08_selected_material_changed')
    return value


def current_owner_use(project):
    """Fresh mutable owner boundary; historical admission is checked separately.

    This does not select sources or validate a task. Its only consumer is the
    no-network final AUTH read after a genuinely prepared, reserved request.
    """
    context = current(project)
    require(context is not None and context.mode == 'OWNER'
        and context.owner_admission.get('session_mode','EXAM_INPUT') == 'EXAM_INPUT',
        'stage08_current_owner_context_required')
    require(context.deadline_ns is None and context.owner_admission['limits'].get('clock_mode') == 'ELAPSED_ONLY'
        or type(context.deadline_ns) is int and time.monotonic_ns() < context.deadline_ns,
        'stage08_current_owner_context_required')
    _lock(project, context.lock_fd)
    require(reference(project, context.admission_ref) == context.owner_admission,
        'stage08_owner_admission_changed')
    reservation = json.loads(read(project, RESERVATION))
    require(reservation.get('state') == 'RESERVED'
        and reservation.get('admission_ref') == context.admission_ref
        and reservation.get('run_binding') == context.run_binding
        and reservation.get('operation_started_ns') == context.started_ns
        and reservation.get('ack_receipt_ref') == context.ack_receipt_ref,
        'stage08_owner_current_reservation')
    return context


def require_eligible(project):
    context = current(project)
    require(context is not None and context.mode == 'OWNER'
        and (context.deadline_ns is None and context.owner_admission['limits'].get('clock_mode') == 'ELAPSED_ONLY'
            or type(context.deadline_ns) is int and time.monotonic_ns() < context.deadline_ns),
        'stage08_current_owner_context_required')
    _lock(project, context.lock_fd)
    if context.owner_admission.get('session_mode') == 'INTERACTIVE':
        from config.stage08_regular import validate
        require(reference(project, context.admission_ref) == context.owner_admission,
            'stage08_regular_admission_changed')
        binding = validate(context.owner_admission, context.admission_ref,
            read_ref=lambda ref: reference(project, ref), read_bytes=lambda name: read(project, name), now=int(time.time()),
            expected_profile_ref=context.owner_admission['profile_ref'])
        reservation = json.loads(read(project, binding['reservation']))
        require(reservation.get('state') == 'RESERVED' and reservation.get('admission_ref') == context.admission_ref
            and reservation.get('run_binding') == context.run_binding
            and reservation.get('operation_started_ns') == context.started_ns,
            'stage08_regular_current_reservation')
    else:
        require(reference(project, context.admission_ref) == context.owner_admission,
            'stage08_owner_admission_changed')
        validate_refresh_policy(project, context.selected, context.owner_admission, context.refresh_consent)
        reservation = json.loads(read(project, RESERVATION))
        require(reservation.get('state') == 'RESERVED' and reservation.get('admission_ref') == context.admission_ref
            and reservation.get('run_binding') == context.run_binding
            and reservation.get('operation_started_ns') == context.started_ns
            and type(context.ack_receipt_ref) is dict
            and reservation.get('ack_receipt_ref') == context.ack_receipt_ref,
            'stage08_owner_current_reservation')
        # Exact admitted row/task equality was checked before the child opened its
        # operation. Later task/model writes are checked by normal-session and
        # task-budget history; the ACK receipt itself stays immutable.
        reference(project, context.ack_receipt_ref)
        if context.owner_admission.get('ack_mode') == 'ALREADY_ACKNOWLEDGED':
            admission = context.owner_admission
            _owner_ack_module(project, context.selected).stage08_acknowledged_state(project,
                admission['ack_proposal_ref'], admission['ack_review_ref'], context.ack_receipt_ref,
                admission['baseline_console_ledger_ref'], admission['baseline_task_state_ref'], ongoing=True)
        elif context.owner_admission.get('ack_mode') == BOUND_ACK_MODE:
            admission = context.owner_admission
            _owner_ack_module(project, context.selected).stage08_bound_ongoing_state(project,
                admission['ack_proposal_ref'], admission['ack_review_ref'], context.ack_receipt_ref,
                admission['baseline_console_ledger_ref'], admission['baseline_task_state_ref'])
    for ref in context.owner_admission['preserved_guard_refs']:
        raw = read(project, ref['path'])
        require(digest(raw) == ref['sha256'] and len(raw) == ref['size_bytes'],
            'stage08_preserved_guard_changed')
    return context.owner_admission


def prepare_source(grant_ref):
    """Read-only live inputs and isolated outputs, never a forged owner context."""
    global _ACTIVE
    require(_ACTIVE is None, 'stage08_context_already_selected')
    grant = reference(REAL_PROJECT, grant_ref)
    require(grant.get('schema') == 'radik.stage08.isolated_route_grant.v01'
        and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_ROUTE_CHECK'
        and grant.get('AUTH_model_Work_E_SAVE_allowed') is False
        and grant.get('production_state_writes_allowed') is False
        and grant.get('stop_boundary') == 'BEFORE_PLAN_AUTH_CONSTRUCTOR'
        and 0 < grant.get('max_wall_seconds', 0) <= 300,
        'stage08_source_route_grant')
    output = grant['evidence_directory']
    require(output.startswith('review/stage08_full_minimal_stand_passage/isolated/')
        and not owned(REAL_PROJECT, output).exists(), 'stage08_source_output_scope')
    for relative, expected in grant['pins'].items():
        require(digest(read(REAL_PROJECT, relative)) == expected, 'stage08_source_grant_pin_changed')
    started = time.monotonic_ns()
    # Establish SOURCE identity before the common manifest reader. Eligibility
    # always refuses this mode, including direct PlanAuth construction.
    _ACTIVE = Context(REAL_PROJECT, {}, {}, grant_ref, -1, started,
        started + int(grant['max_wall_seconds'] * 1e9), int(time.time()),
        digest(dict(grant_ref=grant_ref, started_ns=started)), 'SOURCE', output, _KEY)
    selected = load_profile(REAL_PROJECT, grant['profile_ref'], verify_sources=True)
    require(selected['manifest']['pins'] == grant['pins'], 'stage08_source_route_exact_profile')
    admission = reference(REAL_PROJECT, grant['owner_admission_ref'])
    # SOURCE exercises the proposed limits and source bindings. It does not
    # consume the owner admission or require a fabricated command-ready verdict.
    require(admission['profile_ref'] == grant['profile_ref'], 'stage08_source_owner_profile_changed')
    _ACTIVE = Context(REAL_PROJECT, selected, admission, grant_ref, -1, started,
        None if admission['limits'].get('clock_mode') == 'ELAPSED_ONLY' else
        started + int(admission['limits']['operation_seconds'] * 1e9), int(time.time()),
        _ACTIVE.run_binding, 'SOURCE', output, _KEY)
    return _ACTIVE, grant


def prepare_seam(grant_ref):
    """A separately reviewed native fixture; it can never become an owner scope."""
    global _ACTIVE
    require(_ACTIVE is None, 'stage08_context_already_selected')
    grant = reference(REAL_PROJECT, grant_ref)
    fixture = grant.get('fixture_id')
    require(grant.get('schema') == 'radik.stage08.isolated_seam_grant.v01'
        and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_SEAM_CHECK'
        and grant.get('AUTH_model_full_E_production_SAVE_owner_actual_allowed') is False
        and grant.get('production_state_writes_allowed') is False
        and fixture in ('EFFECT', 'PEER', 'U3', 'REPLAY', 'ROUTE')
        and grant.get('native_Work_allowed') is (fixture in ('EFFECT', 'PEER', 'U3'))
        and grant.get('isolated_file_effect_allowed') is (fixture == 'EFFECT')
        and 0 < grant.get('max_wall_seconds', 0) <= 300, 'stage08_seam_grant')
    output = grant['evidence_directory']
    require(output.startswith('review/stage08_full_minimal_stand_passage/isolated/')
        and not owned(REAL_PROJECT, output).exists(), 'stage08_source_output_scope')
    for relative, expected in grant['pins'].items():
        require(digest(read(REAL_PROJECT, relative)) == expected, 'stage08_source_grant_pin_changed')
    started = time.monotonic_ns()
    _ACTIVE = Context(REAL_PROJECT, {}, {}, grant_ref, -1, started,
        started + int(grant['max_wall_seconds'] * 1e9), int(time.time()),
        digest(dict(grant_ref=grant_ref, started_ns=started)), 'ISOLATED_NATIVE_SEAM', output, _KEY)
    selected = load_profile(REAL_PROJECT, grant['profile_ref'], verify_sources=True)
    admission = reference(REAL_PROJECT, grant['owner_admission_ref'])
    require(selected['manifest']['pins'] == grant['pins']
        and admission['profile_ref'] == grant['profile_ref'], 'stage08_seam_exact_profile')
    _ACTIVE = Context(REAL_PROJECT, selected, admission, grant_ref, -1, started,
        _ACTIVE.deadline_ns, _ACTIVE.started_utc, _ACTIVE.run_binding,
        'ISOLATED_NATIVE_SEAM', output, _KEY)
    return _ACTIVE, grant


def reserve_model(project, ledger, operation):
    context = current(project)
    if context is None:
        return
    require_eligible(project)
    before = reference(project, context.owner_admission['baseline_console_ledger_ref'])
    validate_model_allowance(ledger, before, operation,
        baseline_count=context.owner_admission['baseline_console_count'],
        owner_operation_id=context.owner_admission['owner_operation_id'],
        run_id=context.owner_admission['run_id'])


def validate_model_allowance(ledger, before, operation, *, baseline_count,
        owner_operation_id=OPERATION, run_id=RUN_ID):
    """Pure additional ceiling; normal ledger/round validation remains mandatory."""
    require(operation == dict(owner_operation_id=owner_operation_id, run_id=run_id)
        and ledger['attempts'][:len(before['attempts'])] == before['attempts']
        and len(before['attempts']) == baseline_count
        and 0 <= len(ledger['attempts']) - len(before['attempts']) < 9
        and all(row.get('owner_operation_id') == owner_operation_id and row.get('run_id') == run_id
            for row in ledger['attempts'][len(before['attempts']):]), 'stage08_model_operation_budget')
