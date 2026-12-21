"""Single-site teaching Work and the two bounded local mock capabilities."""
import json
from .events_v01 import SITE
from .outbox_v01 import Outbox
from .evidence_v01 import plain
from hedgehog import action_commit_packet_v02 as a, work_execution_host_v01 as hosts
from hedgehog.kernel import work_composition_v01 as w, abi_v01 as abi
from . import contracts_v01 as c, capability_registry_v01 as caps, kernel_adapter_v01 as k


class Local:
    def __init__(self, directory, identity, expires, check):
        self.directory=directory
        directory.mkdir(mode=0o700)
        self.outbox=Outbox(directory/'reports')
        self.id=identity
        self.root='SiteSafetyRoot:'+self.id
        self.check=check
        self.source=k.CurrentSource()
        self.version=0
        self.expires=expires
        self.executed={}
        self.trace=[]
        self.expected=None
        self.signal=False
        self.catalogue=caps.catalogue(self.root,self.id)
        self.host=hosts.build_root_work_execution_host_v01(owning_root_id=self.root,registry=a.build_empty_action_commit_packet_registry_v02(),
            catalogue=self.catalogue,packet_bindings=(),current_dependency_observations=(),logical_time_bridge=self.source.snapshot.logical_time_bridge,
            trusted_source=self.source)

    def journal(self, name, **values):
        self.trace.append(dict(step=name,values=values,revision=self.host.revision))

    def evaluate(self, records, tick):
        now=self.source.sample().evaluation_time
        material=dict(records=records,tick=tick,site=SITE,policy=c.POLICY,purpose='local')
        source,intake=k.local_source(material,self.id,self.root,now)
        operation='sentinel.observability.v01'
        proposal_material=material
        proposal=abi.build_kernel_artifact_v01(abi_version='v1.0',artifact_id=c.identity('consumer',proposal_material),artifact_type='SemanticArchitectProposal',
            schema_version='v1',transaction_id='transaction:'+self.id,owner_root_id=self.root,source_component='sentinel:local_intake',
            authority_class='ADVISORY',lifecycle_state='PROPOSED',payload=proposal_material,trace_refs=('intent:'+self.id,),
            parent_refs=(source.bsep_packet['packet_id'],),time_envelope=dict(pt_created_at=k.stamp(now),kt_asof=k.stamp(now),et_observed_at=None,
                ct_session_anchor=self.id,ttl_seconds=3600,freshness_class='static',valid_from=k.stamp(now),valid_to=k.stamp(now+3600)))
        admitted=next(v for v in self.catalogue if v.definition.operation_id==operation)
        item=w.WorkItemV01('consume',admitted.definition.definition_id,self.root,(w.WorkInputBindingV01('material',
            w.WorkLiteralV01(caps.records(dict(material=('TEXT',c.canonical(material).decode())))[0])),),(),(),None,None)
        common=dict(catalogue=self.catalogue,source_context=source,semantic_proposal=proposal)
        candidate=w.build_work_program_candidate_v01(task_id=self.id,previous_revision_id=None,intent_ref='intent:'+self.id,
            bsep_ref=source.bsep_packet['packet_id'],semantic_proposal_ref=proposal.artifact_id,catalogue_revision=0,
            budget=w.WorkBudgetV01(1,0,0,1,0),items=(item,),trigger_evidence_refs=(),**common)
        program=w.materialize_work_program_v01(candidate,**common)
        results=w.advance_work_program_v01(program,host_map={self.root:self.host},**common)
        c.require(len(results)==1 and results[0].status=='COMPLETED','actual_typed_consumer')
        artifact=w.work_program_result_to_artifact_v01(program,results,host_map={self.root:self.host},**common)
        self.program=program
        result=json.loads(caps.values(results[0].result.output)['material'])
        review=k.root_review(self.root,'transaction:'+self.id,c.identity('observation_work',result),self.id,
            dict(actual_work=results[0].status=='COMPLETED',input_consumed=result['input_sha256']==c.digest(material)),
            artifact.artifact_id,program.candidate.bsep_ref,program.topology_artifact.artifact_id,
            self.source.sample().evaluation_time,claim_value=result)
        self.used=dict(artifact=artifact.artifact_id,result=c.digest(result),accepted=review[2].decision_id)
        return dict(material=material,result=result,program=plain(program.candidate),work=plain(results),
                    root=plain(review[2]),intake=plain(intake[2]),used=self.used)

    def authorization_fact(self, value):
        return dict(command=value,current_work=self.used,task=self.id)

    def read_signal(self):
        return json.loads((self.directory/'signal.json').read_bytes())

    def validate_effect(self, inputs):
        self.check()
        c.require(inputs['session']==self.id and inputs['version']==self.version,'current_local_invocation')
        c.require(self.source.snapshot.evaluation_time < self.expires,'monitoring_expired')
        command=json.loads(inputs['command'])
        c.require(command==self.expected and bool(command['basis_ref']),'current_command')
        if command['op']=='QUEUE_INCIDENT_REPORT':
            c.require(self.signal and command['report']['classification']=='TEST' and
                      len(c.canonical(command['report']))<8192,'local_report')
        else:
            c.require(command['op']=='SET_LOCAL_SIGNAL_STATE' and command['state'] in ('ON','OFF'),'local_signal')

    def execute_effect(self, inputs, invocation_id):
        self.validate_effect(inputs)
        c.require(invocation_id not in self.executed,'already_applied')
        command=self.expected
        if command['op']=='QUEUE_INCIDENT_REPORT':
            result=self.outbox.queue(command['report'])
        else:
            self.signal=command['state']=='ON'
            result=dict(signal=self.signal,cadence_seconds=c.POLICY['normal_cadence_seconds'],next_intake=0)
            path=self.directory/'signal.json'
            pending=path.with_suffix('.pending')
            with pending.open('xb') as f:
                f.write(c.canonical(dict(signal=self.signal,receipt_ref=invocation_id)))
            pending.replace(path)
        result.update(op=command['op'],invocation_id=invocation_id,adapter_kind='DETERMINISTIC_MOCK')
        self.executed[invocation_id]=result
        return result

    def apply(self, value, checks):
        self.check()
        self.expected=value
        first=len(self.trace)
        token=caps.EXECUTION.set(self)
        try:
            effect=k.dispatch(self,value,checks)
        finally:
            self.expected=None
            caps.EXECUTION.reset(token)
        effect.update(command=value,checks=checks,trace=self.trace[first:],basis=self.last_prepared_fact)
        result=receipt(effect,self.id,value,self.used)
        c.require(self.executed[result['invocation_id']]==result,'local_host_result')
        if value['op']=='QUEUE_INCIDENT_REPORT':
            c.require(self.outbox.read(result['message_id'])==c.canonical(value['report']),'report_readback')
        else:
            c.require(self.read_signal()==dict(signal=result['signal'],receipt_ref=result['invocation_id']),'signal_readback')
        return effect


def receipt(effect, task, command, used):
    original=effect['receipt']
    payload=original['payload']
    root=effect['root_decision']
    ev=k.fw.native_execution_evidence_from_plain_data_v01(payload['execution_evidence'])
    inv=ev.invocation
    result=json.loads(effect['output']['material'])
    c.require(original['owner_root_id']==inv.owning_root_id=='SiteSafetyRoot:'+task
              and root['decision']=='ACCEPT' and payload['root_decision_id']==root['decision_id']
              and payload['selected_candidate_id']==root['selected_candidate_id']
              and payload['mock_execution_status']=='PASS' and payload['real_world_effects_count']==0
              and payload['future_permission_created'] is False
              and inv.task_id==task and inv.packet_id==effect['packet_id']
              and inv.invocation_id==ev.result.invocation_id==result['invocation_id']
              and caps.values(inv.inputs)==dict(session=task,version=0,command=c.canonical(command).decode())
              and effect['command']==command and effect['basis']==dict(command=command,current_work=used,task=task)
              and caps.values(ev.result.output)==effect['output']
              and effect['output']['fingerprint']==c.identity('result',result)
              and result['op']==command['op'] and result['adapter_kind']=='DETERMINISTIC_MOCK','receipt_binding')
    if command['op']=='SET_LOCAL_SIGNAL_STATE':
        c.require(result['signal'] is (command['state']=='ON'),'signal_binding')
    else:
        c.require(result['message_id']==c.identity('message',command['report'])
                  and result['payload_sha256']==c.digest(command['report']),'queue_binding')
    return result
