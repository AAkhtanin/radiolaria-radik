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
PHASES = ('ENTRY','PRE_PROVIDER','EXIT','FAILURE')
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
