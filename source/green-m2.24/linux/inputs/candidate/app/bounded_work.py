"""Bound, pure local evaluator, planner and Home parent."""
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import time

from config import pilot_genesis as genesis
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work
from . import risk_engine as game, pure_capability_work as shared
from .public_documents import digest, raw, require

from . import native_authority, bounded_policy as policy

_ACTIVE=ContextVar('question_source')
CHAIN=('evaluate','compare','present')
FIELDS=dict(projection='TEXT',basis='TEXT',answer='TEXT',assignment='TEXT')
START=dict(basis='TEXT',answer='TEXT',assignment='TEXT',revision='INTEGER',rule='TEXT',unit='TEXT')


def values(records):
    return {r.parameter_name:r.value for r in records}


def fields(spec, data):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=k,value_type=spec[k],value=data[k])
                 for k in sorted(spec))


def admission(operation, inputs, outputs, executor, host, registration):
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,executor))
    require(all(x.source_sha256==registration['sources']['bounded_work'] for x in observed),'planning_code_origin')
    def schema(spec):
        return tuple(firewall.build_capability_field_v01(name=k,value_type=spec[k],required=True,consequential=False)
                     for k in sorted(spec))
    definition=firewall.build_capability_definition_v01(operation_id=operation,version='v01',effect_kind='PURE',
        business_semantics=None,input_fields=schema(inputs),output_fields=schema(outputs),resource_refs=(),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((e.public_symbol,e.source_sha256) for e in observed))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=checked_inputs,
        output_validator=checked_outputs,executor=executor,catalogue_revision=0,host_instance_ref=host)



def gate(owner, claim, **checks):
    require(checks and all(checks.values()),'handoff_validation')
    key=digest(claim)
    result=native_authority.root_plain(native_authority.root_review('question:'+key,claim,checks,
        int(time.time()),transaction_id='transaction:'+key,subject='radik:question',
        predicate='immediate_projection',owning_root_id='root:green:installation:'+owner['installation']))
    require(result['result']['decision']=='ACCEPT' and not result['result']['permission_created'],'question_root')
    return result


def registration(build):
    pins,review=genesis.build_facts(build)
    names=('risk_engine','m6_game','bounded_policy','bounded_work','bounded_questions',
           'home_services','home_session','native_authority')
    sources={n:pins['pins']['app/'+n+'.py'] for n in names}
    require(review['execution_scope']==policy.PROFILE and review['reviewer']!=review['author']
            and review['clarification_sources']==sources and review['limits']==policy.LIMITS,'profile_review')
    for fn,name in ((game.forecast,'risk_engine'),(game.m6_game.evaluate,'m6_game'),
                    (policy.compare,'bounded_policy'),(gate,'bounded_work')):
        require(hosts.observe_local_capability_code_v01(fn).source_sha256==sources[name],'logic_origin')
    return dict(sources=sources,reviewer=review['reviewer'],decision=review['review_decision_sha256'])


def validate(definition, records, expected, invocation):
    spec=definition.output_fields if invocation else definition.input_fields
    errors=firewall.validate_capability_values_v01(spec,records)
    if not errors and raw(values(records))!=raw(expected):
        errors=('wrong_question_operand',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=records,
        invocation_id=invocation,valid=not errors,reason_codes=errors)


def checked_inputs(definition,inputs):
    return validate(definition,inputs,_ACTIVE.get()['expected'][definition.operation_id],None)


def checked_outputs(definition,invocation,outputs):
    return validate(definition,outputs,_ACTIVE.get()['sent'][definition.operation_id],invocation.invocation_id)


def export(name, projection):
    s=_ACTIVE.get()
    start=s['start']
    out=dict(projection=raw(projection).decode(),basis=start['basis'],answer=start['answer'],
             assignment=s['jobs'][name]['id'])
    s['sent']['radik.question.'+name]=out
    s['next']=dict(out,revision=start['revision'])
    s['expected']['radik.question.'+CHAIN[CHAIN.index(name)+1]]=s['next']
    return fields(FIELDS,out)


def evaluate(invocation):
    s=_ACTIVE.get()
    data=values(invocation.inputs)
    packet=json.loads(s['source'])
    require(data['basis']==digest(packet) and data['answer']==digest(packet['return_path'])
            and data['assignment']==packet['jobs']['evaluate']['id'],'leaf_binding')
    market=packet['market']
    rule=data['rule']
    if rule=='?' or data['unit']=='?':
        field='rule' if rule=='?' else 'unit'
        alternatives=policy.H if rule=='?' else ['current declaration','unresolved']
        s['result']=dict(status='NEED',field=field,alternatives=alternatives,
                         evidence=packet['terms'],affected=['loss','recommendation'])
        projection=s['result']
    else:
        require(rule in policy.H and data['unit']==market['profile']['unit']==policy.UNIT,'interpretation')
        s['result']=game.forecast(market['model'],dict(market['profile'],objective=rule,unit=data['unit']),
            dict(current=True,allowed=True),packet['terms'])
        require(s['result']['status']=='DECIDED','no_unique_selection')
        projection=dict(status='ASSESSED',rule=rule,selected=s['result']['selected'],reason=digest(s['result']))
    return export('evaluate',projection)


def receive(name,invocation):
    s=_ACTIVE.get()
    data=values(invocation.inputs)
    sender=CHAIN[CHAIN.index(name)-1]
    origin=s['jobs'][sender]
    target=s['jobs'][name]
    projection=json.loads(data['projection'])
    claim=dict(sender=origin['id'],recipient=target['id'],projection=projection,
               answer=data['answer'],basis=data['basis'],revision=data['revision'])
    proof=gate(s['owner'],claim,immediate=origin['parent']==target['id']==s['jobs'][name]['id'],
               caller=data['assignment']==target['child']==origin['id'],
               current=data==s['next'],confirmed=data['basis']==s['start']['basis'])
    s['handoffs'].append(dict(claim=claim,root=proof))
    return projection


def compare(invocation):
    s=_ACTIVE.get()
    v=receive('compare',invocation)
    if v['status']=='NEED':
        answer=dict(status='LOCAL_FACT' if v['field']=='unit' else 'NEED',field=v['field'],
                    evidence=v['evidence'],alternatives=v['alternatives'],affected=['portfolio'],child=digest(v))
    else:
        require(v['reason']==digest(s['result']) and v['selected']==s['result']['selected'],'portfolio_return')
        row=s['result']['rows'][v['selected'][0]]
        answer=dict(v,plan=row['acts'],fee=row['fee'],question=row['question'])
    s['comparison']=answer
    return export('compare',answer)


def present(invocation):
    s=_ACTIVE.get()
    v=receive('present',invocation)
    require(v==s['comparison'],'parent_binding')
    s['summary']=dict(v,revision=s['start']['revision'],answer=s['start']['answer'],dispatch=False)
    out=dict(finding=digest(s['summary']))
    s['sent']['radik.question.present']=out
    return fields(dict(finding='TEXT'),out)


def run(build,current,packet):
    current()
    registration_record=registration(build)
    at=int(time.time())
    held=raw(packet)
    case=packet['case']
    task='task:clarification:'+case
    root='root:green:installation:'+packet['owner']['installation']
    host_id='host:'+root
    jobs=packet['jobs']
    scope=dict(basis=digest(packet),answer=digest(packet['return_path']),revision=packet['revision'],
               rule=packet['rule'],unit=packet['unit'],assignment=jobs['evaluate']['id'])
    follow=dict(FIELDS,revision='INTEGER')
    a=admission('radik.question.evaluate',START,FIELDS,evaluate,host_id,registration_record)
    b=admission('radik.question.compare',follow,FIELDS,compare,host_id,registration_record)
    c=admission('radik.question.present',follow,dict(finding='TEXT'),present,host_id,registration_record)
    items=[work.WorkItemV01('evaluate',a.definition.definition_id,root,
        tuple(shared.literal(k,START[k],v) for k,v in sorted(scope.items())),(),(),None,None)]
    for name,producer,capability in (('compare','evaluate',b),('present','compare',c)):
        refs=[work.WorkInputBindingV01(k,work.WorkOutputBindingV01(producer,k,v)) for k,v in FIELDS.items()]
        refs.append(shared.literal('revision','INTEGER',scope['revision']))
        items.append(work.WorkItemV01(name,capability.definition.definition_id,root,
            tuple(sorted(refs,key=lambda item:item.input_field)),(),(producer,),None,None))
    binding=dict(goal='one advisory comparison',case=case,intent=packet['intent'],terms=scope,
                 profile=digest(registration_record))
    source=shared.source_context(task,at,growth=binding)
    stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
    until=packet['until']
    intent_ref='intent:'+packet['intent']
    advisory=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
        owner_root_id=root,source_component='radik:clarification',authority_class='ADVISORY',
        lifecycle_state='PROPOSED',payload=binding,trace_refs=(intent_ref,case),parent_refs=(source.bsep_packet['packet_id'],),
        time_envelope=dict(pt_created_at=stamp(at),kt_asof=stamp(at),et_observed_at=None,ct_session_anchor=task,
            ttl_seconds=until-at,freshness_class='static',valid_from=stamp(at),valid_to=stamp(until)))
    args=dict(catalogue=(a,b,c),source_context=source,semantic_proposal=advisory)
    candidate=work.build_work_program_candidate_v01(task_id=task,previous_revision_id=None,intent_ref=intent_ref,
        bsep_ref=source.bsep_packet['packet_id'],semantic_proposal_ref=advisory.artifact_id,catalogue_revision=0,
        budget=work.WorkBudgetV01(len(items),0,0,len(items),0),items=tuple(items),trigger_evidence_refs=(),**args)
    program=work.materialize_work_program_v01(candidate,**args)
    policy=work.build_work_task_policy_v01(candidate,host_instance_ref=host_id,
        definition_ids=tuple(sorted(item.definition.definition_id for item in args['catalogue'])),resource_refs=(),**args)
    bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                 bridge_policy_version='radik.question.utc.v01')
    class Source:
        def read_current_v01(self):
            current()
            tick=int(time.time())
            require(at<=tick<until,'planning_expired_during_work')
            return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:question:utc',task,tick)
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=args['catalogue'],packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
    context=work.enroll_work_program_v01(host,program,**args,expected_revision=host.state_revision)
    state=dict(source=held,start=scope,next=scope,sent={},expected={'radik.question.evaluate':scope},
               owner=packet['owner'],jobs=jobs,handoffs=[])
    token=_ACTIVE.set(state)
    try:
        final=work.advance_work_program_v01(program,**args,host_map={root:host},continuation_context=context)
        live=work.work_continuation_context_v01(host,task_id=task,expected_revision=host.state_revision)
        require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
            final,context=live,**args)==(True,()),'planning_work')
    finally:
        _ACTIVE.reset(token)
    rows={r.work_id:r for r in final.results}
    for x,y in zip(CHAIN,CHAIN[1:]):
        child,parent=rows[x],rows[y]
        require({(r.producer_actor_id,r.output_field,r.source_artifact_id,r.downstream_artifact_id)
                 for r in parent.consumed_fields if r.disposition=='USED'}==
                {(x,'/'+k,child.result.result_id,parent.invocation.work_instance_id) for k in FIELDS}
                and values(parent.invocation.inputs)==dict(values(child.result.output),revision=scope['revision']),
                'question_consumption')
    require(values(rows['present'].result.output)==dict(finding=digest(state['summary'])),'question_finding')
    current()
    plain=shared.plain
    return dict(summary=state['summary'],result=state['result'],handoffs=state['handoffs'],packet=packet,
        task=task,case=case,at=at,registration=registration_record,binding=binding,
        source=plain(source),proposal=plain(advisory),program=plain(program),rows=plain(rows),
        events=plain(host.events),attempts=plain(host.work_attempts),
        accounting=plain(work.inspect_work_task_v01(host,task_id=task)))
