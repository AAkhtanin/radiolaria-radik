"""Isolated station history verification. No network, credentials or live role authority."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import threading

from .contracts import canonical, require

_READS = ContextVar('station_history_worker_inputs', default=None)
_FINAL = ContextVar('station_history_live_join', default=None)


def material(ledger, tasks, selected):
    basis = {k:v for k,v in selected.items() if k not in ('layout','selections')}
    basis['selections'] = [[k,v] for k,v in selected['selections'].items()]
    return canonical([ledger, tasks, basis])


def _supported(project, tasks, selected):
    from config import pilot_reconciliation
    from .station_shift_domain import TOPIC, MODE
    return (selected['layout'].mode == 'RUNTIME' and not (project/pilot_reconciliation.MARKER).exists()
        and all(task['spec']['topic'] == TOPIC and all(
            event['operation_round']['normal_round_scope']['mode'] == MODE
            for event in task['history'] if 'operation_round' in event) for task in tasks['tasks'].values()))


def observed_admin(value):
    if _READS.get() is not None:
        require(value is None,'station_history_reconciliation_changed')


def observed_file(project, name, cap, raw):
    owner = _READS.get()
    if owner is not None:
        require(owner.project == project and owner.files.setdefault((name,cap),raw) == raw,
                'station_history_input_changed')
    return raw


def observed_directory(project,name,names):
    owner = _READS.get()
    if owner is not None:
        require(project == owner.project and owner.dirs.setdefault(name,frozenset(names)) == names,
                'station_history_directory_changed')
    return names


def present(path):
    actual = path.exists()
    owner = _READS.get()
    if owner is not None:
        require(path.parent == owner.project/'state' and owner.presence.setdefault(path,actual) is actual,
                'station_history_presence_changed')
    return actual


def observe_engine(engine):
    owner = _READS.get()
    if owner is not None:
        require(sys.modules.get(engine.__name__) is engine and engine.__name__ in
                ('app.exhibition_cells','app.station_shift_cells'), 'station_history_native_origin')
        checks = _native(engine)
        require(owner.engines.setdefault(engine,checks) == checks, 'station_history_native_changed')


def native_facts(rows):
    return [[row.public_symbol,row.source_utf8,row.source_sha256] for row in rows]


def _native(engine):
    return tuple(engine.hosts.observe_local_capability_code_v01(getattr(engine,name)) for name in
                 ('check_input','check_output','execute'))


class Evidence:
    def __init__(self,project,realm,selected):
        from config import pilot_reconciliation
        self.project, self.realm = project, realm
        self.selected = material(None,None,selected)
        self.marker = project/pilot_reconciliation.MARKER
        self.files, self.dirs, self.presence, self.engines = {}, {}, {}, {}

    def cleared(self):
        from config import pilot_layout
        from config.native_profile_loader import ensure_pilot_data_native
        from . import pilot_state
        require(pilot_layout.current(self.project) is self.realm and not self.marker.exists()
                and material(None,None,pilot_state.basis(self.project,require_current=True)) == self.selected,
                'station_history_worker_realm_changed')
        # The worker has executed only reviewed pure history code and private fixed
        # pipe commands. No parent connect, event callback, auth or current controller
        # can rebind its Python functions, native classes or import environment.
        if self.engines:
            ensure_pilot_data_native(self.project)
        for engine,code in self.engines.items():
            require(code == _native(engine), 'station_history_native_changed')
        for name,names in self.dirs.items():
            require(pilot_state.directory(self.project,name) == names,'station_history_directory_changed')
        for path,was_present in self.presence.items():
            require(path.exists() is was_present,'station_history_presence_changed')
        for (name,cap),expected in self.files.items():
            require(pilot_layout._realm_read(self.realm,name,cap) == expected,'station_history_input_changed')
        require(pilot_layout.current(self.project) is self.realm and not self.marker.exists(),
                'station_history_worker_realm_changed')


def _packet(stream,data):
    stream.write(len(data).to_bytes(8,'big'))
    stream.write(data)
    stream.flush()


def _take(stream, cancelled, length=None):
    if length is None:
        length = int.from_bytes(_take(stream,cancelled,8),'big')
    chunks = bytearray()
    while len(chunks) < length:
        require(not cancelled.is_set(),'station_history_cancelled')
        ready, _, _ = select.select((stream,),(),(),0.25)
        if ready:
            piece=os.read(stream.fileno(),min(65536,length-len(chunks)))
            require(piece,'station_history_worker_disconnected')
            chunks.extend(piece)
    return bytes(chunks)


def serve(build,project,reader,writer):
    from config import pilot_layout, pilot_genesis as g
    from . import pilot_state
    # Entering the code/data layout alone gives no operation, session or model permission.
    with pilot_layout.entered(build,project) as realm, g.station_pin_syntax_scope():
        selected = pilot_state.basis(project,require_current=True)
        ledger_raw,ledger = pilot_state._json(project,pilot_state.LEDGER)
        tasks_raw,tasks = pilot_state._json(project,pilot_state.TASKS)
        if not _supported(project,tasks,selected):
            _packet(writer,b'unsupported')
            return
        ev = Evidence(project,realm,selected)
        ev.files[pilot_state.LEDGER,None] = ledger_raw
        ev.files[pilot_state.TASKS,None] = tasks_raw
        observer = _READS.set(ev)
        try:
            result = pilot_state.validate_history(project,ledger,tasks,selected)
        finally:
            _READS.reset(observer)
        ev.cleared()
        _packet(writer,b'ready')
        _packet(writer,canonical([os.getpid(),build.identity,realm.installation_id]))
        _packet(writer,canonical({engine.__name__:native_facts(rows) for engine,rows in ev.engines.items()}))
        _packet(writer,material(ledger,tasks,selected))
        _packet(writer,canonical(result))
        while True:
            command = reader.read(1)
            if not command:
                break
            require(command == b'C','station_history_worker_command')
            ev.cleared()
            writer.write(b'Y')
            writer.flush()


def validated(project,ledger,tasks,selected):
    from . import pilot_state
    owner = _FINAL.get()
    if owner is None:
        return pilot_state.validate_history(project,ledger,tasks,selected)
    require(owner.origin[:3]==(os.getpid(),threading.get_ident(),project) and owner.origin[3] is selected['layout']
            and material(ledger,tasks,selected)==owner.material, 'station_history_current_material_changed')
    require(owner.process.poll() is None, 'station_history_worker_disconnected')
    return json.loads(owner.result)


class Prepared:
    def __init__(self,realm,project,process,request,cancelled):
        self.origin = (os.getpid(),threading.get_ident(),project,realm)
        self.process = process
        self.cancelled = cancelled
        self.used = False
        state = _take(process.stdout,cancelled)
        require(state in (b'unsupported',b'ready'), 'station_history_worker_handshake')
        self.supported = state == b'ready'
        if self.supported:
            require(json.loads(_take(process.stdout,cancelled))==[process.pid,realm.build.identity,realm.installation_id],
                    'station_history_worker_binding')
            self.engines = json.loads(_take(process.stdout,cancelled))
            require(set(self.engines) <= {'app.exhibition_cells','app.station_shift_cells'},'station_history_native_origin')
            self.material, self.result = _take(process.stdout,cancelled), _take(process.stdout,cancelled)
            if request.role == 'critic':
                from .station_shift_case import ShiftProjection
                current = request._run._work
                require(type(current) is ShiftProjection and current.run is request._run,
                        'station_history_current_work_origin')
                name='app.exhibition_cells' if current.exhibition else 'app.station_shift_cells'
                engine = sys.modules.get(name)
                require(engine is not None and getattr(sys.modules['app'],name.split('.')[1],None) is engine,
                        'station_history_native_origin')
                evidence = native_facts(_native(engine))
                require(self.engines.setdefault(name,evidence) == evidence, 'station_history_native_changed')

    def check(self):
        if self.engines:
            from config.native_profile_loader import ensure_pilot_data_native
            ensure_pilot_data_native(self.origin[2])
        for name,expected in self.engines.items():
            engine = sys.modules.get(name)
            require(engine is not None and getattr(sys.modules['app'],name.split('.')[1],None) is engine
                    and native_facts(_native(engine)) == expected, 'station_history_native_changed')
        self.process.stdin.write(b'C')
        self.process.stdin.flush()
        require(_take(self.process.stdout,self.cancelled,1)==b'Y','station_history_worker_check_failed')

    @contextmanager
    def final_use(self):
        require(not self.used and _FINAL.get() is None,'station_history_worker_reuse')
        self.used = True
        if not self.supported:
            self.reap()
            yield
            return
        self.check()
        token = _FINAL.set(self)
        try:
            yield
        finally:
            _FINAL.reset(token)
        self.check()
        self.reap()

    def reap(self):
        # EOF closes the private protocol and the child's genuine layout scope.
        # Its successful process exit is required before request bytes are written.
        if not self.process.stdin.closed:
            self.process.stdin.close()
        while self.process.poll() is None:
            require(not self.cancelled.is_set(), 'station_history_cancelled')
            ready,_,_ = select.select((self.process.stdout,),(),(),0.25)
            if ready:
                require(not os.read(self.process.stdout.fileno(),1), 'station_history_worker_extra_output')
        require(self.process.returncode == 0, 'station_history_worker_exit')


@contextmanager
def preparation(project,request,cancelled):
    from config import pilot_genesis as g, pilot_layout as layout
    from .dynamic_roles import DynamicRoleRequest
    from .station_shift_domain import TOPIC
    if type(request) is not DynamicRoleRequest or request._run.spec.topic != TOPIC:
        yield None
        return
    realm = layout.current(project)
    if realm is None or realm.mode != 'RUNTIME':
        yield None
        return
    g.recheck_build(realm.build)
    from config.pilot_dependencies import ENVIRONMENT, verify_environment
    verify_environment(realm.build)
    exe=realm.code_root/ENVIRONMENT/'bin/python'
    entry=realm.code_root/'config/pilot_cli.py'
    command=[str(exe),'-I','-S','-B',str(entry),'--station-history-readback','--data-root',str(project)]
    proc=subprocess.Popen(command,cwd=realm.code_root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,env={'PATH':'/usr/bin:/bin'},close_fds=True)
    try:
        yield Prepared(realm,project,proc,request,cancelled)
    finally:
        # The worker cannot perform inference. EOF ends the only command loop.
        try:
            proc.stdin.close()
        finally:
            proc.stdout.close()
            # No persistent writes, routes or transferable grants to drain.
            # Reap our exact child even if Stop interrupted its initial proof.
            if proc.poll() is None:
                proc.kill()
            proc.wait()
