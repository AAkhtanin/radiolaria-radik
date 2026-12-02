"""Explicit game-bank native packet corridor; no SAVE/training grant is reused."""
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass,fields,is_dataclass,replace
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import time
from hedgehog import action_commit_packet_v02 as action,work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi,effect_firewall_v01 as firewall
from hedgehog.kernel import root_decision_v01 as roots,semantic_work_v01 as semantic
from hedgehog.kernel import transition_registry_v01 as transitions,trust_model_v01 as trust
from . import game_protocol as protocol
POLICY='green.game_bank.v01'
OP='radik.game_bank.debit.v01'
ACTION_CLASS='mock_action:game_bank_debit'
EFFECT_CLASS='GAME_BANK_LEDGER'
RESOURCE='game:local_bank_ledger'
NAMESPACE='radik.game_bank'
ADAPTER='mock_adapter:game_bank_ledger'
CORRIDOR='radik.local.mock'
CURRENT=ContextVar('green_game_bank_job',default=None)
_OWNER=None
SHAPE=(('order_id','REFERENCE'),('order_sha256','TEXT'),('payer','REFERENCE'),('payee','REFERENCE'),
    ('amount_minor','INTEGER'),('currency','TEXT'),('draft_sha256','TEXT'))


def bind_owner(folder,grant):
    global _OWNER
    require(_OWNER is None and grant['process_id']==os.getpid(),'game_scope_origin')
    _OWNER=(Path(folder)/('game_grant_'+str(grant['epoch'])+'.json'),canonical(grant),os.getpid())
    current_owner()


def current_owner():
    require(_OWNER is not None and _OWNER[2]==os.getpid(),'game_scope_missing')
    path,raw,_=_OWNER
    require(path.read_bytes()==raw,'game_scope_changed')
    value=json.loads(raw);now=int(time.time())
    require(value['issued_at']<=now<value['valid_until'],'game_scope_expired')
    require(value['provider_calls_allowed']==value['real_bank_actions_allowed']==0,'game_real_effect_forbidden')
    return value

def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def plain(value):
    """Portable evidence only: live origins, callbacks and Host objects are omitted."""
    if isinstance(value, abi.KernelArtifactV01):
        return abi.kernel_artifact_to_plain_dict_v01(value)
    if is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in fields(value) if not f.name.startswith("_")}
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if type(value) is bytes:
        return dict(bytes=len(value), sha256=digest(value))
    require(value is None or type(value) in (str, int, float, bool), "evidence_nonportable_value")
    return value


def stamp(now):
    return datetime.fromtimestamp(now, timezone.utc).isoformat()


def records(data):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=n, value_type=k, value=v)
        for n, (k, v) in sorted(data.items()))


def values(data):
    return {v.parameter_name: v.value for v in data}


def root_review(candidate_id, material, checks, now, *, transaction_id, predicate="radik_document_validation",
                subject="radik:documents", owning_root_id="root:radik", root=None, task_id=None,
                bsep_ref=None, topology_ref=None, permission_ref=None, temporal=True):
    root_id = root or owning_root_id
    require(type(now) is int and checks and all(type(v) is bool for v in checks.values()), "root_adapter_checks")
    evidence_ref = "radik:evidence:" + digest(material)
    request = semantic.build_semantic_work_request_v01(request_id="radik:review:" + digest(dict(candidate=candidate_id, time=now)),
        transaction_id=transaction_id, target_root_id=root_id, runtime_topology_ref=topology_ref or "radik:local_review",
        bounded_context_refs=(evidence_ref,), permitted_actor_ids=("radik:independent_validator",),
        permitted_contribution_modes=("DETERMINISTIC",), requested_subjects=(subject,),
        required_evidence_classes=("DEPENDENCY_EVIDENCE",), forbidden_claims=("authority_creation",))
    evidence = semantic.build_evidence_binding_v01(evidence_id="binding:" + evidence_ref, evidence_ref=evidence_ref,
        evidence_class="DEPENDENCY_EVIDENCE", source_component_id="radik:independent_validator",
        provenance_ref="radik:trusted_current_adapter", evidence_state="PRESENT")
    claim = semantic.build_normalized_claim_v01(claim_id=candidate_id, subject=subject, predicate=predicate,
        object_or_value=material, time_envelope_ref="radik:time:" + str(now), provenance_refs=(evidence_ref,),
        evidence_refs=(evidence.evidence_id,), confidence_micros=1000000,
        source_role="deterministic_runtime", source_mode="DETERMINISTIC")
    contribution = semantic.build_actor_contribution_v01(contribution_id="contribution:" + request.request_id,
        request_id=request.request_id, actor_id="radik:independent_validator", actor_role="deterministic_runtime",
        contribution_mode="DETERMINISTIC", bsep_projection_ref=bsep_ref or "radik:local_validation",
        scope=task_id or subject, bounded_context_refs=(evidence_ref,), claims=(claim,), evidence_bindings=(evidence,),
        constraint_bindings=(), uncertainty_bindings=(), requested_validators=tuple(sorted(checks)), forbidden_claims_observed=())
    packet = semantic.build_root_review_packet_from_contributions_v01(request=request, contributions=(contribution,),
        trust_profiles=trust.build_default_component_trust_profiles_v01())
    passed = all(checks.values())
    kernel = roots.build_root_decision_kernel_v01()
    root_input = roots.build_root_decision_input_v01(transaction_id=transaction_id, target_root_id=root_id,
        root_review_packet=packet,
        post_vv_bundle=dict(bundle_id="checks:" + digest(checks), post_vv_passed=passed,
            validated_candidate_ids=[candidate_id] if passed else [], rejected_candidate_ids=[] if passed else [candidate_id],
            required_evidence_refs=[evidence_ref], provided_evidence_refs=[evidence_ref],
            hard_failure_reasons=[] if passed else ["candidate_validation_failed"]),
        gt_advisory=dict(advisory_id="radik:gt:" + digest(dict(candidate=candidate_id, checks=checks)),
            candidate_ids=[candidate_id], selected_candidate_id=candidate_id,
            score_micros_by_candidate={candidate_id: 1000000 if passed else 0},
            source_artifact_type="GTAdvisoryReport", source_lifecycle_state="VALIDATED", actor_role="gt",
            attempted_effect="CREATE_ROOT_DECISION", target_artifact_type="RootDecision", advisory_only=True,
            creates_final_output=False, requests_effect=False),
        policy_state=dict(policy_id=POLICY, identity_passed=True, scope_passed=passed, hard_policy_passed=passed,
            allow_accept=passed, conflict_policy="DEFER", no_candidate_policy="NO_UPDATE"),
        permission_state=dict(permission_required=permission_ref is not None, user_permission_present=permission_ref is not None,
            permission_scope_valid=passed, permission_ref=permission_ref),
        temporal_state=dict(temporal_valid=temporal, expired=not temporal, not_before_satisfied=True,
            time_envelope_ref="radik:time:" + str(now)),
        conflict_state=dict(material_unresolved_conflict=bool(packet.conflict_set_ids), conflict_set_ids=list(packet.conflict_set_ids)),
        prior_root_state=dict(prior_decision_id=None, prior_decision=None, prior_selected_candidate_id=None))
    result = roots.decide_root_v01(kernel=kernel, decision_input=root_input)
    require(not roots.validate_root_decision_result_v01(kernel=kernel, decision_input=root_input, result=result), "root_invalid_result")
    return kernel, root_input, result


def root_plain(review):
    kernel, root_input, result = review
    require(not roots.validate_root_decision_result_v01(kernel=kernel, decision_input=root_input, result=result), "root_invalid_result")
    return dict(kernel=plain(kernel), input=roots.root_decision_input_to_plain_dict_v01(root_input),
        result=roots.root_decision_result_to_plain_dict_v01(result))



def scoped_review(candidate,material,checks,*,root,task,consent_ref):
    scope=current_owner()
    require(scope['root']==root,'game_review_owner')
    return root_review(candidate,material,checks,int(time.time()),transaction_id=task,
        owning_root_id=root,task_id=task,subject='game:order',predicate='game_order_policy',permission_ref=consent_ref)

@dataclass(frozen=True)
class PacketProfile:
    operation: str
    action_class: str
    effect_class: str
    resource: str
    namespace: str
    adapter: str
    object_prefix: str
    lifecycle: str
    policy: str


BANK_PACKET = PacketProfile(OP,ACTION_CLASS,EFFECT_CLASS,RESOURCE,NAMESPACE,ADAPTER,
                             'game:bank_effect:','green.game_bank_lifecycle.v01',POLICY)


def prepare_payment(admitted, inputs, source, checks, *, root_id, task_id, transaction_id, consent_ref):
    """Prepare the unchanged bank payment policy using the common packet lifecycle."""
    return prepare_packet(BANK_PACKET,admitted,inputs,source,checks,root_id=root_id,
                          task_id=task_id,transaction_id=transaction_id,consent_ref=consent_ref)


def prepare_packet(domain, admitted, inputs, source, checks, *, root_id, task_id, transaction_id, consent_ref):
    """Prepare authority for a locally admitted capability and a current consent."""
    operation=domain.operation
    require(admitted.definition.operation_id==operation,'game_capability_operation')
    action_class,effect_class,resource=domain.action_class,domain.effect_class,domain.resource
    namespace,adapter=domain.namespace,domain.adapter
    object_prefix,lifecycle=domain.object_prefix,domain.lifecycle
    current = source.current()
    clock = source.sample()
    now = clock.evaluation_time
    expires = current["policy"]["valid_to"]
    require(expires > now and consent_ref == current["policy"]["consent_ref"], "game_no_current_consent")
    object_ref = object_prefix + digest(dict(task=task_id, inputs=values(inputs)))
    dep_id = "radik:dependency:" + digest(dict(task=task_id, object_ref=object_ref))
    sha = source.scope_sha256(current)
    ref = "radik:source_scope:" + sha
    provenance = ("radik:trusted_intake:" + task_id,)
    env = action.build_action_dependency_time_envelope_id_v01(dependency_id=dep_id, evidence_ref=ref,
        content_sha256=sha, freshness_policy_id=domain.policy, source_provenance_refs=provenance,
        valid_from_utc=now, valid_to_utc=expires)
    dependency_record = action.build_dependency_set_candidate_record_v01(dependency_id=dep_id,
        dependency_class="DOMAIN_AUTHORIZATION_INPUT", evidence_ref=ref, content_sha256=sha, requirement_class="MANDATORY",
        time_envelope_id=env, freshness_policy_id=domain.policy, source_provenance_refs=provenance, expected_accepting_local_root_id=root_id)
    dependency = action.build_dependency_set_candidate_v01(dependency_records=(dependency_record,))
    policy = action.build_action_authority_policy_profile_v01(policy_version=domain.policy, owning_local_root_id=root_id,
        authority_rule_refs=("radik:current_local_root",), kill_switch_condition_refs=("radik:policy_withdrawn",),
        retry_policy="NON_CONSUMING_RETRY", supersession_policy="ROOT_DECISION_ONLY", logical_effect_namespace=operation,
        allowed_logical_effect_classes=(effect_class,), allowed_business_object_namespaces=(namespace,),
        allowed_corridor_classes=(CORRIDOR,))
    packet = action.build_native_action_commit_packet_v01(transaction_id=transaction_id, owning_local_root_id=root_id,
        canonical_permission_ref=consent_ref, selected_canonical_action=action_class,
        normalized_subject_scope=action.build_action_subject_scope_profile_v01(included_subject_refs=(root_id,), excluded_subject_refs=()),
        normalized_target_scope=action.build_action_target_scope_profile_v01(included_target_refs=(resource,), excluded_target_refs=()),
        normalized_permission_scope=action.build_action_permission_scope_profile_v01(allowed_action_classes=(action_class,),
            forbidden_action_classes=(), allowed_adapter_ids=(adapter,), forbidden_adapter_ids=(),
            required_approval_refs=(consent_ref,), prohibited_effect_classes=()),
        adapter_binding=action.build_action_adapter_binding_profile_v01(corridor_class=CORRIDOR,
            adapter_id=adapter, adapter_kind="DETERMINISTIC_MOCK", adapter_version="v01"),
        dependency_candidate=dependency, temporal_authority=action.build_action_temporal_authority_profile_v01(issued_at_utc=now,
            expires_at_utc=expires, ttl_seconds=expires-now, temporal_policy_version=domain.policy), authority_policy=policy,
        business_object_identity=action.build_action_business_object_identity_profile_v01(business_object_class="DOMAIN_OBJECT",
            business_object_namespace=namespace, business_object_ref=object_ref, owning_effect_root_id=root_id),
        consequential_effect_parameters=action.build_action_consequential_effect_parameters_profile_v01(
            amount_decimal=None, currency_code=None, quantity_decimal=None, parameter_records=inputs),
        evaluation_time=now, evaluation_time_source=clock.evaluation_time_source, evaluation_context_id=clock.evaluation_context_id,
        admitted_capability=admitted, inputs=inputs)
    candidate_id = packet.authorization_candidate.root_packet_authorization_candidate_id
    review = root_review(candidate_id, dict(candidate_id=candidate_id, candidate_kind="PACKET_AUTHORIZATION"), checks, now,
        transaction_id=transaction_id, owning_root_id=root_id, task_id=task_id, predicate="root_packet_authorization_candidate",
        permission_ref=consent_ref, temporal=packet.temporal_evaluation.executable)
    require(review[2].decision == "ACCEPT", "game_root_refused")
    root_data = roots.root_decision_input_to_plain_dict_v01(review[1])
    kwargs = {k: root_data[k] for k in ("post_vv_bundle", "gt_advisory", "policy_state", "permission_state",
        "temporal_state", "conflict_state", "prior_root_state")}
    kwargs["policy_state"]["policy_id"] = packet.authority_policy_fingerprint
    kwargs["temporal_state"]["time_envelope_ref"] = packet.temporal_authority_fingerprint
    required = [r.evidence_ref for r in dependency.dependency_records if r.requirement_class == "MANDATORY"]
    for key in ("required_evidence_refs", "provided_evidence_refs"):
        kwargs["post_vv_bundle"][key] = sorted(set(kwargs["post_vv_bundle"][key] + required))
    root_input = roots.build_root_decision_input_v01(transaction_id=transaction_id, target_root_id=root_id,
        root_review_packet=review[1].root_review_packet, **kwargs)
    review = review[0], root_input, roots.decide_root_v01(kernel=review[0], decision_input=root_input)
    projection = action.build_root_decision_candidate_projection_v01(candidate_kind="PACKET_AUTHORIZATION",
        projected_candidate_id=candidate_id, root_decision_kernel=review[0], root_decision_input=review[1], root_decision_result=review[2])
    bound = action.build_native_root_bound_action_commit_packet_v01(canonical_projection=packet, root_decision_projection=projection)
    profile = transitions.build_action_packet_transition_registry_profile_v01()
    events = []
    packet_id = bound.packet_identity.packet_id
    for rule_id in ("g2a_t01_activate_root_authorization", "g2a_t02_queue", "g2a_t03_pending"):
        rule = transitions.lookup_action_packet_transition_rule_v01(registry=profile, transition_rule_id=rule_id)
        bindings = tuple(action.build_transition_evidence_binding_v01(action_packet_transition_registry_profile=profile,
            transition_rule_id=rule_id, evidence_code=code, evidence_ref="radik:lifecycle:" + digest(dict(packet=packet_id, code=code)),
            evidence_sha256=digest(dict(packet=packet_id, root=review[2].decision_id, code=code)),
            validator_profile_id=lifecycle) for code in rule.required_evidence_codes)
        attempt = action.build_action_execution_attempt_identity_v01(packet_id=packet_id,
            idempotency_key=packet.idempotency_identity.idempotency_key, attempt_ordinal=1,
            evaluation_context_id=clock.evaluation_context_id) if rule_id == "g2a_t03_pending" else None
        event = action.build_action_packet_transition_event_v01(action_packet_transition_registry_profile=profile,
            transition_rule_id=rule_id, packet_id=packet_id, idempotency_key=packet.idempotency_identity.idempotency_key,
            previous_transition_event_id=events[-1].transition_event_id if events else None, owning_local_root_id=root_id,
            root_decision_ref=review[2].decision_id if not events else None, transition_evidence_bindings=bindings,
            dependency_set_candidate_fingerprint=packet.dependency_set_candidate_fingerprint,
            temporal_authority_fingerprint=packet.temporal_authority_fingerprint, evaluation_time=now,
            evaluation_time_source=clock.evaluation_time_source, evaluation_context_id=clock.evaluation_context_id,
            execution_attempt_identity=attempt, receipt_ref=None)
        if not events:
            reserve = action.build_idempotency_disposition_event_v01(idempotency_key=packet.idempotency_identity.idempotency_key,
                event_class="RESERVE", from_disposition="UNCLAIMED", to_disposition="RESERVED", from_owner_packet_id=None,
                to_owner_packet_id=packet_id, previous_disposition_event_id=None, cause_transition_event_ids=(event.transition_event_id,),
                root_decision_ref=review[2].decision_id, predecessor_packet_id=None, successor_packet_id=None,
                evidence_refs=tuple(sorted(b.transition_evidence_binding_id for b in bindings if b.evidence_code in
                    ("packet_genesis_valid", "source_root_authorization_valid", "idempotency_acquisition_valid"))),
                evaluation_time=now, evaluation_time_source=clock.evaluation_time_source, evaluation_context_id=clock.evaluation_context_id)
        events.append(event)
    step = action.build_common_corridor_step_v01(transaction_id=transaction_id, owning_local_root_id=root_id,
        packet_id=packet_id, authorization_candidate_id=candidate_id, action_class=packet.selected_canonical_action,
        adapter_binding=packet.adapter_binding, subject_scope=packet.normalized_subject_scope, target_scope=packet.normalized_target_scope,
        effect_parameters=packet.normalized_effect_parameters, issued_at_utc=now, expires_at_utc=expires)
    corridor = action.build_common_contract_fulfillment_corridor_v01(transaction_id=transaction_id, owning_local_root_id=root_id,
        packet_id=packet_id, corridor_class=CORRIDOR, steps=(step,))
    source.add_dependency(dependency_record, now, expires)
    return dict(root_bound=bound, corridor=corridor, corridor_step=step, transition_events=tuple(events), disposition_event=reserve,
        inputs=inputs, admission_id=admitted.admission_id), review, dependency_record, expires


def inputs(definition,values_):
    errors=firewall.validate_capability_values_v01(definition.input_fields,values_)
    if not errors:
        try:
            job=CURRENT.get();require(job is not None and values(values_)==job['inputs'],'game_input_binding')
            job['authorize']()
        except (ValueError,KeyError,TypeError) as error:errors=(str(error),)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values_,invocation_id=None,
        valid=not errors,reason_codes=errors)


def execute(invocation):
    job=CURRENT.get()
    require(job is not None and invocation.packet_id==job['packet'] and invocation.owning_root_id==protocol.BANK_ROOT
        and values(invocation.inputs)==job['inputs'],'game_executor_binding')
    job['authorize']()
    require(job['ledger'].db.in_transaction and int(time.time())<job['expires'],'game_executor_current_boundary')
    order=job['order'];before=job['before']
    body=dict(version='green.game_debit_core.v01',state='POSTED',order_id=order['order_id'],order_sha256=protocol.c.sha(order),
        payer=order['payer'],payee=order['payee'],amount_minor=order['amount_minor'],currency=order['currency'],
        draft_id=order['draft_id'],draft_sha256=order['draft_sha256'],offer_pointer_ref=order['offer_pointer_ref'],
        offer_body_sha256=order['offer_body_sha256'],consumed_work_ref=order['consumed_work_ref'],
        bank=protocol.BANK_ROOT,balance_before_minor=before['balance_minor'],
        balance_after_minor=before['balance_minor']-order['amount_minor'],reason='SUFFICIENT_GAME_FUNDS',
        packet_ref=job['packet'],root_decision_ref=job['decision'],simulated=True,fulfillment=False)
    body['core_id']='gameeffectcore:'+protocol.c.sha(body)
    job['after']=job['ledger'].post_provisional(job,body);job['body']=body
    return records(dict(sha256=('TEXT',protocol.c.sha(body))))


def outputs(definition,invocation,result):
    errors=firewall.validate_capability_values_v01(definition.output_fields,result)
    job=CURRENT.get()
    if not errors:
        if job is None or not job.get('body') or values(result).get('sha256')!=protocol.c.sha(job['body']):
            errors=('game_output_readback_binding',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=result,invocation_id=invocation.invocation_id,
        valid=not errors,reason_codes=errors)


def admit(root):
    scope=current_owner();require(root==scope['root']==protocol.BANK_ROOT,'game_capability_owner')
    funcs=inputs,outputs,execute
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in funcs)
    require(all(x.source_sha256==scope['bank_action_source_sha256'] for x in observed),'game_callback_admitted_source')
    semantics=firewall.build_capability_business_semantics_v01(operation_key=OP,selected_action_class=ACTION_CLASS,
        logical_effect_class=EFFECT_CLASS,logical_effect_namespace=OP,business_object_class='DOMAIN_OBJECT',
        business_object_namespace=NAMESPACE,input_bindings=tuple(firewall.build_capability_business_input_binding_v01(
            input_name=n,source_kind='RECORD',source_name=n,value_type=t) for n,t in SHAPE))
    definition=firewall.build_capability_definition_v01(operation_id=OP,version='v01',effect_kind='MOCK_CONSEQUENTIAL',
        business_semantics=semantics,input_fields=tuple(firewall.build_capability_field_v01(name=n,value_type=t,
            required=True,consequential=True) for n,t in SHAPE),
        output_fields=(firewall.build_capability_field_v01(name='sha256',value_type='TEXT',required=True,consequential=False),),
        resource_refs=(RESOURCE,),input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in observed))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=inputs,output_validator=outputs,executor=execute,
        catalogue_revision=0,host_instance_ref='host:'+root)


class Source:
    def __init__(self,job):
        self.job=job;self.task_id=job['order']['order_id'];self.dependencies={}
        now=int(time.time())
        bridge=action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=now,seconds_per_tick=1,bridge_policy_version=POLICY)
        self.snapshot=hosts.TrustedWorkSourceSnapshotV01((),bridge,now,'game:actual_utc',self.task_id,0)
        self.evaluation_time=now
    def current(self):
        end=self.job['authorize']();now=int(time.time())
        require(now>=self.snapshot.evaluation_time,'game_clock_rollback')
        return dict(sources=self.job['dependencies'],policy=dict(consent_ref=self.job['consent'],valid_to=end),now=now)
    def scope_sha256(self,current):return digest(dict(sources=current['sources'],policy=current['policy']))
    def read_current_v01(self):return self._snapshot(self.current())
    def _snapshot(self,current):
        observations=[]
        for record,start,end in self.dependencies.values():
            sha=self.scope_sha256(current)
            env=action.build_action_dependency_time_envelope_id_v01(dependency_id=record.dependency_id,evidence_ref=record.evidence_ref,
                content_sha256=sha,freshness_policy_id=record.freshness_policy_id,source_provenance_refs=record.source_provenance_refs,
                valid_from_utc=start,valid_to_utc=end)
            observations.append(action.build_action_dependency_current_observation_v01(dependency_id=record.dependency_id,
                evidence_ref=record.evidence_ref,observed_content_sha256=sha,time_envelope_id=env,freshness_policy_id=record.freshness_policy_id,
                source_provenance_refs=record.source_provenance_refs,valid_from_utc=start,valid_to_utc=end,
                observed_at_utc=self.evaluation_time,observation_context_id=self.task_id))
        observations=tuple(sorted(observations,key=lambda row:row.dependency_id))
        changed=observations!=self.snapshot.observations or self.evaluation_time!=self.snapshot.evaluation_time
        self.snapshot=replace(self.snapshot,observations=observations,evaluation_time=self.evaluation_time,
            source_revision=self.snapshot.source_revision+int(changed))
        return self.snapshot
    def sample(self):
        current=self.current();self.evaluation_time=current['now'];return self._snapshot(current)
    def add_dependency(self,record,start,end):self.dependencies[record.dependency_id]=(record,start,end);self.sample()


def dispatch(job):
    require(job['ledger'].db.in_transaction,'game_dispatch_atomic_boundary')
    token=CURRENT.set(job)
    try:
        job['authorize']();admitted=admit(protocol.BANK_ROOT);source=Source(job);clock=source.sample()
        host=hosts.build_root_work_execution_host_v01(owning_root_id=protocol.BANK_ROOT,
            registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(admitted,),packet_bindings=(),
            current_dependency_observations=clock.observations,logical_time_bridge=clock.logical_time_bridge,trusted_source=source)
        arguments=records({n:(t,job['order'][n] if n!='order_sha256' else protocol.c.sha(job['order'])) for n,t in SHAPE})
        job['inputs']=values(arguments)
        prepared,review,_,end=prepare_payment(admitted,arguments,source,dict(current_game_consent=True,
            authenticated_customer=True,current_offer=True,finite_game_funds=True,simulated_only=True),root_id=protocol.BANK_ROOT,
            task_id=job['order']['order_id'],transaction_id=job['order']['order_id'],consent_ref=job['consent'])
        clock=source.sample();pid,_=hosts.install_current_action_v01(host,**prepared,expected_revision=host.revision,
            evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
        job.update(packet=pid,decision=review[2].decision_id,expires=end)
        clock=source.sample();registry,_=hosts.dispatch_current_action_v01(host,packet_id=pid,task_id=job['order']['order_id'],
            expected_revision=host.revision,evaluation_time=clock.evaluation_time,
            evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
        attempts=registry.action_packet_fulfillment_attempt_contexts
        require(len(attempts)==1 and attempts[0].receipt is not None and job.get('body'),'game_native_dispatch_unconfirmed')
        return dict(version='green.game_bank_native_effect.v01',root=root_plain(review),packet_id=pid,
            receipt=plain(attempts[0].receipt),admission=plain(firewall.snapshot_admitted_capability_v01(admitted)),
            body_sha256=protocol.c.sha(job['body']),effect_core=job['body'],executor_starts=1,provider_calls=0,
            expires_at=end,observed_after_execution_utc=int(time.time()))
    finally:CURRENT.reset(token)
