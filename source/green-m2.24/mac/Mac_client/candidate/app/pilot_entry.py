"""Genuine informational child route under a fresh pilot session capability.

The UI, TaskStore, Budget, role transport, Root/Host/native Work and memory are
the accepted application consumers. No fixture context, accepted-result stub or
serialized native authority is installed here. Effect SAVE and E stay unavailable.
"""
import json
from pathlib import Path
import re
import sys
import time
import types

from config import pilot_genesis as g, pilot_layout, pilot_profile

TIMING='review/stage08_full_minimal_stand_passage/v01/supervisor_timing.py'


def timing_module(project,limits):
    layout=pilot_layout.current(project)
    raw=pilot_layout.read(project,'runtime/'+TIMING)
    module=types.ModuleType('radik_mac_pilot_timing')
    module.__file__=str(layout.code_root/TIMING)
    sys.modules[module.__name__]=module
    exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
    module.LIMITS=dict(module.LIMITS,**limits)
    module.validate_limits(module.LIMITS)
    return module


def safe_failure(error,phase):
    code=getattr(error,'code',None)
    if type(code) is not str:
        code=error.args[0] if error.args and type(error.args[0]) is str else 'pilot_child_failure'
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}',code):code='pilot_child_failure'
    return dict(phase=phase,error_class=type(error).__name__,code=code)


def _run(context,lifecycle,*,cockpit=False):
    g.require(context is pilot_profile.current(context.project),'pilot_entry_live_context')
    project=context.project;scope=context.owner_admission
    selected=pilot_profile.verify_sources(project)
    from config.native_profile_loader import install
    install(project)
    timing=timing_module(project,scope['limits'])
    timing.validate_operation_clock(started_ns=context.started_ns,deadline_ns=None,started_utc=context.started_utc)
    writer=timing.EventWriter(started_ns=context.started_ns,deadline_ns=None,run_binding=context.run_binding)
    from app.evidence import persist
    from app.native_authority import plain
    from app.ordinary_entry import _reference
    folder=project/context.evidence_directory
    g.require(not folder.exists() and not folder.is_symlink(),'pilot_child_evidence_scope_consumed')
    folder.mkdir(parents=True,mode=0o700)
    refs=[];observer=None;client=None;primary=None;phase='BOOTSTRAP'
    operation_ref=context.admission_ref

    def export(label,value):
        reference=_reference(project,persist(folder,label,plain(value)))
        refs.append(reference)
        writer.emit('REPORT_READBACK_ACK','PERSISTENCE',useful=False,readback_ref=reference,milestone=label)
        return reference

    def events(value,payload=None):
        if type(value) is str:return export(value,payload)
        g.require(type(value) is dict,'pilot_child_event_shape')
        kind=value.get('kind');event_phase=value.get('phase','PERSISTENCE')
        if kind=='PHASE_ENTER' and event_phase=='PROVIDER' and observer is not None:
            observer.observe('PRE_PROVIDER')
        if value.get('stage')=='LOCAL_GROWTH_CALLBACKS' and observer is not None:
            observer.observe('GROWTH_ENTRY')
        if value.get('stage')=='BANK_TARIFF_CALLBACKS' and observer is not None:
            observer.observe('BANK_TARIFF_ENTRY')
        if value.get('stage')=='GREEN_FILE_CALLBACKS' and observer is not None:
            observer.observe('GREEN_FILE_ENTRY')
        if value.get('stage')=='LOCAL_SHIFT_CALLBACKS' and observer is not None:
            observer.observe('SHIFT_ENTRY')
        if value.get('stage')=='LOCAL_STATION_CALLBACKS' and observer is not None:
            observer.observe('STATION_ENTRY')
        if kind in timing.KINDS:
            data={key:item for key,item in value.items() if key not in ('kind','phase')}
            if 'readback_ref' in data:data['readback_ref']=_reference(project,data['readback_ref'])
            return writer.emit(kind,event_phase if event_phase in timing.PHASES else 'PERSISTENCE',**data)
        g.require(value.get('stage') not in ('DYNAMIC_NATIVE_E_START','DYNAMIC_NATIVE_E_RETURN'),
            'pilot_E_not_admitted')
        details={}
        if value.get('stage')=='DYNAMIC_ROLE_CONSUMED':
            g.require(value.get('role')in('orchestrator','architect','critic')
                and re.fullmatch('radik-task:[0-9a-f]{32}',value.get('task_id',''))
                and re.fullmatch('radik-call:[0-9a-f]{32}',value.get('reservation_id',''))
                and re.fullmatch('[0-9a-f]{64}',value.get('product_sha256','')),'pilot_role_consumed_event')
            details={key:value[key]for key in('role','task_id','reservation_id','product_sha256')}
        return writer.emit('STATUS','NATIVE',stage=value.get('stage') or 'APPLICATION_EVENT',semantic_progress=False,**details)

    lifecycle['close_boundary_entered']=True
    try:
        writer.emit('PHASE_ENTER','BOOTSTRAP',span_id='pilot_bootstrap',native=False)
        from config.pilot_dependencies import verify_installed
        dependencies=verify_installed(project)
        from app.plan_auth import PlanAuth
        from app import normal_session
        from app.runtime import make_client,main
        from app.pilot_observation import SourceObservation
        # E0 tasks genuinely use these finite callback families. Load them
        # from admitted source before observing ENTRY, even for an idle exit.
        from app import dynamic_work, native_authority
        from hedgehog import work_execution_host_v01
        from hedgehog.kernel import diagnostic_telemetry_v01
        # Explicit browser recovery belongs to the parent before creating a
        # session. Child credentials remain fresh protected reads, never cached.
        auth=PlanAuth(project,allow_refresh=False,
            station_renewal=selected['source_review'].get('station_schedule_profile') == 'radik.exhibition.8h.v01')
        grant=auth.access_for_plan(permit_refresh=False)
        export('pilot_current_grant',grant.public_receipt())
        client=make_client(auth,scope='console')
        client.owner_event_sink=events
        export('pilot_transport_scope',dict(schema='radik.mac_pilot.transport_scope.v01',
            owner_operation_id=scope['owner_operation_id'],
            observation_directory=client.observation_directory,authority_restored=False))
        client._ordinary_profile_manifest=selected['manifest']
        client._ordinary_operation_deadline_utc=None
        operation=normal_session.validate_operation(project,operation_ref)
        client.budget.set_console_operation(operation['owner_operation_id'],operation['run_id'])
        client.budget.set_normal_operation(operation_ref)
        before=client.budget.scope_status()
        g.require(before['counted']==operation['counted'] and before['active_attempt_id'] is None,
            'pilot_child_start_state_changed')
        observer=SourceObservation(project,selected,export)
        observer.observe('ENTRY')
        export('pilot_entry_binding',dict(operation_ref=operation_ref,profile_ref=selected['profile_ref'],
            dependencies=dependencies,code_root=str(pilot_layout.current(project).code_root),
            data_root=str(project),state=before,E_allowed=False,SAVE_allowed=False,automatic_retry=False))
        client.preflight()
        writer.emit('PHASE_EXIT','BOOTSTRAP',span_id='pilot_bootstrap',native=False)
        phase='INTERACTIVE'
        from .station_shift_refresh import session_connection
        with session_connection(context,client,grant):
            result=main(client=client,interactive=True,stage08_context=dict(scope=scope,emit=events,cockpit=cockpit))
        if result != 0:
            original=getattr(client,'_runtime_primary_error',None)
            if isinstance(original,BaseException):raise original
            raise ValueError('pilot_interactive_nonzero_return')
        closed=normal_session.close_operation(project,owner_lock_fd=context.lock_fd,
            operation_ref=operation_ref,failed=False)
        operation_ref=None
        disposition=json.loads(pilot_layout.read(project,closed['path']))
        g.require(disposition['disposition']=='EXITED','pilot_session_closed_with_unresolved_occupancy')
        observer.observe('EXIT')
        final=export('pilot_entry_result',dict(schema='radik.mac_pilot.child_result.v01',status='EXITED',
            normal_close_ref=closed,operation_id=operation['owner_operation_id'],
            budget_after=client.budget.scope_status(),source_refs=list(refs),automatic_retry=False,
            E_calls=0,SAVE_calls=0,Stage08_actual_acceptance=False))
        writer.emit('FINAL','FINALIZATION',success=True,readback_ref=final)
        return 0
    except BaseException as error:
        primary=error
        failure=safe_failure(error,phase)
        try:
            export('pilot_primary_failure',dict(failure,observer=None if observer is None else observer.last))
        except BaseException as reporting:
            failure['primary_persistence_error_class']=type(reporting).__name__
        try:
            writer.emit('PRIMARY_FAILURE','FINALIZATION',failure={key:failure[key]
                for key in ('phase','error_class','code')},first_failure_ns=time.monotonic_ns(),
                primary_persistence_failed='primary_persistence_error_class' in failure)
        except BaseException:pass
        raise
    finally:
        if operation_ref is not None:
            try:
                from app.normal_session import close_operation
                closed=close_operation(project,owner_lock_fd=context.lock_fd,operation_ref=operation_ref,failed=True)
                export('pilot_failed_operation_closed',dict(reference=closed))
            except BaseException as closing:
                if primary is None:raise
                try:export('pilot_secondary_close_failure',dict(error_class=type(closing).__name__))
                except BaseException:pass
        if primary is not None:
            try:writer.emit('FINAL','FINALIZATION',success=False)
            except BaseException:pass


def run(context,*,cockpit=False):
    """Own every post-claim failure, including imports before event setup."""
    lifecycle=dict(close_boundary_entered=False)
    try:return _run(context,lifecycle,cockpit=cockpit)
    except BaseException as primary:
        name=context.evidence_directory.rsplit('/',1)[0]+'/bootstrap_first_failure.json'
        try:g.exclusive(context.project,name,g.canonical(safe_failure(primary,'CHILD_INITIALIZATION')))
        except FileExistsError:pass
        except BaseException:pass
        # Once the inner finally owns close, never repeat its uncertain write.
        # An early failure has not entered that boundary and is closed through
        # the genuine live child capability, never by reconstructing authority.
        if not lifecycle['close_boundary_entered']:
            try:
                from app.normal_session import close_operation
                closed=close_operation(context.project,owner_lock_fd=context.lock_fd,
                    operation_ref=context.admission_ref,failed=True)
                g.exclusive(context.project,name+'.close',g.canonical(dict(reference=closed)))
            except BaseException as secondary:
                try:g.exclusive(context.project,name+'.secondary',g.canonical(dict(
                    phase='EARLY_CHILD_CLOSE',error_class=type(secondary).__name__)))
                except BaseException:pass
        raise
