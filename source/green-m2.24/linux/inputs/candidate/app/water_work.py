"""One native two-item Work program per authorized reconciliation receipt."""
from datetime import datetime,timezone
import json
import time
from config import pilot_genesis
from hedgehog import action_commit_packet_v02 as action,work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi,effect_firewall_v01 as firewall,work_composition_v01 as work
from . import water_avf as a, native_authority as native, pure_capability_work as shared
from .public_documents import digest, raw, require, shape


def evaluate(step,case,source):
    if step in a.ROUTES:
        shape(source,'query route origin shipment revision issuer units at until')
        receipt=case['receipt']
        q=case['quotes'][step]
        reason=[]
        if (source['issuer']!=q['issuer'] or source['shipment']!=case['shipment']
                or source['origin']!=q['origin'] or source['route']!=step):
            reason.append('OTHER_SOURCE')
        if (source['revision']!=receipt['revision']+1 or
                not case['tick']<=source['at']<min(receipt['until'],q['until'],source['until'])):
            reason.append('EXPIRED_OR_WRONG_REVISION')
        if type(source['units']) is not int or not 0<=source['units']<=1000:
            reason.append('MISSING_QUANTITY')
        return dict(received=None if reason else source['units'],basis=digest(case),source=digest(source),
                    reasons=reason,route=step)
    require(step=='readiness' and source['basis']==digest(case),'readiness_input')
    return dict(result=a.compare(case,source['received']),check=source)


def inputs(records):
    return {k:json.loads(v) for k,v in native.values(records).items()}


def valid_inputs(definition,values):
    errors=firewall.validate_capability_values_v01(definition.input_fields,values)
    if not errors and inputs(values)['step'] not in (*a.ROUTES,'readiness'):
        errors=('unknown_step',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=None,valid=not errors,reason_codes=errors)


def execute(invocation):
    answer=evaluate(**inputs(invocation.inputs))
    return (action.build_action_effect_parameter_record_v01(parameter_name='finding',
            value_type='TEXT',value=raw(answer).decode()),)


def valid_outputs(definition,invocation,values):
    errors=firewall.validate_capability_values_v01(definition.output_fields,values)
    if not errors and raw(inputs(values)['finding'])!=raw(evaluate(**inputs(invocation.inputs))):
        errors=('inconsistent_readback',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admit(build,host):
    meta,review=pilot_genesis.build_facts(build)
    pins=meta['pins']
    require(review.get('water')==a.SCOPE and review['review_decision_sha256'] and
            review['reviewer']!=review['author'] and not review['model_or_effect_execution_allowed'],'water_review')
    seen=[hosts.observe_local_capability_code_v01(fn) for fn in (valid_inputs,valid_outputs,execute,evaluate)]
    require(all(x.source_sha256==pins['app/water_work.py'] for x in seen),'water_callbacks')
    for mod,functions in ((a,(a.forecast,a.compare,a.priors,a.screen,a.score,a.warning,a.vendor,a.agreement)),
                          (a.risk_engine,(a.risk_engine.rank,a.risk_engine.fraction)),
                          (a.gt,(a.gt.compare,a.gt.relation))):
        expected=pins['app/'+mod.__name__.split('.')[-1]+'.py']
        require(all(hosts.observe_local_capability_code_v01(fn).source_sha256==expected for fn in functions),
                'water_sources')
    def field(name):
        return firewall.build_capability_field_v01(name=name,value_type='TEXT',required=True,consequential=False)
    definition=firewall.build_capability_definition_v01(operation_id='radik.water.reconcile',version='v01',
        effect_kind='PURE',business_semantics=None,input_fields=tuple(field(k) for k in ('case','source','step')),
        output_fields=(field('finding'),),resource_refs=(),input_validator_ref=seen[0].public_symbol,
        output_validator_ref=seen[1].public_symbol,executor_ref=seen[2].public_symbol,
        code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in seen[:3]))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=valid_inputs,
        output_validator=valid_outputs,executor=execute,catalogue_revision=0,host_instance_ref=host)


def run(build,current,owner,case,route,reply,until):
    current()
    at=int(time.time())
    root='root:green:installation:'+owner['installation']
    host_id='host:'+root
    cap=admit(build,host_id)
    binding=dict(goal='Validate a warehouse count and advise on invoice review',case=digest(case),
                 route=route,source=digest(reply))
    task='task:water:'+digest(binding)
    source=shared.source_context(task,at,growth=binding)
    stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
    intent='intent:'+digest(binding)
    proposal=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
        owner_root_id=root,source_component='radik:water',authority_class='ADVISORY',
        lifecycle_state='PROPOSED',payload=binding,trace_refs=(intent,task),parent_refs=(source.bsep_packet['packet_id'],),
        time_envelope=dict(pt_created_at=stamp(at),kt_asof=stamp(at),et_observed_at=None,ct_session_anchor=task,
            ttl_seconds=until-at,freshness_class='static',valid_from=stamp(at),valid_to=stamp(until)))
    args=dict(catalogue=(cap,),source_context=source,semantic_proposal=proposal)
    def item(step,operand,dependencies):
        material=(shared.literal('case','TEXT',raw(case).decode()),operand,shared.literal('step','TEXT',raw(step).decode()))
        return work.WorkItemV01(step,cap.definition.definition_id,root,material,(),dependencies,None,None)
    leaf=item(route,shared.literal('source','TEXT',raw(reply).decode()),())
    parent=item('readiness',work.WorkInputBindingV01('source',work.WorkOutputBindingV01(route,'finding','TEXT')),(route,))
    candidate=work.build_work_program_candidate_v01(task_id=task,previous_revision_id=None,intent_ref=intent,
        bsep_ref=source.bsep_packet['packet_id'],semantic_proposal_ref=proposal.artifact_id,catalogue_revision=0,
        budget=work.WorkBudgetV01(2,0,0,2,0),items=(leaf,parent),trigger_evidence_refs=(),**args)
    program=work.materialize_work_program_v01(candidate,**args)
    policy=work.build_work_task_policy_v01(candidate,host_instance_ref=host_id,
        definition_ids=(cap.definition.definition_id,),resource_refs=(),**args)
    bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                 bridge_policy_version='radik.local.utc.v01')
    class Source:
        def read_current_v01(self):
            current()
            tick=int(time.time())
            require(at<=tick<until,'clock')
            return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:water:utc',task,tick)
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(cap,),packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
    context=work.enroll_work_program_v01(host,program,**args,expected_revision=host.state_revision)
    final=work.advance_work_program_v01(program,**args,host_map={root:host},continuation_context=context)
    live=work.work_continuation_context_v01(host,task_id=task,expected_revision=host.state_revision)
    require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
        final,context=live,**args)==(True,()),'water_outcome')
    rows={r.work_id:r for r in final.results}
    child,consumer=rows[route],rows['readiness']
    used={(r.producer_actor_id,r.output_field,r.source_artifact_id,r.downstream_artifact_id)
          for r in consumer.consumed_fields if r.disposition=='USED'}
    result=inputs(consumer.result.output)['finding']
    require(used=={(route,'/finding',child.result.result_id,consumer.invocation.work_instance_id)}
            and live.snapshot.usage.compute_units==2 and not live.snapshot.usage.model_calls
            and len(host.work_attempts)==2 and all(x.disposition=='COMPLETED' for x in host.work_attempts)
            and result['check']==inputs(child.result.output)['finding'],'water_consumption')
    plain=shared.plain
    return dict(task=task,program=plain(program),rows=plain(rows),events=plain(host.events),result=result,
        source=plain(source),proposal=plain(proposal),attempts=plain(host.work_attempts),account=plain(live.snapshot))
