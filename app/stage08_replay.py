"""Offline raw-byte, pure integrity-seal and causal-link replay.

This scope checks preserved records and local links. It does not reconstruct a
live Root/Host, rerun validators, execute Work or recreate current permission.
"""
import hashlib
import json
import os
from pathlib import Path
import stat


def require(value, reason):
    if not value:
        raise ValueError(reason)


def replay(project, references, *, seal_ref, require_complete=True):
    project = Path(project).resolve(strict=True)
    require(type(seal_ref) is dict and type(require_complete) is bool, 'stage08_replay_seal_required')
    require(type(references) in (tuple, list) and 0 < len(references) <= 2048,
        'stage08_replay_reference_bound')
    seen, records, checked, all_records = set(), [], [], []
    def read(ref):
        require(type(ref) is dict and {'path', 'sha256'} <= set(ref), 'stage08_replay_reference')
        path = Path(ref['path']); path = path if path.is_absolute() else project/path
        require(path.is_relative_to(project) and not {'private', '.git', '.codex', '.aws'}.intersection(path.parts),
            'stage08_replay_owned_public_path')
        cursor = project
        for part in path.relative_to(project).parts:
            require(part not in ('', '.', '..'), 'stage08_replay_path')
            cursor /= part
            require(not cursor.is_symlink(), 'stage08_replay_symlink')
        size = ref.get('size_bytes', ref.get('bytes'))
        require(type(size) is int and 0 <= size <= 64*1024*1024, 'stage08_replay_size')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == size,
                'stage08_replay_regular_file')
            raw = stream.read(size+1)
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == ref['sha256'],
            'stage08_replay_exact_bytes')
        key = (str(path), ref['sha256'])
        if key not in seen:
            seen.add(key); checked.append(dict(path=str(path.relative_to(project)), sha256=ref['sha256'], size_bytes=size))
        value = json.loads(raw) if path.suffix == '.json' else None
        if value is not None:all_records.append(value)
        return value
    for ref in references:
        records.append(read(ref))
    # Nested explicitly sized references are read as evidence, never as code or
    # authority. An absent reference is a failure rather than a skipped row.
    def walk(value):
        if type(value) is dict:
            if {'path', 'sha256'} <= set(value) and ('bytes' in value or 'size_bytes' in value):
                key = (value['path'], value['sha256'])
                path = Path(value['path']); path = path if path.is_absolute() else project/path
                if (str(path), value['sha256']) not in seen:
                    nested = read(value)
                    require(len(seen) <= 8192, 'stage08_replay_nested_bound')
                    walk(nested)
            for nested in value.values():
                walk(nested)
        elif type(value) is list:
            for nested in value:
                walk(nested)
    for record in records:
        walk(record)
    # Index exact observed outputs across the complete captured record closure.
    # This is structural replay, not a re-execution or fresh Root acceptance.
    native_results, accepted_results, invocations = {}, {}, {}
    def index(value):
        if type(value) is dict:
            identity = value.get('result_id')
            if type(value.get('invocation_id')) is str and type(value.get('inputs')) is list:
                previous = invocations.get(value['invocation_id'])
                require(previous is None or previous == value, 'stage08_replay_invocation_equivocation')
                invocations[value['invocation_id']] = value
            if type(identity) is str and type(value.get('output')) is list:
                previous = native_results.get(identity)
                require(previous is None or previous == value, 'stage08_replay_result_equivocation')
                native_results[identity] = value
            if type(identity) is str and type(value.get('content')) is str:
                previous = accepted_results.get(identity)
                require(previous is None or previous == value, 'stage08_replay_accepted_equivocation')
                accepted_results[identity] = value
            for nested in value.values():index(nested)
        elif type(value) is list:
            for nested in value:index(nested)
    for record in all_records:index(record)
    causal, upstream, upstream_kinds = 0, 0, set()
    def links(value):
        nonlocal causal, upstream
        if type(value) is dict:
            results = value.get('results')
            if type(results) is list and results and all(type(row) is dict and 'work_id' in row for row in results):
                for row in results:
                    for edge in row.get('consumed_fields', []):
                        if edge.get('reason_code') in ('used:actual_output_field', 'used:actual_historical_output_field'):
                            source = native_results.get(edge['source_artifact_id'])
                            require(source is not None, 'stage08_replay_missing_child_result')
                            field = edge['output_field'][1:].replace('~1', '/').replace('~0', '~')
                            selected = [item for item in source['output'] if item['parameter_name'] == field]
                            require(len(selected) == 1 and edge['downstream_artifact_id'] == row['invocation']['work_instance_id']
                                and source['invocation_id'] in edge['trace_refs']
                                and any(item['value_type'] == selected[0]['value_type'] and item['value'] == selected[0]['value']
                                    for item in row['invocation']['inputs']), 'stage08_replay_exact_value_edge')
                            causal += 1
                    if require_complete and row.get('work_id') in ('document', 'peer', 'pure', 'retained_child') and row.get('invocation'):
                        inputs = row['invocation']['inputs']
                        if len(inputs) == 1 and inputs[0]['parameter_name'] == row['work_id']:
                            bound = json.loads(inputs[0]['value'])
                            require(bound['kind'] == row['work_id'], 'stage08_replay_upstream_kind')
                            if bound['kind'] == 'document':
                                original = accepted_results.get(bound['result_id'])
                                require(original is not None and original['content'] == bound['value'],
                                    'stage08_replay_document_input')
                            else:
                                original = native_results.get(bound['result_id'])
                                require(original is not None, 'stage08_replay_upstream_result')
                                outputs = {item['parameter_name']: item['value'] for item in original['output']}
                                if bound['kind'] == 'peer':
                                    require(json.loads(outputs['result']) == bound['value'], 'stage08_replay_peer_input')
                                elif bound['kind'] == 'pure':
                                    invocation = invocations.get(original['invocation_id'])
                                    require(invocation is not None and outputs['label'] == bound['value']['label']
                                        and any(item['parameter_name'] == 'value' and item['value_type'] == 'INTEGER'
                                            and item['value'] == bound['value']['encoded'] for item in invocation['inputs']),
                                        'stage08_replay_pure_input')
                                else:
                                    historical = bound['value']['historical']['value']
                                    require(outputs[historical['parameter_name']] == historical['value'],
                                        'stage08_replay_retained_input')
                            upstream += 1
                            upstream_kinds.add(bound['kind'])
            for nested in value.values():links(nested)
        elif type(value) is list:
            for nested in value:links(nested)
    for record in all_records:links(record)
    require(not require_complete or causal >= 4 and upstream_kinds == {'document', 'peer', 'pure', 'retained_child'},
        'stage08_replay_connected_edges_required')
    seal = None
    if seal_ref is not None:
        from hedgehog.kernel import integrity_replay_v01 as integrity
        sealed = read(seal_ref)
        sealed = sealed['body'] if sealed.get('classification') == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' else sealed
        require(sealed['references'] == list(references), 'stage08_replay_seal_scope')
        plain = dict(sealed['manifest'])
        plain['seal_profile'] = integrity.SealProfileV01(**plain['seal_profile'])
        for key, cls in (('artifacts', integrity.CanonicalArtifactRefV01),
                ('dependency_edges', integrity.ArtifactDependencyEdgeV01),
                ('root_ownership_bindings', integrity.RootOwnershipBindingV01),
                ('evidence_class_bindings', integrity.EvidenceClassBindingV01),
                ('authority_class_bindings', integrity.AuthorityClassBindingV01)):
            plain[key] = tuple(cls(**row) for row in plain[key])
        manifest = integrity.ArtifactManifestV01(**plain)
        payloads = tuple(('stage08:evidence:%04d:' % ordinal + ref['sha256'], record)
            for ordinal, (ref, record) in enumerate(zip(references, records, strict=True)))
        result = integrity.verify_artifact_replay_v01(manifest=manifest, payload_rows=payloads,
            expected_manifest_hash=sealed['expected_manifest_hash'])
        require(result.replay_status == 'PASS', 'stage08_replay_seal_or_payload_changed')
        seal = integrity.replay_verification_result_to_plain_dict_v01(result)
    return dict(schema='radik.stage08.offline_replay.v01', status='PASS_RAW_BYTE_SEAL_AND_CAPTURED_LINK_SCOPE'
        if require_complete else 'PASS_SEALED_RECORDS_PARTIAL_CAUSAL_SCOPE',
        records_checked=len(records), files_checked=len(checked), causal_edges_checked=causal,
        upstream_value_edges_checked=upstream, integrity_seal_replay=seal,
        checked_files=checked, currentness_recreated=False, semantic_actual_acceptance=False,
        executed_Work=0, executed_E=0, model_calls=0, SAVE_calls=0)


def seal_records(project, references, *, transaction_id, owner_root_id):
    """Seal exact preserved evidence payloads with the existing pure contract."""
    from hedgehog.kernel import integrity_replay_v01 as integrity
    profile = integrity.build_default_seal_profile_v01(timeline_order_required=False)
    artifacts = []
    for ordinal, reference in enumerate(references):
        path = Path(reference['path']); path = path if path.is_absolute() else Path(project)/path
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == reference['sha256'], 'stage08_seal_evidence_changed')
        artifacts.append(integrity.build_canonical_artifact_ref_v01(
            artifact_id='stage08:evidence:%04d:' % ordinal + reference['sha256'], artifact_type='EvidenceReceipt',
            schema_version=profile.artifact_schema_version, transaction_id=transaction_id,
            owner_root_id=owner_root_id, authority_class='EVIDENCE_ONLY', lifecycle_state='RECEIPT_RECORDED',
            payload=json.loads(raw), profile=profile))
    # The seal records evidence custody and order only. Native causal relations
    # are checked against captured input/result bytes by replay(), independently.
    manifest = integrity.build_artifact_manifest_v01(transaction_id=transaction_id, profile=profile,
        artifacts=tuple(artifacts), dependency_edges=(),
        root_ownership_bindings=tuple(integrity.RootOwnershipBindingV01(row.artifact_id, owner_root_id) for row in artifacts),
        evidence_class_bindings=tuple(integrity.EvidenceClassBindingV01(row.artifact_id, 'DEPENDENCY_EVIDENCE') for row in artifacts),
        authority_class_bindings=tuple(integrity.AuthorityClassBindingV01(row.artifact_id, 'EVIDENCE_ONLY') for row in artifacts))
    return dict(schema='radik.stage08.evidence_seal.v01', references=list(references),
        manifest=integrity.artifact_manifest_to_plain_dict_v01(manifest), expected_manifest_hash=manifest.manifest_hash,
        permission_created=False, currentness_created=False, authority_restored=False)
