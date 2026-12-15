"""Scoped loading and observation for two unchanged native PURE workers.

The adapted Stage07 startup observer retains its schema and environment names;
the explicit clock mode permits a null operation deadline for this profile.
Those names identify inherited observation, not a repeated Stage07 scenario.
Only the frozen native parent creates, times, kills and reaps each worker.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from config import stage07_io as io

_ACTIVE = None
_HOOK_INSTALLED = False


def _audit(event, args):
    active = _ACTIVE
    if active is None:
        return
    if event == 'subprocess.Popen':
        active._allow_worker(args)
    elif event in ('os.system', 'os.fork', 'os.forkpty', 'os.exec', 'os.posix_spawn',
            'socket.__new__', 'socket.connect', 'socket.bind'):
        raise ValueError('stage08_pure_unadmitted_process_or_network')


class WorkerRoute:
    """Finite observer context, with no modification to native worker code."""
    def __init__(self, *, folder, manifest_ref, operation_id, deadline_ns,
            evidence_sink, span_id='stage08_pure_connected', bank_workers=None):
        io.require(bank_workers is None or type(bank_workers) is int and bank_workers in (1,2), 'bank_worker_batch_size')
        self.bank = bank_workers is not None
        self.count = bank_workers or 2
        self.output_cap = 262144 if self.bank else 65536
        self.folder = Path(folder)
        io.require(self.folder.is_absolute() and self.folder.resolve() == self.folder
            and not self.folder.exists() and not self.folder.is_symlink(), 'stage08_worker_fresh_folder')
        io.require(deadline_ns is None or type(deadline_ns) is int and time.monotonic_ns() < deadline_ns,
            'stage08_worker_operation_expired')
        self.manifest_ref, self.deadline_ns = dict(manifest_ref), deadline_ns
        self.operation_id, self.sink, self.span_id = operation_id, evidence_sink, span_id
        self.manifest = json.loads(io.read_ref(self.manifest_ref))
        self.pins = {row['path']: row for row in self.manifest['files']}
        io.require(len(self.pins) == len(self.manifest['files']), 'stage08_worker_unique_source_inventory')
        self.worker_path = str(Path(self.manifest['reference_root']) / 'hedgehog/wasm_pure_worker_v01.py')
        self.io_path = str(Path(self.manifest['candidate_root']) / 'config/stage07_io.py')
        self.observer_path = str(Path(self.manifest['candidate_root']) / 'config/worker_bootstrap/sitecustomize.py')
        io.require(str(Path(io.__file__).absolute()) == self.io_path
            and all(path in self.pins for path in (self.worker_path, self.io_path, self.observer_path)),
            'stage08_worker_source_closure')
        self.intents, self.results = [], []
        self.entered = self.observed = False

    def _current(self):
        io.require(self.deadline_ns is None or time.monotonic_ns() < self.deadline_ns,
            'stage08_worker_operation_expired')
        io.require(io.read_ref(self.manifest_ref) == self.manifest_raw, 'stage08_worker_manifest_changed')
        for path in (self.worker_path, self.io_path, self.observer_path):
            io.read_ref(self.pins[path])
        io.require(not list(Path(self.manifest['site_root']).glob('*.pth')), 'stage08_worker_pth_surface_changed')
        for path in self.manifest['startup_absent_paths']:
            io.require(not Path(path).exists() and not Path(path).is_symlink(), 'stage08_worker_startup_surface_changed')

    def __enter__(self):
        global _ACTIVE, _HOOK_INSTALLED
        io.require(not self.entered and _ACTIVE is None, 'stage08_worker_route_not_reentrant')
        self.manifest_raw = io.read_ref(self.manifest_ref)
        for row in self.manifest['files']:
            io.read_ref(row)
        self._current()
        self.folder.mkdir(mode=0o700)
        self.records = self.folder / 'worker_records'
        self.temporary = self.folder / 'worker_tmp'
        self.records.mkdir(mode=0o700); self.temporary.mkdir(mode=0o700)
        self.started_ns = time.monotonic_ns()
        self.launch_ref = io.save(self.folder / 'worker_launch.json',
            dict(schema='radik.stage08.inherited_worker_launch.v01', code_manifest_ref=self.manifest_ref,
                folder=str(self.folder), operation_id=self.operation_id,
                operation_started_ns=self.started_ns, operation_deadline_ns=self.deadline_ns,
                operation_clock_mode='ELAPSED_ONLY' if self.deadline_ns is None else 'BOUNDED',
                max_worker_launches=self.count, bounded_bank_profile=self.bank, observer_schema_inherited_from='Stage07',
                no_model_AUTH_effect_permission=True))
        self.environment = dict(PATH='/usr/bin:/bin', LANG='en_US.UTF-8', PYTHONDONTWRITEBYTECODE='1',
            PYTHONNOUSERSITE='1', PYTHONSAFEPATH='1',
            PYTHONPATH=os.pathsep.join(self.manifest['worker_import_paths']),
            PYTHONPYCACHEPREFIX=str(self.folder / 'worker_bytecode'), TMPDIR=str(self.temporary),
            STAGE07_WORKER_LAUNCH=self.launch_ref['path'], STAGE07_WORKER_PARENT_PID=str(os.getpid()))
        self.previous_environment = os.environ.copy()
        self.previous_tempdir = tempfile.tempdir
        if not _HOOK_INSTALLED:
            sys.addaudithook(_audit)
            _HOOK_INSTALLED = True
        os.environ.clear(); os.environ.update(self.environment)
        tempfile.tempdir = str(self.temporary)
        _ACTIVE, self.entered = self, True
        try:
            self.sink('worker_route_open', dict(launch_ref=self.launch_ref, manifest_ref=self.manifest_ref,
                max_worker_launches=self.count, native_worker_ref=self.pins[self.worker_path],
                observer_ref=self.pins[self.observer_path], environment_values_exported=False))
        except BaseException:
            self._restore()
            raise
        return self

    def _allow_worker(self, args):
        executable, argv, cwd, env = args
        io.require(executable == sys.executable and argv == [sys.executable, '-B', '-m', 'hedgehog.wasm_pure_worker_v01']
            and cwd is None and env == self.environment, 'stage08_exact_native_worker_launch')
        frame, found = sys._getframe(), False
        while frame is not None:
            if frame.f_code.co_filename == self.worker_path and frame.f_code.co_name == 'run_pure_wasm_worker_v01':
                found = True
            frame = frame.f_back
        io.require(found and len(self.intents) < self.count and not self.observed, 'stage08_worker_public_callsite_or_budget')
        self._current()
        native = sys.modules.get('hedgehog.wasm_pure_worker_v01')
        io.require(native is not None and str(Path(native.__file__).absolute()) == self.worker_path
            and native.__spec__.origin == self.worker_path, 'stage08_worker_loaded_native_origin')
        temporary = [p for p in self.temporary.iterdir() if p.is_dir() and not p.is_symlink()]
        io.require(len(temporary) == 1 and temporary[0].name.startswith('radiolaria-pure-worker-'),
            'stage08_worker_single_temporary_scope')
        input_path = temporary[0] / 'input'
        raw = input_path.read_bytes()
        request = json.loads(raw)
        fields = {'source','format','inputs','fuel'}
        if self.bank:
            fields.add('profile')
            io.require(request.get('profile') == 'pure-i32-bounded-8000-v02', 'bank_worker_profile')
        lo,hi,count,size,fuel = (1,8000,8000,4096,1024) if self.bank else (0,255,256,16384,100000)
        io.require(len(raw) <= 65536 and set(request) == fields
            and request['format'] in ('wat', 'wasm')
            and 0 < len(base64.b64decode(request['source'], validate=True)) <= size
            and type(request['fuel']) is int and 0 < request['fuel'] <= fuel
            and 0 < len(request['inputs']) <= count and all(type(v) is int and lo <= v <= hi for v in request['inputs']),
            'stage08_worker_request_contract')
        request_sha = hashlib.sha256(raw).hexdigest()
        job = hashlib.sha256((str(input_path) + '\0' + request_sha).encode()).hexdigest()
        intent = dict(schema='radik.stage07.worker_intent.v1', job_id=job, input_path=str(input_path),
            request_sha256=request_sha, parent_pid=os.getpid(), launch_ref=self.launch_ref,
            native_argv=argv, native_span_id=self.span_id, source_manifest_ref=self.manifest_ref,
            scope='BANK_BOUNDED_NATIVE_V02' if self.bank else 'STAGE08_UNCHANGED_NATIVE_PUBLIC_WORKER')
        reference = io.save(self.records / (job + '_intent.json'), intent)
        self.intents.append(reference)
        self.sink('worker_launch_prepared', dict(intent_ref=reference, ordinal=len(self.intents)))

    def _bytes(self, path, raw):
        io.require(type(raw) is bytes and len(raw) <= self.output_cap, 'stage08_worker_raw_bound')
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return io.reference(path)

    def observe(self, actual_results):
        from hedgehog.wasm_pure_worker_v01 import PureWorkerResultV01
        io.require(self.entered and _ACTIVE is self and not self.observed
            and type(actual_results) in (tuple, list) and len(actual_results) == len(self.intents) == self.count,
            'stage08_worker_result_count')
        observations = []
        for intent_ref, result in zip(self.intents, actual_results):
            io.require(type(result) is PureWorkerResultV01, 'stage08_worker_actual_result_type')
            intent = json.loads(io.read_ref(intent_ref))
            job = intent['job_id']
            failed = self.records / (job + '_failed.json')
            if failed.exists():
                detail = json.loads(failed.read_bytes())
                self.sink('worker_observer_failed', detail)
                raise ValueError(detail['reason'])
            io.require((self.records / (job + '_started.json')).is_file()
                and (self.records / (job + '_closed.json')).is_file(), 'stage08_worker_observer_records_missing')
            start_ref = io.reference(self.records / (job + '_started.json'))
            close_ref = io.reference(self.records / (job + '_closed.json'))
            start, close = json.loads(io.read_ref(start_ref)), json.loads(io.read_ref(close_ref))
            io.require(start['request_sha256'] == close['request_sha256'] == intent['request_sha256']
                and start['pid'] == close['pid'] and start['parent_pid'] == os.getpid()
                and close['started_ref'] == start_ref, 'stage08_worker_observer_binding')
            io.require(hashlib.sha256(result.stdout).hexdigest() == close['stdout_sha256']
                and hashlib.sha256(result.stderr).hexdigest() == close['stderr_sha256']
                and result.status == close['terminal_status'], 'stage08_worker_actual_output_binding')
            io.require(result.process_reaped is True and result.engine_version == '48.0.0'
                and result.profile_version == ('pure-i32-bounded-8000-v02' if self.bank else 'pure-i32-closed-v01') and result.return_code in (0, 1),
                'stage08_worker_reap_or_profile')
            stdout_ref = self._bytes(self.records / (job + '_stdout.raw'), result.stdout)
            stderr_ref = self._bytes(self.records / (job + '_stderr.raw'), result.stderr)
            value = {key: getattr(result, key) for key in ('status', 'reason', 'phase', 'engine_version',
                'profile_version', 'configuration_sha256', 'elapsed_seconds', 'return_code', 'process_reaped', 'measured_fuel')}
            value.update(trials=result.trials, stdout_ref=stdout_ref, stderr_ref=stderr_ref,
                wasm_hex=result.wasm.hex(), wasm_sha256=hashlib.sha256(result.wasm).hexdigest())
            result_ref = io.save(self.records / (job + '_actual_result.json'), value)
            observations.append(dict(intent_ref=intent_ref, started_ref=start_ref, closed_ref=close_ref,
                actual_result_ref=result_ref, process_reaped_basis='ACTUAL_NATIVE_PURE_WORKER_RESULT'))
        self.results, self.observed = observations, True
        self.observation_ref = self.sink('worker_observation_complete', dict(workers=observations,
            worker_count=self.count, native_worker_unchanged=not self.bank, model_calls=0))
        return self.observation_ref

    def _restore(self):
        global _ACTIVE
        if _ACTIVE is self:
            _ACTIVE = None
        if hasattr(self, 'previous_environment'):
            os.environ.clear(); os.environ.update(self.previous_environment)
            tempfile.tempdir = self.previous_tempdir

    def __exit__(self, error_type, error, traceback):
        self._restore()
        report = dict(schema='radik.stage08.worker_route_closed.v01', launched=len(self.intents),
            actual_results_verified=self.observed, operation_id=self.operation_id,
            launch_ref=self.launch_ref, worker_observation_ref=getattr(self, 'observation_ref', None),
            environment_restored=os.environ.copy() == self.previous_environment,
            temporary_directory_restored=tempfile.tempdir == self.previous_tempdir,
            unconfirmed_worker_results=0 if self.observed else len(self.intents),
            elapsed_ns=time.monotonic_ns()-self.started_ns, primary_error_class=None if error is None else type(error).__name__)
        try:
            self.sink('worker_route_closed', report)
        except BaseException:
            if error is None:
                raise
        if error is None:
            io.require(self.observed and report['environment_restored'] and report['temporary_directory_restored'],
                'stage08_worker_route_incomplete')
        return False
