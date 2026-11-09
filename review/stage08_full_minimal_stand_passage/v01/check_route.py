"""Admitted mechanical checks of route guards, clocks, I/O and own cleanup.

The tiny subprocess is a labelled stdlib sleep fixture. No application, Root,
Work, E, AUTH, model, production operation or SAVE is invoked by this checker.
Synthetic gate records remain only inside its isolated fixture root.
"""
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time
import types

FIXTURE_CHILD = "import signal,time;signal.signal(signal.SIGINT,signal.SIG_IGN);signal.signal(signal.SIGTERM,signal.SIG_IGN);print('ROUTE_FIXTURE_READY',flush=True);time.sleep(30)"


def require(value, code):
    if not value:raise ValueError(code)


def load(path, name):
    module=types.ModuleType(name)
    module.__file__=str(path)
    sys.modules[name]=module
    exec(compile(Path(path).read_bytes(),str(path),'exec'),module.__dict__)
    return module


def run(*, project, isolated):
    project,isolated=Path(project),Path(isolated)
    require(isolated.is_absolute() and isolated.resolve(strict=True)==isolated
        and isolated.is_relative_to(project/'review/stage08_full_minimal_stand_passage/isolated'),
        'stage08_route_fixture_root')
    candidate=project/'review/stage08_full_minimal_stand_passage/candidate_checkout'
    passage=candidate/'review/stage08_full_minimal_stand_passage/v01'
    profile=load(candidate/'config/stage08_profile.py','stage08_check_profile')
    terminal=load(passage/'owner_terminal.py','stage08_check_terminal')
    timing_path=project/terminal.TIMING
    require(hashlib.sha256(timing_path.read_bytes()).hexdigest()==terminal.TIMING_SHA,
        'stage08_route_clock_pin')
    timing=load(timing_path,'stage08_check_clock')
    rows=[]
    def refused(name,call,expected):
        try:call()
        except ValueError as error:
            require(error.args==(expected,),'stage08_route_wrong_refusal')
        else:raise ValueError('stage08_route_missing_refusal')
        rows.append(dict(case=name,status='REFUSED',reason=expected))
    base={'attempts':[{'fixture_historical_id':i}for i in range(59)]}
    operation=dict(owner_operation_id=profile.OPERATION,run_id=profile.RUN_ID)
    prefix=base['attempts']
    profile.validate_model_allowance({'attempts':prefix+[dict(operation)]*8},base,operation,baseline_count=59)
    rows.append(dict(case='ninth_attempt_has_one_slot',status='PASS',new_attempts_before=8))
    refused('tenth_attempt_refused',lambda:profile.validate_model_allowance(
        {'attempts':prefix+[dict(operation)]*9},base,operation,baseline_count=59),'stage08_model_operation_budget')
    refused('historical_prefix_change_refused',lambda:profile.validate_model_allowance(
        {'attempts':[{}]+prefix[1:]},base,operation,baseline_count=59),'stage08_model_operation_budget')
    refused('foreign_operation_refused',lambda:profile.validate_model_allowance(
        {'attempts':prefix+[dict(owner_operation_id='foreign',run_id=profile.RUN_ID)]},base,operation,baseline_count=59),
        'stage08_model_operation_budget')
    refused('source_context_is_not_owner',lambda:profile.require_eligible(project),
        'stage08_current_owner_context_required')

    # These are negative-only synthetic inputs, never usable admission records.
    gate_root=isolated/'synthetic_gate_inputs';gate_root.mkdir()
    profile.REAL_PROJECT=gate_root
    def fixture_ref(relative,value):
        target=gate_root/relative;target.parent.mkdir(parents=True,exist_ok=True)
        data=json.dumps(value,sort_keys=True).encode()
        target.write_bytes(data)
        return dict(path=relative,sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data))
    def gate_case(author,reviewer):
        pins={'fixture':'0'*64}
        source=dict(reviewer=reviewer,author=author,status='STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION',
            pins=pins,code_pins=pins,transition_contract='DYNAMIC_INFORMATIONAL_O_A_E_WORK_C_V28')
        auth=dict(reviewer=reviewer,author=author,status='SOURCE_ACCEPTED_FOR_OWNER_AUTH_PREFLIGHT',pins=pins)
        source_ref=fixture_ref('source.json',source)
        auth_ref=fixture_ref('auth.json',auth)
        source_admission=fixture_ref('source_admission.json',dict(schema='radik.stage08.source_admission.v01',
            source_review_ref=source_ref,owner_execution_allowed=False,production_SAVE_allowed=False))
        manifest=dict(schema='radik.stage08.profile.v01',profile_id=profile.PROFILE,source_root=profile.CANDIDATE,
            state_root=str(gate_root),task_state_path='workspace/owner_documents/state/dynamic_tasks.json',
            modes=dict(COLD=3,MEMORY_ONLY=0,NATIVE_CONTINUE=0,INFORMATIONAL_DELTA=3),
            pins=pins,auth_pins=pins,auth_source_identity_sha256=profile.digest(pins),
            source_review_ref=source_ref,auth_source_review_ref=auth_ref,source_admission_ref=source_admission)
        return fixture_ref(profile.MANIFEST,manifest)
    wrong=gate_case('/fixture/author','/fixture/foreign_reviewer')
    refused('foreign_reviewer_refused',lambda:profile.load_profile(gate_root,wrong),
        'stage08_independent_source_admission')
    self_review=gate_case(profile.REVIEWER,profile.REVIEWER)
    refused('author_acceptance_refused',lambda:profile.load_profile(gate_root,self_review),
        'stage08_independent_source_admission')

    limits=dict(timing.LIMITS,operation_seconds=1000,native_seconds=300,
        early_checkpoint_seconds=20,semantic_idle_seconds=30)
    base_ns=1_000_000_000
    clock=timing.Deadline(base_ns,limits=limits)
    def event(seconds,kind,phase,**details):
        at=base_ns+seconds*10**9
        return clock.event(dict(at_monotonic_ns=at,kind=kind,phase=phase,**details),
            observed_ns=at,readback_verified=details.pop('_readback',False))
    event(0,'PHASE_ENTER','NATIVE',native=True,span_id='fixture_native')
    event(10,'PHASE_ENTER','PROVIDER',native=False,span_id='fixture_provider')
    event(110,'PHASE_EXIT','PROVIDER',native=False,span_id='fixture_provider')
    require(clock.native_used_ns(base_ns+120*10**9)==20*10**9,'stage08_route_provider_time_charged_as_native')
    event(120,'E_ENTER','E',e_call_id='fixture_E',_readback=True)
    event(139,'HEARTBEAT','E')
    require(clock.due_reason(base_ns+140*10**9)=='E_EARLY_CHECKPOINT_TIMEOUT',
        'stage08_route_heartbeat_extended_progress')
    late=event(140,'REPORT_READBACK_ACK','E',useful=True,e_call_id='fixture_E',_readback=True,
        report_kind='FIXTURE',readback_ref={'fixture':True},sequence=1)
    require(late is False and clock.first_checkpoint_ns is None,'stage08_route_late_checkpoint_rescued')
    require(clock.due_reason(base_ns+400*10**9)=='CUMULATIVE_NATIVE_LIMIT','stage08_route_native_clock_reset')
    rows.append(dict(case='synthetic_shared_clock',status='PASS',provider_ns_excluded=100*10**9,
        native_ns_at_120s=20*10**9,heartbeat_credit=False,late_checkpoint_credit=False,
        actual_native_or_provider_calls=0))

    terminal.PROJECT=isolated
    admission_ref=dict(path=terminal.ADMISSION,sha256='1'*64,size_bytes=1)
    argv=terminal.child_command(admission_ref,'2'*64,lock_fd=42,started_ns=123,started_utc=456,
        deadline_ns=789,run_binding='3'*64)
    require(argv[1:4]==['-I','-S','-B'] and argv.count('--console')==1
        and argv[4]==str(isolated/terminal.CANDIDATE/'config/launch.py')
        and argv[argv.index('--stage08-save-consent')+1]=='2'*64
        and not any(value in argv for value in ('--exam','--live-exam','--demo','--owner-scenario')),
        'stage08_route_full_argv')
    rows.append(dict(case='complete_child_argv',status='PASS',argv=argv,executed=False))
    tail_argv=terminal.return_command(admission_ref,dict(path='fixture/receipt.json',sha256='4'*64,size_bytes=1))
    require(tail_argv[1:4]==['-I','-S','-B'] and tail_argv[4]==str(isolated/terminal.RETURN_TAIL)
        and tail_argv[-2:]==['--receipt-sha256','4'*64], 'stage08_route_full_return_argv')
    rows.append(dict(case='complete_return_tail_argv',status='PASS',argv=tail_argv,executed=False))
    tail=load(passage/'return_after_owner.py','stage08_check_return_tail')
    publisher_path=project/tail.PUBLISHER
    require(hashlib.sha256(publisher_path.read_bytes()).hexdigest()==tail.PUBLISHER_SHA,
        'stage08_route_return_publisher_pin')
    publisher=load(publisher_path,'stage08_check_unchanged_publisher')
    tail.PROJECT=isolated
    def tail_file(name,value):
        target=isolated/name;target.parent.mkdir(parents=True,exist_ok=True)
        data=tail.canonical(value)+b'\n';target.write_bytes(data)
        return dict(path=name,sha256=tail.sha(data),size_bytes=len(data))
    admission=dict(terminal_directory='terminal_fixture',evidence_directory='evidence_fixture')
    synthetic_admission=tail_file('admission_fixture.json',admission)
    synthetic_review=tail_file('return_review_fixture.json',{'classification':'SYNTHETIC_NOT_AUTHORITY'})
    synthetic_receipt=tail_file('terminal_fixture/receipt.json',dict(
        schema='radik.stage08.owner_terminal_receipt.v01',admission_ref=synthetic_admission,
        children_reaped=True,process_group_closed=True,lock_released=True,run_binding='fixture'))
    tail_file(tail.RESERVATION,dict(state='CLOSED',receipt_ref=synthetic_receipt,
        run_binding='fixture',retry_allowed=False))
    (isolated/'terminal_fixture/stdout.raw').write_bytes(b'FIXTURE_RAW_PRESERVED_LOCALLY\n')
    primary_refs=[]
    for index,label in enumerate(('TASK_CURRENT','NATIVE_CONSUMER','WORKER_RECEIPT','LIFECYCLE_COMPLETION')):
        value=dict(schema='radik.stage08.synthetic_primary_evidence.v01',
            classification='SYNTHETIC_SELECTION_IO_ONLY_NOT_ACTUAL',label=label,
            synthetic_body='x'*(1024*1024),input_refs=primary_refs[-1:])
        primary_refs.append(tail_file('evidence_fixture/primary_'+str(index)+'.json',value))
    review=dict(evidence_roots=['terminal_fixture','evidence_fixture','workspace/stage08_'+tail.COMPACT],
        current_observation_paths=[],metadata_refs=[],code_source_pins={},basis={'fixture':True},prior_archives=[])
    payload,selection=tail.select_payload(publisher=publisher,admission_ref=synthetic_admission,
        admission=admission,review_ref=synthetic_review,review=review,receipt_ref=synthetic_receipt)
    require('terminal_fixture/stdout.raw'not in payload and len(selection['excluded_files'])==1,
        'stage08_route_return_exclusion_truth')
    require(all(reference['path']in payload
        and tail.sha(payload[reference['path']])==reference['sha256']
        and len(payload[reference['path']])==reference['size_bytes']
        for reference in primary_refs),'stage08_route_return_large_primary_bytes')
    # Every primary was already queued by directory discovery; a later bad
    # causal identity must still refuse instead of inheriting that selection.
    bad=dict(primary_refs[0],sha256='0'*64)
    tail_file('evidence_fixture/late_bad_reference.json',dict(
        classification='SYNTHETIC_BAD_CAUSAL_REFERENCE_NOT_ACTUAL',input_ref=bad))
    refused('return_duplicate_path_bad_causal_identity_refused',lambda:tail.select_payload(
        publisher=publisher,admission_ref=synthetic_admission,admission=admission,
        review_ref=synthetic_review,review=review,receipt_ref=synthetic_receipt),
        'stage08_return_reference_changed')
    refused('return_secret_field_refused',lambda:tail.scan_json(publisher,{'access_token':'FIXTURE'},
        synthetic_receipt,[]),'return_private_fields_refused')
    refused('return_arbitrary_nonce_refused',lambda:tail.scan_json(publisher,{'nonce':'0'*64},
        synthetic_receipt,[]),'return_private_fields_refused')
    calls=[]
    def mock_build(**kwargs):
        calls.append(kwargs)
        return dict(status='MOCK_ONLY_NO_ARCHIVE',key=kwargs['key'])
    mock=types.SimpleNamespace(_build=mock_build)
    tail.publish_once(mock,payload,review,tail.canonical(review))
    require(len(calls)==1 and calls[0]['kind']=='stage08_owner' and calls[0]['key']==tail.KEY,
        'stage08_route_one_return_dispatch')
    rows.append(dict(case='post_closed_return_selection_mock_dispatch',status='PASS',publisher_invocations=0,
        mock_dispatches=1,selected_files=len(payload),actual_archive_created=False,
        raw_terminal_exclusion_recorded=True,behavior_acceptance=False,
        large_synthetic_primary_refs=primary_refs,
        synthetic_body_bytes_per_primary=1024*1024,
        full_parent_tail_subprocess_executed=False))
    large={'classification':'SYNTHETIC_REPORT_IO_ONLY','text':'x'*(8*1024*1024)}
    report_ref=terminal.put('report_fixture.json',large)
    require(terminal.ref(report_ref)==large,'stage08_route_report_readback')
    refused('oversize_report_refused',lambda:terminal.put('oversize.json',{'text':'x'*terminal.MAX_REPORT}),
        'stage08_terminal_write_bound')
    require(not(isolated/'oversize.json').exists(),'stage08_route_oversize_created')
    rows.append(dict(case='report_write_readback_and_bound',status='PASS',reference=report_ref,
        positive_size_bytes=report_ref['size_bytes'],configured_max_bytes=terminal.MAX_REPORT,
        maximum_size_claim='BOUND_REFUSAL_ONLY_NOT_A_MAXIMUM_SIZE_SUCCESS_CLAIM'))

    # Exercise the actual new group cleanup helper on only this owned fixture.
    child=subprocess.Popen([sys.executable,'-I','-S','-B','-c',FIXTURE_CHILD],
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    cleanup_limits=dict(timing.LIMITS,cleanup_seconds=3,interrupt_grace_seconds=1,
        terminate_grace_seconds=1,kill_wait_seconds=1)
    real_start=time.monotonic_ns()
    cleanup=timing.CleanupBoundary(started_ns=real_start,limits=cleanup_limits)
    failures=[]
    try:
        require(select.select([child.stdout],[],[],3)[0],'stage08_route_fixture_start_timeout')
        require(child.stdout.readline()==b'ROUTE_FIXTURE_READY\n','stage08_route_fixture_start')
        stop=time.monotonic_ns()
        failure_ref=terminal.put('synthetic_first_failure.json',dict(code='FIXTURE_REQUIRED_WITNESS_LOSS',
            at_monotonic_ns=stop,classification='SYNTHETIC_NO_APP_EXECUTION'))
        cleanup.begin(time.monotonic_ns(),known_stop_ns=stop)
        end=cleanup.end_ns();cleanup.begin(time.monotonic_ns())
        require(cleanup.end_ns()==end and cleanup.stop_ns==stop,'stage08_route_cleanup_clock_renewal')
        result=terminal.cleanup_group(child,cleanup,lambda code,*args:failures.append(code))
        require(not failures and result['children_reaped'] and result['process_group_closed']
            and result['child_exit_code']==-9,'stage08_route_owned_cleanup')
        after=time.monotonic_ns()
        require(after<=end,'stage08_route_cleanup_limit')
        require(terminal.ref(failure_ref)['at_monotonic_ns']==stop,'stage08_route_primary_failure_lost')
        rows.append(dict(case='owned_sleep_fixture_cleanup',status='PASS',result=result,
            first_failure_ref=failure_ref,cleanup=cleanup.measurement(),elapsed_cleanup_ns=after-stop,
            test_cleanup_seconds=3,production_cleanup_seconds=30,application_modules_executed=False))
    finally:
        if child.poll() is None:
            try:os.killpg(child.pid,9)
            except ProcessLookupError:pass
            child.wait(timeout=1)
        child.stdout.close();child.stderr.close()
    return dict(schema='radik.stage08.route_check.v01',status='PASS_MECHANICAL_ROUTE_CONTROLS',
        cases=rows,actual_AUTH_model_Work_E_production_SAVE_calls=0,
        owner_operation_or_reservation_created=False,synthetic_gate_inputs_are_authority=False,
        full_owner_scenario_executed=False,post_RETURN_publisher_tail='SELECTION_AND_MOCK_DISPATCH_ONLY')
