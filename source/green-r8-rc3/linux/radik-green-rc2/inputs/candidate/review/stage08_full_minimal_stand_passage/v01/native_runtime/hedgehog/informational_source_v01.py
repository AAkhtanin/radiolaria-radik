"""Candidate public NO_EFFECTS dependency authority; never action permission.

Value validation is separate from actual Host enrollment and retained capture.
Fresh current Root reviews and public standalone validation are recomputed.
Private owned historical and retained-capture paths have separate exactly guarded
pure reconstruction entries within their active scopes. A parent Root, serialized ACCEPT string or equal capture cannot enroll a source.
"""
from hedgehog.kernel.diagnostic_telemetry_v01 import diagnostic_span_v01 as _diagnostic_span_v01
from dataclasses import dataclass, fields, is_dataclass, replace
import hashlib
import sys as _sys
from contextlib import contextmanager as _contextmanager
from contextvars import ContextVar as _ContextVar
from threading import get_ident as _get_ident
from time import perf_counter_ns as _wall_ns, thread_time_ns as _thread_ns, process_time_ns as _process_ns
from datetime import datetime
from hedgehog import action_commit_packet_v02 as dependency
from hedgehog.kernel import abi_v01 as abi
from hedgehog.kernel import root_decision_v01 as root
from hedgehog.kernel import semantic_work_v01 as semantic
from hedgehog.kernel import trust_model_v01 as trust
from hedgehog.kernel.integrity_replay_v01 import canonical_json_bytes_v01
from os import getpid as _root_getpid_v21
import types as _root_types_v21
from types import GenericAlias as _root_generic_alias_v21
import json as _root_json_v21
import _json as _root_json_native_v21
import math as _root_math_v21
import marshal as _root_marshal_v21
import dataclasses as _root_dataclasses_v21
import collections.abc as _root_collections_v21
import _collections_abc as _root_collections_module_v21
from _collections_abc import _check_methods as _root_check_methods_v21
import _abc as _root_abc_v21
import abc as _root_abc_module_v21
import re as _root_re_v21
import datetime as _root_datetime_module_v21


@dataclass(frozen=True)
class InformationalReviewProfileV01:
    profile_id: str
    domain_id: str
    review_subject: str
    purpose: str


@dataclass(frozen=True)
class InformationalSourceCarrierV01:
    carrier_id: str
    version: str
    authority_kind: str
    task_id: str
    transaction_id: str
    owning_root_id: str
    domain_id: str
    review_profile: InformationalReviewProfileV01
    bsep_sha256: str
    baseline_report_id: str
    baseline_sha256: str
    policy_identity: str
    dependency_candidate: object
    source_artifacts: tuple
    origin_observations: tuple
    origin_invocation_id: str
    origin_result_id: str
    origin_source_sha256: str
    issued_at: int
    valid_from: int
    valid_to: int
    root_kernel: object
    root_input: object
    root_result: object
    effect_access: str = 'NONE'
    permission_ref: None = None
    effect_budget: int = 0


@dataclass(frozen=True)
class InformationalCurrentRootReviewV01:
    carrier_id: str
    source_revision: int
    evaluation_time: int
    evaluation_time_source: str
    evaluation_context_id: str
    observation_ids: tuple[str, ...]
    root_kernel: object
    root_input: object
    root_result: object


@dataclass(frozen=True)
class InformationalInvalidationV01:
    invalidation_id: str
    carrier_id: str
    dependency_id: str
    baseline_artifact_id: str
    observed_artifact: object
    observation_id: str
    source_revision: int
    host_revision: int
    capture_ordinal: int
    evaluation_time: int
    evaluation_time_source: str
    evaluation_context_id: str
    current_root_decision_id: str


def _require(value, code):
    if not value:
        raise ValueError(code)


def _plain(value):
    if value is None or type(value) in (str, int, bool, float):
        return value
    if type(value) is abi.KernelArtifactV01:
        return abi.kernel_artifact_to_plain_dict_v01(value)
    if type(value) is root.RootDecisionInputV01:
        return root.root_decision_input_to_plain_dict_v01(value)
    if type(value) is root.RootDecisionResultV01:
        return root.root_decision_result_to_plain_dict_v01(value)
    if type(value) is root.RootDecisionKernelV01:
        return root.root_decision_kernel_to_plain_dict_v01(value)
    if is_dataclass(value):
        return {field.name: _plain(getattr(value, field.name)) for field in fields(value)}
    if type(value) in (tuple, list):
        return [_plain(item) for item in value]
    if type(value) is dict:
        return {key: _plain(item) for key, item in value.items()}
    raise ValueError('informational_source_plain_type')


def _digest(value):
    return hashlib.sha256(canonical_json_bytes_v01(_plain(value))).hexdigest()


def build_informational_review_profile_v01(*, domain_id, review_subject):
    _require(all(type(item) is str and 0 < len(item.encode('utf-8')) <= 160
        for item in (domain_id, review_subject)), 'informational_source_review_profile')
    material = dict(domain_id=domain_id, review_subject=review_subject, purpose='BOUNDED_DOCUMENT_SOURCE_REVIEW')
    return InformationalReviewProfileV01('informational_review_profile:' + _digest(material), **material)


def _root_review(material, *, task_id, transaction_id, owning_root_id, evidence_refs,
    topology_ref, policy_id, time_ref, kernel, review_subject):
    candidate_id = 'informational_source_candidate:' + _digest(material)
    bindings = tuple(semantic.build_evidence_binding_v01(evidence_id='informational_evidence:' + _digest(ref),
        evidence_ref=ref, evidence_class='INFORMATIONAL_SOURCE', source_component_id='deterministic_runtime',
        provenance_ref=time_ref, evidence_state='PRESENT') for ref in evidence_refs)
    request = semantic.build_semantic_work_request_v01(request_id=task_id,
        transaction_id=transaction_id, target_root_id=owning_root_id, runtime_topology_ref=topology_ref,
        bounded_context_refs=evidence_refs, permitted_actor_ids=('deterministic_runtime',),
        permitted_contribution_modes=('DETERMINISTIC',), requested_subjects=(review_subject,),
        required_evidence_classes=('INFORMATIONAL_SOURCE',), forbidden_claims=('AUTHORITY', 'PERMISSION',
            'ACTION_COMMIT_PACKET', 'RECEIPT', 'FINAL_OUTPUT', 'DRS_WRITE', 'REAL_WORLD_EFFECT'))
    claim = semantic.build_normalized_claim_v01(claim_id=candidate_id,
        subject=review_subject, predicate='informational_dependency_source', object_or_value=material,
        time_envelope_ref=time_ref, provenance_refs=(time_ref,), evidence_refs=tuple(b.evidence_id for b in bindings),
        confidence_micros=1000000, source_role='deterministic_runtime', source_mode='DETERMINISTIC')
    contribution = semantic.build_actor_contribution_v01(contribution_id='informational_contribution:' + _digest(material),
        request_id=task_id, actor_id='deterministic_runtime', actor_role='deterministic_runtime',
        contribution_mode='DETERMINISTIC', bsep_projection_ref=candidate_id, scope=topology_ref,
        bounded_context_refs=evidence_refs, claims=(claim,), evidence_bindings=bindings,
        constraint_bindings=(), uncertainty_bindings=(), requested_validators=('informational_source_v01',),
        forbidden_claims_observed=())
    profiles = trust.build_default_component_trust_profiles_v01()
    packet = semantic.build_root_review_packet_from_contributions_v01(request=request,
        contributions=(contribution,), trust_profiles=profiles)
    _require(not semantic.validate_root_review_packet_v01(request=request, contributions=(contribution,),
        packet=packet, trust_profiles=profiles), 'informational_source_root_semantics')
    decision_input = root.build_root_decision_input_v01(transaction_id=transaction_id,
        target_root_id=owning_root_id, root_review_packet=packet,
        post_vv_bundle=dict(bundle_id='informational_validation:' + _digest(material), hard_failure_reasons=[],
            post_vv_passed=True, provided_evidence_refs=list(evidence_refs), rejected_candidate_ids=[],
            required_evidence_refs=list(evidence_refs), validated_candidate_ids=[candidate_id]),
        gt_advisory=dict(actor_role='gt', advisory_id='informational_advisory:' + _digest(material),
            advisory_only=True, attempted_effect='CREATE_ROOT_DECISION', candidate_ids=[candidate_id],
            creates_final_output=False, requests_effect=False, score_micros_by_candidate={candidate_id:1000000},
            selected_candidate_id=candidate_id, source_artifact_type='GTAdvisoryReport',
            source_lifecycle_state='VALIDATED', target_artifact_type='RootDecision'),
        policy_state=dict(allow_accept=True, conflict_policy='REJECT', hard_policy_passed=True,
            identity_passed=True, no_candidate_policy='REJECT', policy_id=policy_id, scope_passed=True),
        permission_state=dict(permission_ref=None, permission_required=False,
            permission_scope_valid=True, user_permission_present=False),
        temporal_state=dict(expired=False, not_before_satisfied=True, temporal_valid=True, time_envelope_ref=time_ref),
        conflict_state=dict(conflict_set_ids=[], material_unresolved_conflict=False),
        prior_root_state=dict(prior_decision=None, prior_decision_id=None, prior_selected_candidate_id=None))
    _require(not root.validate_root_decision_input_v01(kernel=kernel, decision_input=decision_input),
        'informational_source_root_input')
    decision = root.decide_root_v01(kernel=kernel, decision_input=decision_input)
    _require(not root.validate_root_decision_result_v01(kernel=kernel, decision_input=decision_input, result=decision)
        and decision.decision == 'ACCEPT' and not decision.permission_created and not decision.final_output_created
        and not decision.effect_requested, 'informational_source_root_result')
    return decision_input, decision


def _material(value):
    return {field.name: _plain(getattr(value, field.name)) for field in fields(value)
        if field.name not in ('carrier_id', 'root_kernel', 'root_input', 'root_result')}


def _baseline_material(baseline):
    with _diagnostic_span_v01('INFO_BASELINE',baseline):
        from hedgehog.kernel import fractal_runtime_v02 as fractal
        _require(type(baseline) is fractal.FractalRuntimeExecutionBundleV02
            and fractal.validate_fractal_runtime_execution_bundle_v02(baseline).status == 'PASS',
            'informational_source_native_baseline')
        source = baseline.source_context
        snapshot = source.router_input.local_routing_snapshot
        _require(snapshot.action_class == 'NON_ACTION', 'informational_source_non_action')
        _require(not baseline.source_binding.downstream_action_packet_required
            and source.root_decision_result.decision == 'ACCEPT', 'informational_source_route')
        return source, snapshot, _digest(fractal.fractal_runtime_execution_bundle_to_plain_data_v02(baseline))


def validate_informational_artifact_time_v01(artifact, *, evaluation_time, valid_from=None, valid_to=None):
    """Bounded document use preserves original artifact validity and PT TTL."""
    _require(not abi.validate_kernel_artifact_v01(artifact) and type(evaluation_time) is int,
        'informational_source_artifact_time')
    envelope = abi.kernel_artifact_to_plain_dict_v01(artifact)['time_envelope']
    def epoch(key):
        return datetime.fromisoformat(envelope[key].replace('Z', '+00:00')).timestamp()
    start, end = epoch('valid_from'), min(epoch('valid_to'), epoch('pt_created_at') + envelope['ttl_seconds'])
    _require(start <= evaluation_time < end and epoch('pt_created_at') <= evaluation_time
        and epoch('kt_asof') <= evaluation_time
        and (envelope['et_observed_at'] is None or epoch('et_observed_at') <= evaluation_time)
        and (valid_from is None or type(valid_from) is int and start <= valid_from)
        and (valid_to is None or type(valid_to) is int and valid_to <= end),
        'informational_source_artifact_time')
    return True


def _validate_informational_source_legacy_v01(value, *, baseline_bundle):
    with _diagnostic_span_v01('INFO_CARRIER',value):
        _require(type(value) is InformationalSourceCarrierV01 and value.version == 'v01'
            and value.authority_kind == 'INFORMATIONAL' and value.effect_access == 'NONE'
            and value.permission_ref is None and type(value.effect_budget) is int and value.effect_budget == 0,
            'informational_source_type_or_effect')
        source, snapshot, baseline_sha = _baseline_material(baseline_bundle)
        _require(type(value.review_profile) is InformationalReviewProfileV01
            and value.review_profile == build_informational_review_profile_v01(domain_id=value.domain_id,
                review_subject=value.review_profile.review_subject), 'informational_source_review_profile')
        _require((value.task_id, value.transaction_id, value.owning_root_id, value.domain_id) ==
            (source.router_input.request_id, source.router_input.transaction_id, source.router_input.owning_root_id,
                snapshot.domain_id) and value.baseline_report_id == baseline_bundle.runtime_report.report_id
            and value.baseline_sha256 == baseline_sha and value.root_kernel == source.root_kernel
            and value.bsep_sha256 == _digest(source.g2c_source_context.bsep_packet)
            and value.policy_identity == snapshot.policy_snapshot_id, 'informational_source_baseline_binding')
        _require(all(type(clock) is int for clock in (value.issued_at, value.valid_from, value.valid_to))
            and value.valid_from <= value.issued_at < value.valid_to
            and snapshot.evaluation_time_epoch_seconds <= value.issued_at
            and value.valid_to <= snapshot.evaluation_time_epoch_seconds + snapshot.ttl_seconds,
            'informational_source_time')
        envelope = abi.kernel_artifact_to_plain_dict_v01(source.route_eligibility_artifact)['time_envelope']
        _require(datetime.fromisoformat(envelope['valid_from'].replace('Z', '+00:00')).timestamp() <= value.valid_from
            and value.valid_to <= datetime.fromisoformat(envelope['valid_to'].replace('Z', '+00:00')).timestamp(),
            'informational_source_route_expiry')
        _require(dependency.validate_dependency_set_candidate_v01(value.dependency_candidate) == (True, ())
            and 1 <= len(value.source_artifacts) <= 4 and type(value.source_artifacts) is tuple,
            'informational_source_dependencies')
        records = value.dependency_candidate.dependency_records
        artifacts = {artifact.artifact_id: artifact for artifact in value.source_artifacts}
        _require(len(artifacts) == len(value.source_artifacts) == len(records), 'informational_source_dependency_inventory')
        origins = {item.dependency_id: item for item in value.origin_observations}
        _require(type(value.origin_observations) is tuple and len(origins) == len(value.origin_observations)
            and set(origins) == set(artifacts), 'informational_source_origin_observation_inventory')
        for record in records:
            artifact = artifacts.get(record.dependency_id)
            _require(artifact is not None and not abi.validate_kernel_artifact_v01(artifact)
                and (artifact.owner_root_id, artifact.transaction_id) == (value.owning_root_id, value.transaction_id)
                and record.evidence_ref == artifact.artifact_id
                and record.content_sha256 == _digest(abi.kernel_artifact_to_plain_dict_v01(artifact)['payload'])
                and record.expected_accepting_local_root_id == value.owning_root_id
                and record.source_provenance_refs == (artifact.artifact_id,), 'informational_source_dependency_binding')
            validate_informational_artifact_time_v01(artifact, evaluation_time=value.issued_at,
                valid_from=value.valid_from, valid_to=value.valid_to)
            observation = origins[record.dependency_id]
            _require(dependency.validate_action_dependency_current_observation_v01(observation) == (True, ())
                and (observation.evidence_ref, observation.observed_content_sha256, observation.time_envelope_id,
                    observation.freshness_policy_id, observation.source_provenance_refs) ==
                    (record.evidence_ref, record.content_sha256, record.time_envelope_id,
                        record.freshness_policy_id, record.source_provenance_refs)
                and observation.valid_from_utc <= value.issued_at < observation.valid_to_utc
                and observation.observed_at_utc <= value.issued_at and value.valid_to <= observation.valid_to_utc,
                'informational_source_origin_observation')
        material = _material(value)
        root_input, root_result = _root_review(material, task_id=value.task_id, transaction_id=value.transaction_id,
            owning_root_id=value.owning_root_id, evidence_refs=(value.origin_result_id, value.baseline_report_id,
                *(artifact.artifact_id for artifact in value.source_artifacts)), topology_ref=baseline_bundle.topology.topology_id,
            policy_id=value.policy_identity, time_ref=source.route_eligibility_artifact.artifact_id,
            kernel=value.root_kernel, review_subject=value.review_profile.review_subject)
        _require(value.root_input == root_input and value.root_result == root_result
            and value.carrier_id == 'informational_source:' + _digest(dict(material=material,
                root_input=root_input, root_result=root_result)), 'informational_source_root_binding')
        return True


def validate_informational_origin_v01(value, *, baseline_bundle, host, invocation, result):
    with _historical_baseline_validation_failure_guard_v20():
        return _validate_informational_origin_with_source_v20(value, baseline_bundle=baseline_bundle,
            host=host, invocation=invocation, result=result, source_validator=validate_informational_source_v01)


def _validate_informational_origin_in_pure_scope_v20(value, *, baseline_bundle, host, invocation, result):
    with _historical_baseline_validation_failure_guard_v20():
        return _validate_informational_origin_with_source_v20(value, baseline_bundle=baseline_bundle,
            host=host, invocation=invocation, result=result, source_validator=_validate_informational_source_in_pure_scope_v20)


def _validate_informational_origin_with_source_v20(value, *, baseline_bundle, host, invocation, result,
    source_validator):
    with _diagnostic_span_v01('INFO_ORIGIN',value):
        source_validator(value, baseline_bundle=baseline_bundle)
        from hedgehog.work_execution_host_v01 import RootWorkExecutionHostV01
        from hedgehog.kernel import effect_firewall_v01 as firewall
        _require(type(host) is RootWorkExecutionHostV01 and host.owning_root_id == value.owning_root_id
            and any(invocation is old_invocation and result is old_result for old_invocation, old_result in host.completed_work),
            'informational_source_origin_not_retained')
        admissions = [item for item in host.admitted_catalogue if item.admission_id == invocation.admission_id]
        _require(len(admissions) == 1 and admissions[0].definition.effect_kind == 'PURE',
            'informational_source_origin_capability')
        admitted = firewall.snapshot_admitted_capability_v01(admissions[0])
        _require(not firewall.validate_capability_execution_result_v01(result, invocation, admitted)
            and result.outcome == 'SUCCEEDED', 'informational_source_origin_execution')
        source_material = canonical_json_bytes_v01([abi.kernel_artifact_to_plain_dict_v01(artifact)['payload']
            for artifact in value.source_artifacts]).decode('utf-8')
        _require(invocation.task_id == value.task_id and invocation.owning_root_id == value.owning_root_id
            and invocation.candidate_id is None and invocation.packet_id is None
            and (invocation.invocation_id, result.result_id) == (value.origin_invocation_id, value.origin_result_id)
            and len(invocation.inputs) == 1 and invocation.inputs[0].parameter_name == 'source_material'
            and invocation.inputs[0].value_type == 'TEXT' and invocation.inputs[0].value == source_material
            and len(result.output) == 1 and result.output[0].parameter_name == 'source_sha256'
            and result.output[0].value_type == 'TEXT' and result.output[0].value == value.origin_source_sha256
            == hashlib.sha256(source_material.encode()).hexdigest(), 'informational_source_origin_binding')
        return True


def _build_informational_source_legacy_v01(*, baseline_bundle, dependency_candidate, source_artifacts,
    origin_host, origin_invocation, origin_result, valid_from, valid_to, review_profile):
    source, snapshot, baseline_sha = _baseline_material(baseline_bundle)
    value = InformationalSourceCarrierV01('', 'v01', 'INFORMATIONAL', source.router_input.request_id,
        source.router_input.transaction_id, source.router_input.owning_root_id, snapshot.domain_id, review_profile,
        _digest(source.g2c_source_context.bsep_packet), baseline_bundle.runtime_report.report_id, baseline_sha,
        snapshot.policy_snapshot_id, dependency_candidate, source_artifacts, origin_host.current_sources.observations,
        origin_invocation.invocation_id,
        origin_result.result_id, origin_result.output[0].value, origin_host.current_sources.evaluation_time,
        valid_from, valid_to, source.root_kernel, None, None)
    material = _material(value)
    root_input, root_result = _root_review(material, task_id=value.task_id, transaction_id=value.transaction_id,
        owning_root_id=value.owning_root_id, evidence_refs=(value.origin_result_id, value.baseline_report_id,
            *(artifact.artifact_id for artifact in value.source_artifacts)), topology_ref=baseline_bundle.topology.topology_id,
        policy_id=value.policy_identity, time_ref=source.route_eligibility_artifact.artifact_id, kernel=value.root_kernel,
        review_subject=value.review_profile.review_subject)
    value = replace(value, carrier_id='informational_source:' + _digest(dict(material=material,
        root_input=root_input, root_result=root_result)), root_input=root_input, root_result=root_result)
    validate_informational_origin_v01(value, baseline_bundle=baseline_bundle, host=origin_host,
        invocation=origin_invocation, result=origin_result)
    return value


def build_informational_current_root_review_v01(carrier, *, baseline_bundle, snapshot):
    with _diagnostic_span_v01('INFO_CURRENT_ROOT',carrier):
        validate_informational_source_v01(carrier, baseline_bundle=baseline_bundle)
        return _build_informational_current_root_from_validated_carrier_v02(carrier,
            baseline_bundle=baseline_bundle,snapshot=snapshot)


def _build_informational_current_root_from_validated_carrier_v02(carrier, *, baseline_bundle, snapshot):
    """Private construction immediately after genuine source validation.

    Only the Host's same-lock enrollment-validation path may call this directly.
    It carries no reusable proof/token and skips no current snapshot or Root check.
    Public callers use the validate-first builder above on every invocation.
    """
    _require(carrier.valid_from <= snapshot.evaluation_time < carrier.valid_to
        and carrier.issued_at <= snapshot.evaluation_time, 'informational_source_current_time')
    records = {record.dependency_id: record for record in carrier.dependency_candidate.dependency_records}
    observations = {observation.dependency_id: observation for observation in snapshot.observations}
    origins = {observation.dependency_id: observation for observation in carrier.origin_observations}
    _require(len(observations) == len(snapshot.observations) and set(records) == set(observations),
        'informational_source_current_inventory')
    for key, observation in observations.items():
        record = records[key]
        _require(dependency.validate_action_dependency_current_observation_v01(observation) == (True, ())
            and (observation.evidence_ref, observation.freshness_policy_id,
                observation.source_provenance_refs, observation.valid_from_utc, observation.valid_to_utc,
                observation.observation_context_id) ==
                (record.evidence_ref, record.freshness_policy_id, record.source_provenance_refs,
                    origins[key].valid_from_utc, origins[key].valid_to_utc,origins[key].observation_context_id)
            and observation.valid_from_utc <= snapshot.evaluation_time < observation.valid_to_utc
            and observation.observed_at_utc <= snapshot.evaluation_time, 'informational_source_current_observation')
    # The public observation validator above authenticates the current content-
    # bound ID. Original identity/history remain committed by the carrier.
    commitment_bindings = tuple(dict(dependency_id=key,
        original_content_sha256=records[key].content_sha256,
        original_time_envelope_id=records[key].time_envelope_id,
        original_observation_id=origins[key].observation_id,
        original_observation_context_id=origins[key].observation_context_id,
        current_content_sha256=observations[key].observed_content_sha256,
        current_time_envelope_id=observations[key].time_envelope_id,
        current_observation_id=observations[key].observation_id,
        current_observation_context_id=observations[key].observation_context_id,
        evidence_ref=records[key].evidence_ref,
        freshness_policy_id=records[key].freshness_policy_id,
        source_provenance_refs=records[key].source_provenance_refs,
        valid_from_utc=origins[key].valid_from_utc,valid_to_utc=origins[key].valid_to_utc)
        for key in sorted(records))
    material = dict(carrier_id=carrier.carrier_id, source_revision=snapshot.source_revision,
        task_id=carrier.task_id,transaction_id=carrier.transaction_id,owning_root_id=carrier.owning_root_id,
        commitment_binding_profile='informational_original_current_commitment_v02',
        original_current_commitments=commitment_bindings,
        review_profile=_plain(carrier.review_profile),
        evaluation_time=snapshot.evaluation_time, evaluation_time_source=snapshot.evaluation_time_source,
        evaluation_context_id=snapshot.evaluation_context_id, observations=_plain(snapshot.observations),
        logical_time_bridge=_plain(snapshot.logical_time_bridge))
    root_input, root_result = _root_review(material, task_id=carrier.task_id, transaction_id=carrier.transaction_id,
        owning_root_id=carrier.owning_root_id, evidence_refs=(carrier.carrier_id,
            *(observation.observation_id for observation in snapshot.observations)),
        topology_ref=baseline_bundle.topology.topology_id, policy_id=carrier.policy_identity,
        time_ref=baseline_bundle.source_context.route_eligibility_artifact.artifact_id, kernel=carrier.root_kernel,
        review_subject=carrier.review_profile.review_subject)
    return InformationalCurrentRootReviewV01(carrier.carrier_id, snapshot.source_revision, snapshot.evaluation_time,
        snapshot.evaluation_time_source, snapshot.evaluation_context_id,
        tuple(observation.observation_id for observation in snapshot.observations), carrier.root_kernel, root_input, root_result)

def build_informational_invalidation_v01(*, host, capture, observed_artifact, require_current=True):
    from hedgehog.work_execution_host_v01 import validate_retained_informational_source_capture_v01
    _require(type(require_current) is bool, 'informational_invalidation_mode')
    validate_retained_informational_source_capture_v01(host, capture, require_current=require_current)
    _require(not abi.validate_kernel_artifact_v01(observed_artifact), 'informational_invalidation_artifact')
    carrier = capture.carrier
    validate_informational_artifact_time_v01(observed_artifact, evaluation_time=capture.evaluation_time,
        valid_to=carrier.valid_to)
    originals = [artifact for artifact in carrier.source_artifacts if artifact.artifact_id in observed_artifact.parent_refs]
    _require(len(originals) == 1, 'informational_invalidation_predecessor')
    original = originals[0]
    observation = next(item for item in capture.observations if item.dependency_id == original.artifact_id)
    _require((observed_artifact.owner_root_id, observed_artifact.transaction_id, observed_artifact.artifact_type) ==
        (original.owner_root_id, original.transaction_id, original.artifact_type)
        and observation.observed_content_sha256 == _digest(abi.kernel_artifact_to_plain_dict_v01(observed_artifact)['payload'])
        and observation.observed_content_sha256 != _digest(abi.kernel_artifact_to_plain_dict_v01(original)['payload']),
        'informational_invalidation_current_binding')
    value = InformationalInvalidationV01('', carrier.carrier_id, original.artifact_id, original.artifact_id,
        observed_artifact, observation.observation_id, capture.source_revision, capture.host_revision,
        capture.capture_ordinal, capture.evaluation_time, capture.evaluation_time_source,
        capture.evaluation_context_id, capture.current_root_review.root_result.decision_id)
    return replace(value, invalidation_id='informational_invalidation:' + _digest(
        {field.name: _plain(getattr(value, field.name)) for field in fields(value) if field.name != 'invalidation_id'}))


def validate_informational_invalidation_v01(value, *, host, capture):
    _require(type(value) is InformationalInvalidationV01
        and value == build_informational_invalidation_v01(host=host, capture=capture,
            observed_artifact=value.observed_artifact, require_current=False), 'informational_invalidation_binding')
    return True


def informational_source_to_plain_data_v01(value):
    _require(type(value) in (InformationalSourceCarrierV01, InformationalCurrentRootReviewV01,
        InformationalInvalidationV01), 'informational_source_plain_type')
    return _plain(value)


# This source profile is selected only by a separately admitted isolated entry.
# Its label commits an algorithm; it is not ownership, permission or a PASS.
OWNED_HISTORICAL_ACQUISITION_PURPOSE_V02 = (
    'BOUNDED_DOCUMENT_SOURCE_REVIEW_OWNED_HISTORICAL_FORMATTER_V02')


def build_informational_review_profile_v02(*, domain_id, review_subject):
    """Build the distinct canonical profile; callers supply no validation proof."""
    _require(all(type(item) is str and 0 < len(item.encode('utf-8')) <= 160
        for item in (domain_id, review_subject)), 'informational_source_review_profile')
    material = dict(domain_id=domain_id, review_subject=review_subject,
        purpose=OWNED_HISTORICAL_ACQUISITION_PURPOSE_V02)
    return InformationalReviewProfileV01('informational_review_profile:' + _digest(material), **material)


def _canonical_owned_profile_v02(profile):
    return (type(profile) is InformationalReviewProfileV01
        and profile.purpose == OWNED_HISTORICAL_ACQUISITION_PURPOSE_V02
        and profile == build_informational_review_profile_v02(domain_id=profile.domain_id,
            review_subject=profile.review_subject))


def _owned_historical_shape_v02(baseline):
    from hedgehog.kernel import fractal_runtime_v02 as fractal
    if type(baseline) is not fractal.FractalRuntimeExecutionBundleV02 \
            or baseline.observed_work_context is not None:
        return False
    source = baseline.source_context
    if type(source) is not fractal.FractalRuntimeSourceContextV02:
        return False
    # Inspect only these three public constructor-backed attributes. Class
    # defaults cannot establish their actual instance presence or ownership.
    attributes = vars(source)
    return all(name in attributes and attributes[name] is None for name in (
        'current_temporal_binding', 'current_temporal_verification',
        'current_observed_work_context'))


def _baseline_material_owned_historical_v02(baseline):
    """Acquire under the admitted no-competing-writer historical entry contract.

    Shape is not an ownership test. Unknown callers must use the legacy entry.
    Every supported call executes the genuine validating formatter. This profile
    explicitly has formatter-first errors and no post-formatter legacy retry.
    """
    if not _owned_historical_shape_v02(baseline):
        return _baseline_material(baseline)
    with _diagnostic_span_v01('INFO_BASELINE', baseline):
        from hedgehog.kernel import fractal_runtime_v02 as fractal
        material = fractal.fractal_runtime_execution_bundle_to_plain_data_v02(baseline)
        source = baseline.source_context
        snapshot = source.router_input.local_routing_snapshot
        _require(snapshot.action_class == 'NON_ACTION', 'informational_source_non_action')
        _require(not baseline.source_binding.downstream_action_packet_required
            and source.root_decision_result.decision == 'ACCEPT', 'informational_source_route')
        return source, snapshot, _digest(material)


_HISTORICAL_BASELINE_CLASSES_V20 = {'hedgehog.kernel.fractal_runtime_v02': ('FractalRuntimePolicyV02', 'FractalRuntimeBudgetV02', 'RuntimeTopologySourceBindingV02', 'RuntimeTopologySeedV02', 'RuntimeTopologyNodeV02', 'RuntimeTopologyEdgeV02', 'RuntimeAssignmentV02', 'RuntimeExecutionTopologyV02', 'ParentChildScopeProjectionV02', 'FractalCellInputV02', 'FractalCellQueueEntryV02', 'FractalReviseObservationV02', 'FractalPartialFailureRecordV02', 'FractalBackpressureStateV02', 'FractalCellResultV02', 'FractalRuntimeTraceV02', 'FractalRuntimeReportV02', 'FractalRuntimeValidationReportV02', 'FractalRuntimeSourceContextV02', 'FractalRuntimeExecutionBundleV02'), 'hedgehog.kernel.execution_mode_router_v01': ('ExecutionModeBSEPBindingV01', 'ExecutionModeReplayBindingV01', 'ExecutionModeG2ABindingV01', 'ExecutionModeG2BBindingV01', 'ExecutionModeLocalModeProfileV01', 'ExecutionModeLocalRoutingSnapshotV01', 'ExecutionModeRouterInputV01', 'ExecutionModeFeasibilityRowV01', 'ExecutionModeProposalV01', 'RootExecutionModeReviewInputV01', 'RootExecutionModeDecisionV01', 'ExecutionModeValidationReportV01', 'ExecutionModeSourceContextV01'), 'hedgehog.kernel.abi_v01': ('_FrozenJSONObject', 'KernelArtifactV01', 'CausalConsumptionRefV01'), 'hedgehog.kernel.root_decision_v01': ('_FrozenJSONObject', 'RootDecisionInputV01', 'RootDecisionResultV01', 'RootDecisionKernelV01'), 'hedgehog.kernel.semantic_work_v01': ('_FrozenJSONObject', 'SemanticWorkRequestV01', 'EvidenceBindingV01', 'ConstraintBindingV01', 'UncertaintyBindingV01', 'NormalizedClaimV01', 'ActorContributionV01', 'ConflictSetV01', 'SynthesisProposalV01', 'RootReviewPacketV01'), 'hedgehog.kernel.transition_registry_v01': ('TransitionRuleV01', 'TransitionDecisionV01', 'TransitionRegistryV01'), 'hedgehog.kernel.trust_model_v01': ('ComponentTrustProfileV01',), 'hedgehog.drs_memory_resolution_v01': ('DRSTemporalQueryV01', 'QueryEvaluationStateV01', 'ResolutionCandidateV01', 'RetrievalPlanV01', 'MemoryDescentBudgetV01', 'MemoryDescentRequestV01', 'MemoryDescentResultV01', 'DRSResolutionReportV01'), 'hedgehog.drs_g2b_compatibility_v01': ('LegacyDRSProjectionV01',), 'hedgehog.drs_semantic_address_v01': ('SemanticAddressV01', 'MemoryPointerV01', 'ArtifactPointerV01', 'LineageEdgeV01', 'DRSAuthorityEnvelopeV01', 'DRSTimeEnvelopeV01', 'MeaningRecordV01'), 'hedgehog.local_drs_resolver': ('SemanticDRSRecordInput', 'SemanticResolveQuery', 'ResolvedDRSCandidate', 'ResolvedDRSReport'), 'hedgehog.local_drs_v02': ('DRSLineageRef', 'DRSFreshnessEnvelope', 'TemporalQueryV02', 'DRSRecordV02', 'DRSReuseDecision', 'DRSResolveReport', 'LocalDRSResolveInputV02', 'DRSResolveTableRowV02', 'DRSReuseDecisionReportV02'), 'hedgehog.reuse_certificate_v01': ('RootShortcutAuthorizationProjectionV01', 'ReuseCertificateV01', 'G2AActionHistoryBindingV01')}
_HISTORICAL_BASELINE_SCOPE_V20 = _ContextVar('historical_baseline_validation_scope_v20', default=None)
_HISTORICAL_BASELINE_MAX_ROWS_V20 = 65536
_HISTORICAL_BASELINE_MAX_EDGES_V20 = 524288


class _HistoricalBaselineEdgesV20:
    """Exact strong graph edges for the finite admitted historical class profile."""
    def __init__(self, baseline):
        self.rows, self.classes = [], []
        self.supported = False
        allowed = set()
        for module_name, names in _HISTORICAL_BASELINE_CLASSES_V20.items():
            module = _sys.modules.get(module_name)
            if module is not None:
                for name in names:
                    cls = vars(module).get(name)
                    if type(cls) is type and cls.__module__ == module_name and cls.__name__ == name:
                        allowed.add(cls)
        active, seen, class_seen = set(), set(), set()
        edge_count = 0

        def visit(value):
            nonlocal edge_count
            cls = type(value)
            if value is None or cls in (str, int, bool, float, bytes):
                return True
            identity = id(value)
            if identity in active:
                return False
            if identity in seen:
                return True
            if len(self.rows) >= _HISTORICAL_BASELINE_MAX_ROWS_V20:
                return False
            active.add(identity)
            if cls in (tuple, list):
                owner, keys, edges = None, None, tuple(value)
            elif cls is dict:
                owner, keys, edges = value, tuple(value), tuple(value.values())
                if any(type(key) is not str for key in keys):
                    return False
            elif cls in allowed and is_dataclass(cls) and cls.__dataclass_params__.frozen \
                    and cls.__getattribute__ is object.__getattribute__ and '__slots__' not in vars(cls):
                owner = object.__getattribute__(value, '__dict__')
                if type(owner) is not dict or any(type(key) is not str for key in owner):
                    return False
                keys, edges = tuple(owner), tuple(owner.values())
                # Include every actual attribute, notably the historical InitVar sidecars.
                if not all(field.name in owner for field in fields(value)):
                    return False
                if cls not in class_seen:
                    class_values = vars(cls)
                    annotations = class_values.get('__annotations__')
                    if '__annotations__' in class_values and type(annotations) is not dict:
                        return False
                    annotation_keys = None if annotations is None else tuple(annotations)
                    annotation_edges = None if annotations is None else tuple(annotations.values())
                    field_rows = tuple((field, field.name, field._field_type) for field in fields(cls))
                    self.classes.append((cls, tuple(class_values), tuple(class_values.values()),
                        annotations, annotation_keys, annotation_edges, field_rows))
                    class_seen.add(cls)
            else:
                return False
            edge_count += len(edges)
            if edge_count > _HISTORICAL_BASELINE_MAX_EDGES_V20:
                return False
            self.rows.append((value, cls, owner, keys, edges))
            if not all(visit(edge) for edge in edges):
                return False
            active.remove(identity)
            seen.add(identity)
            return True

        try:
            self.supported = _owned_historical_shape_v02(baseline) and visit(baseline)
        except (AttributeError, TypeError, RecursionError):
            self.supported = False
        if not self.supported:
            self.rows.clear()
            self.classes.clear()

    @staticmethod
    def _same_edges(current, retained):
        return len(current) == len(retained) and all(a is b for a, b in zip(current, retained))

    def unchanged(self):
        if not self.supported:
            return False
        try:
            for cls, keys, edges, annotations, annotation_keys, annotation_edges, field_rows in self.classes:
                current = vars(cls)
                if not self._same_edges(tuple(current), keys) or not self._same_edges(tuple(current.values()), edges):
                    return False
                if annotations is None:
                    if '__annotations__' in current:
                        return False
                elif current.get('__annotations__') is not annotations \
                        or not self._same_edges(tuple(annotations), annotation_keys) \
                        or not self._same_edges(tuple(annotations.values()), annotation_edges):
                    return False
                current_fields = fields(cls)
                if len(current_fields) != len(field_rows) or any(field is not old or field.name is not name
                        or field._field_type is not kind for field, (old, name, kind) in zip(current_fields, field_rows)):
                    return False
            for value, cls, owner, keys, edges in self.rows:
                if type(value) is not cls:
                    return False
                if keys is None:
                    current = value
                else:
                    current = value if cls is dict else object.__getattribute__(value, '__dict__')
                    if current is not owner or not self._same_edges(tuple(current), keys):
                        return False
                    current = tuple(current.values())
                if not self._same_edges(current, edges):
                    return False
            return True
        except (AttributeError, TypeError):
            return False


_HISTORICAL_ROOT_PREDICATES_V21 = (
    ('hedgehog.informational_source_v01', ('_digest', '_plain', '_require', '_root_review', 'abi', 'canonical_json_bytes_v01', 'fields', 'hashlib', 'is_dataclass', 'root', 'semantic', 'trust')),
    ('hedgehog.kernel.abi_v01', ('ARTIFACT_TYPES', 'AUTHORITY_CLASSES', 'KERNEL_ABI_MAJOR_VERSION', 'KernelArtifactV01', 'LIFECYCLE_STATES', 'SUPPORTED_ABI_VERSIONS', '_ABI_VERSION_PATTERN', '_AWARE_TIMESTAMP_PATTERN', '_FRESHNESS_CLASSES', '_FrozenJSONObject', '_RESERVED_PAYLOAD_FIELDS', '_SCHEMA_VERSION_PATTERN', '_TIME_ENVELOPE_FIELDS', '_abi_version_errors', '_aware_timestamp_valid', '_canonical_json_bytes_v01', '_contains_surrogate', '_dataclass', '_datetime', '_dedupe', '_frozen_json_structure_valid', '_frozen_json_valid', '_kernel_artifact_errors', '_kernel_artifact_plain', '_parse_timestamp', '_payload_has_reserved_field', '_thaw_json_validated', '_thaw_json_value', '_time_envelope_valid', '_valid_text', '_valid_text_tuple', 'kernel_artifact_to_plain_dict_v01')),
    ('hedgehog.kernel.integrity_replay_v01', ('_HASH_PREFIX', '_JSON_NORMALIZATION_ERROR_REASONS', '_Mapping', '_contains_surrogate', '_hashlib', '_is_dataclass', '_is_known_json_normalization_error', '_json', '_math', '_normalize_json_value', 'canonical_json_bytes_v01', 'domain_separated_sha256_hex_v01')),
    ('hedgehog.kernel.root_decision_v01', ('POST_VV_HARD_FAILURE_CODES', 'ROOT_DECISIONS', 'ROOT_DECISION_ACCEPT', 'ROOT_DECISION_BLOCKED_FAIL_CLOSED', 'ROOT_DECISION_DEFER', 'ROOT_DECISION_NEEDS_MORE_EVIDENCE', 'ROOT_DECISION_NEEDS_USER', 'ROOT_DECISION_NO_UPDATE', 'ROOT_DECISION_REJECT', 'ROOT_DECISION_VERSION', 'RootDecisionInputV01', 'RootDecisionKernelV01', 'RootDecisionResultV01', '_CONFLICT_POLICIES', '_DECIDE_REASONS', '_FrozenJSONObject', '_HARD_FAILURE_ORDER', '_INPUT_DOMAIN', '_INPUT_REASONS', '_KERNEL_DOMAIN', '_Mapping', '_NO_CANDIDATE_POLICIES', '_PRECEDENCE_ORDER', '_RESULT_DOMAIN', '_RESULT_REASON_GRAMMAR', '_ROOT_REVIEW_STATE', '_RootReviewPacketV01', '_SYNTHESIS_AUTHORITY_ADVISORY', '_TRANSITION_RETURN_TO_ROOT', '_TransitionDecisionV01', '_TransitionRegistryV01', '_allowed_reason', '_build_default_transition_registry_v01', '_canonical_bytes', '_canonical_json_bytes_v01', '_canonical_root_review_transitions_v01', '_conflict_valid', '_dataclass', '_decide_validated', '_dedupe', '_domain_separated_sha256_hex_v01', '_exact_object', '_freeze_json_object', '_freeze_json_snapshot', '_frozen_json_structure_valid', '_frozen_json_valid', '_gt_error', '_hash', '_input_errors', '_input_plain', '_kernel_errors', '_kernel_plain', '_lookup_transition_v01', '_permission_valid', '_policy_valid', '_post_vv_valid', '_prior_valid', '_result_id', '_result_plain', '_result_structure_valid', '_semantic_work_to_plain_dict_v01', '_temporal_valid', '_thaw_json_validated', '_thaw_json_value', '_transition_decision_to_plain_dict_v01', '_transition_registry_to_plain_dict_v01', '_valid_sha256', '_valid_text', '_valid_text_list', '_valid_text_tuple', '_validate_transition_decision_v01', '_validate_transition_registry_v01', 'build_root_decision_input_v01', 'decide_root_v01', 'root_decision_input_to_plain_dict_v01', 'root_decision_kernel_to_plain_dict_v01', 'root_decision_result_to_plain_dict_v01', 'validate_root_decision_input_v01', 'validate_root_decision_result_v01')),
    ('hedgehog.kernel.semantic_work_v01', ('ActorContributionV01', 'CLAIM_AUTHORITY_NONE', 'CONFLICT_STATE', 'CONSTRAINT_CLASSES', 'CONSTRAINT_EVALUATION_STATES', 'CONTRIBUTION_MODES', 'ConflictSetV01', 'ConstraintBindingV01', 'EVIDENCE_STATES', 'EVIDENCE_STATE_MISSING', 'EVIDENCE_STATE_REJECTED', 'EvidenceBindingV01', 'NormalizedClaimV01', 'ROOT_REVIEW_STATE', 'RootReviewPacketV01', 'SYNTHESIS_AUTHORITY_ADVISORY', 'SemanticWorkRequestV01', 'SynthesisProposalV01', 'UncertaintyBindingV01', '_CONFLICT_DOMAIN', '_ComponentTrustProfileV01', '_FORBIDDEN_ACTOR_ROLES', '_FrozenJSONObject', '_MODE_ROLE_MAP', '_Mapping', '_PACKET_DOMAIN', '_ROOT_REVIEW_PACKET_BUILDER_REASONS', '_SYNTHESIS_DOMAIN', '_build_conflict_sets', '_build_packet_from_validated', '_canonical_claim_bytes', '_canonical_claim_sequences_equal', '_canonical_conflict_bytes', '_canonical_conflict_sequences_equal', '_canonical_json_bytes_v01', '_claim_errors', '_claim_plain', '_conflict_hash_material', '_conflict_plain', '_conflict_valid', '_constraint_errors', '_constraint_plain', '_contribution_contract_errors', '_contribution_plain', '_dataclass', '_domain_separated_sha256_hex_v01', '_evidence_errors', '_evidence_plain', '_freeze_json_snapshot', '_freeze_json_value', '_frozen_json_structure_valid', '_frozen_json_valid', '_packet_plain', '_packet_structurally_valid', '_request_errors', '_request_plain', '_semantic_projection', '_synthesis_plain', '_synthesis_valid', '_thaw_json_validated', '_thaw_json_value', '_uncertainty_errors', '_uncertainty_plain', '_valid_confidence', '_valid_sha256', '_valid_text', '_valid_text_tuple', '_validate_trust_profiles_v01', 'build_actor_contribution_v01', 'build_evidence_binding_v01', 'build_normalized_claim_v01', 'build_root_review_packet_from_contributions_v01', 'build_semantic_work_request_v01', 'semantic_work_to_plain_dict_v01', 'validate_actor_contribution_v01', 'validate_root_review_packet_v01', 'validate_semantic_work_request_v01')),
    ('hedgehog.kernel.transition_registry_v01', ('CONTINUOUS_DELTA_TRANSITION_REGISTRY_PROFILE_VERSION_V01', 'DECISION_ALLOW', 'DECISION_BLOCKED_FAIL_CLOSED', 'DECISION_NEEDS_MORE_EVIDENCE', 'DECISION_NEEDS_USER', 'DECISION_RETURN_TO_ROOT', 'EXECUTION_MODE_TRANSITION_REGISTRY_PROFILE_VERSION_V01', 'EXECUTION_MODE_TRANSITION_REGISTRY_RULE_COUNT_V01', 'SUPPORTED_ABI_MAJOR_VERSIONS', 'TRANSITION_ATTEMPTED_EFFECTS', 'TRANSITION_DECISIONS', 'TRANSITION_GUARD_IDS', 'TRANSITION_REGISTRY_VERSION', 'TransitionDecisionV01', 'TransitionRegistryV01', 'TransitionRuleV01', '_ACTOR_ROLES', '_ARTIFACT_TYPES', '_CANONICAL_REASONS', '_CONTINUOUS_DELTA_TRANSITION_RULE_COUNT_V01', '_CONTINUOUS_DELTA_TRANSITION_RULE_ROWS_V01', '_DECISION_DOMAIN', '_DEFAULT_REFERENCE_V01', '_EXECUTION_MODE_TRANSITION_RULE_ROWS_V01', '_FRACTAL_RUNTIME_TRANSITION_PROFILE_VERSION_V02', '_FRACTAL_RUNTIME_TRANSITION_RULE_COUNT_V02', '_FRACTAL_RUNTIME_TRANSITION_RULE_ROWS_V02', '_LIFECYCLE_STATES', '_LOOKUP_REASONS', '_REGISTRY_DOMAIN', '_build_decision', '_canonical_bytes', '_canonical_json_bytes_v01', '_canonical_rules', '_continuous_delta_transition_registry_material_v01', '_continuous_delta_transition_rules_v01', '_dataclass', '_decision_id', '_decision_plain', '_decision_structure_valid', '_dedupe', '_default_reference_v01', '_default_registry_matches_reference_v01', '_domain_separated_sha256_hex_v01', '_exact_constant_value_v01', '_execution_mode_transition_registry_material_v01', '_execution_mode_transition_rules_v01', '_fractal_runtime_transition_registry_material_v02', '_fractal_runtime_transition_rules_v02', '_hash', '_lookup_input_valid', '_lookup_transition_checked_v01', '_registry_accepted_for_lookup_v01', '_registry_errors', '_registry_plain', '_rule_errors', '_rule_key', '_rule_plain', '_rule_reference_material_v01', '_stable_value_error', '_valid_text', '_valid_text_tuple', 'build_default_transition_registry_v01', 'lookup_transition_v01', 'transition_decision_to_plain_dict_v01', 'transition_registry_to_plain_dict_v01', 'validate_continuous_delta_transition_registry_profile_v01', 'validate_execution_mode_transition_registry_profile_v01', 'validate_fractal_runtime_transition_registry_profile_v02', 'validate_transition_decision_v01', 'validate_transition_registry_v01')),
    ('hedgehog.kernel.trust_model_v01', ('ComponentTrustProfileV01', '_EXPECTED_BY_ID', '_EXPECTED_IDS', '_PROFILE_ROWS', '_dataclass', '_profile_errors', '_valid_text', '_valid_text_tuple', '_validate_profiles', 'build_default_component_trust_profiles_v01', 'validate_component_trust_profiles_v01')),
)

# Private reconstruction proof. The independently accepted original descriptor
# binds the exact cold predicate basis; no historical permission is restored.
_ROOT_EXPECTED_ORIGINAL_CONTRACT_V21 = 'e681e70f8f35e0a3f0e8966f251709826640147a8d49ad0c5a5abbd7d4f7eb95'
_ROOT_EXPECTED_ORIGINAL_CONTRACT_REF_V21 = {'path': 'review/stage08_full_minimal_stand_passage/isolated/HOP3_ORIGINAL_CONTRACT_01/original_root_contract.json', 'sha256': 'f46b833e6533a5a54bfcbe3ae75f17dde6abe694a02ee6941a1ec9a2c486aff6', 'size_bytes': 1005436}

class _RootReuseUnsupportedV21(Exception):
    pass


def _root_contract_require_v21(value, code):
    if not value:
        raise _RootReuseUnsupportedV21()

def _historical_root_key_v21(value, *, maximum_nodes=65536):
    """Exact bounded primitive material, without user equality or serializers."""
    if type(maximum_nodes) is not int or not 1 <= maximum_nodes <= 1048576:
        raise _RootReuseUnsupportedV21()
    active = set()
    count = 0
    def freeze(item):
        nonlocal count
        count += 1
        if count > maximum_nodes:
            raise _RootReuseUnsupportedV21()
        cls = type(item)
        if item is None or cls in (str, int, bool, bytes):
            return cls.__name__, item
        if cls is float:
            if not _root_math_v21.isfinite(item):
                raise _RootReuseUnsupportedV21()
            return 'float', item.hex()
        if cls not in (tuple, list, dict):
            raise _RootReuseUnsupportedV21()
        identity = id(item)
        if identity in active:
            raise _RootReuseUnsupportedV21()
        active.add(identity)
        try:
            if cls is dict:
                if any(type(key) is not str for key in item):
                    raise _RootReuseUnsupportedV21()
                return 'dict', tuple((key, freeze(child)) for key, child in item.items())
            return cls.__name__, tuple(freeze(child) for child in item)
        finally:
            active.remove(identity)
    return freeze(value)


class _HistoricalRootEdgesV21:
    """Owned structural material only; no Host, callable or permission nodes."""

    def __init__(self, roots, allowed_classes):
        rows = []
        seen, active = (set(), set())
        edge_count = 0

        def visit(value):
            nonlocal edge_count
            cls = type(value)
            if value is None or cls in (str, int, bool, float, bytes):
                return
            identity = id(value)
            if identity in active:
                raise _RootReuseUnsupportedV21()
            if identity in seen:
                return
            if len(rows) >= 65536:
                raise _RootReuseUnsupportedV21()
            active.add(identity)
            if cls in (tuple, list):
                owner, keys, edges = (None, None, tuple(value))
            elif cls in (dict, _root_types_v21.MappingProxyType):
                owner, keys, edges = (value, tuple(value), tuple(value.values()))
                if any((type(key) is not str for key in keys)):
                    raise _RootReuseUnsupportedV21()
            elif cls in (set, frozenset):
                if any((type(child) not in (str, int, bool, bytes) for child in value)):
                    raise _RootReuseUnsupportedV21()
                rows.append(('set', value, cls, frozenset(value)))
                active.remove(identity)
                seen.add(identity)
                return
            elif cls in allowed_classes and is_dataclass(cls) and cls.__dataclass_params__.frozen and (cls.__getattribute__ is object.__getattribute__) and ('__slots__' not in vars(cls)):
                owner = object.__getattribute__(value, '__dict__')
                if type(owner) is not dict or any((type(key) is not str for key in owner)):
                    raise _RootReuseUnsupportedV21()
                keys, edges = (tuple(owner), tuple(owner.values()))
                if not all((field.name in owner for field in fields(cls))):
                    raise _RootReuseUnsupportedV21()
            else:
                raise _RootReuseUnsupportedV21()
            edge_count += len(edges)
            if edge_count > 524288:
                raise _RootReuseUnsupportedV21()
            rows.append(('edges', value, cls, owner, keys, edges))
            for edge in edges:
                visit(edge)
            active.remove(identity)
            seen.add(identity)
        for value in roots:
            visit(value)
        self.rows = tuple(rows)

def _same_root_edges_v21(current, previous):
    return len(current) == len(previous) and all((value is old for value, old in zip(current, previous)))

def _root_edges_unchanged_v21(rows):
    if type(rows) is not tuple:
        return False
    try:
        for row in rows:
            if row[0] == 'set':
                _, value, cls, before = row
                if type(value) is not cls or any((type(child) not in (str, int, bool, bytes) for child in value)) or frozenset(value) != before:
                    return False
                continue
            _, value, cls, owner, keys, edges = row
            if type(value) is not cls:
                return False
            if keys is None:
                current = value
            else:
                current = value if cls in (dict, _root_types_v21.MappingProxyType) else object.__getattribute__(value, '__dict__')
                if current is not owner or not _same_root_edges_v21(tuple(current), keys):
                    return False
                current = tuple(current.values())
            if not _same_root_edges_v21(current, edges):
                return False
        return True
    except (AttributeError, TypeError):
        return False

def _root_normalized_code_v21(code):
    """Remove location-only fields; retain every executable code field."""
    constants = tuple((_root_normalized_code_v21(value) if type(value) is _root_types_v21.CodeType else value for value in code.co_consts))
    return code.replace(co_filename='', co_firstlineno=0, co_linetable=b'', co_consts=constants)

def _root_code_sha256_v21(code):
    return hashlib.sha256(_root_marshal_v21.dumps(_root_normalized_code_v21(code))).hexdigest()

def _root_code_names_v21(code):
    names = set(code.co_names)
    for value in code.co_consts:
        if type(value) is _root_types_v21.CodeType:
            names.update(_root_code_names_v21(value))
    return names

class _RootContractDescriptorV21:
    """Finite reflection with no arbitrary equality, repr or serialization hook."""

    def __init__(self):
        self.active = set()
        self.nodes = 0
        self.generated_functions = {}

    def describe(self, value):
        self.nodes += 1
        _root_contract_require_v21(self.nodes <= 1000000, 'hop3_contract_descriptor_bound')
        kind = type(value)
        if value is None or kind in (str, int, bool):
            return [kind.__name__, value]
        if kind is float:
            if _root_math_v21.isinf(value):
                return ['known_float_infinity_sentinel', 'positive' if value > 0 else 'negative']
            _root_contract_require_v21(_root_math_v21.isfinite(value), 'hop3_contract_nonfinite')
            return ['float', value.hex()]
        if kind is bytes:
            return ['bytes_hex', value.hex()]
        if kind is _root_types_v21.CodeType:
            return ['code', _root_code_sha256_v21(value)]
        if kind is _root_types_v21.ModuleType:
            return ['module', value.__name__]
        if kind is _root_re_v21.Pattern:
            return ['compiled_regex', self.describe(value.pattern), value.flags]
        if kind is _root_types_v21.BuiltinFunctionType:
            owner = value.__self__
            owner_name = owner.__name__ if type(owner) is _root_types_v21.ModuleType else owner.__module__ + '.' + owner.__qualname__ if isinstance(owner, type) else None
            return ['builtin_callable', value.__module__, value.__qualname__, owner_name]
        if kind in (_root_types_v21.MemberDescriptorType, _root_types_v21.GetSetDescriptorType, _root_types_v21.MethodDescriptorType, _root_types_v21.WrapperDescriptorType, _root_types_v21.ClassMethodDescriptorType):
            return ['builtin_descriptor', kind.__name__, value.__name__, value.__objclass__.__module__ + '.' + value.__objclass__.__qualname__]
        if value is NotImplemented or value is Ellipsis:
            return ['builtin_singleton', kind.__name__]
        if type(value) in (type, _root_abc_module_v21.ABCMeta):
            return ['class_binding', type.__getattribute__(value, '__module__'), type.__getattribute__(value, '__qualname__')]
        if kind in (staticmethod, classmethod):
            return [kind.__name__, self.describe(value.__func__)]
        if kind is property:
            return ['property', self.describe(value.fget), self.describe(value.fset), self.describe(value.fdel)]
        identity = id(value)
        _root_contract_require_v21(identity not in self.active, 'hop3_contract_cycle')
        self.active.add(identity)
        try:
            if kind is _root_types_v21.FunctionType:
                token = value.__module__ + '.' + value.__qualname__ + ':' + _root_code_sha256_v21(value.__code__)
                previous = self.generated_functions.get(token)
                _root_contract_require_v21(previous is None or previous is value, 'hop3_contract_function_token_collision')
                globals_name = value.__globals__.get('__name__')
                globals_module = _sys.modules.get(globals_name) if type(globals_name) is str else None
                _root_contract_require_v21(type(globals_module) is _root_types_v21.ModuleType
                    and value.__globals__ is vars(globals_module), 'hop3_contract_function_globals_origin')
                self.generated_functions[token] = value
                cells = () if value.__closure__ is None else tuple((cell.cell_contents for cell in value.__closure__))
                return ['python_function', value.__module__, value.__qualname__, _root_code_sha256_v21(value.__code__), self.describe(value.__defaults__), self.describe(value.__kwdefaults__), self.describe(cells)]
            if kind in (tuple, list):
                return [kind.__name__, [self.describe(item) for item in value]]
            if kind in (dict, _root_types_v21.MappingProxyType):
                _root_contract_require_v21(all((type(key) in (str, int, bool, bytes, tuple) for key in value)), 'hop3_contract_mapping_key')
                return [kind.__name__, [[self.describe(key), self.describe(item)] for key, item in value.items()]]
            if kind in (set, frozenset):
                items = [self.describe(item) for item in value]
                return [kind.__name__, sorted(items, key=lambda item: _root_json_v21.dumps(item, sort_keys=True))]
            if kind is _root_dataclasses_v21.Field:
                names = ('name', 'type', 'default', 'default_factory', 'init', 'repr', 'hash', 'compare', 'metadata', 'kw_only', '_field_type')
                return ['dataclass_field', [[name, self.describe(object.__getattribute__(value, name))] for name in names]]
            if kind.__module__ == 'dataclasses' and kind.__name__ in ('_MISSING_TYPE', '_KW_ONLY_TYPE'):
                return ['dataclass_singleton', kind.__name__]
            if kind.__module__ == 'dataclasses' and kind.__name__ == '_FIELD_BASE':
                return ['dataclass_field_kind', object.__getattribute__(value, 'name')]
            if kind.__module__ == 'dataclasses' and kind.__name__ == '_DataclassParams':
                names = tuple((name for name, descriptor in vars(kind).items() if type(descriptor) is _root_types_v21.MemberDescriptorType))
                return ['dataclass_parameters', [[name, self.describe(object.__getattribute__(value, name))] for name in names]]
            raise _RootReuseUnsupportedV21()
        finally:
            self.active.remove(identity)

    def class_contract(self, cls):
        _root_contract_require_v21(type(cls) in (type, _root_abc_module_v21.ABCMeta), 'hop3_contract_class_metaclass')
        rows = []
        for name, value in type.__getattribute__(cls, '__dict__').items():
            if name == '_abc_impl':
                registry = _root_abc_v21._get_dump(cls)[0]
                referents = [ref() for ref in registry]
                _root_contract_require_v21(all((isinstance(item, type) for item in referents)), 'hop3_contract_abc_registry')
                rows.append([name, ['abc_registry_only_dynamic_caches_excluded', sorted((item.__module__ + '.' + item.__qualname__ for item in referents))]])
            else:
                rows.append([name, self.describe(value)])
        return dict(class_name=type.__getattribute__(cls, '__module__') + '.' + type.__getattribute__(cls, '__qualname__'), metaclass=type(cls).__module__ + '.' + type(cls).__qualname__, mro=[item.__module__ + '.' + item.__qualname__ for item in type.__getattribute__(cls, '__mro__')], attributes=rows)

    def function_resolution(self, function):
        namespace = function.__globals__
        builtins = function.__builtins__
        _root_contract_require_v21(type(namespace) is dict and type(builtins) is dict, 'hop3_contract_function_namespace')
        rows = []
        for name in sorted(_root_code_names_v21(function.__code__)):
            present = name in namespace
            builtin = name in builtins
            if function.__module__ == 'json' and function.__name__ == 'dumps' and (name == '_default_encoder'):
                rows.append(dict(name=name, global_present=present, builtin_present=builtin, resolution_scope='UNREACHABLE_FOR_FIXED_ENSURE_ASCII_FALSE_SORT_KEYS_TRUE_SEPARATORS_ALLOW_NAN_FALSE'))
                continue
            rows.append(dict(name=name, global_present=present, global_value=self.describe(namespace[name]) if present else None, builtin_present=builtin, builtin_value=self.describe(builtins[name]) if builtin else None))
        return rows

def _root_observed_contract_v21():
    _root_contract_require_v21(_root_types_v21.GenericAlias is _root_generic_alias_v21,
        'hop3_contract_generic_alias_origin')
    _root_contract_require_v21(_root_json_v21.encoder.c_make_encoder is _root_json_native_v21.make_encoder
        and _root_json_v21.encoder.c_encode_basestring is _root_json_native_v21.encode_basestring
        and _root_json_v21.encoder.c_encode_basestring_ascii is _root_json_native_v21.encode_basestring_ascii,
        'hop3_contract_c_encoder_origin')
    descriptor = _RootContractDescriptorV21()
    namespace_rows = []
    native_classes = {}
    for module_name, names in _HISTORICAL_ROOT_PREDICATES_V21:
        module = _sys.modules.get(module_name)
        _root_contract_require_v21(type(module) is _root_types_v21.ModuleType, 'hop3_contract_module_unavailable')
        namespace = vars(module)
        rows = []
        for name in names:
            _root_contract_require_v21(name in namespace, 'hop3_contract_native_symbol_absent')
            value = namespace[name]
            if (module_name, name) == ('hedgehog.kernel.abi_v01', '_datetime'):
                _root_contract_require_v21(value is datetime and value is _root_datetime_module_v21.datetime,
                    'hop3_contract_datetime_alias')
            if name == '_Mapping':
                _root_contract_require_v21(value is _root_collections_v21.Mapping,
                    'hop3_contract_mapping_alias')
            rows.append([name, descriptor.describe(value)])
            if type(value) is type and value.__module__.startswith('hedgehog.'):
                native_classes[value.__module__ + '.' + value.__qualname__] = value
        namespace_rows.append(dict(module=module_name, symbols=rows))
    native_class_rows = [descriptor.class_contract(cls) for _, cls in sorted(native_classes.items())]
    stdlib_functions = (_root_json_v21.dumps, _root_dataclasses_v21.fields, _root_dataclasses_v21.is_dataclass, _root_check_methods_v21)
    stdlib_classes = {cls.__module__ + '.' + cls.__qualname__: cls for cls in (*_root_collections_v21.Mapping.__mro__, type(_root_collections_v21.Mapping), _root_json_v21.JSONEncoder) if cls is not object}
    stdlib_class_rows = [descriptor.class_contract(cls) for _, cls in sorted(stdlib_classes.items())]
    primitive_bindings = []
    for owner, names in ((_root_json_v21, ('dumps', 'JSONEncoder')), (_root_json_v21.encoder, ('JSONEncoder', 'c_make_encoder', 'encode_basestring', 'encode_basestring_ascii', 'c_encode_basestring', 'c_encode_basestring_ascii', 'INFINITY')), (_root_dataclasses_v21, ('fields', 'is_dataclass', '_FIELDS', '_FIELD')), (_root_math_v21, ('isfinite',)), (hashlib, ('sha256',)), (_root_abc_module_v21, ('_abc_instancecheck', '_abc_subclasscheck')), (_root_abc_v21, ('_get_dump',))):
        primitive_bindings.append(dict(module=owner.__name__, symbols=[[name, descriptor.describe(vars(owner)[name])] for name in names]))
    for fn in stdlib_functions:
        descriptor.describe(fn)
    functions = []
    exported = set()
    excluded = {('dataclasses', 'dataclass'): 'MODULE_DECLARATION_ONLY_NOT_CALLED_BY_ROOT_RECONSTRUCTION', ('json.encoder', '_make_iterencode'): 'UNREACHABLE_PYTHON_FALLBACK_FOR_FIXED_C_ONE_SHOT_ENCODER'}
    while True:
        pending = [(token, fn) for token, fn in descriptor.generated_functions.items() if token not in exported]
        if not pending:
            break
        _root_contract_require_v21(len(exported) + len(pending) <= 4096, 'hop3_contract_function_bound')
        for token, fn in sorted(pending):
            exported.add(token)
            reason = excluded.get((fn.__module__, fn.__name__))
            functions.append(dict(function_key=token, function=descriptor.describe(fn), resolution_scope=reason or 'RESOLUTION_SLOTS_OBSERVED', globals_module_name=fn.__globals__.get('__name__'), resolution=[] if reason else descriptor.function_resolution(fn)))
    _root_contract_require_v21(exported == set(descriptor.generated_functions), 'hop3_contract_unexported_callable')
    return dict(native_namespaces=namespace_rows, native_classes=native_class_rows, stdlib_classes=stdlib_class_rows, primitive_bindings=primitive_bindings, functions=functions)

class _HistoricalRootSnapshotV21:
    """Finite source-reviewed predicate closure, never a sys.modules-wide seal.

    The native symbol table is generated from the seven admitted pure modules.
    JSON uses its fixed C encoder path; regular-expression values in ABI are
    immutable compiled patterns, not the mutable re compilation cache.
    """

    def __init__(self):
        self.bindings, self.functions, self.classes, self.field_rows = ([], [], [], [])
        self.allowed_classes = set()
        self.constants = []
        self._functions_seen, self._classes_seen = (set(), set())
        for module_name, names in _HISTORICAL_ROOT_PREDICATES_V21:
            module = _sys.modules.get(module_name)
            if type(module) is not _root_types_v21.ModuleType:
                raise _RootReuseUnsupportedV21()
            namespace = vars(module)
            self.bindings.append((_sys.modules, module_name, True, module))
            for name in names:
                if name not in namespace:
                    raise _RootReuseUnsupportedV21()
                value = namespace[name]
                self.bindings.append((namespace, name, True, value))
                self._value(value)
        self._stdlib()
        for function, *_ in tuple(self.functions):
            namespace, builtins = (function.__globals__, function.__builtins__)
            if type(namespace) is not dict or type(builtins) is not dict:
                raise _RootReuseUnsupportedV21()
            for name in _root_code_names_v21(function.__code__):
                self.bindings.append((namespace, name, name in namespace, namespace.get(name)))
                self.bindings.append((builtins, name, name in builtins, builtins.get(name)))
        self.constant_graph = _HistoricalRootEdgesV21(self.constants, self.allowed_classes).rows
        self._functions_seen.clear()
        self._classes_seen.clear()

    def _function(self, function):
        if type(function) is not _root_types_v21.FunctionType:
            raise _RootReuseUnsupportedV21()
        if id(function) in self._functions_seen:
            return
        self._functions_seen.add(id(function))
        closure = function.__closure__
        cells = () if closure is None else tuple((cell.cell_contents for cell in closure))
        self.functions.append((function, function.__code__, function.__defaults__, function.__kwdefaults__, closure, cells))
        if function.__defaults__ is not None:
            self.constants.append(function.__defaults__)
        if function.__kwdefaults__ is not None:
            self.constants.append(function.__kwdefaults__)
        for value in cells:
            if type(value) is _root_types_v21.FunctionType:
                self._function(value)
            if type(value) in (tuple, list, dict, set, frozenset):
                self.constants.append(value)

    def _class(self, cls):
        if id(cls) in self._classes_seen:
            return
        self._classes_seen.add(id(cls))
        namespace = type.__getattribute__(cls, '__dict__')
        self.classes.append((cls, type.__getattribute__(cls, '__mro__'), tuple(namespace), tuple(namespace.values())))
        if type.__getattribute__(cls, '__module__').startswith('hedgehog.') and is_dataclass(cls):
            if not cls.__dataclass_params__.frozen or cls.__getattribute__ is not object.__getattribute__:
                raise _RootReuseUnsupportedV21()
            self.allowed_classes.add(cls)
            annotations = namespace.get('__annotations__')
            if annotations is not None:
                if type(annotations) is not dict:
                    raise _RootReuseUnsupportedV21()
                self.field_rows.append(('mapping', annotations, tuple(annotations), tuple(annotations.values())))
            field_map = namespace.get('__dataclass_fields__')
            if type(field_map) is not dict:
                raise _RootReuseUnsupportedV21()
            self.field_rows.append(('mapping', field_map, tuple(field_map), tuple(field_map.values())))
            for field in fields(cls):
                names = ('name', 'type', 'default', 'default_factory', 'init', 'repr', 'hash', 'compare', 'metadata', 'kw_only', '_field_type')
                values = tuple((object.__getattribute__(field, name) for name in names))
                self.field_rows.append(('attributes', field, names, values))
                self.constants.append(field.metadata)
            params = cls.__dataclass_params__
            names = tuple((name for name, descriptor in vars(type(params)).items() if type(descriptor) is _root_types_v21.MemberDescriptorType))
            self.field_rows.append(('attributes', params, names, tuple((object.__getattribute__(params, name) for name in names))))
        for value in namespace.values():
            if type(value) is _root_types_v21.FunctionType:
                self._function(value)
            elif type(value) in (staticmethod, classmethod):
                wrapped = value.__func__
                if type(wrapped) is _root_types_v21.FunctionType:
                    self._function(wrapped)
                elif wrapped is _root_generic_alias_v21 and wrapped is _root_types_v21.GenericAlias:
                    # Mapping's public __class_getitem__ wraps this immutable
                    # builtin class. Its exact class/slot is sealed; it is not
                    # invoked or treated as a Python function by this proof.
                    self.bindings.append((vars(_root_types_v21), 'GenericAlias', True, wrapped))
                else:
                    raise _RootReuseUnsupportedV21()

    def _value(self, value):
        cls = type(value)
        if cls is _root_types_v21.FunctionType:
            self._function(value)
        elif cls is type or value is _root_collections_v21.Mapping:
            if value.__module__.startswith('hedgehog.'):
                self._class(value)
            elif value is not datetime and value is not _root_collections_v21.Mapping:
                raise _RootReuseUnsupportedV21()
        elif cls in (tuple, list, dict, set, frozenset, _root_types_v21.MappingProxyType):
            self.constants.append(value)
        elif value is None or cls in (str, int, bool, float, bytes, _root_types_v21.ModuleType, _root_types_v21.BuiltinFunctionType) or cls is _root_re_v21.Pattern:
            return
        else:
            raise _RootReuseUnsupportedV21()

    def _stdlib(self):
        encoder = _root_json_v21.encoder
        if encoder.c_make_encoder is None or encoder.c_encode_basestring is None:
            raise _RootReuseUnsupportedV21()
        for owner, names in ((_root_json_v21, ('dumps', 'JSONEncoder')), (encoder, ('JSONEncoder', 'c_make_encoder', 'encode_basestring', 'encode_basestring_ascii', 'c_encode_basestring', 'c_encode_basestring_ascii', 'INFINITY')), (_root_dataclasses_v21, ('fields', 'is_dataclass', '_FIELDS', '_FIELD')), (_root_math_v21, ('isfinite',)), (hashlib, ('sha256',)), (_root_abc_module_v21, ('_abc_instancecheck', '_abc_subclasscheck')), (_root_abc_v21, ('_get_dump',)), (_root_collections_module_v21, ('_check_methods',))):
            namespace = vars(owner)
            for name in names:
                if name not in namespace:
                    raise _RootReuseUnsupportedV21()
                value = namespace[name]
                self.bindings.append((namespace, name, True, value))
                if type(value) is _root_types_v21.FunctionType:
                    self._function(value)
        self._class(encoder.JSONEncoder)
        mapping = _root_collections_v21.Mapping
        for cls in (*mapping.__mro__, type(mapping)):
            if cls is not object:
                self._class(cls)
        self.mapping = mapping
        self.mapping_registry = _root_mapping_state_v21(mapping)

    def freeze(self):
        return (tuple(self.bindings), tuple(self.functions), tuple(self.classes), tuple(self.field_rows), self.constant_graph, self.mapping, self.mapping_registry, tuple(self.allowed_classes))

def _root_predicates_unchanged_v21(snapshot):
    if type(snapshot) is not tuple or len(snapshot) != 8:
        return False
    bindings, functions, classes, field_rows, constant_graph, mapping, mapping_registry, allowed_classes = snapshot
    try:
        for namespace, name, present, value in bindings:
            if (name in namespace) is not present or (present and namespace[name] is not value):
                return False
        for fn, code, defaults, kwdefaults, closure, cells in functions:
            if fn.__code__ is not code or fn.__defaults__ is not defaults or fn.__kwdefaults__ is not kwdefaults or (fn.__closure__ is not closure):
                return False
            if closure is not None and (not _same_root_edges_v21(tuple((cell.cell_contents for cell in closure)), cells)):
                return False
        for cls, mro, keys, edges in classes:
            namespace = type.__getattribute__(cls, '__dict__')
            if type.__getattribute__(cls, '__mro__') is not mro or not _same_root_edges_v21(tuple(namespace), keys) or (not _same_root_edges_v21(tuple(namespace.values()), edges)):
                return False
        for kind, value, keys, edges in field_rows:
            if kind == 'mapping':
                if not _same_root_edges_v21(tuple(value), keys) or not _same_root_edges_v21(tuple(value.values()), edges):
                    return False
            elif not _same_root_edges_v21(tuple((object.__getattribute__(value, name) for name in keys)), edges):
                return False
        return _root_edges_unchanged_v21(constant_graph) and _root_mapping_same_v21(_root_mapping_state_v21(mapping), mapping_registry)
    except (AttributeError, TypeError, ValueError):
        return False


def _root_mapping_state_v21(mapping):
    """Finite MRO registry/cache state; ordinary cache changes force a cold call."""
    rows = []
    for cls in (*mapping.__mro__, type(mapping)):
        if '_abc_impl' not in vars(cls):
            continue
        registry, positive, negative, version = _root_abc_v21._get_dump(cls)
        groups = []
        for group in (registry, positive, negative):
            values = tuple(reference() for reference in group)
            if any(type(value) not in (type, _root_abc_module_v21.ABCMeta) for value in values):
                raise _RootReuseUnsupportedV21()
            groups.append(tuple(sorted(values, key=id)))
        if type(version) is not int:
            raise _RootReuseUnsupportedV21()
        rows.append((cls, *groups, version))
    return tuple(rows)


def _root_mapping_same_v21(current, previous):
    return (type(current) is tuple and type(previous) is tuple and len(current) == len(previous)
        and all(now[0] is old[0] and now[4] == old[4]
            and all(_same_root_edges_v21(now[index], old[index]) for index in (1, 2, 3))
            for now, old in zip(current, previous)))


def _root_clocks_v21():
    return _wall_ns(), _process_ns(), _thread_ns()


def _root_charge_v21(stats, label, before):
    for name, start, end in zip(('wall_ns', 'process_cpu_ns', 'thread_cpu_ns'), before, _root_clocks_v21()):
        stats[label + '_' + name] += end - start


def _root_fixed_bindings_v21(functions, classes, extra_bindings):
    """Own source-loaded guard code and its finite resolution slots.

    No predicate is accepted by this import-time snapshot: original predicate
    admission additionally requires the independently observed original basis.
    The sole mutable closure state belongs to the dispatcher, not these guards.
    """
    rows, slots, class_rows = [], [], []
    for fn in functions:
        if type(fn) is not _root_types_v21.FunctionType or fn.__closure__ is not None:
            raise _RootReuseUnsupportedV21()
        defaults, keywords = fn.__defaults__, fn.__kwdefaults__
        if defaults is not None and (type(defaults) is not tuple or any(
                value is not None and type(value) not in (str, int, bool) for value in defaults)):
            raise _RootReuseUnsupportedV21()
        if keywords is not None and (type(keywords) is not dict or any(type(name) is not str
                or value is not None and type(value) not in (str, int, bool) for name, value in keywords.items())):
            raise _RootReuseUnsupportedV21()
        rows.append((fn, fn.__code__, defaults, keywords,
            () if keywords is None else tuple(keywords), () if keywords is None else tuple(keywords.values())))
        for name in _root_code_names_v21(fn.__code__):
            for namespace in (fn.__globals__, fn.__builtins__):
                slots.append((namespace, name, name in namespace, namespace.get(name)))
    for cls in classes:
        class_rows.append((cls, type.__getattribute__(cls, '__mro__'), tuple(vars(cls)), tuple(vars(cls).values())))
    for namespace, name in extra_bindings:
        slots.append((namespace, name, name in namespace, namespace.get(name)))
    return tuple(rows), tuple(slots), tuple(class_rows)


def _root_fixed_unchanged_v21(snapshot):
    rows, slots, classes = snapshot
    for fn, code, defaults, kwdefaults, keyword_names, keyword_values in rows:
        if fn.__code__ is not code or fn.__defaults__ is not defaults or fn.__kwdefaults__ is not kwdefaults \
                or fn.__closure__ is not None:
            return False
        if kwdefaults is not None and (not _same_root_edges_v21(tuple(kwdefaults), keyword_names)
                or not _same_root_edges_v21(tuple(kwdefaults.values()), keyword_values)):
            return False
    for namespace, name, present, value in slots:
        if (name in namespace) is not present or (present and namespace[name] is not value):
            return False
    for cls, mro, keys, values in classes:
        namespace = type.__getattribute__(cls, '__dict__')
        if type.__getattribute__(cls, '__mro__') is not mro or not _same_root_edges_v21(tuple(namespace), keys) \
                or not _same_root_edges_v21(tuple(namespace.values()), values):
            return False
    return True




def _root_contract_digest_v21(value):
    """Exact typed primitive encoding, independent of JSON encoder callbacks."""
    if type(hashlib.sha256) is not _root_types_v21.BuiltinFunctionType \
            or hashlib.sha256.__module__ != '_hashlib' or hashlib.sha256.__name__ != 'openssl_sha256':
        raise _RootReuseUnsupportedV21()
    digest = hashlib.sha256()
    count = 0
    active = set()
    def write(item):
        nonlocal count
        count += 1
        if count > 1048576:
            raise _RootReuseUnsupportedV21()
        cls = type(item)
        if item is None:
            digest.update(b'N'); return
        if cls is bool:
            digest.update(b'T' if item else b'F'); return
        if cls is int:
            digest.update(b'I' + str(item).encode('ascii') + b';'); return
        if cls is str:
            raw = item.encode('utf-8')
            digest.update(b'S' + str(len(raw)).encode('ascii') + b':' + raw); return
        if cls not in (dict, list):
            raise _RootReuseUnsupportedV21()
        identity = id(item)
        if identity in active:
            raise _RootReuseUnsupportedV21()
        active.add(identity)
        try:
            digest.update((b'D' if cls is dict else b'L') + str(len(item)).encode('ascii') + b':')
            if cls is dict:
                if any(type(key) is not str for key in item):
                    raise _RootReuseUnsupportedV21()
                for key in sorted(item):
                    write(key); write(item[key])
            else:
                for child in item:
                    write(child)
        finally:
            active.remove(identity)
    write(value)
    return digest.hexdigest()


def _root_drop_scope_v21(scope):
    """New private cleanup never replaces the caller's first semantic error."""
    try:
        private = _HISTORICAL_ROOT_DISPATCH_V21
        if private is not _HISTORICAL_ROOT_DISPATCH_ANCHOR_V21 \
                or not all(fn.__code__ is code for fn, code in _HISTORICAL_ROOT_DISPATCH_CODES_V21):
            raise _RootReuseUnsupportedV21()
        private[1](scope)
        return True
    except BaseException:
        # A disabled or malformed scope can never admit reuse; current authority
        # predicates remain unchanged. Diagnostics are only exact numeric data.
        try:
            if type(scope) is _HistoricalBaselineScopeV20:
                namespace = vars(type(scope))
                descriptor = namespace.get('__dict__')
                if type(descriptor) is _root_types_v21.GetSetDescriptorType \
                        and descriptor.__objclass__ is type(scope):
                    data = object.__getattribute__(scope, '__dict__')
                    if type(data) is dict:
                        data['enabled'] = False
                        stats = data.get('stats')
                        if type(stats) is dict and type(stats.get('root_cleanup_failures')) is int:
                            stats['root_cleanup_failures'] += 1
        except BaseException:
            pass
        return False



_ROOT_STAT_KEYS_V21 = frozenset(('genuine_baseline_traversals', 'guard_checks', 'guard_hits', 'guard_wall_ns', 'guard_cpu_ns', 'guard_process_cpu_ns', 'snapshot_wall_ns', 'snapshot_cpu_ns', 'snapshot_process_cpu_ns', 'fresh_fallbacks', 'unsupported_graphs', 'invalidations', 'root_genuine_reconstructions', 'root_hits', 'root_guard_checks', 'root_invalidations', 'root_fallbacks', 'root_cleanup_failures', 'root_key_wall_ns', 'root_key_process_cpu_ns', 'root_key_thread_cpu_ns', 'root_guard_wall_ns', 'root_guard_process_cpu_ns', 'root_guard_thread_cpu_ns', 'root_snapshot_wall_ns', 'root_snapshot_process_cpu_ns', 'root_snapshot_thread_cpu_ns'))

def _root_no_instrumentation_v21():
    # This admitted CPython runtime has six public monitoring tool slots. Any
    # allocated tool can install local events even when global events are zero.
    return (_sys.getprofile() is None and _sys.gettrace() is None
        and all(_sys.monitoring.get_tool(index) is None for index in range(6)))


def _root_scope_data_v21(scope, expected_class, class_slots):
    if type(scope) is not expected_class or expected_class.__mro__ != (expected_class, object):
        return None
    namespace = vars(expected_class)
    for name, present, value in class_slots:
        if (name in namespace) is not present or (present and namespace[name] is not value):
            return None
    data = object.__getattribute__(scope, '__dict__')
    if type(data) is not dict or set(data) != {'thread', 'enabled', 'busy', 'entries', 'stats', 'pid'}:
        return None
    if type(data['thread']) is not int or type(data['pid']) is not int \
            or type(data['enabled']) is not bool or type(data['busy']) is not bool \
            or type(data['entries']) is not list or type(data['stats']) is not dict:
        return None
    if set(data['stats']) != _ROOT_STAT_KEYS_V21 or any(type(name) is not str or type(value) is not int or value < 0
            for name, value in data['stats'].items()):
        return None
    return data


def _make_historical_root_dispatch_v21():
    """One privately owned entry; no lookup permission or restored Host state.

    Python memory tampering outside the reviewed callback/dependency mutation
    model is not a security boundary. Exact code, fixed closure bindings and
    immutable proof rows prevent an exposed Scope attribute becoming evidence.
    """
    state = None
    expected_entry = None
    busy = False
    carrier_digest_v23 = None
    owner_pid = _root_getpid_v21()
    # The Scope's material method remains outside the skipped pure predicate;
    # the accepted measurement delegate around it is therefore not whitelisted.
    own_functions = (_historical_root_key_v21, _same_root_edges_v21,
        _root_edges_unchanged_v21, _root_predicates_unchanged_v21,
        _root_mapping_state_v21, _root_mapping_same_v21,
        _root_clocks_v21, _root_charge_v21, _root_contract_require_v21,
        _root_normalized_code_v21, _root_code_sha256_v21, _root_code_names_v21,
        _root_observed_contract_v21, _root_fixed_bindings_v21, _root_fixed_unchanged_v21,
        _root_scope_data_v21, _root_contract_digest_v21, _make_historical_root_dispatch_v21,
        _root_no_instrumentation_v21,
        _root_dataclasses_v21.fields, _root_dataclasses_v21.is_dataclass, _root_json_v21.dumps,
        _root_json_v21.JSONEncoder.__init__, _root_json_v21.JSONEncoder.default,
        _root_json_v21.JSONEncoder.encode, _root_json_v21.JSONEncoder.iterencode)
    own_classes = (_HistoricalRootEdgesV21, _HistoricalRootSnapshotV21, _RootContractDescriptorV21)
    methods = tuple(value for cls in own_classes for value in vars(cls).values()
        if type(value) is _root_types_v21.FunctionType)
    extra = tuple((vars(module), name) for module, names in (
        (_root_types_v21, ('FunctionType', 'CodeType', 'ModuleType', 'MappingProxyType',
            'MemberDescriptorType', 'GetSetDescriptorType', 'MethodDescriptorType',
            'WrapperDescriptorType', 'ClassMethodDescriptorType', 'BuiltinFunctionType', 'GenericAlias')),
        (_root_marshal_v21, ('dumps',)), (_root_math_v21, ('isfinite', 'isinf')),
        (hashlib, ('sha256',)), (_root_json_v21, ('dumps',)),
        (_root_dataclasses_v21, ('fields', 'is_dataclass', 'Field', '_FIELDS', '_FIELD')),
        (_root_abc_v21, ('_get_dump',)),
        (_root_abc_module_v21, ('ABCMeta', '_abc_instancecheck', '_abc_subclasscheck')),
        (_root_re_v21, ('Pattern',)), (_root_datetime_module_v21, ('datetime',)),
        (_root_json_v21, ('encoder', 'JSONEncoder')),
        (_root_json_native_v21, ('make_encoder', 'encode_basestring', 'encode_basestring_ascii')),
        (_root_json_v21.encoder, ('JSONEncoder', 'c_make_encoder', 'encode_basestring',
            'encode_basestring_ascii', 'c_encode_basestring', 'c_encode_basestring_ascii', 'INFINITY')),
        (_root_collections_v21, ('Mapping',)), (_root_collections_module_v21, ('_check_methods',)),
        (_sys, ('modules', 'getprofile', 'gettrace', 'monitoring')),
        (_sys.monitoring, ('get_tool',)))
        for name in names)
    reflection_classes = (*own_classes, _RootReuseUnsupportedV21, _root_json_v21.JSONEncoder,
        _root_json_native_v21.make_encoder, datetime, _root_generic_alias_v21,
        *_root_collections_v21.Mapping.__mro__, type(_root_collections_v21.Mapping))
    own_contract = _root_fixed_bindings_v21((*own_functions, *methods), reflection_classes, extra)
    cleanup_binding = (_root_drop_scope_v21, _root_drop_scope_v21.__code__,
        _root_drop_scope_v21.__defaults__, _root_drop_scope_v21.__kwdefaults__)
    scope_variable = _HISTORICAL_BASELINE_SCOPE_V20
    scope_class = _HistoricalBaselineScopeV20
    scope_class_slots = tuple((name, name in vars(scope_class), vars(scope_class).get(name))
        for name in ('__dict__', '__getattribute__', '__setattr__', '__class__',
            'thread', 'enabled', 'busy', 'entries', 'stats', 'pid'))
    absent_basis = type(_ROOT_EXPECTED_ORIGINAL_CONTRACT_V21) is not str or len(_ROOT_EXPECTED_ORIGINAL_CONTRACT_V21) != 64
    initial_basis = _ROOT_EXPECTED_ORIGINAL_CONTRACT_V21
    # The basis is exact primitive metadata. Its immutable copy is private and
    # compared before a new proof; changing the public binding cannot adopt it.
    basis_key = initial_basis

    def clear(scope):
        nonlocal state, expected_entry, carrier_digest_v23
        if state is None or type(state) is not tuple or len(state) != 4 or state[0] is scope:
            state = None
            expected_entry = None
            carrier_digest_v23 = None

    def get(scope):
        # Only identity is returned to dispatch; no Scope field supplies proof.
        if type(state) is not tuple or len(state) != 4 or state[0] is not scope \
                or state[1] != scope.pid or state[2] != scope.thread or state[3] is not expected_entry:
            return None
        return expected_entry

    def dispatch(scope, carrier, baseline, material, kwargs, _checked_carrier_result_v23=None):
        nonlocal state, expected_entry, busy, carrier_digest_v23
        projection_v23 = _checked_carrier_result_v23 is not None
        def genuine():
            stats['root_genuine_reconstructions'] += 1
            return _root_review(material, **kwargs)
        # Own function mutation is checked at the call site and again through
        # these fixed closure identities before any reusable row is consumed.
        if not own_ok():
            clear(scope)
            return None if projection_v23 else _root_review(material, **kwargs)
        data = _root_scope_data_v21(scope, scope_class, scope_class_slots)
        if data is None:
            clear(scope)
            return None if projection_v23 else _root_review(material, **kwargs)
        stats = data['stats']
        if not data['enabled'] or data['thread'] != _get_ident() \
                or data['pid'] != _root_getpid_v21() or owner_pid != _root_getpid_v21() \
                or scope_variable.get() is not scope or busy:
            clear(scope)
            if projection_v23:
                return None
            stats['root_fallbacks'] += 1
            return genuine()
        busy = True
        try:
            started = _root_clocks_v21()
            try:
                kernel = kwargs['kernel']
                key = _historical_root_key_v21((material,
                    {name: value for name, value in kwargs.items() if name != 'kernel'}))
            except (_RootReuseUnsupportedV21, RecursionError):
                clear(scope)
                if projection_v23:
                    return None
                stats['root_fallbacks'] += 1
                return genuine()
            finally:
                _root_charge_v21(stats, 'root_key', started)
            entry = get(scope)
            if entry is not None:
                started = _root_clocks_v21()
                stats['root_guard_checks'] += 1
                try:
                    reusable = (type(entry) is tuple and len(entry) == 7
                        and entry[0] is carrier and entry[1] is baseline and entry[2] is kernel
                        and entry[3] == key and _root_predicates_unchanged_v21(entry[4])
                        and _root_edges_unchanged_v21(entry[5]) and own_ok()
                        and scope_variable.get() is scope and get(scope) is entry
                        and _root_scope_data_v21(scope, scope_class, scope_class_slots) is data
                        and data['stats'] is stats)
                finally:
                    _root_charge_v21(stats, 'root_guard', started)
                if reusable:
                    if projection_v23:
                        # V23 is an explicit private derived-material operation.
                        # Its Root pair comes from the genuine preceding dispatch;
                        # it never receives a digest or permission from a caller.
                        if type(_checked_carrier_result_v23) is not tuple \
                                or len(_checked_carrier_result_v23) != 2 \
                                or _checked_carrier_result_v23[0] is not entry[6][0] \
                                or _checked_carrier_result_v23[1] is not entry[6][1]:
                            clear(scope)
                            return None
                        if carrier_digest_v23 is not None:
                            return carrier_digest_v23[1]
                        # Keep this full original expression after both caller
                        # equalities. No speculative/cold serializer runs earlier.
                        computed = _digest(dict(material=material,
                            root_input=entry[6][0], root_result=entry[6][1]))
                        try:
                            after_key = _historical_root_key_v21((material,
                                {name: value for name, value in kwargs.items() if name != 'kernel'}))
                            intact = (type(computed) is str and len(computed) == 64
                                and after_key == key and _root_predicates_unchanged_v21(entry[4])
                                and _root_edges_unchanged_v21(entry[5]) and own_ok()
                                and scope_variable.get() is scope and get(scope) is entry
                                and _root_scope_data_v21(scope, scope_class, scope_class_slots) is data
                                and data['stats'] is stats)
                        except (_RootReuseUnsupportedV21, AttributeError, TypeError, RecursionError):
                            intact = False
                        if intact:
                            carrier_digest_v23 = (entry, computed)
                        else:
                            clear(scope)
                        # A failed cache commit must not invoke the original
                        # serializer a second time or erase its actual result.
                        return computed
                    stats['root_hits'] += 1
                    return entry[6]
                stats['root_invalidations'] += 1
                clear(scope)
            if projection_v23:
                return None
            started = _root_clocks_v21()
            try:
                if absent_basis or _ROOT_EXPECTED_ORIGINAL_CONTRACT_V21 is not initial_basis \
                        or initial_basis != basis_key:
                    raise _RootReuseUnsupportedV21()
                observed = _root_observed_contract_v21()
                if _root_contract_digest_v21(observed) != basis_key or not own_ok():
                    raise _RootReuseUnsupportedV21()
                snapshot = _HistoricalRootSnapshotV21().freeze()
                before = _HistoricalRootEdgesV21((kernel,), snapshot[7]).rows
            except (_RootReuseUnsupportedV21, RecursionError):
                stats['root_fallbacks'] += 1
                return genuine()
            finally:
                _root_charge_v21(stats, 'root_snapshot', started)
            result = genuine()
            started = _root_clocks_v21()
            try:
                after_key = _historical_root_key_v21((material,
                    {name: value for name, value in kwargs.items() if name != 'kernel'}))
                if after_key != key or not _root_predicates_unchanged_v21(snapshot) \
                        or not _root_edges_unchanged_v21(before) or not own_ok() \
                        or scope_variable.get() is not scope or data['pid'] != _root_getpid_v21() \
                        or data['thread'] != _get_ident() \
                        or _root_scope_data_v21(scope, scope_class, scope_class_slots) is not data \
                        or data['stats'] is not stats:
                    stats['root_invalidations'] += 1
                    clear(scope)
                else:
                    graph = _HistoricalRootEdgesV21((kernel, result), snapshot[7]).rows
                    # Constructors above have exact primitive/class gates and no
                    # callback boundary. No immediate duplicate full guard pass.
                    entry = (carrier, baseline, kernel, key, snapshot, graph, result)
                    carrier_digest_v23 = None
                    expected_entry = entry
                    state = (scope, data['pid'], data['thread'], entry)
            except (_RootReuseUnsupportedV21, RecursionError):
                clear(scope)
                stats['root_fallbacks'] += 1
            finally:
                _root_charge_v21(stats, 'root_snapshot', started)
            return result
        except BaseException:
            clear(scope)
            raise
        finally:
            busy = False

    # Capture fixed closure-cell bindings after all functions exist. Mutable
    # state/busy cells have a small explicit shape, never an entry-supplied method.
    functions = (dispatch, clear, get)
    fixed_cells = []
    for fn in functions:
        for name, cell in zip(fn.__code__.co_freevars, fn.__closure__ or ()):
            if name not in ('state', 'expected_entry', 'busy', 'carrier_digest_v23', 'own_ok'):
                fixed_cells.append((cell, cell.cell_contents))
    function_rows = tuple((fn, fn.__code__, fn.__defaults__, fn.__kwdefaults__, fn.__closure__)
        for fn in functions)
    def own_ok():
        # Check guard functions before calling any guard helper. No callback,
        # equality overload or serializing hook occurs in these identity rows.
        for fn, code, defaults, kwdefaults, keyword_names, keyword_values in own_contract[0]:
            if fn.__code__ is not code or fn.__defaults__ is not defaults or fn.__kwdefaults__ is not kwdefaults or fn.__closure__ is not None:
                return False
            if kwdefaults is not None and (not _same_root_edges_v21(tuple(kwdefaults), keyword_names)
                    or not _same_root_edges_v21(tuple(kwdefaults.values()), keyword_values)):
                return False
        for namespace, name, present, value in own_contract[1]:
            if (name in namespace) is not present or (present and namespace[name] is not value):
                return False
        for cls, mro, keys, values in own_contract[2]:
            namespace = type.__getattribute__(cls, '__dict__')
            if type.__getattribute__(cls, '__mro__') is not mro or not _same_root_edges_v21(tuple(namespace), keys) or not _same_root_edges_v21(tuple(namespace.values()), values):
                return False
        for fn, code, defaults, kwdefaults, closure in function_rows:
            if fn.__code__ is not code or fn.__defaults__ is not defaults \
                    or fn.__kwdefaults__ is not kwdefaults or fn.__closure__ is not closure:
                return False
        if any(cell.cell_contents is not value for cell, value in fixed_cells):
            return False
        if _root_drop_scope_v21 is not cleanup_binding[0] or _root_drop_scope_v21.__code__ is not cleanup_binding[1] \
                or _root_drop_scope_v21.__defaults__ is not cleanup_binding[2] \
                or _root_drop_scope_v21.__kwdefaults__ is not cleanup_binding[3]:
            return False
        if not _root_no_instrumentation_v21():
            return False
        if type(busy) is not bool or type(owner_pid) is not int:
            return False
        if state is not None and (type(state) is not tuple or len(state) != 4
                or state[3] is not expected_entry or type(expected_entry) is not tuple):
            return False
        if carrier_digest_v23 is not None and (type(carrier_digest_v23) is not tuple
                or len(carrier_digest_v23) != 2 or carrier_digest_v23[0] is not expected_entry
                or type(carrier_digest_v23[1]) is not str or len(carrier_digest_v23[1]) != 64):
            return False
        return True
    function_rows = (*function_rows, (own_ok, own_ok.__code__, own_ok.__defaults__,
        own_ok.__kwdefaults__, own_ok.__closure__))
    for fn in functions:
        for name, cell in zip(fn.__code__.co_freevars, fn.__closure__ or ()):
            if name == 'own_ok':
                fixed_cells.append((cell, own_ok))
    fixed_cells = tuple(fixed_cells)
    return dispatch, clear, own_ok


class _HistoricalBaselineScopeV20:
    def __init__(self, enabled):
        self.thread, self.enabled, self.busy = _get_ident(), enabled, False
        self.pid = _root_getpid_v21()
        self.entries = []
        self.stats = {name: 0 for name in ('genuine_baseline_traversals', 'guard_checks', 'guard_hits',
            'guard_wall_ns', 'guard_cpu_ns', 'guard_process_cpu_ns', 'snapshot_wall_ns', 'snapshot_cpu_ns',
            'snapshot_process_cpu_ns', 'fresh_fallbacks', 'unsupported_graphs', 'invalidations')}
        self.stats.update({name: 0 for name in ('root_genuine_reconstructions', 'root_hits',
            'root_guard_checks', 'root_invalidations', 'root_fallbacks', 'root_cleanup_failures',
            'root_key_wall_ns', 'root_key_process_cpu_ns', 'root_key_thread_cpu_ns',
            'root_guard_wall_ns', 'root_guard_process_cpu_ns', 'root_guard_thread_cpu_ns',
            'root_snapshot_wall_ns', 'root_snapshot_process_cpu_ns', 'root_snapshot_thread_cpu_ns')})

    def _guard(self, graph):
        wall, cpu, process = _wall_ns(), _thread_ns(), _process_ns()
        try:
            self.stats['guard_checks'] += 1
            return graph.unchanged()
        finally:
            self.stats['guard_wall_ns'] += _wall_ns() - wall
            self.stats['guard_cpu_ns'] += _thread_ns() - cpu
            self.stats['guard_process_cpu_ns'] += _process_ns() - process

    def material(self, baseline):
        if not self.enabled or self.thread != _get_ident() or self.busy:
            self.entries.clear()
            self.stats['fresh_fallbacks'] += 1
            self.stats['genuine_baseline_traversals'] += 1
            return _baseline_material_owned_historical_v02(baseline)
        self.busy = True
        try:
            for retained, graph, material in self.entries:
                if retained is baseline:
                    if self._guard(graph):
                        self.stats['guard_hits'] += 1
                        return material
                    self.stats['invalidations'] += 1
            self.entries = [(retained, graph, material) for retained, graph, material in self.entries
                if retained is not baseline]
            wall, cpu, process = _wall_ns(), _thread_ns(), _process_ns()
            try:
                graph = _HistoricalBaselineEdgesV20(baseline)
            finally:
                self.stats['snapshot_wall_ns'] += _wall_ns() - wall
                self.stats['snapshot_cpu_ns'] += _thread_ns() - cpu
                self.stats['snapshot_process_cpu_ns'] += _process_ns() - process
            self.stats['genuine_baseline_traversals'] += 1
            material = _baseline_material_owned_historical_v02(baseline)
            if self._guard(graph):
                # A scope may retain at most one baseline; another identity starts cold.
                self.entries[:] = [(baseline, graph, material)]
            else:
                self.stats['unsupported_graphs'] += 1
                self.stats['fresh_fallbacks'] += 1
            return material
        except BaseException:
            self.entries.clear()
            raise
        finally:
            self.busy = False


def _historical_baseline_scope_active_v20():
    scope = _HISTORICAL_BASELINE_SCOPE_V20.get()
    return scope is not None and scope.enabled and not scope.busy and scope.thread == _get_ident()


@_contextmanager
def _historical_baseline_validation_scope_v20(*, enabled=True):
    """Private synchronous structural reuse only; disabled scopes force genuine calls."""
    previous = _HISTORICAL_BASELINE_SCOPE_V20.get()
    if previous is not None and previous.thread == _get_ident() and not previous.busy \
            and (previous.enabled is False or enabled is True):
        try:
            yield previous
        except BaseException:
            try:
                previous.entries.clear()
            except BaseException:
                pass
            try:
                _root_drop_scope_v21(previous)
            except BaseException:
                pass
            raise
        return
    scope = _HistoricalBaselineScopeV20(enabled)
    token = _HISTORICAL_BASELINE_SCOPE_V20.set(scope)
    primary = None
    try:
        yield scope
    except BaseException as error:
        primary = error
        raise
    finally:
        cleanup_error = None
        try:
            scope.entries.clear()
        except BaseException as error:
            cleanup_error = error
        try:
            cleared = _root_drop_scope_v21(scope)
        except BaseException as error:
            cleared = False
            if cleanup_error is None:
                cleanup_error = error
        try:
            ended_data = object.__getattribute__(scope, '__dict__')
            if type(ended_data) is dict:
                ended_data['enabled'] = False
        except BaseException as error:
            if cleanup_error is None:
                cleanup_error = error
        try:
            _HISTORICAL_BASELINE_SCOPE_V20.reset(token)
        except BaseException as error:
            if cleanup_error is None:
                cleanup_error = error
        if primary is None:
            if cleanup_error is not None:
                raise cleanup_error
            if not cleared:
                raise ValueError('informational_historical_root_cleanup_incomplete')


@_contextmanager
def _historical_baseline_validation_failure_guard_v20():
    try:
        yield
    except BaseException:
        scope = _HISTORICAL_BASELINE_SCOPE_V20.get()
        if scope is not None:
            try:
                scope.entries.clear()
            except BaseException:
                pass
            try:
                _root_drop_scope_v21(scope)
            except BaseException:
                pass
        raise


def _baseline_material_for_pure_scope_v20(baseline):
    scope = _HISTORICAL_BASELINE_SCOPE_V20.get()
    if scope is None:
        return _baseline_material_owned_historical_v02(baseline)
    return scope.material(baseline)


def validate_informational_source_v01(value, *, baseline_bundle):
    """Dispatch only the new exact-purpose contract; legacy inputs keep v01."""
    if (type(value) is InformationalSourceCarrierV01
            and type(value.review_profile) is InformationalReviewProfileV01
            and value.review_profile.purpose == OWNED_HISTORICAL_ACQUISITION_PURPOSE_V02):
        return validate_informational_source_v02(value, baseline_bundle=baseline_bundle)
    return _validate_informational_source_legacy_v01(value, baseline_bundle=baseline_bundle)


def build_informational_source_v01(*, baseline_bundle, dependency_candidate, source_artifacts,
    origin_host, origin_invocation, origin_result, valid_from, valid_to, review_profile):
    """Keep the legacy builder separate from the owned-profile entry."""
    _require(not (type(review_profile) is InformationalReviewProfileV01
        and review_profile.purpose == OWNED_HISTORICAL_ACQUISITION_PURPOSE_V02),
        'informational_source_profile_builder_mismatch')
    return _build_informational_source_legacy_v01(baseline_bundle=baseline_bundle,
        dependency_candidate=dependency_candidate, source_artifacts=source_artifacts,
        origin_host=origin_host, origin_invocation=origin_invocation, origin_result=origin_result,
        valid_from=valid_from, valid_to=valid_to, review_profile=review_profile)


def validate_informational_source_v02(value, *, baseline_bundle):
    with _historical_baseline_validation_failure_guard_v20():
        return _validate_informational_source_with_baseline_v20(value, baseline_bundle=baseline_bundle,
            baseline_material=_baseline_material_owned_historical_v02)


def _validate_informational_source_in_pure_scope_v20(value, *, baseline_bundle):
    # The Host selects this private entry only after exact profile and scope checks.
    with _historical_baseline_validation_failure_guard_v20():
        return _validate_informational_source_with_baseline_v20(value, baseline_bundle=baseline_bundle,
            baseline_material=_baseline_material_for_pure_scope_v20,
            _historical_root_scope=_HISTORICAL_BASELINE_SCOPE_V20.get())


def _validate_informational_source_with_baseline_v20(value, *, baseline_bundle, baseline_material,
        _historical_root_scope=None):
    with _diagnostic_span_v01('INFO_CARRIER',value):
        _require(type(value) is InformationalSourceCarrierV01 and value.version == 'v01'
            and value.authority_kind == 'INFORMATIONAL' and value.effect_access == 'NONE'
            and value.permission_ref is None and type(value.effect_budget) is int and value.effect_budget == 0,
            'informational_source_type_or_effect')
        _require(_canonical_owned_profile_v02(value.review_profile)
            and value.review_profile.domain_id == value.domain_id, 'informational_source_review_profile')
        source, snapshot, baseline_sha = baseline_material(baseline_bundle)
        _require((value.task_id, value.transaction_id, value.owning_root_id, value.domain_id) ==
            (source.router_input.request_id, source.router_input.transaction_id, source.router_input.owning_root_id,
                snapshot.domain_id) and value.baseline_report_id == baseline_bundle.runtime_report.report_id
            and value.baseline_sha256 == baseline_sha and value.root_kernel == source.root_kernel
            and value.bsep_sha256 == _digest(source.g2c_source_context.bsep_packet)
            and value.policy_identity == snapshot.policy_snapshot_id, 'informational_source_baseline_binding')
        _require(all(type(clock) is int for clock in (value.issued_at, value.valid_from, value.valid_to))
            and value.valid_from <= value.issued_at < value.valid_to
            and snapshot.evaluation_time_epoch_seconds <= value.issued_at
            and value.valid_to <= snapshot.evaluation_time_epoch_seconds + snapshot.ttl_seconds,
            'informational_source_time')
        envelope = abi.kernel_artifact_to_plain_dict_v01(source.route_eligibility_artifact)['time_envelope']
        _require(datetime.fromisoformat(envelope['valid_from'].replace('Z', '+00:00')).timestamp() <= value.valid_from
            and value.valid_to <= datetime.fromisoformat(envelope['valid_to'].replace('Z', '+00:00')).timestamp(),
            'informational_source_route_expiry')
        _require(dependency.validate_dependency_set_candidate_v01(value.dependency_candidate) == (True, ())
            and 1 <= len(value.source_artifacts) <= 4 and type(value.source_artifacts) is tuple,
            'informational_source_dependencies')
        records = value.dependency_candidate.dependency_records
        artifacts = {artifact.artifact_id: artifact for artifact in value.source_artifacts}
        _require(len(artifacts) == len(value.source_artifacts) == len(records), 'informational_source_dependency_inventory')
        origins = {item.dependency_id: item for item in value.origin_observations}
        _require(type(value.origin_observations) is tuple and len(origins) == len(value.origin_observations)
            and set(origins) == set(artifacts), 'informational_source_origin_observation_inventory')
        for record in records:
            artifact = artifacts.get(record.dependency_id)
            _require(artifact is not None and not abi.validate_kernel_artifact_v01(artifact)
                and (artifact.owner_root_id, artifact.transaction_id) == (value.owning_root_id, value.transaction_id)
                and record.evidence_ref == artifact.artifact_id
                and record.content_sha256 == _digest(abi.kernel_artifact_to_plain_dict_v01(artifact)['payload'])
                and record.expected_accepting_local_root_id == value.owning_root_id
                and record.source_provenance_refs == (artifact.artifact_id,), 'informational_source_dependency_binding')
            validate_informational_artifact_time_v01(artifact, evaluation_time=value.issued_at,
                valid_from=value.valid_from, valid_to=value.valid_to)
            observation = origins[record.dependency_id]
            _require(dependency.validate_action_dependency_current_observation_v01(observation) == (True, ())
                and (observation.evidence_ref, observation.observed_content_sha256, observation.time_envelope_id,
                    observation.freshness_policy_id, observation.source_provenance_refs) ==
                    (record.evidence_ref, record.content_sha256, record.time_envelope_id,
                        record.freshness_policy_id, record.source_provenance_refs)
                and observation.valid_from_utc <= value.issued_at < observation.valid_to_utc
                and observation.observed_at_utc <= value.issued_at and value.valid_to <= observation.valid_to_utc,
                'informational_source_origin_observation')
        material = _material(value)
        root_arguments = dict(task_id=value.task_id, transaction_id=value.transaction_id,
            owning_root_id=value.owning_root_id, evidence_refs=(value.origin_result_id, value.baseline_report_id,
                *(artifact.artifact_id for artifact in value.source_artifacts)), topology_ref=baseline_bundle.topology.topology_id,
            policy_id=value.policy_identity, time_ref=source.route_eligibility_artifact.artifact_id,
            kernel=value.root_kernel, review_subject=value.review_profile.review_subject)
        # The trusted caller verifies the dispatch code before invoking its own
        # finite dependency guard. Replaced guard code cannot attest to itself.
        private = _HISTORICAL_ROOT_DISPATCH_V21
        if _historical_root_scope is not None and private is _HISTORICAL_ROOT_DISPATCH_ANCHOR_V21 \
                and all(fn.__code__ is code for fn, code in _HISTORICAL_ROOT_DISPATCH_CODES_V21) \
                and private[2]():
            root_input, root_result = private[0](_historical_root_scope,
                value, baseline_bundle, material, root_arguments)
        else:
            root_input, root_result = _root_review(material, **root_arguments)
        _require(value.root_input == root_input and value.root_result == root_result
            and value.carrier_id == 'informational_source:' + (
                projected_v23 if (projected_v23 := (
                    checked_private_v23[0](_historical_root_scope, value, baseline_bundle,
                        material, root_arguments, (root_input, root_result))
                    if _historical_root_scope is not None
                        and (checked_private_v23 := _HISTORICAL_ROOT_DISPATCH_V21)
                            is _HISTORICAL_ROOT_DISPATCH_ANCHOR_V21
                        and all(fn.__code__ is code for fn, code in _HISTORICAL_ROOT_DISPATCH_CODES_V21)
                        and checked_private_v23[2]()
                    else None)) is not None
                else _digest(dict(material=material, root_input=root_input, root_result=root_result))),
            'informational_source_root_binding')
        return True

def build_informational_source_v02(*, baseline_bundle, dependency_candidate, source_artifacts,
    origin_host, origin_invocation, origin_result, valid_from, valid_to, review_profile):
    _require(_canonical_owned_profile_v02(review_profile), 'informational_source_review_profile')
    source, snapshot, baseline_sha = _baseline_material_owned_historical_v02(baseline_bundle)
    value = InformationalSourceCarrierV01('', 'v01', 'INFORMATIONAL', source.router_input.request_id,
        source.router_input.transaction_id, source.router_input.owning_root_id, snapshot.domain_id, review_profile,
        _digest(source.g2c_source_context.bsep_packet), baseline_bundle.runtime_report.report_id, baseline_sha,
        snapshot.policy_snapshot_id, dependency_candidate, source_artifacts, origin_host.current_sources.observations,
        origin_invocation.invocation_id,
        origin_result.result_id, origin_result.output[0].value, origin_host.current_sources.evaluation_time,
        valid_from, valid_to, source.root_kernel, None, None)
    material = _material(value)
    root_input, root_result = _root_review(material, task_id=value.task_id, transaction_id=value.transaction_id,
        owning_root_id=value.owning_root_id, evidence_refs=(value.origin_result_id, value.baseline_report_id,
            *(artifact.artifact_id for artifact in value.source_artifacts)), topology_ref=baseline_bundle.topology.topology_id,
        policy_id=value.policy_identity, time_ref=source.route_eligibility_artifact.artifact_id, kernel=value.root_kernel,
        review_subject=value.review_profile.review_subject)
    value = replace(value, carrier_id='informational_source:' + _digest(dict(material=material,
        root_input=root_input, root_result=root_result)), root_input=root_input, root_result=root_result)
    validate_informational_origin_v01(value, baseline_bundle=baseline_bundle, host=origin_host,
        invocation=origin_invocation, result=origin_result)
    return value


# Construct the private store once from this exact source-loaded implementation.
# The original predicate basis is independently observed; None means full fallback.
_HISTORICAL_ROOT_DISPATCH_V21 = _make_historical_root_dispatch_v21()
_HISTORICAL_ROOT_DISPATCH_ANCHOR_V21 = _HISTORICAL_ROOT_DISPATCH_V21
_HISTORICAL_ROOT_DISPATCH_CODES_V21 = tuple((fn, fn.__code__) for fn in _HISTORICAL_ROOT_DISPATCH_V21)


def _build_retained_informational_expected_root_v22(carrier, *, baseline_bundle, snapshot,
        _retained_context, _root_dispatch):
    """Retained-only counterpart; every original snapshot predicate stays live.

    The admitted Host route supplies its private dispatcher after genuine
    membership/enrollment checks. The public and fresh builders remain full.
    """
    _require(carrier.valid_from <= snapshot.evaluation_time < carrier.valid_to
        and carrier.issued_at <= snapshot.evaluation_time, 'informational_source_current_time')
    records = {record.dependency_id: record for record in carrier.dependency_candidate.dependency_records}
    observations = {observation.dependency_id: observation for observation in snapshot.observations}
    origins = {observation.dependency_id: observation for observation in carrier.origin_observations}
    _require(len(observations) == len(snapshot.observations) and set(records) == set(observations),
        'informational_source_current_inventory')
    for key, observation in observations.items():
        record = records[key]
        _require(dependency.validate_action_dependency_current_observation_v01(observation) == (True, ())
            and (observation.evidence_ref, observation.freshness_policy_id,
                observation.source_provenance_refs, observation.valid_from_utc, observation.valid_to_utc,
                observation.observation_context_id) ==
                (record.evidence_ref, record.freshness_policy_id, record.source_provenance_refs,
                    origins[key].valid_from_utc, origins[key].valid_to_utc,origins[key].observation_context_id)
            and observation.valid_from_utc <= snapshot.evaluation_time < observation.valid_to_utc
            and observation.observed_at_utc <= snapshot.evaluation_time, 'informational_source_current_observation')
    # The public observation validator above authenticates the current content-
    # bound ID. Original identity/history remain committed by the carrier.
    commitment_bindings = tuple(dict(dependency_id=key,
        original_content_sha256=records[key].content_sha256,
        original_time_envelope_id=records[key].time_envelope_id,
        original_observation_id=origins[key].observation_id,
        original_observation_context_id=origins[key].observation_context_id,
        current_content_sha256=observations[key].observed_content_sha256,
        current_time_envelope_id=observations[key].time_envelope_id,
        current_observation_id=observations[key].observation_id,
        current_observation_context_id=observations[key].observation_context_id,
        evidence_ref=records[key].evidence_ref,
        freshness_policy_id=records[key].freshness_policy_id,
        source_provenance_refs=records[key].source_provenance_refs,
        valid_from_utc=origins[key].valid_from_utc,valid_to_utc=origins[key].valid_to_utc)
        for key in sorted(records))
    material = dict(carrier_id=carrier.carrier_id, source_revision=snapshot.source_revision,
        task_id=carrier.task_id,transaction_id=carrier.transaction_id,owning_root_id=carrier.owning_root_id,
        commitment_binding_profile='informational_original_current_commitment_v02',
        original_current_commitments=commitment_bindings,
        review_profile=_plain(carrier.review_profile),
        evaluation_time=snapshot.evaluation_time, evaluation_time_source=snapshot.evaluation_time_source,
        evaluation_context_id=snapshot.evaluation_context_id, observations=_plain(snapshot.observations),
        logical_time_bridge=_plain(snapshot.logical_time_bridge))
    root_arguments = dict(task_id=carrier.task_id, transaction_id=carrier.transaction_id,
        owning_root_id=carrier.owning_root_id, evidence_refs=(carrier.carrier_id,
            *(observation.observation_id for observation in snapshot.observations)),
        topology_ref=baseline_bundle.topology.topology_id, policy_id=carrier.policy_identity,
        time_ref=baseline_bundle.source_context.route_eligibility_artifact.artifact_id, kernel=carrier.root_kernel,
        review_subject=carrier.review_profile.review_subject)
    if type(_root_dispatch) is tuple and len(_root_dispatch) == 2 \
            and type(_root_dispatch[0]) is _root_types_v21.FunctionType \
            and _root_dispatch[0].__code__ is _root_dispatch[1]:
        root_input, root_result = _root_dispatch[0](_retained_context, material, root_arguments)
    else:
        root_input, root_result = _root_review(material, **root_arguments)
    return InformationalCurrentRootReviewV01(carrier.carrier_id, snapshot.source_revision, snapshot.evaluation_time,
        snapshot.evaluation_time_source, snapshot.evaluation_context_id,
        tuple(observation.observation_id for observation in snapshot.observations), carrier.root_kernel, root_input, root_result)

