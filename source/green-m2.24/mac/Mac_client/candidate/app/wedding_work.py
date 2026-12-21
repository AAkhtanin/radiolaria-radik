"""Exact synthetic seating under an explicit objective and a separate finite parent check."""
from datetime import datetime,timezone
from itertools import product
import json
import time
from config import pilot_genesis
from hedgehog import action_commit_packet_v02 as action,work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi,effect_firewall_v01 as firewall,work_composition_v01 as work
from . import native_authority as native, pure_capability_work as shared
from .public_documents import digest, raw, require, shape
from .wedding import math_v01 as exact, contracts_v01 as contracts

SCOPE='green.local.wedding.1'
COUNT=34650

def decode(case):
    shape(case,'request_ref profile problem problem_ref source_refs bundle')
    problem=contracts.parse_problem_v01(raw(case['problem']),expected_source_bundle_hash=case['bundle'],
                                        expected_source_refs=case['source_refs'])
    require(case['problem_ref']==problem.content_id,'wedding_problem_binding')
    contracts.binding_v01(problem,case['profile'])
    return problem

def partition(model,start,assignments):
    """A bounded disjoint range of the original balanced enumeration."""
    require(type(start) is int and 0<=start and 0<len(assignments)<=COUNT-start,'wedding_partition')
    valid=[list(row) for row in assignments if all(item['satisfied'] for item in model.verdicts(row))]
    return dict(start=start,stop=start+len(assignments),feasible=valid)

def search(case):
    problem=decode(case)
    result=exact.ProblemMathV01(problem).solve(case['profile'])
    return dict(binding=digest(case),selected=list(result['selected']) if result['selected'] else None,
                score=result['optimum'],ties=len(result['tied_optima']),examined=result['evaluated'],
                feasible=len(result['feasible']))

def independent(case):
    """For six disjoint mandatory pairs every legal solution assigns one table per pair."""
    decode(case)
    p=case['problem']
    guests=p['guest_ids']
    conditions=p['hard_conditions']
    pairs=[r['subjects'] for r in conditions if r['predicate']=='TOGETHER']
    require(len(pairs)==6 and sorted(sum(pairs,[]))==sorted(guests),'wedding_pair_scope')
    tables=[v['table_id'] for v in p['table_records']]
    ranked=[]
    for code in product(range(3),repeat=len(pairs)):
        if any(code.count(t)!=2 for t in range(3)):
            continue
        by_guest={g:t for pair,t in zip(pairs,code) for g in pair}
        if any(by_guest[a]==by_guest[b] for r in conditions if r['predicate']=='APART' for a,b in [r['subjects']]):
            continue
        if any(tables[by_guest[r['subjects'][0]]] not in r['tables']
               for r in conditions if r['predicate']=='ALLOWED_TABLES'):
            continue
        together=sum(by_guest[a]==by_guest[b] for a,b in p['familiarity_pairs'])
        score=together if case['profile']=='MIX_CIRCLES_V01' else 2*(len(p['familiarity_pairs'])-together)
        ranked.append((score,[by_guest[g] for g in guests]))
    best,seat=min(ranked) if ranked else (None,None)
    return dict(binding=digest(case),selected=seat,score=best,ties=sum(score==best for score,_ in ranked),
                examined=COUNT,feasible=len(ranked))

def verify_solution(case,claim):
    target=independent(case)
    require(raw(target)==raw(claim),'wedding_global_check')
    report=None
    if claim['selected'] is not None:
        report=exact.validate_assignment_v01(decode(case),claim['selected'],case['profile']).to_plain_v01()
        require(report['status']=='VALID' and report['components']['objective']==claim['score'],'wedding_assignment')
    return dict(status='OPTIMAL' if report else 'UNSAT',check=claim,validation=report,checked_pair_vectors=729)

def evaluate(step,case,source):
    if step=='search':
        require(source==digest(case),'wedding_source')
        return search(case)
    require(step=='verify','wedding_operation')
    return verify_solution(case,source)

def inputs(records):
    return {k:json.loads(v) for k,v in native.values(records).items()}


def valid_inputs(definition,values):
    errors=firewall.validate_capability_values_v01(definition.input_fields,values)
    if not errors and inputs(values)['step'] not in ('search','verify'):
        errors=('unknown_step',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=None,valid=not errors,reason_codes=errors)


def execute(invocation):
    answer=evaluate(**inputs(invocation.inputs))
    return (action.build_action_effect_parameter_record_v01(parameter_name='finding',
            value_type='TEXT',value=raw(answer).decode()),)


def valid_outputs(definition,invocation,values):
    errors=firewall.validate_capability_values_v01(definition.output_fields,values)
    if not errors:
        data=inputs(invocation.inputs)
        expected=independent(data['case']) if data['step']=='search' else verify_solution(data['case'],data['source'])
        if raw(inputs(values)['finding'])!=raw(expected):
            errors=('inconsistent_readback',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admit(build,host):
    meta,review=pilot_genesis.build_facts(build)
    pins=meta['pins']
    require(review.get('wedding')==SCOPE and review['review_decision_sha256'] and
            review['reviewer']!=review['author'] and not review['model_or_effect_execution_allowed'],'wedding_review')
    seen=[hosts.observe_local_capability_code_v01(fn) for fn in (valid_inputs,valid_outputs,execute,evaluate)]
    require(all(x.source_sha256==pins['app/wedding_work.py'] for x in seen),'wedding_callbacks')
    for path,functions in (
        ('app/wedding_work.py',(decode,search,independent,verify_solution)),
        ('app/wedding/math_v01.py',(exact.validate_assignment_v01,)),
        ('app/wedding/contracts_v01.py',(contracts.parse_problem_v01,contracts.binding_v01))):
        require(all(hosts.observe_local_capability_code_v01(fn).source_sha256==pins[path] for fn in functions),
                'wedding_sources')
    def field(name):
        return firewall.build_capability_field_v01(name=name,value_type='TEXT',required=True,consequential=False)
    definition=firewall.build_capability_definition_v01(operation_id='radik.wedding.assignment',version='v01',
        effect_kind='PURE',business_semantics=None,input_fields=tuple(field(k) for k in ('case','source','step')),
        output_fields=(field('finding'),),resource_refs=(),input_validator_ref=seen[0].public_symbol,
        output_validator_ref=seen[1].public_symbol,executor_ref=seen[2].public_symbol,
        code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in seen[:3]))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=valid_inputs,
        output_validator=valid_outputs,executor=execute,catalogue_revision=0,host_instance_ref=host)


def run(build,current,owner,case,until):
    current()
    at=int(time.time())
    root='root:green:installation:'+owner['installation']
    host_id='host:'+root
    cap=admit(build,host_id)
    route='search'
    reply=digest(case)
    binding=dict(goal='Find a feasible optimum or establish infeasibility for the declared seating objective',
                 case=digest(case),profile=case['profile'],problem=case['problem_ref'],request=case['request_ref'])
    task='task:wedding:'+digest(binding)
    source=shared.source_context(task,at,growth=binding)
    stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
    intent='intent:'+digest(binding)
    proposal=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
        artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
        owner_root_id=root,source_component='radik:wedding',authority_class='ADVISORY',
        lifecycle_state='PROPOSED',payload=binding,trace_refs=(intent,task),parent_refs=(source.bsep_packet['packet_id'],),
        time_envelope=dict(pt_created_at=stamp(at),kt_asof=stamp(at),et_observed_at=None,ct_session_anchor=task,
            ttl_seconds=until-at,freshness_class='static',valid_from=stamp(at),valid_to=stamp(until)))
    args=dict(catalogue=(cap,),source_context=source,semantic_proposal=proposal)
    def item(step,operand,dependencies):
        material=(shared.literal('case','TEXT',raw(case).decode()),operand,shared.literal('step','TEXT',raw(step).decode()))
        return work.WorkItemV01(step,cap.definition.definition_id,root,material,(),dependencies,None,None)
    leaf=item(route,shared.literal('source','TEXT',raw(reply).decode()),())
    parent=item('verify',work.WorkInputBindingV01('source',work.WorkOutputBindingV01(route,'finding','TEXT')),(route,))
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
            return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:wedding:utc',task,tick)
    host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(cap,),packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
    context=work.enroll_work_program_v01(host,program,**args,expected_revision=host.state_revision)
    final=work.advance_work_program_v01(program,**args,host_map={root:host},continuation_context=context)
    live=work.work_continuation_context_v01(host,task_id=task,expected_revision=host.state_revision)
    require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
        final,context=live,**args)==(True,()),'wedding_outcome')
    rows={r.work_id:r for r in final.results}
    child,consumer=rows[route],rows['verify']
    used={(r.producer_actor_id,r.output_field,r.source_artifact_id,r.downstream_artifact_id)
          for r in consumer.consumed_fields if r.disposition=='USED'}
    result=inputs(consumer.result.output)['finding']
    require(used=={(route,'/finding',child.result.result_id,consumer.invocation.work_instance_id)}
            and live.snapshot.usage.compute_units==2 and not live.snapshot.usage.model_calls
            and len(host.work_attempts)==2 and all(x.disposition=='COMPLETED' for x in host.work_attempts)
            and result['check']==inputs(child.result.output)['finding'],'wedding_consumption')
    plain=shared.plain
    return dict(task=task,program=plain(program),rows=plain(rows),events=plain(host.events),result=result,
        source=plain(source),proposal=plain(proposal),attempts=plain(host.work_attempts),account=plain(live.snapshot))
