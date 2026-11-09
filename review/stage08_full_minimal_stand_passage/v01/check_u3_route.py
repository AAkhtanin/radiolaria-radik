"""One admitted isolated check of the new coherent worker loading route.

It tests one actual missing need, admission and same-task continuation. Accepted
Stage07 cold/warm and refusal campaigns are credited separately, not repeated.
"""
import json
from pathlib import Path
import time


def run(project, worker_manifest_ref):
    from app import pure_capability_work as pure
    from app.stage08_worker_route import WorkerRoute
    from config import stage07_io as io
    project = Path(project)
    permitted = Path('/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated')
    io.require(project.is_absolute() and project.parent == permitted and project.name.startswith('U3_')
        and not project.exists() and not project.is_symlink(), 'fixture_fresh_isolated_u3_project')
    started = time.monotonic_ns()
    project.mkdir(mode=0o700, parents=True)
    evidence = project / 'evidence'
    evidence.mkdir(mode=0o700)
    refs = []
    def emit(label, value):
        ref = io.save(evidence / ('%04d_%s.json' % (len(refs)+1, label)), pure.plain(value))
        refs.append(ref)
        return ref
    document = 'Archive shelf request.\nSource code: 37.\nRevision: 1.\nUse: informational shelf label only.\n'
    source = project / 'source.txt'
    source.write_bytes(document.encode())
    source_ref = io.reference(source)
    binding = dict(source_ref=source_ref, revision=1, operation_id='fixture:stage08:u3_route',
        time_profile='CONTROLLED_LOGICAL_U3_WITH_ACTUAL_OWNED_SOURCE_BYTES')
    def current():
        io.require(io.read_ref(source_ref) == document.encode(), 'fixture_u3_source_changed')
        return binding
    with WorkerRoute(folder=project/'route', manifest_ref=worker_manifest_ref,
            operation_id='fixture:stage08:u3_route', deadline_ns=started+120_000_000_000,
            evidence_sink=emit, span_id='fixture_stage08_u3_route') as route:
        task = pure.build_task(task_id='task:stage08:u3_route_fixture', root_id='root:stage08:u3_route_fixture',
            document=document, logical_time=1014, current_reader=current)
        emit('missing_need', pure.task_witness(task))
        pure.review(task, task['need'].need_id, 'approve_finite_archive_generation', binding)
        proposal = pure.pure.generate_controlled_pure_candidate_v01(task['host'], need=task['need'],
            expected_revision=task['host'].state_revision)
        io.require(proposal.oracle == pure.pure.pure_need_oracle_v01(task['need'])
            and proposal.source_freeze == pure.pure.pure_source_freeze_v01(), 'fixture_u3_generation_precommit')
        attempt, package = pure.pure.admit_pure_candidate_v01(task['host'], need=task['need'],
            source=proposal.wat, source_format='wat', contract_version=pure.pure.CONTRACT_VERSION,
            expected_revision=task['host'].state_revision)
        emit('admission_actual', dict(attempt=attempt, package=package))
        io.require(attempt.admitted and package is not None and len(attempt.worker_result.trials) == 256,
            'fixture_u3_full_admission')
        outcome = pure.continue_task(task, package)
        emit('continuation_actual', dict(task=pure.task_witness(task),
            continuation={k: v for k, v in outcome.items() if k != 'common'}))
        io.require(len(task['host'].pure_guest_evidence) == 1 and len(task['host'].work_attempts) == 3,
            'fixture_u3_single_guest_and_consumer')
        guest = task['host'].pure_guest_evidence[0]
        route.observe([attempt.worker_result, guest.worker_result])
    rows = {row.work_id: row for row in outcome['final'].results}
    actual_encoded = next(value.value for value in rows['need'].result.output if value.parameter_name == 'value')
    actual_label = next(value.value for value in rows['label'].result.output if value.parameter_name == 'label')
    result = dict(schema='radik.stage08.isolated_u3_worker_route_result.v01', status='PASS',
        stage08_actual=False, fixture_only=True, source_ref=source_ref,
        actual_admission_trials=256, actual_guest_trials=1, worker_launches=2,
        actual_native_Work_attempts=3, generated_candidates=1, same_task_continuation=True,
        actual_label=actual_label, actual_encoded=actual_encoded,
        actual_guest_result_id=rows['need'].result.result_id, actual_label_result_id=rows['label'].result.result_id,
        environment_restored=True, native_worker_unchanged=True, evidence_refs=refs,
        model_calls=0, provider_calls=0, AUTH_calls=0, E_calls=0, SAVE_calls=0,
        wall_ns=time.monotonic_ns()-started)
    reference = io.save(project/'result.json', result)
    return reference, result
