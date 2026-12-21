"""Bank-owned profile behind a fixed native PURE bridge for offline rehearsal."""

from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
import re
import time

from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, work_composition_v01 as work

from . import bank_tariff_exam as exam, pure_capability_work as inherited

ROOT = 'root:radik:bank'
MISSING = 'need:pure:bank-merchant-fee-i32-v01'
PROFILE = exam.PROFILE
CAPACITY = 2
_CURRENT = ContextVar('bank_tariff_app_placement', default=None)


def fields(*items):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=name, value_type=kind, value=value)
                 for name, kind, value in sorted(items))


def values(items):
    return {item.parameter_name: item.value for item in items}


def intake(invocation):
    scope = values(invocation.inputs)['bank_terms']
    decoded = json.loads(scope)
    exam.require(decoded['task'] == invocation.task_id and decoded['operation'] == MISSING, 'bank_tariff_intake_task')
    return fields(('bank_terms', 'TEXT', scope), ('gross_first', 'INTEGER', exam.EXAMPLES[0]))


def fee(invocation):
    owner = _CURRENT.get()
    exam.require(owner is not None and invocation.task_id == owner.task and invocation.owning_root_id == ROOT,
                 'bank_tariff_bridge_outside_live_host')
    arguments = values(invocation.inputs)
    placement = owner.current_placement(arguments['package_ref'], arguments['bank_terms'])
    gross = arguments['gross_minor']
    result, fuel = placement.guest.invoke(gross)
    owner.guest_runs.append((invocation.invocation_id, gross, result, fuel, placement.module_sha256))
    return fields(('gross_minor', 'INTEGER', gross), ('fee_minor', 'INTEGER', result))


def parent(invocation):
    arguments = values(invocation.inputs)
    first = arguments['gross_first'] - arguments['fee_first']
    second = arguments['gross_second'] - arguments['fee_second']
    return fields(('net_first', 'INTEGER', first), ('net_second', 'INTEGER', second))


def check_inputs(definition, inputs):
    errors = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    if not errors:
        try:
            for name, value in values(inputs).items():
                if name.startswith('gross'):
                    exam.gross(value)
                if name.startswith('fee'):
                    exam.require(type(value) is int and 0 <= value <= 50, 'bank_tariff_input_fee')
        except ValueError as error:
            errors = (str(error),)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs, invocation_id=None,
        valid=not errors, reason_codes=errors)


def check_outputs(definition, invocation, outputs):
    errors = firewall.validate_capability_values_v01(definition.output_fields, outputs)
    if not errors:
        if definition.operation_id.endswith('.bridge'):
            owner = _CURRENT.get()
            given = values(invocation.inputs)
            result = values(outputs)
            correct = owner is not None and result == dict(gross_minor=given['gross_minor'], fee_minor=exam.oracle(given['gross_minor']))
        elif definition.operation_id.endswith('.intake'):
            correct = outputs == intake(invocation)
        else:
            correct = outputs == parent(invocation)
        if not correct:
            errors = ('bank_tariff_checked_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=outputs,
        invocation_id=invocation.invocation_id, valid=not errors, reason_codes=errors)


def admission(name, inputs, outputs, callback, host, *, validators=(check_inputs, check_outputs)):
    input_check, output_check = validators
    code = tuple(hosts.observe_local_capability_code_v01(fn) for fn in (*validators, callback))
    def shape(items):
        return tuple(firewall.build_capability_field_v01(name=key, value_type=kind, required=True,
                         consequential=False) for key, kind in sorted(items))
    definition = firewall.build_capability_definition_v01(operation_id='radik.bank.tariff.' + name, version='v01',
        effect_kind='PURE', business_semantics=None, input_fields=shape(inputs), output_fields=shape(outputs),
        resource_refs=(), input_validator_ref=code[0].public_symbol, output_validator_ref=code[1].public_symbol,
        executor_ref=code[2].public_symbol, code_sha256s=tuple((item.public_symbol, item.source_sha256) for item in code))
    return hosts.admit_local_capability_v01(definition=definition, input_validator=input_check,
        output_validator=output_check, executor=callback, catalogue_revision=0, host_instance_ref=host)


def item(identifier, definition, inputs, depends=()):
    return work.WorkItemV01(identifier, definition, ROOT, tuple(inputs), (), tuple(depends), None, None)


@dataclass(frozen=True)
class AppPlacement:
    package_ref: str
    module_sha256: str
    contract_sha256: str
    host: object
    witness: str
    guest: exam.ClosedIntegerModule


class BankPreview:
    """A current application placement joined to one actual native Host and Work task."""

    def __init__(self, task, world, what, how):
        exam.require(re.fullmatch('radik-task:[0-9a-f]{32}', task) and re.fullmatch('portable:[0-9a-f]{32}', world),
                     'bank_tariff_identifiers')
        self.task = task
        self.contract = exam.sha(exam.canonical(exam.contract()))
        self.public = (what, how)
        self.scope = exam.canonical(dict(task=task, world=world, host='host:'+task, operation=MISSING,
            what_sha256=exam.sha(what.encode('ascii')), how_sha256=exam.sha(how.encode('ascii')),
            terms=exam.TERMS, contract_sha256=self.contract, authorship='CONTROLLED_FIXTURE_ONLY')).decode('ascii')
        self.host_ref = 'host:' + task
        self.submissions = []
        self.guest_runs = []
        self.placement = None
        self.author_requests = []
        baseline = admission('intake', (('bank_terms','TEXT'),),
            (('bank_terms','TEXT'),('gross_first','INTEGER')), intake, self.host_ref)
        self.bridge = admission('bridge', (('bank_terms','TEXT'),('gross_minor','INTEGER'),('package_ref','REFERENCE')),
            (('gross_minor','INTEGER'),('fee_minor','INTEGER')), fee, self.host_ref)
        self.consumer = admission('parent', tuple((name,'INTEGER') for name in ('gross_first','gross_second','fee_first','fee_second')),
            (('net_first','INTEGER'),('net_second','INTEGER')), parent, self.host_ref)
        catalogue = (baseline, self.bridge, self.consumer)
        now = int(time.time())
        goal = what.removesuffix("\n")
        source = inherited.source_context(task, now, growth=dict(goal=goal, bank_terms_sha256=exam.sha(self.scope.encode())))
        stamp = lambda tick: datetime.fromtimestamp(tick, timezone.utc).isoformat()
        semantic = abi.build_kernel_artifact_v01(abi_version='v1.0', artifact_id='semantic:'+task,
            artifact_type='SemanticArchitectProposal', schema_version='v1', transaction_id='transaction:'+task,
            owner_root_id=ROOT, source_component='radik:bank:controlled_intake', authority_class='ADVISORY',
            lifecycle_state='PROPOSED', payload=dict(operation=MISSING, bank_terms=self.scope, provider_calls=0),
            trace_refs=('intent:'+task,), parent_refs=(source.bsep_packet['packet_id'],),
            time_envelope=dict(pt_created_at=stamp(now), kt_asof=stamp(now), et_observed_at=None,
                ct_session_anchor=task, ttl_seconds=60, freshness_class='static', valid_from=stamp(now), valid_to=stamp(now+60)))
        self.common = dict(catalogue=catalogue, source_context=source, semantic_proposal=semantic)
        initial_items = (
            item('bank-intake', baseline.definition.definition_id, (inherited.literal('bank_terms','TEXT',self.scope),)),
            item('fee-missing', MISSING, (work.WorkInputBindingV01('gross_minor',
                work.WorkOutputBindingV01('bank-intake','gross_first','INTEGER')),), ('bank-intake',)),
        )
        candidate = work.build_work_program_candidate_v01(task_id=task, previous_revision_id=None,
            intent_ref='intent:'+task, bsep_ref=source.bsep_packet['packet_id'], semantic_proposal_ref=semantic.artifact_id,
            catalogue_revision=0, budget=work.WorkBudgetV01(4,0,0,4,1), items=initial_items, trigger_evidence_refs=(), **self.common)
        program = work.materialize_work_program_v01(candidate, **self.common)
        policy = work.build_work_task_policy_v01(candidate, **self.common, host_instance_ref=self.host_ref,
            definition_ids=tuple(sorted([*(cap.definition.definition_id for cap in catalogue), MISSING])), resource_refs=())
        bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0, seconds_per_tick=1,
                                                    bridge_policy_version='radik.bank.training_preview.v01')
        class Source:
            def read_current_v01(self):
                tick = int(time.time())
                exam.require(now <= tick < now + 60, 'bank_tariff_control_context_closed')
                return hosts.TrustedWorkSourceSnapshotV01((), bridge, tick, 'radik:bank:current_preview', task, 1)
        self.host = hosts.build_root_work_execution_host_v01(owning_root_id=ROOT,
            registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=catalogue, packet_bindings=(),
            current_dependency_observations=(), logical_time_bridge=bridge, trusted_source=Source(), task_policies=(policy,))
        context = work.enroll_work_program_v01(self.host, program, **self.common, expected_revision=self.host.state_revision)
        self.initial = work.advance_work_program_v01(program, **self.common, host_map={ROOT:self.host}, continuation_context=context)
        sealed = {record.work_id:record for record in self.initial.results}
        missing, observed = sealed['fee-missing'], sealed['bank-intake']
        exam.require(self.initial.status=='NEEDS_CAPABILITY' and missing.status=='NEEDS_CAPABILITY'
            and missing.reasons==('work_unknown_capability',) and missing.invocation is None and missing.result is None
            and observed.status=='COMPLETED' and values(observed.result.output)==dict(bank_terms=self.scope, gross_first=exam.EXAMPLES[0]),
            'bank_tariff_native_cold_need')
        self.cold = dict(**json.loads(self.scope), revision=candidate.revision_id, native_status=self.initial.status,
            native_reason=missing.reasons[0], intake_result=observed.result.result_id, source_revision=1)
        try:
            work.build_pure_need_permission_v01(program, **self.common, work_id='fee-missing',
                                               memory_scope='memory:radik:bank:tariff')
        except ValueError as error:
            exam.require(error.args==('pure_permission_missing_item',),'bank_tariff_unexpected_native_refusal')
            self.cold['specialized_native_permission']=error.args[0]
        else:
            raise ValueError('bank_tariff_native_gap_no_longer_applies')
        self.cold_bytes = exam.canonical(self.cold)
        self.native_catalogue = self.host.admitted_catalogue

    def context(self):
        return work.work_continuation_context_v01(self.host, task_id=self.task, expected_revision=self.host.state_revision)

    def request_fixture(self):
        exam.require(self.placement is None and len(self.author_requests)==len(self.submissions)
            and len(self.submissions)<CAPACITY and self.host.admitted_catalogue==self.native_catalogue,
            'bank_tariff_author_request_closed')
        exam.require(work.inspect_work_continuation_outcome_v01(self.context())==self.initial,
                     'bank_tariff_need_no_longer_current')
        prior = self.submissions[-1]['receipt'] if self.submissions else None
        body = dict(kind='CONTROLLED_FIXTURE_NO_MODEL', task=self.task, need_sha256=exam.sha(self.cold_bytes),
                    ordinal=len(self.submissions)+1, what=self.public[0], how=self.public[1], profile=PROFILE,
                    prior_diagnostic=dict(reason=prior['failure'], gross_minor=prior['first_mismatch'][0]) if prior else None)
        body['request_id'] = 'author-request:'+exam.sha(exam.canonical(body))
        self.author_requests.append(exam.canonical(body))
        return body

    def submit_fixture(self, request, source):
        exam.require(len(self.author_requests)==len(self.submissions)+1 and self.author_requests[-1]==exam.canonical(request),
                     'bank_tariff_request_replay_or_mismatch')
        exam.require(self.placement is None and len(self.submissions)<CAPACITY
            and all(row['receipt']['source_sha256']!=exam.sha(source) for row in self.submissions),
            'bank_tariff_duplicate_or_closed_submission')
        result = exam.examine(source)
        receipt = result.receipt()
        self.submissions.append(dict(request=request['request_id'], receipt=receipt, source_origin='CONTROLLED_FIXTURE'))
        if result.admitted:
            module = exam.ClosedIntegerModule(result.wasm, source_format='wasm')
            material = dict(profile=PROFILE, contract=self.contract, module=receipt['module_sha256'],
                source=receipt['source_sha256'], need=exam.sha(self.cold_bytes), outputs=receipt['outputs_sha256'])
            exam.require(result.contract_sha256==self.contract and exam.sha(module.wasm)==receipt['module_sha256'],
                         'bank_tariff_placement_exact_bytes')
            reference = 'bank-tariff:'+exam.sha(exam.canonical(material))
            self.placement = AppPlacement(reference, receipt['module_sha256'], self.contract, self.host, self.scope, module)
        return receipt, result.wasm

    def current_placement(self, reference, scope, *, contract=None, module_sha256=None):
        actual = self.placement
        exam.require(actual is not None and actual.host is self.host and actual.package_ref==reference
            and actual.witness==scope==self.scope and exam.canonical(self.cold)==self.cold_bytes
            and actual.contract_sha256==self.contract==exam.sha(exam.canonical(exam.contract()))
            and (contract is None or contract==actual.contract_sha256)
            and actual.module_sha256==exam.sha(actual.guest.wasm)
            and (module_sha256 is None or module_sha256==actual.module_sha256)
            and self.host.admitted_catalogue==self.native_catalogue,'bank_tariff_incompatible_app_placement')
        return actual

    def continue_preview(self):
        actual = self.current_placement(self.placement.package_ref, self.scope)
        previous = self.initial.program.candidate.revision_id
        trigger = work.build_work_revision_trigger_v01(self.context(), work_id='bank-intake', output_field='bank_terms')
        def guest(name, gross):
            return item(name,self.bridge.definition.definition_id, (
                work.WorkInputBindingV01('bank_terms',trigger.output), inherited.literal('gross_minor','INTEGER',gross),
                inherited.literal('package_ref','REFERENCE',actual.package_ref)))
        binding = lambda name, source, key: work.WorkInputBindingV01(name,work.WorkOutputBindingV01(source,key,'INTEGER'))
        consumer = item('bank-parent',self.consumer.definition.definition_id,(
            binding('gross_first','fee-first','gross_minor'),binding('fee_first','fee-first','fee_minor'),
            binding('gross_second','fee-second','gross_minor'),binding('fee_second','fee-second','fee_minor')),('fee-first','fee-second'))
        revised = work.revise_work_program_v01(self.context(), previous_revision_id=previous, trigger=trigger,
            items=(guest('fee-first',exam.EXAMPLES[0]), guest('fee-second',exam.EXAMPLES[1]), consumer),
            budget=work.WorkBudgetV01(3,0,0,3,0), **self.common)
        exam.require(revised.status=='ACTIVE','bank_tariff_work_revision_refused')
        token = _CURRENT.set(self)
        try:
            final = work.advance_work_program_v01(revised.program, **self.common, host_map={ROOT:self.host},
                                                  continuation_context=self.context())
        finally:
            _CURRENT.reset(token)
        exam.require(final.status=='COMPLETED' and work.validate_work_continuation_outcome_v01(final,
            context=self.context(), **self.common)==(True,()),'bank_tariff_native_result')
        rows = {record.work_id:record for record in final.results}
        parent_result = rows['bank-parent']
        joins = {reference.source_artifact_id for reference in parent_result.consumed_fields}
        exam.require(joins=={rows[key].result.result_id for key in ('fee-first','fee-second')}
            and len(parent_result.consumed_fields)==4 and len(self.guest_runs)==2,'bank_tariff_native_parent_edge')
        history=work.inspect_work_task_history_v01(self.context())
        exam.require(len(history)==2 and history[0][0]==self.initial.program and history[0][1]==self.initial.results,
                     'bank_tariff_same_task_history')
        exam.require(self.host.admitted_catalogue==self.native_catalogue,'bank_tariff_native_catalogue_mutation')
        return dict(placement='APPLICATION_OWNED_MODULE_UNDER_EXISTING_NATIVE_PURE_BRIDGE', native_catalogue_install=False,
                    task=self.task, host=self.host_ref, previous_revision=previous, revision=final.program.candidate.revision_id,
                    trigger=inherited.plain(trigger), parent_consumed=inherited.plain(parent_result.consumed_fields),
                    parent_result_id=parent_result.result.result_id, module_sha256=actual.module_sha256,
                    bank_parent=values(parent_result.result.output), fee_results={k:values(rows[k].result.output)
                                              for k in ('fee-first','fee-second')}, guest_runs=self.guest_runs,
                    fee_result_ids={k:rows[k].result.result_id for k in ('fee-first','fee-second')},
                    net_preview_only=True, native_host_reused=True, provider_attempts=0, business_effects=0)
