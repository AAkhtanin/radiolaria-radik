"""Small current E-consumer evidence; archival references confer no permission."""
import re

SCHEMA = 'radik.dynamic_delta.current_consumer.v02'
MAX_BYTES = 16384


def require(value, code):
    if not value:
        raise ValueError(code)


def custody(reference, *, schema):
    require(type(reference) is dict and {'path', 'sha256', 'bytes'} <= set(reference),
        'native_consumer_custody_reference')
    require(type(reference['path']) is str and type(reference['sha256']) is str
        and re.fullmatch('[a-f0-9]{64}', reference['sha256']) is not None
        and type(reference['bytes']) is int and reference['bytes'] >= 0,
        'native_consumer_custody_reference')
    # These are typed custody locators, not generic live-input open requests.
    return dict(artifact_path=reference['path'], artifact_sha256=reference['sha256'],
        artifact_bytes=reference['bytes'], artifact_schema=schema,
        purpose='ARCHIVAL_WITNESS_NO_CURRENT_AUTHORITY')


def validate(value, *, task_id, operation_id):
    require(type(value) is dict and set(value) == {'schema', 'task_id', 'owner_operation_id',
        'e_call_id', 'source_identity_sha256', 'consumer', 'observed_validation',
        'capture', 'native_input', 'archival_witness', 'native_binding', 'proof_scope'}, 'native_consumer_shape')
    require(value['schema'] == SCHEMA and value['task_id'] == task_id
        and value['owner_operation_id'] == operation_id
        and value['proof_scope'] == 'ACTUAL_VALIDATED_NATIVE_RETURN_SUMMARY_NOT_FULL_WITNESS'
        and type(value['e_call_id']) is str
        and re.fullmatch('[a-f0-9]{64}', value['source_identity_sha256']) is not None,
        'native_consumer_identity')
    require(type(value['consumer']) is dict and value['consumer']['native_E'] == 'PASS'
        and type(value['observed_validation']) is dict
        and value['observed_validation']['status'] == 'PASS', 'native_consumer_validation')
    require(type(value['native_binding']) is dict and set(value['native_binding']) == {
        'runtime_report_id', 'recomputation_result_id', 'recomputation_plan_id',
        'final_root_decision_id', 'trace_id', 'delta_id'}
        and all(type(item) is str and 0 < len(item) <= 256
            for item in value['native_binding'].values()), 'native_consumer_native_binding')
    schemas=dict(capture='dynamic_delta_current_capture',native_input='dynamic_delta_native_input',
        archival_witness='radik.dynamic_delta.native_witness.v02')
    for name in ('capture', 'native_input', 'archival_witness'):
        row = value[name]
        require(type(row) is dict and set(row) == {'artifact_path', 'artifact_sha256',
            'artifact_bytes', 'artifact_schema', 'purpose'}
            and row['purpose'] == 'ARCHIVAL_WITNESS_NO_CURRENT_AUTHORITY'
            and row['artifact_schema']==schemas[name]
            and type(row['artifact_path']) is str and row['artifact_path']
            and re.fullmatch('[a-f0-9]{64}', row['artifact_sha256']) is not None
            and type(row['artifact_bytes']) is int and row['artifact_bytes'] >= 0,
            'native_consumer_custody_shape')
    return value


def read_current(controller):
    """Only the exact emission from this live computation, never restored JSON authority."""
    from .owner_scenario import readback_reference
    from .native_authority import digest
    binding = getattr(controller, '_checked_native_consumer', None)
    require(type(binding) is tuple and len(binding) == 3, 'native_consumer_live_emission_missing')
    reference, expected_digest, expected_consumer = binding
    wrapper = readback_reference(controller.client.project, reference, cap=MAX_BYTES)
    require(type(wrapper) is dict and set(wrapper) == {'classification', 'type', 'body'}
        and wrapper['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
        and wrapper['type'] == 'builtins.dict', 'native_consumer_envelope')
    value = wrapper['body']
    require(digest(value) == expected_digest and value['consumer'] == expected_consumer,
        'native_consumer_emission_changed')
    operation = controller.client.budget._console_operation
    require(type(operation) is dict, 'native_consumer_operation')
    validate(value, task_id=controller.spec.task_id, operation_id=operation['owner_operation_id'])
    require(value['source_identity_sha256'] == digest(controller.client._ordinary_profile_manifest['pins']),
        'native_consumer_source_binding')
    return reference, value
