"""Focused fresh peer-to-composition seam under a separate isolated grant.

The checked executor supplies a separately admitted producer spawner. This
fixture never creates an OWNER context, model grant, AUTH or SAVE consent.
"""
import json
import os
from pathlib import Path
import time


def run(project, spawn_producer):
    from app import native_authority as authority
    from app import stage08_composition as composition
    from app.stage08_peer import Stage08PeerSession
    from app.external_drs_work import source_context

    started = time.monotonic_ns()
    project = Path(project)
    permitted = Path('/Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/isolated')
    authority.require(project.is_absolute() and project.parent == permitted
        and project.name.startswith('PEER_') and not project.exists() and not project.is_symlink(),
        'fixture_fresh_isolated_peer_project')
    project.mkdir(mode=0o700, parents=True)
    evidence, sequence = [], 0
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
        ref = put(project / 'evidence' / ('%04d_%s.json' % (sequence, label)), value)
        evidence.append(ref)
        return ref
    def failure_record(path, value, original_error):
        try:
            put(path, value)
        except BaseException as persistence_error:
            # Evidence persistence must not replace the first execution or
            # cleanup exception. The outer runner still owns raw stdout.
            diagnostic = dict(kind='FIXTURE_FAILURE_PERSISTENCE_FAILED', file=path.name,
                error_class=type(persistence_error).__name__,
                original_error_class=type(original_error).__name__, original_failure_preserved=True)
            try:
                original_error.add_note('Secondary fixture persistence failure: ' + path.name
                    + ' (' + type(persistence_error).__name__ + ')')
            except BaseException:
                pass
            try:
                print(json.dumps(diagnostic, sort_keys=True), flush=True)
            except BaseException:
                pass
    revisions = [dict(revision=revision, document='Service Rowan support terms.\nRevision: %d.\n'
        'Support call price: %d USD.\nApplies to informational cost clarification only.\n' % (revision, price))
        for revision, price in ((1, 10), (2, 20))]
    scenario = dict(producer_input=dict(revisions=revisions), recipient_input=dict(base_price=100, support_calls=2))
    session = Stage08PeerSession(folder=project/'peer', scenario=scenario,
        owner_operation_id='fixture:stage08:peer', owner_task_id='task:stage08:peer_fixture',
        owner_input_binding=dict(result_id='fixture:document:result', sha256=authority.digest(b'fixture document')),
        deadline_ns=started + 90_000_000_000, spawn_producer=spawn_producer, evidence_sink=sink)
    success, primary, failure_ns = False, None, None
    try:
        session.start()
        peer = session.consume()
        checked = session.current()
        values = dict(document='Isolated peer seam fixture. No owner document execution is asserted.\n',
            peer=json.loads(peer.output_text), pure=dict(encoded=118, label='SHELF-07-BIN-06'),
            retained_child=dict(fixture_only=True, retained='unchanged'))
        bindings = {kind: dict(kind=kind, result_id=peer.result_id if kind == 'peer' else 'fixture:upstream:' + kind,
            sha256=authority.digest(value), value=value) for kind, value in values.items()}
        def current():
            authority.require(session.material is peer and session.current() == checked,
                'fixture_peer_current_binding')
            return dict(peer_current=checked, peer_native_result_sha256=peer.result_sha256,
                synthetic_other_inputs=True, bindings_sha256=authority.digest(bindings))
        composed = composition.compose(task_id='task:stage08:peer_composition_fixture',
            root_id='root:stage08:peer_composition_fixture',
            source_context=source_context('task:stage08:peer_composition_fixture', int(time.time())),
            bindings=bindings, current_reader=current, evidence_sink=sink)
        output = composed.validate()
        authority.require(output['input_bindings']['peer']['result_id'] == peer.result_id
            and output['input_bindings']['peer']['sha256'] == authority.digest(json.loads(peer.output_text)),
            'fixture_peer_actual_native_composition_edge')
        accepted_bytes = authority.canonical(peer.accepted)
        refusal = session.revoke()
        authority.require(refusal['reason'] == 'status_not_active'
            and authority.canonical(peer.accepted) == accepted_bytes, 'fixture_peer_revocation_history')
        try:
            composed.validate()
        except ValueError as error:
            authority.require(error.args == ('status_not_active',), 'fixture_peer_revoked_composition_reason')
        else:
            raise ValueError('fixture_peer_revoked_composition_accepted')
        authority.require(len(composed.host.work_attempts) == 5, 'fixture_peer_revocation_reexecuted_work')
        success = True
    except BaseException as error:
        primary, failure_ns = error, time.monotonic_ns()
        failure_record(project/'primary_failure.json', dict(schema='radik.stage08.fixture_failure.v01',
            error_class=type(error).__name__, code=error.args[0]
                if isinstance(error, ValueError) and error.args and type(error.args[0]) is str
                else 'fixture_peer_execution_failed', observed_ns=failure_ns,
            recorded_before_cleanup=True, evidence_refs=evidence), primary)
    finally:
        cleanup_started = failure_ns if failure_ns is not None else time.monotonic_ns()
        try:
            completion = session.close(graceful=success, cleanup_deadline_ns=cleanup_started+30_000_000_000)
        except BaseException as cleanup_error:
            failure_record(project/'cleanup_failure.json', dict(error_class=type(cleanup_error).__name__,
                code=cleanup_error.args[0] if isinstance(cleanup_error, ValueError) and cleanup_error.args
                    and type(cleanup_error.args[0]) is str else 'fixture_peer_cleanup_failed',
                primary_failure_preserved=primary is not None, cleanup_deadline_ns=cleanup_started+30_000_000_000),
                primary if primary is not None else cleanup_error)
            if primary is None:
                raise
    if primary is not None:
        raise primary
    result = dict(schema='radik.stage08.isolated_peer_composition_result.v01', status='PASS',
        fixture_only=True, stage08_actual=False, synthetic_other_upstreams=True,
        actual_peer_native_work_attempts=5, actual_composition_work_attempts=5,
        actual_peer_result_id=peer.result_id, actual_peer_result_sha256=peer.result_sha256,
        current_check=checked, final_content_sha256=authority.digest(output['content'].encode()),
        revoked_current_use=refusal, peer_completion=completion, evidence_refs=evidence,
        model_calls=0, provider_calls=0, AUTH_calls=0, full_E_calls=0, SAVE_calls=0,
        wall_ns=time.monotonic_ns()-started)
    return put(project/'result.json', result), result
