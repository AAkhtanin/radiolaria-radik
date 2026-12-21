"""Portable reviewed implementation view and genuine pilot runtime context.

This is a new application profile, not a projection of the old owner's Stage08
admission or preserved exam. Native afterimages remain byte-exact. The context
exists only inside the real child-session capability and restores no controller.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
import os
from pathlib import Path
import threading
import time

from . import pilot_genesis as genesis, pilot_layout

NATIVE = 'review/stage08_full_minimal_stand_passage/v01/native_runtime'
STATION_NATIVE = ('hedgehog/kernel/fractal_conditional_v01.py', 'hedgehog/kernel/station_domain_v01.py',
    'hedgehog/kernel/station_runtime_v01.py')
STATION_SCOPE = 'PIPELINE_STATION_INFORMATIONAL_V01'
PRIVATE_NATIVE = 'RADIK_PRIVATE_NATIVE_99_65_V01'
INTERACTION = 'LOCAL_INTERACTIVE_PREVIEW_V01'
_KEY = object()
_RUNTIME = ContextVar('radik_pilot_runtime_context', default=None)


def logical_ref(ref):
    genesis._parts(ref['path'])
    return dict(ref, path='runtime/' + ref['path'])


def verify_native_inventory(review, rows, modules):
    """Verify the pinned distribution independently of the enabled runtime actions."""
    distribution = review.get('native_distribution')
    if distribution is None:
        genesis.require('green_file_mode' not in review, 'green_file_native_distribution_required')
        expanded = review.get('station_scope') == STATION_SCOPE
    else:
        genesis.require(distribution == PRIVATE_NATIVE, 'pilot_native_distribution_unknown')
        expanded = True
    expected = (99, 65) if expanded else (96, 62)
    genesis.require((len(rows), len(modules)) == expected and
                    (not expanded or set(STATION_NATIVE) <= set(modules)), 'pilot_native_exact_map')
    return expected


def selected(project):
    layout = pilot_layout.current(project)
    genesis.require(layout is not None and layout.mode == 'RUNTIME', 'pilot_profile_layout_required')
    genesis.build_facts(layout.build)
    review = json.loads(layout.build.review_bytes)
    genesis.require(review.get('fixture_only') is False
                    and review.get('runtime_scope') == 'RADIK_MAC_PILOT_INFORMATIONAL_V01',
                    'pilot_runtime_build_not_admitted')
    build = json.loads(layout.build.manifest_bytes)
    required = {'app/runtime.py', 'app/local_interactive_preview.py', 'app/dynamic_roles.py',
        'app/dynamic_semantics.py', 'app/dynamic_native.py', 'app/task_store.py', 'app/task_spec.py',
        'app/budget.py', 'app/plan_auth.py', 'app/openai_plan_transport.py', 'app/prepared_dispatch.py',
        'app/pilot_state.py', 'app/pilot_ledger.py', 'app/pilot_sessions.py', 'app/normal_session.py',
        'app/console_continuation.py', 'config/pilot_profile.py', 'config/pilot_layout.py',
        'config/pilot_genesis.py', 'config/application_profile_gate.py', 'config/native_profile_loader.py',
        'config/stage08_profile.py', 'config/stage08_regular.py', 'review/transport/model_scope.py',
        'review/transport/direct_plan_gate.py', 'review/transport/plan_dependencies.py',
        'review/transport/dependency_surface.py', 'config/pilot_dependencies.py',
        'config/pilot_parent.py', 'config/pilot_cli.py', 'config/pilot_diagnostics.py',
        'app/pilot_entry.py', 'app/pilot_observation.py'}
    genesis.require(required <= set(build['pins']), 'pilot_runtime_source_closure_incomplete')
    pins = {'runtime/' + name: value for name, value in build['pins'].items()}
    native = {name[len(NATIVE)+1:]: dict(path='runtime/'+name, sha256=value)
        for name, value in build['pins'].items() if name.startswith(NATIVE+'/')}
    modules = {name: value for name, value in native.items()
        if name.startswith(('hedgehog/', 'demo/')) and name.endswith('.py')}

    station = review.get('station_scope') == STATION_SCOPE
    expected = verify_native_inventory(review, native, modules)
    modes = dict(COLD=3, MEMORY_ONLY=0, NATIVE_CONTINUE=0)
    if review.get('green_file_mode')=='GREEN_FILE_WORK_V01':
        genesis.require({'app/green_file_case.py','app/green_file_work.py','app/green_file_material.py'} <= set(build['pins']),
                       'green_file_review_sources')
        modes['GREEN_FILE_WORK_V01']=3
    if review.get('bank_only_tariff')=='BANK_MERCHANT_FEE_PREVIEW_V02':
        genesis.require({'app/bank_tariff_case.py','app/bank_native_preview.py'}<=build['pins'].keys() and
            'game_role_allowance' not in review,'bank_preview_review_scope')
        modes={'BANK_MERCHANT_FEE_PREVIEW_V02':2}
    if 'green_file_revision_reuse' in review:
        genesis.require(review['green_file_revision_reuse']=='radik.green.file_revision_reuse.v02'
            and review.get('green_file_mode')=='GREEN_FILE_WORK_V01'
            and 'app/green_file_revision.py' in build['pins'], 'green_file_revision_review_sources')
    if station:
        modes['LOCAL_STATION_BALANCE_V01'] = 0
    if station and review.get('station_connected_scope') == 'CONNECTED_STATION_BALANCE_V01':
        genesis.require('app/pilot_station_queue.py' in build['pins'], 'pilot_connected_station_source_required')
        modes['CONNECTED_STATION_BALANCE_V01'] = 1
        if review.get('station_shift_mode') == 'STATION_SHIFT_INVESTIGATION_V02':
            genesis.require({'app/station_shift_case.py','app/station_shift_cells.py','app/station_shift_grant.py',
                            'app/station_shift_domain.py','app/station_shift_memory.py','app/station_shift_trace.py'} <= set(build['pins']), 'pilot_shift_sources')
            modes['STATION_SHIFT_INVESTIGATION_V02'] = 3
    if review.get('shared_account')=='green.route.comparison.1':
        genesis.require(review.get('comparison_limits')==dict(tasks=14,operations=28,external=56,D=1,T=3)
                        and review['r10_profile']=='language' and 'app/route_pair_account.py' in build['pins']
                        and not station and 'bank_only_tariff' not in review,'comparison_profile')
        modes=dict(HOME_COMPARISON_D1=1,HOME_COMPARISON_T1=3)
    review_ref = logical_ref(json.loads(layout.build.review_ref_bytes))
    manifest = dict(schema='radik.mac_pilot.application_profile.v01', profile_id='RADIK_MAC_PILOT_V01',
        pins=pins, native_files=native, native_root='runtime/'+NATIVE,
        native_file_count=expected[0], native_module_count=expected[1], source_root='runtime',
        task_state_path='workspace/owner_documents/state/dynamic_tasks.json',
        source_review_ref=review_ref, source_admission_ref=review_ref, auth_source_review_ref=review_ref,
        auth_source_identity_sha256=genesis.digest(pins),
        modes=modes,
        model_scope='console', E_allowed=False, SAVE_allowed=False)
    source = dict(review, pins=pins, transition_contract='PILOT_INFORMATIONAL_O_A_WORK_C_V01')
    from app import pilot_state
    selected_state = pilot_state.basis(project)
    return dict(pilot=True, stage08=False, profile_ref=pilot_state.profile_reference(selected_state),
        manifest=manifest, source_review=source, runtime_review=source, auth_review=source, admission=review)


def verify_sources(project):
    layout = pilot_layout.current(project)
    genesis.require(layout is not None, 'pilot_profile_layout_required')
    genesis.recheck_build(layout.build)
    return selected(project)


@dataclass(frozen=True)
class PilotContext:
    project: Path
    selected_bytes: bytes
    admission_bytes: bytes
    admission_ref_bytes: bytes
    lock_fd: int
    process_id: int
    thread_id: int
    key: object
    started_ns: int
    started_utc: int
    run_binding: str
    evidence_directory: str
    deadline_ns: None = None
    mode: str = 'PILOT'

    @property
    def selected(self):
        return json.loads(self.selected_bytes)

    @property
    def owner_admission(self):
        return json.loads(self.admission_bytes)

    @property
    def admission_ref(self):
        return json.loads(self.admission_ref_bytes)


def current(project=None):
    value = _RUNTIME.get()
    if value is None:
        return None
    genesis.require(type(value) is PilotContext and value.key is _KEY
        and (value.process_id, value.thread_id) == (os.getpid(), threading.get_ident())
        and (project is None or Path(project) == value.project), 'pilot_runtime_context_origin')
    from app import pilot_sessions
    live = pilot_sessions.current(value.project)
    genesis.require(live is not None and live[0].descriptor == value.lock_fd
        and live[0].operation_ref_bytes == value.admission_ref_bytes, 'pilot_runtime_context_not_live')
    return value


def require_eligible(project):
    context = current(project)
    genesis.require(context is not None, 'pilot_runtime_context_required')
    genesis.require(genesis.canonical(selected(project)) == context.selected_bytes,
                    'pilot_runtime_selected_source_changed')
    return context.owner_admission


@contextmanager
def entered(project, *, launch_ref):
    genesis.require(_RUNTIME.get() is None, 'pilot_runtime_context_nested')
    from app import pilot_sessions
    live = pilot_sessions.current(project)
    genesis.require(live is not None, 'pilot_runtime_live_session_required')
    session, operation = live
    profile = selected(project)
    ref = json.loads(session.operation_ref_bytes)
    launch_raw = pilot_layout.read(project,launch_ref['path'])
    genesis.require(genesis.reference(launch_ref['path'],launch_raw) == launch_ref,
                    'pilot_child_launch_bytes_changed')
    launch = json.loads(launch_raw)
    launch_fields = {'schema','operation_ref','build_id','genesis_ref','owner_lock_fd',
        'parent_pid','started_ns','started_utc','automatic_retry'}
    genesis.require(type(launch) is dict and (
        launch['schema'] == 'radik.mac_pilot.parent_launch.v01' and set(launch) == launch_fields
        or launch['schema'] == 'radik.mac_pilot.parent_launch.v02'
            and set(launch) == launch_fields | {'input_protocol'}
            and launch['input_protocol'] == 'COCKPIT_V01')
        and launch['operation_ref'] == ref
        and launch['build_id'] == operation['build_id']
        and launch['genesis_ref'] == operation['genesis_ref']
        and launch['owner_lock_fd'] == session.descriptor
        and launch['parent_pid'] == os.getppid()
        and type(launch['started_ns']) is int and 0 <= launch['started_ns'] <= time.monotonic_ns()
        and type(launch['started_utc']) is int and 0 <= launch['started_utc'] <= operation['opened_at']
        and launch['automatic_retry'] is False,
        'pilot_child_launch_binding')
    scope = dict(schema='radik.stage08.regular_admission.v04',
        interaction_profile=INTERACTION, session_mode='INTERACTIVE',
        owner_operation_id=operation['owner_operation_id'], run_id=operation['run_id'],
        profile_ref=profile['profile_ref'], input_scope_ref=operation['input_scope_ref'],
        input_consent=operation['input_scope_ref']['sha256'],
        max_model_attempts=operation['max_model_attempts'], max_E=0, max_SAVE=0,
        baseline_console_count=operation['counted'],
        workspace='workspace/stage08_'+operation['owner_operation_id'].replace('-', ''),
        limits=dict(clock_mode='ELAPSED_ONLY', operation_seconds=None, native_seconds=None,
            early_checkpoint_seconds=None, semantic_idle_seconds=None,
            model_seconds=6000, cleanup_seconds=30))
    genesis.require(operation['profile_ref'] == profile['profile_ref'], 'pilot_runtime_profile_changed')
    value = PilotContext(Path(project), genesis.canonical(profile), genesis.canonical(scope),
        session.operation_ref_bytes, session.descriptor, os.getpid(), threading.get_ident(), _KEY,
        launch['started_ns'], launch['started_utc'], genesis.digest(launch_raw),
        'review/pilot_sessions/'+operation['owner_operation_id'].replace('-','')+'/child_evidence')
    token = _RUNTIME.set(value)
    try:
        current(project)
        yield value
    finally:
        _RUNTIME.reset(token)
