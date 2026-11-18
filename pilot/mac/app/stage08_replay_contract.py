"""Finite captured-evidence reference domains; no execution or current authority.

The private constructor receives data already pinned by an independently admitted
caller. It verifies that binding; it does not turn a JSON reviewer label into an
admission. Native witnesses and reference domains are dispatched only from that
sealed producer context and the exact structural edges below.
"""
import base64
import hashlib
import json
from pathlib import PurePosixPath
from hedgehog.kernel.integrity_replay_v01 import canonical_json_bytes_v01, domain_separated_sha256_hex_v01

PROFILE = 'radik.stage08.replay_reference_contract.v02'
GRAPH_PROFILE = 'radik.stage08.replay_reference_contract.v03'
RAW_SESSION_ADAPTER = 'STAGE08_SESSION_CAPTURE_RAW_V03'
SESSION_ADAPTERS = ('STAGE08_SESSION_CAPTURE_V02','STAGE08_SESSION_CAPTURE_V03',RAW_SESSION_ADAPTER)
CONTEXT_SCHEMA = 'radik.stage08.replay_capture_context.v01'
CONTEXT_GRAPH_SCHEMA = 'radik.stage08.replay_capture_context.v02'
MAX_BYTES = 64 * 1024 * 1024


def require(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
        allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def app_canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
        allow_nan=False).encode('utf-8')

def app_digest(value):
    return hashlib.sha256(app_canonical(value)).hexdigest()


def decode(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            require(key not in value, 'stage08_replay_duplicate_json_key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('stage08_replay_nonfinite_json')))


def shape(value, fields, reason='stage08_replay_closed_shape'):
    require(type(value) is dict and set(value) == set(fields), reason)


def hash_value(value):
    require(type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value),
        'stage08_replay_sha256')


def path_value(value):
    require(type(value) is str and 0 < len(value) <= 8192 and '\0' not in value,
        'stage08_replay_path_data')
    return value


def reference(value, *, sized=True, fields=None):
    require(type(value) is dict and {'path', 'sha256'} <= set(value), 'stage08_replay_reference')
    if fields is not None:shape(value, fields)
    path_value(value['path']); hash_value(value['sha256'])
    if sized:
        require(('size_bytes' in value) != ('bytes' in value), 'stage08_replay_ambiguous_size')
        size = value.get('size_bytes', value.get('bytes'))
        require(type(size) is int and 0 <= size <= MAX_BYTES, 'stage08_replay_size')
    return value


class _CaptureContext(tuple):
    __slots__ = ()


def _context_from_reviewed_capture(raw_context, *, expected_binding):
    """Check an independently pinned capture binding; this is not a grant issuer."""
    require(type(raw_context) is bytes and 0 < len(raw_context) <= MAX_BYTES
        and type(expected_binding) is dict, 'stage08_replay_context_input')
    ref = reference(expected_binding.get('context_ref'), fields=('path','sha256','size_bytes'))
    require(len(raw_context) == ref['size_bytes'] and hashlib.sha256(raw_context).hexdigest() == ref['sha256'],
        'stage08_replay_context_raw_binding')
    value = decode(raw_context)
    fields=('schema','adapter_id','replay_profile','source_generation','operation_id','transaction_id',
        'owner_root_id','artifact_root','seal_ref','references','records','producer_sources','producer_source_captures',
        'historical_derivation_refs','supplemental_owned_artifacts')
    if value.get('replay_profile')==GRAPH_PROFILE:fields+=('current_source_identity_sha256',)
    shape(value,fields)
    require(value['schema'] == (CONTEXT_GRAPH_SCHEMA if value['replay_profile']==GRAPH_PROFILE else CONTEXT_SCHEMA) and (
        value['replay_profile'] == PROFILE and value['adapter_id'] in (
            'SOURCE50_PEER_SAVE_REGRESSION_03_V01','STAGE08_SESSION_CAPTURE_V02','REVIEWED_SYNTHETIC_CAPTURE_V02')
        or value['replay_profile'] == GRAPH_PROFILE and value['adapter_id'] in ('STAGE08_SESSION_CAPTURE_V03',RAW_SESSION_ADAPTER)),
        'stage08_replay_context_profile')
    for key in ('adapter_id','replay_profile','operation_id','transaction_id','owner_root_id','artifact_root','seal_ref'):
        require(value[key] == expected_binding.get(key), 'stage08_replay_context_identity')
    if value['replay_profile']==GRAPH_PROFILE:
        hash_value(value['current_source_identity_sha256'])
        require(value['current_source_identity_sha256']==expected_binding.get('current_source_identity_sha256'),
            'stage08_replay_current_source_identity')
    for key in ('references','records','producer_source_captures'):
        require(digest(value[key]) == expected_binding.get(key + '_sha256'), 'stage08_replay_context_table_binding')
    require(type(value['source_generation']) is int and value['source_generation'] >= 50
        and all(type(value[key]) is str and value[key] for key in ('operation_id','transaction_id','owner_root_id')),
        'stage08_replay_context_operation')
    path_value(value['artifact_root'])
    require(PurePosixPath(value['artifact_root']).is_absolute() and '..' not in PurePosixPath(value['artifact_root']).parts,
        'stage08_replay_context_artifact_root')
    refs, rows = value['references'], value['records']
    require(type(refs) is list and type(rows) is list and 0 < len(refs) == len(rows) <= 2048,
        'stage08_replay_context_record_bound')
    sources = value['producer_sources']; captures = value['producer_source_captures']
    require(type(sources) is list and type(captures) is list and 0 < len(sources) == len(captures) <= 128,
        'stage08_replay_context_source_bound')
    source_keys = set()
    for source in sources:
        reference(source, fields=('path','sha256','size_bytes'))
        require(canonical(source) not in source_keys, 'stage08_replay_context_source_duplicate')
        source_keys.add(canonical(source))
    captured = set()
    for row in captures:
        shape(row, ('historical_source_ref','captured_source_ref'))
        old, saved = row['historical_source_ref'], row['captured_source_ref']
        reference(saved, fields=('path','sha256','size_bytes'))
        require(canonical(old) in source_keys and canonical(old) not in captured
            and (old['sha256'],old['size_bytes']) == (saved['sha256'],saved['size_bytes']),
            'stage08_replay_context_source_capture')
        captured.add(canonical(old))
    for ordinal, (ref, row) in enumerate(zip(refs, rows, strict=True)):
        reference(ref)
        shape(row, ('ordinal','reference','role','producer'))
        require(type(row['ordinal']) is int and row['ordinal'] == ordinal and row['reference'] == ref,
            'stage08_replay_context_record_identity')
        role = row['role']
        require(type(role) is str and role and not role.startswith('TOP:'), 'stage08_replay_context_role')
        producer = row['producer']; shape(producer, ('callable','line','source_ref'))
        require(type(producer['callable']) is str and producer['callable']
            and type(producer['line']) is int and producer['line'] > 0
            and canonical(producer['source_ref']) in source_keys, 'stage08_replay_context_producer')
        if value['adapter_id']==RAW_SESSION_ADAPTER:
            selected='command_*'if role.startswith('command_')and role[8:].isdigit()else role
            require(selected in SESSION_PRODUCERS,'stage08_replay_raw_sink_producer_role')
            module,qualname=SESSION_PRODUCERS[selected]
            require(producer['callable']==qualname and producer['source_ref']['path'].endswith('/app/'+module+'.py'),
                'stage08_replay_raw_sink_producer_binding')
            reference(ref,fields=RAW_FIELDS)
    reference(value['seal_ref'])
    for ref in value['historical_derivation_refs']:reference(ref, fields=('path','sha256','size_bytes'))
    require(type(value['supplemental_owned_artifacts']) is list and len(value['supplemental_owned_artifacts']) <= 2,
        'stage08_replay_supplemental_bound')
    # Detached immutable bytes prevent callers mutating a qualified role table.
    return _CaptureContext((raw_context, canonical(expected_binding)))


def context_value(context):
    require(type(context) is _CaptureContext and len(context) == 2
        and all(type(value) is bytes for value in context), 'stage08_replay_qualified_context_required')
    # Recheck the exact immutable binding at use; no mutable JSON capability.
    checked = _context_from_reviewed_capture(context[0], expected_binding=decode(context[1]))
    require(checked == context, 'stage08_replay_context_changed')
    return decode(context[0])


# Closed source-reviewed producer envelopes, not shape-based role discovery.
SHAPES = {
    'DOCUMENT_NATIVE_PREREQUISITE': ('body', 'classification', 'type'),
    'PEER_ACCEPTED': ('actual_output', 'adaptation', 'import_record', 'use_time', 'work'),
    'PEER_CURRENT_IMPORT': ('descriptor', 'request', 'status', 'bundle', 'candidate', 'review'),
    'SAVE_SCOPE': ('adapter_id', 'automatic_retry', 'material_type', 'max_bytes', 'maximum_dispatch_attempts', 'mode', 'operation_id', 'output_directory', 'overwrite', 'quota_directory', 'root_id', 'schema', 'target', 'validity_basis'),
    'TOP:archive_admission': ('attempt', 'package'),
    'TOP:archive_missing_need': ('actual_work_attempts', 'admission_attempts', 'completed_work', 'current_admissions', 'current_host_revision', 'generation_proposals', 'initial', 'initial_admissions', 'need', 'permission', 'pure_guest_evidence', 'resources', 'semantic_proposal', 'source_binding', 'source_context'),
    'TOP:archive_same_task_consumption': ('continuation', 'task'),
    'TOP:command': ('attempt_delta', 'command', 'cumulative_attempts', 'elapsed_ns', 'ordinal', 'parameters', 'selected_task_id', 'status', 'store_sha256'),
    'TOP:composition_actual': ('actual_work_attempts', 'admissions', 'effect_calls', 'output', 'program', 'provider_calls', 'results', 'semantic_proposal', 'source_binding', 'source_context', 'validity_utc'),
    'TOP:composition_fresh_issuance': ('effective_valid_to', 'issued_at', 'issuer_valid_to', 'local_maximum_seconds', 'profile'),
    'TOP:composition_pre_root': ('input', 'kernel', 'result'),
    'TOP:final_accepted_material': ('current_valid_to', 'material', 'result_id', 'root', 'task_id'),
    'TOP:save_authorized_material': ('current_valid_to', 'material', 'result_id', 'root', 'task_id'),
    'TOP:fixture_document_accepted': ('content', 'fixture_classification', 'live_native_result', 'native_prerequisite_ref', 'result_id', 'root', 'sources', 'valid_to'),
    'TOP:fixture_retained_child': ('actual_results', 'historical'),
    'TOP:one_save_receipt': ('classification', 'executor_starts', 'final_material_sha256', 'final_result_id', 'final_root', 'host_revision', 'input_bindings', 'isolated_test_resource', 'operation_id', 'packet_id', 'readback', 'receipt', 'root', 'schema', 'scope_ref'),
    'TOP:peer_current_for_task': ('accepted', 'accepted_ref', 'import_record', 'invocation_id', 'output_text', 'owner_input_binding', 'owner_operation_id', 'owner_task_id', 'result_id', 'result_sha256', 'work_artifact_id'),
    'TOP:peer_revoked_current_use': ('clock', 'label', 'reason', 'root', 'work_after', 'work_before'),
    'TOP:repeated_save_refused': ('executor_starts_after', 'executor_starts_before', 'quota_after_sha256', 'quota_before_sha256', 'reason', 'second_effect'),
    'TOP:stage08_peer_current_consumption': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_native_enter': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_native_exit': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_owner_consumption_ready': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_save_current_use': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_revoked_current_use': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_source_published': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_peer_started': ('owner_operation_id', 'owner_task_id', 'peer_event'),
    'TOP:stage08_save_pending': ('final_material_sha256', 'final_result_id', 'prepared', 'quota_state', 'root', 'scope_ref'),
    'TOP:stage08_save_receipt_readback': ('quota_state', 'receipt', 'retry_allowed'),
    'TOP:worker_launch_prepared': ('intent_ref', 'ordinal'),
    'TOP:worker_observation_complete': ('model_calls', 'native_worker_unchanged', 'worker_count', 'workers'),
    'TOP:worker_route_closed': ('actual_results_verified', 'elapsed_ns', 'environment_restored', 'launch_ref', 'launched', 'operation_id', 'primary_error_class', 'schema', 'temporary_directory_restored', 'unconfirmed_worker_results', 'worker_observation_ref'),
    'TOP:worker_route_open': ('environment_values_exported', 'launch_ref', 'manifest_ref', 'max_worker_launches', 'native_worker_ref', 'observer_ref'),
    'WORKER_CLOSED': ('dynamic_libraries', 'elapsed_wall_ns', 'engine_library_observed', 'job_id', 'loaded_source', 'observation_phase', 'parent_pid', 'pid', 'process_cpu_ns', 'process_reaped_claimed', 'request_sha256', 'schema', 'started_ref', 'stderr_sha256', 'stdout_sha256', 'terminal_phase', 'terminal_status', 'wasmtime_library_ref', 'wasmtime_metadata_ref'),
    'WORKER_INTENT': ('input_path', 'job_id', 'launch_ref', 'native_argv', 'native_span_id', 'parent_pid', 'request_sha256', 'schema', 'scope', 'source_manifest_ref'),
    'WORKER_LAUNCH': ('code_manifest_ref', 'folder', 'max_worker_launches', 'no_model_AUTH_effect_permission', 'observer_schema_inherited_from', 'operation_clock_mode', 'operation_deadline_ns', 'operation_id', 'operation_started_ns', 'schema'),
    'WORKER_MANIFEST': ('candidate_root', 'dependency_lock_ref', 'directory_paths', 'environment_root', 'files', 'fixture_projection', 'import_paths', 'native_reference_commit', 'peer_read_paths', 'python_runtime_binding', 'reference_root', 'schema', 'site_root', 'startup_absent_paths', 'startup_pth_files', 'wasmtime_library_ref', 'wasmtime_metadata_ref', 'worker_import_paths'),
    'WORKER_RESULT': ('configuration_sha256', 'elapsed_seconds', 'engine_version', 'measured_fuel', 'phase', 'process_reaped', 'profile_version', 'reason', 'return_code', 'status', 'stderr_ref', 'stdout_ref', 'trials', 'wasm_hex', 'wasm_sha256'),
    'WORKER_START': ('fuel_per_input', 'input_count', 'input_path', 'job_id', 'launch_ref', 'native_span_id', 'native_worker_unchanged', 'observer_ref', 'operation_id', 'parent_pid', 'pid', 'request_sha256', 'schema', 'source_format', 'source_manifest_ref', 'started_ns', 'startup_observation'),
}
SCHEMAS = {
    'SAVE_SCOPE': 'radik.stage08.single_save_scope.v02',
    'TOP:one_save_receipt': 'radik.stage08.current_save_receipt.v01',
    'TOP:worker_route_closed': 'radik.stage08.worker_route_closed.v01',
    'WORKER_CLOSED': 'radik.stage07.worker_observation.v1',
    'WORKER_INTENT': 'radik.stage07.worker_intent.v1',
    'WORKER_LAUNCH': 'radik.stage08.inherited_worker_launch.v01',
    'WORKER_MANIFEST': 'radik.stage08.worker_source_manifest.v01',
    'WORKER_START': 'radik.stage07.worker_start.v1',
}

EDGES = {
    ('PEER_ACCEPTED', '/import_record/bundle/manifest/files/*'): ('GATE5_BUNDLE_LOCAL_PAYLOAD', None),
    ('TOP:archive_missing_need', '/semantic_proposal/payload/actual_utc_source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_missing_need', '/semantic_proposal/payload/source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_missing_need', '/source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_same_task_consumption', '/continuation/source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_same_task_consumption', '/task/semantic_proposal/payload/actual_utc_source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_same_task_consumption', '/task/semantic_proposal/payload/source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:archive_same_task_consumption', '/task/source_binding'): ('OWNED_ARTIFACT_BYTES', 'ARCHIVE_INPUT_SOURCE'),
    ('TOP:fixture_document_accepted', '/native_prerequisite_ref'): ('OWNED_ARTIFACT_BYTES', 'DOCUMENT_NATIVE_PREREQUISITE'),
    ('TOP:one_save_receipt', '/scope_ref'): ('OWNED_ARTIFACT_BYTES', 'SAVE_SCOPE'),
    ('TOP:peer_current_for_task', '/accepted/import_record/bundle/manifest/files/*'): ('GATE5_BUNDLE_LOCAL_PAYLOAD', None),
    ('TOP:peer_current_for_task', '/accepted_ref'): ('OWNED_ARTIFACT_BYTES', 'PEER_ACCEPTED'),
    ('TOP:peer_current_for_task', '/import_record/bundle/manifest/files/*'): ('GATE5_BUNDLE_LOCAL_PAYLOAD', None),
    ('TOP:stage08_peer_owner_consumption_ready', '/peer_event/accepted_ref'): ('OWNED_ARTIFACT_BYTES', 'PEER_ACCEPTED'),
    ('TOP:stage08_peer_save_current_use', '/peer_event/import_ref'): ('OWNED_ARTIFACT_BYTES', 'PEER_CURRENT_IMPORT'),
    ('TOP:stage08_peer_save_current_use', '/peer_event/historical_accepted_ref'): ('OWNED_ARTIFACT_BYTES', 'PEER_ACCEPTED'),
    ('PEER_CURRENT_IMPORT', '/bundle/manifest/files/*'): ('GATE5_BUNDLE_LOCAL_PAYLOAD', None),
    ('TOP:stage08_save_pending', '/scope_ref'): ('OWNED_ARTIFACT_BYTES', 'SAVE_SCOPE'),
    ('TOP:stage08_save_receipt_readback', '/receipt/scope_ref'): ('OWNED_ARTIFACT_BYTES', 'SAVE_SCOPE'),
    ('TOP:worker_launch_prepared', '/intent_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_INTENT'),
    ('TOP:worker_observation_complete', '/workers/*/actual_result_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_RESULT'),
    ('TOP:worker_observation_complete', '/workers/*/closed_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_CLOSED'),
    ('TOP:worker_observation_complete', '/workers/*/intent_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_INTENT'),
    ('TOP:worker_observation_complete', '/workers/*/started_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_START'),
    ('TOP:worker_route_closed', '/launch_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_LAUNCH'),
    ('TOP:worker_route_closed', '/worker_observation_ref'): ('OWNED_ARTIFACT_BYTES', 'TOP:worker_observation_complete'),
    ('TOP:worker_route_open', '/launch_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_LAUNCH'),
    ('TOP:worker_route_open', '/manifest_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_MANIFEST'),
    ('TOP:worker_route_open', '/native_worker_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('TOP:worker_route_open', '/observer_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_CLOSED', '/dynamic_libraries/*'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_CLOSED', '/loaded_source/modules/*'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_CLOSED', '/started_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_START'),
    ('WORKER_CLOSED', '/wasmtime_library_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_CLOSED', '/wasmtime_metadata_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_INTENT', '/launch_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_LAUNCH'),
    ('WORKER_INTENT', '/source_manifest_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_MANIFEST'),
    ('WORKER_LAUNCH', '/code_manifest_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_MANIFEST'),
    ('WORKER_MANIFEST', '/dependency_lock_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_MANIFEST', '/files/*'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_MANIFEST', '/fixture_projection/fixture_admission_template_ref'): ('HISTORICAL_DERIVATION_DECLARATION', None),
    ('WORKER_MANIFEST', '/python_runtime_binding/framework_runtime_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_MANIFEST', '/python_runtime_binding/requested_launcher_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_MANIFEST', '/wasmtime_library_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_MANIFEST', '/wasmtime_metadata_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_RESULT', '/stderr_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_RAW_OUTPUT'),
    ('WORKER_RESULT', '/stdout_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_RAW_OUTPUT'),
    ('WORKER_START', '/launch_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_LAUNCH'),
    ('WORKER_START', '/observer_ref'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
    ('WORKER_START', '/source_manifest_ref'): ('OWNED_ARTIFACT_BYTES', 'WORKER_MANIFEST'),
    ('WORKER_START', '/startup_observation/modules/*'): ('CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE', None),
}
EDGE_FIELDS = {
    ('PEER_ACCEPTED', '/import_record/bundle/manifest/files/*'): (('bytes', 'path', 'sha256'),),
    ('TOP:archive_missing_need', '/semantic_proposal/payload/actual_utc_source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_missing_need', '/semantic_proposal/payload/source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_missing_need', '/source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_same_task_consumption', '/continuation/source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_same_task_consumption', '/task/semantic_proposal/payload/actual_utc_source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_same_task_consumption', '/task/semantic_proposal/payload/source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:archive_same_task_consumption', '/task/source_binding'): (('operation_id', 'path', 'revision', 'sha256', 'task_id'),),
    ('TOP:fixture_document_accepted', '/native_prerequisite_ref'): (('bytes', 'classification', 'path', 'sha256'),),
    ('TOP:one_save_receipt', '/scope_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:peer_current_for_task', '/accepted/import_record/bundle/manifest/files/*'): (('bytes', 'path', 'sha256'),),
    ('TOP:peer_current_for_task', '/accepted_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:peer_current_for_task', '/import_record/bundle/manifest/files/*'): (('bytes', 'path', 'sha256'),),
    ('TOP:stage08_peer_owner_consumption_ready', '/peer_event/accepted_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:stage08_peer_save_current_use', '/peer_event/import_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:stage08_peer_save_current_use', '/peer_event/historical_accepted_ref'): (('path', 'sha256', 'size_bytes'),),
    ('PEER_CURRENT_IMPORT', '/bundle/manifest/files/*'): (('bytes', 'path', 'sha256'),),
    ('TOP:stage08_save_pending', '/scope_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:stage08_save_receipt_readback', '/receipt/scope_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_launch_prepared', '/intent_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_observation_complete', '/workers/*/actual_result_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_observation_complete', '/workers/*/closed_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_observation_complete', '/workers/*/intent_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_observation_complete', '/workers/*/started_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_closed', '/launch_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_closed', '/worker_observation_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_open', '/launch_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_open', '/manifest_ref'): (('path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_open', '/native_worker_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('TOP:worker_route_open', '/observer_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_CLOSED', '/dynamic_libraries/*'): (('path', 'sha256'),),
    ('WORKER_CLOSED', '/loaded_source/modules/*'): (('module', 'path', 'sha256', 'spec_name'),),
    ('WORKER_CLOSED', '/started_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_CLOSED', '/wasmtime_library_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_CLOSED', '/wasmtime_metadata_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_INTENT', '/launch_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_INTENT', '/source_manifest_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_LAUNCH', '/code_manifest_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/dependency_lock_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/files/*'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/fixture_projection/fixture_admission_template_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/python_runtime_binding/framework_runtime_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/python_runtime_binding/requested_launcher_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/wasmtime_library_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_MANIFEST', '/wasmtime_metadata_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_RESULT', '/stderr_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_RESULT', '/stdout_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_START', '/launch_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_START', '/observer_ref'): (('classification', 'path', 'sha256', 'size_bytes'),),
    ('WORKER_START', '/source_manifest_ref'): (('path', 'sha256', 'size_bytes'),),
    ('WORKER_START', '/startup_observation/modules/*'): (('module', 'path', 'sha256', 'spec_name'),),
}


# Encoding is an admitted producer/edge property, independent of its domain.
# Only this sink-return edge changes representation between the two captures.
SESSION_PORTABLE_RETURN_EDGES = {
    ('TOP:worker_route_closed', '/worker_observation_ref'): 'TOP:worker_observation_complete',
}
GRAPH_EDGES = {
    ('TOP:delta_actual_consumers','/retained/native_return_ref'): (
        'OWNED_ARTIFACT_BYTES', 'DYNAMIC_NATIVE_CONSUMER',
        (('bytes','classification','path','sha256'),)),
}
PORTABLE_FIELDS = ('bytes', 'classification', 'path', 'sha256')
RAW_FIELDS = ('path', 'sha256', 'size_bytes')


# Exact historical interpretation of an immutable, already sealed production
# capture. Other V03 fixtures retain their original portable sink contract.
ACTUAL25_RAW_SINK_CONTEXT_SHA256 = '5b276771309735604144ccf9d87e05d708171249bbe108692f2b1ac9558d3d38'


def session_sink_fields(context):
    require(context['adapter_id']in SESSION_ADAPTERS,'stage08_replay_session_sink_adapter')
    if context['adapter_id']==RAW_SESSION_ADAPTER:
        require(context['replay_profile']==GRAPH_PROFILE,'stage08_replay_raw_sink_profile')
        return RAW_FIELDS
    if (context['replay_profile']==GRAPH_PROFILE
        and context['adapter_id']=='STAGE08_SESSION_CAPTURE_V03'
        and digest(context)==ACTUAL25_RAW_SINK_CONTEXT_SHA256):
        return RAW_FIELDS
    return PORTABLE_FIELDS


def edge_contract(context, role, pattern):
    """Resolve one admitted version's domain, target and encoding together."""
    key = (role, pattern)
    if context['replay_profile'] == GRAPH_PROFILE and key in GRAPH_EDGES:
        domain, target, fields = GRAPH_EDGES[key]
    else:
        require(key in EDGES and key in EDGE_FIELDS, 'stage08_replay_versioned_edge')
        domain, target = EDGES[key]
        fields = EDGE_FIELDS[key]
    if key in SESSION_PORTABLE_RETURN_EDGES:
        fields = (session_sink_fields(context),) if context['adapter_id'] in SESSION_ADAPTERS else (RAW_FIELDS,)
    return domain, target, fields


def edge_reference(context, role, pattern, value):
    domain, _target, fields = edge_contract(context, role, pattern)
    require(type(value) is dict and tuple(sorted(value)) in fields,
        'stage08_replay_reference_edge_shape')
    sized = 'bytes' in value or 'size_bytes' in value
    reference(value, sized=sized)
    if domain == 'OWNED_ARTIFACT_BYTES' and 'classification' in value:
        require(tuple(sorted(value)) == PORTABLE_FIELDS
            and value['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY',
            'stage08_replay_portable_reference_classification')
    return sized

WITNESSES = {
    'DOCUMENT_NATIVE_PREREQUISITE': {'accepted_paths': (), 'invocation_paths': (), 'native_result_paths': ('/body/document_result', '/body/capture/origin_enrollment/origin_result')},
    'PEER_ACCEPTED': {'corroborating_result_paths': ('/work/artifact/payload/work_results/*/result',), 'invocation_paths': ('/work/native_evidence/invocation',), 'native_result_paths': ('/work/native_evidence/result',), 'work_row_paths': ('/work/results/*',)},
    'TOP:archive_missing_need': {'corroborating_result_paths': ('/actual_work_attempts/*/result', '/completed_work/*/1'), 'work_row_paths': ('/initial/results/*',)},
    'TOP:archive_same_task_consumption': {'corroborating_work_row_paths': ('/continuation/history/*/2/payload/work_results/*',), 'corroborating_result_paths': ('/task/actual_work_attempts/*/result', '/task/completed_work/*/1'), 'work_row_paths': ('/task/initial/results/*', '/continuation/final/results/*', '/continuation/revision/results/*', '/continuation/history/*/1/*')},
    'TOP:composition_actual': {'corroborating_result_paths': ('/actual_work_attempts/*/result',), 'work_row_paths': ('/results/*',)},
    'TOP:fixture_document_accepted': {'accepted_paths': ('',), 'invocation_paths': (), 'native_result_paths': ('/live_native_result',)},
    'TOP:fixture_retained_child': {'work_row_paths': ('/actual_results/*',)},
    'TOP:peer_current_for_task': {'corroborating_result_paths': ('/accepted/work/artifact/payload/work_results/*/result',), 'invocation_paths': ('/accepted/work/native_evidence/invocation',), 'native_result_paths': ('/accepted/work/native_evidence/result',), 'work_row_paths': ('/accepted/work/results/*',)},
}

GATE5_FIELDS = {
    'adaptation': ('version', 'local_view_id', 'import_ref', 'foreign_source_ref', 'source_field', 'value', 'input_names', 'work_request_ref', 'local_acceptance_ref'),
    'entry': ('version', 'pointer_id', 'publisher_root_id', 'stream_id', 'revision', 'state', 'effective_at', 'reason_ref', 'entry_hash'),
    'import': ('version', 'import_id', 'local_request_ref', 'pointer_ref', 'foreign_publisher', 'foreign_source_ref', 'foreign_revision', 'received_manifest_hash', 'body_hash', 'receive_event_ref', 'validation_results', 'status_entry_hash', 'dependency_fingerprint', 'policy_hash', 'creates_permission'),
    'manifest': ('version', 'manifest_id', 'publisher', 'source_revision', 'source_refs', 'declared_schema', 'files'),
    'pointer': ('version', 'pointer_id', 'publisher_root_id', 'publisher_key_id', 'semantic_address', 'source_record_ref', 'source_revision', 'source_review_ref', 'body_sha256', 'body_bytes', 'media_type', 'artifact_manifest_ref', 'safe_summary', 'published_scope', 'allowed_use_classes', 'forbidden_use_classes', 'recipient_scope', 'time_envelope', 'source_lineage_refs', 'access_policy_ref', 'revocation_stream_id', 'transport_object_id', 'creates_authority', 'creates_permission'),
    'release': ('version', 'state', 'request_ref', 'request_revision', 'pointer_ref', 'manifest_ref', 'body_hash', 'recipient', 'use_class', 'nonce', 'deadline', 'release_review_ref'),
    'request': ('version', 'request_id', 'op', 'requester', 'publisher', 'task_ref', 'request_revision', 'pointer_ref', 'trust_profile_hash', 'use_class', 'object_id', 'allowed_size', 'nonce', 'deadline', 'issued_at', 'subject_request_ref', 'owner_transport_scope'),
    'status': ('version', 'entry', 'requested_pointer_hash', 'requester', 'subject_request_ref', 'request_revision', 'nonce', 'checked_at', 'valid_until'),
}

INVENTORY_CLASSES = frozenset(('platform','dependency','dependency_metadata','historical_or_public_dependency',
    'accepted_dependency','historical_source_preimage','candidate','engineering_source',
    'historical_nominal_type_inventory','candidate_nominal_type_inventory','selected_native','preserved_public_state'))
# One retained producer vocabulary error, admitted only by a reviewed historical
# context. These original raw rows remain evidence, never live permissions.
SOURCE53_ENGINEERING_INVENTORY = {'profile': 'SOURCE53_EXACT_ENGINEERING_INVENTORY_V01', 'artifact_root': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated/SOURCE53_OWNER_CONNECTED_TAIL_01/FINAL_BINDINGS/owned_simulated_project', 'seal_ref': {'bytes': 116499, 'classification': 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY', 'path': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated/SOURCE53_OWNER_CONNECTED_TAIL_01/FINAL_BINDINGS/owned_simulated_project/review/peer_save_fixture_01/session_evidence/stage08_evidence_seal_3fd29b1b66ef6d009a0911d9a5f91e454ebaf9dcc0dca1d198f36391682cf206.json', 'sha256': '3fd29b1b66ef6d009a0911d9a5f91e454ebaf9dcc0dca1d198f36391682cf206'}, 'manifest_ref': {'path': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated/SOURCE53_OWNER_CONNECTED_TAIL_01/FINAL_BINDINGS/owned_simulated_project/review/stage08_full_minimal_stand_passage/v01/step_2c_dispatch_repair/actual21_pure_tail_repair_01/peer_to_save_repair_01/replay_reference_repair_01/source51_control01_repair_01/source52_bootstrap_repair_01/provisional_source_53/worker_manifest_53_03.json', 'sha256': 'bd52938ca7ca6c8fad95695d6cefe2d1f3124d32a9f2c37ca35ff6997ee1be1c', 'size_bytes': 767056}, 'rows': {'/files/981': {'classification': 'application', 'path': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/v01/step_2c_dispatch_repair/actual21_pure_tail_repair_01/peer_to_save_repair_01/replay_reference_repair_01/source51_control01_repair_01/source52_bootstrap_repair_01/check_bootstrap_identity_02.py', 'sha256': '2d9fb208250b4a1983c850b3feea2b25ad54e055e265791e8ec9506543854397', 'size_bytes': 9074}, '/files/982': {'classification': 'application', 'path': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/v01/step_2c_dispatch_repair/actual21_pure_tail_repair_01/peer_to_save_repair_01/replay_reference_repair_01/source51_control01_repair_01/source52_bootstrap_repair_01/fixture_base_reviewer53_03.py', 'sha256': '59e79684292748c76905689c85027dc820845a4d30d4fbc76d6ada15dea42210', 'size_bytes': 91705}, '/files/983': {'classification': 'application', 'path': '/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/v01/step_2c_dispatch_repair/actual21_pure_tail_repair_01/peer_to_save_repair_01/replay_reference_repair_01/source51_control01_repair_01/source52_bootstrap_repair_01/run_owner53_bootstrap_connected_03.py', 'sha256': '45a9e1c1685b1ef794da8ffce68376634824572ff3f537cbb7d4af19a77c81fe', 'size_bytes': 70076}}}


def _reviewed_source53_inventory_context(capture_context):
    value=context_value(capture_context)
    requested=decode(capture_context[1]).get('historical_inventory_profile')
    if requested is None:return None
    require(requested==SOURCE53_ENGINEERING_INVENTORY['profile']
        and value['adapter_id']=='STAGE08_SESSION_CAPTURE_V02' and value['source_generation']==53
        and value['artifact_root']==SOURCE53_ENGINEERING_INVENTORY['artifact_root']
        and value['seal_ref']==SOURCE53_ENGINEERING_INVENTORY['seal_ref'],
        'stage08_replay_historical_inventory_context')
    return capture_context


OPAQUE_OWNER_ROLES = frozenset(('primary_intake','prospective_qualified_experience','return_memory',
    'experience_actual_consumer','source_change','delta_actual_consumers','archive_admission','final_accepted_material',
    'cancelled','session_return','session_failure','peer_terminal'))
DYNAMIC_ROLES = frozenset(('cold_actual','secondary_actual','continued_current_actual'))


DYNAMIC_RESULT_FIELDS = ('version',
 'task_id',
 'task',
 'topic',
 'goal',
 'criterion',
 'sources',
 'proposal',
 'proposal_sha256',
 'business',
 'content',
 'work',
 'actual_work',
 'root',
 'root_material_sha256',
 'root_context',
 'semantic_pipeline',
 'accepted_at',
 'valid_to',
 'temporal_binding',
 'evidence_refs',
 'result_id',
 'result_sha256')
DYNAMIC_WORK_FIELDS = ('program','results','artifact','admissions','history','host_events','completed_work','reviews')
EDGES[('TOP:delta_actual_consumers','/retained/business_ref')] = ('OWNED_ARTIFACT_BYTES','DYNAMIC_BUSINESS_CONSUMER')
EDGE_FIELDS[('TOP:delta_actual_consumers','/retained/business_ref')] = (('bytes','classification','path','sha256'),)
WITNESSES['DYNAMIC_NATIVE_WORK'] = {'work_row_paths':('/body/results/*',),
    'corroborating_work_row_paths':('/body/artifact/payload/work_results/*',)}
WITNESSES['DYNAMIC_BUSINESS_CONSUMER'] = {'invocation_paths':('/body/actual_parent_invocation',),
    'native_result_paths':('/body/actual_parent_result',)}
WITNESSES['TOP:prospective_qualified_experience'] = {'work_row_paths':('/actual/results/*',)}
WITNESSES['TOP:experience_actual_consumer'] = {'work_row_paths':('/work/results/*',)}


def normalized_role(role):
    return 'TOP:command' if role.startswith('TOP:command_') and role[12:].isdigit() else role


def matches(pointer, pattern):
    parts, wanted = pointer.split('/'), pattern.split('/')
    return len(parts) == len(wanted) and all(a == b or b == '*' and a.isdigit() for a,b in zip(parts,wanted))


def at(value, pattern):
    """Enumerate only declared structural witness positions; never search by shape."""
    rows = [('', value)]
    for component in pattern.split('/')[1:]:
        next_rows = []
        for pointer, current in rows:
            if component == '*':
                require(type(current) is list, 'stage08_replay_witness_sequence')
                next_rows.extend((pointer+'/'+str(i), item) for i,item in enumerate(current))
            elif type(current) is dict and component in current:
                next_rows.append((pointer+'/'+component, current[component]))
            elif type(current) is list and component.isdigit() and int(component) < len(current):
                next_rows.append((pointer+'/'+component,current[int(component)]))
            else:
                raise ValueError('stage08_replay_missing_witness_edge')
        rows = next_rows
    return rows


def envelope(role, value):
    role = normalized_role(role)
    if role in SHAPES:
        expected = SHAPES[role]
        if role == 'WORKER_MANIFEST' and type(value) is dict and 'fixture_projection' not in value:
            expected = tuple(k for k in expected if k != 'fixture_projection')
        shape(value, expected)
        if role in SCHEMAS:require(value['schema'] == SCHEMAS[role], 'stage08_replay_producer_schema')
    elif role in ('DYNAMIC_NATIVE_WORK','DYNAMIC_BUSINESS_CONSUMER'):
        shape(value,('classification','type','body'))
        require(value['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY', 'stage08_replay_portable_wrapper')
        shape(value['body'],DYNAMIC_WORK_FIELDS if role=='DYNAMIC_NATIVE_WORK' else
            ('status','historical_bindings','trigger','actual_parent_invocation','actual_parent_result',
                'unchanged_business_outputs_consumed','full_recompute'))
    elif role.startswith('TOP:') and role[4:] in OPAQUE_OWNER_ROLES:
        require(type(value) is dict, 'stage08_replay_owner_record')
    elif role.startswith('TOP:') and role[4:] in DYNAMIC_ROLES:
        shape(value,DYNAMIC_RESULT_FIELDS)
        require(value.get('version') == 'radik.dynamic.result.v01',
            'stage08_replay_dynamic_schema')
    elif role == 'REQUIRED_OWNED_UNCLASSIFIED':
        return
    elif role not in ('ARCHIVE_INPUT_SOURCE','WORKER_RAW_OUTPUT','ALREADY_WRITTEN_SAVE_TARGET',
            'CONSUMED_SAVE_QUOTA_JOURNAL'):
        raise ValueError('stage08_replay_unsupported_producer_role')


def provenance(value, *, sized, fields):
    reference(value, sized=sized, fields=fields)
    require(PurePosixPath(value['path']).is_absolute() and '..' not in PurePosixPath(value['path']).parts,
        'stage08_replay_provenance_path')
    if 'classification' in value:
        require(value['classification'] in INVENTORY_CLASSES, 'stage08_replay_inventory_class')
    if 'module' in value:
        require(type(value['module']) is str and value['module'] and (value['spec_name'] is None or type(value['spec_name']) is str),
            'stage08_replay_observed_module')


def identity(value, kind):
    field, prefix = dict(manifest=('manifest_id','g5manifest'), pointer=('pointer_id','g5pointer'),
        request=('request_id','g5request'), import_=('import_id','g5import'),
        adaptation=('local_view_id','g5adaptation'))[kind]
    require(value[field] == prefix+':'+digest({k:v for k,v in value.items() if k != field}),
        'stage08_replay_gate5_identity')


def signed_envelope(envelope, kind, manifest_hash):
    shape(envelope, ('commitment','signature','value'))
    commitment, signature = envelope['commitment'], envelope['signature']
    shape(commitment, ('artifact_hash','commitment_id','commitment_scope','commitment_version','key_id',
        'manifest_hash','owner_root_id','transaction_id'))
    shape(signature, ('algorithm','commitment_hash','commitment_id','key_id','owner_root_id',
        'signature_hex','signature_version','transaction_id'))
    require(commitment['artifact_hash'] == digest(envelope['value']) and commitment['manifest_hash'] == manifest_hash
        and commitment['commitment_scope'] == 'gate5:'+kind+':v01'
        and commitment['commitment_version'] == signature['signature_version'] == 'v0.1'
        and commitment['transaction_id'] == 'transaction:gate5:reference'
        and commitment['commitment_id'] == 'g5commit:'+digest(dict(purpose=kind,value=envelope['value']))
        and signature['commitment_hash'] == domain_separated_sha256_hex_v01(
            domain='hedgehog.kernel.root_commitment.v01',payload=canonical_json_bytes_v01(commitment))
        and all(signature[k] == commitment[k] for k in ('commitment_id','key_id','owner_root_id','transaction_id'))
        and signature['algorithm'] == 'Ed25519' and type(signature['signature_hex']) is str
        and len(signature['signature_hex']) == 128
        and all(c in '0123456789abcdef' for c in signature['signature_hex']),
        'stage08_replay_gate5_signed_binding')
    # This validates the captured commitment/value join, not the signature's trust.


def bundle_import(record):
    shape(record, ('bundle','candidate','descriptor','request','review','status'))
    bundle = record['bundle']; shape(bundle, ('body','manifest','release'))
    body, manifest = bundle['body'], bundle['manifest']
    shape(body, ('version','source_record_ref','source_revision','source_work_ref','source_review_ref','time_envelope',
        'ttl_base','source_lineage_refs','publisher','recipient','document_sha256','terms'))
    require(body['version'] == 'g51.body.v01' and type(body['source_revision']) is int and body['source_revision'] > 0,
        'stage08_replay_gate5_body')
    shape(body['terms'], ('service','currency','unit','unit_price','revision','document_sha256'))
    require((body['terms']['service'],body['terms']['currency'],body['terms']['unit'])==('Service Rowan','USD','support_call')
        and type(body['terms']['unit_price']) is int and 0<=body['terms']['unit_price']<=100
        and body['terms']['revision'] == body['source_revision']
        and body['terms']['document_sha256'] == body['document_sha256'], 'stage08_replay_gate5_terms')
    for key, kind in (('candidate','import'),('request','request')):
        shape(record[key], GATE5_FIELDS[kind]); require(record[key]['version']=='g51.'+kind+'.v01',
            'stage08_replay_gate5_schema'); identity(record[key], 'import_' if kind=='import' else kind)
    shape(manifest, GATE5_FIELDS['manifest']); identity(manifest,'manifest')
    pointer, release = record['descriptor']['value'], bundle['release']['value']
    shape(pointer,GATE5_FIELDS['pointer']); shape(release,GATE5_FIELDS['release']); identity(pointer,'pointer')
    require(manifest['version']=='g51.manifest.v01' and pointer['version']=='g51.pointer.v01'
        and release['version']=='g51.release.v01', 'stage08_replay_gate5_schema')
    raw = canonical(body); body_hash=hashlib.sha256(raw).hexdigest()
    require(0 < len(raw) <= 65536 and manifest['declared_schema']=='RadikSupportTermsV01'
        and manifest['files'] == [dict(path='body.json',bytes=len(raw),sha256=body_hash)],
        'stage08_replay_gate5_body_locator')
    require(manifest['publisher']==pointer['publisher_root_id']==body['publisher']
        and manifest['source_revision']==pointer['source_revision']==body['source_revision']
        and manifest['source_refs']==[body['source_record_ref'],body['source_work_ref'],body['source_review_ref']]
        and pointer['source_record_ref']==body['source_record_ref']
        and pointer['source_review_ref']==body['source_review_ref']
        and pointer['source_lineage_refs']==body['source_lineage_refs']
        and pointer['time_envelope']==body['time_envelope']
        and pointer['body_sha256']==body_hash and pointer['body_bytes']==len(raw)
        and pointer['artifact_manifest_ref']==manifest['manifest_id'], 'stage08_replay_gate5_pointer_join')
    shape(pointer['semantic_address'],('namespace','domain','subject_class','intent_class','schema_id','schema_version'))
    shape(pointer['published_scope'],('domain','currency'))
    require(pointer['semantic_address']['schema_id']=='RadikSupportTermsV01'
        and pointer['semantic_address']['schema_version']=='v01' and pointer['media_type']=='application/json'
        and pointer['published_scope']==dict(domain='RADIK_SUPPORT',currency='USD'),
        'stage08_replay_gate5_pointer_shape')
    request,candidate=record['request'],record['candidate']
    require(all(type(request[k]) is int for k in ('request_revision','allowed_size','issued_at','deadline')),
        'stage08_replay_gate5_request_types')
    require(pointer['creates_authority'] is False and pointer['creates_permission'] is False
        and request['op']=='FETCH' and request['object_id']==pointer['transport_object_id']
        and request['subject_request_ref'] is None and type(request['allowed_size']) is int
        and len(raw)<=request['allowed_size']<=65536
        and request['use_class'] in pointer['allowed_use_classes']
        and request['use_class'] not in pointer['forbidden_use_classes']
        and request['requester'] in pointer['recipient_scope']
        and 0<=request['issued_at']<request['deadline']<=request['issued_at']+60,
        'stage08_replay_gate5_request_scope')
    require(release['state']=='RELEASED' and release['body_hash']==body_hash
        and release['manifest_ref']==manifest['manifest_id'] and release['pointer_ref']==pointer['pointer_id']
        and release['recipient']==body['recipient']==request['requester']
        and request['publisher']==body['publisher'] and request['pointer_ref']==pointer['pointer_id']
        and release['request_ref']==request['request_id']
        and all(release[k]==request[k] for k in ('request_revision','nonce','deadline','use_class')),
        'stage08_replay_gate5_release_join')
    require(candidate['received_manifest_hash']==digest(manifest) and candidate['body_hash']==body_hash
        and candidate['pointer_ref']==pointer['pointer_id'] and candidate['local_request_ref']==request['request_id']
        and candidate['foreign_publisher']==body['publisher'] and candidate['foreign_revision']==body['source_revision']
        and candidate['foreign_source_ref']==body['source_record_ref'] and candidate['creates_permission'] is False
        and type(candidate['validation_results']) is dict
        and set(candidate['validation_results'])=={'shape','signature','integrity','arithmetic','provenance',
            'temporal','scope','status','conflict','local_policy'}
        and all(value is True for value in candidate['validation_results'].values()),
        'stage08_replay_gate5_import_join')
    signed_envelope(record['descriptor'],'POINTER',manifest['manifest_id'].split(':',1)[1])
    signed_envelope(bundle['release'],'RELEASE',manifest['manifest_id'].split(':',1)[1])
    status=record['status'];shape(status,('commitment','signature','value'))
    shape(status['value'],GATE5_FIELDS['status']);entry=status['value']['entry'];shape(entry,GATE5_FIELDS['entry'])
    require(status['value']['version']=='g51.status.v01' and entry['version']=='g51.entry.v01'
        and entry['state']=='ACTIVE'
        and all(type(status['value'][k]) is int for k in ('request_revision','checked_at','valid_until'))
        and entry['entry_hash']==digest({k:v for k,v in entry.items() if k!='entry_hash'})
        and candidate['status_entry_hash']==entry['entry_hash'] and entry['pointer_id']==pointer['pointer_id']
        and status['value']['requested_pointer_hash']==digest(pointer)
        and entry['publisher_root_id']==pointer['publisher_root_id']
        and entry['stream_id']==pointer['revocation_stream_id']
        and status['value']['requester']==request['requester']
        and status['value']['subject_request_ref']==request['request_id']
        and all(status['value'][k]==request[k] for k in ('request_revision','nonce'))
        and 0<=status['value']['checked_at']<status['value']['valid_until']<=status['value']['checked_at']+60, 'stage08_replay_gate5_status_join')
    signed_envelope(status,'STATUS',manifest['manifest_id'].split(':',1)[1])
    require(all(envelope['commitment']['owner_root_id']==body['publisher']
        and envelope['commitment']['key_id']==pointer['publisher_key_id']
        for envelope in (record['descriptor'],bundle['release'],status)), 'stage08_replay_gate5_publisher_key_join')
    require(record['review']['result']['decision']=='ACCEPT', 'stage08_replay_gate5_captured_acceptance')
    return dict(manifest_id=manifest['manifest_id'],body_sha256=body_hash,body_bytes=len(raw),
        publisher=body['publisher'],source_revision=body['source_revision'])


def _authority_plain_frozen_json(value, depth=0):
    """Decode only a declared nominal frozen-JSON field, never arbitrary objects."""
    require(depth<=64,'stage08_replay_frozen_json_depth')
    if type(value)is dict:
        shape(value,('items',),'stage08_replay_frozen_json_shape')
        rows=value['items'];require(type(rows)is list and all(type(row)is list and len(row)==2
            and type(row[0])is str for row in rows),'stage08_replay_frozen_json_pairs')
        names=[row[0]for row in rows]
        require(names==sorted(names)and len(names)==len(set(names)),'stage08_replay_frozen_json_keys')
        return {name:_authority_plain_frozen_json(item,depth+1)for name,item in rows}
    if type(value)is list:return [_authority_plain_frozen_json(item,depth+1)for item in value]
    require(value is None or type(value)in(str,int,float,bool),'stage08_replay_frozen_json_scalar')
    canonical(value)
    return value


def _authority_plain_source_context(value):
    """Exact authority.plain versus nominal-graph codec at typed Root input fields.

    These paths are declared ContinuousDeltaSourceContext / G2D / G2C / carrier
    fields. Other JSON, including a user dictionary named items, is untouched.
    """
    result=decode(canonical(value))
    for path in (('baseline_g2d_execution_bundle','source_context','g2c_source_context','g2b_root_decision_input'),
            ('baseline_g2d_execution_bundle','source_context','root_decision_input'),
            ('g2c_source_context','g2b_root_decision_input'),('informational_carrier','root_input')):
        current=result
        for name in path:
            require(type(current)is dict and name in current,'stage08_replay_plain_root_input_path')
            current=current[name]
        fields=('post_vv_bundle','gt_advisory','policy_state','permission_state','temporal_state',
            'conflict_state','prior_root_state')
        shape(current,('decision_input_id','transaction_id','target_root_id','root_review_packet',*fields),
            'stage08_replay_plain_root_input_shape')
        for name in fields:current[name]=_authority_plain_frozen_json(current[name])
        packet=current['root_review_packet']
        require(type(packet)is dict and type(packet.get('synthesis_proposal'))is dict,
            'stage08_replay_plain_root_packet')
        claims=packet['synthesis_proposal'].get('normalized_claims')
        require(type(claims)is list,'stage08_replay_plain_root_claims')
        for claim in claims:
            shape(claim,('claim_id','subject','predicate','object_or_value','time_envelope_ref',
                'provenance_refs','evidence_refs','confidence_micros','source_role','source_mode','authority_class'),
                'stage08_replay_plain_claim_shape')
            claim['object_or_value']=_authority_plain_frozen_json(claim['object_or_value'])
    return result


def native_capture_input_join(capture_wrapper, input_wrapper, bundle, *, task_id,
        input_projection='DIRECT_PUBLIC_JSON'):
    """Join preserved public inputs to this result; create no live native object."""
    for wrapper in (capture_wrapper, input_wrapper):
        shape(wrapper, ('classification','type','body'))
        require(wrapper['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
            and wrapper['type'] == 'builtins.dict', 'stage08_replay_native_input_envelope')
    capture_body, input_body = capture_wrapper['body'], input_wrapper['body']
    shape(capture_body, ('capture','observed_artifact','invalidation'))
    shape(input_body, ('graph','arguments'))
    arguments = input_body['arguments']
    joined = ('source_context','source_bindings','changed_field_bindings',
        'changed_artifact_bindings','delta','dependency_edges','dependency_graph')
    shape(arguments, (*joined, 'retained_profile'))
    require(input_projection in('DIRECT_PUBLIC_JSON','AUTHORITY_PLAIN_FROZEN_JSON_V01'),
        'stage08_replay_native_input_projection')
    projected=dict(arguments)
    if input_projection=='AUTHORITY_PLAIN_FROZEN_JSON_V01':
        projected['source_context']=_authority_plain_source_context(arguments['source_context'])
    require(type(bundle) is dict and all(name in bundle and projected[name] == bundle[name]
        for name in joined), 'stage08_replay_native_input_bundle_join')
    require(arguments['retained_profile'] == bundle['recomputation_plan']['retained_profile']
        == bundle['recomputed_g2d_execution_bundle'].get('retained_profile'),
        'stage08_replay_native_retained_profile_join')
    context, delta = arguments['source_context'], arguments['delta']
    require(type(context) is dict and context.get('source_authority_kind') == 'INFORMATIONAL'
        and type(delta) is dict and delta.get('request_id') == task_id,
        'stage08_replay_native_input_task_join')
    plan = input_body['graph']
    # This is the producer's descriptive application plan, not native authority.
    # Its public source mapping joins the native inputs; business planning is not
    # recreated from JSON or equated with the native dependency-graph object.
    shape(plan, ('affected_work','changed_index','changed_sources','native_scope',
        'native_source_groups','retained_business_claims_checked','retained_work','route',
        'schema','source_claim_dependencies','source_revisions','task_spec_sha256',
        'verify_candidate_sha256','work_nodes'))
    require(plan['schema'] == 'radik.dynamic.source_work_graph.v01'
        and type(plan['retained_business_claims_checked']) is bool
        and all(type(plan[name]) is list for name in ('affected_work','retained_work','work_nodes'))
        and type(plan['source_claim_dependencies']) is dict, 'stage08_replay_native_graph_schema')
    hash_value(plan['task_spec_sha256'])
    if plan['verify_candidate_sha256'] is not None:hash_value(plan['verify_candidate_sha256'])
    revisions, changed = plan.get('source_revisions'), plan.get('changed_index')
    require(type(revisions) is list and 1 <= len(revisions) <= 4
        and type(changed) is int and 0 <= changed < len(revisions), 'stage08_replay_native_graph_sources')
    for row in revisions:
        shape(row, ('source_ref','old_revision','old_sha256','new_revision','new_sha256'))
    names = [row['source_ref'] for row in revisions]
    require(all(type(name) is str and name for name in names) and len(set(names)) == len(names)
        and plan.get('changed_sources') == [names[changed]], 'stage08_replay_native_graph_sources')
    for field, revision_key, hash_key in (('baseline_source_artifacts','old_revision','old_sha256'),
            ('observed_source_artifacts','new_revision','new_sha256')):
        payloads = [row.get('payload') for row in context[field] if type(row) is dict
            and type(row.get('payload')) is dict and 'source_ref' in row['payload']]
        require(len(payloads) == len(revisions) and all(sum(payload.get('source_ref') == row['source_ref']
            and payload.get('source_revision') == row[revision_key]
            and payload.get('content_sha256') == row[hash_key] for payload in payloads) == 1
            for row in revisions), 'stage08_replay_native_graph_source_join')
    require(plan.get('route') in ('short','decomposed','nested'), 'stage08_replay_native_graph_route')
    full = plan['route'] == 'short' or len(revisions) == 1
    groups = [list(range(len(revisions)))] * 3 if full else [
        list(range(0,len(revisions),2)), list(range(1,len(revisions),2))]
    require(plan.get('native_source_groups') == groups and plan.get('native_scope') == (
        'FULL_CLOSURE_NO_RETAINED_PROOF' if full else 'STRICT_SUBSET_ONE_NATIVE_CHILD')
        and arguments['retained_profile'] == (None if full else 'fractal_retained_work_v01'),
        'stage08_replay_native_graph_scope_join')
    capture, invalidation = capture_body['capture'], capture_body['invalidation']
    shape(capture, ('baseline_bundle','capture_ordinal','carrier','current_root_review',
        'evaluation_context_id','evaluation_time','evaluation_time_source','host_revision',
        'logical_time_bridge','observations','origin_enrollment','owning_root_id',
        'source_revision','transaction_id'))
    shape(invalidation, ('baseline_artifact_id','capture_ordinal','carrier_id',
        'current_root_decision_id','dependency_id','evaluation_context_id','evaluation_time',
        'evaluation_time_source','host_revision','invalidation_id','observation_id',
        'observed_artifact','source_revision'))
    require(capture['baseline_bundle'] == context['baseline_g2d_execution_bundle']
        and capture['carrier'] == context['informational_carrier']
        and invalidation == context['informational_invalidation']
        and capture_body['observed_artifact'] == invalidation['observed_artifact']
        and capture_body['observed_artifact'] in context['observed_source_artifacts'],
        'stage08_replay_native_capture_source_join')
    origin, review, carrier = capture['origin_enrollment'], capture['current_root_review'], capture['carrier']
    require(type(origin) is dict and origin.get('baseline_bundle') == capture['baseline_bundle']
        and origin.get('carrier') == carrier, 'stage08_replay_native_capture_origin_join')
    shape(review, ('carrier_id','evaluation_context_id','evaluation_time','evaluation_time_source',
        'observation_ids','root_input','root_kernel','root_result','source_revision'))
    require(type(carrier) is dict and capture['transaction_id'] == carrier['transaction_id']
        == delta['transaction_id'] and capture['owning_root_id'] == carrier['owning_root_id']
        == delta['owning_root_id'] and carrier['task_id'] == task_id
        and review['root_kernel'] == context['root_kernel']
        and review['carrier_id'] == invalidation['carrier_id'] == carrier['carrier_id']
        and review['root_result']['decision_id'] == invalidation['current_root_decision_id']
        and all(capture[name] == invalidation[name] for name in ('capture_ordinal',
            'evaluation_context_id','evaluation_time','evaluation_time_source','host_revision','source_revision'))
        and all(review[name] == invalidation[name] for name in ('evaluation_context_id',
            'evaluation_time','evaluation_time_source','source_revision')),
        'stage08_replay_native_capture_review_join')
    observations = capture['observations']
    require(type(observations) is list and all(type(row) is dict and 'observation_id' in row
        for row in observations) and review['observation_ids'] == [row['observation_id'] for row in observations]
        and sum(row['observation_id'] == invalidation['observation_id'] for row in observations) == 1,
        'stage08_replay_native_capture_observation_join')


class CapturedGraph:
    """One bounded, read-only walk of admitted record roles and exact edges."""
    def __init__(self, context, read, *, historical_inventory_context=None):
        self.context, self.read = context, read
        self.historical_inventory_context=historical_inventory_context
        self.historical_inventory_joins=[]
        if historical_inventory_context is not None:
            require(_reviewed_source53_inventory_context(historical_inventory_context) is historical_inventory_context
                and context_value(historical_inventory_context)==context,
                'stage08_replay_historical_inventory_graph')
        self.actual_workers=[]
        self.nodes, self.active, self.occurrences = {}, set(), []
        self.bundles, self.bundle_ids, self.provenance_joins = [], {}, []
        self.witness_rows, self.native_results, self.invocations, self.accepted_results = [], {}, {}, {}

    def source_provenance(self, containing, role, pattern, pointer, value, *, sized):
        if type(value) is not dict or value.get('classification')!='application':
            return provenance(value,sized=sized,fields=value.keys())
        require(self.historical_inventory_context is not None,
            'stage08_replay_historical_inventory_scope_required')
        require((role,pattern)==('WORKER_MANIFEST','/files/*')
            and containing==SOURCE53_ENGINEERING_INVENTORY['manifest_ref'],
            'stage08_replay_historical_inventory_manifest_edge')
        require(pointer in SOURCE53_ENGINEERING_INVENTORY['rows']
            and value==SOURCE53_ENGINEERING_INVENTORY['rows'][pointer],
            'stage08_replay_historical_inventory_tuple')
        # Validate the interpreted descriptive class through the unchanged strict
        # public validator. The original row and occurrence retain application.
        provenance(dict(value,classification='engineering_source'),sized=sized,fields=value.keys())
        self.historical_inventory_joins.append(dict(manifest_ref=containing,pointer=pointer,
            original_row=decode(canonical(value)),interpreted_classification='engineering_source',
            profile=SOURCE53_ENGINEERING_INVENTORY['profile'],creates_authority=False))

    def node(self, ref, role):
        if role.startswith('TOP:'):
            rows = [row for row in self.context['records'] if row['reference'] == ref and 'TOP:' + row['role'] == role]
            require(len(rows) == 1, 'stage08_replay_sealed_target_identity')
            if self.context['adapter_id'] in SESSION_ADAPTERS:
                fields=session_sink_fields(self.context)
                try:
                    reference(ref, fields=fields)
                    if fields==PORTABLE_FIELDS:
                        require(ref['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY',
                            'stage08_replay_portable_reference_classification')
                except ValueError as error:
                    error.replay_failure_context=dict(producer_role=role,pointer='',
                        replay_profile=self.context['replay_profile'],adapter_id=self.context['adapter_id'],
                        expected_reference_fields=list(fields),observed_reference_fields=sorted(ref))
                    raise
        key = (ref['path'],ref['sha256'],role)
        require(key not in self.active, 'stage08_replay_reference_cycle')
        if key in self.nodes:return self.nodes[key]
        require(len(self.nodes)<8192, 'stage08_replay_nested_bound')
        value = self.read(ref, unsized=(role=='ARCHIVE_INPUT_SOURCE'))
        if role.startswith('TOP:') and self.context['adapter_id']in SESSION_ADAPTERS:
            shape(value,('classification','type','body'))
            require(value['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and value['type']=='builtins.dict',
                'stage08_replay_session_envelope')
            value=value['body']
        if role not in ('DYNAMIC_NATIVE_CONSUMER','DYNAMIC_NATIVE_WITNESS','ARCHIVE_JSON_GRAPH_PART'):
            envelope(role,value)
        else:
            require(self.context['replay_profile']==GRAPH_PROFILE,'stage08_replay_graph_profile_required')
        self.nodes[key] = value; self.active.add(key)
        try:
            if role=='DYNAMIC_NATIVE_CONSUMER':self.current_native_consumer(ref,value)
            elif role=='ARCHIVE_JSON_GRAPH_PART':
                require(type(value)is dict and ((value.get('schema')=='radik.archival_json_graph.v01'and set(value)=={'schema','nodes'})
                    or (value.get('schema')=='radik.archival_json_graph_manifest.v01'and set(value)=={'schema','chunks','node_count'})),
                    'stage08_replay_graph_part_schema')
            self.walk(ref,role,value,'',0)
            self.witnesses(ref,role,value)
        finally:self.active.remove(key)
        return value

    def current_native_consumer(self, containing, wrapper):
        from . import native_consumer, witness_graph
        from pathlib import Path
        shape(wrapper,('classification','type','body'))
        require(wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
            and wrapper['type']=='builtins.dict','stage08_replay_native_consumer_envelope')
        value=wrapper['body']
        primary=[row for row in self.context['records']if row['role']=='primary_intake']
        require(len(primary)==1,'stage08_replay_native_consumer_task_anchor')
        intake=self.node(primary[0]['reference'],'TOP:primary_intake')
        require(value['owner_operation_id'].replace('-','')==self.context['operation_id'],
            'stage08_replay_native_consumer_operation')
        native_consumer.validate(value,task_id=intake['task_id'],operation_id=value['owner_operation_id'])
        required={'dynamic_delta.py','native_consumer.py','witness_graph.py'}
        require(value['source_identity_sha256']==self.context['current_source_identity_sha256'],
            'stage08_replay_native_consumer_source_identity')
        dependencies=self.context['producer_sources']
        for name in required:
            selected=[row for row in dependencies if row['path'].endswith('/candidate_checkout/app/'+name)]
            require(len(selected)==1,'stage08_replay_native_consumer_source_closure')
            require(any(capture['historical_source_ref']==selected[0]for capture in self.context['producer_source_captures']),
                'stage08_replay_native_consumer_captured_code')
        opened={}
        for name in ('capture','native_input','archival_witness'):
            locator=value[name]
            ref=dict(path=locator['artifact_path'],sha256=locator['artifact_sha256'],size_bytes=locator['artifact_bytes'])
            reference(ref,fields=RAW_FIELDS)
            role='DYNAMIC_NATIVE_WITNESS'if name=='archival_witness'else'REQUIRED_OWNED_UNCLASSIFIED'
            opened[name]=self.node(ref,role)
            self.occurrence(containing,'DYNAMIC_NATIVE_CONSUMER','/body/'+name,ref,'OWNED_ARTIFACT_BYTES','TYPED_ARCHIVAL_CUSTODY_V03')
        archive=opened['archival_witness']
        shape(archive,('classification','type','body'))
        require(archive['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
            and archive['type']=='builtins.dict','stage08_replay_native_archive_envelope')
        body=archive['body'];shape(body,('schema','graph_storage_root','material_graph','live_authority_restored'))
        require(body['schema']=='radik.dynamic_delta.native_witness.v02'
            and body['live_authority_restored']is False,'stage08_replay_native_archive_schema')
        base=Path(self.context['artifact_root'])/witness_graph.relative(body['graph_storage_root'])
        require(base.name=='native_e_'+value['e_call_id'],'stage08_replay_native_consumer_call_binding')
        def read_chunk(locator):
            witness_graph.relative(locator['object_path'])
            ref=dict(path=str(base/locator['object_path']),sha256=locator['object_sha256'],size_bytes=locator['object_bytes'])
            self.node(ref,'ARCHIVE_JSON_GRAPH_PART')
            self.occurrence(containing,'DYNAMIC_NATIVE_CONSUMER','/body/archival_witness',ref,
                'OWNED_ARTIFACT_BYTES','FULL_GRAPH_BODY_CLOSURE_V03')
            return self.read(ref,raw_bytes=True)
        nodes=witness_graph.load_graph(base,body['material_graph'],read_chunk=read_chunk)
        material=decode(b''.join(witness_graph.canonical_parts(nodes,body['material_graph']['root_node'])))
        shape(material,('bundle','consumer'))
        require(material['consumer']==value['consumer'],'stage08_replay_native_consumer_archive_join')
        bundle=material['bundle'];actual=value['native_binding']
        expected=dict(runtime_report_id=bundle['runtime_report']['report_id'],
            recomputation_result_id=bundle['recomputation_result']['recomputation_result_id'],
            recomputation_plan_id=bundle['recomputation_plan']['recomputation_plan_id'],
            final_root_decision_id=bundle['final_root_decision_result']['decision_id'],
            trace_id=bundle['runtime_report']['trace_id'],delta_id=bundle['runtime_report']['delta_id'])
        require(actual==expected,'stage08_replay_native_result_binding')
        native_capture_input_join(opened['capture'], opened['native_input'], bundle,
            task_id=value['task_id'],input_projection=('AUTHORITY_PLAIN_FROZEN_JSON_V01'
                if self.context['adapter_id']in SESSION_ADAPTERS and session_sink_fields(self.context)==RAW_FIELDS
                else 'DIRECT_PUBLIC_JSON'))
        # Full-proof administrative replay still opens strict owned references
        # in the reconstructed public material. The live service reader does not.
        self.walk(containing,'REQUIRED_OWNED_UNCLASSIFIED',material,'/reconstructed_native_material',0)

    def walk(self, containing, role, value, pointer, depth):
        require(depth<=64, 'stage08_replay_json_depth')
        keys = tuple(EDGES)
        if self.context['replay_profile'] == GRAPH_PROFILE:
            keys += tuple(GRAPH_EDGES)
        choices = [(pattern, *edge_contract(self.context, r, pattern)[:2])
            for r, pattern in keys if r == role and matches(pointer, pattern)]
        require(len(choices)<=1, 'stage08_replay_ambiguous_domain')
        if choices:
            pattern,domain,target=choices[0]
            try:
                sized=edge_reference(self.context,role,pattern,value)
                if domain=='OWNED_ARTIFACT_BYTES':
                    self.node(value,target)
                elif domain=='CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE':
                    self.source_provenance(containing,role,pattern,pointer,value,sized=sized)
                elif domain=='HISTORICAL_DERIVATION_DECLARATION':
                    require(value in self.context['historical_derivation_refs'], 'stage08_replay_derivation_binding')
                elif domain=='GATE5_BUNDLE_LOCAL_PAYLOAD':
                    require(value['path']=='body.json', 'stage08_replay_gate5_body_locator')
                self.occurrence(containing,role,pointer,value,domain,pattern)
            except (ValueError,KeyError,TypeError) as error:
                if not hasattr(error,'replay_failure_context'):
                    error.replay_failure_context=dict(artifact_ref=containing,producer_role=role,
                        pointer=('/body'+pointer if role.startswith('TOP:')
                            and self.context['adapter_id']in SESSION_ADAPTERS else pointer),
                        pattern=pattern,expected_encoding=(list(session_sink_fields(self.context)) if (role,pattern)
                            in SESSION_PORTABLE_RETURN_EDGES and self.context['adapter_id']in SESSION_ADAPTERS
                            else 'ADMITTED_EDGE_FIELDS'),observed_keys=[name for name in
                            ('path','sha256','bytes','size_bytes','classification') if type(value) is dict and name in value],
                        observed_field_count=len(value) if type(value) is dict else None)
                raise
        elif type(value) is dict and {'path','sha256'} <= set(value) and ('bytes' in value or 'size_bytes' in value):
            reference(value)
            self.node(value,'REQUIRED_OWNED_UNCLASSIFIED')
            self.occurrence(containing,role,pointer,value,'OWNED_ARTIFACT_BYTES','UNCLASSIFIED_STRICT_OWNED')
        # Continue through reference objects too: an extra nested reference never
        # inherits an exemption from its containing provenance field.
        if type(value) is dict:
            for key,item in value.items():
                require(type(key) is str, 'stage08_replay_json_key')
                self.walk(containing,role,item,pointer+'/'+key.replace('~','~0').replace('/','~1'),depth+1)
        elif type(value) is list:
            for i,item in enumerate(value):self.walk(containing,role,item,pointer+'/'+str(i),depth+1)

    def occurrence(self, containing,role,pointer,value,domain,edge):
        require(len(self.occurrences)<32768, 'stage08_replay_occurrence_bound')
        physical_pointer=('/body'+pointer if role.startswith('TOP:')
            and self.context['adapter_id']in SESSION_ADAPTERS else pointer)
        self.occurrences.append(dict(containing_artifact_ref=containing,producer_role=role,pointer=physical_pointer,
            reference=value,domain=domain,edge=edge,verification=('EXACT_OWNED_BYTES' if domain=='OWNED_ARTIFACT_BYTES'
                else 'CAPTURED_TYPED_BINDING_NOT_CURRENT_AUTHORITY')))

    def add(self, mapping, identity, value, reason):
        require(type(identity) is str and identity,reason)
        require(identity not in mapping or mapping[identity]==value,reason)
        mapping[identity]=value

    def native(self,value):
        shape(value,('actual_implementation_sha256','admission_id','consumed_input_sha256','execution_attempt_id',
            'invocation_id','outcome','output','output_validation','result_id'))
        require(type(value['output']) is list and type(value['invocation_id']) is str,
            'stage08_replay_native_result_shape')
        self.add(self.native_results,value['result_id'],value,'stage08_replay_result_equivocation')

    def invocation(self,value):
        shape(value,('admission_id','candidate_id','definition_id','execution_attempt_id','input_validation','inputs',
            'invocation_id','owning_root_id','packet_id','resource_refs','task_id','work_instance_id'))
        require(type(value['inputs']) is list,'stage08_replay_invocation_shape')
        self.add(self.invocations,value['invocation_id'],value,'stage08_replay_invocation_equivocation')

    def archive_history_row(self,value,pointer,item):
        shape(item,('consumed_fields','invocation','reasons','result','revision_id','status','task_id','work_id'),
            'stage08_replay_corroborating_work_row')
        parts=pointer.split('/')
        history=value['continuation']['history'][int(parts[3])]
        ordinal=int(parts[7])
        require(type(history) is list and len(history)==4 and type(history[1]) is list
            and ordinal<len(history[1]) and item==history[1][ordinal],
            'stage08_replay_corroborating_history_join')
        candidate=history[0]['candidate']
        require(item['task_id']==candidate['task_id'] and item['revision_id']==candidate['revision_id']
            and ordinal<len(history[0]['ordered_work_ids'])
            and item['work_id']==history[0]['ordered_work_ids'][ordinal]
            and sum(row['work_id']==item['work_id'] for row in candidate['items'])==1,
            'stage08_replay_corroborating_history_identity')
        if item['invocation'] is None or item['result'] is None:
            require(item['invocation'] is None and item['result'] is None
                and item['consumed_fields']==[] and (
                    (item['status']=='NEEDS_CAPABILITY' and item['reasons']==['work_unknown_capability'])
                    or (item['status']=='BLOCKED_REQUIRED_OUTPUT' and item['reasons']==['work_required_parent'])),
                'stage08_replay_corroborating_nonexecution')
            return
        self.native(item['result'])

    def dynamic_payload_row(self,value,pointer,item):
        """Corroborate an artifact row, including an actually skipped Work guard."""
        body=value['body'];rows=body['results'];ordinal=int(pointer.split('/')[-1])
        require(type(rows)is list and ordinal<len(rows)and rows[ordinal]==item,
            'stage08_replay_dynamic_payload_row_join')
        shape(item,('task_id','revision_id','work_id','status','invocation','result','consumed_fields','reasons'))
        candidate=body['program']['candidate']
        require(item['task_id']==candidate['task_id']and item['revision_id']==candidate['revision_id']
            and ordinal<len(body['program']['ordered_work_ids'])
            and item['work_id']==body['program']['ordered_work_ids'][ordinal],
            'stage08_replay_dynamic_payload_identity')
        if item['invocation']is not None and item['result']is not None:
            self.native(item['result']);return
        require(item['invocation']is None and item['result']is None
            and item['status']=='SKIPPED_GUARD_FALSE'and item['reasons']==['work_guard_false'],
            'stage08_replay_dynamic_nonexecution')
        selected=[row for row in candidate['items']if row['work_id']==item['work_id']]
        require(len(selected)==1,'stage08_replay_dynamic_guard_item')
        guard=selected[0]['guard'];shape(guard,('predecessor_work_id','output_field','expected_type'))
        previous=[row for row in rows[:ordinal]if row['work_id']==guard['predecessor_work_id']]
        require(len(previous)==1 and previous[0]['status']=='COMPLETED'
            and previous[0]['result']is not None and guard['expected_type']=='BOOLEAN',
            'stage08_replay_dynamic_guard_predecessor')
        result=previous[0]['result']
        require(result['outcome']=='SUCCEEDED'and sum(row['parameter_name']==guard['output_field']
            and row['value_type']=='BOOLEAN'and row['value']is False for row in result['output'])==1
            and type(item['consumed_fields'])is list and any(
                row['source_artifact_id']==result['result_id']and row['output_field']=='/'+guard['output_field']
                and row['disposition']=='USED'for row in item['consumed_fields']),
            'stage08_replay_dynamic_guard_false_witness')

    def witnesses(self,ref,role,value):
        description=WITNESSES.get(role,{})
        for kind,patterns in description.items():
            for pattern in patterns:
                for pointer,item in at(value,pattern):
                    try:
                        if kind=='accepted_paths':
                            require(type(item.get('content')) is str,'stage08_replay_accepted_shape')
                            self.add(self.accepted_results,item['result_id'],item,'stage08_replay_accepted_equivocation')
                        elif kind=='invocation_paths':self.invocation(item)
                        elif kind in ('native_result_paths','corroborating_result_paths'):self.native(item)
                        elif kind=='corroborating_work_row_paths':
                            if role=='DYNAMIC_NATIVE_WORK':self.dynamic_payload_row(value,pointer,item)
                            else:self.archive_history_row(value,pointer,item)
                        elif kind=='work_row_paths':
                            require(type(item) is dict and {'invocation','result'}<=set(item),
                                'stage08_replay_work_row')
                            if item['invocation'] is None or item['result'] is None:
                                require(item['invocation'] is None and item['result'] is None,
                                    'stage08_replay_partial_work_observation')
                                continue
                            self.invocation(item['invocation']); self.native(item['result'])
                            require(item['result']['invocation_id']==item['invocation']['invocation_id']
                                and item['result']['admission_id']==item['invocation']['admission_id']
                                and item['result']['execution_attempt_id']==item['invocation']['execution_attempt_id'],
                                'stage08_replay_work_result_join')
                            self.witness_rows.append(item)
                    except (ValueError,KeyError,TypeError,IndexError) as error:
                        physical_pointer=('/body'+pointer if role.startswith('TOP:')
                            and self.context['adapter_id']in SESSION_ADAPTERS else pointer)
                        error.replay_failure_context=dict(artifact_ref=ref,producer_role=role,
                            pointer=physical_pointer,witness_kind=kind,pattern=pattern,
                            value_type=type(item).__name__,keys=sorted(item)[:32] if type(item) is dict else None)
                        raise

    def manifest(self, ref):
        value=self.node(ref,'WORKER_MANIFEST'); pins={}
        require(type(value['files']) is list and 0<len(value['files'])<=8192,
            'stage08_replay_inventory_bound')
        for row in value['files']:
            require(row['path'] not in pins,'stage08_replay_inventory_equivocation'); pins[row['path']]=row
        for field in ('candidate_root','reference_root','environment_root','site_root'):
            path_value(value[field]);require(PurePosixPath(value[field]).is_absolute(),'stage08_replay_runtime_root')
        for field in ('directory_paths','import_paths','peer_read_paths','startup_absent_paths',
                'startup_pth_files','worker_import_paths'):
            require(type(value[field]) is list and len(value[field])<=8192,'stage08_replay_runtime_paths')
            for path in value[field]:path_value(path)
        runtime=value['python_runtime_binding']
        shape(runtime,('schema','framework_runtime_ref','live_memory_binary_attestation','relationship',
            'requested_launcher_ref','runtime_observation'))
        require(runtime['schema']=='radik.stage08.hop3.python_runtime_binding.v01'
            and runtime['live_memory_binary_attestation'] is False, 'stage08_replay_runtime_binding')
        for row in (value['dependency_lock_ref'],value['wasmtime_library_ref'],value['wasmtime_metadata_ref'],
                runtime['framework_runtime_ref'],runtime['requested_launcher_ref']):
            require(row['path'] in pins and all(pins[row['path']][k]==row[k] for k in ('sha256','size_bytes')),
                'stage08_replay_manifest_pin_join')
        if 'fixture_projection' in value:
            projection=value['fixture_projection']
            shape(projection,('case','classification','fixture_admission_template_ref','production_owner_execution','source_generation'))
            require(projection['production_owner_execution'] is False
                and projection['source_generation']==self.context['source_generation'],
                'stage08_replay_fixture_derivation_scope')
        return value,pins

    def observations(self,observation,pins,observer_io_path):
        shape(observation,('builtins_or_namespaces','modules'))
        require(type(observation['modules']) is list and len(observation['modules'])<=4096
            and type(observation['builtins_or_namespaces']) is list,'stage08_replay_observation_bound')
        names=set()
        for row in observation['modules']:
            require(row['module'] not in names,'stage08_replay_module_equivocation');names.add(row['module'])
            require(row['spec_name'] is not None or row['module']=='stage07_worker_observation_io'
                and row['path']==observer_io_path, 'stage08_replay_observed_module_origin')
            require(row['path'] in pins and row['sha256']==pins[row['path']]['sha256'],
                'stage08_replay_observed_source_join')

    def worker_joins(self):
        for (path,sha,role),value in tuple(self.nodes.items()):
            if role=='TOP:worker_route_open':
                manifest,pins=self.manifest(value['manifest_ref']);launch=self.node(value['launch_ref'],'WORKER_LAUNCH')
                require(launch['code_manifest_ref']==value['manifest_ref']
                    and launch['operation_id']==self.context['operation_id'], 'stage08_replay_worker_launch_join')
                paths=(str(PurePosixPath(manifest['reference_root'])/'hedgehog/wasm_pure_worker_v01.py'),
                    str(PurePosixPath(manifest['candidate_root'])/'config/worker_bootstrap/sitecustomize.py'))
                require(value['native_worker_ref']==pins.get(paths[0]) and value['observer_ref']==pins.get(paths[1]),
                    'stage08_replay_worker_executable_join')
            elif role=='TOP:worker_observation_complete':
                require(value['worker_count']==len(value['workers'])==2 and value['native_worker_unchanged'] is True
                    and value['model_calls']==0,'stage08_replay_worker_count')
                jobs=set()
                for row in value['workers']:
                    shape(row,('intent_ref','started_ref','closed_ref','actual_result_ref','process_reaped_basis'))
                    intent=self.node(row['intent_ref'],'WORKER_INTENT');start=self.node(row['started_ref'],'WORKER_START')
                    close=self.node(row['closed_ref'],'WORKER_CLOSED');actual=self.node(row['actual_result_ref'],'WORKER_RESULT')
                    launch=self.node(intent['launch_ref'],'WORKER_LAUNCH');manifest,pins=self.manifest(intent['source_manifest_ref'])
                    require(intent['job_id'] not in jobs,'stage08_replay_worker_job_equivocation');jobs.add(intent['job_id'])
                    require(start['job_id']==close['job_id']==intent['job_id']
                        and start['request_sha256']==close['request_sha256']==intent['request_sha256']
                        and start['input_path']==intent['input_path'] and start['native_span_id']==intent['native_span_id']
                        and start['parent_pid']==close['parent_pid']==intent['parent_pid']
                        and start['pid']==close['pid'] and type(start['pid']) is int and start['pid']>0
                        and close['started_ref']==row['started_ref']
                        and start['launch_ref']==intent['launch_ref']
                        and start['source_manifest_ref']==intent['source_manifest_ref']==launch['code_manifest_ref']
                        and start['operation_id']==launch['operation_id']==self.context['operation_id'],
                        'stage08_replay_worker_association')
                    require(intent['job_id']==hashlib.sha256((intent['input_path']+'\0'+intent['request_sha256']).encode()).hexdigest(),
                        'stage08_replay_worker_request_identity')
                    observer=str(PurePosixPath(manifest['candidate_root'])/'config/worker_bootstrap/sitecustomize.py')
                    worker=str(PurePosixPath(manifest['reference_root'])/'hedgehog/wasm_pure_worker_v01.py')
                    require(start['observer_ref']==pins.get(observer) and intent['native_argv']==[
                        manifest['python_runtime_binding']['requested_launcher_ref']['path'],'-B','-m','hedgehog.wasm_pure_worker_v01']
                        and start['native_worker_unchanged'] is True, 'stage08_replay_worker_argv')
                    io_path=str(PurePosixPath(manifest['candidate_root'])/'config/stage07_io.py')
                    self.observations(start['startup_observation'],pins,io_path)
                    self.observations(close['loaded_source'],pins,io_path)
                    require(close['wasmtime_library_ref']==manifest['wasmtime_library_ref']
                        and close['wasmtime_metadata_ref']==manifest['wasmtime_metadata_ref']
                        and close['engine_library_observed'] is True,'stage08_replay_worker_engine_join')
                    for library in close['dynamic_libraries']:
                        require(library['path'] in pins and library['sha256']==pins[library['path']]['sha256'],
                            'stage08_replay_library_join')
                    require(actual['stdout_ref']['sha256']==close['stdout_sha256']
                        and actual['stderr_ref']['sha256']==close['stderr_sha256']
                        and actual['status']==close['terminal_status'] and actual['phase']==close['terminal_phase']
                        and actual['process_reaped'] is True and actual['engine_version']=='48.0.0'
                        and actual['profile_version']=='pure-i32-closed-v01' and actual['return_code'] in (0,1)
                        and actual['wasm_sha256']==hashlib.sha256(bytes.fromhex(actual['wasm_hex'])).hexdigest(),
                        'stage08_replay_worker_result_binding')
                    self.actual_workers.append(actual)
                    self.provenance_joins.append(dict(worker_job=intent['job_id'],manifest_ref=intent['source_manifest_ref'],
                        observed_modules=len(start['startup_observation']['modules'])+len(close['loaded_source']['modules']),
                        dynamic_libraries=len(close['dynamic_libraries']),process_reaped_basis=row['process_reaped_basis']))
            elif role=='TOP:worker_route_closed':
                launch=self.node(value['launch_ref'],'WORKER_LAUNCH')
                observation=self.node(value['worker_observation_ref'],'TOP:worker_observation_complete')
                require(value['operation_id']==launch['operation_id']==self.context['operation_id']
                    and value['actual_results_verified'] is True and value['launched']==observation['worker_count']
                    and value['unconfirmed_worker_results']==0 and value['environment_restored'] is True
                    and value['temporary_directory_restored'] is True,'stage08_replay_worker_close_join')

    def bundle_joins(self):
        for (path,sha,role),value in tuple(self.nodes.items()):
            imports=[];accepted=None
            if role=='TOP:peer_current_for_task':
                accepted=self.node(value['accepted_ref'],'PEER_ACCEPTED')
                require(accepted==value['accepted'] and accepted['import_record']==value['import_record'],
                    'stage08_replay_peer_accepted_bytes')
                native=accepted['work']['native_evidence']
                require(native['result']['result_id']==value['result_id']
                    and native['invocation']['invocation_id']==value['invocation_id']
                    and app_digest(native['result'])==value['result_sha256']
                    and accepted['work']['artifact']['artifact_id']==value['work_artifact_id']
                    and value['output_text']==app_canonical(accepted['actual_output']).decode()
                    and value['owner_operation_id']=='operation:stage08:'+self.context['operation_id']
                    and self.context['transaction_id']=='transaction:'+value['owner_task_id'],
                    'stage08_replay_peer_owner_join')
                imports=[('/import_record',value['import_record']),('/accepted/import_record',accepted['import_record'])]
            elif role=='PEER_ACCEPTED':
                accepted=value;imports=[('/import_record',accepted['import_record'])]
            elif role=='PEER_CURRENT_IMPORT':
                imports=[('',value)]
            if imports:
                for pointer,record in imports:
                    try:
                        result=bundle_import(record)
                    except (ValueError,KeyError,TypeError,IndexError) as error:
                        physical_pointer=('/body'+pointer if role.startswith('TOP:')
                            and self.context['adapter_id']in SESSION_ADAPTERS else pointer)
                        error.replay_failure_context=dict(artifact_ref=dict(path=path,sha256=sha),
                            producer_role=role,pointer=physical_pointer,witness_kind='captured_gate5_bundle',
                            pattern='GATE5_CAPTURED_IMPORT',value_type=type(record).__name__,
                            keys=sorted(record)[:32] if type(record) is dict else None)
                        raise
                    identity_=result['manifest_id']
                    # Same immutable body/manifest may have distinct, independently
                    # bound releases. Each release/request/nonce is checked above;
                    # the immutable content commitment must still be identical.
                    content={k:record['bundle'][k] for k in ('body','manifest')}
                    require(identity_ not in self.bundle_ids or self.bundle_ids[identity_]==content,
                        'stage08_replay_bundle_equivocation');self.bundle_ids[identity_]=content
                    self.bundles.append(dict(containing_sha256=sha,pointer=pointer,**result))
                if accepted is None:continue
                adaptation=accepted['adaptation'];body=accepted['import_record']['bundle']['body']
                require(adaptation['version']=='radik.stage06.current_support_adaptation.v01'
                    and adaptation['import_ref']==accepted['import_record']['candidate']['import_id']
                    and adaptation['body_sha256']==digest(body)
                    and adaptation['source_work_ref']==body['source_work_ref']
                    and adaptation['source_review_ref']==body['source_review_ref'] and adaptation['terms']==body['terms']
                    and accepted['actual_output']==accepted['work']['output'], 'stage08_replay_peer_adaptation_join')

        fresh=[v for (p,s,r),v in self.nodes.items() if r=='TOP:stage08_peer_save_current_use']
        if not fresh:return
        authorized=[v for (p,s,r),v in self.nodes.items() if r=='TOP:save_authorized_material']
        informational=[v for (p,s,r),v in self.nodes.items() if r=='TOP:final_accepted_material']
        receipts=[v for (p,s,r),v in self.nodes.items() if r=='TOP:one_save_receipt']
        require(len(fresh)==len(authorized)==len(informational)==len(receipts)==1,
            'stage08_replay_fresh_use_cardinality')
        event=fresh[0]['peer_event'];shape(event,('proof','import_ref','historical_accepted_ref',
            'refresh_wall_ns','duplicate_import','new_work_attempts'))
        proof=event['proof'];shape(proof,('schema','import_sha256','historical_accepted_sha256',
            'work_result_id','work_result_sha256','current_root_sha256','current_root_decision_id','current_valid_to'))
        record=self.node(event['import_ref'],'PEER_CURRENT_IMPORT')
        old=self.node(event['historical_accepted_ref'],'PEER_ACCEPTED')
        require(event['duplicate_import'] is True and event['new_work_attempts']==0
            and type(event['refresh_wall_ns']) is int and event['refresh_wall_ns']>=0
            and proof['schema']=='radik.stage08.peer_current_use.v01'
            and proof['import_sha256']==event['import_ref']['sha256']==digest(record)
            and proof['historical_accepted_sha256']==event['historical_accepted_ref']['sha256']==digest(old)
            and proof['work_result_id']==old['work']['native_evidence']['result']['result_id']
            and proof['work_result_sha256']==digest(old['work']['native_evidence']['result'])
            and proof['current_root_sha256']==digest(record['review'])
            and proof['current_root_decision_id']==record['review']['result']['decision_id']
            and all(record[k]==old['import_record'][k] for k in ('descriptor',))
            and all(record['bundle'][k]==old['import_record']['bundle'][k] for k in ('body','manifest'))
            and record['request']['request_id']!=old['import_record']['request']['request_id']
            and record['request']['nonce']!=old['import_record']['request']['nonce']
            and type(proof['current_valid_to']) is int
            and proof['current_valid_to']<=min(record['request']['deadline'],record['bundle']['release']['value']['deadline'],
                record['status']['value']['valid_until'],record['bundle']['body']['time_envelope']['valid_to'],
                record['descriptor']['value']['time_envelope']['valid_to'],old['work']['validity_utc']),
            'stage08_replay_fresh_peer_proof_join')
        receiver_material=dict(import_candidate=record['candidate'],
            historical_material_sha256=proof['historical_accepted_sha256'],
            retained_work_result_id=proof['work_result_id'],retained_work_result_sha256=proof['work_result_sha256'],
            current_binding=dict(body_sha256=digest(record['bundle']['body']),
                source_revision=record['bundle']['body']['source_revision'],
                status_entry_hash=record['status']['value']['entry']['entry_hash'],
                local_input_sha256=record['candidate']['dependency_fingerprint'],policy_sha256=record['candidate']['policy_hash']))
        receiver=record['review'];candidate='candidate:stage06:'+digest(receiver_material)
        def gate5_plain_claim(value):
            # Gate5 native.root_plain uses dataclass projection, preserving the
            # semantic-work frozen object's sorted items wrapper. The document
            # adapter's separate root_plain deliberately uses thawed objects.
            if type(value) is dict:
                return dict(items=[[key,gate5_plain_claim(item)] for key,item in sorted(value.items())])
            require(type(value) in (str,int,bool) or value is None,
                'stage08_replay_current_receiver_claim_value')
            return value
        require(receiver['inputs']['target_root_id']==receiver['result']['target_root_id']=='root:radik:external_drs_recipient'
            and receiver['result']['selected_candidate_id']==candidate
            and any(row['claim_id']==candidate and row['object_or_value']==gate5_plain_claim(receiver_material)
                for row in receiver['inputs']['root_review_packet']['synthesis_proposal']['normalized_claims'])
            and record['candidate']['dependency_fingerprint']==old['work']['source_binding']['local_input_sha256']
            and record['candidate']['policy_hash']==old['work']['source_binding']['policy_sha256'],
            'stage08_replay_current_receiver_root_join')
        before,after,saved=informational[0],authorized[0],receipts[0]
        left,right=before['material'],after['material']
        require(left.get('schema')==right.get('schema')=='radik.stage08.final_material.v02'
            and left.get('purpose')=='INFORMATIONAL_COMPOSITION' and right.get('purpose')=='SAVE_AUTHORIZED'
            and right.get('predecessor_result_id')==before['result_id']
            and right.get('predecessor_material_sha256')==app_digest(left)
            and right.get('peer_current_use')==proof
            and all(right[k]==left[k] for k in ('operation_id','task_id','revision','sources','content','input_bindings','work_result_id'))
            and after['current_valid_to']<=min(before['current_valid_to'],proof['current_valid_to'])
            and before['root']['result']['decision']==after['root']['result']['decision']=='ACCEPT'
            and before['root']!=after['root'] and before['result_id']!=after['result_id']
            and saved['final_result_id']==after['result_id'] and saved['final_material_sha256']==app_digest(right)
            and saved['final_root']==after['root'] and saved['input_bindings']==right['input_bindings'],
            'stage08_replay_save_authorization_join')
        for value in (before,after):
            root=value['root'];material=value['material'];candidate='radik:stage08:final:'+app_digest(material)
            require(root['input']['target_root_id']==root['result']['target_root_id']==self.context['owner_root_id']
                and root['input']['transaction_id']==self.context['transaction_id']
                and root['result']['selected_candidate_id']==candidate
                and any(row['claim_id']==candidate and row['object_or_value']==material
                    for row in root['input']['root_review_packet']['synthesis_proposal']['normalized_claims'])
                and value['result_id']=='radik:stage08:accepted:'+app_digest(dict(material_sha256=app_digest(material),
                    root_decision_id=root['result']['decision_id'])), 'stage08_replay_final_root_material_join')

    def supplemental(self,records):
        for row in self.context['supplemental_owned_artifacts']:
            shape(row,('reference','role','sealed_anchor','size_basis'));ref=row['reference'];reference(ref)
            anchor=row['sealed_anchor'];shape(anchor,('ordinal','pointer'))
            require(type(anchor['ordinal']) is int and 0<=anchor['ordinal']<len(records), 'stage08_replay_supplemental_anchor')
            record=records[anchor['ordinal']]
            if self.context['adapter_id']in SESSION_ADAPTERS:record=record['body']
            if row['role']=='ALREADY_WRITTEN_SAVE_TARGET':
                require(anchor['pointer']=='/readback','stage08_replay_target_anchor')
                scope=self.node(record['scope_ref'],'SAVE_SCOPE');saved=record['readback']
                target=str(PurePosixPath(self.context['artifact_root'])/scope['output_directory']/scope['target'])
                require(ref['path']==target and ref['sha256']==saved['sha256'] and ref['size_bytes']==saved['bytes']
                    and saved['target']==scope['target'] and scope['operation_id']==self.context['operation_id']
                    and scope['root_id']==self.context['owner_root_id'], 'stage08_replay_saved_target_join')
            elif row['role']=='CONSUMED_SAVE_QUOTA_JOURNAL':
                scopes=[v for (p,s,r),v in self.nodes.items() if r=='SAVE_SCOPE']
                require(len(scopes)==1 and anchor['pointer']=='/quota_after_sha256'
                    and record['quota_before_sha256']==record['quota_after_sha256']==ref['sha256']
                    and ref['path']==str(PurePosixPath(self.context['artifact_root'])/scopes[0]['quota_directory']/'single_save.jsonl'),
                    'stage08_replay_saved_quota_join')
            else:raise ValueError('stage08_replay_supplemental_role')
            self.node(ref,row['role'])

    def full_owner_joins(self):
        for (path,sha,role),value in tuple(self.nodes.items()):
            if role.startswith('TOP:') and role[4:] in DYNAMIC_ROLES:
                raw_session=self.context['adapter_id']in SESSION_ADAPTERS and session_sink_fields(self.context)==RAW_FIELDS
                expected_transaction=('radik:dynamic_transaction:'+app_digest(value['task'])
                    if raw_session else 'transaction:'+value['task_id'])
                require(value['result_sha256']==app_digest({k:v for k,v in value.items() if k!='result_sha256'})
                    and value['root']['result']['decision']=='ACCEPT'
                    and value['task']['task_id']==value['task_id']
                    and value['root_context']['transaction_id']==expected_transaction
                    and (not raw_session or value['root']['input']['transaction_id']==
                        value['root']['result']['transaction_id']==expected_transaction),
                    'stage08_replay_dynamic_accepted_join')
                self.add(self.accepted_results,value['result_id'],value,'stage08_replay_accepted_equivocation')
                receipt=value['actual_work']
                require(receipt['version']=='radik.dynamic.actual_work_receipt.v01',
                    'stage08_replay_dynamic_work_receipt')
                self.native(receipt['result'])
                candidates=[]
                for ref in value['evidence_refs']:
                    child=self.node(ref,'REQUIRED_OWNED_UNCLASSIFIED')
                    if type(child) is dict and type(child.get('body')) is dict:
                        body=child['body'];artifact=body.get('artifact')
                        if type(artifact) is dict and artifact.get('artifact_id')==value['work']['result_artifact_ref']:
                            # Recognition is this admitted parent's exact artifact
                            # identity, never a filename or standalone body shape.
                            shape(body,DYNAMIC_WORK_FIELDS)
                            self.node(ref,'DYNAMIC_NATIVE_WORK');candidates.append((ref,body))
                require(len(candidates)==1,'stage08_replay_dynamic_native_dependency')
                ref,body=candidates[0]
                rows=[row for row in body['results'] if row.get('result')==receipt['result']]
                require(len(rows)==1 and {k:v for k,v in rows[0]['invocation'].items() if k!='inputs'}==receipt['invocation']
                    and rows[0]['invocation']['input_validation']['subject_sha256']==receipt['inputs_sha256'],
                    'stage08_replay_dynamic_native_result_join')
            elif role=='TOP:delta_actual_consumers':
                retained=value['retained'];business=self.node(retained['business_ref'],'DYNAMIC_BUSINESS_CONSUMER')['body']
                result=business['actual_parent_result'];invocation=business['actual_parent_invocation']
                require(business['status']=='PASS' and result['result_id']==retained['parent_result_id']
                    and result['invocation_id']==invocation['invocation_id']
                    and retained['historical'] in business['historical_bindings'].values(),
                    'stage08_replay_retained_business_join')
            elif role=='TOP:experience_actual_consumer':
                require(value.get('version')=='radik.qualified_consumer.v01','stage08_replay_qualified_consumer')
                if value['mandatory_check'] is not None:
                    for row in value['mandatory_check']['results']:
                        require(type(row)is dict and {'invocation','result'}<=set(row),'stage08_replay_work_row')
                        if row['invocation'] is None or row['result'] is None:
                            require(row['invocation'] is None and row['result'] is None,'stage08_replay_partial_work_observation')
                        else:
                            self.invocation(row['invocation']);self.native(row['result']);self.witness_rows.append(row)
            elif role=='TOP:prospective_qualified_experience':
                require(value.get('version')=='radik.qualified_observation.v01','stage08_replay_qualified_observation')

    def worker_value_joins(self):
        admissions=[v for (p,s,r),v in self.nodes.items() if r=='TOP:archive_admission']
        continuations=[v for (p,s,r),v in self.nodes.items() if r=='TOP:archive_same_task_consumption']
        if not self.actual_workers:return
        require(len(self.actual_workers)==2 and len(admissions)==len(continuations)==1,
            'stage08_replay_worker_consumption_scope')
        admission=admissions[0];task=continuations[0]['task'];package=admission['package']
        require(admission['attempt']==package['attempt']==task['admission_attempts'][0]
            and admission['attempt']['admitted'] is True,'stage08_replay_worker_admission_join')
        require(len(task['pure_guest_evidence'])==1,'stage08_replay_worker_guest_count')
        guest=task['pure_guest_evidence'][0]
        embedded=(admission['attempt']['worker_result'],guest['worker_result'])
        for actual,original in zip(self.actual_workers,embedded,strict=True):
            shape(original,('configuration_sha256','elapsed_seconds','engine_version','measured_fuel','phase',
                'process_reaped','profile_version','reason','return_code','status','stderr','stdout','trials','wasm'))
            require(all(actual[k]==original[k] for k in original if k not in ('stdout','stderr','wasm')),
                'stage08_replay_worker_embedded_result')
            for name in ('stdout','stderr','wasm'):
                encoded=original[name];shape(encoded,('bytes','encoding','sha256','size_bytes'))
                require(encoded['encoding']=='base64','stage08_replay_worker_byte_encoding')
                raw=base64.b64decode(encoded['bytes'],validate=True)
                require(len(raw)==encoded['size_bytes'] and hashlib.sha256(raw).hexdigest()==encoded['sha256'],
                    'stage08_replay_worker_embedded_bytes')
                if name=='wasm':
                    require(raw==bytes.fromhex(actual['wasm_hex']) and encoded['sha256']==actual['wasm_sha256'],
                        'stage08_replay_worker_wasm_join')
                else:
                    require(raw==self.read(actual[name+'_ref'],raw_bytes=True),'stage08_replay_worker_stream_join')
                    if name=='stdout':
                        lines=[decode(line) for line in raw.splitlines()]
                        require(1<=len(lines)<=16 and all(type(line)is dict for line in lines),
                            'stage08_replay_worker_stdout_shape')
                        terminal=lines[-1]
                        shape(terminal,('configuration_sha256','engine_version','phase','status','trials','wasm'))
                        require(all(terminal[k]==actual[k] for k in terminal if k!='wasm')
                            and base64.b64decode(terminal['wasm'],validate=True)==bytes.fromhex(actual['wasm_hex']),
                            'stage08_replay_worker_stdout_result')
            trials=actual['trials']
            require(type(trials)is list and 0<len(trials)<=256
                and all(type(row)is list and len(row)==3 and all(type(v)is int for v in row) for row in trials)
                and sum(row[2] for row in trials)==actual['measured_fuel'], 'stage08_replay_worker_trials')
        require(package['wasm_sha256']==guest['guest_sha256']==self.actual_workers[0]['wasm_sha256']==
            self.actual_workers[1]['wasm_sha256'] and guest['package_id']==package['package_id'],
            'stage08_replay_worker_package_join')
        invocation=guest['invocation'];self.invocation(invocation)
        result=self.native_results.get(guest['native_result_id'])
        require(result is not None and result['invocation_id']==invocation['invocation_id'],
            'stage08_replay_worker_native_result')
        inputs={row['parameter_name']:row['value'] for row in invocation['inputs']}
        outputs={row['parameter_name']:row['value'] for row in result['output']}
        require(inputs['package_ref']==package['package_id']
            and len(self.actual_workers[1]['trials'])==1
            and self.actual_workers[1]['trials'][0][:2]==[inputs['value'],outputs['value']],
            'stage08_replay_worker_downstream_value')

    def causal(self, require_complete):
        causal, upstream, kinds = 0, 0, set()
        for row in self.witness_rows:
            for edge in row.get('consumed_fields',[]):
                if edge.get('reason_code') not in ('used:actual_output_field','used:actual_historical_output_field'):continue
                source=self.native_results.get(edge['source_artifact_id'])
                require(source is not None,'stage08_replay_missing_child_result')
                require(type(edge['output_field']) is str and edge['output_field'].startswith('/')
                    and '/' not in edge['output_field'][1:],'stage08_replay_output_field_pointer')
                field=edge['output_field'][1:].replace('~1','/').replace('~0','~')
                selected=[item for item in source['output'] if item['parameter_name']==field]
                require(len(selected)==1 and edge['downstream_artifact_id']==row['invocation']['work_instance_id']
                    and source['invocation_id'] in edge['trace_refs']
                    and any(item['value_type']==selected[0]['value_type'] and item['value']==selected[0]['value']
                        for item in row['invocation']['inputs']), 'stage08_replay_exact_value_edge')
                causal+=1
            if row.get('work_id') not in ('document','peer','pure','retained_child'):continue
            inputs=row['invocation']['inputs']
            require(len(inputs)==1 and inputs[0]['parameter_name']==row['work_id'],
                'stage08_replay_upstream_input_shape')
            bound=decode(inputs[0]['value'])
            require(bound['kind']==row['work_id'] and bound['sha256']==app_digest(bound['value']),
                'stage08_replay_upstream_kind')
            if bound['kind']=='document':
                original=self.accepted_results.get(bound['result_id'])
                require(original is not None and original['content']==bound['value'],'stage08_replay_document_input')
            else:
                original=self.native_results.get(bound['result_id'])
                require(original is not None,'stage08_replay_upstream_result')
                outputs={item['parameter_name']:item['value'] for item in original['output']}
                require(len(outputs)==len(original['output']),'stage08_replay_output_equivocation')
                if bound['kind']=='peer':
                    require(decode(outputs['result'])==bound['value'],'stage08_replay_peer_input')
                elif bound['kind']=='pure':
                    invocation=self.invocations.get(original['invocation_id'])
                    require(invocation is not None and outputs['label']==bound['value']['label']
                        and any(item['parameter_name']=='value' and item['value_type']=='INTEGER'
                            and item['value']==bound['value']['encoded'] for item in invocation['inputs']),
                        'stage08_replay_pure_input')
                else:
                    historical=bound['value']['historical']['value']
                    require(outputs[historical['parameter_name']]==historical['value'],'stage08_replay_retained_input')
            upstream+=1;kinds.add(bound['kind'])
        require(not require_complete or causal>=4 and kinds=={'document','peer','pure','retained_child'},
            'stage08_replay_connected_edges_required')
        return causal,upstream,sorted(kinds)

# Actual source-qualified Session producer entry points.
SESSION_PRODUCERS = {
    'archive_admission': ('stage08_session', 'Stage08Session._archive_work'),
    'archive_missing_need': ('stage08_session', 'Stage08Session._archive_work'),
    'archive_same_task_consumption': ('stage08_session', 'Stage08Session._archive_work'),
    'cancelled': ('stage08_session', 'Stage08Session.cancel_pending'),
    'cold_actual': ('stage08_session', 'Stage08Session.run_primary'),
    'command_*': ('stage08_session', 'Stage08Session._dispatch'),
    'composition_actual': ('stage08_composition', 'compose'),
    'composition_fresh_issuance': ('stage08_composition', 'compose'),
    'composition_pre_root': ('stage08_composition', 'compose'),
    'continued_current_actual': ('stage08_session', 'Stage08Session.continue_primary'),
    'delta_actual_consumers': ('stage08_session', 'Stage08Session.continue_primary'),
    'evidence_seal': ('stage08_session', 'Stage08Session.replay'),
    'experience_actual_consumer': ('stage08_session', 'Stage08Session.use_experience'),
    'final_accepted_material': ('stage08_session', 'Stage08Session.compose_final'),
    'save_authorized_material': ('stage08_session', 'Stage08Session._authorize_save'),
    'offline_replay': ('stage08_session', 'Stage08Session.replay'),
    'one_save_receipt': ('stage08_session', 'Stage08Session.save_once'),
    'peer_current_for_task': ('stage08_session', 'Stage08Session.peer_current'),
    'peer_revoked_current_use': ('stage08_session', 'Stage08Session.peer_revoke'),
    'peer_terminal': ('stage08_session', 'Stage08Session.exit'),
    'primary_intake': ('stage08_session', 'Stage08Session.create_primary'),
    'prospective_qualified_experience': ('stage08_session', 'Stage08Session.qualify_experience'),
    'repeated_save_refused': ('stage08_session', 'Stage08Session.save_once'),
    'return_memory': ('stage08_session', 'Stage08Session.return_primary'),
    'secondary_actual': ('stage08_session', 'Stage08Session.run_secondary'),
    'session_failure': ('stage08_session', 'Stage08Session.run'),
    'session_return': ('stage08_session', 'Stage08Session.run'),
    'source_change': ('stage08_session', 'Stage08Session.change_source'),
    'stage08_peer_closed': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_current_consumption': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_native_enter': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_native_exit': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_owner_consumption_ready': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_save_current_use': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_revoked_current_use': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_source_published': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_peer_started': ('stage08_peer', 'Stage08PeerSession._event'),
    'stage08_save_pending': ('stage08_effect', 'Stage08Effect._dispatch'),
    'stage08_save_receipt_readback': ('stage08_effect', 'Stage08Effect.save'),
    'worker_launch_prepared': ('stage08_worker_route', 'WorkerRoute._allow_worker'),
    'worker_observation_complete': ('stage08_worker_route', 'WorkerRoute.observe'),
    'worker_observer_failed': ('stage08_worker_route', 'WorkerRoute.observe'),
    'worker_route_closed': ('stage08_worker_route', 'WorkerRoute.__exit__'),
    'worker_route_open': ('stage08_worker_route', 'WorkerRoute.__enter__'),
}


class _SessionCapture:
    """Collector owned by a genuinely admitted Session, before its evidence seal.

    This is not a constructor for a Session or authority. The Session passes its
    already admitted manifest, and every emission joins its actual code to that
    exact source. No role is inferred from the output filename or payload schema.
    """
    def __init__(self, project, manifest, operation_id):
        from pathlib import Path
        self.project=Path(project);self.pins=dict(manifest['pins']);self.operation_id=operation_id
        self.current_source_identity=app_digest(self.pins)
        self.source_root=self.project/manifest['source_root']
        self.rows=[];self.sources={};self.code={}
        source_review=self.source_json(manifest['source_review_ref'])
        self.generation=source_review['source_generation']
        worker=self.source_json(manifest['worker_manifest_ref'])
        self.source_rows={row['path']:row for row in worker['files']}
        require(len(self.source_rows)==len(worker['files']),'stage08_replay_collector_inventory')
        self.derivations=[]
        if 'fixture_projection' in worker:
            self.derivations=[worker['fixture_projection']['fixture_admission_template_ref']]

    def source_raw(self, ref):
        import os
        import stat
        from pathlib import Path
        reference(ref)
        path=Path(ref['path']);path=path if path.is_absolute() else self.project/path
        require(path.is_relative_to(self.project) and path.resolve(strict=True)==path
            and not {'private','.git','.codex','.aws'}.intersection(path.parts),'stage08_replay_collector_source_path')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            st=os.fstat(stream.fileno());size=ref.get('size_bytes',ref.get('bytes'))
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==size,'stage08_replay_collector_regular')
            raw=stream.read(size+1)
        require(len(raw)==size and hashlib.sha256(raw).hexdigest()==ref['sha256'],'stage08_replay_collector_source_changed')
        return raw

    def source_json(self, ref):
        return decode(self.source_raw(ref))

    def record(self, label, ref, frame):
        import types
        from pathlib import Path
        require(type(label) is str and type(ref) is dict,'stage08_replay_collector_record')
        reference(ref,fields=RAW_FIELDS)
        selected='command_*' if label.startswith('command_') and label[8:].isdigit() else label
        require(selected in SESSION_PRODUCERS,'stage08_replay_collector_unknown_producer')
        module,qualname=SESSION_PRODUCERS[selected]
        code=frame.f_code;path=Path(code.co_filename)
        require(type(code) is types.CodeType and path.is_absolute() and path.is_relative_to(self.project)
            and frame.f_globals.get('__name__')=='app.'+module
            and frame.f_globals.get('__file__')==str(path) and code.co_qualname==qualname,
            'stage08_replay_collector_caller')
        relative=str(path.relative_to(self.project))
        require(path.is_relative_to(self.source_root),'stage08_replay_collector_source_root')
        require(relative in self.pins and str(path) in self.source_rows,'stage08_replay_collector_source_pin')
        pin=self.source_rows[str(path)]
        require(pin['sha256']==self.pins[relative],'stage08_replay_collector_profile_pin')
        source=dict(path=relative,sha256=pin['sha256'],size_bytes=pin['size_bytes'])
        raw=self.source_raw(source)
        key=(relative,source['sha256'])
        if key not in self.code:
            top=compile(raw,str(path),'exec',dont_inherit=True)
            codes=[]
            def collect(current):
                if current.co_qualname==qualname:codes.append(current)
                for value in current.co_consts:
                    if type(value) is types.CodeType:collect(value)
            collect(top)
            self.code[key]=top
        else:top=self.code[key];codes=[]
        def find(current):
            if current.co_qualname==qualname:codes.append(current)
            for value in current.co_consts:
                if type(value) is types.CodeType:find(value)
        if not codes:find(top)
        require(len(codes)==1 and codes[0]==code,'stage08_replay_collector_code')
        emitted=self.source_json(ref)
        shape(emitted,('classification','type','body'))
        require(emitted['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and emitted['type']=='builtins.dict',
            'stage08_replay_collector_emission')
        self.sources[relative]=source
        if label=='delta_actual_consumers':
            for module_name in ('dynamic_delta','native_consumer','witness_graph'):
                dependency=str((self.source_root/'app'/(module_name+'.py')).relative_to(self.project))
                item=self.source_rows[str(self.project/dependency)]
                require(item['sha256']==self.pins[dependency],'stage08_replay_native_consumer_source_pin')
                declared=dict(path=dependency,sha256=item['sha256'],size_bytes=item['size_bytes'])
                self.source_raw(declared);self.sources[dependency]=declared
        self.rows.append(dict(ordinal=len(self.rows),reference=decode(canonical(ref)),role=label,
            producer=dict(callable=qualname,line=frame.f_lineno,source_ref=source)))

    def body(self, references, *, transaction_id, owner_root_id):
        require([row['reference'] for row in self.rows]==list(references),'stage08_replay_collector_scope')
        sources=list(self.sources.values())
        supplements=self.supplements()
        return dict(schema=CONTEXT_GRAPH_SCHEMA,replay_profile=GRAPH_PROFILE,adapter_id=RAW_SESSION_ADAPTER,
            current_source_identity_sha256=self.current_source_identity,
            source_generation=self.generation,operation_id=self.operation_id,transaction_id=transaction_id,
            owner_root_id=owner_root_id,artifact_root=str(self.project),references=list(references),records=list(self.rows),
            producer_sources=sources,producer_source_captures=[dict(historical_source_ref=ref,captured_source_ref=ref)
                for ref in sources],historical_derivation_refs=self.derivations,supplemental_owned_artifacts=supplements)


    def supplements(self):
        from pathlib import Path
        saved=[row for row in self.rows if row['role']=='one_save_receipt']
        refused=[row for row in self.rows if row['role']=='repeated_save_refused']
        require(len(saved)==len(refused)==1,'stage08_replay_collector_save_receipts')
        receipt=self.source_json(saved[0]['reference'])['body']
        refusal=self.source_json(refused[0]['reference'])['body']
        scope=self.source_json(receipt['scope_ref']);readback=receipt['readback']
        require(readback['target']==scope['target'] and scope['operation_id']==self.operation_id
            and refusal['quota_before_sha256']==refusal['quota_after_sha256'],
            'stage08_replay_collector_save_join')
        target=self.project/scope['output_directory']/scope['target']
        target_ref=dict(path=str(target),sha256=readback['sha256'],size_bytes=readback['bytes'])
        self.source_raw(target_ref)
        quota=self.project/scope['quota_directory']/'single_save.jsonl'
        require(quota.is_relative_to(self.project) and quota.resolve(strict=True)==quota
            and not quota.is_symlink(),'stage08_replay_collector_quota_path')
        quota_ref=dict(path=str(quota),sha256=refusal['quota_after_sha256'],size_bytes=quota.stat().st_size)
        self.source_raw(quota_ref)
        return [dict(reference=target_ref,role='ALREADY_WRITTEN_SAVE_TARGET',
                sealed_anchor=dict(ordinal=saved[0]['ordinal'],pointer='/readback'),size_basis='SEALED_RECEIPT_READBACK_BYTES'),
            dict(reference=quota_ref,role='CONSUMED_SAVE_QUOTA_JOURNAL',
                sealed_anchor=dict(ordinal=refused[0]['ordinal'],pointer='/quota_after_sha256'),
                size_basis='CUSTODY_OBSERVED_NOT_ORIGINAL_SEAL')]


def _context_from_session_seal(body, seal_ref):
    """Admitted Session caller only; replay independently verifies the sealed body."""
    value=dict(body,seal_ref=seal_ref);raw=canonical(value)
    binding={key:value[key] for key in ('adapter_id','replay_profile','operation_id','transaction_id',
        'owner_root_id','artifact_root','seal_ref')}
    if value['replay_profile']==GRAPH_PROFILE:
        binding['current_source_identity_sha256']=value['current_source_identity_sha256']
    binding.update(context_ref=dict(path='sealed:capture_context',sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw)),
        references_sha256=digest(value['references']),records_sha256=digest(value['records']),
        producer_source_captures_sha256=digest(value['producer_source_captures']))
    return _context_from_reviewed_capture(raw,expected_binding=binding)
