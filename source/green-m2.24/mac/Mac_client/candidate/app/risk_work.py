"""Two inquiry bids, one portfolio comparison and a consuming kitchen parent."""
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import time

from config import pilot_genesis as genesis
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work
from . import risk_engine as game, pure_capability_work as shared
from .public_documents import digest, raw, require

_ACTIVE = ContextVar('risk_research')
FIELDS = dict(policy='TEXT', signal='TEXT', reason='TEXT', basis='TEXT')
BID = 'radik.research.bid'
PROJECT = 'radik.research.forecast'
JOIN = 'radik.research.decide'


def values(records):
    return {r.parameter_name:r.value for r in records}


def fields(spec, data):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=k,value_type=spec[k],value=data[k])
                 for k in sorted(spec))


def values_for(result, basis, signal):
    return dict(policy=raw(result['selected']).decode(), signal=signal, reason=digest(result), basis=basis)


def checked_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not errors:
        state=_ACTIVE.get()
        if definition.operation_id==BID:
            expected=state['candidates'].get(values(inputs)['question'])
        elif definition.operation_id==PROJECT:
            expected=state['inputs']
        else:
            expected=dict(state['produced'],revision=state['inputs']['revision'])
        if raw(values(inputs))!=raw(expected):
            errors=('mill_operand',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not errors,reason_codes=errors)


def bid(invocation):
    state=_ACTIVE.get()
    source=json.loads(state['source'])
    data=values(invocation.inputs)
    name=data['question']
    request=source['menu'][name]
    q=request['question']
    require(q==next(t for t in source['profile']['questions'] if t['name']==name)
            and q['cost']<=source['profile']['research_cap'] and source['until']==request['until']
            and data['item']==digest(request) and data['basis']==digest(source)
            and request['work']=='research:'+digest({k:x for k,x in request.items() if k!='work'}),
            'ineligible_bid')
    return fields(dict(request='TEXT'),dict(request=request['work']))


def project(invocation):
    state=_ACTIVE.get()
    source=json.loads(state['source'])
    received=values(invocation.inputs)
    require(received['basis']==digest(source), 'mill_source')
    require(received['answer']==digest(source['answer']) and received['menu']==digest(source['menu']),
            'inquiry_evidence')
    require(all(received[k]==v['work'] for k,v in source['menu'].items()),'research_bids')
    signal=source['answer']['value']['signal'] if source['answer'] else 'UNOBSERVED'
    state['signal']=signal
    state['result']=game.forecast(source['model'],source['profile'],source['conditions'],source['anchor'])
    return fields(FIELDS, values_for(state['result'],received['basis'],signal))


def join(invocation):
    state=_ACTIVE.get()
    received=values(invocation.inputs)
    result=state['result']
    selected=json.loads(received['policy'])
    require(received['reason']==digest(result) and selected==result['selected']
            and received['basis']==state['inputs']['basis'] and received['signal']==state['signal'],'research_return')
    if result['status']=='TIE':
        require(not selected and received['signal']=='UNOBSERVED','tie_after_release')
        summary=dict(revision=received['revision'],policy=None,question=None,signal=received['signal'],
                     recommend=[],request=None,mode=json.loads(state['source'])['mode'],reason=received['reason'],
                     basis=received['basis'],fee=0,paid=0,tied=result['assessments'][result['objective']]['top'])
        state['summary']=summary
        return fields(dict(finding='TEXT'),dict(finding=digest(summary)))
    require(result['status']=='DECIDED','unranked_or_tied')
    strategy=result['rows'][selected[0]]
    signal=received['signal']
    packet=json.loads(state['source'])
    question=strategy['question']
    fee=strategy['fee']
    if signal=='UNOBSERVED':
        if question==game.NONE:
            recommendation=[strategy['acts']['NONE']]
        else:
            recommendation=[]
        request=None if question==game.NONE else packet['menu'][question]['work']
    else:
        require(signal in game.SIGNALS and packet['answer']['value']['work']==packet['menu'][question]['work']
                and packet['paid']==fee and packet['policy']==selected[0],'other_return')
        recommendation=[strategy['acts'][signal]]
        request=None
    summary=dict(revision=received['revision'],policy=selected[0],question=question,
                 signal=signal,recommend=recommendation,request=request,mode=packet['mode'],
                 reason=received['reason'],basis=received['basis'],fee=fee,paid=packet['paid'])
    state['summary']=summary
    return fields(dict(finding='TEXT'),dict(finding=digest(summary)))


def checked_outputs(definition, invocation, outputs):
    errors=firewall.validate_capability_values_v01(definition.output_fields,outputs)
    if not errors:
        state=_ACTIVE.get()
        if definition.operation_id==BID:
            name=values(invocation.inputs)['question']
            expected=dict(request=state['inputs'][name])
        elif definition.operation_id==PROJECT:
            expected=values_for(state['result'],state['inputs']['basis'],state['signal'])
            state['produced']=expected
        else:
            expected=dict(finding=digest(state['summary']))
        if raw(values(outputs))!=raw(expected):
            errors=('mill_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def registration(build):
    pins,review=genesis.build_facts(build)
    names=('risk_engine','risk_work','home_risk','home_domains','m6_game','operation_record')
    sources={n:pins['pins']['app/'+n+'.py'] for n in names}
    require(review['research_scope']=='ONE_NONBINDING_INQUIRY' and review['reviewer']!=review['author']
        and review['risk_research']==sources, 'mill_technical_review')
    for fn in (game.metrics, game.rank, game.forecast, game.gated, game.inspect):
        require(hosts.observe_local_capability_code_v01(fn).source_sha256==sources['risk_engine'], 'mill_logic')
    return dict(sources=sources,reviewer=review['reviewer'],decision=review['review_decision_sha256'])


def admission(operation, inputs, outputs, executor, host, registration):
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,executor))
    require(all(x.source_sha256==registration['sources']['risk_work'] for x in observed),'planning_code_origin')
    def schema(spec):
        return tuple(firewall.build_capability_field_v01(name=k,value_type=spec[k],required=True,consequential=False)
                     for k in sorted(spec))
    definition=firewall.build_capability_definition_v01(operation_id=operation,version='v01',effect_kind='PURE',
        business_semantics=None,input_fields=schema(inputs),output_fields=schema(outputs),resource_refs=(),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((e.public_symbol,e.source_sha256) for e in observed))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=checked_inputs,
        output_validator=checked_outputs,executor=executor,catalogue_revision=0,host_instance_ref=host)


def run(build, current, packet):
    current()
    registration_record=registration(build)
    at=int(time.time())
    held=raw(packet)
    case=packet['case']
    task='task:research:'+case
    root='root:green:installation:'+packet['owner']['installation']
    host_id='host:'+root
    scope=dict(basis=digest(packet),answer=digest(packet['answer']),menu=digest(packet['menu']),revision=packet['revision'])
    schema=dict(basis='TEXT',answer='TEXT',menu='TEXT',revision='INTEGER')
    names=sorted(packet['menu'])
    bid_schema=dict(basis='TEXT',question='TEXT',item='TEXT')
    candidates={k:dict(basis=scope['basis'],question=k,item=digest(packet['menu'][k])) for k in names}
    bids={n:packet['menu'][n]['work'] for n in names}
    c=admission(BID,bid_schema,dict(request='TEXT'),bid,host_id,registration_record)
    a=admission(PROJECT,dict(schema,**{k:'TEXT' for k in names}),FIELDS,project,host_id,registration_record)
    b=admission(JOIN,dict(FIELDS,revision='INTEGER'),dict(finding='TEXT'),join,host_id,registration_record)
    inputs=[shared.literal(k,schema[k],v) for k,v in sorted(scope.items())]
    inputs.extend(work.WorkInputBindingV01(k,work.WorkOutputBindingV01(k,'request','TEXT')) for k in names)
    inputs=tuple(sorted(inputs,key=lambda item:item.input_field))
    refs=[work.WorkInputBindingV01(k,work.WorkOutputBindingV01('compare',k,v)) for k,v in FIELDS.items()]
    refs.append(shared.literal('revision','INTEGER',scope['revision']))
    items=[work.WorkItemV01(k,c.definition.definition_id,root,
            tuple(shared.literal(i,bid_schema[i],x) for i,x in sorted(candidates[k].items())),(),(),None,None)
            for k in names]
    items+=[work.WorkItemV01('compare',a.definition.definition_id,root,inputs,(),tuple(names),None,None),
           work.WorkItemV01('present',b.definition.definition_id,root,
                tuple(sorted(refs,key=lambda item:item.input_field)),(),('compare',),None,None)]
    binding=dict(goal='compare nonbinding investigation policies',case=case,intent=packet['intent'],
                 terms=scope,profile=digest(registration_record))
    source=shared.source_context(task,at,growth=binding)
    stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
    until=packet['until']
    intent_ref='intent:'+packet['intent']
    advisory=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
        owner_root_id=root,source_component='radik:research:planning',authority_class='ADVISORY',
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
                                                 bridge_policy_version='radik.mill.utc.v01')
    class Source:
        def read_current_v01(self):
            current()
            tick=int(time.time())
            require(at<=tick<until,'planning_expired_during_work')
            return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:mill:utc',task,tick)
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=args['catalogue'],packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
    context=work.enroll_work_program_v01(host,program,**args,expected_revision=host.state_revision)
    state=dict(source=held,inputs=dict(scope,**bids),candidates=candidates)
    token=_ACTIVE.set(state)
    try:
        final=work.advance_work_program_v01(program,**args,host_map={root:host},continuation_context=context)
        live=work.work_continuation_context_v01(host,task_id=task,expected_revision=host.state_revision)
        require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
            final,context=live,**args)==(True,()),'planning_work')
    finally:
        _ACTIVE.reset(token)
    rows={r.work_id:r for r in final.results}
    parent=rows['present']
    child=rows['compare']
    require({(r.producer_actor_id,r.output_field,r.source_artifact_id,r.downstream_artifact_id)
             for r in child.consumed_fields if r.disposition=='USED'}==
            {(k,'/request',rows[k].result.result_id,child.invocation.work_instance_id) for k in names},
            'portfolio_consumption')
    used={(r.producer_actor_id,r.output_field,r.source_artifact_id,r.downstream_artifact_id)
          for r in parent.consumed_fields if r.disposition=='USED'}
    require(used=={('compare','/'+k,child.result.result_id,parent.invocation.work_instance_id) for k in FIELDS}
        and values(parent.invocation.inputs)==dict(values(child.result.output),revision=scope['revision'])
        and values(parent.result.output)==dict(finding=digest(state['summary'])), 'mill_consumption')
    result=state['result']
    summary=state['summary']
    plain=shared.plain
    return dict(summary=summary,result=result,task=task,case=case,at=at,registration=registration_record,binding=binding,
        source=plain(source),proposal=plain(advisory),program=plain(program),rows=plain(rows),
        events=plain(host.events),attempts=plain(host.work_attempts),
        accounting=plain(work.inspect_work_task_v01(host,task_id=task)))
