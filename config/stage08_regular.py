"""Pure admission checks for a future finite ordinary Stage08 operation.

Acceptance establishes applicability of the source profile, not permission to
run it. Each ordinary operation needs a separate current reviewed admission,
fresh identity, explicit SAVE consent, unchanged ledger baseline and reservation.
This module creates no authority records and performs no application imports.
"""
import hashlib
import json
import re

EXAM_ID = 'ca402276577f4ec9abff7ebe0af3f4ca'
REVIEWER = '/root/step2a_recovery_reviewer'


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


def validate(admission, admission_ref, *, read_ref, read_bytes, now, expected_profile_ref=None):
    require(type(admission) is dict and admission.get('schema') in (
            'radik.stage08.regular_admission.v01', 'radik.stage08.regular_admission.v02')
        and admission.get('status') == 'READY_FOR_ONE_FINITE_REGULAR_OPERATION'
        and admission.get('session_mode') == 'INTERACTIVE'
        and admission.get('source_preparation_executes_owner') is False
        and admission.get('automatic_retry') is False
        and admission.get('max_model_attempts') == 9 and admission.get('max_E') == 1
        and admission.get('max_successful_SAVE') == 1,
        'stage08_regular_admission_required')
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
    elapsed = admission['schema'] == 'radik.stage08.regular_admission.v02'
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
        and accepted.get('profile_ref') == admission['profile_ref']
        and accepted.get('owner_operation_id', '').replace('-', '') == EXAM_ID,
        'stage08_regular_actual_acceptance_required')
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
