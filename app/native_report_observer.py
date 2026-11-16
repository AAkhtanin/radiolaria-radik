"""Passive ordinary-loader observation of actual reports returned inside one E.

This adapter reuses the immutable P18 report storage/projector and the finite
P23 nominal type inventory. It performs no native validation, replay, authority
lookup, root decision, route choice, model turn or native execution of its own.
"""
from contextlib import contextmanager
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading
import time
import types


P18 = 'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/reporting_v02/passive'
P30 = 'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/reporting_v02/selected'
P23 = 'review/g2e_successor_passage/proposals/g2e_no_effects_v23_observable_e_early_checkpoint'
HELPER_PINS = {
    P30+'/proof_reports.py': '04fd4ca80e704f893c69deb3f2c67c60bf370b7fd58e649808c6a1138dfa7c30',
    P18+'/proof_consumers.py': '4aa7fe1756e3ee2f0f2823420ea9d14c96164b95d48066cf1c200612d5b20418',
    P23+'/consumer_types.json': 'fe0967fa976283619fbcaf3f19d3fb52ad8286353f8c9db6d36c8883ac5c195c'}
EMERGENCY_IO_EXIT = 86
MAX_BYTES = 67108864
PASS_FIELDS = {
    'D_CELL_PROPOSAL_REPORT': 'proposal_report',
    'D_CELL_POST_VV_REPORT': 'post_report',
    'D_CELL_GT_REPORT': 'gt_report',
    'D_CELL_PRE_RESULT_REPORT': 'pre_result_report',
    'D_CELL_RESULT_REPORT': 'result_report',
    'D_RUNTIME_REPORT_VALIDATION': 'report_validation',
    'D_STAGE_VALIDATION': 'stage_report',
    'D_ABI_VALIDATION': 'abi_report',
    'D_CAUSAL_VALIDATION': 'causal_report',
    'D_TERMINAL_VALIDATION': 'terminal_report',
    'E_PRESERVATION_VALIDATION': 'preservation_report',
    'E_RESULT_STRUCTURAL_VALIDATION': 'result_structural_report',
    'E_RESULT_CONTEXT_VALIDATION': 'result_context_report',
    'E_TRACE_VALIDATION': 'trace_report',
    'E_RUNTIME_REPORT_VALIDATION': 'runtime_report_validation',
    'E_INNER_FINAL_VALIDATION': 'report',
    'E_V02_FINAL_VALIDATION': 'checked'}


class RequiredNativeWitnessLoss(BaseException):
    """Bypass optional native diagnostic Exception containment after technical loss."""


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode()


def logical(name):
    require(type(name) is str and name and not name.startswith('/') and
        all(part not in ('','.','..','.git','.codex','.aws','Arena','arena')
            for part in name.split('/')), 'native_observer_path')
    return name


def safe_token(value):
    require(type(value) is str and re.fullmatch(r'[A-Za-z0-9_:./-]{1,256}',value),
        'native_observer_token')
    return value


def owned_path(project, name):
    path=project/logical(name)
    current=project
    require(current.is_absolute() and current.is_dir() and not current.is_symlink(),
        'native_observer_project')
    for part in path.relative_to(project).parts[:-1]:
        current=current/part
        require(current.is_dir() and not current.is_symlink(),'native_observer_parent')
    require(not path.is_symlink(),'native_observer_symlink')
    return path


def read_raw(project, name, cap=MAX_BYTES):
    path=owned_path(project,name)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
            before.st_uid==os.geteuid() and 0<=before.st_size<=cap,'native_observer_regular')
        raw=stream.read(before.st_size+1)
        after=os.fstat(stream.fileno())
    identity=lambda q:(q.st_dev,q.st_ino,q.st_size,q.st_mode,q.st_nlink,
        q.st_uid,q.st_mtime_ns,q.st_ctime_ns)
    require(len(raw)==before.st_size and identity(before)==identity(after),
        'native_observer_unstable_read')
    return raw


def put(project, workspace, name, value, cap=262144):
    raw=canonical(value)
    require(len(raw)<=cap,'native_observer_inventory_bound')
    target=owned_path(project,str((workspace/name).relative_to(project)))
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        require(stream.write(raw)==len(raw),'native_observer_short_write')
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(workspace,os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    logical_name=str(target.relative_to(project))
    require(read_raw(project,logical_name,cap)==raw,'native_observer_inventory_readback')
    return dict(path=logical_name,sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))


def load_helper(project, name, raw):
    module=types.ModuleType(name)
    module.__file__=str(project/name)
    exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
    return module


def prepare_registry(project, profile):
    """Raw-pin first; then load finite nominal classes through the ordinary finder.

    Its returned raw registry observations prove origins/types, not native
    validation, authorization, schema use, D/E execution or semantic acceptance.
    """
    project=Path(project)
    require(type(profile) is dict and type(profile.get('native_files')) is dict
        and type(profile.get('pins')) is dict,'native_observer_profile')
    raw_helpers={}
    for name,sha in HELPER_PINS.items():
        raw=read_raw(project,name)
        require(profile['pins'].get(name)==sha and hashlib.sha256(raw).hexdigest()==sha,
            'native_observer_helper_not_in_profile')
        raw_helpers[name]=raw
    template=json.loads(raw_helpers[P23+'/consumer_types.json'])
    require(template.get('schema')=='radik.g2e.passive_consumer_type_inventory.v01'
        and type(template.get('modules')) is dict and 1<=len(template['modules'])<=32,
        'native_observer_type_inventory')
    selected=dict(path=P23+'/consumer_types.json',sha256=HELPER_PINS[P23+'/consumer_types.json'],
        size_bytes=len(raw_helpers[P23+'/consumer_types.json']))
    inventory=template;helper_pins=dict(HELPER_PINS)
    proposed=profile.get('native_observer_type_inventory_ref')
    if proposed is not None:
        require(type(proposed)is dict and set(proposed)=={'path','sha256','size_bytes'}
            and type(proposed['size_bytes'])is int and 0<proposed['size_bytes']<=262144
            and type(proposed['sha256'])is str and re.fullmatch(r'[0-9a-f]{64}',proposed['sha256']),
            'native_observer_selected_type_ref')
        raw=read_raw(project,proposed['path'],262144)
        require(len(raw)==proposed['size_bytes']and hashlib.sha256(raw).hexdigest()==proposed['sha256']
            and profile['pins'].get(proposed['path'])==proposed['sha256'],
            'native_observer_selected_type_pin')
        inventory=json.loads(raw)
        require(type(inventory)is dict and set(inventory)==set(template)
            and inventory.get('schema')==template['schema']
            and type(inventory.get('modules'))is dict
            and set(inventory['modules'])==set(template['modules']),
            'native_observer_selected_type_shape')
        for key in template:
            if key!='modules':
                require(inventory[key]==template[key],'native_observer_selected_type_template')
        for name,row in template['modules'].items():
            actual=inventory['modules'][name]
            require(type(actual)is dict and set(actual)==set(row)
                and all(actual[key]==value for key,value in row.items()if key!='source_sha256'),
                'native_observer_selected_type_classes')
        selected=dict(proposed);helper_pins[selected['path']]=selected['sha256']
    native=profile['native_files']
    for module,row in inventory['modules'].items():
        name=row['path']
        reference=native.get(name)
        require(type(reference) is dict and reference.get('sha256')==row['source_sha256']
            and profile['pins'].get(reference['path'])==row['source_sha256']
            and hashlib.sha256(read_raw(project,reference['path'])).hexdigest()==row['source_sha256'],
            'native_observer_native_pin_before_import')
        require(module==name[:-3].replace('/','.') and type(row.get('classes')) is list,
            'native_observer_module_inventory')
    observations=[]
    for module,row in inventory['modules'].items():
        loaded=importlib.import_module(module)
        reference=native[row['path']]
        origin=str(project/reference['path'])
        spec=vars(loaded).get('__spec__')
        loader=vars(loaded).get('__loader__')
        require(vars(loaded).get('__file__')==origin and spec is not None and
            spec.origin==origin and type(loader).__module__=='config.native_profile_loader'
            and type(loader).__name__=='_Loader' and getattr(loader,'path',None)==project/reference['path']
            and type(getattr(loader,'raw',None)) is bytes and
            hashlib.sha256(loader.raw).hexdigest()==row['source_sha256'],
            'native_observer_ordinary_loader_identity')
        observations.append(dict(module=module,origin=origin,
            loader_module=type(loader).__module__,loader_type=type(loader).__name__,
            source_sha256=row['source_sha256'],classes=list(row['classes'])))
    diagnostic_name='hedgehog.kernel.diagnostic_telemetry_v01'
    diagnostic_ref=native[diagnostic_name.replace('.','/')+'.py']
    diagnostic_raw=read_raw(project,diagnostic_ref['path'])
    require(hashlib.sha256(diagnostic_raw).hexdigest()==diagnostic_ref['sha256']
        and profile['pins'].get(diagnostic_ref['path'])==diagnostic_ref['sha256'],
        'native_observer_diagnostic_pin')
    diagnostics=importlib.import_module(diagnostic_name)
    diagnostic_loader=vars(diagnostics).get('__loader__')
    require(vars(diagnostics).get('__file__')==str(project/diagnostic_ref['path']) and
        type(diagnostic_loader).__module__=='config.native_profile_loader' and
        type(diagnostic_loader).__name__=='_Loader' and
        hashlib.sha256(diagnostic_loader.raw).hexdigest()==diagnostic_ref['sha256'],
        'native_observer_diagnostic_loader')
    reports=load_helper(project,P30+'/proof_reports.py',raw_helpers[P30+'/proof_reports.py'])
    consumers=load_helper(project,P18+'/proof_consumers.py',raw_helpers[P18+'/proof_consumers.py'])
    candidate_pins={name:reference['sha256'] for name,reference in native.items()}
    return dict(profile=profile,type_inventory=inventory,candidate_pins=candidate_pins,
        reports=reports,consumers=consumers,diagnostics=diagnostics,
        module_observations=observations,helper_pins=helper_pins,selected_type_inventory_ref=selected)


def admitted_entrypoint(registry,callback):
    """Bind a finite public entrypoint to its exact already pinned module function."""
    module_name='hedgehog.kernel.continuous_delta_runtime_v01'
    require(type(callback)is types.FunctionType and callback.__module__==module_name,
        'native_observer_entrypoint_identity')
    symbol=module_name+'.'+callback.__name__
    contract=registry['reports'].entrypoint_contract(symbol)
    module=sys.modules[module_name]
    require(vars(module).get(callback.__name__)is callback and callback.__globals__ is vars(module)
        and callback.__code__.co_filename==vars(module)['__file__'],
        'native_observer_entrypoint_identity')
    row=registry['profile']['native_files'][module_name.replace('.','/')+'.py']
    return dict(contract=contract,source_ref=dict(path=row['path'],sha256=row['sha256']),
        binding='EXACT_PINNED_PUBLIC_FUNCTION_PASSED_AND_CALLED_BY_ORDINARY_ADAPTER')


def preflight_report_writer(project,profile,workspace):
    """Source-admitted ordinary-loader fixture; no native validator or D/E runs.

    The nominal report is deliberately constructed as a labelled FAIL fixture.
    It proves passive type projection/storage/readback and earns no progress.
    """
    project,workspace=Path(project),Path(workspace)
    require(workspace.is_absolute() and workspace.is_relative_to(project)
        and workspace.is_dir() and not workspace.is_symlink(),
        'native_observer_preflight_workspace')
    registry=prepare_registry(project,profile)
    budget=registry['reports'].SharedObservationBudget()
    def unavailable(_component,_code,**_diagnostic):
        raise ValueError('native_observer_preflight_output_failed')
    projector=registry['consumers'].ProducedConsumers(workspace,registry['type_inventory'],
        registry['candidate_pins'],(),shared_budget=budget,availability=unavailable)
    preflight_entrypoint=sys.modules['hedgehog.kernel.continuous_delta_runtime_v01'].run_continuous_delta_runtime_v01
    binding=admitted_entrypoint(registry,preflight_entrypoint)
    reports=registry['reports'].ProducedReports(workspace,projector,budget,(),
        entrypoint=binding['contract']['entrypoint'],availability=unavailable)
    report_type=projector.types['hedgehog.kernel.fractal_runtime_v02.FractalRuntimeValidationReportV02']
    report=report_type(validation_report_id='fixture:p28:typed_failure',
        validation_target='P28_PASSIVE_STORAGE_PREFLIGHT',validated_object_id=None,
        status='FAIL',failure_stage='P28_FIXTURE',reason_codes=('FIXTURE_NOT_NATIVE_RESULT',),
        source_reason_codes=(),return_to_root_required=True,root_review_required=True,
        authority_created=False,permission_created=False,action_commit_packet_created=False,
        final_output_created=False,drs_write_created=False,real_world_effects_count=0)
    projector.nominal(report,'hedgehog.kernel.fractal_runtime_v02.FractalRuntimeValidationReportV02')
    record=dict(schema='radik.p28.report_writer_preflight.v02',
        status='FIXTURE_TYPED_FAILURE_REPORT_NOT_ACTUAL_NATIVE_REPORT',
        material_graph=projector.project(report),native_validation_performed=False,
        useful_checkpoint=False,native_acceptance_inferred=False)
    raw=canonical(record)
    reference=reports.storage.persist('d_cell_proposal_report_child.json',raw)
    bound=dict(path=str((workspace/reference['path']).relative_to(project)),
        sha256=reference['sha256'],size_bytes=reference['size_bytes'])
    from .witness_graph import load_graph
    load_graph(workspace,record['material_graph'])
    require(read_raw(project,bound['path'])==raw and report.status!='PASS',
        'native_observer_preflight_readback')
    return put(project,workspace,'preflight_result.json',dict(
        schema='radik.p28.native_report_writer_preflight_result.v01',status='PASS',
        modules=registry['module_observations'],helper_pins=registry['helper_pins'],
        report_ref=bound,nominal_report_type=report_type.__module__+'.'+report_type.__name__,
        report_status=report.status,checkpoint_emissions=0,native_validator_calls=0,
        native_D_E_Work_calls=0,AUTH_provider_SAVE_calls=0))


class _AggregateCosts:
    """One synchronous collector: aggregate intervals, never measured live values.

    Exclusive time subtracts directly nested measured intervals only. Unmeasured
    work and measurement bookkeeping remain included; inclusive rows overlap.
    """
    def __init__(self):
        self.origin=(os.getpid(),threading.get_ident())
        self.rows={};self.stack=[];self.invalid=False
        self.bookkeeping=[0,0,0];self.clock_samples=0
        self.callbacks=0;self.maximum_depth=0

    def stamp(self):
        self.clock_samples+=1
        return (time.monotonic_ns(),time.process_time_ns(),time.thread_time_ns())

    def check(self):
        require(self.origin==(os.getpid(),threading.get_ident()),
            'native_observer_cost_origin')

    def enter(self,category,label):
        begin=self.stamp();self.check()
        require(category in ('CONTEXT','VALIDATION','SEMANTIC','OBSERVER','REPORT_IO')
            and type(label)is str and 0<len(label)<=256,
            'native_observer_cost_label')
        key=(category,label)
        if key not in self.rows:
            require(len(self.rows)<192,'native_observer_cost_rows')
            self.rows[key]=dict(started=0,completed=0,raised=0,
                inclusive_ns=[0,0,0],exclusive_ns=[0,0,0])
        require(len(self.stack)<128,'native_observer_cost_depth')
        row=self.rows[key];row['started']+=1
        ticket=dict(key=key,start=None,children=[0,0,0])
        self.stack.append(ticket);self.callbacks+=1
        self.maximum_depth=max(self.maximum_depth,len(self.stack))
        ticket['start']=self.stamp()
        for i in range(3):self.bookkeeping[i]+=ticket['start'][i]-begin[i]
        return ticket

    def exit(self,ticket,raised):
        end=self.stamp();self.check()
        require(self.stack and self.stack[-1]is ticket,
            'native_observer_cost_stack')
        inclusive=[end[i]-ticket['start'][i]for i in range(3)]
        exclusive=[inclusive[i]-ticket['children'][i]for i in range(3)]
        require(all(value>=0 for value in inclusive+exclusive),
            'native_observer_cost_clock')
        self.stack.pop();row=self.rows[ticket['key']]
        row['completed']+=1;row['raised']+=int(bool(raised))
        for i in range(3):
            row['inclusive_ns'][i]+=inclusive[i]
            row['exclusive_ns'][i]+=exclusive[i]
            if self.stack:self.stack[-1]['children'][i]+=inclusive[i]
        self.callbacks+=1
        after=self.stamp()
        for i in range(3):self.bookkeeping[i]+=after[i]-end[i]

    def snapshot(self):
        self.check()
        names=('wall_ns','process_cpu_ns','thread_cpu_ns')
        def vector(values):return dict(zip(names,values))
        return dict(schema='radik.native_observer.aggregate_costs.v01',
            status='INCOMPLETE'if self.invalid or self.stack else'COMPLETE',
            rows=[dict(category=category,label=label,started=row['started'],
                completed=row['completed'],raised=row['raised'],
                inclusive=vector(row['inclusive_ns']),
                exclusive_among_measured_intervals=vector(row['exclusive_ns']))
                for (category,label),row in sorted(self.rows.items())],
            open_intervals=[dict(category=row['key'][0],label=row['key'][1])
                for row in self.stack],maximum_depth=self.maximum_depth,
            clock_samples=self.clock_samples,enter_exit_callbacks=self.callbacks,
            bracketed_clock_bookkeeping=vector(self.bookkeeping),
            bookkeeping_scope='MEASURED_ENTER_EXIT_BOOKKEEPING_OVERLAPS_PARENT_EXCLUSIVE_TIME; '
                'FINAL_CLOCK_READ_AND_SNAPSHOT_PERSISTENCE_NOT_INCLUDED',
            exclusive_scope='SUBTRACT_DIRECT_MEASURED_CHILD_INTERVALS_ONLY',
            inclusive_times_additive=False,live_values_retained=False,
            native_acceptance_or_authority_created=False)


def _cost_callback(label):
    def decorate(function):
        def measured(self,*args,**kwargs):
            return self._cost_call('OBSERVER',label,function,self,*args,**kwargs)
        return measured
    return decorate


class ReportObserver:
    def __init__(self,controller,event_sink,workspace,*,profile,e_call_id,native_entrypoint,input_refs=()):
        self.controller=controller
        self.project=Path(controller.client.project)
        self.workspace=Path(workspace)
        require(self.workspace.is_absolute() and self.workspace.is_relative_to(self.project)
            and self.workspace.is_dir() and not self.workspace.is_symlink(),
            'native_observer_workspace')
        info=self.workspace.lstat()
        require(info.st_uid==os.geteuid() and not stat.S_IMODE(info.st_mode)&0o022,
            'native_observer_workspace_mode')
        self.event_sink=event_sink
        require(callable(event_sink),'native_observer_event_sink')
        self.e_call_id=safe_token(e_call_id)
        self.main_ident=threading.get_ident()
        self.semantic_stack=[]
        self.costs=_AggregateCosts();self._cost_wrappers=[];self._body_cost_ticket=None
        self._cost_unrestored=[];self._cost_diagnostic_failures=[]
        self.secondary_codes=[]
        self.primary_failure=None
        self.closed=False
        self.native_status=None
        self.active_kind='UNKNOWN';self.active_stage='OBSERVER_PREPARE'
        self.diagnostic_ref=None;self.observer_inventory_ref=None
        self.registry=None;self.registry_ref=None;self.entrypoint_binding=None
        self.consumers=None;self.reports=None;self.budget=None;self.completed_report_refs=[]
        try:
            self.registry=self._cost_call('OBSERVER','REGISTRY_PREPARATION',prepare_registry,self.project,profile)
            self.entrypoint_binding=admitted_entrypoint(self.registry,native_entrypoint)
            self.registry_ref=self._cost_call('REPORT_IO','REGISTRY_CANONICAL_WRITE_READBACK',put,self.project,self.workspace,'nominal_registry.json',dict(
                schema='radik.p28.native_observer_registry.v01',
                modules=self.registry['module_observations'],helper_pins=self.registry['helper_pins'],
                selected_type_inventory_ref=self.registry['selected_type_inventory_ref'],
                entrypoint_binding=self.entrypoint_binding,native_execution=False,native_authority_restored=False))
            refs=[]
            for ref in input_refs:
                require(type(ref) is dict and set(ref)=={'path','sha256','size_bytes'},
                    'native_observer_prerequisite_ref')
                raw=read_raw(self.project,ref['path'])
                require(len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
                    'native_observer_prerequisite_readback')
                refs.append(dict(ref))
            budget=self.registry['reports'].SharedObservationBudget()
            self.budget=budget
            self.consumers=self.registry['consumers'].ProducedConsumers(self.workspace,
                self.registry['type_inventory'],self.registry['candidate_pins'],refs,
                shared_budget=budget,availability=self.availability)
            self.reports=self.registry['reports'].ProducedReports(self.workspace,self.consumers,
                budget,refs,entrypoint=self.entrypoint_binding['contract']['entrypoint'],
                availability=self.availability)
            self.consumers.reporting_binding=dict(e_call_id=self.e_call_id,
                source_identity_sha256=hashlib.sha256(canonical(profile['pins'])).hexdigest(),
                nominal_registry_ref=dict(self.registry_ref),
                entrypoint=self.entrypoint_binding['contract']['entrypoint'])
            self._install_cost_wrappers()
    
        except RequiredNativeWitnessLoss:
            self._restore_cost_wrappers()
            raise
        except BaseException as error:
            self._restore_cost_wrappers()
            self.availability('OBSERVER_INITIALIZATION','REQUIRED_OUTPUT_INITIALIZATION_FAILED',
                diagnostic=dict(report_kind='UNKNOWN',stage='OBSERVER_INITIALIZATION',
                    error_class=type(error).__name__))

    def _cost_secondary(self,code):
        self.costs.invalid=True
        try:self.secondary(code)
        except BaseException:
            # Measurement cleanup must never replace an already unwinding
            # native/report primary, even when optional diagnostics fail too.
            try:
                if code not in self._cost_diagnostic_failures and len(self._cost_diagnostic_failures)<32:
                    self._cost_diagnostic_failures.append(code)
            except BaseException:pass

    def _cost_call(self,category,label,callback,*args,**kwargs):
        ticket=self.costs.enter(category,label);raised=False
        try:return callback(*args,**kwargs)
        except BaseException:
            raised=True
            raise
        finally:
            try:self.costs.exit(ticket,raised)
            except BaseException:
                self._cost_secondary('COST_ACCOUNTING_FAILED')
                if not raised:raise

    def _install_cost_wrappers(self):
        # These helpers were freshly compiled for this observer. Their original
        # callables and all returned objects/exceptions are preserved unchanged.
        bindings=(
            (self.consumers,'project','OBSERVER','NOMINAL_PROJECTION'),
            (self.consumers,'persist','REPORT_IO','PASSIVE_WRITE_AND_READBACK'),
            (self.reports.storage,'persist','REPORT_IO','REPORT_WRITE_AND_READBACK'),
            (self.reports.storage,'readback','REPORT_IO','REPORT_READBACK'),
            (self.reports.storage,'append_binding','REPORT_IO','JOURNAL_WRITE_AND_READBACK'),
            (self.registry['reports'],'canonical','OBSERVER','REPORT_CANONICALIZATION'))
        for owner,name,category,label in bindings:
            original=getattr(owner,name);existed=name in vars(owner)
            def measured(*args,_original=original,_category=category,_label=label,**kwargs):
                return self._cost_call(_category,_label,_original,*args,**kwargs)
            self._cost_wrappers.append((owner,name,original,measured,existed))
            setattr(owner,name,measured)

    def _restore_cost_wrappers(self):
        while self._cost_wrappers:
            owner,name,original,measured,existed=self._cost_wrappers.pop()
            already_restored=False
            try:
                current=vars(owner)
                already_restored=(current.get(name)is original)if existed else name not in current
                if not already_restored and getattr(owner,name)is not measured:
                    self._cost_secondary('COST_WRAPPER_CHANGED')
            except BaseException:
                self._cost_secondary('COST_WRAPPER_IDENTITY_CHECK_FAILED')
            if already_restored:continue
            try:
                if existed:setattr(owner,name,original)
                else:delattr(owner,name)
            except BaseException:
                self._cost_secondary('COST_WRAPPER_RESTORE_FAILED')
                # A failed attribute operation may have completed before it
                # raised. Keep its closure unconfirmed, never report zero.
                try:self._cost_unrestored.append(dict(attribute=name,closure='UNCONFIRMED'))
                except BaseException:pass

    def aggregate_cost_snapshot(self):
        value=self.costs.snapshot()
        value['helper_wrappers_remaining']=len(self._cost_wrappers)+len(self._cost_unrestored)
        value['helper_restoration_unconfirmed']=list(self._cost_unrestored)
        value['diagnostic_recording_failures']=list(self._cost_diagnostic_failures)
        value['coverage_limitations']=[
            'OBSERVE_E_CONTEXT includes the native call plus caller-side validation/persistence inside the context; it is not native-entrypoint-only time.',
            'Only existing diagnostic validation and semantic boundaries are timed; no standalone D_PREFIX label exists.',
            'Report canonicalization is measured per complete report, never per primitive.',
            'Passive projection includes its internal primitive canonicalization; passive consume remainder includes streaming serialization.',
            'Passive persistence and binding-journal persistence combine write, fsync and readback; report-file readback has a separate nested row.',
            'Observer callback totals include required witness work and callbacks; bracketed clock bookkeeping is overlapping instrumentation cost.',
            'The saved observer inventory snapshot precedes its own serialization/write/readback; a post-close snapshot includes that completed tail.']
        return value

    def begin_body_cost(self):
        require(self._body_cost_ticket is None,'native_observer_cost_body_duplicate')
        try:self._body_cost_ticket=self.costs.enter('CONTEXT','OBSERVE_E_CONTEXT')
        except BaseException:
            self.costs.invalid=True
            raise

    def end_body_cost(self,*,body_failed):
        ticket=self._body_cost_ticket;self._body_cost_ticket=None
        try:self.costs.exit(ticket,body_failed)
        except BaseException:
            self._cost_secondary('COST_BODY_CLOSURE_FAILED')
            if not body_failed:raise

    def main_only(self):
        if threading.get_ident()!=self.main_ident:
            self.availability('REPORT_BODY','FOREIGN_THREAD_REFUSED')

    def observer_put(self,name,value):
        require(name in ('required_witness_failure.json','observer_inventory.json'),
            'native_observer_inventory_name')
        capacity=262144
        raw=self._cost_call('OBSERVER','OBSERVER_CANONICAL_PRECHECK',canonical,value)
        require(len(raw)<=capacity,'native_observer_inventory_bound')
        ticket=None if self.budget is None else self.budget.reserve('observer',name,len(raw))
        ref=self._cost_call('REPORT_IO','OBSERVER_INVENTORY_CANONICAL_WRITE_READBACK',
            put,self.project,self.workspace,name,value,cap=capacity)
        if ticket is not None:
            self.budget.observed_write(ticket,len(raw));self.budget.acknowledge(ticket)
        return ref

    def report_snapshot(self):
        return dict(status='NOT_INITIALIZED')if self.reports is None else self.reports.diagnostic_snapshot()

    def budget_snapshot(self):
        return dict(status='NOT_INITIALIZED')if self.budget is None else self.budget.snapshot()

    def snapshot(self,*,body_failed):
        return dict(schema='radik.p30.native_report_observer_inventory.v03',
            status='PARTIAL_BODY_FAILED'if body_failed else'REPORTS_READ_BACK_NOT_SEMANTIC_ACCEPTANCE'
                if self.native_status=='PASS'else'RETURNED_NONPASS_REPORT',
            registry_ref=self.registry_ref,entrypoint_binding=self.entrypoint_binding,body_failed=body_failed,
            reporting_profile='FULL_WITNESS_GRAPH_V02',
            witness_graph_counts=None if self.consumers is None else dict(self.consumers.graph_store.counters),
            native_overall_report_status=self.native_status,consumer_refs=[]if self.consumers is None else list(self.consumers.files),
            passive_attempted_kinds=[]if self.consumers is None else sorted(self.consumers.attempted),
            report_state=self.report_snapshot(),
            consumer_inventory_ref=getattr(self,'consumer_inventory_ref',None),
            report_inventory_ref=getattr(self,'report_inventory_ref',None if self.reports is None else self.reports.inventory_ref),
            completed_report_refs=self.completed_report_refs,primary_witness_failure=self.primary_failure,
            required_witness_diagnostic_ref=self.diagnostic_ref,secondary_codes=list(self.secondary_codes),
            semantic_stack_at_close=[row[0]for row in self.semantic_stack],
            shared_budget_snapshot=self.budget_snapshot(),
            budget_snapshot_scope='BEFORE_THIS_OBSERVER_INVENTORY_ATTEMPT',
            aggregate_costs=self.aggregate_cost_snapshot(),
            no_replay=True,native_acceptance_inferred=False,native_authority_restored=False)

    def publish_inventory(self,*,body_failed):
        if self.observer_inventory_ref is None:
            self.active_kind='OBSERVER_INVENTORY';self.active_stage='OBSERVER_INVENTORY_CLOSURE'
            self.observer_inventory_ref=self.observer_put('observer_inventory.json',self.snapshot(body_failed=body_failed))
        return self.observer_inventory_ref

    def availability(self,component,code,*,diagnostic=None):
        failure=dict(phase='REQUIRED_WITNESS_AVAILABILITY',
            error_class='RequiredNativeWitnessLoss',code=safe_token(code))
        if self.primary_failure is None:
            self.primary_failure=failure
            detail={}if diagnostic is None else dict(diagnostic)
            kind=detail.get('report_kind',self.active_kind)
            stage=detail.get('stage',self.active_stage)
            error_class=detail.get('error_class','UNRECORDED_BY_LEGACY_CONSUMER')
            metadata=dict(component=safe_token(component),e_call_id=self.e_call_id,
                report_kind=safe_token(kind),stage=safe_token(stage),primary_code=failure['code'],
                primary_error_class=safe_token(error_class))
            record=dict(schema='radik.p30.required_witness_diagnostic.v01',**metadata,
                primary_failure=failure,entrypoint_binding=self.entrypoint_binding,
                passive_attempted_kinds=[]if self.consumers is None else sorted(self.consumers.attempted),
                passive_failure_records=[]if self.consumers is None else list(self.consumers.failures),
                legacy_passive_original_exception='NOT_RECORDED_BY_LEGACY_CONSUMER',
                report_state=self.report_snapshot(),
                consumer_refs=[]if self.consumers is None else list(self.consumers.files),completed_report_refs=list(self.completed_report_refs),
                shared_budget_snapshot=self.budget_snapshot(),
                budget_snapshot_scope='BEFORE_THIS_DIAGNOSTIC_ATTEMPT',
                exception_text_locals_or_live_values_retained=False,native_acceptance_inferred=False)
            try:
                self.diagnostic_ref=self.observer_put('required_witness_failure.json',record)
                metadata['diagnostic_ref']=dict(self.diagnostic_ref)
            except BaseException:
                self.secondary('REQUIRED_DIAGNOSTIC_PERSIST_FAILED')
            try:self.publish_inventory(body_failed=True)
            except BaseException:self.secondary('REQUIRED_PARTIAL_INVENTORY_PERSIST_FAILED')
            try:self.event_sink('REQUIRED_WITNESS_UNAVAILABLE','E',failure=failure,**metadata)
            except BaseException:os._exit(EMERGENCY_IO_EXIT)
        raise RequiredNativeWitnessLoss(self.primary_failure['code'])

    def secondary(self,code):
        if code.startswith('COST_')or code in ('TELEMETRY_SPAN_FAILED','TELEMETRY_INTERRUPTED_WHILE_UNWINDING'):
            self.costs.invalid=True
        if code not in self.secondary_codes and len(self.secondary_codes)<32:
            self.secondary_codes.append(safe_token(code))

    def enter(self,label,value):
        self.main_only()
        require(label in self.registry['diagnostics'].LABELS,'native_observer_cost_native_label')
        return self.costs.enter('VALIDATION',label)

    def exit(self,ticket,raised):
        self.main_only()
        self.costs.exit(ticket,raised)

    def semantic_enter(self,stage):
        self.main_only()
        require(len(self.semantic_stack)<32,'native_observer_semantic_depth')
        ticket=(safe_token(stage),self.costs.enter('SEMANTIC',stage))
        self.semantic_stack.append(ticket)
        return ticket

    def semantic_exit(self,ticket,raised):
        self.main_only()
        require(self.semantic_stack and self.semantic_stack[-1] is ticket,
            'native_observer_semantic_stack')
        self.costs.exit(ticket[1],raised)
        self.semantic_stack.pop()

    @_cost_callback('PROGRESS_PULSE')
    def progress(self,kind,factory):
        # Producer pulses/queue changes are liveness. Do not evaluate or retain
        # their live factories and never turn them into semantic readbacks.
        self.main_only()

    @_cost_callback('PASSIVE_CALLBACK')
    def produced(self,kind,factory):
        self.main_only()
        self.active_kind=kind;self.active_stage='PASSIVE_FACTORY'
        try:value=self._cost_call('OBSERVER','PASSIVE_FACTORY',factory)
        except BaseException as error:
            self.availability('PASSIVE_BODY','PASSIVE_FACTORY_FAILED',diagnostic=dict(
                report_kind=kind,stage='PASSIVE_FACTORY',error_class=type(error).__name__))
        self.active_stage='PASSIVE_CONSUME'
        if self._cost_call('OBSERVER','PASSIVE_CONSUME',
                self.registry['consumers'].consume_produced_v01,self.consumers,kind,lambda:value) is None:
            self.availability('PASSIVE_BODY','REQUIRED_OUTPUT_MISSING')

    def is_useful(self,kind,value):
        # P18 shape() has already asserted the exact loaded nominal report type.
        field=PASS_FIELDS.get(kind)
        if field is not None:
            return value[field].status=='PASS'
        if kind=='D_COMPLETE_RESULTS_REPORTS':
            return bool(value['reports']) and all(row.status=='PASS' for row in value['reports'])
        # E_PAIR2_CORE is Root material, and E_BINDING_VALIDATION is an append
        # journal prefix; neither supplies a stable useful report checkpoint.
        return False

    @_cost_callback('OVERALL_REPORT_CALLBACK')
    def native_return(self,report):
        """Observe the same overall returned report; no validator is invoked here."""
        self.main_only()
        require(self.native_status is None,'native_observer_duplicate_overall_report')
        self.consumers.nominal(report,
            'hedgehog.kernel.continuous_delta_runtime_v01.ContinuousDeltaValidationReportV01')
        self.native_status=safe_token(report.status)

    @_cost_callback('REPORT_CALLBACK')
    def reported(self,kind,factory):
        self.main_only()
        self.active_kind=kind;self.active_stage='REPORT_FACTORY'
        try:
            value=self._cost_call('OBSERVER','REPORT_FACTORY',factory)
            self.active_stage='REPORT_SHAPE';self._cost_call('OBSERVER','REPORT_SHAPE',self.reports.shape,kind,value)
            self.active_stage='REPORT_STATUS';useful=self.is_useful(kind,value)
            self.active_stage='REPORT_CONSUME'
            ref=self._cost_call('OBSERVER','REPORT_CONSUME',
                self.registry['reports'].consume_report_v01,self.reports,kind,lambda:value)
            value=None
            if ref is None:
                self.availability('REPORT_BODY','REQUIRED_OUTPUT_MISSING')
            if useful:
                name=str((self.workspace/ref['path']).relative_to(self.project))
                raw=self._cost_call('REPORT_IO','COMPLETED_REPORT_READBACK',read_raw,self.project,name)
                require(len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
                    'native_observer_completed_report_readback')
                # Availability covers the entire typed archive graph. Parent repeats
                # this check on the exact header before crediting its ACK.
                from .witness_graph import verify_report
                self._cost_call('REPORT_IO','COMPLETED_WITNESS_CLOSURE_READBACK',
                    verify_report,self.workspace,json.loads(raw),
                    expected_source_identity=self.consumers.reporting_binding['source_identity_sha256'])
                bound=dict(path=name,sha256=ref['sha256'],size_bytes=ref['size_bytes'])
                self.completed_report_refs.append(bound)
                try:
                    self._cost_call('OBSERVER','READBACK_EVENT_SINK',self.event_sink,'REPORT_READBACK_ACK','E',useful=True,
                        e_call_id=self.e_call_id,report_kind=kind,readback_ref=bound,
                        native_acceptance_inferred=False)
                except BaseException:
                    os._exit(EMERGENCY_IO_EXIT)
        except RequiredNativeWitnessLoss:
            raise
        except BaseException as error:
            code=(error.args[0]if type(error)is ValueError and len(error.args)==1 and
                type(error.args[0])is str and error.args[0]in self.registry['reports'].CODES else
                'REPORT_FACTORY_FAILED'if self.active_stage=='REPORT_FACTORY'else'REQUIRED_OUTPUT_REPORT_FAILED')
            self.availability('REPORT_BODY',code,diagnostic=dict(report_kind=kind,
                stage=self.active_stage,error_class=type(error).__name__))

    def finish(self,*,body_failed):
        if self.closed:
            return
        self.closed=True
        try:
            self.active_kind='OVERALL_NATIVE_REPORT';self.active_stage='NATIVE_RETURN_REQUIRED'
            if not body_failed:
                require(self.native_status is not None,'native_observer_overall_report_missing')
            complete=not body_failed and self.native_status=='PASS'
            if complete:
                self.active_kind='PASSIVE_INVENTORY';self.active_stage='PASSIVE_INVENTORY_CLOSURE'
                self.consumer_inventory_ref=self._cost_call('OBSERVER','PASSIVE_FINISH',self.consumers.finish)
                self.active_kind='REPORT_INVENTORY';self.active_stage='REPORT_INVENTORY_CLOSURE'
                self.report_inventory_ref=self._cost_call('OBSERVER','REPORT_FINISH',self.reports.finish)
            # An interrupted body naturally lacks later reports. Preserve its exact
            # primary by publishing a partial inventory without imposing success's
            # required-kind completeness predicate or repeating any uncertain write.
            self._restore_cost_wrappers()
            return self.publish_inventory(body_failed=body_failed)
        finally:
            self._restore_cost_wrappers()


@contextmanager
def observe_e(controller,event_sink,workspace,*,native_entrypoint,profile=None,e_call_id=None,input_refs=()):
    """Attach only around the same actual public E; reset its ContextVar on exit."""
    if profile is None:
        profile=getattr(controller,'_ordinary_profile_manifest',None)
    require(type(profile) is dict,'native_observer_admitted_profile_required')
    if e_call_id is None:
        e_call_id=getattr(controller,'_owner_e_call_id',None)
    observer=ReportObserver(controller,event_sink,workspace,profile=profile,
        e_call_id=e_call_id,native_entrypoint=native_entrypoint,input_refs=input_refs)
    diagnostics=observer.registry['diagnostics']
    token=diagnostics.activate_diagnostic_telemetry_v01(observer)
    failed=False
    try:
        observer.begin_body_cost()
        yield observer
    except BaseException:
        failed=True
        raise
    finally:
        try:
            if observer._body_cost_ticket is not None:
                observer.end_body_cost(body_failed=failed)
        except BaseException:
            failed=True
            raise
        finally:
            if failed:
                observer.active_kind='TELEMETRY';observer.active_stage='TELEMETRY_RESET_DURING_UNWIND'
                try:diagnostics.reset_diagnostic_telemetry_v01(token)
                except BaseException:observer.secondary('TELEMETRY_RESET_DURING_UNWIND_FAILED')
                try:observer.finish(body_failed=True)
                except BaseException:observer.secondary('PARTIAL_OBSERVER_INVENTORY_DURING_UNWIND_FAILED')
            else:
                observer.active_kind='TELEMETRY';observer.active_stage='TELEMETRY_RESET'
                try:diagnostics.reset_diagnostic_telemetry_v01(token)
                except BaseException as error:
                    observer.availability('TELEMETRY','REQUIRED_COLLECTOR_RESET_FAILED',diagnostic=dict(
                        report_kind='TELEMETRY',stage='TELEMETRY_RESET',error_class=type(error).__name__))
                try:observer.finish(body_failed=False)
                except RequiredNativeWitnessLoss:raise
                except BaseException as error:
                    observer.availability('REPORT_INVENTORY','REQUIRED_OUTPUT_INVENTORY_FAILED',diagnostic=dict(
                        report_kind=observer.active_kind,stage=observer.active_stage,error_class=type(error).__name__))
