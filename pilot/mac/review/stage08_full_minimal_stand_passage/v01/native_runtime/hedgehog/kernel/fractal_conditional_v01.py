"""Finite native D conditional-descendant profile.

The serial child-slot driver is shared with D v02. The nominal source, budget
and return records here do not enter the binary v02 validators. Recorded
validation never creates a Host, a live session or a dispatch right.
"""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import secrets
from threading import Lock
import time

from hedgehog import action_commit_packet_v02 as action, context_packets as packets
from hedgehog import work_execution_host_v01 as hosts
from . import abi_v01 as abi, effect_firewall_v01 as firewall
from . import root_decision_v01 as root, semantic_work_v01 as semantic
from . import trust_model_v01 as trust
from . import integrity_replay_v01 as seal
from .integrity_replay_v01 import canonical_json_bytes_v01
from .fractal_runtime_v02 import _d4_child_slot_lifecycle

PROFILE = "fractal_conditional_descendant_v01"



def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(value):
    return sha256(canonical_json_bytes_v01(value)).hexdigest()


def identity(kind, value, *, profile=PROFILE):
    return kind + ":" + digest([profile, kind, value])


@dataclass(frozen=True)
class Policy:
    depth: int
    width: int
    cells: int
    parallelism: int
    cumulative_cells: int
    revisions: int
    valid_from: int
    valid_to: int


@dataclass(frozen=True)
class Source:
    kind: str
    revision: int
    sample: int
    representation: str
    multiplier: int
    offset: int


@dataclass(frozen=True)
class Task:
    task_id: str
    root_id: str
    goal: str
    criterion: str
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Scope:
    cell_id: str
    parent_id: str | None
    slot: int
    kind: str
    depth: int
    capacity: int
    source_hashes: tuple[str, ...]
    observed_by_parent: str | None


def validate_source(value):
    require(type(value) is Source and type(value.revision) is int and value.revision >= 1
        and type(value.sample) is int and 0 <= value.sample <= 255
        and type(value.multiplier) is int and 1 <= value.multiplier <= 8
        and type(value.offset) is int and 0 <= value.offset <= 255, "dcond_source")
    if value.kind == "contribution":
        require((value.representation, value.multiplier, value.offset) == ("canonical", 1, 0), "dcond_source")
    else:
        require(value.kind == "observation" and value.representation in ("canonical", "raw"), "dcond_source")


def validate_task(task, policy):
    require(type(task) is Task and all(type(field) is str and 0 < len(field) <= 512
        for field in (task.task_id, task.root_id, task.goal, task.criterion)), "dcond_task")
    require(type(task.sources) is tuple, "dcond_sources")
    for source in task.sources:
        validate_source(source)
    require(tuple(s.kind for s in task.sources) == ("contribution", "observation"), "dcond_sources")
    require(type(policy) is Policy and all(type(n) is int and n >= 0 for n in asdict(policy).values())
        and policy.cells <= 21 and policy.cumulative_cells <= 42 and policy.depth <= 3
        and policy.width <= 4 and policy.parallelism <= 3 and policy.revisions <= 1
        and policy.valid_from < policy.valid_to, "dcond_policy")


def source_sha(value):
    return digest(asdict(value))


def scope_wire(scope):
    row = asdict(scope)
    row["source_hashes"] = list(scope.source_hashes)
    return row


def scope_for(run_id, parent, slot, kind, sources, capacity, observation=None, *, profile=PROFILE):
    hashes = tuple(source_sha(s) for s in sources)
    row = dict(parent_id=None if parent is None else parent.cell_id, slot=slot, kind=kind,
        depth=0 if parent is None else parent.depth + 1, capacity=capacity,
        source_hashes=hashes, observed_by_parent=observation)
    return Scope(identity("dcond-cell", [run_id, {**row, "source_hashes":list(hashes)}], profile=profile), **row)


def checked_view(scope, sources):
    require(scope.source_hashes == tuple(source_sha(s) for s in sources), "dcond_wrong_branch_source")
    require((scope.kind == "root" and tuple(s.kind for s in sources) == ("contribution", "observation"))
        or (scope.kind in ("contribution", "observation", "transform") and len(sources) == 1
            and sources[0].kind == ("observation" if scope.kind == "transform" else scope.kind)),
        "dcond_wrong_branch_source")
    return list(scope.source_hashes)


def _proof(root_id, task_id, policy, candidate, selected_material, *, profile=PROFILE):
    """Read-only native Root decision on a bounded validated proposal."""
    anchor = identity("dcond-root-review", [candidate, selected_material], profile=profile)
    request = semantic.build_semantic_work_request_v01(request_id=anchor, transaction_id=task_id,
        target_root_id=root_id, runtime_topology_ref=candidate, bounded_context_refs=(candidate,),
        permitted_actor_ids=("dcond:local_validator",), permitted_contribution_modes=("DETERMINISTIC",),
        requested_subjects=("native:conditional",), required_evidence_classes=("ROOT_BINDING",),
        forbidden_claims=("create_permission",))
    evidence = semantic.build_evidence_binding_v01(evidence_id="evidence:"+anchor, evidence_ref=candidate,
        evidence_class="ROOT_BINDING", source_component_id="dcond:local_validator",
        provenance_ref=anchor, evidence_state=semantic.EVIDENCE_STATE_PRESENT)
    claim = semantic.build_normalized_claim_v01(claim_id=candidate, subject="native:conditional",
        predicate="scoped_pure_composition", object_or_value=selected_material, time_envelope_ref="time:"+anchor,
        provenance_refs=(anchor,), evidence_refs=(evidence.evidence_id,),confidence_micros=1000000,
        source_role="deterministic_runtime", source_mode="DETERMINISTIC")
    contribution = semantic.build_actor_contribution_v01(contribution_id="contribution:"+anchor,
        request_id=anchor, actor_id="dcond:local_validator", actor_role="deterministic_runtime",
        contribution_mode="DETERMINISTIC", bsep_projection_ref=selected_material.get("bsep_ref",anchor),
        scope=candidate, bounded_context_refs=(candidate,), claims=(claim,), evidence_bindings=(evidence,),
        constraint_bindings=(), uncertainty_bindings=(), requested_validators=(), forbidden_claims_observed=())
    packet = semantic.build_root_review_packet_from_contributions_v01(request=request, contributions=(contribution,),
        trust_profiles=trust.build_default_component_trust_profiles_v01())
    kernel = root.build_root_decision_kernel_v01()
    checked = root.build_root_decision_input_v01(transaction_id=task_id, target_root_id=root_id, root_review_packet=packet,
        post_vv_bundle=dict(bundle_id="postvv:"+anchor,post_vv_passed=True,validated_candidate_ids=[candidate],
            rejected_candidate_ids=[],required_evidence_refs=[],provided_evidence_refs=[],hard_failure_reasons=[]),
        gt_advisory=dict(advisory_id="gt:"+anchor,candidate_ids=[candidate],selected_candidate_id=candidate,
            score_micros_by_candidate={candidate:1000000},source_artifact_type="GTAdvisoryReport",
            source_lifecycle_state="VALIDATED",actor_role="gt",attempted_effect="CREATE_ROOT_DECISION",
            target_artifact_type="RootDecision",advisory_only=True,creates_final_output=False,requests_effect=False),
        policy_state=dict(policy_id=identity("dcond-policy",asdict(policy), profile=profile),identity_passed=True,scope_passed=True,
            hard_policy_passed=True,allow_accept=True,conflict_policy="DEFER",no_candidate_policy="NO_UPDATE"),
        permission_state=dict(permission_required=False,user_permission_present=False,permission_scope_valid=True,permission_ref=None),
        temporal_state=dict(temporal_valid=True,expired=False,not_before_satisfied=True,time_envelope_ref="time:"+anchor),
        conflict_state=dict(material_unresolved_conflict=False,conflict_set_ids=[]),
        prior_root_state=dict(prior_decision_id=None,prior_decision=None,prior_selected_candidate_id=None))
    result = root.decide_root_v01(kernel=kernel, decision_input=checked)
    require(not root.validate_root_decision_result_v01(kernel=kernel,decision_input=checked,result=result)
        and result.decision == "ACCEPT" and result.selected_candidate_id == candidate, "dcond_root_refused")
    return root.root_decision_result_to_plain_dict_v01(result)


def _value(kind, fields):
    if kind == 0:
        return fields["x"]
    if kind == 1:
        return (fields["x"] * fields["multiplier"] + fields["y"]) % 256
    require(kind == 2, "dcond_work_operation")
    return fields["x"] + fields["y"]


def scalar_execute_v01(invocation):
    fields = {value.parameter_name:value.value for value in invocation.inputs}
    return (_parameter("value", _value(fields["operation"], fields)),)


def scalar_check_input_v01(definition, inputs):
    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not reasons,reason_codes=reasons)


def scalar_check_output_v01(definition, invocation, output):
    fields = {value.parameter_name:value.value for value in invocation.inputs}
    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    if not reasons and output[0].value != _value(fields["operation"], fields):
        reasons = ("dcond_work_output",)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=output,
        invocation_id=invocation.invocation_id,valid=not reasons,reason_codes=reasons)


def _parameter(name, value):
    return action.build_action_effect_parameter_record_v01(parameter_name=name,value_type="INTEGER",value=value)


def _wire(value):
    if type(value) is dict:
        return {k:_wire(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [_wire(v) for v in value]
    if hasattr(value, "__dataclass_fields__"):
        return _wire(asdict(value))
    return value


class _HostSource:
    def __init__(self, session, task, now, bridge):
        self.session = session
        self.snapshot = hosts.TrustedWorkSourceSnapshotV01(
            (),bridge,now,"dcond:owned_current",task.task_id,max(source.revision for source in task.sources))

    def read_current_v01(self):
        self.session.require_current()
        return self.snapshot


def _native_worker(session, task, now):
    code = tuple(hosts.observe_local_capability_code_v01(fn)
        for fn in (scalar_check_input_v01,scalar_check_output_v01,scalar_execute_v01))
    def field(name, maximum):
        return firewall.build_capability_field_v01(name=name,value_type="INTEGER",required=True,consequential=False,
            minimum=0,maximum=maximum)
    host_ref = "host:"+task.root_id
    definition = firewall.build_capability_definition_v01(operation_id="native.dcond.scalar",version="v01",
        effect_kind="PURE",business_semantics=None,resource_refs=(),
        input_fields=tuple(field(name,maximum) for name,maximum in (
            ("multiplier",8),("operation",2),("x",255),("y",255))),output_fields=(field("value",510),),
        input_validator_ref=code[0].public_symbol,output_validator_ref=code[1].public_symbol,executor_ref=code[2].public_symbol,
        code_sha256s=tuple((snapshot.public_symbol,snapshot.source_sha256) for snapshot in code))
    admitted = hosts.admit_local_capability_v01(definition=definition,input_validator=scalar_check_input_v01,
        output_validator=scalar_check_output_v01,executor=scalar_execute_v01,catalogue_revision=0,host_instance_ref=host_ref)
    bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
        bridge_policy_version=PROFILE)
    host = hosts.build_root_work_execution_host_v01(owning_root_id=task.root_id,
        registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(admitted,),packet_bindings=(),
        current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=_HostSource(session,task,now,bridge))
    return host, admitted


def _work_proof(receipt, *, instance, fields, task):
    inv, result = receipt["invocation"],receipt["result"]
    require(inv["work_instance_id"] == instance and inv["task_id"] == task.task_id
        and inv["owning_root_id"] == task.root_id and inv["candidate_id"] is None and inv["packet_id"] is None
        and {v["parameter_name"]:v["value"] for v in inv["inputs"]} == fields
        and result["invocation_id"] == inv["invocation_id"] and result["admission_id"] == inv["admission_id"]
        and result["outcome"] == "SUCCEEDED"
        and result["output"][0]["parameter_name"] == "value"
        and result["output"][0]["value"] == _value(fields["operation"],fields)
        and len(result["output"]) == 1, "dcond_work_receipt")
    return result["output"][0]["value"]


def _edge(parent, slot, body):
    return dict(slot=slot.slot, parent_id=parent.cell_id, cell_id=slot.cell_id,
        return_id=body["return_id"], return_sha256=digest(body), value=body["value"])


def validate_parent_returns(parent, expected, bodies, *, terminal_ledger, retained=(), profile=PROFILE):
    """Validate the ordered exact returns before producing the consuming event."""
    require(len(bodies) == len(expected), "dcond_return_missing")
    ids = [body["return_id"] for body in bodies]
    require(len(set(ids)) == len(ids), "dcond_return_duplicate")
    for slot, body in zip(expected,bodies,strict=True):
        last,_ = body["return_id"],body["value"]
        require(type(body) is dict and set(body) == {"scope","value","work_ids","children","return_id"}
            and last == identity("dcond-return",{k:v for k,v in body.items() if k != "return_id"}, profile=profile),
            "dcond_return_bytes")
        issuer = body["scope"]
        if issuer["cell_id"] != slot.cell_id:
            if any(issuer["cell_id"] == other.cell_id for other in expected):
                raise ValueError("dcond_return_order")
            old = next((item for item in retained if item[0] == slot.cell_id),None)
            require(old is not None and canonical_json_bytes_v01(body) == old[1], "dcond_return_foreign")
        require(issuer["source_hashes"] == list(slot.source_hashes), "dcond_return_stale")
        require(slot.parent_id == parent.cell_id and issuer["kind"] == slot.kind
            and (old_parent := issuer["parent_id"]) is not None
            and (issuer["cell_id"] != slot.cell_id or old_parent == parent.cell_id)
            and issuer["slot"] == slot.slot, "dcond_return_slot")
        registered = terminal_ledger.get(slot.cell_id)
        require(registered is not None and registered[0] == canonical_json_bytes_v01(body),
            "dcond_return_unregistered")
    return [_edge(parent,slot,body) for slot,body in zip(expected,bodies,strict=True)]


class _Budget:
    def __init__(self, policy, consumed):
        self.policy = policy
        self.previous = consumed
        self.started = 0
        self.active = []
        self.peak = 0

    def check(self, scope):
        require(scope.depth <= self.policy.depth, "dcond_depth")
        require(scope.capacity >= 1 and self.started < self.policy.cells
            and self.previous + self.started < self.policy.cumulative_cells, "dcond_total")
        require(len(self.active) < self.policy.parallelism, "dcond_parallelism")
        require(scope.parent_id == (self.active[-1] if self.active else None), "dcond_budget_parent")

    def start(self, scope):
        self.check(scope)
        self.active.append(scope.cell_id)
        self.started += 1
        self.peak = max(self.peak,len(self.active))

    def release(self, scope):
        require(self.active and scope.cell_id == self.active[-1], "dcond_budget_release")
        self.active.pop()

    def row(self):
        return dict(started=self.started, prior=self.previous, active=len(self.active),
            available=self.policy.cells-self.started,cumulative_remaining=self.policy.cumulative_cells-self.previous-self.started)


class _Live:
    def __init__(self, session, task, now):
        self.session, self.task = session,task
        self.host, self.admitted = _native_worker(session, task, now)

    def current(self):
        self.session.require_current()

    def work(self, instance, fields):
        self.current()
        entered = time.monotonic_ns()
        invocation,result,_ = hosts.execute_admitted_pure_work_v01(self.host,admission_id=self.admitted.admission_id,
            task_id=self.task.task_id,work_instance_id=instance,
            inputs=tuple(_parameter(name,value) for name,value in sorted(fields.items())),
            expected_revision=self.host.state_revision)
        exited = time.monotonic_ns()
        snapshot=firewall.snapshot_admitted_capability_v01(self.admitted)
        require(not firewall.validate_capability_execution_result_v01(result,invocation,snapshot)
            and any(pair == (invocation,result) for pair in self.host.completed_work), "dcond_native_work_not_observed")
        return dict(invocation=_wire(invocation),result=_wire(result),entered_ns=entered,exited_ns=exited)


class _ReadOnly:
    def __init__(self, rows):
        require(type(rows) is list, "dcond_trace")
        self.work_rows = iter(row["body"]["receipt"] for row in rows if row["kind"] == "WORK")

    def current(self):
        # Recorded data cannot satisfy the live admission API.
        return None

    def work(self, _instance, _fields):
        return next(self.work_rows)


class _Recorder:
    """Append ordered native events; a replay compares their exact preimages."""
    def __init__(self, task, run_id, now, *, profile=PROFILE):
        self.task,self.run_id,self.now = task,run_id,now
        self.profile = profile
        self.events = []
        self.artifacts, self.causes = [], []
        self.terminals = {}

    def add(self, kind, scope, body, *, depends=()):
        previous = self.events[-1]["event_id"] if self.events else None
        parents = tuple(dict.fromkeys((*(() if previous is None else (previous,)), *depends)))
        base = dict(run_id=self.run_id,sequence=len(self.events),kind=kind,
            scope=scope_wire(scope),body=body,previous=previous,parents=list(parents))
        candidate = identity("dcond-event",base,profile=self.profile)
        # This outer ABI projection uses the existing native creator and validator.
        stamp = datetime.fromtimestamp(self.now,timezone.utc).isoformat()
        artifact = abi.build_kernel_artifact_v01(abi_version="v1.0",artifact_id=candidate,
            artifact_type="EvidenceReceipt",schema_version="v1",transaction_id=self.task.task_id,
            owner_root_id=self.task.root_id,source_component=self.profile,authority_class="NON_AUTHORITY",
            lifecycle_state="VALIDATED",payload=base,trace_refs=(self.run_id,scope.cell_id),
            parent_refs=parents,time_envelope=dict(pt_created_at=stamp,kt_asof=stamp,
                et_observed_at=None,ct_session_anchor=self.task.task_id,ttl_seconds=1,freshness_class="static",
                valid_from=stamp,valid_to=stamp))
        require(not abi.validate_kernel_artifact_v01(artifact), "dcond_trace_abi")
        self.artifacts.append(artifact)
        self.events.append(dict(event_id=candidate,kind=kind,body=body,
            artifact=abi.kernel_artifact_to_plain_dict_v01(artifact)))
        return candidate

    def terminal(self, scope, result, *, retained=False, dependencies=()):
        require(scope.cell_id not in self.terminals, "dcond_terminal_already_observed")
        body = {"historical":result} if retained else result
        event = self.add("RETAINED_RESULT" if retained else "CELL_RETURN",scope,body,depends=dependencies)
        self.terminals[scope.cell_id] = (canonical_json_bytes_v01(result), event,
            "/body/historical/value" if retained else "/body/value")
        return event

    def consume(self, parent, slot, edge):
        _,producer,field = self.terminals[slot.cell_id]
        event = self.add("PARENT_CONSUMED",parent,edge,depends=(producer,))
        reference = abi.build_causal_consumption_ref_v01(producer_actor_id=slot.cell_id,
            source_artifact_id=producer,output_field=field,consumer_component=self.profile,
            downstream_artifact_id=event,decision_effect="bind_child_result",disposition="USED",
            reason_code="used:checked_child_value",trace_refs=(self.run_id,parent.cell_id))
        self.causes.append(reference)
        return event

    def checked_manifest(self):
        artifacts = tuple(self.artifacts)
        require(not abi.validate_causal_consumption_bundle_v01(artifacts=artifacts,
            causal_refs=tuple(self.causes)), "dcond_native_causal_bundle")
        profile = seal.build_default_seal_profile_v01()
        payloads = tuple((row["event_id"],row["artifact"]["payload"]) for row in self.events)
        refs = tuple(seal.build_canonical_artifact_ref_v01(artifact_id=row.artifact_id,
            artifact_type=row.artifact_type,schema_version=row.schema_version,transaction_id=row.transaction_id,
            owner_root_id=row.owner_root_id,authority_class=row.authority_class,lifecycle_state=row.lifecycle_state,
            payload=payload,profile=profile) for row,(_,payload) in zip(artifacts,payloads,strict=True))
        manifest = seal.build_artifact_manifest_v01(transaction_id=self.task.task_id,profile=profile,artifacts=refs,
            dependency_edges=tuple(seal.ArtifactDependencyEdgeV01(row.artifact_id,parent)
                for row in artifacts for parent in row.parent_refs),
            root_ownership_bindings=tuple(seal.RootOwnershipBindingV01(row.artifact_id,row.owner_root_id) for row in artifacts),
            evidence_class_bindings=tuple(seal.EvidenceClassBindingV01(row.artifact_id,"NATIVE_TRACE_EVIDENCE") for row in artifacts),
            authority_class_bindings=tuple(seal.AuthorityClassBindingV01(row.artifact_id,row.authority_class) for row in artifacts))
        checked = seal.verify_artifact_replay_v01(manifest=manifest,payload_rows=payloads,
            expected_manifest_hash=manifest.manifest_hash)
        require(checked.replay_status == "PASS", "dcond_native_replay_integrity")
        return dict(manifest=seal.artifact_manifest_to_plain_dict_v01(manifest),
            causal_references=[_wire(ref) for ref in self.causes])


def _proposal(ref, scope, observation):
    """The local Orchestrator uses only B's actual scoped observation."""
    require(observation["representation"] == "raw", "dcond_unneeded_expansion")
    return dict(route="resolve_integer_conversion",observation=ref,scope=scope.cell_id,
        author="CONTROLLED_DETERMINISTIC_NATIVE",source_hashes=list(scope.source_hashes))


def _architecture(scope, orchestrator_ref, packet):
    """The local Architect emits a checked requirement, never a cell identity."""
    checked = packets.validate_bounded_semantic_evidence_packet(packet)
    require(checked["accepted"], "dcond_bsep:" + ",".join(checked["reasons"]))
    facts, = packet["observed_semantic_facts"]
    observation = json.loads(facts["text"])
    require(packet["source_proposal_id"] == orchestrator_ref and observation["representation"] == "raw"
        and observation["source_hash"] in scope.source_hashes,
        "dcond_architect_evidence")
    return dict(operation="affine-u8-v01", observation=observation,proposal=orchestrator_ref,
        source_hashes=list(scope.source_hashes),bsep_ref=packet["packet_id"],
        observation_ref=packet["source_structured_rationale_ref"])


def _bounded_projection(proposal, proposal_ref, observed):
    material = {key:value for key,value in observed.items() if key != "work_ref"}
    text = canonical_json_bytes_v01(material).decode("utf-8")
    def entry(text, kind):
        return packets.semantic_evidence_item(text,source="runtime_canonicalization",
            evidence_kind=kind,confidence_label="high")
    observation = entry(text,"observed_fact")
    return packets.build_bounded_semantic_evidence_packet(
        packet_id=identity("dcond-bsep",proposal),source_refs=(),domain="NATIVE_INTEGER_CONTRIBUTION",
        source_role="orchestrator",target_role="architect",source_route_id=proposal["route"],
        source_proposal_id=proposal_ref,source_context_packet_id=proposal["scope"],
        source_structured_rationale_ref=proposal["observation"],observed_semantic_facts=(observation,),
        missing_evidence=(entry("No checked conversion output is available yet.","missing_evidence"),),
        uncertainty_notes=(entry("The raw reading does not establish the canonical value.","uncertainty"),),
        risk_boundary_notes=(entry("Only a local pure operation is in scope.","risk_boundary"),),
        rejected_action_routes=(entry("No external execution or effect is admitted.","rejected_route"),),
        required_approvals_or_conditions=(entry("Current local Root and budget checks are required.","approval_condition"),),
        authority_boundary_notes=(entry("The semantic packet cannot grant permission.","authority_boundary"),),
        selected_vector_ids=("bounded_affine",),required_guards=("current_root",))


def _run(driver, task, policy, run_id, now, prior, retained, *, meter=None):
    validate_task(task,policy)
    require(policy.valid_from <= now < policy.valid_to, "dcond_expired")
    book = _Recorder(task,run_id,now)
    meter = _Budget(policy,prior) if meter is None else meter
    retained_edges = []
    work_count = 0
    work_finished = 0

    def review(scope, selected, body):
        driver.current()
        return book.add("ROOT_CHECK",scope,dict(selected=selected,
            result=_proof(task.root_id,task.task_id,policy,selected,body)))

    def perform(scope, operation, x, y=0, multiplier=1, causes=()):
        nonlocal work_count, work_finished
        enclosed = dict(operation=operation,x=x,y=y,multiplier=multiplier)
        work_id = identity("dcond-work",[scope.cell_id,operation])
        receipt = driver.work(work_id,enclosed)
        require(type(receipt["entered_ns"]) is int and type(receipt["exited_ns"]) is int
            and work_finished <= receipt["entered_ns"] <= receipt["exited_ns"], "dcond_work_overlap")
        work_finished = receipt["exited_ns"]
        result = _work_proof(receipt,instance=work_id,fields=enclosed,task=task)
        work_count += 1
        ref = book.add("WORK",scope,dict(work_id=work_id,inputs=enclosed,receipt=receipt,consumes=list(causes)))
        return result,ref

    def run_cell(scope, view):
        driver.current()
        checked_view(scope,view)
        meter.start(scope)
        book.add("CELL_START",scope,dict(source_hashes=list(scope.source_hashes),budget=meter.row()))
        work_ids, children = [],[]
        if scope.kind == "root":
            require(len(view) <= policy.width, "dcond_width")
            left = scope.capacity-1-len(view)
            require(left >= 0, "dcond_total")
            slots = [(s.kind,(s,),1+(left if s.kind == "observation" else 0),None) for s in view]
            route = book.add("ORCHESTRATOR_PROPOSAL",scope,dict(route="join_independent_sources",
                author="CONTROLLED_DETERMINISTIC_NATIVE",source_hashes=list(scope.source_hashes)))
            book.add("ARCHITECT_REQUIREMENT",scope,dict(proposal=route,required_sources=list(scope.source_hashes)))
            children = dispatch(scope,slots)
            value,work_ref = perform(scope,2,children[0]["value"],children[1]["value"],
                causes=tuple(edge["consumption_event"] for edge in children))
            work_ids.append(work_ref)
        else:
            source, = view
            if scope.kind == "transform":
                predecessor = next(row for row in book.events if row["event_id"] == scope.observed_by_parent)
                observation = predecessor["body"]["observation"]
                observed_row = next(row for row in book.events if row["event_id"] == predecessor["body"]["observation_ref"])
                require(observed_row["kind"] == "LOCAL_OBSERVATION"
                    and observation == {key:value for key,value in observed_row["body"].items() if key != "work_ref"}
                    and predecessor["kind"] == "ARCHITECT_REQUIREMENT"
                    and predecessor["artifact"]["payload"]["scope"]["cell_id"] == scope.parent_id
                    and observation["source_hash"] == source_sha(source)
                    and observation["source_revision"] == source.revision, "dcond_transform_foreign_observation")
                value,work_ref = perform(scope,1,observation["value"],observation["offset"],
                    observation["multiplier"],causes=(scope.observed_by_parent,))
            else:
                value,work_ref = perform(scope,0,source.sample)
            work_ids.append(work_ref)
            if scope.kind == "observation":
                observed = dict(value=value,representation=source.representation,
                    multiplier=source.multiplier,offset=source.offset,source_revision=source.revision,
                    source_hash=source_sha(source),work_ref=work_ref)
                obs = book.add("LOCAL_OBSERVATION",scope,observed)
                if observed["representation"] == "raw":
                    route = _proposal(obs,scope,observed)
                    proposed = book.add("ORCHESTRATOR_PROPOSAL",scope,route)
                    packet = _bounded_projection(route,proposed,observed)
                    book.add("BSEP",scope,packet)
                    plan = _architecture(scope,proposed,packet)
                    made = book.add("ARCHITECT_REQUIREMENT",scope,plan)
                    children = dispatch(scope,[("transform",view,scope.capacity-1,made)])
                    value = children[0]["value"]
        material = dict(scope=scope_wire(scope),value=value,work_ids=work_ids,children=children)
        result = dict(material,return_id=identity("dcond-return",material))
        book.terminal(scope,result,dependencies=(*work_ids,*(edge["consumption_event"] for edge in children)))
        meter.release(scope)
        book.add("BUDGET_RELEASE",scope,meter.row())
        return result

    def dispatch(parent, plan):
        require(len(plan) <= policy.width, "dcond_width")
        require(sum(row[2] for row in plan) < parent.capacity, "dcond_total")
        expected = tuple(scope_for(run_id,parent,index,kind,view,capacity,request)
            for index,(kind,view,capacity,request) in enumerate(plan))
        received, edges = [], []
        for slot,(_,view,_,obligation) in zip(expected,plan,strict=True):
            use_history = retained is not None and slot.kind == "contribution"

            def admit():
                driver.current()
                checked_view(slot,view)
                require(slot.depth <= policy.depth, "dcond_depth")
                require(slot.capacity >= 1, "dcond_total")
                if not use_history:
                    meter.check(slot)
                permission = book.add("SLOT_PROPOSAL",parent,dict(slot=scope_wire(slot),obligation=obligation))
                checked = review(parent,permission,dict(slot=scope_wire(slot),obligation=obligation))
                book.add("SLOT_READY",parent,dict(cell_id=slot.cell_id,review=checked))
                book.add("SLOT_ADMITTED",parent,dict(slot=scope_wire(slot),review=checked,budget=meter.row()))
                return slot,view

            def execute(context):
                actual, source_view = context
                if not use_history:
                    return run_cell(actual,source_view)
                driver.current()
                old = retained
                require(old["scope"]["source_hashes"] == list(actual.source_hashes)
                    and old["scope"]["kind"] == actual.kind, "dcond_retention_stale")
                held = canonical_json_bytes_v01(old)
                retained_edges.append((actual.cell_id,held))
                eligibility = book.add("RETAINED_ELIGIBILITY",parent,dict(slot=scope_wire(actual),return_sha256=digest(old)))
                accepted = review(parent,eligibility,dict(exact_prior_return=digest(old),source_hashes=list(actual.source_hashes)))
                book.terminal(actual,old,retained=True,dependencies=(accepted,))
                return old

            def aggregate(_context, result):
                driver.current()
                require(meter.active[-1] == parent.cell_id, "dcond_budget_parent")
                validate_parent_returns(parent,(slot,),(result,),terminal_ledger=book.terminals,
                    retained=tuple(retained_edges))
                book.add("CHILD_AGGREGATE",parent,dict(cell_id=slot.cell_id,finished_return=result["return_id"],
                    retained=use_history,budget=meter.row()))
                return result

            def accept(_context, result):
                prior_slots = expected[:len(received)+1]
                prefix = validate_parent_returns(parent,prior_slots,(*received,result),terminal_ledger=book.terminals,
                    retained=tuple(retained_edges))
                event = book.consume(parent,slot,prefix[-1])
                return dict(prefix[-1],consumption_event=event)

            edge = _d4_child_slot_lifecycle(admit_slot=admit,execute_cell=execute,
                aggregate_child=aggregate,accept_return=accept)
            # Recover the exact admitted terminal body for the next ordered check.
            terminal = next((row["body"] for row in book.events if row["kind"] == "CELL_RETURN"
                and row["body"]["return_id"] == edge["return_id"]),None)
            received.append(retained if use_history else terminal)
            require(received[-1] is not None, "dcond_return_missing")
            edges.append(edge)
        return edges

    main = scope_for(run_id,None,0,"root",task.sources,policy.cells)
    driver.trace = book.events
    start = book.add("INTAKE",main,dict(goal=task.goal,criterion=task.criterion,policy=asdict(policy),at=now))
    review(main,start,dict(sources=list(main.source_hashes),goal=task.goal,criterion=task.criterion))
    result = run_cell(main,task.sources)
    review(main,result["return_id"],dict(value=result["value"],children=result["children"]))
    require(not meter.active, "dcond_budget_unreleased")
    book.add("CLOSED",main,meter.row())
    return dict(profile=PROFILE,run_id=run_id,task=_wire(task),policy=asdict(policy),observed_at=now,
        prior_cells=prior,retained_from=None if retained is None else digest(retained),events=book.events,
        result=result,native_graph=book.checked_manifest(),metrics=dict(logical_cells=meter.started+len(retained_edges),dispatched_cells=meter.started,
            retained_cells=len(retained_edges),max_depth=max(row["artifact"]["payload"]["scope"]["depth"] for row in book.events),
            work=work_count,model_calls=0,peak_active_allocations=meter.peak,
            actual_parallel_work=1 if work_count else 0,final_budget=meter.row()))


class Session:
    """An owned in-process Root session; retained JSON is never admitted here."""
    def __init__(self, task, policy):
        validate_task(task,policy)
        self._task,self._policy = task,policy
        self._owner = secrets.token_hex(16)
        self._lock = Lock()
        self._revoked = False
        self._records = []
        self._used = 0
        self._failure = None

    def require_current(self):
        require(not self._revoked, "dcond_revoked")
        require(self._policy.valid_from <= int(time.time()) < self._policy.valid_to, "dcond_expired")

    def revoke(self):
        self._revoked = True

    def last_failure(self):
        return _wire(self._failure)

    def run(self, revision=None):
        require(self._lock.acquire(blocking=False), "dcond_concurrent_session")
        try:
            self.require_current()
            before = self._task
            retained = None
            if not self._records:
                require(revision is None, "dcond_revision_before_start")
            else:
                require(len(self._records) == 1 and self._policy.revisions >= 1 and type(revision) is Source,
                    "dcond_revision_scope")
                source = before.sources[1]
                validate_source(revision)
                require(revision.kind == source.kind and revision.revision == source.revision + 1
                    and (revision.sample,revision.representation,revision.multiplier,revision.offset)
                       != (source.sample,source.representation,source.multiplier,source.offset),"dcond_revision_source")
                retained = _contribution(self._records[0])
                before = Task(before.task_id,before.root_id,before.goal,before.criterion,(before.sources[0],revision))
            now = int(time.time())
            run_id = identity("dcond-run",[self._owner,len(self._records),_wire(before),now])
            driver = None
            try:
                driver = _Live(self,before,now)
                record = self._execute(driver,before,run_id,now,retained)
                self.require_current()
            except BaseException as error:
                self.revoke()
                self._failure = dict(error_class=type(error).__name__,
                    reason=error.args[0] if type(error) is ValueError and error.args else None,
                    events=[] if driver is None else getattr(driver,"trace",[]))
                raise
            self._records.append(record)
            self._used += record["metrics"]["dispatched_cells"]
            return _wire(record)
        finally:
            self._lock.release()


    def _execute(self, driver, task, run_id, now, retained):
        return _run(driver, task, self._policy, run_id, now, self._used, retained)


class _WorkReviewSession(Session):
    def __init__(self, task, policy, *, current, meter):
        super().__init__(task, policy)
        self._current = current
        self._meter = meter

    def require_current(self):
        super().require_current()
        self._current()

    def _execute(self, driver, task, run_id, now, retained):
        require(retained is None and self._used == 0, "dcond_work_review_fresh_scope")
        return _run(driver, task, self._policy, run_id, now, 0, None, meter=self._meter)


def _contribution(record):
    row, = [event["body"] for event in record["events"] if event["kind"] == "CELL_RETURN"
        and event["body"]["scope"]["kind"] == "contribution"]
    return row


def replay(record, *, expected_sha256, baseline=None, baseline_sha256=None):
    """Read sealed bytes and reconstruct policy/joins without a live Host."""
    require(digest(record) == expected_sha256 and record["profile"] == PROFILE, "dcond_replay_seal")
    data = record["task"]
    task = Task(**{**data,"sources":tuple(Source(**source) for source in data["sources"])})
    policy = Policy(**record["policy"])
    old = None
    if record["retained_from"] is not None:
        require(baseline is not None and baseline.get("retained_from") is None, "dcond_replay_retained_origin")
        replay(baseline,expected_sha256=baseline_sha256)
        earlier = baseline["task"]
        require(all(data[k] == earlier[k] for k in ("task_id","root_id","goal","criterion"))
            and earlier["sources"][0] == data["sources"][0]
            and earlier["sources"][1]["revision"] + 1 == data["sources"][1]["revision"]
            and baseline["policy"] == record["policy"] and policy.revisions >= 1
            and baseline["metrics"]["dispatched_cells"] == record["prior_cells"], "dcond_replay_retained_scope")
        old = _contribution(baseline)
        require(digest(old) == record["retained_from"], "dcond_replay_retained_bytes")
    else:
        require(baseline is None and record["prior_cells"] == 0, "dcond_replay_unexpected_baseline")
    expected = _run(_ReadOnly(record["events"]),task,policy,record["run_id"],record["observed_at"],record["prior_cells"],old)
    require(canonical_json_bytes_v01(expected) == canonical_json_bytes_v01(record), "dcond_replay_graph")
    return dict(status="PASS",value=record["result"]["value"],replayed_only=True,created_authority=False)
