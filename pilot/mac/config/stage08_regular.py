"""Pure admission checks for a future finite ordinary Stage08 operation.

Acceptance establishes applicability of the source profile, not permission to
run it. Each ordinary operation needs a separate current reviewed admission,
fresh identity, explicit SAVE consent, unchanged ledger baseline and reservation.
This module creates no authority records and performs no application imports.
"""
import hashlib
import json
import re
import contextlib
from contextvars import ContextVar
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import stat
import threading
import time

EXAM_ID = 'e6eb5722d4734cbebac45e068fc67273'
REVIEWER = '/root/source52_contract_reviewer'


def require(value, code):
    if not value:
        raise ValueError(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def identity(admission):
    operation = admission.get('owner_operation_id')
    require(type(operation) is str and re.fullmatch(
        '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', operation),
        'stage08_regular_operation_identity')
    compact = operation.replace('-', '')
    require(compact != EXAM_ID and admission.get('run_id') == compact[:12],
        'stage08_regular_fresh_identity')
    return dict(operation_id=operation, compact_id=compact, run_id=compact[:12],
        reservation='state/stage08_operations/' + compact + '.json',
        workspace='workspace/stage08_' + compact, session_mode='INTERACTIVE')


def validate_elapsed_limits(limits):
    expected = dict(clock_mode='ELAPSED_ONLY', operation_seconds=None, native_seconds=None,
        early_checkpoint_seconds=None, semantic_idle_seconds=None, model_seconds=6000, cleanup_seconds=30)
    require(type(limits) is dict and limits == expected
        and type(limits['model_seconds']) is int and type(limits['cleanup_seconds']) is int,
        'stage08_regular_elapsed_limits')


APPLICABILITY_PROFILE = 'ACTUAL25_CURRENT_SOURCE_APPLICABILITY_V01'
PREVIEW_PROFILE = 'LOCAL_INTERACTIVE_PREVIEW_V01'
PREVIEW_SCHEMA = 'radik.stage08.regular_admission.v03'


def is_preview(admission):
    if admission.get('schema') == 'radik.stage08.regular_admission.v04':
        require(admission.get('interaction_profile') == PREVIEW_PROFILE,
            'pilot_input_profile')
        return True
    selected = admission.get('schema') == PREVIEW_SCHEMA
    require(admission.get('interaction_profile') == PREVIEW_PROFILE if selected
        else 'interaction_profile' not in admission, 'preview_input_profile')
    return selected


def validate_input_scope(admission, selected, read_ref):
    reference = _dependency_ref(admission.get('input_scope_ref'))
    scope = read_ref(reference)
    exhibition = scope.get('schema') == 'radik.exhibition.input_scope.v01'
    if exhibition:
        require(admission.get('schema')=='radik.stage08.regular_admission.v04' and type(admission.get('max_model_attempts')) is int and 3<=admission['max_model_attempts']<=666,'exhibition_operation_scope')
    require(set(scope) == {'schema', 'profile', 'operation_id', 'source_root',
        'profiles', 'max_sources', 'max_source_bytes', 'max_goal_bytes',
        'max_criterion_bytes', 'max_candidate_bytes', 'maximum_model_attempts',
        'maximum_task_model_attempts', 'E_allowed', 'SAVE_allowed', 'automatic_retry',
        'source_identity', 'submission_required'}
        and (exhibition or scope['schema'] == 'radik.local_preview.input_scope.v01')
        and scope['profile'] == PREVIEW_PROFILE
        and scope['operation_id'] == selected['compact_id']
        and reference['path'] == 'state/stage08_preview_scopes/' + selected['compact_id'] + '.json'
        and admission.get('input_consent') == reference['sha256']
        and scope['source_root'] == 'workspace/local_preview_materials'
        and scope['profiles'] == ['compare', 'explain', 'verify']
        and all(type(scope[name]) is int and scope[name] == value for name, value in
            (('max_sources', 4), ('max_source_bytes', 16384), ('max_goal_bytes', 2048),
             ('max_criterion_bytes', 2048), ('max_candidate_bytes', 4096),
             ('maximum_model_attempts', admission['max_model_attempts'] if exhibition else 9), ('maximum_task_model_attempts', 3)))
        and scope['E_allowed'] is False and scope['SAVE_allowed'] is False
        and scope['automatic_retry'] is False and scope['submission_required'] is True
        and scope['source_identity'] == 'PATH_AND_EXACT_UTF8_HASH_V01'
        and not any(key in admission for key in ('save_consent', 'save_scope_ref', 'save_root_id', 'input_catalog_ref')),
        'preview_exact_input_scope')
    return scope

_AUTH_KEY = object()
_AUTH_PREFLIGHT = ContextVar('radik_current_regular_AUTH_preflight', default=None)


@dataclass(frozen=True)
class _AuthPreflight:
    project: Path
    admission_ref_bytes: bytes
    lock_fd: int
    process_id: int
    thread_id: int
    key: object


def _auth_scope_identity(project, scope):
    """A locator under a held lock, never a cached eligibility decision."""
    require(type(scope) is _AuthPreflight and scope.key is _AUTH_KEY
        and scope.project == Path(project) and scope.process_id == os.getpid()
        and scope.thread_id == threading.get_ident() and type(scope.lock_fd) is int
        and scope.lock_fd >= 0, 'stage08_regular_AUTH_scope_origin')
    from config import stage08_profile as profile
    require(Path(project) == profile.REAL_PROJECT and profile.current(project) is None,
        'stage08_regular_AUTH_no_operation_context')
    observed = os.fstat(scope.lock_fd)
    named = profile.owned(project, profile.OWNER_LOCK).lstat()
    require(stat.S_ISREG(observed.st_mode) and observed.st_nlink == named.st_nlink == 1
        and (observed.st_dev, observed.st_ino) == (named.st_dev, named.st_ino),
        'stage08_regular_AUTH_named_lock')
    # A second open description must be excluded by the original exclusive
    # lock. Do not silently reacquire a lock released by a callback.
    probe = os.open(profile.owned(project, profile.OWNER_LOCK), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        held = False
        try:
            fcntl.flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            held = True
        require(held, 'stage08_regular_AUTH_lock_released')
        profile._lock(project, scope.lock_fd)
    finally:
        os.close(probe)
    return profile


def _fresh_auth_source(project, scope, *, verify_sources):
    profile = _auth_scope_identity(project, scope)
    reference = json.loads(scope.admission_ref_bytes)
    admission = profile.reference(project, reference)
    require(qualified_applicability(admission), 'stage08_regular_AUTH_qualified_admission')
    binding = validate(admission, reference, read_ref=lambda row: profile.reference(project, row),
        read_bytes=lambda name: profile.read(project, name), now=int(time.time()))
    selected = profile.load_profile(project, admission['profile_ref'], verify_sources=verify_sources)
    require(profile.read(project, 'state/console_model_turns.json')
            == profile.read(project, admission['baseline_console_ledger_ref']['path'])
        and profile.read(project, 'workspace/owner_documents/state/dynamic_tasks.json')
            == profile.read(project, admission['baseline_task_state_ref']['path'])
        and not profile.owned(project, 'state/normal_session_active.json').exists()
        and not profile.owned(project, 'state/normal_session_active.json').is_symlink(),
        'stage08_regular_AUTH_current_baseline')
    for name in (binding['reservation'], binding['workspace'], admission['terminal_directory'],
            admission['evidence_directory'], 'state/stage08_save_operations/' + binding['compact_id']):
        path = profile.owned(project, name)
        require(not path.exists() and not path.is_symlink(), 'stage08_regular_AUTH_consumed_admission')
    return selected


def auth_preflight_active():
    return _AUTH_PREFLIGHT.get() is not None


def require_auth_preflight(project, action):
    require(action == 'AUTH', 'stage08_regular_AUTH_only_action')
    return _fresh_auth_source(project, _AUTH_PREFLIGHT.get(), verify_sources=True)


def auth_preflight_manifest(project):
    """Current checked locator for historical custody, not authorization."""
    scope = _AUTH_PREFLIGHT.get()
    if scope is None:
        return None
    profile = _auth_scope_identity(project, scope)
    admission = profile.reference(project, json.loads(scope.admission_ref_bytes))
    require(qualified_applicability(admission), 'stage08_regular_AUTH_qualified_admission')
    return profile.reference(project, admission['profile_ref'])


@contextlib.contextmanager
def auth_preflight(project, admission_ref, *, lock_fd):
    require(_AUTH_PREFLIGHT.get() is None, 'stage08_regular_AUTH_scope_nested')
    reference = _dependency_ref(admission_ref)
    scope = _AuthPreflight(Path(project), json.dumps(reference, sort_keys=True,
        separators=(',', ':')).encode(), lock_fd, os.getpid(), threading.get_ident(), _AUTH_KEY)
    _fresh_auth_source(project, scope, verify_sources=True)
    token = _AUTH_PREFLIGHT.set(scope)
    primary = None
    try:
        yield scope
        _fresh_auth_source(project, scope, verify_sources=True)
    except BaseException as error:
        primary = error
        raise
    finally:
        # No scope survives cancellation, a failed callback, or a normal exit.
        try:
            if primary is not None:
                try:
                    _fresh_auth_source(project, scope, verify_sources=True)
                except BaseException:
                    try:
                        primary.add_note('stage08_regular_AUTH_exit_revalidation_failed')
                    except BaseException:
                        pass
        finally:
            _AUTH_PREFLIGHT.reset(token)


def qualified_applicability(admission):
    value = admission.get('applicability_profile')
    if value is None:
        require('current_source_applicability_ref' not in admission,
            'stage08_regular_unqualified_applicability')
        return False
    require(value == APPLICABILITY_PROFILE
        and admission.get('schema') in ('radik.stage08.regular_admission.v02', PREVIEW_SCHEMA),
        'stage08_regular_applicability_profile')
    return True


def _dependency_ref(value):
    require(type(value) is dict and set(value) == {'path', 'sha256', 'size_bytes'}
        and type(value['path']) is str and value['path'] and not value['path'].startswith('/')
        and '\\' not in value['path'] and all(p not in ('', '.', '..') for p in value['path'].split('/'))
        and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256'])
        and type(value['size_bytes']) is int and value['size_bytes'] >= 0,
        'stage08_regular_dependency_reference')
    return dict(value)


def current_dependency_refs(admission, manifest):
    """Closed current consumer roots; old archive bodies are not hot guards.

    Source/profile/schema, accepted historical basis and exact selected inputs
    remain bound. Actual ledger/round/task/source/Root/AUTH/revocation decisions
    are checked fresh by their consumers; these descriptors do not cache them.
    Command review joins the admission excluding its own field and therefore is
    deliberately not inserted into this admission's guard vector.
    """
    require(qualified_applicability(admission) and type(manifest) is dict,
        'stage08_regular_qualified_dependencies')
    preview = is_preview(admission)
    rows = {}
    admission_fields = ('profile_ref', 'actual_acceptance_ref', 'current_source_applicability_ref',
        'baseline_console_ledger_ref', 'baseline_task_state_ref', 'input_scope_ref') if preview else None
    for owner, fields in ((admission, admission_fields or ('profile_ref', 'actual_acceptance_ref',
            'current_source_applicability_ref', 'baseline_console_ledger_ref',
            'baseline_task_state_ref', 'save_scope_ref', 'input_catalog_ref')),
            (manifest, ('source_review_ref', 'auth_source_review_ref', 'source_admission_ref',
            'auth_only_review_ref', 'source_inventory_ref', 'worker_manifest_ref',
            'historical_source_inventory_ref', 'native_observer_type_inventory_ref'))):
        for field in fields:
            row = _dependency_ref(owner.get(field))
            require(row['path'] not in rows or rows[row['path']] == row,
                'stage08_regular_dependency_conflict')
            rows[row['path']] = row
    return [rows[name] for name in sorted(rows)]


def _current_applicability(admission, accepted, read_ref):
    manifest = read_ref(admission['profile_ref'])
    proof = read_ref(_dependency_ref(admission['current_source_applicability_ref']))
    require(proof.get('schema') == 'radik.stage08.current_source_applicability.v01'
        and proof.get('status') == 'ACCEPTED_CURRENT_SOURCE_APPLICABILITY'
        and proof.get('reviewer') == REVIEWER and type(proof.get('author')) is str
        and proof['author'].strip() and proof['author'] != REVIEWER
        and proof.get('historical_acceptance_ref') == admission['actual_acceptance_ref']
        and proof.get('accepted_profile_ref') == accepted.get('profile_ref')
        and proof.get('accepted_actual_source_identity_sha256') == accepted.get('actual_source_identity_sha256')
        and proof.get('current_profile_ref') == admission['profile_ref']
        and proof.get('current_source_identity_sha256') == digest(manifest['pins'])
        and proof.get('current_source_review_ref') == manifest['source_review_ref']
        and proof.get('current_source_inventory_ref') == manifest['source_inventory_ref']
        and proof.get('live_authority_restored') is False
        and proof.get('exam_admission_reopened') is False
        and proof.get('ordinary_refresh_authority') == 'NONE_NO_EXAM_REFRESH_CONSENT',
        'stage08_regular_current_source_applicability')
    require(admission.get('preserved_guard_refs') == current_dependency_refs(admission, manifest),
        'stage08_regular_exact_current_dependencies')
    descriptor = admission.get('archival_preservation')
    require(type(descriptor) is dict and set(descriptor) ==
            {'schema', 'inventory_ref', 'reference_count', 'total_bytes'}
        and descriptor.get('schema') == 'radik.stage08.archive_preservation_descriptor.v01'
        and descriptor == proof.get('archival_preservation')
        and type(descriptor['reference_count']) is int and descriptor['reference_count'] > 0
        and type(descriptor['total_bytes']) is int and descriptor['total_bytes'] >= 0,
        'stage08_regular_archival_descriptor')
    _dependency_ref(descriptor['inventory_ref'])
    require('refresh_consent' not in admission and 'refresh_policy_ref' not in admission,
        'stage08_regular_no_exam_refresh_authority')
    return proof


def validate(admission, admission_ref, *, read_ref, read_bytes, now, expected_profile_ref=None):
    require(type(admission) is dict and admission.get('schema') in (
            'radik.stage08.regular_admission.v01', 'radik.stage08.regular_admission.v02', PREVIEW_SCHEMA)
        and admission.get('status') == 'READY_FOR_ONE_FINITE_REGULAR_OPERATION'
        and admission.get('session_mode') == 'INTERACTIVE'
        and admission.get('source_preparation_executes_owner') is False
        and admission.get('automatic_retry') is False
        and admission.get('max_model_attempts') == 9 and admission.get('max_E') == (0 if admission.get('schema') == PREVIEW_SCHEMA else 1)
        and admission.get('max_successful_SAVE') == (0 if admission.get('schema') == PREVIEW_SCHEMA else 1),
        'stage08_regular_admission_required')
    preview = is_preview(admission)
    require(not preview or type(admission['max_E']) is int and type(admission['max_successful_SAVE']) is int,
        'preview_effect_budget_types')
    selected = identity(admission)
    compact = selected['compact_id']
    require(admission_ref.get('path') == 'state/stage08_regular_admissions/' + compact + '.json',
        'stage08_regular_admission_path')
    require(type(now) is int and type(admission.get('issued_at')) is int
        and type(admission.get('expires_at')) is int
        and admission['issued_at'] <= now < admission['expires_at']
        and admission['expires_at'] - admission['issued_at'] <= 86400,
        'stage08_regular_admission_expired')
    limits = admission['limits']
    elapsed = admission['schema'] in ('radik.stage08.regular_admission.v02', PREVIEW_SCHEMA)
    if elapsed:
        validate_elapsed_limits(limits)
    else:
        require(set(limits) == {'operation_seconds', 'native_seconds', 'model_seconds', 'cleanup_seconds'}
            and all(type(v) is int for v in limits.values())
            and 0 < limits['operation_seconds'] <= 7800 and 0 < limits['native_seconds'] <= 3600
            and 0 < limits['model_seconds'] <= 600 and limits['cleanup_seconds'] == 30,
            'stage08_regular_budget_scope')
    require(expected_profile_ref is None or admission['profile_ref'] == expected_profile_ref,
        'stage08_regular_profile_binding')
    accepted = read_ref(admission['actual_acceptance_ref'])
    require(accepted.get('schema') == 'radik.stage08.actual_acceptance.v01'
        and accepted.get('status') == 'ACCEPTED_FINITE_FULL_MINIMAL_STAND'
        and accepted.get('reviewer') == REVIEWER and type(accepted.get('author')) is str
        and bool(accepted['author'].strip()) and accepted['author'] != REVIEWER
        and accepted.get('FULL_MINIMAL_STAND') is True and accepted.get('all_applicable_criteria_passed') is True
        and (qualified_applicability(admission) or accepted.get('profile_ref') == admission['profile_ref'])
        and accepted.get('owner_operation_id', '').replace('-', '') == EXAM_ID,
        'stage08_regular_actual_acceptance_required')
    if qualified_applicability(admission):
        _current_applicability(admission, accepted, read_ref)
    baseline = read_ref(admission['baseline_console_ledger_ref'])
    accepted_ledger = read_ref(accepted['final_console_ledger_ref'])
    require(type(baseline.get('attempts')) is list and type(accepted_ledger.get('attempts')) is list
        and len(accepted_ledger['attempts']) > 62
        and baseline['attempts'][:len(accepted_ledger['attempts'])] == accepted_ledger['attempts']
        and admission.get('baseline_console_count') == len(baseline['attempts'])
        and all(row.get('owner_operation_id') != selected['operation_id']
            and row.get('run_id') != selected['run_id'] for row in baseline['attempts']),
        'stage08_regular_fresh_ledger_baseline')
    require(admission.get('workspace') == selected['workspace']
        and admission.get('reservation') == selected['reservation']
        and admission.get('peer_directory') == selected['workspace'] + '/peer'
        and admission.get('evidence_directory') == 'review/stage08_full_minimal_stand_passage/v01/regular_actual/' + compact
        and admission.get('terminal_directory') == 'review/stage08_full_minimal_stand_passage/v01/regular_terminal_runs/' + compact,
        'stage08_regular_resource_scope')
    if preview:
        validate_input_scope(admission, selected, read_ref)
    else:
        scope_ref = admission['save_scope_ref']
        scope = read_ref(scope_ref)
        require(scope_ref.get('path') == 'state/stage08_regular_scopes/' + compact + '.json'
            and admission.get('save_consent') == scope_ref.get('sha256')
            and scope.get('schema') == ('radik.stage08.single_save_scope.v02' if elapsed
                else 'radik.stage08.single_save_scope.v01')
            and scope.get('mode') == 'OWNER_STAGE08_REGULAR' and scope.get('operation_id') == compact
            and scope.get('root_id') == admission.get('save_root_id') ==
                ('root:radik:stage08:' if elapsed else 'root:stage08:regular:') + compact
            and scope.get('output_directory') == selected['workspace'] + '/output'
            and scope.get('target') == 'accepted_live_' + selected['run_id'] + '.txt'
            and scope.get('quota_directory') == 'state/stage08_save_operations/' + compact
            and scope.get('overwrite') is False and scope.get('automatic_retry') is False
            and scope.get('maximum_dispatch_attempts') == 1
            and type(scope.get('maximum_dispatch_attempts')) is int
            and scope.get('material_type') == 'text/plain; charset=utf-8'
            and scope.get('adapter_id') == 'mock_adapter:radik_owned_output'
            and type(scope.get('max_bytes')) is int and 0 < scope['max_bytes'] <= 262144,
            'stage08_regular_fresh_SAVE_scope')
        fields = {'schema', 'mode', 'operation_id', 'root_id', 'output_directory',
                'target', 'quota_directory', 'material_type', 'max_bytes', 'adapter_id',
                'maximum_dispatch_attempts', 'overwrite', 'automatic_retry'}
        require((set(scope) == fields | {'validity_basis'} and scope['max_bytes'] == 262144
                and scope.get('validity_basis') == 'CURRENT_ACCEPTED_RESULT_AND_ISSUERS') if elapsed else
            set(scope) == fields | {'validity_seconds'} and scope.get('validity_seconds') == limits['operation_seconds'],
            'stage08_regular_fresh_SAVE_scope')
        catalog = read_ref(admission['input_catalog_ref'])
        require(admission['input_catalog_ref'].get('path') == 'state/stage08_regular_catalogs/' + compact + '.json'
            and catalog.get('schema') == 'radik.stage08.logical_input_catalog.v01'
            and catalog.get('operation_id') == compact
            and set(catalog) == {'schema', 'operation_id', 'comparison', 'archive-desk', 'rowan-support', 'archive-shelf'},
            'stage08_regular_input_catalog')
        shapes = {'comparison': {'left', 'right', 'updated_left', 'goal', 'criterion'},
            'archive-desk': {'document', 'goal', 'criterion'},
            'archive-shelf': {'document'}, 'rowan-support': {'producer_input', 'recipient_input'}}
        for name, keys in shapes.items():
            require(type(catalog[name]) is dict and set(catalog[name]) == keys,
                'stage08_regular_catalog_fields')
        for name, fields in (('comparison', ('left', 'right', 'updated_left')),
                ('archive-desk', ('document',)), ('archive-shelf', ('document',))):
            for field in fields:
                ref = catalog[name][field]
                require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}
                    and ref['path'] == 'review/stage08_full_minimal_stand_passage/v01/regular_inputs/'
                        + compact + '/' + name + '_' + field + '.txt'
                    and type(ref['size_bytes']) is int and 0 < ref['size_bytes'] <= 16384,
                    'stage08_regular_logical_source_reference')
                raw = read_bytes(ref['path'])
                require(type(raw) is bytes and len(raw) == ref['size_bytes']
                    and hashlib.sha256(raw).hexdigest() == ref['sha256'] and b'\0' not in raw,
                    'stage08_regular_logical_source_changed')
                raw.decode('utf-8')
        for name in ('comparison', 'archive-desk'):
            require(all(type(catalog[name][key]) is str and 0 < len(catalog[name][key]) <= 4096
                for key in ('goal', 'criterion')), 'stage08_regular_task_text')
        peer = catalog['rowan-support']
        require(type(peer['producer_input']) is dict and set(peer['producer_input']) == {'revisions'}
            and type(peer['producer_input']['revisions']) is list and len(peer['producer_input']['revisions']) == 2
            and all(type(row) is dict and set(row) == {'revision', 'document'}
                and type(row['revision']) is int and row['revision'] == index
                and type(row['document']) is str and 0 < len(row['document'].encode()) <= 16384
                for index, row in enumerate(peer['producer_input']['revisions'], 1))
            and type(peer['recipient_input']) is dict and set(peer['recipient_input']) == {'base_price', 'support_calls'}
            and all(type(v) is int and 0 <= v <= 1000 for v in peer['recipient_input'].values()),
            'stage08_regular_peer_inputs')
    review = read_ref(admission['command_review_ref'])
    require(review.get('schema') == ('radik.stage08.regular_command_review.v02' if elapsed
            else 'radik.stage08.regular_command_review.v01')
        and review.get('reviewer') == REVIEWER and type(review.get('author')) is str
        and bool(review['author'].strip()) and review['author'] != REVIEWER
        and review.get('status') == 'STAGE08_REGULAR_COMMAND_SOURCE_READY'
        and review.get('owner_operation_id') == selected['operation_id']
        and review.get('profile_ref') == admission['profile_ref']
        and review.get('actual_acceptance_ref') == admission['actual_acceptance_ref']
        and review.get('owner_admission_binding_sha256') == digest({k: v for k, v in admission.items()
            if k != 'command_review_ref'}), 'stage08_regular_independent_command_review')
    return selected
