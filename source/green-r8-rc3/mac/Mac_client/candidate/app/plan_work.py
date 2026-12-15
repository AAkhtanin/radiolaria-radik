"""One Green Work program under the kitchen Root. No remote task or effect."""
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import time

from config import pilot_genesis as genesis
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work
from . import plan_contract as contract, common_interval, pure_capability_work as shared
from .public_documents import digest, raw, require

_ACTIVE = ContextVar('pickup_work')
FIELDS = dict(document='TEXT', opens='INTEGER', closes='INTEGER', revision='INTEGER', quantity='INTEGER')
STATIC = dict(intent='TEXT', duration='INTEGER', earliest='INTEGER', deadline='INTEGER', decision='INTEGER')
PROJECT = 'radik.pickup.project'
JOIN = 'radik.pickup.joint'


def values(records):
    return {r.parameter_name:r.value for r in records}


def fields(spec, data):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=k,value_type=spec[k],value=data[k])
                 for k in sorted(spec))


def parent_input(scope, sources):
    return dict(scope, **{role+'_'+k:v for role in contract.ROLES for k,v in sources[role].items()})


def checked_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not errors:
        try:
            held,scope=_ACTIVE.get()
            request,docs,roster=json.loads(held)
            _,sources=contract.resolve(request,docs,roster,int(time.time()))
            received=values(inputs)
            if definition.operation_id==PROJECT:
                require(received['role'] in contract.ROLES and received['intent']==digest(request)
                        and received['document']==sources[received['role']]['document'],'planning_projection')
            else:
                require(definition.operation_id==JOIN and contract.same(received,parent_input(scope,sources)),
                        'planning_native_inputs')
        except ValueError as exc:
            errors=(str(exc),)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not errors,reason_codes=errors)


def project(invocation):
    # Extract from the exact signed record. The ordering of the returns is immaterial.
    _,docs,_=json.loads(_ACTIVE.get()[0])
    source=values(invocation.inputs)['document']
    doc,=(d for d in docs if digest(d)==source)
    schedule=doc['statement']['value']['material']['schedule']
    return fields(FIELDS,dict(schedule,document=source))


def join(invocation):
    src=values(invocation.inputs)
    lower=max(src['earliest'],src['decision'])
    bounds=[(src[role+'_opens'],src[role+'_closes']) for role in contract.ROLES]
    span=(common_interval.earliest(bounds+[(lower,src['deadline'])],src['duration'])
          if lower<src['deadline'] else None)
    answer=(dict(status='POSSIBLE',start=span[0],end=span[1]) if span else dict(status='NO_WINDOW'))
    return fields(dict(answer='TEXT'),dict(answer=raw(answer).decode()))


def checked_outputs(definition, invocation, outputs):
    errors=firewall.validate_capability_values_v01(definition.output_fields,outputs)
    if not errors:
        try:
            held,scope=_ACTIVE.get()
            request,docs,roster=json.loads(held)
            if definition.operation_id==PROJECT:
                _,sources=contract.resolve(request,docs,roster,scope['decision'])
                require(contract.same(values(outputs),sources[values(invocation.inputs)['role']]),
                        'planning_extracted_material')
            else:
                answer=json.loads(values(outputs)['answer'])
                contract.independently_check(request,docs,roster,scope['decision'],answer)
        except ValueError as exc:
            errors=(str(exc),)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def registration(build):
    pins,review=genesis.build_facts(build)
    info=review['planning']
    require(info==dict(profile=contract.VERSION,operation=JOIN,verifier='app.plan_work.checked_inputs',
            checker='app.plan_contract.independently_check',
            sources={n:pins['pins']['app/'+n+'.py'] for n in ('common_interval','plan_contract','plan_work','home_plan')})
            and review['author']!=review['reviewer'],'planning_review')
    for fn,module in [(contract.independently_check,'plan_contract'),(contract.resolve,'plan_contract'),
                      (common_interval.earliest,'common_interval')]:
        require(hosts.observe_local_capability_code_v01(fn).source_sha256==info['sources'][module],
                'planning_checker_origin')
    return dict(info,reviewer=review['reviewer'],decision=review['review_decision_sha256'])


def admission(operation, inputs, outputs, executor, host, registration):
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,executor))
    require(all(x.source_sha256==registration['sources']['plan_work'] for x in observed),'planning_code_origin')
    def schema(spec):
        return tuple(firewall.build_capability_field_v01(name=k,value_type=spec[k],required=True,consequential=False)
                     for k in sorted(spec))
    definition=firewall.build_capability_definition_v01(operation_id=operation,version='v01',effect_kind='PURE',
        business_semantics=None,input_fields=schema(inputs),output_fields=schema(outputs),resource_refs=(),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((e.public_symbol,e.source_sha256) for e in observed))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=checked_inputs,
        output_validator=checked_outputs,executor=executor,catalogue_revision=0,host_instance_ref=host)


def run(build, current, request, documents, roster):
    current()
    registration_record=registration(build)
    at=int(time.time())
    held=raw([request,documents,roster])
    intent,sources=contract.resolve(*json.loads(held),at)
    case=intent['case']
    task='task:pickup:'+case
    root='root:green:installation:'+intent['installation']
    host_id='host:'+root
    need=intent['need']
    scope=dict(intent=digest(request),duration=need['duration'],earliest=need['earliest'],
               deadline=need['deadline'],decision=at)
    a=admission(PROJECT,dict(role='TEXT',document='TEXT',intent='TEXT'),FIELDS,project,host_id,registration_record)
    b=admission(JOIN,parent_input(STATIC,dict.fromkeys(contract.ROLES,FIELDS)),dict(answer='TEXT'),
                join,host_id,registration_record)
    refs=[]
    items=[]
    for role in contract.ROLES:
        inputs=tuple(shared.literal(k,'TEXT',v) for k,v in sorted(dict(role=role,document=sources[role]['document'],
                                                                       intent=scope['intent']).items()))
        items.append(work.WorkItemV01(role,a.definition.definition_id,root,inputs,(),(),None,None))
        for name,kind in FIELDS.items():
            refs.append(work.WorkInputBindingV01(role+'_'+name,work.WorkOutputBindingV01(role,name,kind)))
    refs.extend(shared.literal(k,kind,scope[k]) for k,kind in STATIC.items())
    items.append(work.WorkItemV01('joint',b.definition.definition_id,root,
        tuple(sorted(refs,key=lambda item:item.input_field)),(),contract.ROLES,None,None))
    binding=dict(goal=contract.GOAL,case=case,intent=scope['intent'],documents=sources,profile=digest(registration_record))
    source=shared.source_context(task,at,growth=binding)
    stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
    until=min(intent['until'],*(doc['statement']['value']['material']['until'] for doc in documents))
    intent_ref='intent:'+scope['intent']
    advisory=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
        owner_root_id=root,source_component='radik:pickup:planning',authority_class='ADVISORY',
        lifecycle_state='PROPOSED',payload=binding,trace_refs=(intent_ref,case),parent_refs=(source.bsep_packet['packet_id'],),
        time_envelope=dict(pt_created_at=stamp(at),kt_asof=stamp(at),et_observed_at=None,ct_session_anchor=task,
            ttl_seconds=until-at,freshness_class='static',valid_from=stamp(at),valid_to=stamp(until)))
    args=dict(catalogue=(a,b),source_context=source,semantic_proposal=advisory)
    candidate=work.build_work_program_candidate_v01(task_id=task,previous_revision_id=None,intent_ref=intent_ref,
        bsep_ref=source.bsep_packet['packet_id'],semantic_proposal_ref=advisory.artifact_id,catalogue_revision=0,
        budget=work.WorkBudgetV01(len(items),0,0,len(items),0),items=tuple(items),trigger_evidence_refs=(),**args)
    program=work.materialize_work_program_v01(candidate,**args)
    policy=work.build_work_task_policy_v01(candidate,host_instance_ref=host_id,
        definition_ids=tuple(sorted(item.definition.definition_id for item in (a,b))),resource_refs=(),**args)
    bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                 bridge_policy_version='radik.pickup.utc.v01')
    class Source:
        def read_current_v01(self):
            current()
            tick=int(time.time())
            require(at<=tick<until,'planning_expired_during_work')
            return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:pickup:utc',task,tick)
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=args['catalogue'],packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
    context=work.enroll_work_program_v01(host,program,**args,expected_revision=host.state_revision)
    token=_ACTIVE.set((held,scope))
    try:
        final=work.advance_work_program_v01(program,**args,host_map={root:host},continuation_context=context)
        live=work.work_continuation_context_v01(host,task_id=task,expected_revision=host.state_revision)
        require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
            final,context=live,**args)==(True,()),'planning_work')
    finally:
        _ACTIVE.reset(token)
    rows={r.work_id:r for r in final.results}
    joint=rows['joint']
    refs={(ref.producer_actor_id,ref.output_field,ref.source_artifact_id,ref.downstream_artifact_id)
          for ref in joint.consumed_fields if ref.disposition=='USED'}
    require(refs=={(role,'/'+name,rows[role].result.result_id,joint.invocation.work_instance_id)
                   for name in FIELDS for role in contract.ROLES} and
            contract.same(values(joint.invocation.inputs),parent_input(scope,sources)),'planning_consumption')
    plain=shared.plain
    return dict(task=task,case=case,at=at,registration=registration_record,binding=binding,
        source=plain(source),proposal=plain(advisory),program=plain(program),rows=plain(rows),
        events=plain(host.events),attempts=plain(host.work_attempts),
        accounting=plain(work.inspect_work_task_v01(host,task_id=task)))
