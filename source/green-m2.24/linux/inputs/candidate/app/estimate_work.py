"""A bounded missing Work item in one buyer task, continued only through exact admission."""
from contextvars import ContextVar
import hashlib
import json
from hedgehog.kernel import effect_firewall_v01 as firewall
from . import pure_capability_work as inherited, estimate_contract as domain
from .public_documents import digest, require, raw

from dataclasses import replace
from datetime import datetime, timezone
import time

from hedgehog import action_commit_packet_v02 as action, capability_admission_v01 as pure
from hedgehog import work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, work_composition_v01 as work
from . import native_authority

literal=inherited.literal
plain=inherited.plain
_ACTIVE=ContextVar('authenticated_inputs')

def values(records):
    return {r.parameter_name:r.value for r in records}


def fields(spec, data):
    return tuple(action.build_action_effect_parameter_record_v01(parameter_name=k,value_type=spec[k],value=data[k])
                 for k in sorted(spec))



def intake(invocation):
    ctx=_ACTIVE.get()
    return fields(dict(code='INTEGER'),dict(code=ctx.facts['x']))


def parent(invocation):
    ctx=_ACTIVE.get()
    given=values(invocation.inputs)
    require(given['code']==ctx.facts['x'],'child_code')
    projection=domain.project(ctx.facts,given['plan'])
    return fields(dict(manifest='TEXT'),dict(manifest=raw(projection).decode()))


def checked_inputs(definition, inputs):
    errors=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not errors:
        ctx=_ACTIVE.get()
        ctx.check()
        got=values(inputs)
        valid=(got==dict(binding=digest(ctx.binding)) if definition.operation_id=='radik.stack.intake'
               else got['code']==ctx.facts['x'])
        if not valid:
            errors=('source_binding',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not errors,reason_codes=errors)


def checked_outputs(definition,invocation,outputs):
    errors=firewall.validate_capability_values_v01(definition.output_fields,outputs)
    if not errors:
        callback=intake if definition.operation_id=='radik.stack.intake' else parent
        if outputs!=callback(invocation):
            errors=('invalid_projection',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admission(operation, inputs, outputs, executor, host, registration):
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in (checked_inputs,checked_outputs,executor))
    require(all(x.source_sha256==registration for x in observed),'estimate_code_origin')
    def schema(spec):
        return tuple(firewall.build_capability_field_v01(name=k,value_type=spec[k],required=True,consequential=False)
                     for k in sorted(spec))
    definition=firewall.build_capability_definition_v01(operation_id=operation,version='v01',effect_kind='PURE',
        business_semantics=None,input_fields=schema(inputs),output_fields=schema(outputs),resource_refs=(),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((e.public_symbol,e.source_sha256) for e in observed))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=checked_inputs,
        output_validator=checked_outputs,executor=executor,catalogue_revision=0,host_instance_ref=host)


def lookup(host, package, need, terms_sha256, module_sha256):
    require(need.permission.terms_sha256 == terms_sha256 and package.wasm_sha256 == module_sha256,
            'parcel_warm_terms_or_module_changed')
    pure.validate_admitted_pure_package_v01(package, host=host, need=need)
    entry, = (entry for entry in host.admitted_catalogue if entry is package.native_admission)
    match, = (r for r in host.pure_need_resolutions if r.need == need and r.admission_id == entry.admission_id)
    require(match.package_id == package.package_id, 'parcel_warm_membership')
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
                'parcel_native_loaded_source')
        result[module.__name__] = dict(path=logical, sha256=pins[logical])
    return result


class Stack:
    def item(self,identifier,definition,inputs,depends=()):
        return work.WorkItemV01(identifier,definition,self.root,tuple(inputs),(),tuple(depends),None,None)

    def __init__(self,build,task,binding,current,until,primary,root,goal):
        self.root=root
        self.facts=primary
        self.origin=native_origins(build)
        self.callbacks={fn.__name__:dict(symbol=hosts.observe_local_capability_code_v01(fn).public_symbol,source_sha256=hosts.observe_local_capability_code_v01(fn).source_sha256)
                        for fn in (checked_inputs,checked_outputs,intake,parent)}
        pin=json.loads(build.manifest_bytes)['pins']['app/estimate_work.py']
        self.task,self.binding,self.current,self.until=task,binding,current,until
        self.terms=digest(dict(binding=binding,profile=domain.SPEC))
        _ACTIVE.set(self)
        contract = dict(contract_version=pure.BOUNDED_CONTRACT, work_id='load-first',
                        oracle_sha256=domain.REFERENCE, terms_sha256=self.terms)
        now = int(time.time())
        self.check()
        source = inherited.source_context(task, now, growth=dict(goal=goal, binding=binding))
        self.scope = raw(dict(task=task, operation=pure.BOUNDED_MISSING, binding=binding,
                                         terms=self.terms)).decode()
        stamp = lambda tick: datetime.fromtimestamp(tick, timezone.utc).isoformat()
        proposal = abi.build_kernel_artifact_v01(abi_version='v1.0', artifact_id='semantic:'+task,
            artifact_type='SemanticArchitectProposal', schema_version='v1', transaction_id='transaction:'+task,
            owner_root_id=self.root, source_component='radik:parcel:intake', authority_class='ADVISORY',
            lifecycle_state='PROPOSED', payload=dict(pure_need=contract, terms=self.scope),
            trace_refs=('intent:'+task,), parent_refs=(source.bsep_packet['packet_id'],),
            time_envelope=dict(pt_created_at=stamp(now), kt_asof=stamp(now), et_observed_at=None,
                ct_session_anchor=task, ttl_seconds=until-now, freshness_class='static',
                valid_from=stamp(now), valid_to=stamp(until)))
        host_ref = 'host:'+self.root
        base=admission('radik.stack.intake',dict(binding='TEXT'),dict(code='INTEGER'),intake,host_ref,pin)
        self.consumer=admission('radik.stack.parent',dict(code='INTEGER',plan='INTEGER'),
            dict(manifest='TEXT'),parent,host_ref,pin)
        catalogue=(base,self.consumer)
        self.common=dict(catalogue=catalogue,source_context=source,semantic_proposal=proposal)
        items=(self.item('intake',base.definition.definition_id,(literal('binding','TEXT',digest(binding)),)),
               self.item('load-first',pure.BOUNDED_MISSING,(self.edge('value','intake','code'),),('intake',)))
        candidate = work.build_work_program_candidate_v01(task_id=task, previous_revision_id=None,
            intent_ref='intent:'+task, bsep_ref=source.bsep_packet['packet_id'], semantic_proposal_ref=proposal.artifact_id,
            catalogue_revision=0, budget=work.WorkBudgetV01(3,0,0,3,1),items=items,trigger_evidence_refs=(),**self.common)
        program = work.materialize_work_program_v01(candidate,**self.common)
        policy = work.build_work_task_policy_v01(candidate,**self.common,host_instance_ref=host_ref,
            definition_ids=tuple(sorted([cap.definition.definition_id for cap in catalogue]+[pure.BOUNDED_MISSING])),resource_refs=())
        permission = work.build_bounded_integer_permission_v02(program,**self.common,work_id='load-first',
            memory_scope='memory:parcel:'+task,terms_sha256=self.terms,oracle_sha256=contract['oracle_sha256'])
        self.bsep = source.bsep_packet['packet_id']
        self.root_decisions = [self.review('authorize_bounded_stack_need', plain(permission))]
        bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=0,seconds_per_tick=1,
                                                      bridge_policy_version='radik.parcel.utc.v02')
        check = self.check
        class Source:
            def read_current_v01(self):
                check()
                tick = int(time.time())
                return hosts.TrustedWorkSourceSnapshotV01((),bridge,tick,'radik:parcel:current_preview',task,tick)
        self.host = hosts.build_root_work_execution_host_v01(owning_root_id=self.root,
            registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=catalogue,packet_bindings=(),
            current_dependency_observations=(),logical_time_bridge=bridge,trusted_source=Source(),
            task_policies=(policy,),pure_need_permissions=(permission,))
        ctx=work.enroll_work_program_v01(self.host,program,**self.common,expected_revision=self.host.state_revision)
        self.initial=work.advance_work_program_v01(program,**self.common,host_map={self.root:self.host},continuation_context=ctx)
        self.need=work.observe_missing_pure_need_v01(self.context())
        require(self.initial.status=='NEEDS_CAPABILITY' and self.need.input_value==primary['x'],'missing_item')
        self.before=self.catalogue()
        self.package=None
        self.resolution=None

    def check(self):
        require(int(time.time()) < self.until,'parcel_preview_expired')
        self.current()

    def review(self,predicate,material):
        self.check()
        decision=native_authority.root_review('parcel:'+inherited.digest(material),material,
            dict(checked=True,informational=True),int(time.time()),transaction_id=self.task,task_id=self.task,
            owning_root_id=self.root,bsep_ref=self.bsep,predicate=predicate,subject='radik:parcel:manifest')
        require(decision[2].decision=='ACCEPT' and not decision[2].permission_created,'parcel_preview_root_refused')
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

    def examine(self,source,route,oracle):
        self.check()
        require(inherited.digest(oracle)==domain.REFERENCE and self.package is None,'reference_or_state')
        with route:
            attempt,package=pure.admit_pure_candidate_v01(self.host,need=self.need,source=source,source_format='wat',
                contract_version=pure.BOUNDED_CONTRACT,expected_revision=self.host.state_revision,bounded_oracle=tuple(oracle))
            route.observe((attempt.worker_result,))
        self.check()
        self.package=package
        worker=attempt.worker_result
        mismatches=[(x,y,oracle[x-1]) for x,y,_ in worker.trials if y!=oracle[x-1]]
        return dict(status='EXAM_PASSED' if package else 'REFUSED',reason=attempt.reason,ordinal=attempt.ordinal,
            source_sha256=hashlib.sha256(source).hexdigest(),module_hex=worker.wasm.hex(),
            module_sha256=hashlib.sha256(worker.wasm).hexdigest(),trials=list(worker.trials),
            fuel=worker.measured_fuel,mismatch_count=len(mismatches),
            first_mismatch=list(mismatches[0]) if mismatches else None,catalogue=self.catalogue(),
            compiler='wasmtime:'+worker.engine_version,configuration_sha256=worker.configuration_sha256,
            reaped=worker.process_reaped,worker_receipt=route.observation_ref['sha256'])

    def install(self):
        self.check()
        package=self.package
        pure.validate_admitted_pure_package_v01(package,host=self.host,need=self.need)
        self.root_decisions.append(self.review('install_exact_examined_stack',dict(
            need=self.need.need_id,module=package.wasm_sha256,terms=self.terms,source=hashlib.sha256(package.attempt.source).hexdigest())))
        self.resolution=hosts.install_admitted_pure_capability_v01(self.host,package=package,need=self.need,
                                                                   expected_revision=self.host.state_revision)
        require(len(self.catalogue())==len(self.before)+1,'parcel_catalogue_change')
        return plain(self.resolution)

    def dispatch(self,route):
        self.check()
        package=self.package
        resolution=lookup(self.host,package,self.need,self.terms,package.wasm_sha256)
        require(resolution is self.resolution,'parcel_warm_resolution_origin')
        trigger=work.build_pure_missing_trigger_v01(self.context(),need=self.need,resolution=resolution)
        prior=self.initial.program.candidate
        original=next(item for item in prior.items if item.work_id=='load-first')
        historic=work.build_work_historical_output_v01(self.context(),revision_id=prior.revision_id,
            work_id='intake',output_field='code')
        select=literal('package_ref','REFERENCE',package.package_id)
        first=replace(original,definition_id=resolution.definition_id,inputs=(select,work.WorkInputBindingV01('value',historic)),depends_on=())
        parent_item=self.item('manifest-parent',self.consumer.definition.definition_id,(
            work.WorkInputBindingV01('code',historic),self.edge('plan','load-first','value')),('load-first',))
        common_args=dict(self.common,catalogue=self.host.admitted_catalogue)
        revised=work.revise_work_program_v01(self.context(),previous_revision_id=prior.revision_id,trigger=trigger,
            items=(first,parent_item),budget=work.WorkBudgetV01(2,0,0,2,0),**common_args)
        require(revised.status=='ACTIVE','parcel_native_revision_refused')
        with route:
            final=work.advance_work_program_v01(revised.program,**common_args,host_map={self.root:self.host},
                results=revised.results,continuation_context=self.context())
            require(final.status=='COMPLETED','parcel_native_execution_incomplete')
            route.observe(tuple(row.worker_result for row in self.host.pure_guest_evidence))
        require(work.validate_work_continuation_outcome_v01(final,context=self.context(),**common_args)==(True,()),
                'parcel_native_outcome_invalid')
        guests=self.host.pure_guest_evidence
        require(len(guests)==1 and all(pure.validate_pure_guest_evidence_v01(g,host=self.host) for g in guests),
                'parcel_native_guest_count_or_origin')
        rows={r.work_id:r for r in final.results}
        consuming=rows['manifest-parent']
        outputs=values(consuming.result.output)
        result=rows['load-first'].result
        require(result.result_id==guests[0].native_result_id and any(
                ref.source_artifact_id==result.result_id and ref.output_field=='/value' and ref.disposition=='USED'
                and ref.downstream_artifact_id==consuming.invocation.work_instance_id
                for ref in consuming.consumed_fields)
                and raw(domain.project(self.facts,values(result.output)['value'])).decode()==outputs['manifest'],
                'child_return_not_used')
        self.root_decisions.append(self.review('accept_native_stack_preview',dict(parent=consuming.result.result_id,
            consumed=plain(consuming.consumed_fields),terms=self.terms,module=package.wasm_sha256)))
        usage=hosts.inspect_pure_need_resources_v01(self.host,task_id=self.task)
        pure.validate_pure_resource_usage_v01(usage,permission=self.need.permission)
        return dict(task=self.task,binding=self.binding,need=plain(self.need),previous=prior.revision_id,
            revision=final.program.candidate.revision_id,catalogue_before=self.before,catalogue_after=self.catalogue(),
            resolution=plain(resolution),warm_admission=resolution.admission_id,
            initial_results=plain(self.initial.results),results=plain(final.results),roots=self.root_decisions,
            attempts=plain(self.host.work_attempts),resources=plain(usage),module_sha256=package.wasm_sha256,guest_results=[g.native_result_id for g in guests],
            worker_receipt=route.observation_ref['sha256'],effects=0,trigger=plain(trigger),
            facts=self.facts,callbacks=self.callbacks,origins=self.origin,proposal=plain(self.common['semantic_proposal']),
            projection=json.loads(outputs['manifest']))
