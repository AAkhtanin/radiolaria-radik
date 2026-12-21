"""One-Root current-state owner for admitted, offline action execution.

Trusted setup installs immutable packet inputs and a catalogue. Public dispatch
accepts IDs and a revision, never a caller-selected historical registry.
"""
from hedgehog.kernel.diagnostic_telemetry_v01 import diagnostic_span_v01 as _diagnostic_span_v01
from threading import RLock
from dataclasses import dataclass, replace, field
import hashlib
import inspect
from pathlib import Path
import sys
import types
from hedgehog import action_commit_packet_v02 as action
from hedgehog.kernel import effect_firewall_v01 as firewall
from hedgehog.kernel import transition_registry_v01 as transitions
from contextlib import contextmanager as _contextmanager
from contextvars import ContextVar as _ContextVar
from dataclasses import fields as _fields, is_dataclass as _is_dataclass
from threading import get_ident as _get_ident


@dataclass(frozen=True)
class TrustedWorkSourceSnapshotV01:
    observations: tuple
    logical_time_bridge: object
    evaluation_time: int
    evaluation_time_source: str
    evaluation_context_id: str
    source_revision: int


@dataclass(frozen=True)
class ActionSourceCaptureV01:
    owning_root_id: str
    packet_id: str
    transaction_id: str
    registry: object
    root_bound_packet: object
    observations: tuple
    logical_time_bridge: object
    evaluation_time: int
    evaluation_time_source: str
    evaluation_context_id: str
    source_revision: int
    host_revision: int
    capture_ordinal: int
    _origin: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class InformationalSourceEnrollmentV01:
    carrier: object
    baseline_bundle: object
    origin_invocation: object
    origin_result: object
    origin_snapshot: object
    enrollment_ordinal: int
    _origin: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class InformationalSourceCaptureV01:
    owning_root_id: str
    transaction_id: str
    carrier: object
    baseline_bundle: object
    origin_enrollment: InformationalSourceEnrollmentV01
    observations: tuple
    logical_time_bridge: object
    evaluation_time: int
    evaluation_time_source: str
    evaluation_context_id: str
    source_revision: int
    host_revision: int
    capture_ordinal: int
    current_root_review: object
    _origin: object = field(repr=False, compare=False)


@dataclass(frozen=True)
class ObservedWorkAttemptV01:
    task_id: str
    work_instance_id: str
    admission_id: str
    inputs: tuple
    invocation: object
    result: object
    disposition: str
    reason: str | None


@dataclass(frozen=True)
class WorkTaskPolicyV01:
    task_id: str
    owning_root_id: str
    host_instance_ref: str
    initial_revision_id: str
    intent_ref: str
    source_ref: str
    definition_ids: tuple[str, ...]
    review_definition_ids: tuple[str, ...]
    resource_refs: tuple[str, ...]
    max_items: int
    max_compute_units: int
    max_children: int
    max_model_calls: int
    max_revisions: int


@dataclass(frozen=True)
class WorkTaskUsageV01:
    compute_units: int
    children: int
    model_calls: int
    revisions: int
    reserved_children: int


@dataclass(frozen=True)
class WorkTaskSnapshotV01:
    policy: WorkTaskPolicyV01
    current_revision_id: str
    accepted_revision_ids: tuple[str, ...]
    terminal_history_refs: tuple[str, ...]
    usage: WorkTaskUsageV01
    outcome: str
    reason: str | None
    host_revision: int


def observe_local_capability_code_v01(public_callable):
    if not (inspect.isfunction(public_callable) and public_callable.__qualname__ == public_callable.__name__
        and not public_callable.__name__.startswith('_')):
        raise ValueError('capability_public_callable')
    module = sys.modules.get(public_callable.__module__)
    if module is None or vars(module).get(public_callable.__name__) is not public_callable:
        raise ValueError('capability_loaded_callable_origin')
    path = inspect.getsourcefile(public_callable)
    if path is None or Path(path).resolve() != Path(module.__file__).resolve():
        raise ValueError('capability_source_origin')
    source = Path(path).read_bytes()
    text = source.decode('utf-8')
    if text.encode('utf-8') != source:
        raise ValueError('capability_source_utf8')
    # Observe trusted, already loaded code; compiling never executes this source.
    compiled = compile(source, path, 'exec', dont_inherit=True, optimize=sys.flags.optimize)
    matches = tuple(c for c in compiled.co_consts if type(c) is types.CodeType
        and c.co_name == public_callable.__name__)
    if len(matches) != 1 or matches[0] != public_callable.__code__:
        raise ValueError('capability_loaded_source_code_mismatch')
    return firewall.CapabilityCodeSnapshotV01(public_callable.__module__ + '.' + public_callable.__name__,
        text, hashlib.sha256(source).hexdigest())


def admit_local_capability_v01(*, definition, input_validator, output_validator,
    executor, catalogue_revision, host_instance_ref):
    sources = tuple(observe_local_capability_code_v01(c) for c in (input_validator, output_validator, executor))
    return firewall._admit_observed_capability_v01(definition=definition, input_validator=input_validator,
        output_validator=output_validator, executor=executor, catalogue_revision=catalogue_revision,
        host_instance_ref=host_instance_ref, sources=sources)


def _validate_sources(snapshot):
    if type(snapshot) is not TrustedWorkSourceSnapshotV01 or type(snapshot.source_revision) is not int or snapshot.source_revision < 0:
        raise ValueError('host_source_snapshot_invalid')
    if type(snapshot.observations) is not tuple or any(not action.validate_action_dependency_current_observation_v01(v)[0]
        for v in snapshot.observations):
        raise ValueError('host_observations_invalid')
    if not action.validate_logical_time_bridge_v01(snapshot.logical_time_bridge)[0]:
        raise ValueError('host_time_bridge_invalid')
    if type(snapshot.evaluation_time) is not int or not action.validate_signed_int64_v01(snapshot.evaluation_time)[0] or any(
        not action.validate_identity_text_v01(v)[0] for v in (snapshot.evaluation_time_source, snapshot.evaluation_context_id)):
        raise ValueError('host_trusted_time_invalid')


class RootWorkExecutionHostV01:
    __slots__ = ('_root_id', '_registry', '_catalogue', '_bindings', '_observations',
        '_bridge', '_revision', '_lock', '_active', '_events', '_source', '_source_snapshot', '_inflight', '_completed_work', '_work_attempts',
        '_task_policies', '_tasks', '_task_dispatch', '_catalogue_history', '_pure_permissions',
        '_pure_usage', '_pure_proposals', '_pure_attempts', '_pure_pending', '_pure_packages',
        '_pure_resolutions', '_pure_guest_runs', '_pure_guest_evidence', '_source_captures', '_capture_origin', '_informational_enrollments', '_informational_captures')

    def __init__(self, *, owning_root_id, registry, catalogue, packet_bindings,
        current_dependency_observations, logical_time_bridge, trusted_source, task_policies=(), pure_need_permissions=()):
        valid, reasons = action.validate_action_commit_packet_registry_v02(registry)
        if not valid:
            raise ValueError(reasons[0])
        if type(owning_root_id) is not str or any(e.root_bound_genesis.canonical_projection.owning_local_root_id
            != owning_root_id for e in registry.action_packet_lifecycle_entries):
            raise ValueError('host_foreign_root')
        if type(catalogue) is not tuple or type(packet_bindings) is not tuple:
            raise ValueError('host_setup_shape')
        for admitted in catalogue:
            errors = firewall.validate_admitted_capability_v01(admitted)
            if errors:
                raise ValueError(errors[0])
        if len({a.admission_id for a in catalogue}) != len(catalogue):
            raise ValueError('host_duplicate_admission')
        self._root_id = owning_root_id
        self._registry = registry
        self._catalogue = {a.admission_id: a for a in catalogue}
        self._bindings = {}
        for packet_id, corridor, step, admitted_id, inputs in packet_bindings:
            if packet_id in self._bindings:
                raise ValueError('host_duplicate_packet_binding')
            entry = next(e for e in registry.action_packet_lifecycle_entries if e.root_bound_genesis.packet_identity.packet_id == packet_id)
            canonical = entry.root_bound_genesis.canonical_projection
            if type(canonical) is action.NativeActionCommitPacketV01:
                admitted = self._catalogue[admitted_id]
                if firewall.snapshot_admitted_capability_v01(admitted) != canonical.execution_source:
                    raise ValueError('host_packet_admission_mismatch')
                errors = firewall.validate_capability_business_binding_v01(admitted.definition, inputs, canonical)
                if errors:
                    raise ValueError(errors[0])
            elif admitted_id is not None or inputs is not None:
                raise ValueError('host_legacy_typed_binding')
            self._bindings[packet_id] = (corridor, step, admitted_id, inputs)
        if type(current_dependency_observations) is not tuple or any(
            not action.validate_action_dependency_current_observation_v01(v)[0] for v in current_dependency_observations):
            raise ValueError('host_observations_invalid')
        if not action.validate_logical_time_bridge_v01(logical_time_bridge)[0]:
            raise ValueError('host_time_bridge_invalid')
        self._observations = current_dependency_observations
        self._bridge = logical_time_bridge
        self._revision = 0
        self._lock = RLock()
        self._active = False
        self._events = []
        self._inflight = {}
        self._completed_work = []
        self._work_attempts = []
        self._task_policies = {}
        self._tasks = {}
        self._task_dispatch = None
        self._catalogue_history = (catalogue,)
        self._pure_permissions = {}
        self._pure_usage = {}
        self._pure_proposals = []
        self._pure_attempts = []
        self._pure_pending = []
        self._pure_packages = {}
        self._pure_resolutions = ()
        self._pure_guest_runs = []
        self._pure_guest_evidence = []
        self._source_captures = []
        self._capture_origin = object()
        self._informational_enrollments = []
        self._informational_captures = []
        if type(task_policies) is not tuple:
            raise ValueError('host_task_policy_tuple')
        if task_policies:
            from hedgehog.kernel import work_composition_v01 as work
            for policy in task_policies:
                work.validate_installed_work_task_policy_v01(policy, owning_root_id=owning_root_id, catalogue=catalogue)
                if policy.task_id in self._task_policies:
                    raise ValueError('host_duplicate_task_policy')
                self._task_policies[policy.task_id] = policy
        if type(pure_need_permissions) is not tuple:
            raise ValueError('pure_permission_tuple')
        if pure_need_permissions:
            from hedgehog import capability_admission_v01 as pure
            for permission in pure_need_permissions:
                pure.validate_pure_need_permission_v01(permission)
                policy = self._task_policies.get(permission.task_id)
                if policy is None or permission.task_id in self._pure_permissions or (
                    permission.owning_root_id, permission.initial_revision_id, permission.source_ref) != (
                    self._root_id, policy.initial_revision_id, policy.source_ref):
                    raise ValueError('pure_permission_original_policy')
                self._pure_permissions[permission.task_id] = permission
                self._pure_usage[permission.task_id] = pure.PureResourceUsageV01()
        self._source = trusted_source
        snapshot = trusted_source.read_current_v01()
        _validate_sources(snapshot)
        if (snapshot.observations, snapshot.logical_time_bridge) != (self._observations, self._bridge):
            raise ValueError('host_initial_source_binding')
        self._source_snapshot = snapshot
        for admitted in catalogue:
            self._refresh_admission(admitted, initial=True)
        for admitted in catalogue:
            admitted._origin.owner = self

    @property
    def revision(self):
        return self._revision

    @property
    def state_revision(self):
        return self._revision

    @property
    def registry(self):
        return self._registry

    @property
    def events(self):
        return tuple(self._events)

    @property
    def current_sources(self):
        return self._source_snapshot

    @property
    def owning_root_id(self):
        return self._root_id

    @property
    def admitted_catalogue(self):
        return tuple(self._catalogue.values())

    @property
    def catalogue_membership_history(self):
        return self._catalogue_history

    @property
    def pure_need_resolutions(self):
        return self._pure_resolutions

    @property
    def pure_guest_evidence(self):
        return tuple(self._pure_guest_evidence)

    @property
    def pure_admission_attempts(self):
        return tuple(self._pure_attempts)

    @property
    def pure_generation_proposals(self):
        return tuple(self._pure_proposals)

    @property
    def completed_work(self):
        """Actual invocations/results retained at completion, not submitted history."""
        return tuple(self._completed_work)

    @property
    def work_attempts(self):
        """Immutable observations recorded by this host at its actual boundary."""
        return tuple(self._work_attempts)

    @property
    def unresolved_starts(self):
        return tuple(sorted(self._inflight.items()))

    def _refresh_admission(self, admitted, initial=False):
        errors = firewall.validate_admitted_capability_v01(admitted)
        if errors:
            raise ValueError(errors[0])
        if admitted._origin.owner is not (None if initial else self):
            raise ValueError('host_foreign_catalogue_origin')
        observed = tuple(sorted((observe_local_capability_code_v01(c) for c in
            (admitted.input_validator, admitted.output_validator, admitted.executor)), key=lambda s: s.public_symbol))
        if observed != admitted.observed_code_identities:
            raise ValueError('capability_current_code_changed')

    def _refresh_sources(self, evaluation_time, evaluation_time_source, evaluation_context_id):
        current = self._source.read_current_v01()
        _validate_sources(current)
        old = self._source_snapshot
        if current.source_revision < old.source_revision or current.evaluation_time < old.evaluation_time:
            raise ValueError('host_trusted_source_regression')
        if current.source_revision == old.source_revision and current != old:
            raise ValueError('host_source_revision_not_advanced')
        if current != old:
            self._source_snapshot = current
            self._observations, self._bridge = current.observations, current.logical_time_bridge
            self._revision += 1
        if (evaluation_time, evaluation_time_source, evaluation_context_id) != (
            current.evaluation_time, current.evaluation_time_source, current.evaluation_context_id):
            raise ValueError('host_task_time_not_current')

    def _record_started(self, invocation):
        entry = next(e for e in self._registry.action_packet_lifecycle_entries
            if e.root_bound_genesis.packet_identity.packet_id == invocation.packet_id)
        c = entry.root_bound_genesis.canonical_projection
        key = c.idempotency_identity.idempotency_key
        if not self._active or key in self._inflight or invocation.candidate_id != c.authorization_candidate.root_packet_authorization_candidate_id:
            raise ValueError('host_start_context_invalid')
        self._inflight[key] = invocation
        self._events.append(('EXECUTOR_STARTED', self._revision, invocation.packet_id, invocation.invocation_id))

    def _packet_observations(self, canonical):
        # A validates an exact packet-local source set, not the host's whole catalogue.
        ids = {r.dependency_id for r in canonical.dependency_candidate.dependency_records}
        return tuple(v for v in self._observations if v.dependency_id in ids)

    def _enter(self, expected_revision):
        if self._active:
            raise ValueError('host_reentry_forbidden')
        if type(expected_revision) is not int or expected_revision != self._revision:
            raise ValueError('host_stale_revision')
        self._active = True

    def dispatch(self, *, packet_id, task_id, expected_revision, evaluation_time,
        evaluation_time_source, evaluation_context_id, work_instance_id=None):
        with self._lock:
            if self._task_policies and (self._task_dispatch is None or self._task_dispatch[:2] != (task_id, work_instance_id)):
                raise ValueError('work_task_dispatch_context_required')
            self._enter(expected_revision)
            admitted = None
            invocation = result = None
            inputs = ()
            recorded = False
            instance = 'work:' + task_id if work_instance_id is None else work_instance_id
            started_before = set(self._inflight)
            try:
                self._refresh_sources(evaluation_time, evaluation_time_source, evaluation_context_id)
                if self._task_policies and task_id not in self._task_policies:
                    raise ValueError('host_task_not_configured')
                corridor, step, admitted_id, inputs = self._bindings[packet_id]
                entry = next(e for e in self._registry.action_packet_lifecycle_entries
                    if e.root_bound_genesis.packet_identity.packet_id == packet_id)
                canonical = entry.root_bound_genesis.canonical_projection
                key = canonical.idempotency_identity.idempotency_key
                if key in self._inflight:
                    raise ValueError('host_common_key_inflight_closed')
                kwargs = dict(packet_id=packet_id, corridor=corridor, corridor_step=step,
                    current_dependency_observations=self._packet_observations(canonical), logical_time_bridge=self._bridge,
                    eligibility_evaluation_time=evaluation_time, eligibility_evaluation_time_source=evaluation_time_source,
                    eligibility_evaluation_context_id=evaluation_context_id,
                    action_packet_transition_registry_profile=transitions.build_action_packet_transition_registry_profile_v01())
                inspection = action.inspect_action_packet_present_eligibility_v01(self._registry, packet_id=packet_id,
                    corridor=corridor, corridor_step=step, current_dependency_observations=kwargs['current_dependency_observations'],
                    logical_time_bridge=self._bridge, evaluation_time=evaluation_time,
                    evaluation_time_source=evaluation_time_source, evaluation_context_id=evaluation_context_id,
                    action_packet_transition_registry_profile=kwargs['action_packet_transition_registry_profile'])
                if not inspection.present_executable:
                    raise ValueError('host_current_action_not_executable')
                if task_id in self._task_policies:
                    from hedgehog.kernel import work_composition_v01 as work
                    work._charge_task_dispatch_v01(self, task_id, instance, admitted_id, inputs)
                if admitted_id is not None:
                    admitted = self._catalogue[admitted_id]
                    self._refresh_admission(admitted)
                    invocation = firewall.build_bound_capability_invocation_v01(admitted_capability=admitted,
                        task_id=task_id, work_instance_id='work:' + task_id if work_instance_id is None else work_instance_id, owning_root_id=self._root_id,
                        candidate_id=canonical.authorization_candidate.root_packet_authorization_candidate_id,
                        packet_id=packet_id, execution_attempt_id=entry.transition_events[-1].execution_attempt_id,
                        inputs=inputs, resource_refs=admitted.definition.resource_refs, canonical_projection=canonical)
                    kwargs.update(admitted_capability=admitted, invocation=invocation)
                    admitted._origin.start_observer = self._record_started
                self._events.append(('DISPATCH_REQUESTED', self._revision, packet_id, task_id))
                proposed = action.execute_action_packet_mock_fulfillment_v01(self._registry, **kwargs)
                valid, reasons = action.validate_action_commit_packet_registry_v02(proposed)
                if not valid:
                    raise ValueError('host_outcome_registry_invalid:' + repr(reasons))
                self._registry = proposed
                self._revision += 1
                if admitted is not None:
                    receipt = proposed.action_packet_fulfillment_attempt_contexts[-1].receipt
                    if receipt is not None:
                        from hedgehog.kernel import abi_v01 as abi
                        payload = abi.kernel_artifact_to_plain_dict_v01(receipt)['payload']
                        evidence = firewall.native_execution_evidence_from_plain_data_v01(payload['execution_evidence'])
                        self._completed_work.append((evidence.invocation, evidence.result))
                        result = evidence.result
                attempt = proposed.action_packet_fulfillment_attempt_contexts[-1].attempt_evidence
                if admitted is not None:
                    disposition = ('COMPLETED' if result is not None and result.outcome == 'SUCCEEDED'
                        else 'UNCERTAIN_CLOSED' if attempt.outcome_class in ('CONSUMED', 'UNCERTAIN')
                        else 'FAILED_NON_CONSUMING')
                    self._work_attempts.append(ObservedWorkAttemptV01(task_id, instance, admitted.admission_id,
                        inputs, invocation, result, disposition, None if disposition == 'COMPLETED' else attempt.reason_code))
                    recorded = True
                if attempt.outcome_class in ('CONSUMED', 'UNCERTAIN'):
                    self._inflight.pop(key, None)
                self._events.append(('DISPATCH_OUTCOME', self._revision, packet_id, attempt.outcome_class,
                    attempt.reason_code, attempt.adapter_call_count))
                return proposed
            except BaseException as exc:
                if admitted is not None and not recorded:
                    unresolved = set(self._inflight) != started_before
                    self._work_attempts.append(ObservedWorkAttemptV01(task_id, instance, admitted.admission_id,
                        inputs, invocation, result, 'UNCERTAIN_CLOSED' if unresolved else 'FAILED_NON_CONSUMING',
                        str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
                if set(self._inflight) != started_before:
                    self._revision += 1
                    self._events.append(('STARTED_OUTCOME_UNRESOLVED', self._revision, packet_id, type(exc).__name__))
                raise
            finally:
                if admitted is not None and admitted._origin.owner is self:
                    admitted._origin.start_observer = None
                self._active = False

    def observe_receipt(self, *, packet_id, attempt_evidence_id, expected_revision,
        evaluation_time, evaluation_time_source):
        with self._lock:
            self._enter(expected_revision)
            try:
                self._registry = action.observe_action_packet_effect_receipt_v01(self._registry, packet_id=packet_id,
                    attempt_evidence_id=attempt_evidence_id, receipt_evaluation_time=evaluation_time,
                    receipt_evaluation_time_source=evaluation_time_source,
                    action_packet_transition_registry_profile=transitions.build_action_packet_transition_registry_profile_v01())
                self._revision += 1
                return self._registry
            finally:
                self._active = False

    def replay(self, *, packet_id):
        with self._lock:
            return action.replay_action_packet_lifecycle_history_v01(self._registry, packet_id=packet_id)

    def apply_revocation(self, *, packet_id, expected_revision, revocation_candidate,
        revocation_root_projection, accepted_revocation_binding, invalidation_evidence, transition_event):
        with self._lock:
            self._enter(expected_revision)
            try:
                self._registry = action.record_action_packet_revocation_v01(self._registry, packet_id=packet_id,
                    revocation_candidate=revocation_candidate, revocation_root_projection=revocation_root_projection,
                    accepted_revocation_binding=accepted_revocation_binding, invalidation_evidence=invalidation_evidence,
                    transition_event=transition_event,
                    action_packet_transition_registry_profile=transitions.build_action_packet_transition_registry_profile_v01())
                self._revision += 1
                self._events.append(('ROOT_REVOCATION', self._revision, packet_id,
                    revocation_root_projection.root_decision_result.decision_id))
                return self._registry
            finally:
                self._active = False


def build_root_work_execution_host_v01(*, owning_root_id, registry, catalogue, packet_bindings,
    current_dependency_observations, logical_time_bridge, trusted_source, task_policies=(), pure_need_permissions=()):
    return RootWorkExecutionHostV01(owning_root_id=owning_root_id, registry=registry, catalogue=catalogue,
        packet_bindings=packet_bindings, current_dependency_observations=current_dependency_observations,
        logical_time_bridge=logical_time_bridge, trusted_source=trusted_source, task_policies=task_policies,
        pure_need_permissions=pure_need_permissions)


def dispatch_current_action_v01(host, *, packet_id, task_id, expected_revision, evaluation_time,
    evaluation_time_source, evaluation_context_id, work_instance_id=None):
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        evidence = host.dispatch(packet_id=packet_id, task_id=task_id, expected_revision=expected_revision,
            evaluation_time=evaluation_time, evaluation_time_source=evaluation_time_source,
            evaluation_context_id=evaluation_context_id, work_instance_id=work_instance_id)
        return evidence, host.state_revision


def accept_current_revocation_v01(host, *, packet_id, expected_revision, revocation_candidate,
    revocation_root_projection, accepted_revocation_binding, invalidation_evidence, transition_event):
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        evidence = host.apply_revocation(packet_id=packet_id, expected_revision=expected_revision,
            revocation_candidate=revocation_candidate, revocation_root_projection=revocation_root_projection,
            accepted_revocation_binding=accepted_revocation_binding, invalidation_evidence=invalidation_evidence,
            transition_event=transition_event)
        return evidence, host.state_revision


def inspect_current_action_v01(host, *, packet_id, expected_revision, evaluation_time,
    evaluation_time_source, evaluation_context_id):
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        host._enter(expected_revision)
        try:
            host._refresh_sources(evaluation_time, evaluation_time_source, evaluation_context_id)
            corridor, step, admitted_id, _ = host._bindings[packet_id]
            entry = next(e for e in host._registry.action_packet_lifecycle_entries
                if e.root_bound_genesis.packet_identity.packet_id == packet_id)
            if entry.root_bound_genesis.canonical_projection.idempotency_identity.idempotency_key in host._inflight:
                raise ValueError('host_common_key_inflight_closed')
            if admitted_id is not None:
                host._refresh_admission(host._catalogue[admitted_id])
            return action.inspect_action_packet_present_eligibility_v01(host._registry, packet_id=packet_id,
                corridor=corridor, corridor_step=step,
                current_dependency_observations=host._packet_observations(entry.root_bound_genesis.canonical_projection),
                logical_time_bridge=host._bridge, evaluation_time=evaluation_time,
                evaluation_time_source=evaluation_time_source, evaluation_context_id=evaluation_context_id,
                action_packet_transition_registry_profile=transitions.build_action_packet_transition_registry_profile_v01())
        finally:
            host._active = False


_CAPTURE_VALIDATION_SCOPE_V06 = _ContextVar('capture_validation_scope_v06', default=None)


class _CaptureMaterialEdgesV06:
    """Strong, exact edges, including mutable containers; never an authority token."""
    def __init__(self, capture):
        self.rows = []
        seen, active = set(), set()
        modules = (action, firewall, transitions,
            sys.modules.get('hedgehog.kernel.root_decision_v01'),
            sys.modules.get('hedgehog.kernel.semantic_work_v01'))
        from hedgehog.kernel import abi_v01 as _capture_abi
        allowed = {ActionSourceCaptureV01,
            _capture_abi.KernelArtifactV01, _capture_abi._FrozenJSONObject}
        for module in modules:
            if module is not None:
                allowed.update(v for v in vars(module).values() if type(v) is type
                    and v.__module__ == module.__name__ and _is_dataclass(v)
                    and v.__getattribute__ is object.__getattribute__)

        def visit(value):
            if value is None or type(value) in (str, int, bool, float, bytes):
                return True
            identity = id(value)
            if identity in active:
                return False
            if identity in seen:
                return True
            active.add(identity)
            cls = type(value)
            if cls in (tuple, list):
                edges = tuple(value)
                self.rows.append((value, cls, None, edges))
            elif cls in (dict, types.MappingProxyType):
                keys, edges = tuple(value), tuple(value.values())
                if any(type(k) is not str for k in keys):
                    return False
                self.rows.append((value, cls, keys, edges))
            elif cls in allowed and getattr(cls.__dataclass_params__, 'frozen', False):
                if cls in (firewall.EffectRequestV01, firewall.EffectFirewallDecisionV01):
                    keys = tuple(f.name for f in _fields(value))
                    if cls.__slots__ != keys or any(type(vars(cls).get(k)) is not types.MemberDescriptorType for k in keys):
                        return False
                    edges = tuple(object.__getattribute__(value, k) for k in keys)
                else:
                    attributes = object.__getattribute__(value, '__dict__')
                    if type(attributes) is not dict or any(type(k) is not str for k in attributes):
                        return False
                    # Include extra/InitVar-backed attributes too, not just fields().
                    keys, edges = tuple(attributes), tuple(attributes.values())
                    if not all(f.name in attributes for f in _fields(value)):
                        return False
                self.rows.append((value, cls, keys, edges))
                if value is capture:
                    edges = tuple(v for k, v in zip(keys, edges) if k != '_origin')
            else:
                return False
            if not all(visit(v) for v in edges):
                return False
            active.remove(identity)
            seen.add(identity)
            return True

        try:
            self.supported = visit(capture)
        except (AttributeError, TypeError):
            self.supported = False

    def unchanged(self):
        if not self.supported:
            return False
        for value, cls, keys, edges in self.rows:
            if type(value) is not cls:
                return False
            if keys is None:
                current = value
            elif cls in (firewall.EffectRequestV01, firewall.EffectFirewallDecisionV01):
                if cls.__slots__ != keys or any(type(vars(cls).get(k)) is not types.MemberDescriptorType for k in keys):
                    return False
                try:
                    current = tuple(object.__getattribute__(value, k) for k in keys)
                except AttributeError:
                    return False
            else:
                current = value if cls in (dict, types.MappingProxyType) else object.__getattribute__(value, '__dict__')
                if tuple(current) != keys:
                    return False
                current = tuple(current.values())
            if len(current) != len(edges) or any(a is not b for a, b in zip(current, edges)):
                return False
        return True


class _CaptureValidationScopeV06:
    def __init__(self):
        self.thread = _get_ident()
        self.entries = []
        self.busy = False

    def validate(self, host, capture):
        if self.busy or self.thread != _get_ident():
            return _capture_sources_valid_v01(capture)
        self.busy = True
        try:
            for retained_host, retained_capture, material in self.entries:
                if retained_host is host and retained_capture is capture and material.unchanged():
                    return
            self.entries = [(h, c, m) for h, c, m in self.entries if c is not capture]
            material = _CaptureMaterialEdgesV06(capture)
            _capture_sources_valid_v01(capture)
            if material.unchanged():
                self.entries.append((host, capture, material))
        except BaseException:
            self.entries.clear()
            raise
        finally:
            self.busy = False


@_contextmanager
def _capture_validation_scope_v06():
    """Only synchronous pure callers; no scope spans a capability invocation."""
    from hedgehog.informational_source_v01 import _historical_baseline_validation_scope_v20
    with _historical_baseline_validation_scope_v20():
        with _capture_validation_scope_body_v20():
            with _captured_review_scope_v22():
                yield


@_contextmanager
def _capture_validation_scope_body_v20():
    previous = _CAPTURE_VALIDATION_SCOPE_V06.get()
    if previous is not None and previous.thread == _get_ident() and not previous.busy:
        try:
            yield
        except BaseException:
            previous.entries.clear()
            raise
        return
    scope = _CaptureValidationScopeV06()
    token = _CAPTURE_VALIDATION_SCOPE_V06.set(scope)
    try:
        yield
    finally:
        scope.entries.clear()
        _CAPTURE_VALIDATION_SCOPE_V06.reset(token)


def _capture_sources_valid_v01(capture):
    if type(capture.host_revision) is not int or capture.host_revision < 0:
        raise ValueError('host_capture_revision')
    _validate_sources(TrustedWorkSourceSnapshotV01(capture.observations,
        capture.logical_time_bridge, capture.evaluation_time, capture.evaluation_time_source,
        capture.evaluation_context_id, capture.source_revision))
    if not action.validate_action_commit_packet_registry_v02(capture.registry)[0]:
        raise ValueError('host_capture_registry')
    entries = tuple(e for e in capture.registry.action_packet_lifecycle_entries
        if e.root_bound_genesis.packet_identity.packet_id == capture.packet_id)
    if len(entries) != 1 or entries[0].root_bound_genesis != capture.root_bound_packet:
        raise ValueError('host_capture_packet')
    canonical = capture.root_bound_packet.canonical_projection
    if (canonical.owning_local_root_id, canonical.transaction_id) != (
        capture.owning_root_id, capture.transaction_id):
        raise ValueError('host_capture_root_transaction')
    records = {r.dependency_id: r for r in canonical.dependency_candidate.dependency_records}
    observations = {v.dependency_id: v for v in capture.observations}
    if len(observations) != len(capture.observations) or set(observations) != set(records):
        raise ValueError('host_capture_dependency_inventory')
    for key, observation in observations.items():
        record = records[key]
        if (observation.freshness_policy_id, observation.source_provenance_refs) != (
            record.freshness_policy_id, record.source_provenance_refs):
            raise ValueError('host_capture_dependency_source')
        if observation.observed_at_utc > capture.evaluation_time:
            raise ValueError('host_capture_future_observation')


def capture_current_action_source_v01(host, *, packet_id, expected_revision,
    evaluation_time, evaluation_time_source, evaluation_context_id):
    """Refresh atomically and retain source evidence, never action permission."""
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        host._enter(expected_revision)
        try:
            host._refresh_sources(evaluation_time, evaluation_time_source, evaluation_context_id)
            if packet_id not in host._bindings:
                raise ValueError('host_capture_packet')
            entry = next(e for e in host._registry.action_packet_lifecycle_entries
                if e.root_bound_genesis.packet_identity.packet_id == packet_id)
            canonical = entry.root_bound_genesis.canonical_projection
            source = host.current_sources
            value = ActionSourceCaptureV01(host.owning_root_id, packet_id, canonical.transaction_id,
                host.registry, entry.root_bound_genesis, host._packet_observations(canonical),
                source.logical_time_bridge, source.evaluation_time, source.evaluation_time_source,
                source.evaluation_context_id, source.source_revision, host.revision,
                len(host._source_captures), host._capture_origin)
            _capture_sources_valid_v01(value)
            host._source_captures.append(value)
            return value
        finally:
            host._active = False


def validate_retained_action_source_capture_v01(host, capture, *, require_current=False):
    """Verify retained origin without live I/O; current means this host revision."""
    if type(host) is not RootWorkExecutionHostV01 or type(capture) is not ActionSourceCaptureV01:
        raise ValueError('host_capture_type')
    if type(require_current) is not bool:
        raise ValueError('host_capture_current_mode')
    with host._lock:
        if capture._origin is not host._capture_origin or type(capture.capture_ordinal) is not int or not (
            0 <= capture.capture_ordinal < len(host._source_captures)):
            raise ValueError('host_capture_origin')
        scope = _CAPTURE_VALIDATION_SCOPE_V06.get()
        if scope is None:
            _capture_sources_valid_v01(capture)
        else:
            scope.validate(host, capture)
        if capture != host._source_captures[capture.capture_ordinal]:
            raise ValueError('host_capture_retained_material')
        if require_current:
            source = host.current_sources
            if capture.host_revision != host.revision or capture.registry != host.registry or (
                capture.source_revision, capture.evaluation_time, capture.evaluation_time_source,
                capture.evaluation_context_id, capture.logical_time_bridge, capture.observations) != (
                source.source_revision, source.evaluation_time, source.evaluation_time_source,
                source.evaluation_context_id, source.logical_time_bridge,
                host._packet_observations(capture.root_bound_packet.canonical_projection)):
                raise ValueError('host_capture_not_current')
        return True


def enroll_informational_source_v01(host, *, carrier, baseline_bundle,
    origin_invocation, origin_result, expected_revision):
    """Retain a genuine PURE origin and its own Root-bound dependency source."""
    from hedgehog.informational_source_v01 import validate_informational_origin_v01
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        host._enter(expected_revision)
        try:
            validate_informational_origin_v01(carrier, baseline_bundle=baseline_bundle, host=host,
                invocation=origin_invocation, result=origin_result)
            if any(item.carrier.carrier_id == carrier.carrier_id for item in host._informational_enrollments):
                raise ValueError('host_informational_already_enrolled')
            if (carrier.origin_observations, carrier.issued_at) != (
                host.current_sources.observations, host.current_sources.evaluation_time):
                raise ValueError('host_informational_origin_snapshot')
            value = InformationalSourceEnrollmentV01(carrier, baseline_bundle, origin_invocation,
                origin_result, host.current_sources, len(host._informational_enrollments), host._capture_origin)
            host._informational_enrollments.append(value)
            host._revision += 1
            host._events.append(('INFORMATIONAL_SOURCE_ENROLLED', host.revision, carrier.carrier_id))
            return value
        finally:
            host._active = False


def _validate_informational_enrollment_v01(host, enrollment):
    from hedgehog.informational_source_v01 import (validate_informational_origin_v01,
        _validate_informational_origin_in_pure_scope_v20, _historical_baseline_scope_active_v20,
        _canonical_owned_profile_v02, InformationalSourceCarrierV01)
    if type(enrollment) is not InformationalSourceEnrollmentV01 or enrollment._origin is not host._capture_origin \
        or type(enrollment.enrollment_ordinal) is not int or not 0 <= enrollment.enrollment_ordinal < len(host._informational_enrollments) \
        or host._informational_enrollments[enrollment.enrollment_ordinal] is not enrollment:
        raise ValueError('host_informational_enrollment_origin')
    validator = (_validate_informational_origin_in_pure_scope_v20
        if _historical_baseline_scope_active_v20() and type(enrollment.carrier) is InformationalSourceCarrierV01
        and _canonical_owned_profile_v02(enrollment.carrier.review_profile)
        else validate_informational_origin_v01)
    validator(enrollment.carrier, baseline_bundle=enrollment.baseline_bundle,
        host=host, invocation=enrollment.origin_invocation, result=enrollment.origin_result)
    _validate_sources(enrollment.origin_snapshot)
    if (enrollment.carrier.origin_observations, enrollment.carrier.issued_at) != (
        enrollment.origin_snapshot.observations, enrollment.origin_snapshot.evaluation_time):
        raise ValueError('host_informational_origin_snapshot')


def _current_root_after_validated_enrollment_v02(enrollment, snapshot):
    """Same synchronous Host lock; enrollment was validated immediately before this call.

    No PASS is retained across calls. The owned-profile branch avoids only the
    duplicate carrier/baseline traversal already completed in this very call.
    """
    from hedgehog.informational_source_v01 import (build_informational_current_root_review_v01,
        _canonical_owned_profile_v02,_build_informational_current_root_from_validated_carrier_v02)
    if _canonical_owned_profile_v02(enrollment.carrier.review_profile):
        with _diagnostic_span_v01('INFO_CURRENT_ROOT',enrollment.carrier):
            return _build_informational_current_root_from_validated_carrier_v02(enrollment.carrier,
                baseline_bundle=enrollment.baseline_bundle,snapshot=snapshot)
    return build_informational_current_root_review_v01(enrollment.carrier,
        baseline_bundle=enrollment.baseline_bundle,snapshot=snapshot)


def capture_current_informational_source_v01(host, *, carrier_id, expected_revision,
    evaluation_time, evaluation_time_source, evaluation_context_id):
    """Read trusted current sources under the Host lock, then review them locally."""
    from hedgehog.informational_source_v01 import build_informational_current_root_review_v01
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        host._enter(expected_revision)
        try:
            host._refresh_sources(evaluation_time, evaluation_time_source, evaluation_context_id)
            entries = [item for item in host._informational_enrollments if item.carrier.carrier_id == carrier_id]
            if len(entries) != 1:
                raise ValueError('host_informational_not_enrolled')
            enrollment = entries[0]
            _validate_informational_enrollment_v01(host, enrollment)
            source = host.current_sources
            review = _current_root_after_validated_enrollment_v02(enrollment,source)
            value = InformationalSourceCaptureV01(host.owning_root_id, enrollment.carrier.transaction_id,
                enrollment.carrier, enrollment.baseline_bundle, enrollment, source.observations,
                source.logical_time_bridge, source.evaluation_time, source.evaluation_time_source,
                source.evaluation_context_id, source.source_revision, host.revision,
                len(host._informational_captures), review, host._capture_origin)
            host._informational_captures.append(value)
            return value
        finally:
            host._active = False


def validate_retained_informational_source_capture_v01(host, capture, *, require_current=False):
    """Membership is object identity, not copied material or a caller's token."""
    with _captured_review_failure_guard_v22():
        from hedgehog.informational_source_v01 import _historical_baseline_validation_failure_guard_v20
        with _diagnostic_span_v01('HOST_CAPTURE_VALIDATE',capture), _historical_baseline_validation_failure_guard_v20():
            from hedgehog.informational_source_v01 import build_informational_current_root_review_v01
            if type(host) is not RootWorkExecutionHostV01 or type(capture) is not InformationalSourceCaptureV01:
                raise ValueError('host_informational_capture_type')
            if type(require_current) is not bool:
                raise ValueError('host_capture_current_mode')
            with host._lock:
                if capture._origin is not host._capture_origin or type(capture.capture_ordinal) is not int \
                    or not 0 <= capture.capture_ordinal < len(host._informational_captures) \
                    or host._informational_captures[capture.capture_ordinal] is not capture:
                    raise ValueError('host_informational_capture_origin')
                _validate_informational_enrollment_v01(host, capture.origin_enrollment)
                enrollment = capture.origin_enrollment
                if capture.carrier is not enrollment.carrier or capture.baseline_bundle is not enrollment.baseline_bundle \
                    or (capture.owning_root_id, capture.transaction_id) != (host.owning_root_id, capture.carrier.transaction_id):
                    raise ValueError('host_informational_capture_binding')
                source = TrustedWorkSourceSnapshotV01(capture.observations, capture.logical_time_bridge,
                    capture.evaluation_time, capture.evaluation_time_source, capture.evaluation_context_id, capture.source_revision)
                _validate_sources(source)
                captured_started = None
                captured_primary = None
                try:
                    captured_started = (_captured_wall_v22(), _captured_process_v22(), _captured_thread_v22())
                    domain = _CAPTURED_REVIEW_DOMAIN_V22
                    domain_code_ok = (domain is _CAPTURED_REVIEW_ANCHOR_V22 and all(
                        fn.__code__ is code for fn, code in _CAPTURED_REVIEW_CODES_V22))
                    if domain_code_ok and domain[5]():
                        expected = _retained_current_root_after_validated_enrollment_v22(
                            host,capture,enrollment,source)
                    else:
                        if domain_code_ok:
                            domain[6]('gateway')
                        expected = _current_root_after_validated_enrollment_v02(enrollment,source)
                except BaseException as error:
                    captured_primary = error
                    if captured_started is None:
                        try:
                            _CAPTURED_REVIEW_ANCHOR_V22[7]('gateway_start', error)
                        except BaseException:
                            pass
                    raise
                finally:
                    try:
                        if captured_started is not None:
                            _CAPTURED_REVIEW_ANCHOR_V22[4]('gateway', captured_started, captured_primary)
                    except BaseException:
                        if captured_primary is None:
                            raise
                if capture.current_root_review != expected or type(capture.host_revision) is not int \
                    or capture.host_revision < 0:
                    raise ValueError('host_informational_current_root_binding')
                if require_current and (capture.host_revision != host.revision or source != host.current_sources):
                    raise ValueError('host_informational_capture_not_current')
                return True


def execute_admitted_pure_work_v01(host, *, admission_id, task_id, work_instance_id, inputs, expected_revision):
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        if host._task_policies and host._task_dispatch != (task_id, work_instance_id, admission_id, inputs):
            raise ValueError('work_task_dispatch_context_required')
        host._enter(expected_revision)
        started = False
        invocation = result = None
        bridge_token = None
        try:
            if host._task_policies and task_id not in host._task_policies:
                raise ValueError('host_task_not_configured')
            if any(a.task_id == task_id and a.work_instance_id == work_instance_id for a in host._work_attempts):
                raise ValueError('host_work_already_attempted')
            admitted = host._catalogue[admission_id]
            host._refresh_admission(admitted)
            snapshot = firewall.snapshot_admitted_capability_v01(admitted)
            if snapshot.definition.effect_kind != 'PURE':
                raise ValueError('host_consequential_as_pure')
            if admission_id in host._pure_packages:
                from hedgehog import capability_admission_v01 as pure
                package = host._pure_packages[admission_id]
                pure.validate_admitted_pure_package_v01(package, host=host, need=package.need)
                if package.need.permission.task_id != task_id:
                    raise ValueError('pure_guest_foreign_task')
                bridge_token = pure._BRIDGE.set((host, package, task_id))
            if task_id in host._task_policies:
                from hedgehog.kernel import work_composition_v01 as work
                work._charge_task_dispatch_v01(host, task_id, work_instance_id, admission_id, inputs)
            attempt = action.build_domain_separated_identity_v01(domain='hedgehog.common_action.pure_attempt.v01',
                prefix='pure_attempt:', material=(('host', snapshot.host_instance_ref), ('root', host._root_id),
                    ('revision', host.state_revision), ('task', task_id), ('work', work_instance_id)))
            invocation = firewall.build_bound_capability_invocation_v01(admitted_capability=admitted,
                task_id=task_id, work_instance_id=work_instance_id, owning_root_id=host._root_id,
                candidate_id=None, packet_id=None, execution_attempt_id=attempt, inputs=inputs,
                resource_refs=snapshot.definition.resource_refs)
            started = True
            host._events.append(('PURE_STARTED', host._revision, invocation.invocation_id))
            output = admitted.executor(invocation)
            validation = admitted.output_validator(snapshot.definition, invocation, output)
            result = firewall.build_capability_execution_result_v01(invocation=invocation,
                admission_snapshot=snapshot, output=output, output_validation=validation)
            host._completed_work.append((invocation, result))
            if bridge_token is not None:
                runs = [r for i,p,r in host._pure_guest_runs if i is invocation and p is package]
                if len(runs) != 1:
                    raise ValueError('pure_guest_observation_count')
                host._pure_guest_evidence.append(pure.PureGuestInvocationEvidenceV01(invocation,
                    result.result_id, package.package_id, package.wasm_sha256, package.oracle_sha256, runs[0]))
            host._work_attempts.append(ObservedWorkAttemptV01(task_id, work_instance_id, admission_id,
                inputs, invocation, result, 'COMPLETED', None))
            host._events.append(('PURE_COMPLETED', host._revision + 1, result.result_id))
            return invocation, result, host._revision + 1
        except BaseException as exc:
            if not any(a.task_id == task_id and a.work_instance_id == work_instance_id for a in host._work_attempts):
                host._work_attempts.append(ObservedWorkAttemptV01(task_id, work_instance_id, admission_id,
                    inputs, invocation, result, 'UNCERTAIN_CLOSED' if started else 'FAILED_NON_CONSUMING',
                    str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
            raise
        finally:
            if bridge_token is not None:
                pure._BRIDGE.reset(bridge_token)
            if started:
                host._revision += 1
            host._active = False


def reserve_pure_need_work_v01(host, *, need, kind, byte_count, expected_revision):
    """Reserve generation/admission/storage costs before trusted work begins."""
    from hedgehog import capability_admission_v01 as pure
    from hedgehog.kernel import work_composition_v01 as work
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        if type(expected_revision) is not int or expected_revision != host.state_revision or host._active:
            raise ValueError('pure_stale_host_revision')
        if kind == 'drs' and any(r.need == need for r in host._pure_resolutions):
            pure.validate_pure_need_v01(need)
            if host._pure_permissions.get(need.permission.task_id) != need.permission:
                raise ValueError('pure_drs_current_permission')
        else:
            work.validate_current_pure_need_v01(host, need=need)
        permission = host._pure_permissions[need.permission.task_id]
        usage = host._pure_usage[permission.task_id]
        if kind == 'generation':
            if usage.generation_attempts >= permission.max_generation_attempts:
                raise ValueError('pure_generation_exhausted')
            usage = replace(usage, generation_attempts=usage.generation_attempts + 1)
        elif kind == 'admission':
            if usage.admission_attempts >= permission.max_admissions:
                raise ValueError('pure_admission_exhausted')
            trials = len(pure._inputs(permission))
            usage = replace(usage, admission_attempts=usage.admission_attempts + 1,
                reserved_trials=usage.reserved_trials + trials, reserved_fuel=usage.reserved_fuel + trials * pure._fuel(permission))
        elif kind == 'drs':
            if type(byte_count) is not int or byte_count < 0 or usage.drs_bytes + byte_count > permission.max_drs_bytes:
                raise ValueError('pure_drs_budget')
            usage = replace(usage, drs_bytes=usage.drs_bytes + byte_count)
        else:
            raise ValueError('pure_reservation_kind')
        host._pure_usage[permission.task_id] = usage
        host._revision += 1
        host._events.append(('PURE_NEED_RESERVED', host.state_revision, permission.task_id, kind, usage))
        return usage


def inspect_pure_need_resources_v01(host, *, task_id):
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        return host._pure_usage[task_id]


def _record_pure_drs_bytes_v01(host, task_id, byte_count):
    """Trusted local DRS completion accounting, never a resource refund."""
    with host._lock:
        usage=host._pure_usage[task_id]
        if type(byte_count) is not int or byte_count<0 or usage.measured_drs_bytes+byte_count>usage.drs_bytes:
            raise ValueError('pure_drs_observation_exceeds_reservation')
        host._pure_usage[task_id]=replace(usage,measured_drs_bytes=usage.measured_drs_bytes+byte_count)
        host._revision+=1
        host._events.append(('PURE_DRS_OBSERVED',host.state_revision,task_id,byte_count))


def install_admitted_pure_capability_v01(host, *, package, need, expected_revision):
    from dataclasses import asdict
    from hedgehog import capability_admission_v01 as pure
    from hedgehog.kernel import work_composition_v01 as work
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        if type(expected_revision) is not int or expected_revision != host.state_revision or host._active:
            raise ValueError('pure_stale_host_revision')
        work.validate_current_pure_need_v01(host, need=need)
        pure.validate_admitted_pure_package_v01(package, host=host, need=need)
        if not any(package is p for p in host._pure_pending) or any(r.need.need_id == need.need_id for r in host._pure_resolutions):
            raise ValueError('pure_install_not_pending_or_duplicate')
        admitted = package.native_admission
        if admitted.catalogue_revision != len(host._catalogue_history) or admitted.admission_id in host._catalogue:
            raise ValueError('pure_install_membership_epoch')
        host._refresh_admission(admitted, initial=True)
        resolution = pure.PureNeedResolutionV01('',need,package.package_id,admitted.definition.definition_id,
            admitted.admission_id,len(host._catalogue_history))
        material = asdict(resolution)
        del material['resolution_id']
        resolution = replace(resolution, resolution_id=pure.pure_evidence_identity_v01('pure_resolution',material))
        host._catalogue[admitted.admission_id] = admitted
        admitted._origin.owner = host
        host._pure_packages[admitted.admission_id] = package
        host._catalogue_history += (host.admitted_catalogue,)
        host._pure_resolutions += (resolution,)
        host._revision += 1
        host._events.append(('PURE_CATALOGUE_INSTALLED',host.state_revision,resolution))
        return resolution


def install_current_action_v01(host, *, root_bound, corridor, corridor_step,
    admission_id, inputs, transition_events, disposition_event, expected_revision,
    evaluation_time, evaluation_time_source, evaluation_context_id):
    """Install genuine Root authorization into this host's existing history.

    Setup supplies the public lifecycle evidence, never a replacement registry.
    All candidate validation finishes before publishing the registry/binding.
    """
    if type(host) is not RootWorkExecutionHostV01:
        raise ValueError('host_type')
    with host._lock:
        host._enter(expected_revision)
        try:
            host._refresh_sources(evaluation_time, evaluation_time_source, evaluation_context_id)
            view = action.common_action_view_v01(root_bound)
            canonical = view.canonical_projection
            if canonical.owning_local_root_id != host._root_id:
                raise ValueError('host_foreign_root')
            packet_id = view.packet_identity.packet_id
            if packet_id in host._bindings:
                raise ValueError('host_duplicate_packet_binding')
            admitted = host._catalogue[admission_id]
            host._refresh_admission(admitted)
            if firewall.snapshot_admitted_capability_v01(admitted) != canonical.execution_source:
                raise ValueError('host_packet_admission_mismatch')
            errors = firewall.validate_capability_business_binding_v01(admitted.definition, inputs, canonical)
            if errors:
                raise ValueError(errors[0])
            if type(transition_events) is not tuple or tuple(e.transition_rule_id for e in transition_events) != (
                'g2a_t01_activate_root_authorization', 'g2a_t02_queue', 'g2a_t03_pending'):
                raise ValueError('host_install_transition_sequence')
            profile = transitions.build_action_packet_transition_registry_profile_v01()
            proposed = action.record_action_packet_genesis_v01(host._registry,
                root_bound_genesis=root_bound, action_packet_transition_registry_profile=profile)
            proposed = action.activate_action_packet_lifecycle_v01(proposed, packet_id=packet_id,
                transition_event=transition_events[0], disposition_event=disposition_event,
                action_packet_transition_registry_profile=profile)
            for event in transition_events[1:]:
                proposed = action.append_action_packet_lifecycle_transition_v01(proposed,
                    packet_id=packet_id, transition_event=event, action_packet_transition_registry_profile=profile)
            inspection = action.inspect_action_packet_present_eligibility_v01(proposed, packet_id=packet_id,
                corridor=corridor, corridor_step=corridor_step,
                current_dependency_observations=host._packet_observations(canonical), logical_time_bridge=host._bridge,
                evaluation_time=evaluation_time, evaluation_time_source=evaluation_time_source,
                evaluation_context_id=evaluation_context_id, action_packet_transition_registry_profile=profile)
            if not inspection.present_executable:
                raise ValueError('host_installed_action_not_current')
            host._registry = proposed
            host._bindings[packet_id] = (corridor, corridor_step, admission_id, inputs)
            host._revision += 1
            host._events.append(('ROOT_ACTION_INSTALLED', host._revision, packet_id,
                view.root_decision_projection.root_decision_result.decision_id))
            return packet_id, host._revision
        finally:
            host._active = False


# Captured-review reuse is separate from the historical-carrier proof. It stores
# only expected Root data, never Host eligibility, currentness or permission.
class _CapturedReviewScopeV22:
    def __init__(self):
        self.pid = _captured_info_v22._root_getpid_v21()
        self.thread = _get_ident()
        self.enabled = True


_CAPTURED_REVIEW_SCOPE_V22 = _ContextVar('retained_informational_expected_root_v22', default=None)


def _captured_review_scope_data_v22(scope):
    if type(scope) is not _CapturedReviewScopeV22:
        return None
    data = object.__getattribute__(scope, '__dict__')
    if type(data) is not dict or set(data) != {'pid', 'thread', 'enabled'} \
            or type(data['pid']) is not int or type(data['thread']) is not int \
            or type(data['enabled']) is not bool:
        return None
    return data


def _captured_review_class_rows_v22(classes):
    rows = []
    for cls in classes:
        namespace = type.__getattribute__(cls, '__dict__')
        annotations = namespace.get('__annotations__')
        if annotations is not None:
            if type(annotations) is not dict:
                raise _captured_info_v22._RootReuseUnsupportedV21()
            rows.append(('mapping', annotations, tuple(annotations), tuple(annotations.values())))
        field_map = namespace.get('__dataclass_fields__')
        if field_map is not None:
            if type(field_map) is not dict:
                raise _captured_info_v22._RootReuseUnsupportedV21()
            rows.append(('mapping', field_map, tuple(field_map), tuple(field_map.values())))
            for value in field_map.values():
                names = ('name', 'type', 'default', 'default_factory', 'init', 'repr',
                    'hash', 'compare', 'metadata', 'kw_only', '_field_type')
                rows.append(('attributes', value, names,
                    tuple(object.__getattribute__(value, name) for name in names)))
            params = namespace['__dataclass_params__']
            names = ('init', 'repr', 'eq', 'order', 'unsafe_hash', 'frozen')
            rows.append(('attributes', params, names,
                tuple(object.__getattribute__(params, name) for name in names)))
    return tuple(rows)


def _captured_review_method_rows_v22(classes):
    rows = []
    for cls in classes:
        namespace = type.__getattribute__(cls, '__dict__')
        for name in ('__init__', '__eq__', '__hash__', '__setattr__', '__delattr__'):
            fn = namespace.get(name)
            if type(fn) is types.FunctionType:
                closure = fn.__closure__
                rows.append((fn, fn.__code__, fn.__defaults__, fn.__kwdefaults__, closure,
                    () if closure is None else tuple(cell.cell_contents for cell in closure)))
    return tuple(rows)


def _captured_review_methods_unchanged_v22(rows):
    for fn, code, defaults, keywords, closure, cells in rows:
        if fn.__code__ is not code or fn.__defaults__ is not defaults \
                or fn.__kwdefaults__ is not keywords or fn.__closure__ is not closure:
            return False
        if closure is not None and not _captured_info_v22._same_root_edges_v21(
                tuple(cell.cell_contents for cell in closure), cells):
            return False
    return True


def _captured_review_rows_unchanged_v22(rows):
    for kind, value, keys, edges in rows:
        if kind == 'mapping':
            if type(value) is not dict or not _captured_info_v22._same_root_edges_v21(tuple(value), keys) \
                    or not _captured_info_v22._same_root_edges_v21(tuple(value.values()), edges):
                return False
        elif not _captured_info_v22._same_root_edges_v21(
                tuple(object.__getattribute__(value, name) for name in keys), edges):
            return False
    return True


def _captured_review_scope_v22():
    return _CAPTURED_REVIEW_DOMAIN_V22[1]()


def _captured_review_failure_guard_body_v22():
    entered_scope = _CAPTURED_REVIEW_SCOPE_V22.get()
    try:
        yield
    except BaseException:
        cleared = False
        try:
            domain = _CAPTURED_REVIEW_DOMAIN_V22
            if domain is _CAPTURED_REVIEW_ANCHOR_V22 and domain[3].__code__ is _CAPTURED_REVIEW_CODES_V22[3][1]:
                domain[3]()
                cleared = True
        except BaseException:
            pass
        if not cleared:
            # A faulty/replaced clear cannot leave this owning scope eligible.
            try:
                data = object.__getattribute__(entered_scope, '__dict__')
                if type(data) is dict:
                    data['enabled'] = False
            except BaseException:
                pass
        raise


def _captured_review_failure_guard_v22():
    return _contextmanager(_captured_review_failure_guard_body_v22)()


def _captured_review_cost_snapshot_v22():
    """Post-timing numeric diagnostics only; no proof or live object is exported."""
    return _CAPTURED_REVIEW_DOMAIN_V22[2]()


def _retained_current_root_after_validated_enrollment_v22(host, capture, enrollment, snapshot):
    """Retained-only route; fresh issuance keeps the original full helper."""
    info = _captured_info_v22
    if not info._canonical_owned_profile_v02(enrollment.carrier.review_profile):
        return info.build_informational_current_root_review_v01(enrollment.carrier,
            baseline_bundle=enrollment.baseline_bundle, snapshot=snapshot)
    with _diagnostic_span_v01('INFO_CURRENT_ROOT', enrollment.carrier):
        domain = _CAPTURED_REVIEW_DOMAIN_V22
        domain_code_ok = (domain is _CAPTURED_REVIEW_ANCHOR_V22 and all(
            fn.__code__ is code for fn, code in _CAPTURED_REVIEW_CODES_V22))
        if not domain_code_ok or not domain[5]():
            if domain_code_ok:
                domain[6]('clone')
            return info._build_informational_current_root_from_validated_carrier_v02(
                enrollment.carrier, baseline_bundle=enrollment.baseline_bundle, snapshot=snapshot)
        return info._build_retained_informational_expected_root_v22(enrollment.carrier,
            baseline_bundle=enrollment.baseline_bundle, snapshot=snapshot,
            _retained_context=(host, capture, enrollment, snapshot),
            _root_dispatch=(domain[0], _CAPTURED_REVIEW_CODES_V22[0][1]))


def _make_captured_review_domain_v22():
    """Process-local, one-entry retained proof with separate numeric accounting.

    The admitted import creates the executable contract before callbacks. A new
    proof also requires the independently observed original pure Root contract.
    Arbitrary direct mutation of private Python closure cells is not a security
    boundary; exposed scopes and callbacks cannot supply an entry or proof rows.
    """
    info = _captured_info_v22
    state = None
    expected_entry = None
    active_scope = None
    busy = False
    owner_pid = info._root_getpid_v21()
    owner_thread = _get_ident()
    scope_var = _CAPTURED_REVIEW_SCOPE_V22
    wall, process, thread = (_captured_wall_v22, _captured_process_v22, _captured_thread_v22)
    counts = {name: 0 for name in ('calls', 'genuine_reconstructions', 'hits', 'invalidations',
        'fallbacks', 'commits', 'outside_scope_calls', 'cleanup_failures', 'scopes_entered',
        'scopes_closed', 'failure_clears', 'predispatch_fallbacks',
        'gateway_binding_fallbacks', 'clone_binding_fallbacks', 'scope_context_fallbacks',
        'foreign_owner_fallbacks')}
    timings = {name: dict(calls=0, wall_ns=0, process_cpu_ns=0, thread_cpu_ns=0)
        for name in ('gateway', 'own', 'key', 'guard', 'cold_proof', 'commit', 'genuine', 'cleanup', 'scope_entry')}
    accounting_complete = True
    accounting_errors = []
    accounting_errors_dropped = 0
    count_keys = tuple(counts)
    timing_keys = tuple(timings)
    basis = info._ROOT_EXPECTED_ORIGINAL_CONTRACT_V21
    class_rows = _captured_review_class_rows_v22((TrustedWorkSourceSnapshotV01,
        InformationalSourceEnrollmentV01, InformationalSourceCaptureV01,
        info.InformationalCurrentRootReviewV01))
    method_rows = _captured_review_method_rows_v22((TrustedWorkSourceSnapshotV01,
        InformationalSourceEnrollmentV01, InformationalSourceCaptureV01,
        info.InformationalCurrentRootReviewV01, _CapturedReviewScopeV22))
    # This finite seam is still executed on every retained validation. Its exact
    # entry bindings are additionally required before a checked result is used.
    seam_functions = (_validate_sources, _validate_informational_enrollment_v01,
        validate_retained_informational_source_capture_v01,
        _retained_current_root_after_validated_enrollment_v22,
        _captured_review_scope_data_v22, _captured_review_class_rows_v22,
        _captured_review_rows_unchanged_v22, _captured_review_method_rows_v22,
        _captured_review_methods_unchanged_v22, _captured_review_scope_v22,
        _captured_review_failure_guard_body_v22, _captured_review_failure_guard_v22,
        _captured_review_cost_snapshot_v22, _make_captured_review_domain_v22,
        info._build_retained_informational_expected_root_v22,
        info._build_informational_current_root_from_validated_carrier_v02,
        info._canonical_owned_profile_v02, info._plain,
        info.validate_informational_origin_v01, info._validate_informational_origin_in_pure_scope_v20,
        info._validate_informational_origin_with_source_v20, info._historical_baseline_scope_active_v20,
        action.validate_action_dependency_current_observation_v01,
        action.validate_logical_time_bridge_v01, action.validate_signed_int64_v01,
        action.validate_identity_text_v01,
        RootWorkExecutionHostV01.revision.fget, RootWorkExecutionHostV01.current_sources.fget,
        RootWorkExecutionHostV01.owning_root_id.fget)
    helper_functions = (info._historical_root_key_v21, info._same_root_edges_v21,
        info._root_edges_unchanged_v21, info._root_predicates_unchanged_v21,
        info._root_mapping_state_v21, info._root_mapping_same_v21,
        info._root_contract_require_v21, info._root_normalized_code_v21,
        info._root_code_sha256_v21, info._root_code_names_v21,
        info._root_observed_contract_v21, info._root_fixed_bindings_v21,
        info._root_fixed_unchanged_v21, info._root_contract_digest_v21,
        info._root_no_instrumentation_v21, info._root_dataclasses_v21.fields,
        info._root_dataclasses_v21.is_dataclass, info._root_json_v21.dumps,
        info._root_json_v21.JSONEncoder.__init__, info._root_json_v21.JSONEncoder.default,
        info._root_json_v21.JSONEncoder.encode, info._root_json_v21.JSONEncoder.iterencode)
    helper_classes = (info._HistoricalRootEdgesV21, info._HistoricalRootSnapshotV21,
        info._RootContractDescriptorV21)
    methods = tuple(value for cls in helper_classes for value in vars(cls).values()
        if type(value) is types.FunctionType)
    extra = tuple((vars(module), name) for module, names in (
        (action, ('validate_action_dependency_current_observation_v01', 'validate_logical_time_bridge_v01',
            'validate_signed_int64_v01', 'validate_identity_text_v01')),
        (types, ('FunctionType', 'CodeType', 'ModuleType', 'MappingProxyType',
            'MemberDescriptorType', 'GetSetDescriptorType', 'MethodDescriptorType',
            'WrapperDescriptorType', 'ClassMethodDescriptorType', 'BuiltinFunctionType', 'GenericAlias')),
        (info._root_marshal_v21, ('dumps',)), (info._root_math_v21, ('isfinite', 'isinf')),
        (hashlib, ('sha256',)), (info._root_json_v21, ('dumps', 'encoder', 'JSONEncoder')),
        (info._root_dataclasses_v21, ('fields', 'is_dataclass', 'Field', '_FIELDS', '_FIELD')),
        (info._root_abc_v21, ('_get_dump',)),
        (info._root_abc_module_v21, ('ABCMeta', '_abc_instancecheck', '_abc_subclasscheck')),
        (info._root_re_v21, ('Pattern',)), (info._root_datetime_module_v21, ('datetime',)),
        (info._root_json_native_v21, ('make_encoder', 'encode_basestring', 'encode_basestring_ascii')),
        (info._root_json_v21.encoder, ('JSONEncoder', 'c_make_encoder', 'encode_basestring',
            'encode_basestring_ascii', 'c_encode_basestring', 'c_encode_basestring_ascii', 'INFINITY')),
        (info._root_collections_v21, ('Mapping',)),
        (info._root_collections_module_v21, ('_check_methods',)),
        (sys, ('modules', 'getprofile', 'gettrace', 'monitoring')),
        (sys.monitoring, ('get_tool',)),
        (info, ('_root_getpid_v21', '_root_no_instrumentation_v21',
            '_ROOT_EXPECTED_ORIGINAL_CONTRACT_V21', '_build_retained_informational_expected_root_v22',
            '_build_informational_current_root_from_validated_carrier_v02', '_canonical_owned_profile_v02',
            '_historical_root_key_v21', '_root_predicates_unchanged_v21', '_root_edges_unchanged_v21',
            '_root_observed_contract_v21', '_root_contract_digest_v21',
            '_HistoricalRootSnapshotV21', '_HistoricalRootEdgesV21',
            '_root_fixed_unchanged_v21', 'InformationalCurrentRootReviewV01', '_plain', '_RootReuseUnsupportedV21',
            'validate_informational_origin_v01', '_validate_informational_origin_in_pure_scope_v20',
            '_validate_informational_origin_with_source_v20', '_historical_baseline_scope_active_v20',
            'InformationalSourceCarrierV01', '_root_fixed_bindings_v21', '_same_root_edges_v21')))
        for name in names)
    extra = (*extra, *((vars(info), name) for name in ('InformationalCurrentRootReviewV01', '_HistoricalRootEdgesV21', '_HistoricalRootSnapshotV21', '_ROOT_EXPECTED_ORIGINAL_CONTRACT_V21', '_RootContractDescriptorV21', '_RootReuseUnsupportedV21', '_build_informational_current_root_from_validated_carrier_v02', '_build_retained_informational_expected_root_v22', '_canonical_owned_profile_v02', '_historical_baseline_scope_active_v20', '_historical_root_key_v21', '_plain', '_root_abc_module_v21', '_root_abc_v21', '_root_code_names_v21', '_root_code_sha256_v21', '_root_collections_module_v21', '_root_collections_v21', '_root_contract_digest_v21', '_root_contract_require_v21', '_root_dataclasses_v21', '_root_datetime_module_v21', '_root_edges_unchanged_v21', '_root_fixed_bindings_v21', '_root_fixed_unchanged_v21', '_root_generic_alias_v21', '_root_getpid_v21', '_root_json_native_v21', '_root_json_v21', '_root_mapping_same_v21', '_root_mapping_state_v21', '_root_marshal_v21', '_root_math_v21', '_root_no_instrumentation_v21', '_root_normalized_code_v21', '_root_observed_contract_v21', '_root_predicates_unchanged_v21', '_root_re_v21', '_root_review', '_same_root_edges_v21', '_validate_informational_origin_in_pure_scope_v20', '_validate_informational_origin_with_source_v20', 'datetime', 'validate_informational_origin_v01')))
    reflection_classes = (*helper_classes, info._RootReuseUnsupportedV21,
        info._root_json_v21.JSONEncoder, info._root_json_native_v21.make_encoder,
        info.datetime, info._root_generic_alias_v21,
        *info._root_collections_v21.Mapping.__mro__, type(info._root_collections_v21.Mapping),
        TrustedWorkSourceSnapshotV01, InformationalSourceEnrollmentV01,
        InformationalSourceCaptureV01, info.InformationalCurrentRootReviewV01,
        _CapturedReviewScopeV22, RootWorkExecutionHostV01, info._root_dataclasses_v21.Field)
    raw_contract = info._root_fixed_bindings_v21((*seam_functions, *helper_functions, *methods),
        reflection_classes, extra)
    # These three self-owned slots are assigned after this factory returns.
    # They are compared to the exact returned closure/code rows in own_ok below.
    late_names = frozenset(('_CAPTURED_REVIEW_DOMAIN_V22', '_CAPTURED_REVIEW_ANCHOR_V22',
        '_CAPTURED_REVIEW_CODES_V22'))
    namespace = globals()
    contract = (raw_contract[0], tuple(row for row in raw_contract[1]
        if not (row[0] is namespace and row[1] in late_names)), raw_contract[2])

    def clocks():
        return wall(), process(), thread()

    def note(label, before):
        after = clocks()
        row = timings[label]
        row['calls'] += 1
        for name, begin, end in zip(('wall_ns', 'process_cpu_ns', 'thread_cpu_ns'), before, after):
            if end < begin:
                raise ValueError('captured_review_cost_clock_regression')
            row[name] += end - begin

    def record_problem(label, error):
        nonlocal accounting_complete, accounting_errors_dropped
        accounting_complete = False
        try:
            kind = type(error)
            name = next((text for cls, text in ((KeyboardInterrupt, 'KeyboardInterrupt'),
                (SystemExit, 'SystemExit'), (ValueError, 'ValueError'), (TypeError, 'TypeError'),
                (AttributeError, 'AttributeError'), (KeyError, 'KeyError'),
                (RuntimeError, 'RuntimeError'), (RecursionError, 'RecursionError'),
                (OverflowError, 'OverflowError'), (OSError, 'OSError')) if kind is cls), 'OtherBaseException')
            if len(accounting_errors) < 16:
                accounting_errors.append((label, name))
            else:
                accounting_errors_dropped += 1
        except BaseException:
            # The independent completeness flag is already false.
            pass

    def begin(label):
        try:
            return clocks()
        except BaseException as error:
            record_problem(label, error)
            raise

    def finish(label, before, primary=None):
        try:
            note(label, before)
        except BaseException as error:
            record_problem(label, error)
            if primary is None:
                raise

    def clear(scope):
        nonlocal state, expected_entry
        state = None
        expected_entry = None

    def get(scope):
        if type(state) is not tuple or len(state) != 2 or state[0] is not scope \
                or state[1] is not expected_entry:
            return None
        return expected_entry

    def genuine(material, kwargs):
        counts['genuine_reconstructions'] += 1
        before = begin('genuine')
        primary = None
        try:
            return info._root_review(material, **kwargs)
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                finish('genuine', before, primary)
            except BaseException:
                if primary is None:
                    raise

    def dispatch(context, material, kwargs):
        nonlocal state, expected_entry, busy
        counts['calls'] += 1
        supported = own_ok()
        scope = scope_var.get()
        if not supported:
            state = None
            expected_entry = None
            counts['fallbacks'] += 1
            return genuine(material, kwargs)
        data = _captured_review_scope_data_v22(scope)
        if data is None or active_scope is not scope or not data['enabled'] or data['pid'] != info._root_getpid_v21() \
                or owner_pid != info._root_getpid_v21() or owner_thread != _get_ident() or data['thread'] != _get_ident() or busy:
            clear(scope)
            counts['outside_scope_calls'] += 1
            counts['fallbacks'] += 1
            return genuine(material, kwargs)
        busy = True
        try:
            before = begin('key')
            key_primary = None
            try:
                host, capture, enrollment, source = context
                if type(host) is not RootWorkExecutionHostV01 \
                        or type(capture) is not InformationalSourceCaptureV01 \
                        or type(enrollment) is not InformationalSourceEnrollmentV01 \
                        or type(source) is not TrustedWorkSourceSnapshotV01:
                    raise info._RootReuseUnsupportedV21()
                carrier, baseline, kernel = enrollment.carrier, enrollment.baseline_bundle, kwargs['kernel']
                input_key = (capture.capture_ordinal, capture.host_revision,
                    capture.owning_root_id, capture.transaction_id, material,
                    {name: value for name, value in kwargs.items() if name != 'kernel'})
                key = info._historical_root_key_v21(input_key)
            except (info._RootReuseUnsupportedV21, RecursionError):
                clear(scope)
                counts['fallbacks'] += 1
                unsupported = True
            except BaseException as error:
                key_primary = error
                raise
            else:
                unsupported = False
            finally:
                finish('key', before, key_primary)
            if unsupported:
                return genuine(material, kwargs)
            entry = get(scope)
            if entry is not None:
                before = begin('guard')
                guard_primary = None
                try:
                    reusable = (type(entry) is tuple and len(entry) == 10
                        and entry[0] is host and entry[1] is capture and entry[2] is enrollment
                        and entry[3] is carrier and entry[4] is baseline and entry[5] is kernel
                        and entry[6] == key and info._root_predicates_unchanged_v21(entry[7])
                        and info._root_edges_unchanged_v21(entry[8]) and own_ok()
                        and scope_var.get() is scope and active_scope is scope and get(scope) is entry
                        and _captured_review_scope_data_v22(scope) is data and data['enabled'])
                except BaseException as error:
                    guard_primary = error
                    raise
                finally:
                    finish('guard', before, guard_primary)
                if reusable:
                    counts['hits'] += 1
                    return entry[9]
                counts['invalidations'] += 1
                clear(scope)
            before = begin('cold_proof')
            cold_primary = None
            try:
                if info._ROOT_EXPECTED_ORIGINAL_CONTRACT_V21 is not basis \
                        or info._root_contract_digest_v21(info._root_observed_contract_v21()) != basis \
                        or not own_ok():
                    raise info._RootReuseUnsupportedV21()
                proof = info._HistoricalRootSnapshotV21().freeze()
                allowed = (*proof[7], info.InformationalCurrentRootReviewV01)
                graph_before = info._HistoricalRootEdgesV21((kernel, capture.current_root_review), allowed).rows
            except (info._RootReuseUnsupportedV21, RecursionError):
                counts['fallbacks'] += 1
                unsupported = True
            except BaseException as error:
                cold_primary = error
                raise
            else:
                unsupported = False
            finally:
                finish('cold_proof', before, cold_primary)
            if unsupported:
                return genuine(material, kwargs)
            result = genuine(material, kwargs)
            before = begin('commit')
            commit_primary = None
            try:
                after_key = info._historical_root_key_v21((
                    capture.capture_ordinal, capture.host_revision, capture.owning_root_id,
                    capture.transaction_id, material,
                    {name: value for name, value in kwargs.items() if name != 'kernel'}))
                if key != after_key or not info._root_predicates_unchanged_v21(proof) \
                        or not info._root_edges_unchanged_v21(graph_before) or not own_ok() \
                        or scope_var.get() is not scope or active_scope is not scope \
                        or _captured_review_scope_data_v22(scope) is not data \
                        or not data['enabled'] or data['pid'] != info._root_getpid_v21() \
                        or data['thread'] != _get_ident():
                    counts['invalidations'] += 1
                    clear(scope)
                else:
                    graph = info._HistoricalRootEdgesV21((kernel, capture.current_root_review, result), allowed).rows
                    entry = (host, capture, enrollment, carrier, baseline, kernel, key, proof, graph, result)
                    expected_entry = entry
                    state = (scope, entry)
                    counts['commits'] += 1
            except (info._RootReuseUnsupportedV21, RecursionError):
                clear(scope)
                counts['fallbacks'] += 1
            except BaseException as error:
                commit_primary = error
                raise
            finally:
                finish('commit', before, commit_primary)
            return result
        except BaseException:
            try:
                clear(scope)
            except BaseException:
                counts['cleanup_failures'] += 1
            raise
        finally:
            busy = False

    def clear_current():
        nonlocal state, expected_entry
        primary = None
        before = None
        try:
            before = begin('cleanup')
            state = None
            expected_entry = None
            counts['failure_clears'] += 1
        except BaseException as error:
            state = None
            expected_entry = None
            primary = error
            raise
        finally:
            if before is not None:
                finish('cleanup', before, primary)

    def scope_body():
        nonlocal active_scope, state, expected_entry
        scope = None
        token = None
        owning = False
        nested = False
        primary = None
        try:
            before = begin('scope_entry')
            setup_primary = None
            try:
                same_owner = (owner_pid == info._root_getpid_v21() and owner_thread == _get_ident())
                supported = same_owner and own_ok()
                previous = scope_var.get()
                data = _captured_review_scope_data_v22(previous) if supported else None
                nested = (data is not None and previous is active_scope and data['enabled']
                    and data['pid'] == info._root_getpid_v21()
                    and data['thread'] == _get_ident() and not busy)
                if not supported or (active_scope is not None and not nested):
                    # A different context/thread cannot adopt or replace the
                    # one privately open owner; eviction is safe, ownership is
                    # unchanged and original full validation remains available.
                    state = None
                    expected_entry = None
                    if not same_owner:
                        counts['foreign_owner_fallbacks'] += 1
                    elif active_scope is not None and not nested:
                        counts['scope_context_fallbacks'] += 1
                elif nested:
                    scope = previous
                else:
                    scope = _CapturedReviewScopeV22()
                    token = scope_var.set(scope)
                    # All operations after set, including counters and timing,
                    # are inside the outer lifetime's independent cleanup.
                    owning = True
                    active_scope = scope
                    counts['scopes_entered'] += 1
            except BaseException as error:
                setup_primary = error
                raise
            finally:
                finish('scope_entry', before, setup_primary)
            yield scope
        except BaseException as error:
            primary = error
            if nested:
                state = None
                expected_entry = None
            raise
        finally:
            if owning:
                # Retirement does not depend on a replaceable clear hook or the
                # exposed enabled flag; old contexts cannot re-adopt this scope.
                active_scope = None
                cleanup_error = None
                try:
                    before = begin('cleanup')
                except BaseException as error:
                    before = None
                    cleanup_error = error
                try:
                    clear(scope)
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
                try:
                    ended = object.__getattribute__(scope, '__dict__')
                    if type(ended) is dict:
                        ended['enabled'] = False
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
                try:
                    scope_var.reset(token)
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
                try:
                    counts['scopes_closed'] += 1
                    if cleanup_error is not None:
                        counts['cleanup_failures'] += 1
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
                if cleanup_error is not None:
                    record_problem('cleanup', cleanup_error)
                try:
                    if before is not None:
                        finish('cleanup', before, primary if primary is not None else cleanup_error)
                except BaseException as error:
                    if cleanup_error is None:
                        cleanup_error = error
                if primary is None and cleanup_error is not None:
                    raise cleanup_error

    def scope_context():
        return _contextmanager(scope_body)()

    def predispatch_fallback(kind):
        nonlocal state, expected_entry
        state = None
        expected_entry = None
        counts['predispatch_fallbacks'] += 1
        if kind == 'gateway':
            counts['gateway_binding_fallbacks'] += 1
        elif kind == 'clone':
            counts['clone_binding_fallbacks'] += 1
        else:
            raise ValueError('captured_review_fallback_kind')

    def snapshot():
        return dict(schema='hedgehog.private_captured_review_costs.v22',
            scope='PROCESS_LOCAL_CAPTURED_REVIEW_ONLY',
            supported_owner='IMPORTING_PROCESS_AND_THREAD_SINGLE_ACTIVE_CONTEXT',
            status='COMPLETE' if accounting_complete else 'INCOMPLETE',
            accounting_errors=tuple(accounting_errors), accounting_errors_dropped=accounting_errors_dropped,
            counts=dict(counts),
            timings={name: dict(row) for name, row in timings.items()},
            counters_are_authority=False, inclusive_windows_are_not_additive=True,
            gateway_scope='POST_SNAPSHOT_EXPECTED_REVIEW_CALLSITE_INCLUDING_ALL_PREDISPATCH_CHECKS_INFO_CALLBACKS_CHEAP_CHECKS_AND_ROOT_PATH',
            final_numeric_charge_outside_its_own_clock_bracket=True)

    functions = (dispatch, scope_context, snapshot, clear_current, note, clear, get,
        clocks, genuine, scope_body, record_problem, begin, finish, predispatch_fallback)
    fixed_cells = []
    mutable_names = frozenset(('state', 'expected_entry', 'active_scope', 'busy', 'counts', 'timings',
        'accounting_complete', 'accounting_errors', 'accounting_errors_dropped',
        'own_ok', 'fixed_cells', 'function_rows', 'domain'))
    for fn in functions:
        for name, cell in zip(fn.__code__.co_freevars, fn.__closure__ or ()):
            if name not in mutable_names:
                fixed_cells.append((cell, cell.cell_contents))
    function_rows = tuple((fn, fn.__code__, fn.__defaults__, fn.__kwdefaults__, fn.__closure__) for fn in functions)

    def own_ok():
        own_started = begin('own')
        own_primary = None
        try:
            # Code rows are inspected before calling any replaceable guard helper.
            for fn, code, defaults, keywords, keyword_names, keyword_values in contract[0]:
                if fn.__code__ is not code or fn.__defaults__ is not defaults \
                        or fn.__kwdefaults__ is not keywords or fn.__closure__ is not None:
                    return False
            for owner, name, present, value in contract[1]:
                if (name in owner) is not present or (present and owner[name] is not value):
                    return False
            if not info._root_fixed_unchanged_v21(contract) or not _captured_review_rows_unchanged_v22(class_rows) \
                    or not _captured_review_methods_unchanged_v22(method_rows) \
                    or not info._root_no_instrumentation_v21():
                return False
            if namespace.get('_CAPTURED_REVIEW_DOMAIN_V22') is not domain \
                    or namespace.get('_CAPTURED_REVIEW_ANCHOR_V22') is not domain:
                return False
            for fn, code, defaults, keywords, closure in function_rows:
                if fn.__code__ is not code or fn.__defaults__ is not defaults \
                        or fn.__kwdefaults__ is not keywords or fn.__closure__ is not closure:
                    return False
            if any(cell.cell_contents is not value for cell, value in fixed_cells):
                return False
            if not accounting_complete:
                return False
            if active_scope is not None and type(active_scope) is not _CapturedReviewScopeV22:
                return False
            if type(busy) is not bool or type(counts) is not dict or tuple(counts) != count_keys \
                    or any(type(value) is not int or value < 0 for value in counts.values()) \
                    or type(timings) is not dict or tuple(timings) != timing_keys:
                return False
            if any(type(row) is not dict or tuple(row) != ('calls', 'wall_ns', 'process_cpu_ns', 'thread_cpu_ns')
                    or any(type(value) is not int or value < 0 for value in row.values()) for row in timings.values()):
                return False
            if state is not None and (type(state) is not tuple or len(state) != 2
                    or state[1] is not expected_entry or type(expected_entry) is not tuple):
                return False
            return True
        except BaseException as error:
            own_primary = error
            raise
        finally:
            finish('own', own_started, own_primary)

    function_rows = (*function_rows, (own_ok, own_ok.__code__, own_ok.__defaults__,
        own_ok.__kwdefaults__, own_ok.__closure__))
    for fn in functions:
        for name, cell in zip(fn.__code__.co_freevars, fn.__closure__ or ()):
            if name == 'own_ok':
                fixed_cells.append((cell, own_ok))
    fixed_cells = tuple(fixed_cells)
    domain = (dispatch, scope_context, snapshot, clear_current, finish, own_ok, predispatch_fallback, record_problem)
    return domain


# Construction occurs only after this module's source-admitted definitions exist;
# no runtime caller supplies the initial seam bindings or the original Root basis.
from time import perf_counter_ns as _captured_wall_v22
from time import process_time_ns as _captured_process_v22
from time import thread_time_ns as _captured_thread_v22
from hedgehog import informational_source_v01 as _captured_info_v22
_CAPTURED_REVIEW_DOMAIN_V22 = _make_captured_review_domain_v22()
_CAPTURED_REVIEW_ANCHOR_V22 = _CAPTURED_REVIEW_DOMAIN_V22
_CAPTURED_REVIEW_CODES_V22 = tuple((fn, fn.__code__) for fn in _CAPTURED_REVIEW_DOMAIN_V22)
