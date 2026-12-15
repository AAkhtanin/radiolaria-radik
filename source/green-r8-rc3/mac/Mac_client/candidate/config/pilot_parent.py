"""Fresh informational parent/child scopes using the genuine shared supervisor.

The factory owns admission; the shared supervisor owns only this spawned group.
No old reservation, ACK or native controller is reconstructed from a receipt.
Browser authorization is explicit and occurs before the operation is created.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import types

from config import pilot_genesis as g, pilot_layout, pilot_installation

COMMON='review/stage08_full_minimal_stand_passage/v01/owner_terminal.py'
TIMING='review/stage08_full_minimal_stand_passage/v01/supervisor_timing.py'
LIMITS=dict(clock_mode='ELAPSED_ONLY',operation_seconds=None,native_seconds=None,
    early_checkpoint_seconds=None,semantic_idle_seconds=None,model_seconds=6000,cleanup_seconds=30)


def _module(project,relative,name):
    layout=pilot_layout.current(project)
    raw=pilot_layout.read(project,'runtime/'+relative)
    result=types.ModuleType(name);result.__file__=str(layout.code_root/relative)
    sys.modules[name]=result
    exec(compile(raw,result.__file__,'exec',dont_inherit=True),result.__dict__)
    return result


def _put(project,name,value):
    raw=g.canonical(value)
    if (Path(project)/name).exists():
        g.exclusive(project,name+'.pending',raw)
        with g._parent(project,name) as (parent,leaf):
            os.replace(leaf+'.pending',leaf,src_dir_fd=parent,dst_dir_fd=parent);os.fsync(parent)
        g.require(g.read(project,name)==raw,'pilot_parent_receipt_readback')
    else:g.exclusive(project,name,raw)
    return g.reference(name,raw)


def _first(project,name,value):
    raw=g.canonical(value)
    try:g.exclusive(project,name,raw)
    except FileExistsError:
        # The first durable reason is immutable. This is not a retry or reset.
        g.read(project,name)
    return None


def _browser(url):
    g.require(type(url) is str and url.startswith('https://auth.openai.com/api/accounts/authorize?'),
        'pilot_browser_fixed_issuer')
    return subprocess.run(['/usr/bin/open',url],stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False).returncode==0


def authorize(project,descriptor,*,recover_auth,progress=None):
    from app import pilot_sessions
    from app.plan_auth import PlanAuth
    with pilot_sessions.auth_preflight(project,lock_fd=descriptor):
        auth=PlanAuth(project,allow_refresh=False)
        receipt=auth.connection_receipt()
        eligible=(receipt.get('status')=='OWN_PLAN_GRANT_VERIFIED'
            and type(receipt.get('expires_at')) is int and receipt['expires_at']>int(time.time())+120)
        if not eligible:
            g.require(recover_auth is True,'pilot_explicit_browser_recovery_required')
            pending=auth.pending_registration_status()
            auth.authorize_owner(recovery=pending.get('registration_present') is True,
                browser_open=_browser,progress=progress or (lambda value:print(value,flush=True)))
            receipt=auth.connection_receipt()
        g.require(receipt.get('status')=='OWN_PLAN_GRANT_VERIFIED'
            and receipt.get('issuer_verified') is True
            and receipt.get('issued_client_identity_binding_verified') is True
            and type(receipt.get('expires_at')) is int and receipt['expires_at']>int(time.time())+120,
            'pilot_current_grant_not_eligible')
        # reserve_operation performs its own fresh genuine receipt check after
        # all local preparation; this public observation is not a capability.
        return auth,receipt


def _failure(error,phase):
    import re
    code=error.args[0] if type(error) is ValueError and error.args else 'pilot_parent_failure'
    if type(code) is not str or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}',code):code='pilot_parent_failure'
    # No exception repr, private locals, AUTH URLs or token material.
    import traceback
    frames=[];code_root=Path(__file__).absolute().parent.parent
    for frame,line in traceback.walk_tb(error.__traceback__):
        path=Path(frame.f_code.co_filename)
        name=str(path.relative_to(code_root)) if path.is_absolute() and path.is_relative_to(code_root) else path.name
        frames.append(dict(file=name,line=line,function=frame.f_code.co_name))
        if len(frames)>=24:break
    def filename(value):
        if type(value) not in (str,bytes):return None
        text=Path(os.fsdecode(value)).name
        return text.encode('utf-8',errors='backslashreplace').decode('utf-8')[:256]
    return dict(phase=phase,error_class=type(error).__name__,code=code,
        errno=getattr(error,'errno',None),filename=filename(getattr(error,'filename',None)),
        filename2=filename(getattr(error,'filename2',None)),stack=frames)


def run(build,project,*,recover_auth=False,started_ns=None,cockpit=False,browser=None):
    import uuid
    project=Path(project)
    started=time.monotonic_ns() if started_ns is None else started_ns
    started_utc=int(time.time())
    invocation='review/pilot_start_failures/'+str(uuid.uuid4())
    receipt=None;operation_ref=None;child=None;spawn_attempted=False;common=None;console=None
    primary=None;secondary=[];phase='OWNER_LOCK';folder=None;cleanup=None;fail=None
    cockpit_view = None
    cockpit_input = cockpit or browser is not None
    print('Radik: preparing the admitted informational session; child READY is not observed yet.',flush=True)
    try:
        with pilot_installation.administrative_lock(project) as descriptor:
            with pilot_layout.entered(build,project):
                from app import pilot_sessions,pilot_state
                from app.pilot_terminal_view import TerminalView
                try:
                    phase='DEPENDENCIES'
                    from config.pilot_dependencies import verify_installed
                    dependency=verify_installed(project)
                    timing=_module(project,TIMING,'radik_mac_pilot_parent_timing')
                    timing.LIMITS=dict(timing.LIMITS,**LIMITS)
                    common=_module(project,COMMON,'radik_mac_pilot_shared_supervisor')
                    clock=timing.Deadline(started,limits=timing.LIMITS)
                    cleanup=timing.CleanupBoundary(started_ns=started,limits=clock.limits)
                    phase='AUTH'
                    auth,grant=authorize(project,descriptor,recover_auth=recover_auth,
                        progress=None if browser is None else browser.auth_progress)
                    phase='SESSION_FACTORY'
                    with pilot_sessions.auth_preflight(project,lock_fd=descriptor):
                        operation_ref=pilot_sessions.reserve_operation(project,lock_fd=descriptor,auth=auth)
                    operation=pilot_state.reference(project,operation_ref)
                    folder='review/pilot_sessions/'+operation['owner_operation_id'].replace('-','')
                    launch=dict(schema='radik.mac_pilot.parent_launch.v01',operation_ref=operation_ref,
                        build_id=build.identity,genesis_ref=operation['genesis_ref'],owner_lock_fd=descriptor,
                        parent_pid=os.getpid(),started_ns=started,started_utc=started_utc,automatic_retry=False)
                    if cockpit_input:
                        launch.update(schema='radik.mac_pilot.parent_launch.v02',input_protocol='COCKPIT_V01')
                    raw=g.canonical(launch);launch_name=folder+'/launch.json'
                    g.exclusive(project,launch_name,raw)
                    launch_ref=g.reference(launch_name,raw);run_binding=g.digest(raw)
                    outputs={name:project/(folder+'/'+name+'.raw') for name in ('stdout','stderr')}
                    readback=lambda reference:json.loads(g.checked_bytes(project,reference))
                    view = TerminalView(readback)
                    if browser is not None:
                        cockpit_view = browser
                        cockpit_view.bind_reader(readback)
                        view = cockpit_view
                    elif cockpit:
                        from app.pilot_cockpit_terminal import LiveTerminal
                        cockpit_view = LiveTerminal(readback)
                        view = cockpit_view
                    console=common.ConsoleProgress(clock=clock,output_paths=dict(outputs,
                        receipt=project/(folder+'/receipt.json'),first_failure=project/(folder+'/first_failure.json')),
                        write=view,interactive=timing.InteractiveObservation(started),owner_operation_id=operation['owner_operation_id'],
                        run_id=operation['run_id'],preview=True,escape_text=timing.display_text,
                        preview_reader=readback,preview_evidence=folder+'/child_evidence')
                    receipt=dict(schema='radik.mac_pilot.parent_receipt.v01',status='STARTED',
                        owner_operation_id=operation['owner_operation_id'],run_id=operation['run_id'],
                        operation_ref=operation_ref,launch_ref=launch_ref,run_binding=run_binding,
                        operation_started_ns=started,started_utc=started_utc,source_build_id=build.identity,
                        dependency=dependency,existing_grant_precheck=grant,automatic_retry=False,
                        first_failure=None,children_reaped=False,process_group_closed=False,
                        lock_released=False,events=[],signal_history=[],parent_pid=os.getpid())
                    persist=lambda value:_put(project,folder+'/receipt.json',value)
                    fail=common.FailureRecorder(receipt=receipt,cleanup=cleanup,started_ns=started,console=console,
                        persist_primary=lambda value:_put(project,folder+'/first_failure.json',value),
                        persist_secondary=lambda value:_put(project,folder+'/secondary_failures.json',value))
                    persist(receipt);console.start();phase='SPAWN'
                    command=[sys.executable,'-I','-S','-B',str(build.code_root/'config/pilot_cli.py'),
                        '--data-root',str(project),'--child-launch',json.dumps(launch_ref,sort_keys=True,separators=(',',':'))]
                    pilot_sessions.mark_spawn_started(project,operation_ref,lock_fd=descriptor)
                    spawn_attempted=True
                    child=subprocess.Popen(command,cwd=project,stdin=subprocess.PIPE if cockpit_input else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                        start_new_session=True,close_fds=True,pass_fds=(descriptor,))
                    receipt.update(child_pid=child.pid,child_command=command);persist(receipt)
                    if cockpit_view is not None:
                        cockpit_view.start(child.stdin)
                    phase='SUPERVISION'
                    common.supervise_child(child=child,timing=timing,clock=clock,cleanup=cleanup,
                        run_binding=run_binding,receipt=receipt,output_paths=outputs,
                        readback=readback,persist=persist,fail=fail,console=console)
                    phase='FINAL_READBACK'
                    if receipt['first_failure'] is None:
                        final=readback(receipt['events'][-1]['readback_ref'])['body']
                        g.require(final.get('schema')=='radik.mac_pilot.child_result.v01'
                            and final.get('status')=='EXITED' and final.get('operation_id')==operation['owner_operation_id']
                            and final.get('automatic_retry') is False and final.get('E_calls')==final.get('SAVE_calls')==0,
                            'pilot_parent_child_result_binding')
                        closed=readback(final['normal_close_ref'])
                        g.require(closed.get('schema')=='radik.normal_operation_close.v02'
                            and closed.get('operation_ref')==operation_ref and closed.get('disposition')=='EXITED',
                            'pilot_parent_durable_normal_close')
                        receipt['status']='PILOT_SESSION_CLOSED'
                except BaseException as error:
                    primary=error;failure=_failure(error,phase)
                    try:_first(project,invocation+'/first_failure.json',failure)
                    except BaseException as reporting:secondary.append(dict(phase='PRIMARY_REPORT',error_class=type(reporting).__name__))
                    if fail is not None:
                        try:fail(failure['code'],failure['error_class'])
                        except BaseException as reporting:secondary.append(dict(phase='SUPERVISOR_REPORT',error_class=type(reporting).__name__))
                finally:
                    if operation_ref is not None:
                        if child is None and not spawn_attempted:
                            try:
                                closed=pilot_sessions.close_unstarted_operation(project,operation_ref,lock_fd=descriptor)
                                if receipt is not None:
                                    receipt.update(unstarted_close_ref=closed,children_reaped=True,
                                        process_group_closed=True,child_exit_code=None)
                            except BaseException as closing:
                                secondary.append(dict(phase='UNSTARTED_CLOSE',error_class=type(closing).__name__))
                        elif child is None:
                            if receipt is not None:receipt['spawn_outcome']='UNKNOWN_NO_AUTOMATIC_RETRY'
                            secondary.append(dict(phase='SPAWN',code='pilot_spawn_outcome_unconfirmed'))
                        elif not (receipt.get('children_reaped') and receipt.get('process_group_closed')):
                            cleanup.begin(time.monotonic_ns())
                            try:receipt.update(common.cleanup_group(child,cleanup,fail))
                            except BaseException as closing:
                                secondary.append(dict(phase='CLEANUP',error_class=type(closing).__name__))
                    if receipt is not None:
                        receipt['operation_pointer_present']=(project/pilot_state.ACTIVE).exists()
                        receipt.setdefault('elapsed_wall_ns',time.monotonic_ns()-started)
                        if receipt['children_reaped'] and receipt['process_group_closed'] and not receipt['operation_pointer_present']:
                            try:
                                # Read-only historical material check under the
                                # still-held owner lock; this grants no action.
                                pilot_state.snapshot(project)
                                close_name=operation_ref['path']+'.closed';close_raw=g.read(project,close_name)
                                closed=json.loads(close_raw)
                                g.require(closed.get('schema')=='radik.normal_operation_close.v02'
                                    and closed.get('operation_ref')==operation_ref
                                    and closed.get('disposition') in ('EXITED','FAILED_OR_UNKNOWN'),
                                    'pilot_parent_normal_close_join')
                                receipt.update(normal_close_verified=True,
                                    normal_close_ref=g.reference(close_name,close_raw),normal_disposition=closed['disposition'])
                            except BaseException as closing:
                                secondary.append(dict(phase='NORMAL_CLOSE_READBACK',error_class=type(closing).__name__))
                        try:persist(receipt)
                        except BaseException as reporting:secondary.append(dict(phase='RECEIPT',error_class=type(reporting).__name__))
    except BaseException as error:
        if primary is None:primary=error
        try:_first(project,invocation+'/first_failure.json',_failure(primary,phase))
        except FileExistsError:pass
        except BaseException as reporting:secondary.append(dict(phase='EARLY_REPORT',error_class=type(reporting).__name__))
    if cockpit_view is not None:
        cockpit_view.stop()
    if secondary:
        if primary is None:primary=ValueError('pilot_secondary_diagnostics_unresolved')
        if receipt is not None:receipt['status']='FAILED_CLOSURE_OR_REPORTING_UNCONFIRMED_NO_RETRY'
        try:_put(project,invocation+'/secondary_failures.json',secondary)
        except BaseException:pass
    if receipt is not None:
        if cockpit_view is not None and cockpit_view.error:
            receipt['cockpit_display_failure'] = dict(
                phase='TERMINAL_PRESENTATION', error_class=cockpit_view.error)
        receipt['own_lock_descriptor_closed']=True
        receipt['lock_released']=receipt['children_reaped'] is True and receipt['process_group_closed'] is True
        if receipt['first_failure'] is not None or primary is not None:
            receipt['status']=('FAILED_CLOSED_NO_RETRY' if receipt['children_reaped']
                and receipt['process_group_closed'] and receipt.get('normal_close_verified')
                else 'FAILED_CLOSURE_UNCONFIRMED_NO_RETRY')
        final_receipt_persisted=False
        try:
            final_receipt_ref = _put(project,folder+'/receipt.json',receipt)
            if (browser is not None and primary is None and receipt['status']=='PILOT_SESSION_CLOSED'
                    and receipt['first_failure'] is None and not receipt.get('cockpit_display_failure')):
                pilot_sessions.forget_completed_parent(project, operation_ref,
                    receipt_ref=final_receipt_ref, previous_descriptor=descriptor)
            elif (browser is not None and not secondary and receipt['status']=='FAILED_CLOSED_NO_RETRY'
                    and receipt.get('normal_disposition')=='FAILED_OR_UNKNOWN' and receipt.get('first_failure')
                    and not receipt.get('cockpit_display_failure') and child is not None):
                pilot_sessions.record_failed_parent(project, operation_ref,
                    receipt_ref=final_receipt_ref, previous_descriptor=descriptor)
            final_receipt_persisted=True
        except BaseException as error:
            if primary is None:primary=error
        # A pilot owns a normal-operation close, not a Stage08 owner
        # reservation. The same factual proof gates status rendering and exit0.
        proven=bool(receipt['children_reaped'] and receipt['process_group_closed']
            and receipt.get('lock_released') and receipt.get('normal_close_verified')
            and final_receipt_persisted)
        if console is not None:
            console.write(dict(kind='CLOSED',status=receipt['status'],
                display_state='CLOSED' if proven else 'CLOSURE_NOT_CONFIRMED',
                closure_contract='PILOT_NORMAL_OPERATION_V01',children_reaped=receipt['children_reaped'],
                process_group_closed=receipt['process_group_closed'],lock_released=receipt['lock_released'],
                normal_close_ref=receipt.get('normal_close_ref'),normal_disposition=receipt.get('normal_disposition'),
                final_receipt_persisted=final_receipt_persisted,wall_seconds=receipt['elapsed_wall_ns']/10**9))
        if cockpit_view is not None:
            cockpit_view.print_final(receipt)
        print('Radik session receipt: '+str(project/folder/'receipt.json'),flush=True)
        return 0 if proven and primary is None and receipt['first_failure'] is None and receipt['status']=='PILOT_SESSION_CLOSED' and not receipt.get('cockpit_display_failure') else 2
    failure=_failure(primary,phase) if primary is not None else dict(code='pilot_parent_incomplete')
    guidance={
        'pilot_explicit_browser_recovery_required':'Start RUN with --recover-auth to use your own browser authorization. No task has started.',
        'pilot_cumulative_budget_exhausted':'The approved cumulative bound is exhausted. Use CHANGE_POLICY only with a deliberate new approval; history is preserved.',
        'pilot_unacknowledged_unknown_occupancy':'The server outcome is UNKNOWN. Preserve the receipt; do not resend or reset the installation.',
    }.get(failure.get('code'),'Read the diagnostic directory for the first failure. No automatic retry or state reset is performed.')
    if browser is not None:
        browser.start_failure(failure.get('code','pilot_parent_incomplete'))
    print(guidance,flush=True)
    print(json.dumps(dict(status='FAILED_BEFORE_CHILD_NO_AUTOMATIC_RETRY',**failure,
        diagnostic_directory=str(project/invocation))),flush=True)
    return 2
