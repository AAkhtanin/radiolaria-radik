"""Pure integer work and typed reuse on one enrolled native task per Home case."""
import json
import time
from datetime import datetime, timezone
from config import pilot_genesis
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work
from hedgehog.external_drs import gate5_contracts_v01 as g5
from . import pure_capability_work as shared
from .public_documents import digest, raw, require


def plan(kind, changed):
    # Each dependency is either a current result or a specific native historical field.
    stable, variable, parent = {
        'media': ('photo','frames','preview'),
        'reference': ('datum','batch','correction'),
        'site': ('samples','imported','assessment'),
        'sensor': ('rule','observations','reading')
    }[kind]
    if changed:
        return [(variable, '@'+parent, None), (parent, '@'+stable, variable)]
    return [(stable,None,None), (variable,None,None), (parent,stable,variable)]


def evaluate(op, data, left, right):
    if op == 'photo':
        return dict(pixels=[min(255,p+data['lift']) for p in data['pixels']], edit=data['lift'])
    if op == 'frames':
        start = left['count'] if left else 0
        require(start == data['cursor'] and 0 <= start < data['end'] <= len(data['frames']), 'frame_gap')
        require((left is None) == data['audio'], 'audio_current')
        seq = data['frames'][start:data['end']]
        return dict(start=start, tiles=[[x//2 for x in tile] for tile in seq],
                    audio=data['audio'], previous=digest(left))
    if op == 'preview':
        require(right['audio'] or not data['required'], 'audio_required')
        return dict(photo=digest(left), clip=digest(right), count=right['start']+len(right['tiles']),
                    mode='AUDIO' if right['audio'] else 'SILENT', previous=right['previous'])
    if op == 'datum':
        return dict(reference=g5.integer(data))
    if op == 'batch':
        g5.total(data)
        return dict(observations=data, previous=digest(left))
    if op == 'correction':
        return dict(**g5.calibration(left['reference'],right['observations']),
                    reference=left['reference'], observations=right['observations'], previous=right['previous'])
    if op == 'samples':
        return dict(mean=g5.rational(g5.total(data['values']),len(data['values'])), threshold=data['threshold'])
    if op == 'imported':
        return dict(offset=g5.ratio(data['offset']), read=data['read'], previous=digest(left))
    if op == 'assessment':
        m,off = left['mean'],right['offset']
        answer = g5.rational(g5.add(g5.mul(m['num'],off['den']),g5.mul(off['num'],m['den'])),
                             g5.mul(m['den'],off['den']))
        return dict(adjusted=answer, limit=left['threshold'], read=right['read'], previous=right['previous'],
                    verdict='REVIEW_REQUIRED' if answer['num']>g5.mul(left['threshold'],answer['den']) else 'WITHIN')
    if op == 'rule':
        return dict(limit=data['limit'], age=data['age'])
    if op == 'observations':
        require(len(data['rows'])==2 and {r['channel'] for r in data['rows']}=={'one','two'}, 'independent_pair')
        return dict(rows=data['rows'], tick=data['tick'], previous=digest(left))
    require(op == 'reading','operation')
    require(all(0<=right['tick']-r['observed']<=left['age'] for r in right['rows']), 'expired')
    high=all(r['value']>left['limit'] for r in right['rows'])
    return dict(decision='REVIEW_LOCAL' if high else 'MONITOR_LOCAL',
                sources=digest(right['rows']), tick=right['tick'],previous=right['previous'])


def unpack(records):
    return {r.parameter_name:json.loads(r.value) for r in records}


def checked_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not errors:
        row=unpack(inputs)
        if row['op'] not in {name for k in ('media','reference','site','sensor') for name,*_ in plan(k,False)}:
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
        fields={'photo':'pixels edit','frames':'start tiles audio previous','preview':'photo clip mode count previous',
                'datum':'reference','batch':'observations previous','correction':'n total correction reference observations previous',
                'samples':'mean threshold','imported':'offset read previous','assessment':'adjusted limit read previous verdict',
                'rule':'limit age','observations':'tick rows previous','reading':'decision sources tick previous'}
        if type(value) is not dict or set(value)!=set(fields[op].split()):
            errors=('output_shape',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admit(build, host):
    pins,review=pilot_genesis.build_facts(build)
    code=pins['pins']['app/continuation_work.py']
    require(review.get('continuation')=='green.continuation.1' and review['reviewer']!=review['author']
            and review['review_decision_sha256'] and not review['model_or_effect_execution_allowed'],'admission')
    observed=[hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,execute,evaluate,plan)]
    require(all(r.source_sha256==code for r in observed),'origin')
    def field(key):
        return firewall.build_capability_field_v01(name=key,value_type='TEXT',required=True,consequential=False)
    definition=firewall.build_capability_definition_v01(operation_id='radik.continuation.integer',version='v01',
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
        self.task=task='task:continuation:'+digest(contract)
        self.kind=contract['choice']['kind']
        self.host=None
        self.host_id='host:'+root
        self.cap=admit(build,self.host_id)
        now=int(time.time())
        self.until=contract['until']
        binding=dict(goal='Evaluate local integer observations and their supported revision',
                     contract=digest(contract),kind=self.kind,inputs=digest(initial))
        source=shared.source_context(task,now,growth=binding)
        stamp=lambda x:datetime.fromtimestamp(x,timezone.utc).isoformat()
        intent='intent:'+digest(binding)
        proposal=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id='proposal:'+digest(binding),
            artifact_type='SemanticArchitectProposal',schema_version='v1',transaction_id='transaction:'+task,
            owner_root_id=root,source_component='radik:local:continuation',authority_class='ADVISORY',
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
        require(graph==plan(self.kind,not first) and set(data)=={k for k,*_ in graph},'task_scope')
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
                budget=work.WorkBudgetV01(3,0,0,5,1),items=tuple(items),trigger_evidence_refs=(),**args)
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
