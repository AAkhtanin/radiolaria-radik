"""Candidate controlled station profile; no provider or effect corridor."""

from dataclasses import asdict, dataclass
from functools import partial
import json
import secrets
from threading import Lock
import time

from hedgehog import action_commit_packet_v02 as action, context_packets as packets, work_execution_host_v01 as hosts
from . import effect_firewall_v01 as firewall
from .fractal_conditional_v01 import (
    _Budget, _Recorder, _parameter, _proof, _wire, digest, require, scope_for, validate_parent_returns,
)
from .fractal_runtime_v02 import _d4_child_slot_lifecycle
from .integrity_replay_v01 import canonical_json_bytes_v01
from . import station_domain_v01 as domain

PROFILE = domain.PROFILE
scoped_cell = partial(scope_for, profile=PROFILE)
FIELDS = ("delta", "inlet", "operation", "outlet")
LIMIT = 2 * domain.MAX_MILLI_VALUE * domain.SECONDS_PER_SAMPLE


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
class Request:
    task_id: str
    root_id: str
    goal: str
    criterion: str
    window: domain.Window
    supplement: domain.Reading | None = None


def _scalar(values):
    operation = values["operation"]
    if operation == 0:
        return values["delta"]
    if operation == 1:
        return domain.SECONDS_PER_SAMPLE * (values["inlet"] - values["outlet"])
    if operation == 2:
        return values["inlet"] - values["delta"]
    require(operation == 3, "station_operation")
    return abs(values["outlet"] - values["inlet"])


def _fields(records):
    return {row.parameter_name: row.value for row in records}


def station_execute_v01(invocation):
    return (_parameter("value", _scalar(_fields(invocation.inputs))),)


def station_input_check_v01(definition, inputs):
    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs,
        invocation_id=None, valid=not reasons, reason_codes=reasons)


def station_output_check_v01(definition, invocation, output):
    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    if not reasons and _fields(output) != {"value": _scalar(_fields(invocation.inputs))}:
        reasons = ("station_executor_output",)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=output,
        invocation_id=invocation.invocation_id, valid=not reasons, reason_codes=reasons)


class Worker:
    def __init__(self, session, request, now, ordinal):
        functions = (station_input_check_v01, station_output_check_v01, station_execute_v01)
        code = tuple(hosts.observe_local_capability_code_v01(function) for function in functions)

        def field(name):
            return firewall.build_capability_field_v01(name=name, value_type="INTEGER",
                required=True, consequential=False, minimum=-LIMIT, maximum=LIMIT)

        definition = firewall.build_capability_definition_v01(operation_id="native.station.interval_balance",
            version="v01", effect_kind="PURE", business_semantics=None, resource_refs=(),
            input_fields=tuple(map(field, FIELDS)), output_fields=(field("value"),),
            input_validator_ref=code[0].public_symbol, output_validator_ref=code[1].public_symbol,
            executor_ref=code[2].public_symbol,
            code_sha256s=tuple((item.public_symbol, item.source_sha256) for item in code))
        self.admission = hosts.admit_local_capability_v01(definition=definition,
            input_validator=functions[0], output_validator=functions[1], executor=functions[2],
            catalogue_revision=0, host_instance_ref="host:" + request.root_id)
        bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=now,
            seconds_per_tick=1, bridge_policy_version=PROFILE)
        snapshot = hosts.TrustedWorkSourceSnapshotV01((), bridge, now, PROFILE, request.task_id, ordinal)

        class Source:
            def read_current_v01(self):
                session.current()
                return snapshot

        self.request = request
        self.host = hosts.build_root_work_execution_host_v01(owning_root_id=request.root_id,
            registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=(self.admission,),
            packet_bindings=(), current_dependency_observations=(), logical_time_bridge=bridge, trusted_source=Source())

    @property
    def completed(self):
        return len(self.host.completed_work)

    def dispatch(self, cell, operation, *, inlet=0, outlet=0, delta=0):
        inputs = dict(operation=operation, inlet=inlet, outlet=outlet, delta=delta)
        invocation, result, _ = hosts.execute_admitted_pure_work_v01(self.host,
            admission_id=self.admission.admission_id, task_id=self.request.task_id, work_instance_id=cell.cell_id,
            inputs=tuple(_parameter(name, inputs[name]) for name in FIELDS),
            expected_revision=self.host.state_revision)
        require((invocation, result) in self.host.completed_work
            and not firewall.validate_capability_execution_result_v01(
                result, invocation, firewall.snapshot_admitted_capability_v01(self.admission)),
            "station_work_not_observed")
        return _fields(result.output)["value"], dict(invocation=_wire(invocation), result=_wire(result))


def _id(kind, data):
    return kind + ":" + digest([PROFILE, kind, data])


def _body(cell, value, receipts, children):
    from .fractal_conditional_v01 import identity, scope_wire

    body = dict(scope=scope_wire(cell), value=value, work_ids=receipts, children=children)
    return dict(body, return_id=identity("dcond-return", body, profile=PROFILE))


def _inputs(window):
    return ((window.previous_inventory, window.inventory), (window.inlet, window.outlet, window.check))


def _probe_packet(cell, proposal_ref, proposal, observed):
    def entry(text, kind):
        return packets.semantic_evidence_item(text, source="runtime_canonicalization",
            evidence_kind=kind, confidence_label="high")

    return packets.build_bounded_semantic_evidence_packet(
        packet_id=_id("station-bsep", [cell.cell_id, proposal_ref, observed]), source_refs=(),
        domain="SYNTHETIC_STATION_INFORMATION", source_role="orchestrator", target_role="architect",
        source_route_id=proposal["operation"], source_proposal_id=proposal_ref,
        source_context_packet_id=cell.cell_id, source_structured_rationale_ref=proposal["observes"],
        observed_semantic_facts=tuple(entry(canonical_json_bytes_v01({name: observed[name]}).decode("utf-8"),
            "observed_fact") for name in ("primary", "check", "unresolved")),
        missing_evidence=(entry("The local outlet observations do not establish an independent confirmation.", "missing_evidence"),),
        uncertainty_notes=(entry("An independent measurement may be unavailable for this interval.", "uncertainty"),),
        risk_boundary_notes=(entry("Only eligible synthetic observations are in scope.", "risk_boundary"),),
        rejected_action_routes=(entry("No device operation or outside notification is requested.", "rejected_route"),),
        required_approvals_or_conditions=(entry("The owning Root must admit the specific child source scope.", "approval_condition"),),
        authority_boundary_notes=(entry("The packet does not grant permission.", "authority_boundary"),),
        selected_vector_ids=("station_independent_outlet",), required_guards=("current_root",))


def _probe_obligation(window, cell, observed_ref, proposal_ref, proposal, packet):
    verified = packets.validate_bounded_semantic_evidence_packet(packet)
    require(verified["accepted"], "station_probe_packet:" + ",".join(verified["reasons"]))
    facts = packet["observed_semantic_facts"]
    require(len(facts) == 3, "station_probe_fact_count")
    observed = {}
    for fact, name in zip(facts, ("primary", "check", "unresolved"), strict=True):
        decoded = json.loads(fact["text"])
        require(type(decoded) is dict and set(decoded) == {name}, "station_probe_fact_shape")
        observed[name] = decoded[name]
    domain.check_probe(window, observed_ref, observed, proposal)
    require(packet["source_proposal_id"] == proposal_ref and packet["source_context_packet_id"] == cell.cell_id
        and packet["source_structured_rationale_ref"] == observed_ref
        and packet["source_route_id"] == proposal["operation"], "station_probe_packet_binding")
    return dict(proposal=proposal_ref, evidence_packet=packet["packet_id"], operation=proposal["operation"],
        scope=cell.cell_id, channel=proposal["channel"], tick=proposal["tick"])


def _run(session, request, meter, run_id, predecessor, retained, *, now, worker):
    window = request.window
    require(window.acquired_at <= now, "station_future_acquisition")
    supplement = request.supplement
    if supplement is not None:
        domain.validate_supplement(window, supplement, at=now)
    book = _Recorder(request, run_id, now, profile=PROFILE)
    session._trace = book.events
    a, b = _inputs(window)
    corroboration = []
    allowed_probe = dict(channel="portableOutlet", tick=window.tick,
        origin="lab-portable-outlet", body_sha256=None if supplement is None else digest(asdict(supplement)))
    delegated = None

    def gate(cell, reason, premise):
        session.current()
        decision = _proof(request.root_id, request.task_id, session.policy, _id("station-decision", [reason, premise]),
            dict(question=request.goal, station_premise=premise, observed_reason=reason), profile=PROFILE)
        return book.add("ROOT_CHECK", cell, dict(reason=reason, decision=decision))

    def use(parent, cell, operation, *, prior=None):
        retained_rows = []
        def admit():
            session.current()
            if cell.kind == "portable_outlet_check":
                require(parent.kind == "station_flow" and delegated is not None
                    and cell.observed_by_parent == delegated["obligation_event"]
                    and parent.cell_id == delegated["parent"]
                    and tuple(cell.source_hashes) == delegated["source_hashes"]
                    and set(cell.source_hashes) <= set(main.source_hashes), "station_probe_scope")
            else:
                require(set(cell.source_hashes) <= set(parent.source_hashes), "station_child_scope")
            if prior is None:
                meter.check(cell)
            observed = gate(parent, "station_scoped_child",
                dict(parent=parent.cell_id, child=cell.cell_id, sources=list(cell.source_hashes)))
            book.add("SLOT_ADMITTED", parent, dict(cell_id=cell.cell_id, root=observed))
            return cell

        def execute(actual):
            if prior is None:
                return operation(actual)
            session.current()
            require(list(actual.source_hashes) == prior["scope"]["source_hashes"], "station_retained_source")
            held = canonical_json_bytes_v01(prior)
            retained_rows.append((actual.cell_id, held))
            proof = gate(parent, "station_retained_inventory", dict(predecessor=predecessor, return_sha256=digest(prior)))
            book.terminal(actual, prior, retained=True, dependencies=(proof,))
            return prior

        def aggregate(_context, body):
            session.current()
            require(meter.active[-1] == parent.cell_id, "station_parent_active")
            validate_parent_returns(parent, (cell,), (body,), terminal_ledger=book.terminals,
                retained=tuple(retained_rows), profile=PROFILE)
            return body

        def accept(_context, body):
            edge, = validate_parent_returns(parent, (cell,), (body,), terminal_ledger=book.terminals,
                retained=tuple(retained_rows), profile=PROFILE)
            return dict(edge, consumption_event=book.consume(parent, cell, edge))
        return _d4_child_slot_lifecycle(admit_slot=admit, execute_cell=execute,
            aggregate_child=aggregate, accept_return=accept)

    def begin(cell):
        session.current()
        meter.start(cell)
        book.add("CELL_START", cell, meter.row())

    def finish(cell, value, receipts, children=()):
        actual = _body(cell, value, list(receipts), list(children))
        book.terminal(cell, actual, dependencies=(*receipts, *(edge["consumption_event"] for edge in children)))
        meter.release(cell)
        book.add("BUDGET_RELEASE", cell, meter.row())
        return actual

    def work(cell, operation, **kwargs):
        session.current()
        value, receipt = worker.dispatch(cell, operation, **kwargs)
        return value, book.add("WORK", cell, receipt)

    def inventory(cell):
        begin(cell)
        value, observed = work(cell, 0, delta=domain.storage_numerator(window))
        return finish(cell, value, (observed,))

    def inspect_portable(cell):
        begin(cell)
        if supplement is None:
            held = book.add("PROBE_UNAVAILABLE", cell, dict(channel="portableOutlet", tick=window.tick))
            return finish(cell, 0, (held,))
        domain.validate_supplement(window, supplement, at=now)
        held = book.add("PROBE_ACQUIRED", cell, dict(reading=asdict(supplement), request=cell.observed_by_parent))
        difference, measured = work(cell, 3, inlet=window.outlet.milli, outlet=supplement.milli)
        return finish(cell, int(difference < 80), (held, measured))

    def flow(cell):
        nonlocal delegated
        begin(cell)
        expected = domain.flow_numerator(window)
        value, observed = work(cell, 1, inlet=window.inlet.milli, outlet=window.outlet.milli)
        require(value == expected, "station_flow_work_value")
        need = domain.need_corroboration(window)
        children = []
        agrees = need is None and abs(window.check.milli-window.outlet.milli) < 80
        if need is not None:
            local = dict(primary=asdict(window.outlet), check=asdict(window.check), unresolved=need)
            held = book.add("LOCAL_OBSERVATION", cell, local, depends=(observed,))
            proposal = domain.proposed_probe(window, held, local)
            proposed = book.add("ORCHESTRATOR_PROPOSAL", cell, proposal, depends=(held,))
            packet = _probe_packet(cell, proposed, proposal, local)
            bsep = book.add("BSEP", cell, packet, depends=(proposed, held))
            obligation = _probe_obligation(window, cell, held, proposed, proposal, packet)
            declared = book.add("ARCHITECT_REQUIREMENT", cell, obligation, depends=(bsep, proposed))
            require((obligation["channel"], obligation["tick"]) == (allowed_probe["channel"], allowed_probe["tick"]),
                "station_probe_scope")
            candidates = (window.outlet,) if supplement is None else (window.outlet, supplement)
            if supplement is not None:
                domain.validate_supplement(window, supplement, at=now)
                require(allowed_probe["body_sha256"] == digest(asdict(supplement))
                    and allowed_probe["origin"] == supplement.origin, "station_probe_scope")
            hashes = tuple(digest(asdict(reading)) for reading in candidates)
            delegated = dict(obligation_event=declared, parent=cell.cell_id, source_hashes=hashes)
            probe_root = gate(cell, "station_probe_delegation", dict(intake=intake, permission=allowed_probe,
                obligation=declared, child_source_hashes=list(hashes)))
            book.add("PROBE_SCOPE_BOUND", cell, dict(approval=probe_root, permitted=allowed_probe),
                depends=(declared, intaked_root))
            child = scoped_cell(run_id, cell, 0, "portable_outlet_check", candidates, 1, declared)
            independence = use(cell, child, inspect_portable)
            children.append(independence)
            agrees = independence["value"] == 1
        corroboration.append(agrees)
        return finish(cell, value, (observed,), children)

    root_sources = (*a, *b) if supplement is None else (*a, *b, supplement)
    main = scoped_cell(run_id, None, 0, "station", root_sources, 4)
    intake = book.add("INTAKE", main, dict(window_sha256=domain.window_digest(window),
        predecessor=predecessor,
        supplemental_source_sha256=None if supplement is None else digest(asdict(supplement)), scenario_seconds=window.tick * domain.SECONDS_PER_SAMPLE, acquired_at=window.acquired_at))
    intaked_root = gate(main, "station_balance_goal", dict(intake=intake, goal=request.goal,
        criterion=request.criterion, allowed_probe=allowed_probe, sources=list(main.source_hashes)))
    begin(main)
    inventory_cell = scoped_cell(run_id, main, 0, "station_inventory", a, 1)
    flow_cell = scoped_cell(run_id, main, 1, "station_flow", b, 2)
    left = use(main, inventory_cell, inventory, prior=retained)
    right = use(main, flow_cell, flow)
    residual, observed = work(main, 2, inlet=right["value"], delta=left["value"])
    actual = finish(main, residual, (observed,), (left, right))
    outcome = domain.conclusion(residual, corroboration.pop())
    gate(main, "station_result", dict(result=actual["return_id"], conclusion=outcome))
    require(not meter.active, "station_budget_unsettled")
    book.add("CLOSED", main, meter.row())
    return dict(profile=PROFILE, task_id=request.task_id, root_id=request.root_id, run_id=run_id, observed_at=now,
        revision=len(session._records), predecessor=predecessor, policy=asdict(session.policy), window=_wire(window),
        goal=request.goal, criterion=request.criterion, supplement=_wire(supplement),
        result=actual, conclusion=outcome, unit="millikilograms_per_observation_interval",
        retained_inventory_sha256=None if retained is None else digest(retained),
        dispatched_cells=meter.started, usage=meter.previous+meter.started, provider_calls=0,
        native_work=worker.completed, events=book.events, native_graph=book.checked_manifest())


def _validate_policy(policy):
    require(type(policy) is Policy and all(type(n) is int for n in asdict(policy).values())
        and (policy.depth, policy.width, policy.cells, policy.parallelism) == (2, 2, 4, 3)
        and 4 <= policy.cumulative_cells <= 12 and 0 <= policy.revisions <= 2
        and 0 < policy.valid_from < policy.valid_to, "station_policy")


def validate_task(request, policy):
    require(type(request) is Request and all(type(value) is str and 0 < len(value) <= 512
        for value in (request.task_id, request.root_id, request.goal, request.criterion)), "station_request")
    _validate_policy(policy)
    domain.validate_window(request.window)


class Session:
    """In-process predecessor chain with two amendments and cumulative charging."""

    def __init__(self, request, policy):
        validate_task(request, policy)
        self._request = request
        self._policy = policy
        self._owner = secrets.token_hex(16)
        self._records = []
        self._trace = []
        self._revoked = False
        self._used = 0
        self._lock = Lock()

    @property
    def policy(self):
        return self._policy

    def current(self):
        require(not self._revoked and self.policy.valid_from <= int(time.time()) < self.policy.valid_to,
            "station_session_not_current")

    def revoke(self):
        self._revoked = True

    def run(self, revision=None):
        require(self._lock.acquire(blocking=False), "station_reentry")
        try:
            self.current()
            request = self._request
            old, retained = None, None
            if self._records:
                require(len(self._records) <= self.policy.revisions and type(revision) is domain.Window,
                    "station_revision_scope")
                domain.amendment(request.window, revision)
                old = digest(self._records[-1])
                retained, = (event["body"] for event in self._records[0]["events"]
                    if event["kind"] == "CELL_RETURN" and event["body"]["scope"]["kind"] == "station_inventory")
                request = Request(request.task_id, request.root_id, request.goal, request.criterion, revision, request.supplement)
            else:
                require(revision is None, "station_revision_before_initial")
            meter = self._meter()
            lineage = _id("station-session", [self._owner, request.task_id, request.root_id])
            run_id = _id("station-run", [lineage, len(self._records), old, domain.window_digest(request.window), _wire(request.supplement)])
            try:
                now = int(time.time())
                worker = Worker(self, request, now, len(self._records))
                record = _run(self, request, meter, run_id, old, retained, now=now, worker=worker)
                self.current()
            except BaseException:
                self._revoked = True
                raise
            finally:
                self._used += meter.started
            record["lineage"] = lineage
            self._request = request
            self._records.append(record)
            return _wire(record)
        finally:
            self._lock.release()


    def _meter(self):
        return _Budget(self.policy, self._used)


class _WorkReviewSession(Session):
    def __init__(self, request, policy, *, current, meter):
        super().__init__(request, policy)
        self._outer_current = current
        self._reserved_meter = meter

    def current(self):
        super().current()
        self._outer_current()

    def _meter(self):
        require(self._used == 0 and self.policy.revisions == 0, "station_work_review_fresh_scope")
        return self._reserved_meter

    def last_failure(self):
        return dict(error_class="StationRefusal", reason=None, events=self._trace)


class RecordedWorker:
    def __init__(self, request, events):
        self.request = request
        self.rows = iter(row["body"] for row in events if row["kind"] == "WORK")
        self.completed = 0

    def dispatch(self, cell, operation, *, inlet=0, outlet=0, delta=0):
        receipt = next(self.rows, None)
        require(type(receipt) is dict and set(receipt) == {"invocation", "result"}, "station_replay_receipt_missing")
        invocation, result = receipt["invocation"], receipt["result"]
        expected = dict(operation=operation, inlet=inlet, outlet=outlet, delta=delta)
        value = _scalar(expected)
        require((invocation["task_id"], invocation["owning_root_id"], invocation["work_instance_id"]) ==
            (self.request.task_id, self.request.root_id, cell.cell_id)
            and invocation["candidate_id"] is None and invocation["packet_id"] is None
            and {row["parameter_name"]: row["value"] for row in invocation["inputs"]} == expected
            and len(invocation["inputs"]) == len(expected)
            and (result["invocation_id"], result["admission_id"], result["outcome"]) ==
            (invocation["invocation_id"], invocation["admission_id"], "SUCCEEDED")
            and result["output"] == [_wire(_parameter("value", value))], "station_replay_work_binding")
        self.completed += 1
        return value, receipt


class RecordedContext:
    """Historical reconstruction has no live worker, host or current decision."""

    def __init__(self, policy, ordinal):
        self.policy = policy
        self._records = range(ordinal)

    def current(self):
        return None


def _window_from_plain(body):
    record = {**body}
    for name in ("previous_inventory", "inventory", "inlet", "outlet", "check"):
        record[name] = domain.Reading(**record[name])
    return domain.Window(**record)


def replay(records, *, expected_sha256):
    require(type(records) is tuple and 1 <= len(records) <= 3 and type(expected_sha256) is tuple
        and len(records) == len(expected_sha256), "station_replay_chain")
    prior, used, retained = None, 0, None
    for ordinal, (record, pinned) in enumerate(zip(records, expected_sha256, strict=True)):
        require(record["profile"] == PROFILE and digest(record) == pinned
            and record["revision"] == ordinal and record["predecessor"] == (None if prior is None else digest(prior)),
            "station_replay_identity")
        policy = Policy(**record["policy"])
        _validate_policy(policy)
        window = _window_from_plain(record["window"])
        supplement = None if record["supplement"] is None else domain.Reading(**record["supplement"])
        request = Request(record["task_id"], record["root_id"], record["goal"], record["criterion"], window, supplement)
        domain.validate_window(window)
        require(policy.valid_from <= record["observed_at"] < policy.valid_to
            and ordinal <= policy.revisions and type(record["lineage"]) is str, "station_replay_policy")
        if prior is not None:
            require(all(record[name] == prior[name] for name in ("policy", "task_id", "root_id", "lineage", "goal", "criterion", "supplement")),
                "station_replay_lineage")
            domain.amendment(_window_from_plain(prior["window"]), window)
        require(record["run_id"] == _id("station-run", [record["lineage"], ordinal,
            record["predecessor"], domain.window_digest(window), _wire(supplement)]), "station_replay_run")
        worker = RecordedWorker(request, record["events"])
        context = RecordedContext(policy, ordinal)
        meter = _Budget(policy, used)
        observed = _run(context, request, meter, record["run_id"], record["predecessor"], retained,
            now=record["observed_at"], worker=worker)
        observed["lineage"] = record["lineage"]
        require(canonical_json_bytes_v01(observed) == canonical_json_bytes_v01(record)
            and next(worker.rows, None) is None, "station_replay_graph")
        used += meter.started
        if prior is None:
            retained, = (row["body"] for row in record["events"]
                if row["kind"] == "CELL_RETURN" and row["body"]["scope"]["kind"] == "station_inventory")
        prior = record
    return dict(status="PASS", records=len(records), used_cells=used, created_authority=False)
