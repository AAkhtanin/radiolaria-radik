"""One exact, bounded post-owner RETURN through the unchanged publisher.

This source-reviewed selector does not accept runtime behavior. It keeps raw
terminal streams local and records their exclusion; selected files retain their
original bytes. A permanent publisher reservation prevents any second attempt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import types

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = 'review/stage08_full_minimal_stand_passage/candidate_checkout'
PASSAGE = CANDIDATE + '/review/stage08_full_minimal_stand_passage/v01'
OPERATION = 'ca402276-577f-4ec9-abff-7ebe0af3f4ca'
COMPACT = OPERATION.replace('-', '')
RESERVATION = 'state/stage08_operations/' + COMPACT + '.json'
PUBLISHER = 'review/package_direct_plan_return.py'
PUBLISHER_SHA = 'c94aafcd966692f389c13694059256639f9cf5d2cc2e496407fc38463008066e'
REVIEWER = '/root/step2a_recovery_reviewer'
KEY = 'stage08_owner_' + COMPACT
MAX_FILE = 64 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
TWO_FIELD_ACTUAL_PREFIXES = ('state/normal_operations/','state/normal_rounds/',
    'workspace/owner_documents/state/source_successors/')

# Only these exact reviewed historical records have saved-body semantics.
HISTORICAL_STATE_SNAPSHOT_ROOT = 'review/stage08_full_minimal_stand_passage/v01/completion_hop_06/actual_before'
HISTORICAL_STATE_METADATA = {
    'review/stage08_full_minimal_stand_passage/v01/completion_hop_06/actual_state_snapshot_01.json':
        dict(sha256='abd09da620674be2a89e14d2b553ffdaef1f04bc35213c47b05f78213c3e61e1', size_bytes=238068,
            schema='radik.stage08.hop6.public_state_snapshot.v01', kind='SNAPSHOT_ROWS', pairs=350),
    'review/stage08_full_minimal_stand_passage/v01/completion_hop_06/actual_state_snapshot_addendum_01.json':
        dict(sha256='44b3051f3ae29aec8ae634c73d40fa96e23796bd54b94a5e3ddbbc786fbf5e7f', size_bytes=1683,
            schema='radik.stage08.hop6.actual_state_snapshot_addendum.v01', kind='SNAPSHOT_ROWS', pairs=1),
    'review/stage08_full_minimal_stand_passage/v01/completion_hop_06/actual_grant_supplement_01.json':
        dict(sha256='e083974cc4ba989e337db567cee882d94100f6aa7015cf6b51235ab28d768537', size_bytes=2952,
            schema='radik.stage08.hop6.actual_grant_supplement.v01', kind='SUPPLEMENT_ROWS', pairs=4),
    'review/stage08_full_minimal_stand_passage/v01/completion_hop_07/actual_state_snapshot_01.json':
        dict(sha256='7c3c5cc7fff88df3c9b795ce309ca4c1fe39e497e2931c9b8c01f947f4129199', size_bytes=295934,
            schema='radik.stage08.hop7.public_state_snapshot.v01', kind='SNAPSHOT_ROWS', pairs=455,
            snapshot_root='review/stage08_full_minimal_stand_passage/v01/completion_hop_07/actual_before'),
    'review/stage08_full_minimal_stand_passage/v01/step_2a_dispatch_repair/actual_state_snapshot_01.json':
        dict(sha256='c9891f564048768be49981ab2989c32df8c7a2c3f3dcfe2d5d6cd88e23f342df', size_bytes=335853,
            schema='radik.stage08.step2a.public_state_snapshot.v01', kind='SNAPSHOT_ROWS', pairs=508,
            snapshot_root='review/stage08_full_minimal_stand_passage/v01/step_2a_dispatch_repair/actual18_before'),
}
HISTORICAL_STATE_METADATA['review/stage08_full_minimal_stand_passage/v01/step_2a_dispatch_repair/baseline_readback_01.json'] = dict(
    sha256='e4ed2e314e28ff03bbb5536a0ec866198f40f972329d3d30d8de1595c0a3b8fe', size_bytes=6089,
    schema='radik.stage08.step2a.baseline_readback.v01', kind='BASELINE_ROWS', pairs=6,
    snapshot_root='review/stage08_full_minimal_stand_passage/v01/step_2a_dispatch_repair/actual18_before')
SCHEMA_DEFINITION_OMISSIONS = {
    PASSAGE+'/native_runtime/schemas/fractal_runtime_v02.schema.json':
        ('8fa988bbce1f89689fb411c219c99f8f3011b60fca94a6aee94dd80b52d4b6e2',404077),
    PASSAGE+'/native_runtime/schemas/outcome_feedback_g34_predictive_v01.schema.json':
        ('cb92d9429dd96efbda062dbe9507df18453402e481a8135c87841f9ac9fd6668',31692),
    PASSAGE+'/native_runtime/schemas/outcome_feedback_g35_sources_v01.schema.json':
        ('9272dd580aa7514a4e807aaec28abfccf415d250159d4648d8329cfee2375e1b',357296),
    PASSAGE+'/native_runtime/schemas/outcome_feedback_v01.schema.json':
        ('e89426aabdc36f62997a15b26e04fe6a1e07e046dcf609977a221ba337bcf26e',32082),
    PASSAGE+'/native_runtime/schemas/semantic_work_v01.schema.json':
        ('eeb1969866aa00a9144912e56574afe2a93e47a3906974db83eaabdc3507a0e4',13903),
}


def require(value, code):
    if not value:raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
        allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def owned(relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..', '.git', 'private', '.codex',
        '.aws', '.venv', '.venv-plan', 'Arena', 'arena', '__pycache__', 'tokens.json',
        'credentials.json', 'local_operator', 'local_operator_private', '.settings', '.env')
        and not p.startswith('.env.') for p in relative.split('/')), 'stage08_return_owned_path')
    result = PROJECT
    for part in relative.split('/'):
        result /= part
        require(not result.is_symlink(), 'stage08_return_symlink')
    require(result.resolve().is_relative_to(PROJECT), 'stage08_return_owned_path')
    return result


def read(relative):
    fd = os.open(owned(relative), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= MAX_FILE,
            'stage08_return_file_bound')
        data = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(identity(before) == identity(after) and len(data) == before.st_size,
        'stage08_return_file_changed')
    return data


def exact(reference):
    data = read(reference['path'])
    require(sha(data) == reference['sha256'] and len(data) == reference['size_bytes'],
        'stage08_return_reference_changed')
    return data


def g34_subject_shape(kind, parent, location):
    """The accepted Stage05 v10 G34 predicates, retaining their finite scope."""
    subject = parent.get('subject')
    claim_fields = {'claim_id', 'subject', 'predicate', 'object_or_value', 'time_envelope_ref',
        'provenance_refs', 'evidence_refs', 'confidence_micros', 'source_role', 'source_mode', 'authority_class'}
    if kind in ('G34_CURRENT_ROOT_CLAIM', 'G34_HISTORY_ROOT_CLAIM'):
        require(len(location) >= 4 and location[-4:-1] ==
            ('root_review_packet', 'synthesis_proposal', 'normalized_claims')
            and type(location[-1]) is int and set(parent) == claim_fields
            and parent['source_role'] == 'deterministic_runtime' and parent['source_mode'] == 'DETERMINISTIC'
            and parent['authority_class'] == 'NONE' and parent['confidence_micros'] == 1000000
            and type(subject) is str and parent['claim_id'] == subject,
            'return_subject_normalized_claim_shape')
        if kind == 'G34_CURRENT_ROOT_CLAIM':
            require(subject in ('verify', 'audit') and parent['predicate'] == 'g34_current_pure_work',
                'return_subject_current_root_scope')
        else:
            require(len(subject) == 64 and all(char in '0123456789abcdef' for char in subject)
                and parent['predicate'] == 'g34_record_exact_history'
                and type(parent['object_or_value']) is dict
                and parent['object_or_value'].get('snapshot_id') == subject,
                'return_subject_history_root_scope')
        return
    require(kind == 'G34_TYPED_CURRENT_CLAIM', 'return_subject_kind')
    required = {'operation', 'definition_id', 'material_sha256', 'observation_refs',
        'subject', 'history_key', 'claim_id'}
    extra = {'advisory_ref', 'bridge_ref', 'review_requirement', 'additional_receipt_ref'}
    require(required <= set(parent) <= required | extra and parent['operation'] in
        ('radik.experience.source_verification.v01', 'radik.experience.source_condition_audit.v01'),
        'return_subject_typed_claim_shape')
    fields = {'local_root_scope_id', 'domain_scope_id', 'pack_family_id', 'advisory_source_class',
        'advisory_source_revision', 'advice_claim_profile_id', 'route_family_id', 'task_risk_class',
        'validation_profile_id', 'policy_semantics_version', 'history_key_profile_id'}
    require(type(subject) is dict and set(subject) == fields
        and all(type(value) is str and 0 < len(value) <= 256 for value in subject.values()),
        'return_subject_typed_scope_shape')
    root = subject['local_root_scope_id']
    require(root == 'root:radik:experience:' + root.rsplit(':', 1)[-1]
        and len(root.rsplit(':', 1)[-1]) == 24
        and all(char in '0123456789abcdef' for char in root.rsplit(':', 1)[-1])
        and subject['domain_scope_id'] == 'RADIK_DYNAMIC_INFORMATION'
        and subject['pack_family_id'] == 'RADIK_INFORMATIONAL'
        and len(subject['advisory_source_revision']) == 64
        and all(char in '0123456789abcdef' for char in subject['advisory_source_revision'])
        and subject['advice_claim_profile_id'] == 'G34_CONTROLLED_BOOLEAN_WORK_PREDICTION_V01'
        and (subject['advisory_source_class'], subject['route_family_id']) in (
            ('CONTROLLED_RAW_SOURCE_PREDICATE', 'PURE_SOURCE_VERIFICATION'),
            ('CONTROLLED_SOURCE_AUDIT', 'PURE_SOURCE_CONDITION_AUDIT'))
        and subject['task_risk_class'] == 'INFORMATIONAL'
        and subject['validation_profile_id'] == 'G34_TYPED_BOOLEAN_COMPLETED_WORK_V01'
        and subject['policy_semantics_version'] == 'radik.qualified_experience.v01'
        and subject['history_key_profile_id'] == 'G3_TYPED_HISTORY_KEY_V01',
        'return_subject_typed_scope_values')


def public_field(parent, key, pointer, location=()):
    """Finite existing native public shapes; never authentication credentials."""
    if key == 'nonce':
        fields = {
            'g51.request.v01': {'version','request_id','op','requester','publisher','task_ref','request_revision','pointer_ref','trust_profile_hash','use_class','object_id','allowed_size','nonce','deadline','issued_at','subject_request_ref','owner_transport_scope'},
            'g51.status.v01': {'version','entry','requested_pointer_hash','requester','subject_request_ref','request_revision','nonce','checked_at','valid_until'},
            'g51.release.v01': {'version','state','request_ref','request_revision','pointer_ref','manifest_ref','body_hash','recipient','use_class','nonce','deadline','release_review_ref'},
        }
        return (set(parent) == fields.get(parent.get('version')) and type(parent[key]) is str
            and re.fullmatch('[0-9a-f]{64}', parent[key]) is not None)
    if key == 'stderr':
        fields = {'configuration_sha256','elapsed_seconds','engine_version','measured_fuel','phase',
            'process_reaped','profile_version','reason','return_code','status','stderr','stdout','trials','wasm'}
        return (set(parent) == fields and parent['engine_version'] == '48.0.0'
            and parent['profile_version'] == 'pure-i32-closed-v01'
            and parent['status'] in ('SUCCEEDED', 'REFUSED')
            and parent[key] == dict(encoding='base64', bytes='', sha256=sha(b''), size_bytes=0))
    if key != 'subject':return False
    for kind in ('G34_CURRENT_ROOT_CLAIM','G34_HISTORY_ROOT_CLAIM','G34_TYPED_CURRENT_CLAIM'):
        try:g34_subject_shape(kind,parent,location)
        except ValueError:pass
        else:return True
    fields = {'claim_id','subject','predicate','object_or_value','time_envelope_ref',
        'provenance_refs','evidence_refs','confidence_micros','source_role','source_mode','authority_class'}
    return (set(parent) == fields and parent['source_role'] == 'deterministic_runtime'
        and parent['source_mode'] == 'DETERMINISTIC' and parent['authority_class'] == 'NONE'
        and type(parent['confidence_micros']) is int and parent['confidence_micros'] == 1000000
        and parent[key] in ('radik:archive_shelf', 'radik:documents', 'source:stage06:rowan_support',
            'task:stage06:baseline','task:stage06:revision1:producer','task:stage06:revision1:consumer',
            'task:stage06:revision2:producer','task:stage06:revision2:consumer')
        and re.search(r'/root_review_packet/synthesis_proposal/normalized_claims/[0-9]+/subject$', pointer) is not None
        and all(type(parent[k]) is str and parent[k] for k in ('claim_id','predicate','time_envelope_ref'))
        and all(type(parent[k]) is list and all(type(item) is str for item in parent[k])
            for k in ('provenance_refs','evidence_refs')))


def scan_json(publisher, value, reference, annotations):
    def walk(item, parts=(), depth=0):
        require(depth <= 96, 'stage08_return_json_depth')
        if type(item) is list:return [walk(child, parts+(i,), depth+1) for i,child in enumerate(item)]
        if type(item) is not dict:return item
        result = {}
        for key,child in item.items():
            pointer = '/'+'/'.join(str(p).replace('~','~0').replace('/','~1') for p in parts+(key,))
            if key in ('subject','nonce','stderr') and public_field(item,key,pointer,parts):
                annotations.append(dict(file_ref=reference,json_pointer=pointer,
                    value_sha256=sha(canonical(child)),containing_object_sha256=sha(canonical(item)),
                    basis='EXACT_FINITE_NATIVE_PUBLIC_SHAPE'))
                publisher._no_secrets(walk(child,parts+(key,),depth+1))
            else:result[key] = walk(child,parts+(key,),depth+1)
        return result
    publisher._no_secrets(walk(value))


def references(value, depth=0):
    require(depth <= 96, 'stage08_return_reference_depth')
    if type(value) is dict:
        if set(value) == {'path', 'sha256', 'bytes', 'classification'} and value.get('classification') == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY':
            path = Path(value['path'])
            if path.is_absolute() and path.is_relative_to(PROJECT/'workspace/owner_documents/review/task_evidence'):
                require(type(value['bytes']) is int and 0 <= value['bytes'] <= MAX_FILE
                    and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['sha256']),
                    'stage08_return_portable_evidence_shape')
                yield dict(path=path.relative_to(PROJECT).as_posix(), sha256=value['sha256'], size_bytes=value['bytes'])
        if set(value)=={'path','sha256'} and type(value['path']) is str \
                and value['path'].startswith(TWO_FIELD_ACTUAL_PREFIXES) \
                and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']):
            yield dict(value)
        if {'path','sha256','size_bytes'} <= set(value) and type(value['path']) is str \
                and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']) \
                and type(value['size_bytes']) is int:
            yield {key:value[key] for key in ('path','sha256','size_bytes')}
        for child in value.values():yield from references(child,depth+1)
    elif type(value) is list:
        for child in value:yield from references(child,depth+1)


def historical_state_metadata(value, reference, review):
    """Verify exact saved history without asserting its old paths as current."""
    rule = HISTORICAL_STATE_METADATA.get(reference['path'])
    if rule is None:
        return None
    require(reference == dict(path=reference['path'], sha256=rule['sha256'],
        size_bytes=rule['size_bytes']) and reference in review['metadata_refs']
        and reference['path'] not in review['code_source_pins'],
        'stage08_return_historical_metadata_pin')
    require(type(value) is dict and value.get('schema') == rule['schema'],
        'stage08_return_historical_metadata_schema')
    if rule['kind'] == 'SNAPSHOT_ROWS':
        rows = value.get('files')
    elif rule['kind'] == 'BASELINE_ROWS':
        rows = value.get('protected_initial_snapshots')
    else:
        require(rule['kind'] == 'SUPPLEMENT_ROWS', 'stage08_return_historical_metadata_kind')
        rows = [value.get(key) for key in ('file', 'operation_snapshot_row',
            'closed_snapshot_row', 'task_state_snapshot_row')]
    require(type(rows) is list and len(rows) == rule['pairs'],
        'stage08_return_historical_metadata_count')
    seen, observations = set(), []
    for row in rows:
        require(type(row) is dict and set(row) == {'current_ref', 'snapshot_ref'},
            'stage08_return_historical_pair_shape')
        current, saved = row['current_ref'], row['snapshot_ref']
        for item in (current, saved):
            require(type(item) is dict and set(item) == {'path', 'sha256', 'size_bytes'}
                and type(item['path']) is str and type(item['sha256']) is str
                and re.fullmatch('[0-9a-f]{64}', item['sha256']) is not None
                and type(item['size_bytes']) is int and 0 <= item['size_bytes'] <= MAX_FILE,
                'stage08_return_historical_reference_shape')
        require(current['path'] not in seen
            and saved['path'] == rule.get('snapshot_root', HISTORICAL_STATE_SNAPSHOT_ROOT) + '/' + current['path']
            and saved['sha256'] == current['sha256']
            and saved['size_bytes'] == current['size_bytes'],
            'stage08_return_historical_saved_pair')
        exact(saved)
        seen.add(current['path'])
        observations.append(dict(historical_path_ref=current, verified_saved_body_ref=saved,
            saved_body_selection='UNCHANGED_EXPLICIT_SELECTION_RULES'))
    if rule['kind'] == 'BASELINE_ROWS':
        current_by_path = {row['current_ref']['path']:row['current_ref'] for row in rows}
        for field in ('ledger_ref', 'TaskStore_ref', 'ACK_0da_ref'):
            item = value.get(field)
            require(type(item) is dict and current_by_path.get(item.get('path')) == item,
                'stage08_return_historical_baseline_join')
    return dict(file_ref=reference, schema=value['schema'],
        classification='EXACT_PINNED_HISTORICAL_METADATA_NOT_CURRENT_ACTUAL_EDGES',
        original_metadata_bytes_unchanged=True, privacy_scanned=True,
        current_path_bytes_not_asserted=True, saved_pair_count=len(observations),
        verified_saved_pairs=observations)


def current_ordinary_results(tasks, started_utc, *, operation_id=OPERATION):
    """Resolve accepted output edges only for this operation's ordinary rounds."""
    require(type(tasks.get('tasks')) is dict, 'stage08_return_task_state_shape')
    for task_id, row in tasks['tasks'].items():
        current = any(event.get('kind') == 'ROUND_STARTED'
            and event.get('operation_round', {}).get('normal_round_scope', {}).get('owner_operation_id') == operation_id
            for event in row.get('history', []))
        if not current:
            continue
        require(re.fullmatch(r'radik-task:[0-9a-f]{32}', task_id), 'stage08_return_task_identity')
        for result in row.get('results', []):
            if result['accepted_at'] < started_utc:
                continue
            pin = result['sha256']
            require(type(pin) is str and re.fullmatch('[0-9a-f]{64}', pin)
                and result['filename'] == task_id.split(':')[1] + '-' + pin + '.json',
                'stage08_return_result_filename_binding')
            name = 'workspace/owner_documents/output/' + result['filename']
            raw = read(name)
            value = json.loads(raw)
            require(sha(raw) == pin and value.get('task_id') == task_id
                and all(value.get(key) == result[key] for key in ('result_id', 'accepted_at', 'valid_to')),
                'stage08_return_result_identity')
            yield dict(path=name, sha256=pin, size_bytes=len(raw))


def current_operation_evidence(tasks, ledger, receipt, manifest):
    """Discover only finite public producer files bound to this closed operation.

    Filenames discover evidence; ledger/task/source bindings authorize selection.
    These portable bytes neither restore authority nor change UNKNOWN outcomes.
    """
    require(type(tasks.get('tasks')) is dict and type(ledger.get('attempts')) is list,
        'stage08_return_current_indexes')
    selected_tasks = {}
    for task_id, row in tasks['tasks'].items():
        rounds = [event.get('operation_round', {})
            for event in row.get('history', []) if event.get('kind') == 'ROUND_STARTED']
        if any(scope.get('normal_round_scope', {}).get('owner_operation_id') == OPERATION for scope in rounds):
            require(re.fullmatch(r'radik-task:[0-9a-f]{32}', task_id) is not None
                and row.get('spec', {}).get('task_id') == task_id, 'stage08_return_current_task')
            selected_tasks[task_id] = rounds
    attempts = [row for row in ledger['attempts'] if row.get('owner_operation_id') == OPERATION]
    require(len(selected_tasks) <= 2 and len(attempts) <= 9, 'stage08_return_finite_current_scope')
    refs = []; observations = []
    def observed(name):
        raw = read(name)
        return dict(path=name, sha256=sha(raw), size_bytes=len(raw)), json.loads(raw)
    source_sha = sha(canonical(manifest['pins']))
    transport_root = 'review/direct_plan_passage/transport_observations'
    directories = []
    if owned(transport_root).exists():
        names = sorted(os.listdir(owned(transport_root)))
        require(len(names) <= 1024, 'stage08_return_transport_directory_bound')
        for name in names:
            if re.fullmatch(r'[0-9]{10,22}', name) and int(name) >= receipt['started_utc'] * 1000000000:
                relative = transport_root + '/' + name
                require(owned(relative).is_dir(), 'stage08_return_transport_directory')
                directories.append(relative)
    seen_attempts = set()
    for row in attempts:
        attempt = row['attempt_id']; task_id = row.get('round_binding', {}).get('task_id')
        require(re.fullmatch(r'radik-call:[0-9a-f]{32}', attempt) is not None
            and attempt not in seen_attempts and task_id in selected_tasks
            and row.get('round_binding') in selected_tasks[task_id], 'stage08_return_attempt_task_binding')
        seen_attempts.add(attempt)
        stem = attempt.split(':')[1]
        matching = [directory for directory in directories if any(
            owned(directory + '/' + kind + '_' + stem + '.json').exists()
            for kind in ('reserved', 'result', 'http'))]
        require(len(matching) <= 1, 'stage08_return_transport_ambiguous_attempt')
        for kind in ('reserved', 'result', 'http'):
            name = (matching[0] + '/' + kind + '_' + stem + '.json') if matching else None
            if name is None or not owned(name).exists():
                observations.append(dict(kind='TRANSPORT', attempt_id=attempt, record_kind=kind,
                    status='ABSENT_AT_SELECTION', historical_outcome=row.get('outcome')))
                continue
            reference, value = observed(name)
            require(value.get('reservation_id') == attempt and value.get('source_identity_sha256') == source_sha,
                'stage08_return_transport_identity')
            if kind == 'http':
                require(value.get('schema') == 'radik.direct_plan_http_header_observation.v01',
                    'stage08_return_transport_schema')
            else:
                guard = value.get('semantic_reservation_guard', {})
                expected_body = row.get('telemetry', {}).get('wire_body_sha256')
                require(value.get('schema') == 'radik.direct_plan_role_observation.v01'
                    and value.get('role') == row.get('role')
                    and value.get('context_sha256') == row.get('context_sha256')
                    and guard.get('task_id') == task_id
                    and type(expected_body) is str and re.fullmatch('[0-9a-f]{64}', expected_body)
                    and value.get('wire', {}).get('body_sha256') == expected_body
                    and sha(canonical(value.get('request_body'))) == expected_body,
                    'stage08_return_transport_task_body_binding')
            refs.append(reference)
            observations.append(dict(kind='TRANSPORT', attempt_id=attempt, task_id=task_id,
                record_kind=kind, file_ref=reference, status='EXACT_CURRENT_ATTEMPT_PUBLIC_RECORD',
                historical_outcome=row.get('outcome')))
    labels = {'dynamic_delta_exact_nested_review': 'builtins.tuple',
        'dynamic_delta_business_consumer': 'builtins.dict', 'dynamic_native_work': 'builtins.dict',
        'dynamic_delta_current_dependency_plan': 'builtins.dict'}
    for task_id in sorted(selected_tasks):
        task_hash = sha(canonical(task_id))
        expected_root = 'root:radik:dynamic:' + ':'.join(task_hash[index:index+8] for index in (0, 8, 16))
        directory = 'workspace/owner_documents/review/task_evidence/' + task_hash
        found = {label: 0 for label in labels}
        if owned(directory).exists():
            names = sorted(os.listdir(owned(directory)))
            require(len(names) <= 256, 'stage08_return_task_evidence_bound')
            for name in names:
                match = re.fullmatch(r'([a-z][a-z0-9_]{0,47})_([0-9a-f]{64})\.json', name)
                if match is None or match[1] not in labels:
                    continue
                label = match[1]; reference, value = observed(directory + '/' + name)
                require(reference['sha256'] == match[2], 'stage08_return_task_evidence_hash')
                require(set(value) == {'classification', 'type', 'body'}
                    and value['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
                    and value['type'] == labels[label], 'stage08_return_task_evidence_schema')
                body = value['body']
                if label == 'dynamic_delta_exact_nested_review':
                    require(type(body) is list and len(body) == 3
                        and body[0].get('task_id') == task_id
                        and body[0].get('owning_root_id') == expected_root
                        and body[2].get('runtime_report', {}).get('request_id') == task_id,
                        'stage08_return_task_evidence_binding')
                elif label == 'dynamic_delta_business_consumer':
                    invocation = body.get('actual_parent_invocation', {})
                    require(invocation.get('task_id') == task_id
                        and invocation.get('owning_root_id') == expected_root,
                        'stage08_return_task_evidence_binding')
                elif label == 'dynamic_native_work':
                    require(body.get('program', {}).get('candidate', {}).get('task_id') == task_id
                        and body.get('artifact', {}).get('owner_root_id') == expected_root,
                        'stage08_return_task_evidence_binding')
                else:
                    require(type(body) is dict and set(body) == {'cold_bridge', 'plan'},
                        'stage08_return_task_evidence_schema')
                task_bindings = set(); root_bindings = set()
                def bindings(item, depth=0):
                    require(depth <= 96, 'stage08_return_json_depth')
                    if type(item) is list:
                        for child in item:bindings(child, depth+1)
                    elif type(item) is dict:
                        for key, child in item.items():
                            if key == 'task_id' and type(child) is str:task_bindings.add(child)
                            if key in ('owning_root_id', 'owner_root_id') and type(child) is str:root_bindings.add(child)
                            bindings(child, depth+1)
                bindings(body)
                require(task_bindings == {task_id} and root_bindings == {expected_root},
                    'stage08_return_task_evidence_binding')
                refs.append(reference); found[label] += 1
                observations.append(dict(kind='TASK_PRODUCER', task_id=task_id, label=label,
                    file_ref=reference, status='EXACT_CURRENT_TASK_PORTABLE_EVIDENCE'))
        for label, count in found.items():
            if not count:observations.append(dict(kind='TASK_PRODUCER', task_id=task_id,
                label=label, status='ABSENT_AT_SELECTION'))
    return refs, observations


def select_payload(*, publisher, admission_ref, admission, review_ref, review, receipt_ref):
    """Pure selection plus exact reads; suitable for an admitted mock-publisher fixture."""
    receipt = json.loads(exact(receipt_ref))
    reservation = json.loads(read(RESERVATION))
    require(receipt.get('schema') == 'radik.stage08.owner_terminal_receipt.v01'
        and receipt.get('admission_ref') == admission_ref
        and receipt.get('children_reaped') is True and receipt.get('process_group_closed') is True
        and receipt.get('lock_released') is True and reservation.get('state') == 'CLOSED'
        and reservation.get('receipt_ref') == receipt_ref
        and reservation.get('run_binding') == receipt.get('run_binding')
        and reservation.get('retry_allowed') is False, 'stage08_return_actual_closure')
    roots = review['evidence_roots']
    expected_roots = {admission['terminal_directory'], admission['evidence_directory'],
        'workspace/stage08_' + COMPACT}
    require(set(roots) == expected_roots and len(roots) == 3, 'stage08_return_evidence_roots')
    allowed_current = {'state/console_model_turns.json', RESERVATION,
        'workspace/owner_documents/state/dynamic_tasks.json',
        'state/stage08_refresh_operations/' + COMPACT + '.json'}
    require(set(review['current_observation_paths']) <= allowed_current,
        'stage08_return_current_observation_scope')
    payload = {}; annotations = []; omitted = []; pending = []; seen = set(); total = 0
    omitted_source_paths=set()
    source_json_documents=[]
    historical_metadata_documents=[]
    actual_reference_observations=[]
    round_companion_observations=[]
    observed_round_companions=set()
    producer_evidence_observations=[]
    reporting_sidecars={admission['terminal_directory']+'/'+name for name in (
        'return_tail_child_started.json','return_tail_first_failure.json',
        'return_tail_primary_failure.json','return_tail_readback.json')}
    def enqueue(name, reference=None):
        owned(name)
        if name in reporting_sidecars:
            # This publisher cannot include its own still-changing reporting
            # evidence. The exact current operation paths remain local; owner
            # execution receipts/failures and historical diagnostics are kept.
            if name not in seen:
                omitted.append(dict(path=name,reason='CURRENT_POST_OWNER_REPORTING_SIDECAR_RETAINED_LOCALLY'))
                seen.add(name)
            return
        # A previous directory selection is no substitute for this causal
        # reference. Check every encountered identity, including duplicates.
        if reference is not None:
            require(reference['path'] == name, 'stage08_return_reference_path')
            exact(reference)
        if name not in seen:pending.append((name,reference));seen.add(name)
    enqueue(admission_ref['path'], admission_ref);enqueue(review_ref['path'],review_ref)
    enqueue(receipt_ref['path'],receipt_ref);enqueue(RESERVATION)
    for name in ('command_review_ref','profile_ref','refresh_policy_ref','auth_only_review_ref'):
        if name in admission:enqueue(admission[name]['path'],admission[name])
    for reference in review['metadata_refs']:enqueue(reference['path'],reference)
    for name in review['current_observation_paths']:
        if owned(name).exists():enqueue(name)
    current_refs, producer_evidence_observations = current_operation_evidence(
        json.loads(read('workspace/owner_documents/state/dynamic_tasks.json')),
        json.loads(read('state/console_model_turns.json')), receipt, json.loads(exact(admission['profile_ref'])))
    for reference in current_refs:enqueue(reference['path'], reference)
    for name,pin in review['code_source_pins'].items():
        data=read(name);require(sha(data)==pin,'stage08_return_source_changed')
        if name in SCHEMA_DEFINITION_OMISSIONS:
            expected,size=SCHEMA_DEFINITION_OMISSIONS[name]
            manifest=json.loads(exact(admission['profile_ref']))
            logical='schemas/'+Path(name).name
            require(pin==expected and len(data)==size and manifest['native_files'][logical]==
                dict(path=name,sha256=expected,size_bytes=size), 'stage08_return_schema_definition_identity')
            omitted.append(dict(path=name,sha256=expected,size_bytes=size,
                reason='EXACT_PINNED_NATIVE_SCHEMA_DEFINITION_NOT_OBSERVATION_PAYLOAD'))
            omitted_source_paths.add(name)
            continue
        enqueue(name,dict(path=name,sha256=pin,size_bytes=len(data)))
    quota_root = 'state/stage08_save_operations/' + COMPACT
    refresh_root = 'state/stage08_refresh_operations/' + COMPACT
    refresh_pattern=re.compile(re.escape(refresh_root)+r'/(?:'
        r'attempt_(?:01|02)_(?:reserved|closed)\.json|'
        r'preflight_failure(?:_[0-9]{6})?\.json|'
        r'(?:entry_recovery|recovered|entry_epoch|entry)_[0-9]{6}\.json|'
        r'(?:recovered|entry)_[0-9]{6}/attempt_(?:01|02)_(?:reserved|closed)\.json|'
        r'entry_[0-9]{6}/preflight_checkpoint\.json)')
    def public_refresh_path(name):
        return name==refresh_root+'.json' or refresh_pattern.fullmatch(name) is not None
    refresh_files=set()
    if owned(refresh_root+'.json').exists():refresh_files.add(refresh_root+'.json')
    refresh_directory=owned(refresh_root)
    if refresh_directory.exists():
        require(refresh_directory.is_dir(),'stage08_return_refresh_directory')
        # Only this operation's explicit public grammar is inspected, at most
        # one entry/recovery subdirectory deep. Private AUTH stores are not read.
        with os.scandir(refresh_directory) as entries:
            names=sorted(entry.name for entry in entries)
        require(len(names)<=4096,'stage08_return_file_count')
        for name in names:
            relative=refresh_root+'/'+name
            item=refresh_directory/name
            require(not item.is_symlink(),'stage08_return_symlink')
            if public_refresh_path(relative):
                refresh_files.add(relative)
            elif re.fullmatch(r'(?:recovered|entry)_[0-9]{6}',name):
                require(item.is_dir(),'stage08_return_refresh_entry_directory')
                with os.scandir(item) as entries:
                    children=sorted(entry.name for entry in entries)
                require(len(children)<=4096,'stage08_return_file_count')
                for child in children:
                    require(not (item/child).is_symlink(),'stage08_return_symlink')
                    selected=relative+'/'+child
                    if public_refresh_path(selected):refresh_files.add(selected)
            require(len(refresh_files)<=4096,'stage08_return_file_count')
    for name in sorted(refresh_files):enqueue(name)
    for root in [*roots, quota_root]:
        base=owned(root)
        if not base.exists():continue
        require(base.is_dir(),'stage08_return_evidence_directory')
        for directory,dirs,names in os.walk(base,followlinks=False):
            require(len(pending)<=4096,'stage08_return_file_count')
            for name in dirs:require(not (Path(directory)/name).is_symlink(),'stage08_return_symlink')
            for name in names:
                relative=(Path(directory)/name).relative_to(PROJECT).as_posix()
                owned(relative)
                if Path(relative).suffix in ('.json','.jsonl','.txt','.md','.xml','.wasm'):
                    enqueue(relative)
                else:omitted.append(dict(path=relative,reason='NOT_IN_PUBLIC_PAYLOAD_SUFFIX_SET'))
    def followable(name):
        return (any(name.startswith(root+'/') for root in [*roots,quota_root])
            or public_refresh_path(name)
            or name.startswith('workspace/owner_documents/')
            or name.startswith(('state/normal_operations/','state/normal_rounds/')))
    def enqueue_actual(reference):
        data=read(reference['path'])
        require(sha(data)==reference['sha256'] and ('size_bytes' not in reference
            or len(data)==reference['size_bytes']), 'stage08_return_reference_changed')
        observed=dict(path=reference['path'],sha256=reference['sha256'],size_bytes=len(data))
        actual_reference_observations.append(dict(original_ref=reference,observed_file_ref=observed,
            original_record_bytes_unchanged=True))
        enqueue(observed['path'],observed)
        name=observed['path']
        if re.fullmatch(r'state/normal_(operations|rounds)/[0-9a-f]{32}\.json',name) \
                and name not in observed_round_companions:
            observed_round_companions.add(name)
            companion=name+'.closed'
            if owned(companion).exists():
                closed_raw=read(companion)
                closed_ref=dict(path=companion,sha256=sha(closed_raw),size_bytes=len(closed_raw))
                enqueue(companion,closed_ref)
                round_companion_observations.append(dict(actual_grant_ref=observed,
                    companion_ref=closed_ref,status='PRESENT_HASHED_FROM_EXACT_GRANT_PATH',
                    original_record_bytes_unchanged=True,directory_crawl=False))
            else:
                round_companion_observations.append(dict(actual_grant_ref=observed,
                    companion_path=companion,status='ABSENT_AT_SELECTION',directory_crawl=False))
    while pending:
        name,reference=pending.pop(0)
        if name in omitted_source_paths:continue
        require(len(payload)<4096,'stage08_return_file_count')
        data=exact(reference) if reference is not None else read(name)
        source_ref=dict(path=name,sha256=sha(data),size_bytes=len(data))
        require(not publisher.excluded(Path(name).parts),'stage08_return_publisher_path_exclusion')
        suffix=Path(name).suffix
        closed_json=re.fullmatch(r'state/normal_(operations|rounds)/[0-9a-f]{32}\.json\.closed',name) is not None
        if suffix in ('.json','.jsonl') or closed_json:
            values=[json.loads(data)] if suffix=='.json' or closed_json else [json.loads(line) for line in data.splitlines() if line.strip()]
            for value in values:
                scan_json(publisher,value,source_ref,annotations)
                # Pinned source/scenario/predecessor data can describe old
                # observations. Preserve it exactly; it is not a new actual
                # causal assertion about the current owner state.
                historical = historical_state_metadata(value, source_ref, review)
                if historical is not None:
                    historical_metadata_documents.append(historical)
                elif name not in review['code_source_pins']:
                    if name == 'workspace/owner_documents/state/dynamic_tasks.json':
                        for linked in current_ordinary_results(value, receipt['started_utc']):
                            enqueue_actual(linked)
                    for linked in references(value):
                        if followable(linked['path']):enqueue_actual(linked)
            if name in review['code_source_pins']:
                source_json_documents.append(dict(file_ref=source_ref,
                    classification='EXACT_PINNED_SOURCE_DOCUMENT_NOT_CURRENT_ACTUAL_EDGE',
                    privacy_scanned=True,nested_references_followed=False))
        elif suffix=='.wasm':require(data.startswith(b'\x00asm\x01\x00\x00\x00'),'stage08_return_wasm_shape')
        else:require(suffix in ('.py','.md','.txt','.xml','.toml'), 'stage08_return_suffix')
        total+=len(data);require(total<=MAX_TOTAL,'stage08_return_total_bytes')
        payload[name]=data
    note=dict(schema='radik.stage08.owner_return_selection.v01',operation_id=OPERATION,
        actual_acceptance='PENDING_INDEPENDENT_REVIEW',source_review_ref=review_ref,
        terminal_receipt_ref=receipt_ref,selected_count=len(payload),selected_bytes=total,
        selected_files=[dict(path=name,sha256=sha(data),size_bytes=len(data)) for name,data in sorted(payload.items())],
        excluded_files=omitted,public_field_annotations=annotations,
        source_json_documents=source_json_documents,
        historical_metadata_documents=historical_metadata_documents,
        actual_reference_observations=actual_reference_observations,
        round_companion_observations=round_companion_observations,
        producer_evidence_observations=producer_evidence_observations,
        refresh_public_records=sorted(refresh_files),
        refresh_reference_policy='Only the current operation public entry, checkpoint, failure, recovery, ledger and attempt grammar is selected. Exact causal references are reread; no private AUTH store or reusable authority is restored.',
        current_reporting_sidecar_paths=sorted(reporting_sidecars),
        reporting_sidecar_policy='Current post-owner reporting records remain local and are not claimed inside this in-progress archive. Owner execution receipts, first failures and earlier diagnostics keep their existing selection rules.',
        source_reference_policy='Pinned source JSON bytes are verified, privacy-scanned and archived; historical nested references are not asserted as current actual edges.',
        actual_reference_policy='Actual evidence, current observations, receipts and their selected dependencies retain exact recursive reference verification.',
        historical_metadata_policy='Only exact source-bound historical metadata records, also admitted as RETURN metadata, use verified saved-body pairs rather than fresh current-path assertions. Their original JSON remains unchanged and privacy-scanned; all other actual edges retain exact verification. Saved bodies remain referenced and verified under unchanged explicit selection rules.',
        raw_terminal_logs='PRESERVED_LOCALLY_NOT_INCLUDED',automatic_repack=False)
    payload['stage08_owner_return_selection.json']=canonical(note)+b'\n'
    payload['README_STAGE08_OWNER_RETURN.md']=(
        '# Stage08 owner evidence return\n\nThis package contains the exact files listed in the selection and archive manifests. '
        'The owner process group was reaped and its operation reservation was CLOSED before selection. '
        'Runtime acceptance remains pending independent review. Raw terminal streams remain at their local paths; '
        'they are not included. Prior archives, reservations, UNKNOWN history and accepted stage boundaries are preserved. '
        'The current publisher child start/closure/failure sidecars remain local; this archive does not claim its own later delivery or closure evidence. '
        'Packaging authorizes no retry, model call, E, SAVE, publication or later-stage work.\n').encode()
    return payload,note


def publish_once(publisher, payload, review, review_raw):
    return publisher._build(kind='stage08_owner',key=KEY,payload=payload,record=review,
        review_raw=review_raw,basis=review['basis'],prior=review['prior_archives'])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--admission',required=True);parser.add_argument('--sha256',required=True)
    parser.add_argument('--receipt',required=True);parser.add_argument('--receipt-sha256',required=True)
    args=parser.parse_args()
    require(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
        'stage08_return_interpreter_flags')
    require(args.admission==PASSAGE+'/owner_admission_successor_21.json','stage08_return_admission_path')
    data=read(args.admission);admission_ref=dict(path=args.admission,sha256=args.sha256,size_bytes=len(data))
    admission=json.loads(exact(admission_ref));review_ref=admission['return_review_ref']
    review_raw=exact(review_ref);review=json.loads(review_raw)
    manifest=json.loads(exact(admission['profile_ref']))
    source=json.loads(exact(manifest['source_review_ref']))
    require(review.get('schema')=='radik.stage08.owner_return_review.v01'
        and review.get('status')=='SOURCE_ACCEPTED_FOR_ONE_STAGE08_OWNER_RETURN'
        and review.get('reviewer')==REVIEWER and review.get('author')!=REVIEWER
        and review.get('operation_id')==OPERATION and review.get('approved_invocation_count')==1
        and review.get('owner_actual_acceptance')=='PENDING_INDEPENDENT_REVIEW'
        and review.get('public_push_authorized')is False
        and review.get('code_source_pins')==manifest['pins']
        and source.get('reviewer')==REVIEWER and source.get('author')!=REVIEWER
        and source.get('status')=='STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION'
        and source.get('pins')==manifest['pins'], 'stage08_return_source_review')
    publisher_ref=review['publisher_ref'];publisher_raw=exact(publisher_ref)
    require(publisher_ref['path']==PUBLISHER and sha(publisher_raw)==PUBLISHER_SHA,
        'stage08_return_unchanged_publisher')
    require(args.receipt==admission['terminal_directory']+'/receipt.json','stage08_return_receipt_path')
    receipt_data=read(args.receipt)
    receipt_ref=dict(path=args.receipt,sha256=args.receipt_sha256,size_bytes=len(receipt_data))
    # Pin this adapter before executing the accepted publisher or selecting data.
    self_path=PASSAGE+'/return_after_owner.py'
    require(manifest['pins'].get(self_path)==sha(read(self_path)), 'stage08_return_adapter_pin')
    publisher=types.ModuleType('stage08_unchanged_return_publisher');publisher.__file__=str(PROJECT/PUBLISHER)
    exec(compile(publisher_raw,publisher.__file__,'exec',dont_inherit=True),publisher.__dict__)
    payload,_note=select_payload(publisher=publisher,admission_ref=admission_ref,admission=admission,
        review_ref=review_ref,review=review,receipt_ref=receipt_ref)
    result=publish_once(publisher,payload,review,review_raw)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result.get('report_status')=='DELIVERY_VERIFIED' else 2


if __name__=='__main__':
    raise SystemExit(main())
