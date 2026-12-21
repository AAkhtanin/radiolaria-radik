"""One bank task, an observed missing Work item and a bounded native PURE installation."""
from dataclasses import replace
from datetime import datetime, timezone
import time

from hedgehog import action_commit_packet_v02 as action, capability_admission_v01 as pure
from hedgehog import work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, work_composition_v01 as work
from . import bank_tariff_exam as exam, bank_tariff_work as common, pure_capability_work as inherited
from . import native_authority

ROOT = common.ROOT
from .bank_tariff_case import GOAL, TOPIC
literal = inherited.literal
plain = inherited.plain
require = exam.require


def lookup(host, package, need, terms_sha256, module_sha256):
    require(need.permission.terms_sha256 == terms_sha256 and package.wasm_sha256 == module_sha256,
            'bank_warm_terms_or_module_changed')
    pure.validate_admitted_pure_package_v01(package, host=host, need=need)
    entry, = (entry for entry in host.admitted_catalogue if entry is package.native_admission)
    match, = (r for r in host.pure_need_resolutions if r.need == need and r.admission_id == entry.admission_id)
    require(match.package_id == package.package_id, 'bank_warm_membership')
    return match


def native_origins(build):
    prefix = 'review/stage08_full_minimal_stand_passage/v01/native_runtime/'
    result = {}
    import hashlib, json
    from pathlib import Path
    pins = json.loads(build.manifest_bytes)['pins']
    for module in (pure, hosts, work, pure.worker):
        logical = prefix + module.__name__.replace('.', '/') + '.py'
        path = build.code_root / logical
        require(Path(module.__file__) == path and module.__spec__.origin == str(path)
                and module.__loader__.raw == path.read_bytes()
                and hashlib.sha256(module.__loader__.raw).hexdigest() == pins[logical],
                'bank_native_loaded_source')
        result[module.__name__] = dict(path=logical, sha256=pins[logical])
    return result


class Preview:
    def __init__(self, task, binding, current, until, *, sale_gross=None, sale_parent=None, sale_root=None):
        self.root=ROOT if sale_gross is None else sale_root
        require(self.root==ROOT if sale_gross is None else self.root==binding['bank']=='root:radik:game_bank','bank_preview_owning_root')
        self.task, self.binding, self.current, self.until = task, binding, current, until
        rate = binding['terms']['rate_bps'] if sale_gross is not None else 200
        self.oracle = tuple(exam.oracle(x,rate) for x in range(1, 8001))
        self.terms = inherited.digest(dict(binding=binding, contract=exam.contract(rate)))
        contract = dict(contract_version=pure.BOUNDED_CONTRACT, work_id='fee-first',
                        oracle_sha256=inherited.digest(self.oracle), terms_sha256=self.terms)
        now = int(time.time())
        self.check()
        source = inherited.source_context(task, now, growth=dict(goal=GOAL, binding=binding))
        self.scope = exam.canonical(dict(task=task, operation=common.MISSING, binding=binding,
                                         terms=self.terms)).decode()
        stamp = lambda tick: datetime.fromtimestamp(tick, timezone.utc).isoformat()
        proposal = abi.build_kernel_artifact_v01(abi_version='v1.0', artifact_id='semantic:'+task,
            artifact_type='SemanticArchitectProposal', schema_version='v1', transaction_id='transaction:'+task,
            owner_root_id=self.root, source_component='radik:bank:tariff_intake', authority_class='ADVISORY',
            lifecycle_state='PROPOSED', payload=dict(pure_need=contract, terms=self.scope),
            trace_refs=('intent:'+task,), parent_refs=(source.bsep_packet['packet_id'],),
            time_envelope=dict(pt_created_at=stamp(now), kt_asof=stamp(now), et_observed_at=None,
                ct_session_anchor=task, ttl_seconds=until-now, freshness_class='static',
                valid_from=stamp(now), valid_to=stamp(until)))
        host_ref = 'host:'+self.root
        base = common.admission('intake', (('bank_terms','TEXT'),),
            (('bank_terms','TEXT'),('gross_first','INTEGER')), common.intake, host_ref)
        self.consumer = common.admission('parent', tuple((n,'INTEGER') for n in
            ('gross_first','gross_second','fee_first','fee_second')), (('net_first','INTEGER'),('net_second','INTEGER')),
            common.parent, host_ref)
        catalogue = (base, self.consumer)
        self.common = dict(catalogue=catalogue, source_context=source, semantic_proposal=proposal)
        items = (common.item('bank-intake',base.definition.definition_id,(literal('bank_terms','TEXT',self.scope),)),
                 common.item('fee-first',pure.BOUNDED_MISSING,(self.edge('value','bank-intake','gross_first'),),('bank-intake',)))
        if sale_gross is not None:
            exam.gross(sale_gross)
            self.consumer=sale_parent
            catalogue=(sale_parent,)
            self.common=dict(self.common,catalogue=catalogue)
            items=(replace(common.item('fee-first',pure.BOUNDED_MISSING,(literal('value','INTEGER',sale_gross),)),owning_root_id=self.root),)
        candidate = work.build_work_program_candidate_v01(task_id=task, previous_revision_id=None,
            intent_ref='intent:'+task, bsep_ref=source.bsep_packet['packet_id'], semantic_proposal_ref=proposal.artifact_id,
            catalogue_revision=0, budget=work.WorkBudgetV01(4,0,0,4,1),items=items,trigger_evidence_refs=(),**self.common)
        program = work.materialize_work_program_v01(candidate,**self.common)
        policy = work.build_work_task_policy_v01(candidate,**self.common,host_instance_ref=host_ref,
            definition_ids=tuple(sorted([cap.definition.definition_id for cap in catalogue]+[pure.BOUNDED_MISSING])),resource_refs=())
        permission = work.build_bounded_integer_permission_v02(program,**self.common,work_id='fee-first',
            memory_scope='memory:bank:'+task,terms_sha256=self.terms,oracle_sha256=contract['oracle_sha256'])
        self.bsep = source.bsep_packet['packet_id']
        self.root_decisions = [self.review('authorize_bounded_fee_need', plain(permission))]
        bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                      bridge_policy_version='radik.bank.utc.v02')
        check = self.check
        class Source:
            def read_current_v01(self):
                check()
                tick = int(time.time())
                return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:bank:current_preview',task,tick)
        self.host = hosts.build_root_work_execution_host_v01(owning_root_id=self.root,
            registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=catalogue,packet_bindings=(),
            current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),
            task_policies=(policy,),pure_need_permissions=(permission,))
        ctx=work.enroll_work_program_v01(self.host,program,**self.common,expected_revision=self.host.state_revision)
        self.initial=work.advance_work_program_v01(program,**self.common,host_map={self.root:self.host},continuation_context=ctx)
        self.need=work.observe_missing_pure_need_v01(self.context())
        require(self.initial.status=='NEEDS_CAPABILITY' and self.need.input_value==(6700 if sale_gross is None else sale_gross),'bank_native_missing_need')
        self.before=self.catalogue()
        self.package=None
        self.resolution=None

    def check(self):
        require(int(time.time()) < self.until,'bank_preview_expired')
        self.current()

    def review(self,predicate,material):
        self.check()
        decision=native_authority.root_review('bank:'+inherited.digest(material),material,
            dict(checked=True,informational=True),int(time.time()),transaction_id=self.task,task_id=self.task,
            owning_root_id=self.root,bsep_ref=self.bsep,predicate=predicate,subject=TOPIC)
        require(decision[2].decision=='ACCEPT' and not decision[2].permission_created,'bank_preview_root_refused')
        return native_authority.root_plain(decision)

    def catalogue(self):
        return [dict(admission=cap.admission_id,definition=cap.definition.definition_id,
                     operation=cap.definition.operation_id) for cap in self.host.admitted_catalogue]

    def context(self):
        return work.work_continuation_context_v01(self.host,task_id=self.task,expected_revision=self.host.state_revision)

    @staticmethod
    def edge(name,predecessor,field):
        return work.WorkInputBindingV01(name,work.WorkOutputBindingV01(predecessor,field,'INTEGER'))

    def reserve_author(self):
        self.check()
        return hosts.reserve_pure_need_work_v01(self.host,need=self.need,kind='generation',byte_count=0,
                                                expected_revision=self.host.state_revision)

    def examine(self,raw,route,*,source_format='wat'):
        self.check()
        with route:
            attempt,package=pure.admit_pure_candidate_v01(self.host,need=self.need,source=raw,source_format=source_format,
                contract_version=pure.BOUNDED_CONTRACT,expected_revision=self.host.state_revision,bounded_oracle=self.oracle)
            route.observe((attempt.worker_result,))
        self.check()
        self.package=package
        worker=attempt.worker_result
        mismatches=[(x,y,self.oracle[x-1]) for x,y,_ in worker.trials if y!=self.oracle[x-1]]
        return dict(status='ACCEPTED' if package else 'REFUSED',reason=attempt.reason,ordinal=attempt.ordinal,
            source_sha256=exam.sha(raw),module_hex=worker.wasm.hex(),module_sha256=exam.sha(worker.wasm),
            trials=len(worker.trials),trials_sha256=inherited.digest(worker.trials),fuel=worker.measured_fuel,
            mismatch_count=len(mismatches),first_mismatch=list(mismatches[0]) if mismatches else None,
            worker_terminal_refusal=(worker.status=='REFUSED' and worker.phase=='rejection' and worker.return_code==1
                and worker.process_reaped and worker.reason and any(reason in worker.reason for reason in
                    ('profile_', 'WasmtimeError', 'worker_output_domain','Trap:'))),
            compiler='wasmtime:'+worker.engine_version,configuration_sha256=worker.configuration_sha256,
            reaped=worker.process_reaped,worker_receipt=route.observation_ref)

    def install(self):
        self.check()
        package=self.package
        pure.validate_admitted_pure_package_v01(package,host=self.host,need=self.need)
        self.root_decisions.append(self.review('install_exact_examined_fee',dict(
            need=self.need.need_id,module=package.wasm_sha256,terms=self.terms,source=exam.sha(package.attempt.source))))
        self.resolution=hosts.install_admitted_pure_capability_v01(self.host,package=package,need=self.need,
                                                                   expected_revision=self.host.state_revision)
        require(len(self.catalogue())==len(self.before)+1,'bank_catalogue_change')
        return plain(self.resolution)

    def dispatch(self,route):
        self.check()
        package=self.package
        resolution=lookup(self.host,package,self.need,self.terms,package.wasm_sha256)
        require(resolution is self.resolution,'bank_warm_resolution_origin')
        negatives=[]
        for terms,module in ((self.terms,'0'*64),('0'*64,package.wasm_sha256)):
            try:lookup(self.host,package,self.need,terms,module)
            except ValueError as error:
                require(error.args==('bank_warm_terms_or_module_changed',),'bank_warm_unexpected_refusal')
                negatives.append(str(error))
            else:raise ValueError('bank_warm_mutation_accepted')
        trigger=work.build_pure_missing_trigger_v01(self.context(),need=self.need,resolution=resolution)
        prior=self.initial.program.candidate
        original=next(item for item in prior.items if item.work_id=='fee-first')
        historic=work.build_work_historical_output_v01(self.context(),revision_id=prior.revision_id,
            work_id='bank-intake',output_field='gross_first')
        select=literal('package_ref','REFERENCE',package.package_id)
        first=replace(original,definition_id=resolution.definition_id,inputs=(select,work.WorkInputBindingV01('value',historic)),depends_on=())
        second=common.item('fee-second',resolution.definition_id,(select,literal('value','INTEGER',1675)))
        parent=common.item('bank-parent',self.consumer.definition.definition_id,(
            self.edge('fee_first','fee-first','value'),self.edge('fee_second','fee-second','value'),
            work.WorkInputBindingV01('gross_first',historic),literal('gross_second','INTEGER',1675)),('fee-first','fee-second'))
        common_args=dict(self.common,catalogue=self.host.admitted_catalogue)
        revised=work.revise_work_program_v01(self.context(),previous_revision_id=prior.revision_id,trigger=trigger,
            items=(first,second,parent),budget=work.WorkBudgetV01(3,0,0,3,0),**common_args)
        require(revised.status=='ACTIVE','bank_native_revision_refused')
        with route:
            final=work.advance_work_program_v01(revised.program,**common_args,host_map={ROOT:self.host},
                results=revised.results,continuation_context=self.context())
            require(final.status=='COMPLETED','bank_native_execution_incomplete')
            route.observe(tuple(row.worker_result for row in self.host.pure_guest_evidence))
        require(work.validate_work_continuation_outcome_v01(final,context=self.context(),**common_args)==(True,()),
                'bank_native_outcome_invalid')
        guests=self.host.pure_guest_evidence
        require(len(guests)==2 and all(pure.validate_pure_guest_evidence_v01(g,host=self.host) for g in guests),
                'bank_native_guest_count_or_origin')
        rows={r.work_id:r for r in final.results}
        consuming=rows['bank-parent']
        fees=[common.values(rows[key].result.output)['value'] for key in ('fee-first','fee-second')]
        require(fees==[50,34] and common.values(consuming.result.output)==dict(net_first=6650,net_second=1641)
                and {rows[key].result.result_id for key in ('fee-first','fee-second')} <=
                    {ref.source_artifact_id for ref in consuming.consumed_fields},'bank_actual_parent_consumption')
        self.root_decisions.append(self.review('accept_native_fee_preview',dict(parent=consuming.result.result_id,
            consumed=plain(consuming.consumed_fields),terms=self.terms,module=package.wasm_sha256)))
        usage=hosts.inspect_pure_need_resources_v01(self.host,task_id=self.task)
        pure.validate_pure_resource_usage_v01(usage,permission=self.need.permission)
        return dict(task=self.task,binding=self.binding,need=plain(self.need),previous=prior.revision_id,
            revision=final.program.candidate.revision_id,catalogue_before=self.before,catalogue_after=self.catalogue(),
            resolution=plain(resolution),warm_admission=resolution.admission_id,warm_refusals=negatives,
            initial_results=plain(self.initial.results),results=plain(final.results),roots=self.root_decisions,
            resources=plain(usage),module_sha256=package.wasm_sha256,guest_results=[g.native_result_id for g in guests],
            worker_receipt=route.observation_ref,financial_effects=0)
