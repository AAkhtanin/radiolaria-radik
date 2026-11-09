"""Exact installed-byte successor21 launcher check, before application scenario import.

The exact executed STEP_2A driver06 is reused only as a fixture library. Its application
predicates, location adapters, audit fence and cleanup are not replaced. Synthetic
AUTH material and an explicit post-prepare protocol boundary create no owner result.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import shlex
from pathlib import Path
import sys
import time
import types

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
PREFIX='review/stage08_full_minimal_stand_passage'
Q=ROOT/PREFIX/'v01/step_2c_dispatch_repair/owner_readiness_source13_01'
QA=ROOT/PREFIX/'v01/step_2a_dispatch_repair'
OUTPUT=PREFIX+'/v01/step_2c_dispatch_repair/owner_readiness_source13_01/controls/ENTRY_01'
REVIEWER='/root/step2a_recovery_reviewer'
SELF=Path(__file__).absolute()
BASE_HASH='6a7135e61be6ae8d01cd73c83ec704fa122ab1220b3e47c4180f5183a92ac206'


def need(value,code):
    if not value:raise ValueError(code)


def raw_ref(path):
    raw=path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))


def bootstrap(args):
    path=ROOT/args.grant
    need(path.parent==Q and path.resolve(strict=True)==path and not path.is_symlink(),'final_binding_grant_path')
    raw=path.read_bytes();need(hashlib.sha256(raw).hexdigest()==args.sha256,'final_binding_grant_hash')
    grant=json.loads(raw)
    need(grant.get('schema')=='radik.stage08.source13_owner.final_binding_preflight_grant.v01'
        and grant.get('status')=='SOURCE_ACCEPTED_FOR_EXACT_FINAL_BINDING_PREFLIGHT'
        and grant.get('reviewer')==REVIEWER and grant.get('author')!=REVIEWER
        and grant.get('helper_ref')==raw_ref(SELF)
        and grant.get('production_actions_allowed')is False
        and grant.get('application_execution_allowed')is False
        and grant.get('local_work_deadline_seconds')is None,'final_binding_grant_scope')
    reference=grant['base_helper_ref'];base_path=ROOT/reference['path']
    need(base_path.parent==QA/'route' and base_path.resolve(strict=True)==base_path
        and raw_ref(base_path)==reference and reference['sha256']==BASE_HASH,'final_binding_base_source')
    b=types.ModuleType('hop7_final_binding_fixture_library');b.__file__=str(base_path)
    sys.modules[b.__name__]=b
    exec(compile(base_path.read_bytes(),str(base_path),'exec',dont_inherit=True),b.__dict__)
    b.OUTPUT=OUTPUT;b.SELF=SELF;b.CASES=('FINAL_BINDINGS',)
    b.OPERATION='ca402276-577f-4ec9-abff-7ebe0af3f4ca';b.SELECTED='radik-call:74f19cc2f0aa45628a40de309df82062'
    def auth_location(namespace,mirror,observations):
        namespace.update(PROJECT=mirror,SOURCE=mirror/b.CANDIDATE,
            REVIEW=mirror/b.PASSAGE/'auth_only_source_review_21.json',sys=b.AuthLocationSys(mirror/'.venv-plan'))
        observations.append(dict(seam='AUTH_ONLY_MIRROR_CONSTANTS_AND_DECLARED_PREFIX',
            actual_runtime_rebound=False,genuine_admitted_body=True,source_bytes_changed=False))
    b.auth_location=auth_location
    return b,grant,path



def verify_prepared_auth_capability(b,spec):
    """Check exact prospective21 projections before loading candidate code."""
    def projected(reference):
        rows=[row for row in spec['files'] if row['destination_rel']==reference['path']]
        need(len(rows)==1 and rows[0]['kind']=='PROJECTED_METADATA',
            'final_binding_prepared_metadata_row')
        _,raw=b.exact(rows[0]['source_ref'])
        need(b.digest(raw)==reference['sha256'] and len(raw)==reference['size_bytes'],
            'final_binding_prepared_metadata_hash')
        return json.loads(raw)
    admission=projected(spec['admission_ref']);profile=projected(admission['profile_ref'])
    need(admission['owner_operation_id']=='ca402276-577f-4ec9-abff-7ebe0af3f4ca'
        and admission['ack_selected_attempt_id']=='radik-call:74f19cc2f0aa45628a40de309df82062'
        and admission['baseline_console_count']==83 and admission['baseline_unknown_count']==10
        and admission['profile_ref']['path']==b.PASSAGE+'/profile_manifest_successor_21.json'
        and profile['auth_only_review_ref']==admission['auth_only_review_ref'],
        'final_binding_prepared_profile_binding')
    need(projected(admission['auth_only_review_ref']).get('explicit_owner_pre_reservation_refresh_allowed') is True,
        'final_binding_prepared_owner_refresh_capability_missing')


def load(b,grant,gp):
    _,source_raw=b.exact(grant['source_proposal_ref']);source=json.loads(source_raw)
    need(source['source_generation']==48 and source['pins']==grant['pins'] and len(source['pins'])==267,
        'final_binding_source_generation')
    _,inventory_raw=b.exact(source['source_inventory_ref']);inventory=json.loads(inventory_raw)
    need(source['python_runtime_binding']==grant['python_runtime_binding']==inventory['python_runtime_binding'],
        'final_binding_runtime_binding')
    reads={str(gp),str(SELF)};refs={};dirs=set(inventory['directory_paths'])|set(grant.get('directory_paths',[]))
    def add(reference):
        path,raw=b.exact(reference);reads.add(str(path));refs[str(path)]=reference
        if path.suffix=='.py':
            b.PINNED_FILES[str(path)]=reference['sha256']
            for node in b.ast.walk(b.ast.parse(raw)):
                if isinstance(node,b.ast.Constant)and type(node.value)is str and b.re.fullmatch('[A-Za-z0-9_:.-]{1,160}',node.value):
                    b.SAFE_CODES.add(node.value)
        return path,raw
    for key in ('helper_ref','base_helper_ref','source_proposal_ref','auth_support_ref','runtime_helper_ref',
            'actual_command_data_ref','projection_review_ref','combined_actual_review_ref'):
        add(grant[key])
    add(source['source_inventory_ref'])
    for reference in grant.get('read_refs',[]):add(reference)
    for row in inventory['files']:add({k:row[k]for k in('path','sha256','size_bytes')})
    _,raw=add(grant['mirror_manifest_ref']);spec=json.loads(raw)
    need(spec['schema']=='radik.stage08.owner_prepare_mirror.v01'
        and spec['case']=='FINAL_BINDINGS' and spec['classification']=='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY'
        and spec['authority_issued']is False and spec['source_generation']==48
        and spec['source_pins']==source['pins']
        and spec['destination_root']==OUTPUT+'/FINAL_BINDINGS/owned_simulated_project',
        'final_binding_mirror_scope')
    verify_prepared_auth_capability(b,spec)
    actual=grant['actual_metadata_refs'];need(type(actual)is dict and len(actual)==13,'final_binding_actual_set')
    for logical,reference in actual.items():need(reference['path']==logical,'final_binding_actual_path');add(reference)
    admission_ref=actual[b.PASSAGE+'/owner_admission_successor_21.json']
    admission=json.loads(b.exact(admission_ref)[1])
    need(admission['owner_operation_id']=='ca402276-577f-4ec9-abff-7ebe0af3f4ca'
        and admission['status']=='SOURCE_ADMITTED_FOR_EXPLICIT_OWNER_COMMAND'
        and admission.get('isolated_control_metadata_only')is not True
        and spec['production_admission_ref']==admission_ref,'final_binding_real_admission')
    _,projection_raw=b.exact(grant['projection_review_ref']);projection=json.loads(projection_raw)
    need(projection.get('schema')=='radik.stage08.source13_owner.final_binding_projection_review.v01'
        and projection.get('status')=='ACCEPTED_EXACT_LOCATION_AND_DEPENDENT_REFERENCE_PROJECTION'
        and projection.get('reviewer')==REVIEWER and projection.get('author')!=REVIEWER
        and projection.get('record_author')==REVIEWER
        and projection.get('actual_metadata_refs')==actual
        and projection.get('mirror_manifest_ref')==grant['mirror_manifest_ref']
        and projection.get('source_proposal_ref')==grant['source_proposal_ref']
        and projection.get('source_pins_unchanged')is True
        and projection.get('operation_selected_attempt_limits_and_scopes_unchanged')is True,
        'final_binding_independent_projection')
    _,combined_raw=b.exact(grant['combined_actual_review_ref']);combined=json.loads(combined_raw)
    need(combined.get('reviewer')==REVIEWER and combined.get('author')!=REVIEWER
        and combined.get('source_proposal_ref')==grant['source_proposal_ref']
        and combined.get('unchanged_prior_RETURN_controls_credited')is True,'final_binding_prior_RETURN_credit')
    for row in spec['files']:add(row['source_ref'])
    for row in spec.get('historical_profile_reads',[]):
        for reference in row['read_refs']:add(reference)
    for row in spec.get('original_environment_read_refs',[]):add({k:row[k]for k in('path','sha256','size_bytes')})
    aliases={}
    for row in spec.get('original_environment_read_aliases',[]):
        target,_=add(row['target_ref']);alias=Path(row['path'])
        need(alias.is_absolute()and alias.resolve(strict=True)==target
            and alias.parent.resolve(strict=True)==target.parent,'final_binding_alias')
        reads.add(str(alias));aliases[str(alias.parent)]=str(target.parent)
    dirs|=set(spec.get('original_environment_directory_paths',[]))|{str(Path(p).parent)for p in reads}
    dirs.difference_update(aliases);dirs.update(aliases.values())
    for value in dirs:
        path=Path(value);need(path.is_absolute()and path.resolve(strict=True)==path and path.is_dir(),'final_binding_directory')
    for relative,pin in source['pins'].items():need(hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()==pin,'final_binding_current_source')
    compact=admission['owner_operation_id'].replace('-','')
    for relative in ('state/stage08_operations/'+compact+'.json',admission['terminal_directory'],
            'state/console_continuations/'+admission['ack_selected_attempt_id'].split(':')[1]+'.json'):
        need(not(ROOT/relative).exists()and not(ROOT/relative).is_symlink(),'final_binding_production_unused')
    return spec,reads,dirs,refs,admission_ref,admission


def command_pair(b,grant,spec,actual_ref,actual,mirror):
    _,raw=b.exact(grant['actual_command_data_ref']);data=json.loads(raw)
    need(data['cwd']==str(ROOT)and data['admission_ref']==actual_ref and data['shell_operator']=='&&',
        'final_binding_real_command_identity')
    python=str(ROOT/'.venv-plan/bin/python')
    auth=[python,'-I','-S','-B',str(ROOT/b.CANDIDATE/'config/plan_auth_only.py'),
        '--review-sha256',actual['auth_only_review_ref']['sha256'],'--recover-auth',
        '--owner-admission',actual_ref['path'],'--owner-admission-sha256',actual_ref['sha256']]
    owner=[python,'-I','-S','-B',*b.owner_argv(ROOT,actual_ref,actual)]
    need(data['auth_argv']==auth and data['owner_argv']==owner
        and data['command']=='cd '+shlex.quote(str(ROOT))+' && '+shlex.join(auth)+' && '+shlex.join(owner),
        'final_binding_exact_real_argv')
    projected=json.loads(b.read(mirror/spec['admission_ref']['path']))
    isolated_auth=list(auth);isolated_auth[4]=str(mirror/b.CANDIDATE/'config/plan_auth_only.py')
    isolated_auth[6]=projected['auth_only_review_ref']['sha256'];isolated_auth[-1]=spec['admission_ref']['sha256']
    isolated_owner=[python,'-I','-S','-B',*b.owner_argv(mirror,spec['admission_ref'],projected)]
    need(isolated_owner[5:8]==owner[5:8] and projected['save_consent']==actual['save_consent']
        and projected['refresh_consent']==actual['refresh_consent']
        and projected['ack_selected_attempt_id']==actual['ack_selected_attempt_id'], 'final_binding_finite_argv_projection')
    result=dict(actual=dict(auth_argv=auth,owner_argv=owner),projected=dict(auth_argv=isolated_auth,owner_argv=isolated_owner),
        actual_admission_ref=actual_ref,projected_admission_ref=spec['admission_ref'],projection_review_ref=grant['projection_review_ref'])
    result['actual_argv_sha256']=b.digest(b.encode(result['actual']));result['projected_argv_sha256']=b.digest(b.encode(result['projected']))
    return result,projected


def child(b,args,grant,spec):
    mirror=b.owned(spec['destination_root']);folder=mirror.parent;observations=[]
    b.install_location_and_external_seams(mirror,spec,observations,child=True)
    launch=b.compile_exact(mirror/b.CANDIDATE/'config/launch.py','hop7_final_binding_launch');launch.REAL_PROJECT=mirror
    original=launch.stage08_main;command=json.loads(args.child_command_json)
    need(command[1:4]==['-I','-S','-B']and command[4]==str(mirror/b.CANDIDATE/'config/launch.py')
        and '--stage08-ack-unknown'in command and '--stage08-ack-consent'in command,'final_binding_child_argv')
    cpu=time.process_time_ns();thread=time.thread_time_ns()
    def boundary(parsed):
        result=original(parsed,stop_after_owner_prepare=True)
        need(result['status']=='PASS_REAL_OWNER_PREPARE_BEFORE_APPLICATION_IMPORT'
            and result['application_imported']is False,'final_binding_true_owner_prepare')
        from config import stage08_profile,stage08_refresh
        context=stage08_profile.current(mirror);controller=stage08_refresh.RefreshController.for_owner(context)
        context_checks=dict(mode_OWNER=context.mode=='OWNER',
            admission_ref_exact=context.admission_ref==spec['admission_ref'],
            selected_profile_identity_exact=context.selected['profile_ref']==
                {key:spec['profile_ref'][key]for key in ('path','sha256')},
            admission_full_profile_ref_exact=context.owner_admission['profile_ref']==spec['profile_ref'],
            refresh_started_ns_exact=controller.started_ns==parsed.owner_operation_started_ns,
            refresh_entry_present=controller.entry_ref is not None,
            elapsed_only_deadline=context.deadline_ns is None)
        context_checks_ref=b.put(folder/'owner_context_checks.json',dict(
            schema='radik.stage08.source13_owner.final_binding_context_checks.v01',checks=context_checks,
            genuine_launch_result=result,mode=context.mode,admission_ref=context.admission_ref,
            selected_profile_ref=context.selected['profile_ref'],
            admission_profile_ref=context.owner_admission['profile_ref'],expected_profile_ref=spec['profile_ref'],
            refresh_started_ns=controller.started_ns,owner_operation_started_ns=parsed.owner_operation_started_ns,
            AUTH_entry_ref=controller.entry_ref,deadline_ns=context.deadline_ns,
            source='GENUINE_CURRENT_CONTEXT_OBSERVED_WITHOUT_RECONSTRUCTION'))
        need(all(context_checks.values()),'final_binding_owner_context')
        need(not any(name.startswith(('app.stage08_entry','hedgehog','demo.'))for name in sys.modules),'final_binding_before_application')
        record=dict(status='PASS_REAL_OWNER_PREPARE_BEFORE_APPLICATION_IMPORT',genuine_launch_result=result,
            admission_ref=context.admission_ref,profile_ref=context.selected['profile_ref'],AUTH_entry_ref=controller.entry_ref,
            context_checks_ref=context_checks_ref,
            loaded_origins_ref=b.put(folder/'loaded_child_prepared.json',b.loaded_origins(mirror)),
            ack_receipt_ref=context.ack_receipt_ref,owner_application_started=False,
            native_Work_E_SAVE_calls=0,catalog_and_role_calls=0)
        bref=b.put(folder/'entry_boundary.json',record)
        protocol=mirror/context.owner_admission['evidence_directory']/'synthetic_protocol_readback.json'
        written=b.put(protocol,dict(classification='SYNTHETIC_PROTOCOL_ONLY_NOT_OWNER_RESULT',prepare_ref=bref))
        now=time.monotonic_ns();event=dict(schema='radik.p28.owner_event.v01',child_pid=os.getpid(),run_binding=parsed.owner_run_binding,
            operation_started_ns=parsed.owner_operation_started_ns,sequence=1,at_monotonic_ns=now,
            elapsed_wall_ns=now-parsed.owner_operation_started_ns,elapsed_process_cpu_ns=time.process_time_ns()-cpu,
            elapsed_main_thread_cpu_ns=time.thread_time_ns()-thread,phase='FINALIZATION',kind='FINAL',success=True,
            readback_ref=dict(written,path=str(protocol.relative_to(mirror))))
        print(json.dumps(event,sort_keys=True),flush=True);return 0
    launch.stage08_main=boundary;primary=None
    try:
        result=b.invoke_main(launch,[command[4],*command[5:]])
        b.verify_mirror_sources(mirror,spec)
        b.put(folder/'loaded_child_after.json',b.loaded_origins(mirror))
        return result
    except BaseException as error:
        primary=error
        try:
            b.put(folder/'child_primary.json',b.safe_error(error))
            if not(folder/'entry_boundary.json').exists():
                b.put(folder/'entry_boundary.json',dict(status='FAILED',primary_failure=b.safe_error(error),
                    owner_application_started=False))
        except BaseException:
            pass
        raise
    finally:
        launch.stage08_main=original;b.builtins.__import__=b.REAL_IMPORT
        try:
            b.put(folder/'child_finally.json',dict(pid=os.getpid(),primary=None if primary is None else b.safe_error(primary),
                post_prepare_application_boundary=True))
        except BaseException as final_error:
            if primary is None:
                try:b.put(folder/'child_primary.json',b.safe_error(final_error))
                except BaseException:pass
                raise


def parent(b,args,grant,spec,actual_ref,actual):
    mirror=b.owned(spec['destination_root']);folder=mirror.parent;observations=[];started=time.monotonic_ns()
    report=dict(case='FINAL_BINDINGS',status='RUNNING',owner_actual=False,RETURN='NOT_EXERCISED_CREDIT_COMBINED',production_state_written=False)
    primary=None;first=None;session=None;terminal=None;admission=None
    auth_report=dict(case='RECOVERY',variant='EXPIRED_SYNTHETIC_GRANT_THEN_SAME_UNUSED_VALID_GRANT')
    report['AUTH_fixture']=auth_report
    try:
        pair,admission=command_pair(b,grant,spec,actual_ref,actual,mirror)
        report['command_binding_ref']=b.put(folder/'command_binding.json',pair)
        before=b.read(mirror/'state/console_model_turns.json');tasks=b.read(mirror/'workspace/owner_documents/state/dynamic_tasks.json')
        initial=json.loads(before);need(len(initial['attempts'])==83 and initial['active_attempt_id']==admission['ack_selected_attempt_id'],
            'final_binding_before_ACK')
        terminal=b.make_terminal(mirror,spec,observations)
        session=b.remote_fixture(mirror,grant,auth_report,observations,seed=True)
        report['loaded_before_ref']=b.put(folder/'loaded_parent_before.json',b.loaded_origins(mirror))
        auth=b.compile_exact(mirror/b.CANDIDATE/'config/plan_auth_only.py','hop7_final_binding_AUTH_only')
        b.auth_location(auth.__dict__,mirror,observations)
        with contextlib.redirect_stdout(io.StringIO())as output:code=auth.main(pair['projected']['auth_argv'][5:])
        session.join_callbacks();eligible=json.loads(output.getvalue().splitlines()[-1])
        need(code==0 and eligible.get('eligible')is True and session.http_calls==['exchange']
            and session.browser_calls==1,'final_binding_AUTH_only_recovered')
        need(not(mirror/terminal.RESERVATION).exists() and b.read(mirror/'state/console_model_turns.json')==before,
            'final_binding_recovery_preserves_unused_admission_and_ledger')
        report['AUTH_only_recovered']=eligible
        with contextlib.redirect_stdout(io.StringIO())as output:code=auth.main(pair['projected']['auth_argv'][5:])
        session.join_callbacks();eligible=json.loads(output.getvalue().splitlines()[-1])
        need(code==0 and eligible.get('eligible')is True and session.http_calls==['exchange']
            and session.browser_calls==1 and not(mirror/terminal.RESERVATION).exists()
            and b.read(mirror/'state/console_model_turns.json')==before,
            'final_binding_AUTH_valid_no_unnecessary_login')
        report['AUTH_only_same_unused_admission']=eligible
        report['AUTH_only']=eligible;checks=dict(AUTH=0,ACK=0,child=0,RETURN_boundary=0)
        auth_check=terminal.check_owner_auth;gate=terminal.load_owner_gate;return_command=terminal.return_command
        def fresh_auth(value,**kwargs):
            checks['AUTH']+=1;need(not(mirror/terminal.RESERVATION).exists(),'final_binding_AUTH_before_reservation')
            result=auth_check(value,**kwargs)
            need(not(mirror/terminal.RESERVATION).exists(),'final_binding_AUTH_no_reservation');return result
        def observed_gate(manifest):
            selected=gate(manifest);apply=selected.apply_owner_ack
            def ack(*args,**kwargs):checks['ACK']+=1;need(checks['ACK']==1,'final_binding_single_ACK');return apply(*args,**kwargs)
            selected.apply_owner_ack=ack;return selected
        def stop_RETURN(reference,receipt):
            original=return_command(reference,receipt);checks['RETURN_boundary']+=1
            b.put(folder/'RETURN_not_exercised.json',dict(status='NOT_EXERCISED',declared_boundary='BEFORE_PUBLISHER',
                original_argv=original,combined_actual_review_ref=grant['combined_actual_review_ref']))
            raise ValueError('hop7_final_binding_declared_RETURN_boundary')
        def process(command,**kwargs):
            need(command[4]==str(mirror/b.CANDIDATE/'config/launch.py'),'final_binding_no_other_process')
            checks['child']+=1;need(checks['child']==1,'final_binding_single_child')
            b.put(folder/'production_child_argv.json',dict(argv=command))
            return b.own_process(b.command_for(args,'child',child_command=command),folder,'prepare_child',**kwargs)
        terminal.check_owner_auth=fresh_auth;terminal.load_owner_gate=observed_gate;terminal.return_command=stop_RETURN
        terminal.subprocess=types.SimpleNamespace(Popen=process,PIPE=b.subprocess.PIPE,DEVNULL=b.subprocess.DEVNULL,
            TimeoutExpired=b.subprocess.TimeoutExpired)
        report['parent_return_code']=b.invoke_main(terminal,pair['projected']['owner_argv'][4:])
        need(report['parent_return_code']==2 and checks==dict(AUTH=1,ACK=1,child=1,RETURN_boundary=1),
            'final_binding_exact_dispatch_counts')
        boundary=json.loads(b.read(folder/'entry_boundary.json'));need(boundary['status']=='PASS_REAL_OWNER_PREPARE_BEFORE_APPLICATION_IMPORT',
            'final_binding_child_boundary')
        receipt_path=mirror/admission['terminal_directory']/'receipt.json';receipt=json.loads(b.read(receipt_path))
        reservation=json.loads(b.read(mirror/terminal.RESERVATION))
        need(receipt['children_reaped']is True and receipt['process_group_closed']is True
            and receipt['lock_released']is True and receipt['lock_descriptor_closed']is True
            and receipt['first_failure']is None and reservation['state']=='CLOSED'
            and reservation['receipt_ref']==dict(b.ref(receipt_path),path=str(receipt_path.relative_to(mirror))),
            'final_binding_true_closure')
        tail_path=mirror/admission['terminal_directory']/'return_tail_readback.json'
        tail=json.loads(b.read(tail_path))
        need(tail['status']=='RETURN_UNCONFIRMED_NO_RETRY'and tail['child_started']is False
            and tail['child_reaped']is None and tail['child_exit_code']is None
            and tail['process_group_closed']is None
            and tail['primary_code']=='hop7_final_binding_declared_RETURN_boundary'
            and tail['automatic_retry']is False,'final_binding_exact_declared_RETURN_boundary')
        report['RETURN_boundary_ref']=b.ref(tail_path)
        after_raw=b.read(mirror/'state/console_model_turns.json');after=json.loads(after_raw)
        need(after['attempts']==initial['attempts'] and after['active_attempt_id']is None
            and sum(r['outcome']=='UNKNOWN'for r in after['attempts'])==10
            and len(after['console_continuation_chain'])==len(initial['console_continuation_chain'])+1
            and b.read(mirror/'workspace/owner_documents/state/dynamic_tasks.json')==tasks,
            'final_binding_history_or_tasks_changed')
        full=reservation['ack_receipt_ref'];pair=after['console_continuation_chain'][-1]
        need(set(full)=={'path','sha256','size_bytes'} and set(pair)=={'path','sha256'}
            and pair=={key:full[key]for key in ('path','sha256')}
            and boundary['ack_receipt_ref']==receipt['ack_receipt_ref']==full,
            'final_binding_ACK_receipt_join')
        ack_raw=b.read(mirror/full['path']);ack=json.loads(ack_raw)
        need(len(ack_raw)==full['size_bytes'] and b.digest(ack_raw)==full['sha256']
            and ack_raw==b.encode(ack)
            and ack['receipt_sha256']==b.digest(b.encode({key:value for key,value in ack.items()if key!='receipt_sha256'}))
            and ack['selected_attempt_id']==admission['ack_selected_attempt_id']
            and ack['owner_operation_id']==admission['owner_operation_id']
            and after['console_continuation_chain'][:-1]==initial['console_continuation_chain'],
            'final_binding_exact_ACK_body_and_history')
        expected_after=dict(initial,active_attempt_id=None,
            console_continuation_chain=initial['console_continuation_chain']+[pair])
        expected_after['ledger_sha256']=b.digest(b.encode({key:value for key,value in expected_after.items()if key!='ledger_sha256'}))
        need(after_raw==b.encode(expected_after),'final_binding_exact_only_ACK_ledger_delta')
        need(not(mirror/'state/normal_operations'/(admission['owner_operation_id'].replace('-','')+'.json')).exists(),
            'final_binding_no_normal_operation')
        report.update(status='PASS_EXACT_FINAL_BINDINGS_TO_REAL_OWNER_PREPARE',checks=checks,
            receipt_ref=b.ref(receipt_path),reservation_ref=b.ref(mirror/terminal.RESERVATION),
            child_boundary_ref=b.ref(folder/'entry_boundary.json'),real_provider_calls=0,native_calls=0,
            owner_application_started=False,ledger_rows=83,UNKNOWN=10,isolated_ACK_applied=True)
    except BaseException as error:
        primary=error;first=time.monotonic_ns();report.update(status='FAILED',primary_failure=b.safe_error(error))
        if session is not None:session.failure_ns=first
    finally:
        def secondary(label,call):
            nonlocal primary,first
            try:return call()
            except BaseException as error:
                report.setdefault('secondary_diagnostics',[]).append(dict(stage=label,error=b.safe_error(error)))
                report['status']='FAILED'
                if primary is None:primary=error;first=time.monotonic_ns()
        if admission is not None:
            secondary('CHILD_EVIDENCE',lambda:b.capture_child_execution_evidence(folder,mirror,admission,report))
        def retained_child_primary():
            path=folder/'child_primary.json'
            if path.exists():
                value=dict(reference=b.ref(path),failure=json.loads(b.read(path)),
                    classification='CHILD_PRIMARY_RETAINED_SEPARATELY_FROM_PARENT_READBACK')
                report['child_primary_evidence']=value
                b.put(folder/'child_primary_projection.json',value)
        secondary('CHILD_PRIMARY_READBACK',retained_child_primary)
        secondary('SOURCE_AFTER',lambda:b.verify_mirror_sources(mirror,spec))
        for relative,pin in grant['pins'].items():
            secondary('INSTALLED_SOURCE_AFTER',lambda relative=relative,pin=pin:
                need(b.digest(b.read(ROOT/relative))==pin,'final_binding_installed_source_after'))
        secondary('LOADED_AFTER',lambda:b.put(folder/'loaded_parent_after.json',b.loaded_origins(mirror)))
        for reference in grant['actual_metadata_refs'].values():
            secondary('INSTALLED_METADATA_AFTER',lambda reference=reference:b.exact(reference))
        if session is not None:
            if first is not None:
                previous=getattr(session,'failure_ns',None)
                session.failure_ns=min(first,previous)if type(previous)is int else first
            secondary('AUTH_FIXTURE_CLEANUP',lambda:b.finish_auth_fixture(session,auth_report,primary))
        cleanup=b.cleanup_owned(folder,primary=primary,started_ns=started,first_failure_ns=first)
        report['cleanup']=cleanup
        if cleanup['status']!='COMPLETE':report['status']='FAILED'
        report['elapsed_ns']=time.monotonic_ns()-started;b.put(folder/'result.json',report)
    return 0 if report['status']=='PASS_EXACT_FINAL_BINDINGS_TO_REAL_OWNER_PREPARE'else 1


def main():
    p=argparse.ArgumentParser();p.add_argument('--grant',required=True);p.add_argument('--sha256',required=True)
    p.add_argument('--case',choices=('FINAL_BINDINGS',),required=True);p.add_argument('--role',choices=('parent','child'),default='parent')
    p.add_argument('--child-command-json');args=p.parse_args()
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'final_binding_python_flags')
    b,grant,gp=bootstrap(args);spec,reads,dirs,refs,actual_ref,actual=load(b,grant,gp)
    mirror=b.owned(spec['destination_root']);folder=mirror.parent
    if args.role=='parent':need(not folder.exists(),'final_binding_output_unused');folder.mkdir(parents=True,mode=0o700)
    else:need(mirror.is_dir(),'final_binding_mirror_missing')
    def allowed(command):
        return(type(command)is list and '--child-command-json'in command
            and command[:command.index('--child-command-json')]==b.command_for(args,'child'))
    stage='ABSENT_BYTECODE_PREFIX';dispatched=False
    try:
        prefix=folder/('bytecode_absent_'+args.role)
        need(not prefix.exists()and not prefix.is_symlink(),'final_binding_cache_absent')
        sys.pycache_prefix=str(prefix)
        stage='AUDIT_FENCE'
        b.install_control_fence(reads,dirs,folder,allowed,role=args.role)
        if args.role=='parent':stage='MIRROR_COPY';b.copy_case(dict(mirror_manifest_ref=grant['mirror_manifest_ref']))
        stage='PIN_READBACK';b.verify_mirror_sources(mirror,spec)
        for relative,pin in spec['source_pins'].items():b.PINNED_FILES[str(mirror/relative)]=pin
        runtime_path,_=b.exact(grant['runtime_helper_ref']);runtime=b.compile_exact(runtime_path,'hop7_final_binding_runtime')
        observed=runtime.observe_runtime(grant['python_runtime_binding'],reads,refs)
        b.put(folder/('runtime_'+args.role+'.json'),observed)
        need(observed['matches_declared_runtime']and observed['sys_executable_is_declared']and observed['sys_prefix_is_declared'],
            'final_binding_actual_runtime')
        stage='ROLE';dispatched=True
        return parent(b,args,grant,spec,actual_ref,actual)if args.role=='parent'else child(b,args,grant,spec)
    except BaseException as error:
        try:b.persist_early_gate_failure(folder,args.role,stage,dispatched,error)
        except BaseException:pass
        raise


if __name__=='__main__':raise SystemExit(main())
