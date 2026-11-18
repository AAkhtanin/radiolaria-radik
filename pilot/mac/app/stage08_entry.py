"""Admitted Stage08 ordinary-console operation on the preserved live journals."""
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import re
import sys
import time
import types

from config import stage08_profile as profile

TIMING_PATH = profile.PASSAGE + '/supervisor_timing.py'
TIMING_SHA256 = 'ea0755f5d91a22fed0cb6731f889b0a609e74fa25d7c37cecc9538eb8dfe4730'


def timing_module(project, limits):
    raw = profile.read(project, TIMING_PATH)
    profile.require(profile.digest(raw) == TIMING_SHA256, 'stage08_clock_source_changed')
    module = types.ModuleType('stage08_accepted_clock')
    module.__file__ = str(Path(project) / TIMING_PATH)
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    # A private adapter instance; the historical source and imported old profiles
    # remain unchanged. All selected limits are included in source admission.
    module.LIMITS = dict(module.LIMITS, **limits)
    return module


def make_owner_auth(project, context, emit):
    """Use one AUTH object/controller for entry, catalog and every model role."""
    from app.plan_auth import PlanAuth
    if context.owner_admission.get('session_mode') == 'INTERACTIVE':
        return PlanAuth(project, allow_refresh=False), None
    from config.stage08_refresh import RefreshController
    controller = RefreshController.for_owner(context, emit=emit)
    return PlanAuth(project, allow_refresh=True, refresh_controller=controller), controller


def run(context):
    """Own candidate historical members; every consumer still checks current state."""
    profile.require(context is profile.current(context.project), 'stage08_entry_context')
    from app.normal_session import _historical_member_scope
    # This lifetime retains only detached historical candidates. It grants no
    # readonly interval or current authority: each phase joins its own bytes,
    # and mutations finish the preimage before checking a fresh postimage.
    with _historical_member_scope(context.project):
        return _run(context)


def _run(context):
    profile.require(context is profile.current(context.project), 'stage08_entry_context')
    project = context.project
    selected = profile.selected(project)
    manifest = selected['manifest']
    from config.native_profile_loader import install
    install(project)
    timing = timing_module(project, context.owner_admission['limits'])
    timing.validate_operation_clock(started_ns=context.started_ns, deadline_ns=context.deadline_ns,
        started_utc=context.started_utc)
    writer = timing.EventWriter(started_ns=context.started_ns, deadline_ns=context.deadline_ns,
        run_binding=context.run_binding)
    from app.evidence import persist
    from app.native_authority import plain
    from app.ordinary_entry import _reference
    folder = project / context.evidence_directory
    profile.require(not folder.exists(), 'stage08_entry_evidence_exists')
    folder.mkdir(parents=True, mode=0o700)
    refs = []
    def export(label, value):
        ref = _reference(project, persist(folder, label, plain(value)))
        refs.append(ref)
        writer.emit('REPORT_READBACK_ACK', 'PERSISTENCE', useful=False, readback_ref=ref,
            milestone=label)
        return ref
    e_state = dict(active=None, count=0)
    def emit(value, payload=None):
        if type(value) is str:
            return export(value, payload)
        profile.require(type(value) is dict, 'stage08_event_shape')
        kind, phase = value.get('kind'), value.get('phase', 'PERSISTENCE')
        if kind in timing.KINDS:
            data = {k: v for k, v in value.items() if k not in ('kind', 'phase')}
            if 'readback_ref' in data:data['readback_ref'] = _reference(project, data['readback_ref'])
            return writer.emit(kind, phase if phase in timing.PHASES else 'PERSISTENCE', **data)
        stage = value.get('stage')
        if stage == 'DYNAMIC_NATIVE_E_START':
            profile.require(context.owner_admission.get('max_E') != 0, 'preview_E_not_admitted')
            profile.require(e_state['count'] == 0 and e_state['active'] is None, 'stage08_single_E_budget')
            e_state.update(active=value['e_call_id'], count=1)
            return writer.emit('E_ENTER', 'E', e_call_id=e_state['active'],
                readback_ref=_reference(project, value['capture_ref']))
        if stage == 'DYNAMIC_NATIVE_E_RETURN':
            profile.require(e_state['active'] == value['e_call_id'], 'stage08_E_return_binding')
            writer.emit('E_EXIT', 'E', e_call_id=e_state['active'],
                readback_ref=_reference(project, value['native_return_ref']))
            e_state['active'] = None
            return
        return writer.emit('STATUS', 'E' if e_state['active'] else 'NATIVE',
            stage=stage or 'APPLICATION_EVENT', semantic_progress=False)
    operation_ref = None
    client = None
    primary = None
    open_span = None
    def close_span():
        nonlocal open_span
        if open_span:
            phase, name, native = open_span
            open_span = None
            writer.emit('PHASE_EXIT', phase, span_id=name, native=native)
    try:
        writer.emit('PHASE_ENTER', 'BOOTSTRAP', span_id='stage08_bootstrap', native=False)
        open_span = ('BOOTSTRAP', 'stage08_bootstrap', False)
        from review.transport.direct_plan_gate import source_identity, console_transition, dependency_review
        dependency = dependency_review(project)
        console_transition(project)
        pins = source_identity(project, scope='console')
        from app.task_budget import read_state
        before = read_state(project)
        profile.require(before['counted'] == context.owner_admission['baseline_console_count']
            and before['active_attempt_id'] is None and not before['unacknowledged_unknown_attempt_ids'],
            'stage08_owner_start_ledger_changed')
        # Import the complete new application route before reaching AUTH. Native
        # execution remains in session commands, never in module initializers.
        from app.stage08_session import run as session_run
        from app import stage08_peer
        from app.ordinary_entry import _sources
        def observe_sources(stage):
            wall, cpu, thread = time.monotonic_ns(), time.process_time_ns(), time.thread_time_ns()
            _sources(project, selected, export, observation_stage=stage)
            writer.emit('STATUS', 'PERSISTENCE', stage='ORDINARY_SOURCE_OBSERVATION_COST',
                observation_stage=stage, wall_ns=time.monotonic_ns()-wall,
                child_process_cpu_ns=time.process_time_ns()-cpu,
                child_main_thread_cpu_ns=time.thread_time_ns()-thread,
                report_size_bytes=refs[-1]['size_bytes'], report_ref=dict(refs[-1]),
                scope='INCLUSIVE_CHILD_CHECK_BUILD_WRITE_FSYNC_READBACK_NOT_PARENT_COST',
                semantic_progress=False)
        observe_sources('ENTRY')
        from app.native_report_observer import preflight_report_writer
        report_probe = folder / 'native_report_writer_preflight'
        report_probe.mkdir(mode=0o700)
        export('stage08_native_report_writer_preflight', preflight_report_writer(project, manifest, report_probe))
        export('stage08_source_boundary', dict(source_pins=pins, current_state=before, dependency=dependency,
            source_root=str(Path(__file__).resolve().parents[1]), state_root=str(project),
            selected_profile_ref=selected['profile_ref'], production_activation_changed=False))
        if context.mode == 'SOURCE':
            close_span()
            final = export('stage08_source_route_boundary', dict(status='PASS_SOURCE_ROUTE_TO_AUTH_BOUNDARY',
                stop_boundary='BEFORE_PLAN_AUTH_CONSTRUCTOR', source_refs=list(refs),
                actual_AUTH_model_Work_E_SAVE_calls=0, operation_created=False,
                quota_or_ledger_changed=False, owner_actual=False))
            writer.emit('FINAL', 'FINALIZATION', success=True, readback_ref=final)
            return 0
        regular = context.owner_admission.get('session_mode') == 'INTERACTIVE'
        if not regular:
            profile.require_eligible(project)
            export('stage08_acknowledged_unknown', dict(receipt_ref=context.ack_receipt_ref,
                receipt=profile.reference(project, context.ack_receipt_ref), remote_outcome='UNKNOWN',
                retry_of_prior_attempt=False, history_restores_authority=False))
        auth, refresh_controller = make_owner_auth(project, context, emit)
        grant = auth.access_for_plan()
        export('stage08_existing_grant', grant.public_receipt())
        from app.runtime import make_client
        client = make_client(auth, scope='console')
        # A public, exact operation/source binding for pre-reservation catalog
        # diagnostics. This declares an observation route, never permission.
        export('stage08_transport_observation_scope', dict(
            schema='radik.stage08.operation_transport_scope.v01',
            owner_operation_id=context.owner_admission['owner_operation_id'],
            run_id=context.owner_admission['run_id'], source_identity_sha256=profile.digest(pins),
            observation_directory=client.observation_directory,
            observation_route_only=True, authority_restored=False))
        client.owner_event_sink = emit
        client._ordinary_profile_manifest = manifest
        client._ordinary_operation_deadline_utc = (None if context.deadline_ns is None else
            context.started_utc + context.owner_admission['limits']['operation_seconds'])
        from app import normal_session
        operation_ref = normal_session.open_operation(project, owner_lock_fd=context.lock_fd,
            owner_operation_id=context.owner_admission['owner_operation_id'],
            run_id=context.owner_admission['run_id'],
            source_review_ref=manifest['source_review_ref'], source_admission_ref=manifest['source_admission_ref'],
            source_identity_sha256=profile.digest(pins), auth_source_identity_sha256=manifest['auth_source_identity_sha256'],
            profile_ref=selected['profile_ref'], opened_at=context.started_utc)
        client.budget.set_console_operation(context.owner_admission['owner_operation_id'],
            context.owner_admission['run_id'])
        client.budget.set_normal_operation(operation_ref)
        operation = normal_session.validate_operation(project, operation_ref)
        close_span()
        session_phase = 'SETUP' if regular else 'NATIVE'
        writer.emit('PHASE_ENTER', session_phase, span_id='stage08_session', native=not regular)
        open_span = (session_phase, 'stage08_session', not regular)
        result = session_run(project=project, client=client, operation=operation,
            scope=context.owner_admission, emit=emit)
        # No nonzero task/session return may become a successful normal close.
        if type(result) is int and result != 0:
            failure = getattr(client, '_runtime_primary_error', None)
            if isinstance(failure, BaseException):
                raise failure
            raise ValueError('stage08_session_returned_nonzero')
        profile.require(type(result) is int and result == 0, 'stage08_session_result_contract')
        profile.require(e_state['active'] is None and (regular or e_state['count'] == 1),
            'stage08_required_E_missing')
        observe_sources('AFTER_STAGE08_SESSION')
        close_span()
        closed = normal_session.close_operation(project, owner_lock_fd=context.lock_fd,
            operation_ref=operation_ref, failed=False)
        operation_ref = None
        final = export('stage08_entry_result', dict(status=('STAGE08_ORDINARY_SESSION_CLOSED'
                if regular else 'STAGE08_OWNER_SESSION_RETURNED'), input_mode='INTERACTIVE' if regular else 'EXAM_INPUT',
            result=result, closed_operation_ref=closed, source_refs=list(refs),
            refresh_status=None if regular else refresh_controller.public_status(),
            budget_after=client.budget.scope_status(), owner_actual_acceptance='PENDING_INDEPENDENT_REVIEW'))
        writer.emit('FINAL', 'FINALIZATION', success=True, readback_ref=final)
        return 0
    except BaseException as error:
        primary = error
        first_failure_ns = getattr(error, 'stage08_first_failure_ns', time.monotonic_ns())
        code = getattr(error, 'code', None)
        if type(code) is not str:
            code = error.args[0] if error.args and type(error.args[0]) is str else 'stage08_entry_failure'
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', code):code = 'stage08_entry_failure'
        failure = dict(phase='STAGE08_ENTRY', error_class=type(error).__name__, code=code)
        # Durable first failure precedes parent cleanup; no retry or grant repair.
        try:
            export('stage08_primary_failure', failure)
        except BaseException as persistence_error:
            failure['primary_persistence_error_class']=type(persistence_error).__name__
        try:
            writer.emit('PRIMARY_FAILURE', 'FINALIZATION', failure={k:failure[k]for k in ('phase','error_class','code')},
                first_failure_ns=first_failure_ns, primary_persistence_failed='primary_persistence_error_class'in failure)
        except BaseException:
            pass
        raise
    finally:
        try:close_span()
        except BaseException:
            if primary is None:raise
        if operation_ref is not None:
            try:
                from app.normal_session import close_operation
                close = close_operation(project, owner_lock_fd=context.lock_fd,
                    operation_ref=operation_ref, failed=True)
                export('stage08_failed_operation_closed', dict(reference=close))
            except BaseException as closing:
                if primary is None:raise
                try:export('stage08_secondary_close_failure', dict(error_class=type(closing).__name__))
                except BaseException:pass
        if primary is not None:
            try:writer.emit('FINAL', 'FINALIZATION', success=False)
            except BaseException:pass


def spawn_producer(read_fd, write_fd, folder, *, context=None):
    """Start one exact source-admitted native peer in this owned process group."""
    import subprocess
    context = profile.current() if context is None else context
    profile.require(context is profile.current(), 'stage08_peer_current_context')
    profile.require(context is not None and context.mode == 'OWNER', 'stage08_peer_owner_context_required')
    inventory = context.selected['manifest']['source_inventory_ref']
    profile.reference(context.project, inventory)
    child_folder = Path(folder).resolve(strict=True)
    allowed = context.project / context.owner_admission['peer_directory'] / 'producer'
    profile.require(child_folder == allowed and all(type(fd) is int and fd >= 0 for fd in (read_fd, write_fd)),
        'stage08_peer_child_scope')
    script = profile.CANDIDATE + '/review/stage08_full_minimal_stand_passage/v01/peer_bootstrap.py'
    profile.require(profile.digest(profile.read(context.project, script)) == context.selected['manifest']['pins'].get(script),
        'stage08_peer_bootstrap_changed')
    command = [str(context.project/'.venv-plan/bin/python'), '-I', '-S', '-B', str(context.project/script),
        '--manifest', context.selected['profile_ref']['path'], '--manifest-sha256',context.selected['profile_ref']['sha256'],
        '--folder',str(child_folder),'--read-fd',str(read_fd),'--write-fd',str(write_fd),
        '--parent-pid',str(os.getpid())]
    if context.owner_admission.get('session_mode') == 'INTERACTIVE':
        command += ['--regular-admission', context.admission_ref['path'],
            '--regular-admission-sha256', context.admission_ref['sha256']]
    return subprocess.Popen(command,cwd=context.project,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        pass_fds=(read_fd,write_fd),env={'PATH':'/usr/bin:/bin','HOME':str(Path.home()),'PYTHONDONTWRITEBYTECODE':'1'})
