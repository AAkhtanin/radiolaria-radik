"""Finite E0 callback/source observations, separate from live authority checks.

No import is forced to satisfy an unused E/SAVE group. Optional known groups,
when loaded, still require their declared callables and exact admitted origin.
Private identity comparisons protect the observed callbacks across UI/provider
boundaries; this record is evidence and never an authorization cache.
"""
import inspect
from pathlib import Path
import sys
import types

from config import pilot_genesis as g, pilot_layout

PROFILE = 'RADIK_MAC_PILOT_INFORMATIONAL_V01'
ADMIN_PROFILE = 'RADIK_MAC_PILOT_ADMIN_HISTORY_V01'
ADMIN_REQUIRED = {
    'app.pilot_state': ('validate_memory_result','validate_memory_result_material'),
    'app.dynamic_native': ('validate_persisted_dynamic_result',),
    'app.memory': ('validate_memory_origin',),
    'app.native_authority': ('root_review','validate_historical_source_family'),
    'hedgehog.kernel.root_decision_v01': ('build_root_decision_kernel_v01','build_root_decision_input_v01',
        'decide_root_v01','validate_root_decision_result_v01'),
    'config.pilot_reconciliation': ('inspect_material','history_material','apply'),
    'hedgehog.work_execution_host_v01': ('observe_local_capability_code_v01',),
}
PHASES = ('ENTRY','PRE_PROVIDER','GROWTH_ENTRY','BANK_TARIFF_ENTRY','STATION_ENTRY','SHIFT_ENTRY','GREEN_FILE_ENTRY','EXIT','FAILURE')
STATION_REQUIRED = {
    'app.pilot_station': ('run','station_input_v01','station_check_v01','station_consume_v01'),
    'app.pilot_station_evidence': ('parse_capture','validate_result'),
    'hedgehog.kernel.station_runtime_v01': ('station_execute_v01','station_input_check_v01','station_output_check_v01','replay'),
    'hedgehog.kernel.fractal_runtime_v02': ('run_registered_fractal_profile_v01',),
    'hedgehog.kernel.work_composition_v01': ('execute_work_task_review_v01','advance_work_program_v01'),
    'hedgehog.work_execution_host_v01': ('execute_admitted_pure_work_v01',),
}
SHIFT_REQUIRED = {
    'app.station_shift_checkpoint': ('capture','verify','critic','transition'),
    'app.station_shift_refresh': ('reserve_renewal','current_critic','recover_critic'),
    'app.station_shift_case': ('run','checked_role','verify_result','display'),
    'app.station_shift_memory': ('lookup','remember','check_origin'),
    'app.station_shift_trace': ('replay',),
    'app.station_shift_domain': ('basis','measure','plan','summary'),
    'app.station_shift_cells': ('execute_tree','verify_tree','root_decision','execute_slot','check_input','check_output','execute'),
    'app.station_shift_grant': ('current','facts','get'),
    'hedgehog.work_execution_host_v01': ('execute_admitted_pure_work_v01','admit_local_capability_v01'),
    'hedgehog.kernel.fractal_conditional_v01': ('scope_for','validate_parent_returns'),
}
FILE_REQUIRED = {
    'app.green_file_revision': ('execute_work','verify_tree','prior_contribution'),
    'app.green_file_case': ('run_case','validate_result','final_review','projection'),
    'app.green_file_material': ('fragments','chosen','work_value'),
    'app.green_file_work': ('execute_work','verify_tree','checked_slot','execute','check_input','check_output'),
    'hedgehog.work_execution_host_v01': ('admit_local_capability_v01','execute_admitted_pure_work_v01'),
}
GROWTH_REQUIRED = {
    'app.pilot_growth': ('run','execute_bound_task','parse_material','validate_inputs','validate_outputs',
        'execute_contribution','execute_observation','execute_join'),
    'app.pilot_growth_worker': ('worker_route',),
    'hedgehog.capability_admission_v01': ('generate_controlled_pure_candidate_v01',
        'admit_pure_candidate_v01','validate_admitted_pure_package_v01','validate_pure_guest_evidence_v01',
        'validate_pure_bridge_inputs_v01','execute_pure_bridge_v01','validate_pure_bridge_output_v01'),
    'hedgehog.work_execution_host_v01': ('install_admitted_pure_capability_v01','execute_admitted_pure_work_v01'),
    'hedgehog.wasm_pure_worker_v01': ('run_pure_wasm_worker_v01',),
    'hedgehog.capability_memory_binding_v01': ('search_pure_need_v01','retrieve_pure_memory_v01',
        'write_pure_memory_v01'),
    'hedgehog.kernel.work_composition_v01': ('advance_work_program_v01',
        'observe_missing_pure_need_v01','revise_work_program_v01'),
}
REQUIRED = {
    'app.dynamic_work': ('validate_inputs','validate_outputs','execute_extract','execute_gate',
        'execute_audit','execute_revision_gate','execute_revision_audit','execute_business'),
    'app.native_authority': ('root_review','source_context','validate_source_family','validate_historical_source_family'),
    'hedgehog.work_execution_host_v01': ('capture_current_informational_source_v01',
        'validate_retained_informational_source_capture_v01'),
    'hedgehog.kernel.diagnostic_telemetry_v01': ('diagnostic_span_v01','diagnostic_phase_v01',
        'diagnostic_consumer_v01','diagnostic_progress_v01'),
}
OPTIONAL = {
    'app.native_document': ('validate_pure_inputs','validate_pure_outputs','execute_extraction','execute_comparison'),
    'app.dynamic_delta_work': ('validate_inputs','validate_outputs','execute'),
    'app.informational_core': ('validate_source_inputs_v26','validate_source_outputs_v26','execute_source_digest_v26'),
    'app.qualified_experience_work': ('validate_inputs','validate_outputs','execute_verify','execute_audit'),
    'app.qualified_strategy': ('validate_inputs','validate_outputs','execute_source','execute_check','execute_consumer'),
}


def frozen(value,depth=0):
    g.require(depth <= 16,'pilot_observation_default_depth')
    if value is None or type(value) in (str,bool,int,float,bytes):return value
    if type(value) in (tuple,list):return (type(value),tuple(frozen(item,depth+1) for item in value))
    if type(value) is dict:
        g.require(all(type(key) is str for key in value),'pilot_observation_default_keys')
        return (dict,tuple((key,frozen(item,depth+1)) for key,item in sorted(value.items())))
    if type(value) is types.FunctionType:
        g.require(value.__closure__ is None,'pilot_observation_default_function_closure')
        return (value,value.__code__,frozen(value.__defaults__,depth+1),frozen(value.__kwdefaults__,depth+1))
    raise ValueError('pilot_observation_default_type')


class SourceObservation:
    def __init__(self,project,selected,export,*,profile=PROFILE):
        g.require(profile in (PROFILE,ADMIN_PROFILE),'pilot_observation_unknown_profile')
        self.project,self.selected,self.export=Path(project),selected,export
        self.profile,self.bindings=profile,{}
        self.shift_entered=False
        self.file_entered=False
        self.last=None

    def _origin(self,module):
        layout=pilot_layout.current(self.project)
        g.require(layout is not None and layout.mode==('MATERIAL_ADMIN' if self.profile==ADMIN_PROFILE else 'RUNTIME'),'pilot_observation_runtime_layout')
        source=Path(module.__file__)
        g.require(source.is_absolute() and source.resolve(strict=True)==source
            and source.is_relative_to(layout.code_root),'pilot_observation_foreign_module')
        logical='runtime/'+str(source.relative_to(layout.code_root))
        raw=pilot_layout.read(self.project,logical)
        g.require(self.selected['manifest']['pins'].get(logical)==g.digest(raw)
            and module.__spec__.origin==str(source),'pilot_observation_module_source_changed')
        return logical,g.digest(raw)

    def observe(self,phase):
        g.require(phase in PHASES,'pilot_observation_unknown_phase')
        from hedgehog import work_execution_host_v01 as host
        from app.native_authority import plain
        missing=[];observed=[];callbacks=[];origins=[]
        self.last=dict(profile=self.profile,phase=phase,observed_names=observed,missing_names=missing,checking=None)
        groups=dict(ADMIN_REQUIRED if self.profile==ADMIN_PROFILE else REQUIRED)
        groups.update({name:names for name,names in OPTIONAL.items() if name in sys.modules})
        g.require(phase!='GROWTH_ENTRY' or self.profile==PROFILE,'pilot_observation_growth_scope')
        observed_growth = any(name.startswith('app.pilot_growth.') for name in self.bindings)
        for name,names in GROWTH_REQUIRED.items():
            if phase=='GROWTH_ENTRY' or observed_growth or name=='app.pilot_growth' and name in sys.modules:
                groups[name]=(*groups.get(name,()),*names)
        g.require(phase!='STATION_ENTRY' or self.profile==PROFILE,'pilot_observation_station_scope')
        observed_station = 'app.pilot_station.run' in self.bindings
        for name,names in STATION_REQUIRED.items():
            loaded_reader = name in ('app.pilot_station_evidence','hedgehog.kernel.station_runtime_v01') and name in sys.modules
            if phase=='STATION_ENTRY' or observed_station or loaded_reader:
                groups[name]=tuple(dict.fromkeys((*groups.get(name,()),*names)))
        if phase=='BANK_TARIFF_ENTRY' or 'app.bank_native_preview.lookup' in self.bindings:
            g.require(self.profile==PROFILE and self.selected['source_review'].get('bank_only_tariff')=='BANK_MERCHANT_FEE_PREVIEW_V02',
                      'bank_callback_scope')
            bank={'app.bank_native_preview':('lookup','native_origins'),
                  'app.bank_tariff_work':('intake','parent','check_inputs','check_outputs'),
                  'app.bank_tariff_exam':('oracle',),
                  'hedgehog.capability_admission_v01':('admit_pure_candidate_v01','validate_admitted_pure_package_v01',
                      'validate_pure_bridge_inputs_v01','execute_pure_bridge_v01','validate_pure_bridge_output_v01'),
                  'hedgehog.work_execution_host_v01':('install_admitted_pure_capability_v01','execute_admitted_pure_work_v01'),
                  'hedgehog.kernel.work_composition_v01':('build_bounded_integer_permission_v02','advance_work_program_v01'),
                  'hedgehog.wasm_pure_worker_v01':('run_pure_wasm_worker_v01',)}
            for name,names in bank.items():groups[name]=tuple(dict.fromkeys((*groups.get(name,()),*names)))
        if phase=='GREEN_FILE_ENTRY':
            g.require(self.profile==PROFILE and self.selected['source_review'].get('green_file_mode')==
                      'GREEN_FILE_WORK_V01','pilot_observation_file_scope')
            self.file_entered=True
        for name,names in FILE_REQUIRED.items():
            if self.file_entered or any(name+'.'+fn in self.bindings for fn in names) or (
                    name.startswith('app.green_file_') and name in sys.modules):
                groups[name]=tuple(dict.fromkeys((*groups.get(name,()),*names)))
        name='app.green_quote_work'
        if name in sys.modules or any(key.startswith(name+'.') for key in self.bindings):
            g.require(self.selected['source_review'].get('green_quote_mode')=='GREEN_STOCK_QUOTE_V01',
                      'pilot_observation_quote_scope')
            groups[name]=('execute_work','verify_tree','execute','check_input','check_output')
            groups['app.green_quote']=('native_value','choose','verify_scope')
        if phase=='SHIFT_ENTRY':
            g.require(self.profile==PROFILE and self.selected['source_review'].get('station_shift_mode')==
                      'STATION_SHIFT_INVESTIGATION_V02','pilot_observation_shift_scope')
            self.shift_entered=True
        for name,names in SHIFT_REQUIRED.items():
            # Historical readers can load a subset before a live shift is entered.
            # A previously observed group remains required even after module removal.
            if self.shift_entered or any(name+'.'+fn in self.bindings for fn in names) or (
                    name.startswith('app.station_shift_') and name in sys.modules):
                groups[name]=tuple(dict.fromkeys((*groups.get(name,()),*names)))
        for module_name,names in groups.items():
            module=sys.modules.get(module_name)
            if type(module) is not types.ModuleType:
                missing.extend(module_name+'.'+name for name in names)
                continue
            logical,source_sha=self._origin(module)
            if '.' in module_name:
                parent,slot=module_name.rsplit('.',1)
                g.require(getattr(sys.modules.get(parent),slot,None) is module,
                    'pilot_observation_parent_slot_changed')
            for name in names:
                symbol=module_name+'.'+name
                self.last['checking']=symbol
                fn=vars(module).get(name)
                if type(fn) is not types.FunctionType:
                    missing.append(symbol);continue
                namespace=sys.modules.get(fn.__module__)
                g.require(type(namespace) is types.ModuleType and fn.__globals__ is vars(namespace),
                    'pilot_observation_callable_origin')
                function_path=Path(inspect.getsourcefile(fn)).resolve(strict=True)
                layout=pilot_layout.current(self.project)
                g.require(function_path.is_relative_to(layout.code_root),'pilot_observation_callback_foreign_source')
                function_logical='runtime/'+str(function_path.relative_to(layout.code_root))
                raw=pilot_layout.read(self.project,function_logical)
                captured=host.observe_local_capability_code_v01(fn)
                g.require(self.selected['manifest']['pins'].get(function_logical)==g.digest(raw)==captured.source_sha256,
                    'pilot_observation_callback_source_changed')
                closure=None if fn.__closure__ is None else tuple(frozen(cell.cell_contents) for cell in fn.__closure__)
                # Code identity and the native source-compilation comparison above
                # are stable checks. marshal serialization is not a semantic
                # code identity and may change after an unchanged function runs.
                binding=(module,fn,fn.__code__,captured.source_sha256,fn.__globals__,
                    frozen(fn.__defaults__),frozen(fn.__kwdefaults__),closure)
                if symbol in self.bindings:
                    old=self.bindings[symbol]
                    checks={name:binding[index] is old[index] for index,name in
                        ((0,'module_identity'),(1,'function_identity'),(2,'code_identity'),(4,'globals_identity'))}
                    checks.update({name:binding[index]==old[index] for index,name in
                        ((3,'source_sha256'),(5,'defaults'),(6,'kwdefaults'),(7,'closure'))})
                    if not all(checks.values()):
                        # Safe refusal evidence survives provider error wrapping.
                        # No callable, globals or private default values escape.
                        self.last.update(refusal_code='pilot_observation_callback_binding_changed',
                            mismatch_components=[name for name,passed in checks.items() if not passed])
                    g.require(all(checks.values()),'pilot_observation_callback_binding_changed')
                else:self.bindings[symbol]=binding
                observed.append(symbol)
                callbacks.append(dict(symbol=symbol,module_source=logical,module_sha256=source_sha,
                    callback_source=function_logical,observation=plain(captured)))
        for name,module in tuple(sys.modules.items()):
            if name.split('.')[0] in ('hedgehog','demo') and getattr(module,'__file__',None) is not None:
                logical,source_sha=self._origin(module)
                origins.append(dict(module=name,source=logical,sha256=source_sha))
        detail=dict(schema='radik.mac_pilot.source_observation.v01',profile=self.profile,phase=phase,
            observed_names=observed,missing_names=missing,callbacks=callbacks,native_origins=origins,
            permission_cached=False,E_required=False,SAVE_required=False)
        reference=self.export('pilot_source_'+phase.lower(),detail)
        g.require(not missing,'pilot_observation_required_callbacks_missing')
        return reference
