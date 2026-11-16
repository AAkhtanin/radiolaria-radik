"""Finite informational note composed by native Work from current receipts.

Upstream validators retain live custody. This module consumes exact accepted
values; a report, signature or copied JSON never creates that custody.
"""
import hashlib
import json
import time
from dataclasses import dataclass

from hedgehog import action_commit_packet_v02 as action
from hedgehog import work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall
from hedgehog.kernel import execution_mode_router_v01 as router
from hedgehog.kernel import work_composition_v01 as work
from . import native_authority as authority

KINDS = ('document', 'peer', 'pure', 'retained_child')
require = authority.require


def decode(raw):
    require(type(raw) is str and len(raw.encode()) <= 262144, 'stage08_composition_input_bound')
    return json.loads(raw)


def checked_input(kind, raw):
    value = decode(raw)
    require(type(value) is dict and set(value) == {'kind', 'result_id', 'sha256', 'value'}
        and value['kind'] == kind and type(value['result_id']) is str and value['result_id']
        and value['sha256'] == authority.digest(value['value']), 'stage08_composition_input_binding')
    if kind == 'document':
        require(type(value['value']) is str and value['value'], 'stage08_document_content')
    elif kind == 'peer':
        row = value['value']
        require(type(row) is dict and row.get('state') == 'COST_CLARIFIED'
            and row.get('currency') == 'USD' and type(row.get('total_price')) is int
            and type(row.get('support_calls')) is int and type(row.get('support_cost')) is int
            and row['total_price'] == row['base_price'] + row['support_cost'], 'stage08_peer_material')
    elif kind == 'pure':
        row = value['value']
        require(type(row) is dict and type(row.get('label')) is str
            and type(row.get('encoded')) is int and 0 <= row['encoded'] <= 255
            and row['label'] == 'SHELF-%02d-BIN-%02d' % (row['encoded'] // 16, row['encoded'] % 16),
            'stage08_archive_material')
    else:
        require(type(value['value']) is dict and value['value'], 'stage08_retained_child_material')
    return value


def render(inputs):
    rows = {kind: checked_input(kind, inputs[kind]) for kind in KINDS}
    peer, pure = rows['peer']['value'], rows['pure']['value']
    # This formatting occurs inside the admitted executor. The caller never
    # supplies an expected final note as a replacement for actual Work output.
    content = (rows['document']['value'].rstrip() + '\n\n'
        + 'Current independent support condition\n'
        + 'Service Rowan: %d support calls; support cost %d USD; total %d USD.\n' %
            (peer['support_calls'], peer['support_cost'], peer['total_price'])
        + 'Archive label: ' + pure['label'] + '.\n'
        + 'Retained neighbor evidence: ' + rows['retained_child']['result_id'] + '.\n')
    return dict(content=content, input_bindings={kind: {key: rows[kind][key]
        for key in ('result_id', 'sha256')} for kind in KINDS})


def validate_inputs(definition, inputs):
    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    if not reasons:
        values = authority.values(inputs)
        try:
            if len(values) == 1:
                kind = next(iter(values)); checked_input(kind, values[kind])
            else:
                require(set(values) == set(KINDS), 'stage08_composition_fields')
                render(values)
        except (ValueError, TypeError, KeyError):
            reasons = ('stage08_composition_invalid_input',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs,
        invocation_id=None, valid=not reasons, reason_codes=reasons)


def execute_receipt(invocation):
    values = authority.values(invocation.inputs)
    kind = next(iter(values)); checked_input(kind, values[kind])
    return authority.records({kind: ('TEXT', values[kind])})


def execute_note(invocation):
    value = render(authority.values(invocation.inputs))
    return authority.records(dict(content=('TEXT', value['content']),
        bindings=('TEXT', authority.canonical(value['input_bindings']).decode())))


def validate_outputs(definition, invocation, output):
    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    expected = execute_receipt(invocation) if len(invocation.inputs) == 1 else execute_note(invocation)
    if not reasons and output != expected:
        reasons = ('stage08_composition_output_mismatch',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=output,
        invocation_id=invocation.invocation_id, valid=not reasons, reason_codes=reasons)


def admit(kind, host_ref):
    executor = execute_note if kind == 'note' else execute_receipt
    callbacks = (validate_inputs, validate_outputs, executor)
    observed = tuple(hosts.observe_local_capability_code_v01(fn) for fn in callbacks)
    def field(name):
        return firewall.build_capability_field_v01(name=name, value_type='TEXT', required=True,
            consequential=False)
    definition = firewall.build_capability_definition_v01(operation_id='radik.stage08.' + kind,
        version='v01', effect_kind='PURE', business_semantics=None,
        input_fields=tuple(field(name) for name in (KINDS if kind == 'note' else (kind,))),
        output_fields=tuple(field(name) for name in (('content', 'bindings') if kind == 'note' else (kind,))),
        resource_refs=(), input_validator_ref=observed[0].public_symbol,
        output_validator_ref=observed[1].public_symbol, executor_ref=observed[2].public_symbol,
        code_sha256s=tuple((row.public_symbol, row.source_sha256) for row in observed))
    return hosts.admit_local_capability_v01(definition=definition, input_validator=validate_inputs,
        output_validator=validate_outputs, executor=executor, catalogue_revision=0, host_instance_ref=host_ref)


@dataclass
class CurrentComposition:
    program: object
    results: tuple
    common: dict
    host: object
    root_id: str
    bindings: dict
    current_reader: object
    baseline: object
    valid_to: int

    def validate(self):
        require(int(time.time()) < self.valid_to and self.current_reader() == self.baseline,
            'stage08_composition_currentness')
        valid, reasons = work.validate_work_program_result_v01(self.program, self.results,
            **self.common, host_map={self.root_id: self.host})
        require(valid and not reasons, 'stage08_composition_native_result')
        rows = {row.work_id: row for row in self.results}
        require(set(rows) == {*KINDS, 'note'} and all(row.status == 'COMPLETED' for row in rows.values()),
            'stage08_composition_required_child')
        note = rows['note']
        for kind in KINDS:
            child = rows[kind]
            expected = authority.canonical(self.bindings[kind]).decode()
            require(authority.values(child.invocation.inputs)[kind] == expected
                and authority.values(child.result.output)[kind] == expected
                and authority.values(note.invocation.inputs)[kind] == expected
                and any(row.source_artifact_id == child.result.result_id and row.output_field == '/' + kind
                    for row in note.consumed_fields), 'stage08_composition_actual_consumption')
        expected = render(authority.values(note.invocation.inputs))
        actual = authority.values(note.result.output)
        require(actual['content'] == expected['content']
            and json.loads(actual['bindings']) == expected['input_bindings'], 'stage08_composition_final_bytes')
        return dict(content=actual['content'], input_bindings=expected['input_bindings'],
            work_result_id=note.result.result_id)

    def witness(self):
        output = self.validate()
        return dict(program=authority.plain(self.program), results=authority.plain(self.results),
            source_context=authority.plain(self.common['source_context']),
            semantic_proposal=authority.plain(self.common['semantic_proposal']),
            admissions=[authority.plain(firewall.snapshot_admitted_capability_v01(row))
                for row in self.common['catalogue']], output=output, source_binding=self.baseline,
            actual_work_attempts=authority.plain(self.host.work_attempts), provider_calls=0,
            effect_calls=0, validity_utc=self.valid_to)


LEGACY_ISSUANCE = 'radik.stage08.composition_issuance.v01'
CURRENT_ISSUANCE = 'radik.stage08.composition_issuance.v02'
INFORMATIONAL_ISSUANCE = 'radik.stage08.composition_issuance.v03'


def compose(*, task_id, root_id, source_context, bindings, current_reader, evidence_sink,
        issuance_profile=LEGACY_ISSUANCE, issuer_valid_to=None):
    require(set(bindings) == set(KINDS), 'stage08_composition_bindings')
    raw = {kind: authority.canonical(bindings[kind]).decode() for kind in KINDS}
    for kind in KINDS:
        checked_input(kind, raw[kind])
    baseline = current_reader()
    now = int(time.time())
    require(issuance_profile in (LEGACY_ISSUANCE, CURRENT_ISSUANCE, INFORMATIONAL_ISSUANCE), 'stage08_composition_issuance_profile')
    if issuance_profile in (CURRENT_ISSUANCE, INFORMATIONAL_ISSUANCE):
        require(type(issuer_valid_to) is int and now < issuer_valid_to, 'stage08_composition_current_issuer_required')
        # Informational Work is bounded by its real content/Work issuers. A
        # later effect requires a distinct fresh peer-use and final Root.
        valid_to = issuer_valid_to if issuance_profile == INFORMATIONAL_ISSUANCE else min(now + 450, issuer_valid_to)
    else:
        require(issuer_valid_to is None, 'stage08_composition_legacy_issuance')
        valid_to = now + 45
    lifetime = valid_to - now
    require(router.validate_execution_mode_source_context_v01(source_context).validation_status == 'PASS',
        'stage08_composition_source_context')
    catalogue = tuple(admit(kind, 'host:stage08:' + task_id) for kind in (*KINDS, 'note'))
    caps = dict(zip((*KINDS, 'note'), catalogue))
    bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=now, seconds_per_tick=1,
        bridge_policy_version='radik.stage08.actual_utc.v01')
    snapshot = hosts.TrustedWorkSourceSnapshotV01((), bridge, now, 'radik:stage08:utc', task_id, 0)
    class Source:
        def read_current_v01(self):
            require(int(time.time()) < valid_to and current_reader() == baseline,
                'stage08_composition_current_source')
            return snapshot
    host = hosts.build_root_work_execution_host_v01(owning_root_id=root_id,
        registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=catalogue,
        packet_bindings=(), current_dependency_observations=(), logical_time_bridge=bridge, trusted_source=Source())
    proposal = abi.build_kernel_artifact_v01(abi_version='v1.0', artifact_id='stage08:semantic:' + authority.digest(bindings),
        artifact_type='SemanticArchitectProposal', schema_version='v1', transaction_id='transaction:' + task_id,
        owner_root_id=root_id, source_component='radik:stage08:finite_composition', authority_class='ADVISORY',
        lifecycle_state='PROPOSED', payload=dict(input_bindings=bindings, source_binding=baseline),
        trace_refs=(task_id, 'intent:stage08:' + task_id), parent_refs=(source_context.bsep_packet['packet_id'],),
        time_envelope=dict(pt_created_at=authority.stamp(now), kt_asof=authority.stamp(now), et_observed_at=None,
            ct_session_anchor=task_id, ttl_seconds=lifetime, freshness_class='static',
            valid_from=authority.stamp(now), valid_to=authority.stamp(valid_to)))
    common = dict(catalogue=catalogue, source_context=source_context, semantic_proposal=proposal)
    items = tuple(work.WorkItemV01(kind, caps[kind].definition.definition_id, root_id,
        (work.WorkInputBindingV01(kind, work.WorkLiteralV01(authority.records({kind: ('TEXT', raw[kind])})[0])),),
        (), (), None, None) for kind in KINDS)
    note = work.WorkItemV01('note', caps['note'].definition.definition_id, root_id,
        tuple(work.WorkInputBindingV01(kind, work.WorkOutputBindingV01(kind, kind, 'TEXT')) for kind in KINDS),
        (), KINDS, None, None)
    candidate = work.build_work_program_candidate_v01(task_id=task_id, previous_revision_id=None,
        intent_ref='intent:stage08:' + task_id, bsep_ref=source_context.bsep_packet['packet_id'],
        semantic_proposal_ref=proposal.artifact_id, catalogue_revision=0,
        budget=work.WorkBudgetV01(5, 0, 0, 5, 0), items=(*items, note), trigger_evidence_refs=(), **common)
    program = work.materialize_work_program_v01(candidate, **common)
    review = authority.root_review(candidate.revision_id, dict(bindings=bindings, current=baseline),
        dict(current_inputs=current_reader() == baseline, finite_pure=True), now,
        transaction_id='transaction:' + task_id, owning_root_id=root_id,
        topology_ref=program.topology_artifact.artifact_id)
    require(review[2].decision == 'ACCEPT', 'stage08_composition_pre_root')
    if issuance_profile in (CURRENT_ISSUANCE, INFORMATIONAL_ISSUANCE):
        evidence_sink('composition_fresh_issuance', dict(profile=issuance_profile, issued_at=now,
            local_maximum_seconds=None if issuance_profile == INFORMATIONAL_ISSUANCE else 450,
            issuer_valid_to=issuer_valid_to, effective_valid_to=valid_to))
    evidence_sink('composition_pre_root', authority.root_plain(review))
    results = work.advance_work_program_v01(program, **common, host_map={root_id: host})
    retained = CurrentComposition(program, results, common, host, root_id, bindings, current_reader, baseline, valid_to)
    evidence_sink('composition_actual', retained.witness())
    return retained
