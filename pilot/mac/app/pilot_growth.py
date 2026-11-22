"""Task-scoped integer contributions through the unchanged public Work and PURE APIs."""
from dataclasses import replace
from datetime import datetime, timezone
import time

from config import stage08_profile
from hedgehog import action_commit_packet_v02 as action
from hedgehog import capability_admission_v01 as pure
from hedgehog import capability_memory_binding_v01 as memory
from hedgehog import work_execution_host_v01 as hosts
from hedgehog.drs import LocalDRS
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall
from hedgehog.kernel import work_composition_v01 as work
from . import native_authority as authority, pure_capability_work as inherited
from .contracts import digest, require

from .pilot_growth_evidence import MODE, TOPIC, RESULT, CONTRACT, approved, parse_material, statement

PROVENANCE = 'CONTROLLED_DETERMINISTIC'

def _values(rows):
    return {row.parameter_name:row.value for row in rows}


def _value(name, kind, value):
    return action.build_action_effect_parameter_record_v01(parameter_name=name,value_type=kind,value=value)


def execute_contribution(invocation):
    return (_value('value','INTEGER',_values(invocation.inputs)['amount']),)


def execute_observation(invocation):
    source = _values(invocation.inputs)
    # The admitted reader has no transformation executor. It decides whether
    # the observed representation already satisfies the requested domain.
    return (_value('requires_transform','BOOLEAN',source['raw']),_value('value','INTEGER',source['sample']))


def execute_join(invocation):
    values = _values(invocation.inputs)
    return (_value('total','INTEGER',values['a']+values['b']),)


def validate_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not errors,reason_codes=errors)


def validate_outputs(definition, invocation, output):
    errors=firewall.validate_capability_values_v01(definition.output_fields,output)
    data,observed = _values(invocation.inputs),_values(output)
    if 'amount' in data:
        expected={'value':data['amount']}
    elif 'sample' in data:
        expected={'value':data['sample'],'requires_transform':data['raw']}
    else:
        expected={'total':sum(data.values())}
    if not errors and observed!=expected:
        errors=('local_growth_typed_output_mismatch',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=output,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def _admit(name, inputs, outputs, executor, host_ref):
    funcs=(validate_inputs,validate_outputs,executor)
    code=tuple(hosts.observe_local_capability_code_v01(fn) for fn in funcs)
    def field(key, kind):
        return firewall.build_capability_field_v01(name=key,value_type=kind,required=True,consequential=False,
            minimum=0 if kind=='INTEGER' else None,maximum=(510 if key=='total' else 255) if kind=='INTEGER' else None)
    definition=firewall.build_capability_definition_v01(operation_id='radik.local_growth.'+name,
        version='v01',effect_kind='PURE',business_semantics=None,resource_refs=(),
        input_fields=tuple(field(*x) for x in inputs),output_fields=tuple(field(*x) for x in outputs),
        input_validator_ref=code[0].public_symbol,output_validator_ref=code[1].public_symbol,executor_ref=code[2].public_symbol,
        code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in code))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=validate_inputs,
       output_validator=validate_outputs,executor=executor,catalogue_revision=0,host_instance_ref=host_ref)


class TaskScope:
    def __init__(self, check):
        self.check = check
        self.live = True

    def current(self):
        require(self.live,'local_growth_scope_closed')
        self.check()

    def dispatch(self, program, *, host, context, common, results=()):
        self.current()
        return work.advance_work_program_v01(program,**common,host_map={host.owning_root_id:host},
            continuation_context=context,results=results)

    def close(self):
        self.live = False


def run(project, operation, spec, sources, read_current, emit, *, folder, session_tick):
    """Execute A and B, then revise the same Host task using actual B data."""
    require(approved(project) and spec.topic==TOPIC,'local_growth_profile_not_admitted')
    from .pilot_growth_worker import worker_route

    require(CONTRACT==pure.CONTRACT_VERSION,'local_growth_native_contract')
    material = parse_material(sources)
    source_rows = [{k:row[k] for k in ('source_ref','revision','sha256')} for row in sources]
    binding = dict(goal=spec.goal,criterion=spec.criterion,task_id=spec.task_id,sources=source_rows,
                   operation_id=operation['owner_operation_id'])
    def current():
        stage08_profile.require_eligible(project)
        keys=('source_ref','revision','sha256','text')
        require(tuple(tuple(row[k] for k in keys) for row in read_current())==
                tuple(tuple(row[k] for k in keys) for row in sources),'local_growth_source_changed')
    scope = TaskScope(current)
    try:
        emit({'stage':'LOCAL_GROWTH_CALLBACKS'})
        return execute_bound_task(project,operation,spec,material,binding,scope,emit,folder,session_tick,
            worker_route,tuple(row['text'] for row in sources))
    finally:
        scope.close()


def execute_bound_task(project, operation, spec, material, binding, scope, emit, folder, tick, worker_route, held_text):
    task_id=spec.task_id
    root='root:radik:local-growth:'+operation['owner_operation_id']
    tx='transaction:'+task_id
    host_ref='host:'+root
    catalogue=(
        _admit('read_contribution',(('amount','INTEGER'),),(('value','INTEGER'),),execute_contribution,host_ref),
        _admit('read_observation',(('raw','BOOLEAN'),('sample','INTEGER')),
               (('requires_transform','BOOLEAN'),('value','INTEGER')),execute_observation,host_ref),
        _admit('join',(('a','INTEGER'),('b','INTEGER')),(('total','INTEGER'),),execute_join,host_ref))
    source=inherited.source_context(task_id,tick,growth=binding)
    bsep=source.bsep_packet['packet_id']
    stamp=lambda value:datetime.fromtimestamp(value,timezone.utc).isoformat()
    semantic=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='radik:local-growth:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id=tx,owner_root_id=root,
        source_component='radik:pilot_growth:deterministic',authority_class='ADVISORY',lifecycle_state='PROPOSED',
        payload=dict(task_binding=binding,authoring=PROVENANCE,pure_need=dict(contract_version=pure.CONTRACT_VERSION,
            work_id='b-transform',multiplier=material['multiplier'],offset=material['offset'])),
        trace_refs=('intent:'+task_id,),parent_refs=(bsep,),time_envelope=dict(pt_created_at=stamp(tick),kt_asof=stamp(tick),
            et_observed_at=None,ct_session_anchor=task_id,ttl_seconds=60,freshness_class='static',
            valid_from=stamp(tick),valid_to=stamp(tick+60)))
    common=dict(catalogue=catalogue,source_context=source,semantic_proposal=semantic)
    def item(name,definition,inputs,deps=()):
        return work.WorkItemV01(name,definition,root,inputs,(),deps,None,None)
    literal=inherited.literal
    def output(name, producer, field):
        return work.WorkInputBindingV01(name,work.WorkOutputBindingV01(producer,field,'INTEGER'))
    potential=item('b-transform',pure.MISSING_DEFINITION,(output('value','b-observe','value'),),
        ('b-observe',))
    items=(item('a',catalogue[0].definition.definition_id,(literal('amount','INTEGER',material['a']),)),
        item('b-observe',catalogue[1].definition.definition_id,
             (literal('raw','BOOLEAN',material['raw']),literal('sample','INTEGER',material['sample']))),potential)
    candidate=work.build_work_program_candidate_v01(task_id=task_id,previous_revision_id=None,
        intent_ref='intent:'+task_id,bsep_ref=bsep,semantic_proposal_ref=semantic.artifact_id,catalogue_revision=0,
        budget=work.WorkBudgetV01(3,0,0,4,1),items=items,trigger_evidence_refs=(),**common)
    program=work.materialize_work_program_v01(candidate,**common)
    policy=work.build_work_task_policy_v01(candidate,**common,host_instance_ref=host_ref,
        definition_ids=tuple(sorted((pure.MISSING_DEFINITION,*(a.definition.definition_id for a in catalogue)))),
        resource_refs=())
    permission=work.build_pure_need_permission_v01(program,**common,work_id='b-transform',
        memory_scope='memory:radik:local-growth:'+operation['owner_operation_id'],max_generation_attempts=1,max_admissions=1)
    scope.current()
    initial_root=authority.root_review(semantic.artifact_id,dict(inputs=binding,policy=inherited.plain(policy),
        permission=inherited.plain(permission)),dict(typed_contract=True,current_inputs=True,owning_operation=True),
        int(time.time()),transaction_id=tx,owning_root_id=root,task_id=task_id,bsep_ref=bsep)
    require(initial_root[2].decision=='ACCEPT','local_growth_initial_root_refused')
    bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=1000,seconds_per_tick=1,
        bridge_policy_version='radik.pilot.local_growth_logical_u3.v01')
    snapshot=hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:pilot_growth:controlled_logical_u3',task_id,1)
    class Source:
        def read_current_v01(self):
            scope.current()
            return snapshot
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=catalogue,packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),
        task_policies=(policy,),pure_need_permissions=(permission,))
    def context():
        return work.work_continuation_context_v01(host,task_id=task_id,expected_revision=host.state_revision)
    enrolled=work.enroll_work_program_v01(host,program,**common,expected_revision=host.state_revision)
    initial=scope.dispatch(program,host=host,context=enrolled,common=common)
    rows={row.work_id:row for row in initial.results}
    require(initial.status=='NEEDS_CAPABILITY' and rows['a'].status==rows['b-observe'].status=='COMPLETED'
        and rows['b-transform'].status=='NEEDS_CAPABILITY' and rows['b-transform'].invocation is None
        and len(host.work_attempts)==2,'local_growth_native_intermediate')
    b=_values(rows['b-observe'].result.output)
    historical_a=work.build_work_historical_output_v01(context(),revision_id=candidate.revision_id,work_id='a',output_field='value')
    historical_b=work.build_work_historical_output_v01(context(),revision_id=candidate.revision_id,work_id='b-observe',output_field='value')
    def join(b_input,deps):
        return item('join',catalogue[2].definition.definition_id,
            (work.WorkInputBindingV01('a',historical_a),b_input),deps)
    def finish(trigger,items):
        current_common={**common,'catalogue':host.admitted_catalogue}
        revised=work.revise_work_program_v01(context(),previous_revision_id=candidate.revision_id,trigger=trigger,
            items=items,budget=work.WorkBudgetV01(len(items),0,0,len(items),0),**current_common)
        require(revised.status=='ACTIVE','local_growth_revision_refused')
        final=scope.dispatch(revised.program,host=host,context=context(),common=current_common)
        require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
            final,context=context(),**current_common)==(True,()),'local_growth_outcome_invalid')
        return revised,final
    need=proposal=search=retrieval=written=package=install_review=resolution=guest=None
    worker_results=[]
    if b['requires_transform']:
        scope.current()
        need=work.observe_missing_pure_need_v01(context())
        require(need.input_value==historical_b.value.value and
            all(a.definition.operation_id!='pure.affine_u8' for a in host.admitted_catalogue),
            'local_growth_need_input_or_catalogue')
        emit('preview_growth_missing',inherited.plain(dict(task_id=task_id,need=need,observed=rows['b-observe'])))
        bank_path=folder/'local_drs'
        bank=LocalDRS(bank_path)
        scope.current()
        search=memory.search_pure_need_v01(bank,host=host,need=need)
        require(memory.validate_pure_search_v01(search,host=host),'local_growth_search_invalid')
        eligible=[x for x in search.result.candidates if not x.blocked and not x.stale]
        require(len(eligible)<=1,'local_growth_memory_ambiguous')
        with worker_route(project,folder,task_id,operation['owner_operation_id'],emit) as route:
            scope.current()
            if eligible:
                retrieval=memory.retrieve_pure_memory_v01(bank,host=host,need=need)
                require(memory.validate_pure_memory_retrieval_v01(retrieval,host=host,need=need),
                    'local_growth_memory_invalid')
                package=retrieval.package
                lane='WARM'
            else:
                proposal=pure.generate_controlled_pure_candidate_v01(host,need=need,expected_revision=host.state_revision)
                attempt,package=pure.admit_pure_candidate_v01(host,need=need,source=proposal.wat,source_format='wat',
                    contract_version=pure.CONTRACT_VERSION,expected_revision=host.state_revision)
                require(attempt.admitted and package is not None,'local_growth_package_refused')
                lane='COLD'
            scope.current()
            install_review=memory.review_pure_memory_v01(need=need,transaction_id=task_id,selected_id=package.package_id,
                subject='radik:pilot_local_growth',predicate='admit_for_current_task',
                claim_value=dict(binding=binding,need_id=need.need_id,wasm_sha256=package.wasm_sha256),
                validation=pure.validate_admitted_pure_package_v01(package,host=host,need=need))
            require(install_review[2].decision=='ACCEPT','local_growth_install_root_refused')
            if proposal is not None and not search.result.candidates:
                written=memory.write_pure_memory_v01(bank,host=host,package=package,proposal=proposal)
            resolution=hosts.install_admitted_pure_capability_v01(host,package=package,need=need,
                expected_revision=host.state_revision)
            trigger=work.build_pure_missing_trigger_v01(context(),need=need,resolution=resolution)
            target=replace(potential,definition_id=resolution.definition_id,depends_on=(),inputs=(
                literal('package_ref','REFERENCE',package.package_id),work.WorkInputBindingV01('value',historical_b)))
            revised,final=finish(trigger,(target,join(output('b','b-transform','value'),('b-transform',))))
            guest,=host.pure_guest_evidence
            require(pure.validate_pure_guest_evidence_v01(guest,host=host),'local_growth_guest_invalid')
            worker_results=[package.attempt.worker_result,guest.worker_result]
            route.observe(worker_results)
        actual_b=next(row.result for row in final.results if row.work_id=='b-transform')
        require(_values(actual_b.output)['value']==pure.pure_need_oracle_v01(need)[need.input_value],
            'local_growth_guest_oracle')
    else:
        lane='SHORT'
        trigger=work.build_work_revision_trigger_v01(context(),work_id='b-observe',output_field='value')
        revised,final=finish(trigger,(join(work.WorkInputBindingV01('b',historical_b),()),))
        actual_b=rows['b-observe'].result
    final_row=next(row for row in final.results if row.work_id=='join')
    consumed=[ref.source_artifact_id for ref in final_row.consumed_fields]
    require(consumed==[historical_a.result_id,actual_b.result_id]
        and _values(final_row.invocation.inputs)==dict(a=historical_a.value.value,b=_values(actual_b.output)['value'])
        and len(host.work_attempts)==(3 if lane=='SHORT' else 4),
        'local_growth_exact_predecessor_consumption')
    total=_values(final_row.result.output)['total']
    scope.current()
    checked=dict(task_binding=binding,native_result_id=final_row.result.result_id,consumed_results=consumed,total=total)
    accepted_at=int(time.time())
    final_root=authority.root_review(final_row.result.result_id,checked,dict(exact_consumption=True,work_validated=True),
        accepted_at,transaction_id=tx,owning_root_id=root,task_id=task_id,bsep_ref=bsep)
    require(final_root[2].decision=='ACCEPT','local_growth_final_root_refused')
    witness=inherited.plain(dict(binding=binding,held_text=held_text,mode=MODE,lane=lane,b_intermediate=b,initial_root=authority.root_plain(initial_root),
        initial=initial,trigger=trigger,revised=revised,final=final,need=need,search=search,generation=proposal,memory_written=written,
        memory_retrieval=retrieval,package=package,install_root=install_review,resolution=resolution,guest=guest,
        worker_results=worker_results,host_events=host.events,
        work_attempts=host.work_attempts,historical_a=historical_a,historical_b=historical_b,
        resources=hosts.inspect_pure_need_resources_v01(host,task_id=task_id),final_root=authority.root_plain(final_root),
        native_D_cells=0,result=checked))
    scope.close()
    observed=len(host.work_attempts)
    try:
        scope.dispatch(final.program,host=host,context=context(),common={**common,'catalogue':host.admitted_catalogue})
    except ValueError as refused:
        require(refused.args==('local_growth_scope_closed',) and observed==len(host.work_attempts),'local_growth_closure_wrong_refusal')
        witness['closed_dispatch_refusal']=refused.args[0]
    else:
        raise ValueError('local_growth_closed_scope_accepted')
    old_invocation=(rows['a'] if lane=='SHORT' else next(
        row for row in final.results if row.work_id=='b-transform')).invocation
    try:
        hosts.execute_admitted_pure_work_v01(host,admission_id=old_invocation.admission_id,
            task_id=task_id,work_instance_id='closed-scope:'+digest(binding),
            inputs=old_invocation.inputs,expected_revision=host.state_revision)
    except ValueError as refused:
        require(refused.args==('work_task_dispatch_context_required',)
            and observed==len(host.work_attempts),'local_growth_native_scope_wrong_refusal')
        witness['native_unscoped_refusal']=refused.args[0]
    else:
        raise ValueError('local_growth_unscoped_native_dispatch_accepted')
    proof=emit('preview_growth_witness',witness)
    short=dict(lane=lane,a=historical_a.value.value,b=_values(actual_b.output)['value'],total=total,
       consumed=consumed,prov=PROVENANCE if proposal is not None else 'NATIVE_READMISSION' if retrieval is not None else 'EXISTING_CAPABILITIES',
       trials=0 if package is None else len(package.attempt.worker_result.trials),workers=len(worker_results),
       generation=0 if proposal is None else 1,final_root=authority.root_plain(final_root)['result'],
       closed=witness['closed_dispatch_refusal'],native_cells=0)
    return dict(version=RESULT,task_id=task_id,goal=spec.goal,criterion=spec.criterion,accepted_at=accepted_at,
        valid_to=accepted_at,result_id=final_row.result.result_id,content=statement(short),growth=short,proof_ref=proof)


