"""Direct-plan runtime; source and current transition gates precede imports here."""
from pathlib import Path
import json
import os
import stat
import time

from .budget import TurnBudget
from .contracts import canonical, digest, require
from .controller import GOAL, CRITERION, owned_directory
from .task_spec import classify_intent, meaning_key
from .task_store import TaskStore
from .dynamic_temporal import informational_valid_to
from .stage04_diagnostics import (project_error, observe_failure, record_secondary,
    mark_primary_persisted, failure_line, print_primary, PHASES, STEPS)
from .openai_plan_transport import OpenAIPlanTransport
from .plan_auth import PlanAuth
from review.transport.direct_plan_gate import (source_identity, live_transition, catalog_transition,
                                              console_transition, PROJECT)


def make_client(auth, *, scope="exam"):
    from .ordinary_rehearsal import RehearsalAuth
    from config.application_profile_gate import validate_rehearsal_context
    require(type(auth) in (PlanAuth,RehearsalAuth),'direct_runtime_own_auth_required')
    if type(auth) is RehearsalAuth:validate_rehearsal_context(PROJECT,auth.context)
    relative='review/direct_plan_passage/transport_observations/'+str(time.time_ns())
    client=OpenAIPlanTransport(project=PROJECT,auth=auth,
        budget=TurnBudget.for_scope(PROJECT,scope),
        observation_directory=relative,
        source_validator=lambda:source_identity(PROJECT,scope=scope),
        admission_validator=lambda **kw:live_transition(project=PROJECT,scope=scope,**kw),
        catalog_validator=lambda **kw:catalog_transition(project=PROJECT,scope=scope,**kw))
    client.budget_scope=scope
    client.last_live_result_path=None
    return client


def bounded_live_exam(client):
    """First paid operation is the existing actual orchestrator, not a probe."""
    from review.live_exam_document import run
    return run(client)


def _write_policy(workspace):
    path=workspace/'state/owned_effect_policy.json'
    value={'save_allowed':False,'consent_ref':'permission:owner-console-no-effects:v01',
           'valid_to':0,'revision':1,'workspace_ref':'radik:owned:output'}
    if path.exists():
        require(not path.is_symlink() and json.loads(path.read_bytes())==value,
                'console_effect_policy_must_remain_closed')
    else:
        with path.open('xb') as stream:
            stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())


def _document_bytes(name):
    path=Path(name).expanduser().absolute()
    forbidden={'.codex','.aws','codex-home','private','private_native_log','private_native_sqlite',
               'auth.json','credentials.json','tokens.json','.env'}
    require(not set(path.parts).intersection(forbidden), 'console_private_source_refused')
    for node in (path,*path.parents):require(not node.is_symlink(),'console_source_symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode),'console_source_not_regular')
        raw=stream.read(16385)
    require(0<len(raw)<=16384 and b'\0' not in raw,'console_source_byte_limit')
    raw.decode('utf-8',errors='strict')
    return raw


def _legacy_material(workspace):
    """Expose the original checkpoint as historical material, never admission."""
    path=workspace/'state/checkpoint.json'
    if not path.exists():return None
    require(not path.is_symlink() and path.stat().st_size<=1048576,'console_legacy_checkpoint_boundary')
    value=json.loads(path.read_bytes())
    require(type(value) is dict and value.get('schema')=='radik.checkpoint.v01'
        and value.get('authority_on_restart')=='NOT_RESTORED'
        and type(value.get('outcome')) is dict,'console_legacy_checkpoint_shape')
    outcome=value['outcome']
    require(outcome.get('version')=='radik.document.result.v02'
        and type(outcome.get('content')) is str and type(outcome.get('valid_to')) is int
        and type(outcome.get('accepted_at')) is int,'console_legacy_result_shape')
    return outcome


def _information_policy_reader(workspace, valid_to, *, informational_delta=False):
    """Bind a finite no-effect decision window to each reread owned policy."""
    def read():
        path=workspace/'state/owned_effect_policy.json'
        require(not path.is_symlink() and path.stat().st_size<=16384,'console_information_policy_boundary')
        raw=path.read_bytes()
        value=json.loads(raw)
        require(type(value) is dict and set(value)=={'save_allowed','consent_ref','valid_to','revision','workspace_ref'}
            and value['save_allowed'] is False and type(value['consent_ref']) is str
            and type(value['valid_to']) is int and type(value['revision']) is int and value['revision']>=1
            and value['workspace_ref']=='radik:owned:output','console_information_policy_closed')
        return {'save_allowed':False,'consent_ref':None if informational_delta else 'radik:information_only:source-policy-sha256:'+digest(raw),
            'valid_to':valid_to,'revision':value['revision'],'workspace_ref':value['workspace_ref']}
    return read


def _record_connected_failure(report, error, *, phase, step, budget, controllers, write_report):
    """Keep the primary refusal even if later evidence recording also fails."""
    observe_failure(error,phase=phase,step=step)
    if report.get('status') not in ('CONNECTED_INFORMATIONAL_OBSERVATIONS_COMPLETE_E_BLOCKED',
            'NATIVE_SCENARIO_OBSERVATIONS_COMPLETE_E_BLOCKED','NATIVE_SCENARIO_PARTIAL_OBSERVATIONS_E_BLOCKED'):
        report['status']='STOPPED_NO_AUTOMATIC_RETRY'
    report.update(raw_error_recorded=False,primary_observed=True,primary_preserved=True,
        primary_preservation_basis='RECORDED_IN_THIS_DOCUMENT_IF_READBACK_VERIFIED',
        partial_snapshots=[],current_phase=phase,current_step=step)
    try:
        if report.get('schema')=='radik.stage04.native_scenario_result.v01':
            report['ledger_after']=budget.snapshot()
            report['ledger_status_after']=budget.scope_status()
        else:report['ledger_after']=budget.scope_status()
    except Exception as status_error:
        record_secondary(error,status_error,phase='BUDGET_OBSERVATION',step=step)
    for controller in controllers.values():
        try:report['partial_snapshots'].append(controller.snapshot())
        except Exception as snapshot_error:
            record_secondary(error,snapshot_error,phase='NATIVE_SNAPSHOT',step=step)
    report['error']=project_error(error,phase=phase,step=step)
    report['error'].pop('primary_persistence',None)
    report['secondary_recording_failures']=report['error'].get('secondary_failures',[])
    report['secondary_failures_scope']='OBSERVED_BEFORE_THIS_DOCUMENT_WRITE'
    try:
        write_report()
        mark_primary_persisted(error)
    except Exception as recording_error:
        record_secondary(error,recording_error,phase='CONNECTED_REPORT_WRITE',step=step)
    report['error']=project_error(error)
    report['secondary_recording_failures']=report['error'].get('secondary_failures',[])
    print_primary(error)


def _present_task_result(stage08_context, task_id, show_result):
    """Preview owns artifact-backed display; keep its protocol pipe text-free."""
    if stage08_context is not None:
        from config.stage08_regular import is_preview
        if is_preview(stage08_context['scope']):
            return
    show_result(task_id)


def main(*, client, save_target=None, interactive=True, stage04_acceptance=False,
         console_continuation=None, native_scenario=False, owner_scenario=False,
         command_observer=None, stage08_context=None):
    """Persistent sequential informational tasks through the admitted native path."""
    require(type(owner_scenario)is bool and(not owner_scenario or not stage04_acceptance and not native_scenario and console_continuation is None),'console_owner_scenario_scope')
    require(command_observer is None or callable(command_observer),'console_command_observer')
    require(save_target is None,'console_save_not_admitted')
    require(type(stage04_acceptance) is bool,'console_stage04_explicit_flag')
    require(type(native_scenario) is bool and (not native_scenario
        or not stage04_acceptance and console_continuation is None), 'console_native_scenario_explicit_flag')
    require(console_continuation is None or type(console_continuation) is dict
        and stage04_acceptance is False, 'console_continuation_explicit_flag')
    console_transition(PROJECT)
    require(getattr(client,'budget_scope',None)=='console','console_explicit_budget_scope_required')
    from review.transport.model_scope import read_scope_state
    workspace=owned_directory(PROJECT,'workspace/owner_documents')
    require(not workspace.is_relative_to(PROJECT/'review'),'console_exam_workspace_refused')
    for name in ('input','state','output','drs','review'):owned_directory(workspace,name)
    _write_policy(workspace)
    store=TaskStore(workspace,require_existing=console_continuation is not None
        or client.budget._normal_operation is not None)
    controllers={}
    from .normal_session import validate_operation
    operation = validate_operation(PROJECT, client.budget._normal_operation) if client.budget._normal_operation is not None else None
    informational_delta = operation is not None and operation['schema'] in ('radik.normal_operation.v02','radik.normal_operation.v03')
    operation_deadline = getattr(client, '_ordinary_operation_deadline_utc', None) if informational_delta else None
    elapsed_only = False
    if informational_delta and operation_deadline is None:
        from config import stage08_profile
        elapsed_only = stage08_profile.elapsed_only(PROJECT)
        current_stage08 = stage08_profile.current(PROJECT)
        require(elapsed_only and stage08_context is not None
            and current_stage08.owner_admission == stage08_context['scope']
            and current_stage08.owner_admission['owner_operation_id'] == operation['owner_operation_id']
            and current_stage08.selected['profile_ref'] == operation['profile_ref'],
            'console_elapsed_only_stage08_binding')
    require(not informational_delta or elapsed_only or type(operation_deadline) is int
        and operation['opened_at'] < operation_deadline <= operation['opened_at']+7800,
        'console_current_operation_deadline')
    legacy=_legacy_material(workspace)
    active_step='INTERACTIVE_TASK'
    command_sequence=0
    last_round_observation=None
    qualified_experience_result=None

    def read_console(prompt_id, prompt, **details):
        """The human and supervised driver consume the same ordinary input."""
        if command_observer is not None and client.owner_event_sink is not None:
            client.owner_event_sink(dict(kind='STATUS',phase='PERSISTENCE',
                stage='CONSOLE_INPUT_REQUIRED',prompt_id=prompt_id,
                command_sequence=command_sequence+(prompt_id=='command'),
                semantic_progress=False,**details))
        # Keep machine event rows on their own lines even when stdin is a pipe.
        print(prompt,flush=True)
        return input()

    def observe_command(command, status, before, started_wall, started_cpu, error=None):
        """Persist historical evidence before exposing command completion."""
        if command_observer is None:return
        selected_id=store.state['selected_task_id']
        state=store.snapshot()
        snapshots={}
        for task_id,controller in controllers.items():
            snapshots[task_id]=dict(controller.snapshot(),candidate=controller.candidate,
                initial_sources=controller.initial_sources,memory_origin=controller.memory_origin)
        after=client.budget.snapshot()
        value=dict(schema='radik.ordinary.command_observation.v01',
            command_sequence=command_sequence,command=command,status=status,
            process_id=os.getpid(),task_id=selected_id,
            store_state=state,controller_snapshots=snapshots,
            selected_result=store.result(selected_id) if selected_id is not None else None,
            normal_operation_ref=client.budget._normal_operation,
            round_observation=last_round_observation,
            qualified_experience_result=qualified_experience_result,
            ledger_before=before,ledger_after=after,
            ledger_before_sha256=digest(before),ledger_after_sha256=digest(after),
            attempt_delta=len(after['attempts'])-len(before['attempts']),
            error=None if error is None else project_error(error,phase='TASK_EXECUTION',step='INTERACTIVE_TASK'),
            elapsed_wall_ns=time.monotonic_ns()-started_wall,
            elapsed_process_cpu_ns=time.process_time_ns()-started_cpu,
            authority_on_restart='NOT_RESTORED',automatic_retry=False)
        command_observer(value)

    def progress(event):
        preview = getattr(client, '_local_preview', None)
        if preview is not None:
            preview.progress(event)
        if client.owner_event_sink is not None:client.owner_event_sink(event)
        messages={
            'DYNAMIC_INTAKE_ROOT_ACCEPTED':'Task intake accepted. Checking current memory.',
            'PRE_ARCHITECT_BSEP':'Sources and BSEP checked. Next role: Architect.',
            'DYNAMIC_NATIVE_REVIEW_START':'Checking nested native Work and its dependencies.',
            'DYNAMIC_NATIVE_WORK_START':'Running admitted native Work.',
            'DYNAMIC_NATIVE_WORK_RETURN':'Native Work returned. Checking the result.',
            'DYNAMIC_RESULT_ACCEPTED':'Local Root accepted the result. Saving it to memory.',
            'DYNAMIC_MEMORY_WRITEBACK':'Memory write verified by readback.',
            'DYNAMIC_WARM_COMPLETE':'Current memory consumed with zero new model calls.'}
        message=messages.get(event.get('stage'))
        if message is not None:print(message,flush=True)
        elif event.get('stage')=='DYNAMIC_NATIVE_ACTIVITY':
            print('Native Work checks continue.',flush=True)

    def legacy_summary():
        if legacy is None:return None
        return {'selection':'legacy','profile':'HISTORICAL_TWO_DOCUMENT_COMPARE',
            'accepted_at':legacy['accepted_at'],'valid_to':legacy['valid_to'],
            'time_state':'EXPIRED' if int(time.time())>=legacy['valid_to'] else 'HISTORICAL_REQUIRES_FRESH_VALIDATION',
            'reuse_state':'DISTINCT_PROFILE_CRITERION_POLICY_NOT_ADAPTED',
            'authority_on_restart':'NOT_RESTORED'}
    if stage08_context is None:
        print('Radik compares, explains and verifies using 1–4 permitted UTF-8 documents. Commands include task <text>, queue, select <id>, clarify, run, run-memory, continue, cancel, result, memory, status, settings and exit. Run starts one bounded round. Run-memory uses eligible memory without a model. Compare accepts two documents. SAVE is disabled.',flush=True)

    def selected(argument=''):
        task_id=argument or store.state['selected_task_id']
        require(task_id in store.state['tasks'],'console_task_selection_required')
        return task_id

    def read_sources(count):
        require(type(count) is int and 1<=count<=4,'console_source_count')
        source_ids=[]
        for index in range(count):
            name=read_console('source_path','Path to document '+str(index+1)+': ',source_index=index+1).strip()
            raw=_document_bytes(name)
            key=str(Path(name).expanduser().absolute())
            source_ids.append(store.register_source(key,Path(key).name,raw))
        require(len(set(source_ids))==len(source_ids),'console_duplicate_source')
        return tuple(source_ids)

    def show_result(task_id):
        if task_id=='legacy':
            require(legacy is not None,'console_legacy_result_unavailable')
            print(legacy['content'],flush=True)
            print('Historical result from a prior profile. A new task requires fresh source and memory checks.',flush=True)
            return
        accepted=store.result(task_id)
        if accepted is None:print('This task has no accepted result yet.',flush=True)
        else:
            print(accepted['content'],flush=True)
            print('Stored result. Freshness, sources and local Root are rechecked at use. SAVE is disabled.',flush=True)

    def run_task(task_id, condition=None, *, require_memory=False, operation_action=None, source_update=False,
            prepare_continuation=True, quote_correction=None, cart_correction=None, home_correction=None):
        nonlocal active_step,last_round_observation
        require(type(prepare_continuation) is bool, 'console_continuation_preparation_flag')
        if native_scenario:active_step=report.get('current_step','INTERACTIVE_TASK')
        from .dynamic_native import DynamicDocumentController, DynamicAcceptedResult
        spec=store.spec(task_id)
        preview = getattr(client, '_local_preview', None)
        growth = spec.topic=='local_affine_growth'
        bank_task=spec.topic=='bank_merchant_fee_preview_v02'
        if bank_task:
            from . import bank_tariff_case as bank_case
            require(preview is not None and bank_case.admitted(preview.project) and condition is None and not source_update
                    and not require_memory and not prepare_continuation,'bank_preview_runtime_scope')
        file_task=spec.topic=='green_file_investigation_v01'
        if file_task:
            from . import green_file_case
            require(preview is not None and green_file_case.approved(preview.project) and not source_update and
                    not require_memory and not prepare_continuation and condition is None, 'green_file_runtime_scope')
        from . import pilot_station_evidence as station_evidence
        station = spec.topic in station_evidence.STATION_MODES.values()
        shift_station = spec.topic == station_evidence.SHIFT_TOPIC
        connected_station = shift_station or spec.topic == station_evidence.CONNECTED_TOPIC
        if station:
            station_mode = station_evidence.SHIFT_MODE if shift_station else station_evidence.CONNECTED_MODE if connected_station else station_evidence.MODE
            station_approved = station_evidence.approved
            require(preview is not None and station_approved(preview.project) and not source_update
                and condition is None and not require_memory and not prepare_continuation, 'station_runtime_scope')
        if growth:
            from .pilot_growth_evidence import MODE as growth_mode, approved
            require(preview is not None and approved(preview.project) and not source_update
                and condition is None and not require_memory and not prepare_continuation,'local_growth_runtime_scope')
        reader=store.source_reader(spec) if preview is None else store.source_reader(spec,
            expected_sources=preview.source_bindings(task_id),
            expected_submission=(json.loads(preview.submission_refs[task_id]), preview.submissions[task_id]))
        require(type(source_update) is bool and (not source_update or informational_delta and condition is None
            and not require_memory and task_id in controllers), 'console_source_successor_live_controller_required')
        sources=store.prepare_round_sources(spec) if condition is None and client.budget._normal_operation is not None else reader()
        if preview is not None:preview.check_sources(task_id, sources)
        from . import shared_cart_correction as cart
        approved_cart = (cart.cart_input(preview.project, spec.goal, spec.profile, spec.criterion,
            [source['text'].encode() for source in sources]) if preview is not None else None)
        require(cart_correction is None or approved_cart is not None, 'cart_correction_allowance_required')
        if approved_cart is not None:
            row = store.state['tasks'][task_id]
            require(condition is None and not require_memory and not source_update and not prepare_continuation
                    and spec.topic == approved_cart['use'] and spec.predecessor_task_id is spec.supplied_candidate is None,
                    'cart_ordinary_explain_only')
            if cart_correction is None:
                require(not cart.starts(row), 'cart_correction_explicit_continuation_required')
            else:
                _, checked, _ = cart.pending(preview, task_id)
                require(cart_correction == checked, 'cart_correction_feedback_changed')
                preview.check_route_budget(3)
        if home_correction is not None:
            from . import home_claims
            require(preview is not None and not prepare_continuation and spec.topic=='local_informational'
                    and condition is None and not require_memory and not source_update and
                    home_claims.correction_ready(preview, task_id, home_correction), 'home_correction_scope')
            preview.check_route_budget(3)
        transition=None
        if source_update:
            graph=controllers[task_id].plan_source_successor(sources)
            transition=store.stage_source_successor(task_id,sources,affected_graph=graph)
        store.check_dispatch_sources(task_id,sources,source_transition=transition)
        dependencies={'meaning_key':meaning_key(spec,sources),
            'sources':[{key:row[key] for key in ('source_ref','revision','sha256')} for row in sources]}
        prepared_route = None
        from . import route_pair_account as paired
        paired_mode=None
        if preview is not None and getattr(client.budget,'_pilot_genesis',None) is not None and paired.active(preview.project):
            require(not (growth or station or file_task or bank_task or cart_correction or home_correction
                        or source_update or require_memory or condition or prepare_continuation or approved_cart)
                    and spec.topic=='local_informational' and informational_delta,'pair_fresh_only')
            key=paired.expected(preview.project,paired.live(preview.project))
            paired_mode=paired.MODES['D' if key==paired.pref.DIRECT else 'T']
        direct=paired_mode==paired.MODES['D']
        if (not (growth or station or file_task or bank_task) and cart_correction is None and home_correction is None
                and getattr(client.budget, '_pilot_genesis', None) is not None and condition is None and not source_update):
            controller=DynamicDocumentController(workspace,client,task_spec=spec,source_reader=reader,
                policy_reader=_information_policy_reader(workspace,informational_valid_to(int(time.time())),informational_delta=informational_delta),
                on_event=progress,informational_delta=informational_delta,operation_deadline=operation_deadline)
            controllers[task_id]=controller
            controller.comparison_fresh=bool(paired_mode)
            prepared_route=controller.prepare_memory_route(require_memory=require_memory)
            if approved_cart is not None:
                require(not prepared_route.memory_only, 'cart_fresh_checked_round_required')
                controller.cart_first_pass = True
            if preview is not None:preview.check_route_budget(1 if direct else 0 if prepared_route.memory_only else 3)
        memory_only = require_memory or prepared_route is not None and prepared_route.memory_only
        if condition is not None:
            require(task_id in controllers,'console_continuation_requires_current_native_result')
        operation_round=client.budget.begin_task_round(task_id=task_id,profile=spec.profile,
            task_spec_sha256=digest(spec.plain()),dependencies_sha256=digest(dependencies),
            max_attempts=1 if direct else 2 if bank_task else 3 if shift_station else 1 if connected_station else 0 if growth or station or memory_only or condition is not None else 3,
            operation_action=operation_action,
            mode=(paired_mode if paired_mode else bank_case.MODE if bank_task else green_file_case.MODE if file_task else station_mode if station else growth_mode if growth else 'INFORMATIONAL_DELTA' if source_update else 'NATIVE_CONTINUE' if condition is not None else 'MEMORY_ONLY' if memory_only else 'COLD')
                if client.budget._normal_operation is not None else None,
            source_successor_ref=transition.staged_ref if transition is not None else None)
        last_round_observation=dict(task_id=task_id,binding=operation_round,
            started=False,outcome_status=None,closure=None)
        started=False;primary_error=None;previous_result=None
        try:
            if transition is not None:
                from .source_successor import advance
                advance(store,transition,'ROUND_LINKED',round_binding=operation_round)
            previous_result=store.result(task_id)
            store.begin(task_id,sources,operation_round=operation_round,source_transition=transition);started=True
            last_round_observation['started']=True
            if direct:
                from . import route_pair_result
                result=route_pair_result.run(controller,spec,sources,client)
                store.complete(task_id,result)
                last_round_observation['outcome_status']='COMPLETED'
                return result
            if bank_task:
                from . import pilot_sessions
                from .pilot_state import basis
                from .dynamic_roles import DynamicRoleRun
                def fresh_bank_sources():
                    pilot_sessions.validate_current_round(preview.project,operation_round,for_dispatch=True)
                    return reader()
                from config.pilot_genesis import personal_policy
                policy=basis(preview.project,require_current=True)['policy']
                until=informational_valid_to(int(time.time())) if personal_policy(policy) else policy['expires_at']
                controller=DynamicDocumentController(workspace,client,task_spec=spec,source_reader=fresh_bank_sources,
                    on_event=progress,policy_reader=_information_policy_reader(workspace,until,informational_delta=True),
                    informational_delta=True,operation_deadline=operation_deadline)
                controllers[task_id]=controller
                controller.admit_intake()
                role_run=DynamicRoleRun(controller,spec,sources)
                controller.role_run=role_run
                result=bank_case.run(preview,role_run,sources,operation_round,fresh_bank_sources)
                if result.get('status')=='WAITING_FOR_OWNER_AFTER_TWO_REFUSALS':
                    store.fail(task_id)
                    last_round_observation['outcome_status']='FAILED'
                else:
                    store.complete(task_id,result)
                    last_round_observation['outcome_status']='COMPLETED'
                return result
            if file_task:
                from . import pilot_sessions,green_file_work,green_file_revision
                from . import green_quote
                if green_quote.is_quote(sources):
                    from . import green_quote_work
                from .dynamic_roles import DynamicRoleRun
                from .pilot_state import basis
                preview.emit({'stage':'GREEN_FILE_CALLBACKS'})
                def current_file_sources():
                    pilot_sessions.validate_current_round(preview.project,operation_round,for_dispatch=True)
                    return reader()
                from config.pilot_genesis import personal_policy
                policy=basis(preview.project,require_current=True)['policy']
                until=informational_valid_to(int(time.time()), *(() if personal_policy(policy) else (policy['expires_at'],)))
                controller=DynamicDocumentController(workspace,client,task_spec=spec,source_reader=current_file_sources,
                    on_event=progress,policy_reader=_information_policy_reader(workspace,until,informational_delta=True),
                    informational_delta=True,operation_deadline=operation_deadline)
                controllers[task_id]=controller
                if quote_correction is not None:controller.quote_correction=canonical(quote_correction)
                controller.admit_intake()
                role_run=DynamicRoleRun(controller,spec,sources)
                controller.role_run=role_run
                result=green_file_case.run_case(preview,role_run,sources,operation_round,store)
                if result.get('status')=='GREEN_FILE_PROPOSAL_REFUSED':
                    store.fail(task_id);last_round_observation['outcome_status']='FAILED'
                else:
                    store.complete(task_id,result);last_round_observation['outcome_status']='COMPLETED'
                return result
            if not (growth or station):
                print('Step '+active_step+': checking sources and memory, then Orchestrator if needed, followed by native Work and local Root.',flush=True)
            if station:
                from . import pilot_sessions, pilot_station
                def current_station_sources():
                    if shift_station:
                        preview.check_station_shift(task_id)
                    pilot_sessions.validate_current_round(preview.project, operation_round, for_dispatch=True)
                    return reader()
                role_run = None
                if connected_station:
                    if shift_station:
                        from . import station_shift_case, station_shift_cells, station_shift_grant, station_shift_memory, station_shift_trace, station_shift_checkpoint, station_shift_refresh
                        preview.emit({'stage':'LOCAL_SHIFT_CALLBACKS'})
                    from .dynamic_roles import DynamicRoleRun
                    from .pilot_state import basis
                    station_policy = basis(preview.project, require_current=True)['policy']
                    from config.pilot_genesis import exhibition_policy, personal_policy
                    owner_timed = shift_station and exhibition_policy(station_policy)
                    valid_to = station_policy['expires_at'] if owner_timed else informational_valid_to(
                        int(time.time()), *(() if personal_policy(station_policy) else (station_policy['expires_at'],)))
                    controller = DynamicDocumentController(workspace, client, task_spec=spec,
                        source_reader=current_station_sources, on_event=progress,
                        policy_reader=_information_policy_reader(workspace, valid_to, informational_delta=True),
                        operation_deadline=operation_deadline)
                    controllers[task_id] = controller
                    if shift_station:
                        controller.station_consent_bytes=canonical(preview.shift_grant)
                        controller.station_owner_timed = owner_timed
                    intake = controller.admit_intake()
                    preview.station_admission(task_id, intake['intake_root_ref'])
                    role_run = DynamicRoleRun(controller, spec, sources)
                    controller.role_run=role_run
                    if not shift_station:
                        role = role_run.issue('orchestrator')
                        role_run.consume(role, client.propose(role=role.role, context=role.context,
                            output_schema=json.loads(role.schema_bytes), role_request=role))
                from .station_shift_checkpoint import AccessWait
                from .station_shift_case import UncertainDelivery
                request = (lambda: preview.station_request(task_id)) if connected_station else None
                try:
                    if shift_station:
                        from .station_shift_case import run as station_run, take_role
                        take_role(role_run, 'orchestrator')
                    else:
                        station_run=pilot_station.run
                    accepted = station_run(preview.project, preview.operation, spec, sources,
                        current_station_sources, preview.emit, role_run=role_run, read_request=request)
                except AccessWait as wait:
                    require(shift_station and role_run.stage==2 and wait.role=='critic','station_wait_scope')
                    store.fail(task_id)
                    last_round_observation['outcome_status']='FAILED'
                    return dict(status='STATION_CRITIC_NOT_SENT',task_id=task_id,reason=wait.code,proof_ref=wait.ref)
                except UncertainDelivery as failure:
                    store.fail(task_id)
                    last_round_observation['outcome_status']='FAILED'
                    evidence = dict(status='STATION_DELIVERY_UNKNOWN', task_id=task_id, disposition=failure.disposition)
                    if failure.evidence is not None:
                        from . import pilot_station_queue as queue
                        evidence.update(operation=preview.operation['owner_operation_id'], request=preview.station_claim[0],
                                        reason=failure.evidence['reason'], proposal=failure.evidence)
                        ref = preview.emit('preview_station_refusal', evidence)
                        with queue.opened(preview.project) as db:
                            queue.record_refusal(db, preview.project, evidence, ref)
                    return evidence
                except station_evidence.StationWorkRefusal as refusal:
                    require(connected_station and role_run is not None, 'station_refusal_scope')
                    rejected = shift_station and isinstance(refusal, station_shift_case.CompletedRoleRefusal)
                    advisory = refusal.evidence if rejected else (
                        role_run.station_role_evidence(('orchestrator','architect','critic')[role_run.stage-1])
                        if shift_station else role_run.station_proposal())
                    store.fail(task_id)
                    last_round_observation['outcome_status'] = 'FAILED'
                    deferred = shift_station and isinstance(refusal, station_shift_case.DeferredStationWork)
                    status = 'STATION_WORK_DEFERRED' if deferred else 'STATION_WORK_REFUSED'
                    evidence = dict(status=status, task_id=task_id, reason=str(refusal),
                        proposal=advisory)
                    if rejected:
                        evidence.update(operation=preview.operation['owner_operation_id'], request=preview.station_claim[0])
                    refusal_ref = preview.emit('preview_station_refusal', evidence)
                    if rejected:
                        from . import pilot_station_queue as queue
                        with queue.opened(preview.project) as db:
                            queue.record_refusal(db, preview.project, evidence, refusal_ref)
                    return evidence
                store.complete(task_id, accepted)
                last_round_observation['outcome_status'] = 'COMPLETED'
                if shift_station:
                    from .station_shift_memory import remember
                    remember(preview.project,accepted)
                return accepted
            if growth:
                print('Checking typed material, local Root and native Work. No model call.',flush=True)
                from . import pilot_sessions
                def current_growth_sources():
                    pilot_sessions.validate_current_round(preview.project,operation_round,for_dispatch=True)
                    return reader()
                accepted=preview.run_growth(spec,sources,current_growth_sources)
                store.complete(task_id,accepted)
                last_round_observation['outcome_status']='COMPLETED'
                return accepted
            if source_update:
                controller=controllers[task_id]
                outcome=controller.update_sources(sources,store=store,source_transition=transition)
            elif condition is None:
                if prepared_route is None:
                    controller=DynamicDocumentController(workspace,client,task_spec=spec,source_reader=reader,
                        policy_reader=_information_policy_reader(workspace,informational_valid_to(int(time.time())),informational_delta=informational_delta),
                        on_event=progress,informational_delta=informational_delta,operation_deadline=operation_deadline)
                    controllers[task_id]=controller
                    if home_correction is not None:
                        prepared_route=controller.prepare_memory_route(require_memory=False)
                        require(not prepared_route.memory_only, 'home_correction_fresh_round_required')
                        controller.home_correction=canonical(home_correction)
                    if cart_correction is not None:
                        # The live reader admits RUNNING only. Prepare the
                        # corrective controller after the durable round start.
                        prepared_route=controller.prepare_memory_route(require_memory=False)
                        require(not prepared_route.memory_only, 'cart_fresh_checked_round_required')
                        controller.cart_correction=canonical(cart_correction)
                try:
                    outcome=controller.run(require_memory=memory_only,prepared_route=prepared_route)
                except cart.ReviseCart as refusal:
                    require(approved_cart is not None and cart_correction is None, 'cart_correction_scope')
                    retained = cart.retain(preview, task_id, operation_round, refusal)
                    store.fail(task_id)
                    last_round_observation['outcome_status'] = 'FAILED'
                    return retained
                except ValueError as refusal:
                    from . import home_claims
                    if paired_mode or preview is None or controller.role_run is None or spec.topic!='local_informational':
                        raise
                    retained = home_claims.capture(preview, controller, operation_round, refusal)
                    if retained is None:
                        raise
                    store.fail(task_id)
                    last_round_observation['outcome_status']='FAILED'
                    return dict(status='HOME_INCOMPLETE_PRODUCT', feedback=retained)
            else:
                outcome=controllers[task_id].revise(condition)
            if getattr(outcome,'status',None)=='EXHAUSTED':
                from .native_authority import plain
                last_round_observation['native_refusal']=plain(outcome)
                last_round_observation['native_refusal_type']=type(outcome).__module__+'.'+type(outcome).__name__
                store.fail(task_id)
                last_round_observation['outcome_status']='EXHAUSTED'
                print('The continuation budget is exhausted. The previous result remains in history.',flush=True)
                return outcome
            accepted=outcome.plain
            store.complete(task_id,accepted)
            if prepare_continuation and informational_delta and not source_update and condition is None and controller.memory_origin is None:
                controller.prepare_source_continuation()
            _present_task_result(stage08_context, task_id, show_result)
            last_round_observation['outcome_status']='COMPLETED'
            return outcome
        except BaseException as error:
            primary_error=error
            observe_failure(error,phase='TASK_EXECUTION',step=active_step)
            if started and store.state['active_task_id']==task_id:
                controller=controllers.get(task_id)
                accepted=getattr(controller,'accepted',None)
                try:
                    if type(accepted) is DynamicAcceptedResult and accepted.plain != previous_result:
                        store.complete(task_id,accepted.plain,late_failure=True)
                    else:store.fail(task_id)
                except Exception as history_error:
                    record_secondary(error,history_error,phase='TASK_HISTORY_WRITE',step=active_step)
            raise
        finally:
            try:
                if not started and informational_delta:
                    closed=client.budget.abort_task_round_before_start()
                else:closed=client.budget.end_task_round()
                last_round_observation['closure']=closed
            except Exception as closing_error:
                if primary_error is None:
                    observe_failure(closing_error,phase='TASK_ROUND_CLOSE',step=active_step)
                    raise
                record_secondary(primary_error,closing_error,phase='TASK_ROUND_CLOSE',step=active_step)

    if stage08_context is not None:
        from config.stage08_regular import is_preview
        if is_preview(stage08_context['scope']):
            require(informational_delta and elapsed_only and not owner_scenario
                and not native_scenario and not stage04_acceptance and console_continuation is None,
                'preview_canonical_runtime_scope')
            from .local_interactive_preview import PreviewSession
            preview = PreviewSession(project=PROJECT, client=client, operation=operation,
                scope=stage08_context['scope'], emit=stage08_context['emit'], store=store,
                run_task=run_task, controllers=controllers, cockpit=stage08_context.get("cockpit",False))
            client._local_preview = preview
            return preview.run()
        from .stage08_session import Stage08Session
        require(not owner_scenario and not stage04_acceptance and not native_scenario
            and console_continuation is None and informational_delta, 'stage08_runtime_scope')
        session = Stage08Session(project=PROJECT, client=client, operation=operation,
            scope=stage08_context['scope'], emit=stage08_context['emit'], store=store,
            run_task=run_task, controllers=controllers)
        return session.run()

    if owner_scenario:
        require(informational_delta,'console_owner_scenario_v02_required')
        from .owner_scenario import ScenarioReportWriter,run_owner_scenario
        writer=ScenarioReportWriter(PROJECT,operation['run_id'])
        client.last_stage04_result_path=writer.relative
        run_owner_scenario(store=store,run_task=run_task,controllers=controllers,client=client,
            operation=operation,report_sink=writer.write,event_sink=client.owner_event_sink)
        return 0

    if stage04_acceptance or console_continuation is not None:
        # Explicit owner action uses the same store, readers, task rounds and
        # native controller as manual tasks. These texts are fictional evidence.
        active_step='SETUP';active_phase='CONNECTED_SETUP'
        operation=client.budget._console_operation
        continuation_context=None
        if console_continuation is not None:
            continuation_context=store.console_continuation_context(PROJECT,console_continuation)
            require(all(continuation_context[key]==operation[key]
                for key in ('owner_operation_id','run_id')), 'console_continuation_operation_binding')
        report_relative='workspace/owner_documents/review/stage04_actual_runs/'+operation['run_id']+'.json'
        report_path=PROJECT/report_relative
        require(not report_path.exists() and not report_path.is_symlink(),'console_stage04_no_uncertain_retry')
        report_path.parent.mkdir(parents=True,exist_ok=True)
        report={'schema':'radik.stage04.actual_connected_result.v01',
            'owner_operation_id':operation['owner_operation_id'],'run_id':operation['run_id'],
            'status':'STARTED','fictional_domains':['support','delivery_returns'],
            'native_E_status':'BLOCKED_INFORMATIONAL_ACTION_PACKET_UNAVAILABLE',
            'selective_delta_accepted':False,'external_effects':0,'steps':[],
            'ledger_before':client.budget.scope_status(),
            'transport_directory':client.observation_directory,'current_phase':active_phase,
            'current_step':active_step,'automatic_retry':False}
        if continuation_context is not None:
            report['console_continuation']=continuation_context
            report['task_ids']=dict(continuation_context['task_ids'])
        def write_report():
            pending=report_path.with_suffix('.pending')
            try:
                require(not pending.exists() and not pending.is_symlink(),'console_stage04_report_pending')
                raw=canonical(report)
                with pending.open('xb') as stream:
                    stream.write(raw);stream.flush();os.fsync(stream.fileno())
                os.replace(pending,report_path)
                parent=os.open(report_path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                try:os.fsync(parent)
                finally:os.close(parent)
                fd=os.open(report_path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                with os.fdopen(fd,'rb') as stream:
                    require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode)
                        and stream.read(len(raw)+1)==raw,'console_stage04_report_readback')
                client.last_stage04_result_path=report_relative
            except BaseException as recording_error:
                observe_failure(recording_error,phase='CONNECTED_REPORT_WRITE',step=active_step)
                raise
        try:
            write_report()
            if continuation_context is not None:
                prepared=store.prepare_console_continuation(PROJECT,console_continuation)
                require(prepared==continuation_context,'console_continuation_task_binding')
                a,b,c=(prepared['task_ids'][key] for key in ('a','b','c'))
                report['console_continuation']['failed_first_action_requeued_once']=True
                report['console_continuation']['historical_rounds_preserved']=True
            else:
                source_a=store.register_source('stage04:fiction:support:a','fiction_support_a.txt',
                    b'Fictional Service A: replies within one day. Support is available 08:00-16:00. Urgent requests use telephone.\n')
                source_b=store.register_source('stage04:fiction:support:b','fiction_support_b.txt',
                    b'Fictional Service B: replies within two days. Support is available 09:00-17:00. Urgent requests use chat except on holidays.\n')
                source_c=store.register_source('stage04:fiction:delivery:terms','fiction_delivery_terms.txt',
                    b'Fictional Store C: delivery takes three working days. Returns are accepted within fourteen days unless the sealed item was opened. Return postage is not specified.\n')
                a=store.create(goal='Compare the support conditions of the two fictional services.',
                    source_ids=(source_a,source_b),profile='compare',criterion='Compare response times, hours, conditions and exceptions.',topic='support_conditions')
                b=store.create(goal='Explain the delivery and return conditions of the fictional store.',
                    source_ids=(source_c,),profile='explain',criterion='Explain delivery, return conditions, exceptions and unknown charges.',topic='delivery_returns',predecessor_task_id=a)
                c=store.create(goal='Verify the proposed answer about the fictional store.',source_ids=(source_c,),
                    profile='verify',criterion='Check each assertion against the source and preserve uncertainty.',
                    topic='delivery_returns',supplied_candidate='Returns are always accepted within fourteen days, including opened sealed items, and return postage is free.',predecessor_task_id=b)
            report['task_ids']={'a':a,'b':b,'c':c}
            task_actions={'A_COLD':a,'B_COLD':b,'A_CURRENT_MEMORY':a,'C_VERIFY':c}
            action_ids=['A_COLD','B_COLD','A_CURRENT_MEMORY','C_VERIFY']
            if continuation_context is not None and 'proposal_ref' in continuation_context:
                action_ids=continuation_context['operation_actions']
                require(type(action_ids)is list and 1<=len(action_ids)<=4
                    and len(action_ids)==len(set(action_ids)) and all(label in task_actions for label in action_ids),
                    'console_continuation_action_scope')
            for label in action_ids:
                task_id=task_actions[label]
                active_step=label;active_phase='TASK_EXECUTION'
                report.update(current_phase=active_phase,current_step=active_step)
                print('Connected scenario: '+label+'.',flush=True)
                store.select(task_id);before=len(client.budget.snapshot()['attempts'])
                run_task(task_id,require_memory=label=='A_CURRENT_MEMORY',
                    operation_action=label if continuation_context is not None and 'proposal_ref' in continuation_context else None)
                accepted=store.result(task_id)
                require(type(accepted) is dict,'console_stage04_actual_result_required')
                after=len(client.budget.snapshot()['attempts'])
                report['steps'].append({'step':label,'task_id':task_id,'new_turn_attempts':after-before,
                    'accepted_result':accepted,'native_snapshot':controllers[task_id].snapshot()})
                if label=='A_CURRENT_MEMORY':require(after==before,'console_stage04_current_memory_miss_no_retry')
                write_report()
            report.update(status='CONNECTED_INFORMATIONAL_OBSERVATIONS_COMPLETE_E_BLOCKED',
                ledger_after=client.budget.scope_status(),authority_on_restart='NOT_RESTORED')
            write_report()
        except BaseException as error:
            _record_connected_failure(report,error,phase=active_phase,step=active_step,
                budget=client.budget,controllers=controllers,write_report=write_report)
            raise
        active_phase='RETURN_PUBLICATION';active_step='REPORT'
        report.update(current_phase=active_phase,current_step=active_step)
        print('Informational results saved. Assembling and verifying the report.',flush=True)
        try:
            from review.package_direct_plan_return import publish_stage04_owner_result
            delivery=publish_stage04_owner_result(PROJECT,report_relative,client.observation_directory)
        except BaseException as error:
            _record_connected_failure(report,error,phase=active_phase,step=active_step,
                budget=client.budget,controllers=controllers,write_report=write_report)
            raise
        client.last_stage04_return=delivery
        print('Connected informational scenario finished. Report: '+delivery['report_status']+'. The recovery scope closed. Use --console for a regular session. The public NO_EFFECTS contract blocks native G2-E.',flush=True)
        return 0

    if native_scenario:
        from .stage04_native_scenario import run_native_scenario
        operation=client.budget._console_operation
        selected_id=store.state['selected_task_id']
        if selected_id not in store.state['tasks'] or len(store.spec(selected_id).source_ids)<2:
            candidates=[task_id for task_id in store.state['queue']
                if store.state['tasks'][task_id]['spec'] is not None
                and store.spec(task_id).profile=='compare' and len(store.spec(task_id).source_ids)>=2]
            selected_id=candidates[-1] if candidates else None
        require(selected_id in store.state['tasks'],'console_native_scenario_sources_required')
        source_ids=store.spec(selected_id).source_ids
        require(len(source_ids)>=2,'console_native_scenario_sources_required')
        active_step='SETUP';active_phase='CONNECTED_SETUP'
        report_relative='workspace/owner_documents/review/stage04_actual_runs/'+operation['run_id']+'.json'
        report_path=PROJECT/report_relative
        require(not report_path.exists() and not report_path.is_symlink(),'console_stage04_no_uncertain_retry')
        report_path.parent.mkdir(parents=True,exist_ok=True)
        report={'schema':'radik.stage04.native_scenario_result.v01','status':'STARTED',
            **operation,'steps':[],'external_effects':0,'automatic_retry':False,
            'transport_directory':client.observation_directory,'current_phase':active_phase,'current_step':active_step}
        def write_native_report(snapshot=None):
            nonlocal active_phase,active_step
            if snapshot is not None:report.update(snapshot)
            active_phase=report.get('current_phase') if report.get('current_phase') in PHASES else 'UNKNOWN'
            active_step=report.get('current_step') if report.get('current_step') in STEPS else 'UNKNOWN'
            report.update(owner_operation_id=operation['owner_operation_id'],run_id=operation['run_id'],
                transport_directory=client.observation_directory,automatic_retry=False)
            pending=report_path.with_suffix('.pending')
            require(not pending.exists() and not pending.is_symlink(),'console_stage04_report_pending')
            raw=canonical(report)
            with pending.open('xb') as stream:
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
            os.replace(pending,report_path)
            parent=os.open(report_path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(parent)
            finally:os.close(parent)
            require(report_path.read_bytes()==raw,'console_stage04_report_readback')
            client.last_stage04_result_path=report_relative
        try:
            write_native_report()
            active_step='INTERACTIVE_TASK';active_phase='TASK_EXECUTION'
            result=run_native_scenario(store=store,run_task=run_task,controllers=controllers,
                source_ids=source_ids,owner_operation_id=operation['owner_operation_id'],
                run_id=operation['run_id'],client=client,report_sink=write_native_report)
            write_native_report(result)
            active_phase='RETURN_PUBLICATION';active_step='REPORT'
            from review.package_direct_plan_return import publish_stage04_owner_result
            delivery=publish_stage04_owner_result(PROJECT,report_relative,client.observation_directory)
            client.last_stage04_return=delivery
            print('Native scenario observations saved. Report: '+delivery['report_status']+
                '. The ordinary session remains open. New tasks require input.',flush=True)
        except BaseException as error:
            if active_phase!='RETURN_PUBLICATION':
                safe=project_error(error,phase=report.get('current_phase',active_phase),
                    step=report.get('current_step',active_step))
                active_phase,active_step=safe['phase'],safe['step']
            _record_connected_failure(report,error,phase=active_phase,step=active_step,
                budget=client.budget,controllers=controllers,write_report=write_native_report)
            raise
        active_step='INTERACTIVE_TASK'
    if not interactive:return 0

    observe_command('ready','READY',client.budget.snapshot(),time.monotonic_ns(),time.process_time_ns())
    while True:
        try:
            line=read_console('command','Command: ').strip()
            command,_,argument=line.partition(' ')
            command=command.lower();argument=argument.strip()
        except EOFError:return 0
        command_sequence+=1
        before=client.budget.snapshot();prior_count=len(before['attempts'])
        started_wall=time.monotonic_ns();started_cpu=time.process_time_ns()
        last_round_observation=None
        command_status='COMPLETED';command_error=None
        try:
            if command in ('exit','quit','\N{CYRILLIC SMALL LETTER VE}\N{CYRILLIC SMALL LETTER YERU}\N{CYRILLIC SMALL LETTER HA}\N{CYRILLIC SMALL LETTER O}\N{CYRILLIC SMALL LETTER DE}'):
                command_status='EXIT'
                return 0
            if command=='compare':
                task_id=store.create(goal=GOAL,source_ids=read_sources(2),profile='compare',criterion=CRITERION,
                    topic='support_conditions')
                print('Task '+task_id,flush=True)
                run_task(task_id)
            elif command in ('task','\N{CYRILLIC SMALL LETTER ZE}\N{CYRILLIC SMALL LETTER A}\N{CYRILLIC SMALL LETTER DE}\N{CYRILLIC SMALL LETTER A}\N{CYRILLIC SMALL LETTER CHE}\N{CYRILLIC SMALL LETTER A}'):
                goal=argument or read_console('task_goal','Describe the informational task: ').strip()
                profile=classify_intent(goal)
                source_ids=read_sources(int(read_console('source_count','Number of permitted documents [1–4]: ').strip()))
                criterion=read_console('criterion','Criterion or conditions for the answer: ').strip() or None
                candidate=read_console('candidate','Proposed answer to verify: ').strip() if profile=='verify' else None
                task_id=store.create(goal=goal,source_ids=source_ids,profile=profile,criterion=criterion,
                    supplied_candidate=candidate or None,predecessor_task_id=store.state['selected_task_id'])
                print('Task '+task_id+'; '+store.state['tasks'][task_id]['status'],flush=True)
            elif command in ('queue','tasks'):
                print(json.dumps({'selected_task_id':store.state['selected_task_id'],
                    'historical_result':legacy_summary(),
                    'tasks':[{'task_id':task_id,'status':store.state['tasks'][task_id]['status'],
                        'profile':store.state['tasks'][task_id]['draft']['profile'],
                        'results':len(store.state['tasks'][task_id]['results'])}
                        for task_id in store.state['queue']]},ensure_ascii=False),flush=True)
            elif command=='select':
                store.select(selected(argument))
                print('Selected task '+store.state['selected_task_id'],flush=True)
            elif command=='clarify':
                task_id=selected(argument)
                row=store.state['tasks'][task_id]
                require(row['status'] in ('CLARIFICATION_REQUIRED','QUEUED','INTERRUPTED'),
                    'console_completed_clarification_requires_continuation')
                profile=read_console('task_profile','Profile [compare/explain/verify]: ').strip().lower()
                criterion=read_console('criterion','Criterion or conditions for the answer: ').strip()
                candidate=read_console('candidate','Proposed answer to verify: ').strip() if profile=='verify' else None
                store.clarify(task_id,{'profile':profile,'criterion':criterion,'supplied_candidate':candidate})
                print('Refinement saved. Task ready to run.',flush=True)
            elif command=='experience':
                require(not argument and informational_delta, 'qualified_experience_ordinary_scope')
                from .qualified_experience_scenario import run as run_experience
                prior_step=active_step
                active_step='STAGE05_EXPERIENCE'
                try:
                    qualified_experience_result=run_experience(store=store,run_task=run_task,
                        controllers=controllers,client=client,operation=operation,
                        event_sink=client.owner_event_sink)
                finally:
                    active_step=prior_step
                print('Stage 5 scenario completed; independent actual review is required.',flush=True)
            elif command=='run':run_task(selected(argument))
            elif command=='run-memory':run_task(selected(argument),require_memory=True)
            elif command=='continue':
                task_id=selected(argument)
                if task_id not in controllers:
                    command_status='REFUSED_NO_CURRENT_CONTROLLER'
                    print('Continuation requires a current native result in this process. Select the task and run it to check sources and memory.',flush=True)
                else:
                    kinds={'conditions':'focus_conditions','exceptions':'focus_exceptions','unknowns':'review_unknowns'}
                    kind=read_console('continue_kind','Refinement [conditions/exceptions/unknowns]: ').strip().lower()
                    require(kind in kinds,'console_continuation_condition')
                    indexes=read_console('continue_indexes','Comma-separated evidence numbers starting at 1 (Enter for all): ').strip()
                    claims=controllers[task_id].candidate['claims']
                    allowed={'conditions':('condition',),'exceptions':('exception',),'unknowns':('unknown','contradiction')}[kind]
                    count=len(claims)
                    chosen=[index for index,claim in enumerate(claims) if claim['kind'] in allowed] if not indexes \
                        else [int(value.strip())-1 for value in indexes.split(',')]
                    require(1<=len(chosen)<=8 and len(set(chosen))==len(chosen)
                        and all(0<=index<count and claims[index]['kind'] in allowed for index in chosen),
                        'console_continuation_claim_indexes')
                    run_task(task_id,{'kind':kinds[kind],'claim_indexes':chosen})
            elif command=='cancel':
                task_id=selected(argument);store.cancel(task_id)
                print('Task cancelled for future runs. Remote cancellation is unconfirmed. Saved results remain in history.',flush=True)
            elif command=='result':
                show_result('legacy' if argument=='legacy' or not argument
                    and store.state['selected_task_id'] is None and legacy is not None else selected(argument))
            elif command=='memory':
                task_id=selected(argument)
                controller=controllers.get(task_id)
                events=controller.memory.events if controller is not None else []
                print(json.dumps({'task_id':task_id,'memory_events':events,
                    'retained_results':len(store.state['tasks'][task_id]['results']),
                    'authority_on_restart':'NOT_RESTORED'},ensure_ascii=False),flush=True)
            elif command=='status':
                print(json.dumps({'profile':'DYNAMIC_INFORMATIONAL_TASKS_NO_EFFECTS',
                    'exam_budget':read_scope_state(PROJECT,'exam'),
                    'console_budget':read_scope_state(PROJECT,'console'),
                    'model_settings':client.budget.current_model_settings(),
                    'selected_task_id':store.state['selected_task_id'],
                    'active_task_id':store.state['active_task_id'],
                    'task_count':len(store.state['tasks']),
                    'historical_result':legacy_summary(),
                    'save_allowed':False,'workspace':'workspace/owner_documents'},ensure_ascii=False),flush=True)
            elif command=='settings':
                parts=argument.split()
                if not parts:print(json.dumps(client.budget.current_model_settings(),ensure_ascii=False),flush=True)
                else:
                    require(len(parts)==2,'console_settings_arguments')
                    print(json.dumps(client.budget.configure_console(model=parts[0],effort=parts[1]),ensure_ascii=False),flush=True)
            elif command=='update':
                task_id=selected(argument)
                require(informational_delta and task_id in controllers,'console_source_successor_live_controller_required')
                spec=store.spec(task_id)
                source_id=read_console('update_source','Approved source ID to update: ').strip()
                require(source_id in spec.source_ids,'console_source_successor_scope')
                source_path=read_console('update_path','Current UTF-8 source path: ').strip()
                raw=_document_bytes(source_path)
                registered=store.state['sources'][source_id]
                # Updating approved bytes preserves the logical identity. The
                # source-successor journal and fresh O/A/C authorize its use.
                logical=Path(source_path).expanduser().absolute()
                actual='radik:source:'+digest(str(logical).encode('utf-8'))[:32]
                require(actual==source_id,'console_source_successor_logical_identity')
                require(store.register_source(str(logical),registered['label'],raw)==source_id,
                    'console_source_successor_logical_identity')
                run_task(task_id,source_update=True)
            elif command=='save':
                command_status='REFUSED_SAVE'
                print('SAVE is disabled for the informational profile.',flush=True)
            else:
                command_status='UNKNOWN_COMMAND'
                print('Unknown command.',flush=True)
        except BaseException as error:
            command_error=error;command_status='REFUSED'
            observe_failure(error,phase='TASK_EXECUTION',step='INTERACTIVE_TASK')
            print_primary(error)
            if not isinstance(error,(ValueError,OSError,UnicodeError,EOFError)):raise
            # Failed/unknown inference cannot restart from the menu.
            ledger=client.budget.snapshot()
            if ledger['active_attempt_id'] is not None or len(ledger['attempts'])!=prior_count:
                client._runtime_primary_error=error
                return 2
        finally:
            if command_error is None and last_round_observation is not None:
                command_status=last_round_observation['outcome_status'] or command_status
            try:
                observe_command(command,command_status,before,started_wall,started_cpu,command_error)
                if command_error is not None and command_observer is not None:
                    mark_primary_persisted(command_error)
            except BaseException as recording_error:
                if command_error is None:raise
                record_secondary(command_error,recording_error,phase='CONNECTED_REPORT_WRITE',step='INTERACTIVE_TASK')
                raise command_error
