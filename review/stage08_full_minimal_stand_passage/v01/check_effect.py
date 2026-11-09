"""Admitted isolated native effect/composition seam; upstreams are fixtures.

This file is not an application entry or a Stage08 owner actual. A reviewed
external source gate must pin it and its imports before calling run(project).
There are no provider, AUTH, full E or production SAVE calls.
"""
from dataclasses import replace
import json
import os
from pathlib import Path
import time


def run(project):
    from app import native_authority as authority
    from app import stage08_composition as composition
    from app import stage08_effect as effect
    from app.external_drs_work import source_context
    from app.native_document import descriptors, normalize_sources
    from app.save_quota import SingleSaveQuota

    started = time.monotonic_ns()
    project = Path(project)
    permitted = Path('/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated')
    authority.require(project.is_absolute() and project.parent == permitted
        and project.name.startswith('EFFECT_') and not project.exists() and not project.is_symlink(),
        'fixture_fresh_isolated_effect_project')
    project.mkdir(mode=0o700, parents=True)
    sequence, evidence, controls = 0, [], []
    def put(path, value):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        raw = authority.canonical(value)
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        authority.require(path.read_bytes() == raw, 'fixture_evidence_readback')
        return dict(path=str(path), sha256=authority.digest(raw), size_bytes=len(raw))
    def sink(label, value):
        nonlocal sequence
        sequence += 1
        reference = put(project / 'evidence' / ('%04d_%s.json' % (sequence, label)), value)
        evidence.append(reference)
        return reference
    synthetic_values = dict(document='Isolated fixture comparison. No owner result is asserted.\n',
        peer=dict(state='COST_CLARIFIED', currency='USD', base_price=100, support_calls=2,
            support_cost=30, total_price=130, source_revision=2),
        pure=dict(encoded=118, label='SHELF-07-BIN-06'), retained_child=dict(fixture_only=True, value='unchanged'))
    bindings = {kind: dict(kind=kind, result_id='fixture:upstream:' + kind,
        sha256=authority.digest(value), value=value) for kind, value in synthetic_values.items()}
    stable = dict(fixture_upstream_receipts_sha256=authority.digest(bindings), synthetic=True)
    root_id, task_id = 'root:radik:stage08:effect_fixture', 'task:stage08:effect_fixture'
    composed = composition.compose(task_id=task_id, root_id=root_id,
        source_context=source_context(task_id, int(time.time())), bindings=bindings,
        current_reader=lambda: dict(stable), evidence_sink=sink)
    output = composed.validate()
    authority.require(output['content'] and len(composed.host.work_attempts) == 5,
        'fixture_actual_composition_required')
    counter = 0
    def make_case(label):
        nonlocal counter
        counter += 1
        case = project / label
        case.mkdir(mode=0o700)
        (case / 'workspace/isolated_effect/output').mkdir(mode=0o700, parents=True)
        (case / 'state').mkdir(mode=0o700)
        (case / 'sources').mkdir(mode=0o700)
        for name in ('a', 'b'):
            (case / 'sources' / (name + '.txt')).write_bytes(('Isolated document ' + name + '.\n').encode())
        def source_reader():
            return [dict(source_ref='source:fixture:' + name, revision=1,
                sha256=authority.digest((case / 'sources' / (name + '.txt')).read_bytes()),
                text=(case / 'sources' / (name + '.txt')).read_text()) for name in ('a', 'b')]
        operation = 'fixture_%012x' % counter
        scope = dict(schema=effect.SCOPE_SCHEMA, mode='ISOLATED_EFFECT_SEAM', operation_id=operation,
            root_id=root_id, output_directory='workspace/isolated_effect/output',
            target='accepted_live_%012x.txt' % counter, quota_directory='state/isolated_effect_quota',
            material_type='text/plain; charset=utf-8', max_bytes=262144,
            adapter_id='mock_adapter:radik_owned_output', validity_seconds=120,
            maximum_dispatch_attempts=1, overwrite=False, automatic_retry=False)
        scope_ref = put(case / 'scope.json', scope)
        scope_ref['path'] = 'scope.json'
        now = int(time.time())
        material = dict(schema=effect.MATERIAL_SCHEMA, operation_id=operation, task_id=task_id,
            revision=2, content=output['content'], input_bindings=output['input_bindings'],
            sources=descriptors(normalize_sources(source_reader())), work_result_id=output['work_result_id'],
            fixture_upstream_receipts=True)
        candidate_id = 'radik:stage08:final:' + authority.digest(material)
        review = authority.root_review(candidate_id, material,
            dict(actual_composition=composed.validate() == output, isolated_fixture_only=True), now,
            transaction_id='transaction:stage08:effect_fixture:' + operation,
            owning_root_id=root_id, task_id=task_id)
        result_id = 'radik:stage08:accepted:' + authority.digest(dict(material_sha256=authority.digest(material),
            root_decision_id=review[2].decision_id))
        accepted = effect.AcceptedFinal(operation, task_id, 2, root_id,
            'transaction:stage08:effect_fixture:' + operation, result_id, output['content'], material,
            review, now, composed.valid_to)
        state = dict(current=accepted, consent=scope_ref['sha256'], withdraw_at_pending=False)
        def validator(value):
            authority.require(composed.validate() == output, 'fixture_composition_changed')
            return value
        def observed(label, value):
            reference = sink(label, dict(case=label, fixture_case=str(case), observation=value))
            if state['withdraw_at_pending'] and label == 'stage08_save_pending':
                state['consent'] = None
            return reference
        arguments = dict(project=case, scope_ref=scope_ref, explicit_consent=scope_ref['sha256'],
            operation_started_utc=now, operation_deadline_utc=now+120,
            current_result_reader=lambda: state['current'], validate_current_result=validator,
            source_reader=source_reader, current_consent_reader=lambda: state['consent'],
            evidence_sink=observed, isolated=True)
        return case, state, arguments
    def refused(label, expected, call):
        try:
            call()
        except ValueError as error:
            authority.require(error.args == (expected,), 'fixture_refusal_reason:' + label)
        else:
            raise ValueError('fixture_missing_refusal:' + label)
        controls.append(dict(case=label, disposition='REFUSED', code=expected))

    case, state, arguments = make_case('missing_root')
    state['current'] = replace(state['current'], root_review=())
    refused('missing_root', 'stage08_save_current_root_required', lambda: effect.Stage08Effect(**arguments))

    case, state, arguments = make_case('foreign_root')
    final = state['current']
    foreign = authority.root_review('radik:stage08:final:' + authority.digest(final.material), final.material,
        dict(fixture=True), int(time.time()), transaction_id=final.transaction_id,
        owning_root_id='root:radik:stage08:foreign_fixture', task_id=final.task_id)
    state['current'] = replace(final, root_review=foreign)
    refused('foreign_root', 'stage08_save_current_root_required', lambda: effect.Stage08Effect(**arguments))

    case, state, arguments = make_case('absent_consent')
    arguments['explicit_consent'] = None
    refused('absent_consent', 'stage08_save_explicit_consent_required', lambda: effect.Stage08Effect(**arguments))

    case, state, arguments = make_case('operation_expired')
    arguments['operation_started_utc'] = int(time.time())-120
    arguments['operation_deadline_utc'] = int(time.time())-1
    refused('operation_expired', 'stage08_save_operation_validity', lambda: effect.Stage08Effect(**arguments))

    case, state, arguments = make_case('result_expired')
    state['current'] = replace(state['current'], valid_to=int(time.time())-1)
    refused('result_expired', 'stage08_save_result_expired', lambda: effect.Stage08Effect(**arguments))

    case, state, arguments = make_case('source_changed')
    instance = effect.Stage08Effect(**arguments)
    (case / 'sources/a.txt').write_bytes(b'Changed isolated source.\n')
    refused('source_changed', 'stage08_save_current_sources', instance.save)

    case, state, arguments = make_case('material_changed')
    instance = effect.Stage08Effect(**arguments)
    state['current'].material['content'] += 'changed'
    refused('material_changed', 'stage08_save_material_binding', instance.save)

    case, state, arguments = make_case('consent_withdrawn')
    instance = effect.Stage08Effect(**arguments)
    state['consent'] = None
    refused('consent_withdrawn', 'stage08_save_consent_withdrawn', instance.save)

    case, state, arguments = make_case('target_exists')
    instance = effect.Stage08Effect(**arguments)
    target = instance.output / instance.scope['target']
    target.write_bytes(b'Existing isolated fixture.\n')
    refused('target_exists', 'quota_target_exists_no_overwrite', instance.save)
    authority.require(target.read_bytes() == b'Existing isolated fixture.\n'
        and instance.quota.state() == 'GRANTED' and instance.pending is None, 'fixture_existing_target_preserved')

    case, state, arguments = make_case('one_success')
    instance = effect.Stage08Effect(**arguments)
    receipt = instance.save()
    authority.require(receipt['executor_starts'] == 1 and instance.quota.state() == 'CLOSED'
        and receipt['readback']['sha256'] == authority.digest(output['content'].encode()), 'fixture_success_receipt')
    successful_journal = instance.quota.path.read_bytes()
    refused('repeat_save', 'quota_consumed_or_unknown', instance.save)
    authority.require(instance.quota.path.read_bytes() == successful_journal
        and sum(v[0] == 'EXECUTOR_STARTED' for v in instance.pending['effect_host'].events) == 1,
        'fixture_repeat_changed_closed_state')

    case, state, arguments = make_case('withdraw_before_dispatch')
    state['withdraw_at_pending'] = True
    instance = effect.Stage08Effect(**arguments)
    refused('withdraw_before_dispatch', 'stage08_save_consent_withdrawn', instance.save)
    authority.require(instance.quota.state() == 'UNKNOWN' and not (instance.output / instance.scope['target']).exists()
        and sum(v[0] == 'EXECUTOR_STARTED' for v in instance.pending['effect_host'].events) == 0,
        'fixture_unknown_before_executor')
    unknown_journal = instance.quota.path.read_bytes()
    state['consent'] = arguments['scope_ref']['sha256']
    state['withdraw_at_pending'] = False
    refused('unknown_not_reopened', 'quota_consumed_or_unknown', instance.save)
    authority.require(instance.quota.path.read_bytes() == unknown_journal, 'fixture_unknown_history_changed')

    result = dict(schema='radik.stage08.isolated_effect_seam_result.v01', status='PASS',
        fixture_only=True, stage08_actual=False, synthetic_upstream_receipts=True,
        actual_native_composition_work_attempts=5, actual_isolated_file_effects=1,
        actual_effect_executor_starts=1, production_save_calls=0,
        model_calls=0, provider_calls=0, AUTH_calls=0, full_E_calls=0,
        controls=controls, evidence_refs=evidence, wall_ns=time.monotonic_ns()-started)
    return put(project / 'result.json', result), result
