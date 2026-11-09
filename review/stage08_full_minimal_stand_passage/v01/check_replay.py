"""Offline seal/edge negatives over a completed isolated composition witness.

No Work is rerun. Synthetic upstreams in the earlier fixture remain explicitly
outside the complete Stage08 owner acceptance scope. A separate, wholly
synthetic record set covers the complete parser branch, without claiming that
its producer, invocation, result or edge records came from native execution.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import time


def run(project, composition_ref):
    from app import stage08_replay as replay
    project = Path(project)
    permitted = Path('/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated')
    replay.require(project.is_absolute() and project.parent == permitted and project.name.startswith('REPLAY_')
        and not project.exists() and not project.is_symlink(), 'fixture_fresh_isolated_replay_project')
    started = time.monotonic_ns()
    source_path = Path(composition_ref['path'])
    replay.require(source_path.is_absolute() and source_path.is_relative_to(permitted)
        and source_path.resolve(strict=True) == source_path and not source_path.is_symlink(),
        'fixture_replay_prior_evidence_scope')
    source_raw = source_path.read_bytes()
    replay.require(len(source_raw) == composition_ref['size_bytes']
        and hashlib.sha256(source_raw).hexdigest() == composition_ref['sha256'],
        'fixture_replay_prior_evidence_changed')
    original = json.loads(source_raw)
    replay.require(type(original) is dict and type(original.get('results')) is list
        and {r.get('work_id') for r in original['results']} == {'document', 'peer', 'pure', 'retained_child', 'note'},
        'fixture_replay_actual_composition_witness')
    project.mkdir(mode=0o700, parents=True)
    def put(path, value, *, raw=None):
        raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode() if raw is None else raw
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        replay.require(path.read_bytes() == raw, 'fixture_replay_write_readback')
        return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))
    controls = []
    def sealed(label, value):
        reference = put(project/(label+'.json'), value)
        value = replay.seal_records(project, [reference], transaction_id='transaction:stage08:replay_fixture:'+label,
            owner_root_id='root:stage08:replay_fixture')
        seal_ref = put(project/(label+'_seal.json'), value)
        return reference, seal_ref
    def refused(label, expected, call):
        try:
            call()
        except ValueError as error:
            replay.require(error.args == (expected,), 'fixture_replay_refusal_reason:'+label)
        else:
            raise ValueError('fixture_replay_missing_refusal:'+label)
        controls.append(dict(case=label, disposition='REFUSED', reason=expected))

    reference = put(project/'captured_composition.json', original, raw=source_raw)
    sealed_value = replay.seal_records(project, [reference], transaction_id='transaction:stage08:replay_fixture:positive',
        owner_root_id='root:stage08:replay_fixture')
    seal_ref = put(project/'captured_composition_seal.json', sealed_value)
    positive = replay.replay(project, [reference], seal_ref=seal_ref, require_complete=False)
    replay.require(positive['status'] == 'PASS_SEALED_RECORDS_PARTIAL_CAUSAL_SCOPE'
        and positive['causal_edges_checked'] >= 4 and positive['executed_Work'] == positive['SAVE_calls'] == 0,
        'fixture_replay_positive_scope')
    refused('seal_required', 'stage08_replay_seal_required',
        lambda: replay.replay(project, [reference], seal_ref=None, require_complete=False))

    changed = copy.deepcopy(original)
    note = next(r for r in changed['results'] if r['work_id'] == 'note')
    note['invocation']['inputs'][0]['value'] += ' '
    changed_ref, changed_seal = sealed('changed_invocation_copy', changed)
    refused('changed_invocation_copy', 'stage08_replay_invocation_equivocation',
        lambda: replay.replay(project, [changed_ref], seal_ref=changed_seal, require_complete=False))

    # Change every captured copy consistently so this control reaches the
    # causal-value check instead of the earlier duplicate-record check.
    invocation_id = note['invocation']['invocation_id']
    field_name = note['invocation']['inputs'][0]['parameter_name']
    def change_invocation_copies(value):
        if type(value) is dict:
            changed = {key: change_invocation_copies(nested) for key, nested in value.items()}
            if value.get('invocation_id') == invocation_id and type(value.get('inputs')) is list:
                for item in changed['inputs']:
                    if item['parameter_name'] == field_name:
                        item['value'] += ' '
            return changed
        if type(value) is list:
            return [change_invocation_copies(nested) for nested in value]
        return value
    changed_ref, changed_seal = sealed('changed_consumed_field', change_invocation_copies(original))
    refused('changed_consumed_field', 'stage08_replay_exact_value_edge',
        lambda: replay.replay(project, [changed_ref], seal_ref=changed_seal, require_complete=False))

    changed_seal_value = copy.deepcopy(sealed_value)
    changed_seal_value['expected_manifest_hash'] = '0'*64
    changed_seal_ref = put(project/'changed_seal_hash.json', changed_seal_value)
    refused('changed_seal_hash', 'stage08_replay_seal_or_payload_changed',
        lambda: replay.replay(project, [reference], seal_ref=changed_seal_ref, require_complete=False))

    child = next(r for r in original['results'] if r['work_id'] == 'document')['result']['result_id']
    def remove_result(value):
        if type(value) is dict:
            if value.get('result_id') == child and type(value.get('output')) is list:
                return dict(removed_only_for_negative_control=True)
            return {k: remove_result(v) for k, v in value.items()}
        if type(value) is list:
            return [remove_result(v) for v in value]
        return value
    missing = remove_result(original)
    missing_ref, missing_seal = sealed('missing_native_child', missing)
    refused('missing_native_child', 'stage08_replay_missing_child_result',
        lambda: replay.replay(project, [missing_ref], seal_ref=missing_seal, require_complete=False))

    raw_changed = dict(reference, sha256='0'*64)
    refused('changed_raw_bytes_binding', 'stage08_replay_exact_bytes',
        lambda: replay.replay(project, [raw_changed], seal_ref=seal_ref, require_complete=False))

    # Keep the actual captured witness above unchanged. These fresh fixture IDs
    # and constructed records exercise only the offline parser's complete
    # branch. Their seal establishes byte custody, not actual native execution.
    kinds = ('document', 'peer', 'pure', 'retained_child')
    captured = {}
    for kind in kinds:
        row = next(row for row in original['results'] if row['work_id'] == kind)
        fields = row['invocation']['inputs']
        replay.require(len(fields) == 1 and fields[0]['parameter_name'] == kind,
            'fixture_replay_captured_input_shape')
        bound = json.loads(fields[0]['value'])
        replay.require(bound['kind'] == kind, 'fixture_replay_captured_input_kind')
        captured[kind] = copy.deepcopy(bound['value'])
    prefix = 'fixture:stage08:synthetic_replay:' + project.name + ':'
    def encoded(value):
        return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    def field(name, value, value_type='TEXT'):
        return dict(parameter_name=name, value_type=value_type, value=value)
    retained_text = encoded(captured['retained_child'])
    values = dict(captured, retained_child=dict(
        historical=dict(value=field('synthetic_retained', retained_text)),
        synthetic_only=True, original_fixture_value=copy.deepcopy(captured['retained_child'])))
    producers = dict(document=dict(result_id=prefix+'producer:document', content=values['document']),
        peer=dict(result_id=prefix+'producer:peer', invocation_id=prefix+'producer_invocation:peer',
            output=[field('result', encoded(values['peer']))]),
        pure=dict(result_id=prefix+'producer:pure', invocation_id=prefix+'producer_invocation:pure',
            output=[field('label', values['pure']['label'])]),
        retained_child=dict(result_id=prefix+'producer:retained_child',
            invocation_id=prefix+'producer_invocation:retained_child',
            output=[field('synthetic_retained', retained_text)]))
    producer_invocations = [dict(invocation_id=prefix+'producer_invocation:pure',
        inputs=[field('value', values['pure']['encoded'], 'INTEGER')])]
    rows, note_inputs, note_edges = [], [], []
    for kind in kinds:
        binding = dict(kind=kind, result_id=producers[kind]['result_id'], value=values[kind],
            sha256=hashlib.sha256(encoded(values[kind]).encode()).hexdigest())
        value = field(kind, encoded(binding))
        invocation = dict(invocation_id=prefix+'receipt_invocation:'+kind,
            work_instance_id=prefix+'receipt_instance:'+kind, inputs=[copy.deepcopy(value)])
        result = dict(result_id=prefix+'receipt_result:'+kind,
            invocation_id=invocation['invocation_id'], output=[copy.deepcopy(value)])
        rows.append(dict(work_id=kind, invocation=invocation, result=result, consumed_fields=[]))
        note_inputs.append(copy.deepcopy(value))
        note_edges.append(dict(reason_code='used:actual_output_field',
            source_artifact_id=result['result_id'], output_field='/'+kind,
            downstream_artifact_id=prefix+'note_instance', trace_refs=[invocation['invocation_id']]))
    rows.append(dict(work_id='note', invocation=dict(invocation_id=prefix+'note_invocation',
        work_instance_id=prefix+'note_instance', inputs=note_inputs),
        result=dict(result_id=prefix+'note_result', invocation_id=prefix+'note_invocation',
            output=[field('content', 'Synthetic structural replay fixture; no native execution.')]),
        consumed_fields=note_edges))
    synthetic = dict(schema='radik.stage08.synthetic_complete_replay_fixture.v01',
        classification='SYNTHETIC_UPSTREAM_PRODUCER_RECORDS', fixture_only=True,
        stage08_actual=False, native_execution=False, currentness_or_permission_created=False,
        source_composition_sha256=composition_ref['sha256'],
        producer_records=producers, producer_invocations=producer_invocations, results=rows)
    synthetic_ref, synthetic_seal = sealed('synthetic_complete_records', synthetic)
    complete = replay.replay(project, [synthetic_ref], seal_ref=synthetic_seal, require_complete=True)
    replay.require(complete['status'] == 'PASS_RAW_BYTE_SEAL_AND_CAPTURED_LINK_SCOPE'
        and complete['causal_edges_checked'] == complete['upstream_value_edges_checked'] == 4
        and complete['semantic_actual_acceptance'] is False and complete['executed_Work'] == 0,
        'fixture_replay_synthetic_complete_scope')
    mismatch_reasons = dict(document='stage08_replay_document_input', peer='stage08_replay_peer_input',
        pure='stage08_replay_pure_input', retained_child='stage08_replay_retained_input')
    for kind in kinds:
        changed = copy.deepcopy(synthetic)
        producer = changed['producer_records'][kind]
        if kind == 'document':
            producer['content'] += ' Deliberate synthetic mismatch.'
        elif kind == 'peer':
            peer_value = json.loads(producer['output'][0]['value'])
            peer_value['synthetic_mismatch'] = True
            producer['output'][0]['value'] = encoded(peer_value)
        else:
            producer['output'][0]['value'] += ':synthetic_mismatch'
        label = 'synthetic_'+kind+'_producer_mismatch'
        changed_ref, changed_seal = sealed(label, changed)
        refused(label, mismatch_reasons[kind], lambda: replay.replay(project,
            [changed_ref], seal_ref=changed_seal, require_complete=True))

        missing = copy.deepcopy(synthetic)
        del missing['producer_records'][kind]
        label = 'synthetic_'+kind+'_producer_missing'
        missing_ref, missing_seal = sealed(label, missing)
        refused(label, 'stage08_replay_document_input' if kind == 'document' else 'stage08_replay_upstream_result',
            lambda: replay.replay(project, [missing_ref], seal_ref=missing_seal, require_complete=True))

        missing_edge = copy.deepcopy(synthetic)
        note = next(row for row in missing_edge['results'] if row['work_id'] == 'note')
        note['consumed_fields'] = [edge for edge in note['consumed_fields'] if edge['output_field'] != '/'+kind]
        label = 'synthetic_'+kind+'_edge_missing'
        edge_ref, edge_seal = sealed(label, missing_edge)
        refused(label, 'stage08_replay_connected_edges_required',
            lambda: replay.replay(project, [edge_ref], seal_ref=edge_seal, require_complete=True))

    changed = copy.deepcopy(synthetic)
    changed['producer_invocations'][0]['inputs'][0]['value'] += 1
    encoded_ref, encoded_seal = sealed('synthetic_pure_encoded_input_mismatch', changed)
    refused('synthetic_pure_encoded_input_mismatch', 'stage08_replay_pure_input',
        lambda: replay.replay(project, [encoded_ref], seal_ref=encoded_seal, require_complete=True))
    result = dict(schema='radik.stage08.isolated_offline_replay_result.v01', status='PASS',
        source_composition_ref=composition_ref, source_composition_copied_exactly=True,
        fixture_only=True, stage08_actual=False, synthetic_upstreams_not_promoted=True,
        scope='SEALED_RECORDS_AND_PRESENT_NATIVE_CAUSAL_EDGES', require_complete=False,
        positive=positive, synthetic_complete_branch=dict(classification='SYNTHETIC_UPSTREAM_PRODUCER_RECORDS',
            records_ref=synthetic_ref, require_complete=True, positive=complete,
            scope='STRUCTURAL_PARSER_BRANCH_ONLY', native_execution=False, stage08_actual=False),
        controls=controls, Work_calls=0, E_calls=0, model_calls=0,
        provider_calls=0, AUTH_calls=0, SAVE_calls=0, wall_ns=time.monotonic_ns()-started)
    return put(project/'result.json', result), result
