"""Pure integer work and typed reuse on one enrolled native task per Home case."""
import json
import time
from datetime import datetime, timezone
from config import pilot_genesis
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work
from . import pure_capability_work as shared
from .public_documents import digest, raw, require


from . import airline_domain as domain, finite_gt, airline_risk as risk, risk_engine


def plan(kind,changed,inspection=None):
    if inspection is not None:
        require(kind=='airline' and not changed and inspection in domain.inquiry.OPS,'single_inspection')
        return [(inspection,None,None),('screen',None,inspection),('advice','screen',None)]
    if kind=='probe':
        require(not changed,'one_pass')
        return [('left',None,None),('right',None,None)]
    require(kind=='airline','domain')
    return [('screen','@advice' if changed else None,None),('advice','screen',None)]


def evaluate(op,data,left,right):
    require(right is None or op=='screen','unused_right')
    if op in domain.inquiry.OPS:
        require(left is None,'inspection_input')
        return domain.inquiry.inspect(op,data)
    if op in ('left','right'):
        require(data['trial']==op and left is None,'trial')
        return risk.measure(data)
    if op=='screen':
        require(data['prior']==digest(left) and data['revision']==(1 if left is None else 2),'prior_report')
        if left is not None:
            require(left['evidence']['basis']==data['basis'] and left['comparison']['status']=='NO_DEAL_NO_FEASIBLE','prior_window')
        return domain.screen(data,right)
    require(op=='advice' and data==left['packet'],'screen_link')
    return domain.advise(left)


def unpack(records):
    return {r.parameter_name:json.loads(r.value) for r in records}


def checked_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not errors:
        row=unpack(inputs)
        if row['op'] not in {'screen','advice','left','right',*domain.inquiry.OPS}:
            errors=('operation',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not errors,reason_codes=errors)


def execute(invocation):
    output=evaluate(**unpack(invocation.inputs))
    return (action.build_action_effect_parameter_record_v01(parameter_name='value',value_type='TEXT',
            value=raw(output).decode()),)


def checked_outputs(definition, invocation, outputs):
    errors=firewall.validate_capability_values_v01(definition.output_fields,outputs)
    if not errors:
        value=unpack(outputs)['value']
        op=unpack(invocation.inputs)['op']
        if op in domain.inquiry.OPS:
            domain.inquiry.confirm(op,unpack(invocation.inputs)['data'],value)
            valid=True
        elif op in ('left','right'):
            src=unpack(invocation.inputs)['data']
            a,b=src['pieces']
            length=a+b
            valid=(value==dict(source=digest(src),required=length,good=length>src['standard'] and length<=src['extra']))
        else:
            valid=(value==domain.screen(unpack(invocation.inputs)['data'],unpack(invocation.inputs)['right']) if op=='screen' else
               value==domain.advise(unpack(invocation.inputs)['left']))
        if not valid:
            errors=('output_mismatch',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admit(build, host):
    pins,review=pilot_genesis.build_facts(build)
    code=pins['pins']['app/airline_work.py']
    require(review.get('airline')==domain.SCOPE and review['reviewer']!=review['author']
            and review['review_decision_sha256'] and not review['model_or_effect_execution_allowed'],'admission')
    observed=[hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,execute,evaluate,plan)]
    require(all(r.source_sha256==code for r in observed),'origin')
    for mod,callbacks in ((risk,(risk.metrics,risk.apply,risk.fold,risk.minimax,risk.measure,risk.number)),
                          (risk_engine,(risk_engine.metrics,risk_engine.ratio,risk_engine.rank)),
                          (domain.inquiry,(domain.inquiry.allocate,domain.inquiry.rank,domain.inquiry.condition,
                                           domain.inquiry.inspect,domain.inquiry.confirm,domain.inquiry.source)),
                          (domain,(domain.prior_screen,domain.allocation,domain.screen,domain.structure,domain.half_even,domain.advise)),
                          (finite_gt,(finite_gt.compare,finite_gt.relation,finite_gt.solve,finite_gt.test_profile))):
        expected=pins['pins']['app/'+mod.__name__.split('.')[-1]+'.py']
        require(all(hosts.observe_local_capability_code_v01(f).source_sha256==expected for f in callbacks),'strategy_source')
    def field(key):
        return firewall.build_capability_field_v01(name=key,value_type='TEXT',required=True,consequential=False)
    definition=firewall.build_capability_definition_v01(operation_id='radik.airline.advice',version='v01',
        effect_kind='PURE',business_semantics=None,input_fields=tuple(field(k) for k in ('data','left','op','right')),
        output_fields=(field('value'),),resource_refs=(),input_validator_ref=observed[0].public_symbol,
        output_validator_ref=observed[1].public_symbol,executor_ref=observed[2].public_symbol,
        code_sha256s=tuple((r.public_symbol,code) for r in observed[:3]))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=checked_inputs,
        output_validator=checked_outputs,executor=execute,catalogue_revision=0,host_instance_ref=host)


class Task:
    def __init__(self,build,contract,initial,check):
        self.check=check
        self.root=root='root:green:installation:'+contract['owner']['installation']
        self.task=task='task:preparation:'+digest(contract)
        self.kind=contract['choice']['kind']
        self.host=None
        self.host_id='host:'+root
        self.cap=admit(build,self.host_id)
        now=int(time.time())
        self.until=contract['until']
        binding=dict(goal=('Measure two declared personal clearance trials' if self.kind=='probe' else 'Compare eligible declared nonbinding preparation choices and unilateral moves'),
                     contract=digest(contract),kind=self.kind,inputs=digest(initial))
        source=shared.source_context(task,now,growth=binding)
        stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
        intent='intent:'+digest(binding)
        proposal=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
            artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
            owner_root_id=root,source_component='radik:local:preparation',authority_class='ADVISORY',
            lifecycle_state='PROPOSED',payload=binding,trace_refs=(intent,task),parent_refs=(source.bsep_packet['packet_id'],),
            time_envelope=dict(pt_created_at=stamp(now),kt_asof=stamp(now),et_observed_at=None,ct_session_anchor=task,
                ttl_seconds=self.until-now,freshness_class='static',valid_from=stamp(now),valid_to=stamp(self.until)))
        self.common=dict(catalogue=(self.cap,),source_context=source,semantic_proposal=proposal)
        self.intent=intent
        self.at=now

    def context(self):
        return work.work_continuation_context_v01(self.host,task_id=self.task,expected_revision=self.host.state_revision)

    def run(self, data, graph):
        self.check()
        first=self.host is None
        ranked=domain.allocation(data['screen']) if self.kind=='airline' else None
        selected=ranked['selected'] if ranked else None
        require(graph==plan(self.kind,not first,selected) and set(data)=={k for k,*_ in graph},'task_scope')
        if selected:
            require(data[selected]==domain.inquiry.source(data['screen'],selected),'inspection_binding')
        trigger=None
        if not first:
            context=self.context()
            old=context.snapshot.current_revision_id
            trigger=work.build_work_revision_trigger_v01(context,work_id=graph[-1][0],output_field='value')
        def current_id(name):
            return name if first else 'revised_'+name
        def operand(key,node):
            if not node:
                return shared.literal(key,'TEXT','null')
            if node.startswith('@'):
                hist=work.build_work_historical_output_v01(context,revision_id=old,work_id=node[1:],output_field='value')
                return work.WorkInputBindingV01(key,hist)
            return work.WorkInputBindingV01(key,work.WorkOutputBindingV01(current_id(node),'value','TEXT'))
        items=[]
        for name,l,r in graph:
            fields=(shared.literal('data','TEXT',raw(data[name]).decode()),operand('left',l),
                    shared.literal('op','TEXT',raw(name).decode()),operand('right',r))
            dependencies=tuple(sorted(current_id(k) for k in (l,r) if k and not k.startswith('@')))
            items.append(work.WorkItemV01(current_id(name),self.cap.definition.definition_id,self.root,fields,(),dependencies,None,None))
        args=self.common
        source,proposal=args['source_context'],args['semantic_proposal']
        if first:
            candidate=work.build_work_program_candidate_v01(task_id=self.task,previous_revision_id=None,intent_ref=self.intent,
                bsep_ref=source.bsep_packet['packet_id'],semantic_proposal_ref=proposal.artifact_id,catalogue_revision=0,
                budget=work.WorkBudgetV01(2,0,0,2,0) if self.kind=='probe' else work.WorkBudgetV01(len(items),0,0,4,0 if ranked else 1),items=tuple(items),trigger_evidence_refs=(),**args)
            program=work.materialize_work_program_v01(candidate,**args)
            policy=work.build_work_task_policy_v01(candidate,host_instance_ref=self.host_id,
                definition_ids=(self.cap.definition.definition_id,),resource_refs=(),**args)
            bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                         bridge_policy_version='radik.local.utc.v01')
            outer=self
            class Source:
                def read_current_v01(self):
                    outer.check()
                    tick=int(time.time())
                    require(outer.at<=tick<outer.until,'clock')
                    return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:local:utc',outer.task,tick)
            self.host=hosts.build_root_work_execution_host_v01(owning_root_id=self.root,
                registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=args['catalogue'],packet_bindings=(),
                current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),task_policies=(policy,))
            work.enroll_work_program_v01(self.host,program,**args,expected_revision=self.host.state_revision)
        else:
            updated=work.revise_work_program_v01(context,previous_revision_id=old,trigger=trigger,
                items=tuple(items),budget=work.WorkBudgetV01(2,0,0,2,0),**args)
            require(updated.status=='ACTIVE','revision')
            program=updated.program
        prior=len(self.host.work_attempts)
        final=work.advance_work_program_v01(program,**args,host_map={self.root:self.host},continuation_context=self.context())
        require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(
            final,context=self.context(),**args)==(True,()),'outcome')
        history=work.inspect_work_task_history_v01(self.context())
        artifact=history[-1][2]
        rows={r.work_id.removeprefix('revised_'):r for r in final.results}
        attempts=self.host.work_attempts[prior:]
        require(len(attempts)==len(rows)==len(graph) and all(a.disposition=='COMPLETED' for a in attempts),'attempts')
        for op,l,r in graph:
            row=rows[op]
            refs={c.producer_actor_id for c in row.consumed_fields if c.output_field=='/value'
                and c.downstream_artifact_id==row.invocation.work_instance_id and c.disposition=='USED'}
            require(refs=={k[1:] if k.startswith('@') else current_id(k) for k in (l,r) if k},'missing_binding')
        plain=shared.plain
        return dict(task=self.task,rows=plain(rows),account=plain(self.context().snapshot),
                    program=plain(program),artifact=plain(artifact),attempts=plain(attempts),events=plain(self.host.events),
                    source=plain(source),proposal=plain(proposal),trigger=plain(trigger),
                    result=unpack(rows[graph[-1][0]].result.output)['value'])
