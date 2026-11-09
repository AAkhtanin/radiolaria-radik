"""One real stdlib child with a declared synthetic cleanup observation fault.

The production monitor, FailureRecorder and cleanup implementation are invoked
after independent exact-source review. A facade injects one EINTR poll fault
after the real child emitted its primary failure. PID, pipes, wait and reap all
belong to that actual child. This does not reconstruct the old owner exception.
"""
import argparse
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
import types

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = PROJECT/'review/stage08_full_minimal_stand_passage'
SELF = BASE/'v01/repair_03/check_secondary_cleanup.py'
TERMINAL = BASE/'candidate_checkout/review/stage08_full_minimal_stand_passage/v01/owner_terminal.py'
TIMING = PROJECT/'review/stage05_qualified_experience_passage/v09/integration/supervisor_timing.py'
TIMING_SHA256 = '2f793adecf280708d585b4ee5e3bb751056f1679e3e18b056fb521d73098d3af'
REVIEWER = '/root/stage07_recovery_reviewer'
ENV = dict(PATH='/usr/bin:/bin', PYTHONDONTWRITEBYTECODE='1')
CHILD = """import json,os,signal,sys,time
started=int(sys.argv[1]); binding=sys.argv[2]; parent=int(sys.argv[3])
signal.signal(signal.SIGINT,signal.SIG_IGN)
signal.signal(signal.SIGTERM,signal.SIG_IGN)
print('SYNTHETIC_SECONDARY_CONTROL_RAW',flush=True)
print('SYNTHETIC_SECONDARY_CONTROL_ERROR_STREAM',file=sys.stderr,flush=True)
now=time.monotonic_ns()
row=dict(schema='radik.p28.owner_event.v01',child_pid=os.getpid(),run_binding=binding,
operation_started_ns=started,sequence=1,kind='PRIMARY_FAILURE',phase='FINALIZATION',
at_monotonic_ns=now,elapsed_wall_ns=now-started,elapsed_process_cpu_ns=time.process_time_ns(),
elapsed_main_thread_cpu_ns=time.thread_time_ns(),first_failure_ns=now,
failure=dict(phase='STDLIB_CONTROL',error_class='FixtureError',code='fixture_original_primary'))
print(json.dumps(row,sort_keys=True),flush=True)
print('SYNTHETIC_SECONDARY_CONTROL_TAIL',flush=True)
while os.getppid()==parent and time.monotonic_ns()<started+10_000_000_000:time.sleep(.02)
sys.exit(87)
"""


def require(value, code):
    if not value:
        raise ValueError(code)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    require(path.is_absolute() and path.is_relative_to(PROJECT)
        and path.resolve(strict=True) == path and not path.is_symlink(), 'secondary_control_read_path')
    before = path.lstat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1 and opened.st_size <= 67108864,
            'secondary_control_read_bound')
        raw = stream.read(opened.st_size+1)
        after = os.fstat(stream.fileno())
    identity = lambda row: (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(after) and len(raw) == opened.st_size,
        'secondary_control_read_changed')
    return raw


def exact(reference):
    path = Path(reference['path'])
    path = path if path.is_absolute() else PROJECT/path
    raw = read(path)
    require(sha(raw) == reference['sha256'] and len(raw) == reference['size_bytes'],
        'secondary_control_source_changed')
    return path, raw


def save(path, value, *, replace=False):
    raw = encode(value)+b'\n'
    temporary = path.with_name(path.name+'.pending') if replace else path
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if replace: os.replace(temporary, path)
    require(read(path) == raw, 'secondary_control_exact_readback')
    return dict(path=str(path), sha256=sha(raw), size_bytes=len(raw))


def load(reference, name):
    path, raw = exact(reference)
    module = types.ModuleType(name); module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def fence(reads, output, launch):
    def own(path):
        return path.is_relative_to(output) and path.resolve().is_relative_to(output)
    def pathname(value):
        if type(value) is int:
            require(stat.S_ISREG(os.fstat(value).st_mode), 'secondary_control_descriptor')
            value = fcntl.fcntl(value, 50, b'\0'*1024).split(b'\0', 1)[0]
        return Path(os.fsdecode(value)).absolute()
    def audit(event, args):
        if event == 'open':
            name, mode, flags = args
            if type(name) is int and name in (0, 1, 2): return
            if type(name) is int and stat.S_ISFIFO(os.fstat(name).st_mode):
                require(launch['pending'], 'secondary_control_pipe_open'); return
            path = pathname(name)
            if path == Path('/dev/null') and launch['pending']: return
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            require(own(path) or not writing and str(path) in reads, 'secondary_control_file_scope')
        elif event in ('os.listdir', 'os.scandir'):
            require(own(pathname(args[0])), 'secondary_control_directory_scope')
        elif event in ('os.mkdir', 'os.remove', 'os.rmdir', 'os.chmod', 'os.utime', 'os.truncate'):
            require(own(pathname(args[0])), 'secondary_control_write_scope')
        elif event == 'os.rename':
            require(own(pathname(args[0])) and own(pathname(args[1])), 'secondary_control_rename_scope')
        elif event == 'subprocess.Popen':
            executable, argv, cwd, env = args
            require(launch['pending'] and launch['count'] == 0 and executable == sys.executable
                and argv == launch['argv'] and cwd == str(PROJECT) and env == ENV, 'secondary_control_child_scope')
            launch['count'] += 1
        elif event == 'os.killpg':
            require(args[0] == launch.get('child_pid') and args[1] in (0, signal.SIGINT, signal.SIGTERM, signal.SIGKILL),
                'secondary_control_signal_scope')
        elif event.startswith('socket.') or event in ('os.system', 'os.fork', 'os.forkpty', 'os.exec',
                'os.posix_spawn', 'os.chdir', 'os.chroot', 'os.link', 'os.symlink'):
            raise ValueError('secondary_control_external_operation')
    sys.addaudithook(audit)


def main():
    began = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True); parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'secondary_control_interpreter')
    grant_path = PROJECT/args.grant
    grant_raw = read(grant_path)
    require(sha(grant_raw) == args.sha256, 'secondary_control_grant_hash')
    grant = json.loads(grant_raw)
    require(grant.get('schema') == 'radik.stage08.repair03.secondary_cleanup_grant.v01'
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_STAGE08_SECONDARY_CLEANUP_CONTROL'
        and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
        and grant.get('owner_AUTH_model_Work_E_SAVE_publisher_allowed') is False,
        'secondary_control_independent_review')
    reads = {str(grant_path)}
    require(type(grant['read_refs']) is list and len(grant['read_refs']) == 3, 'secondary_control_three_sources')
    for reference in grant['read_refs']:
        path, _ = exact(reference); reads.add(str(path))
    require(reads == {str(grant_path), str(SELF), str(TERMINAL), str(TIMING)}
        and Path(__file__).absolute() == SELF, 'secondary_control_read_closure')
    require(exact(grant['terminal_ref'])[0] == TERMINAL and exact(grant['timing_ref'])[0] == TIMING
        and grant['timing_ref']['sha256'] == TIMING_SHA256, 'secondary_control_dependencies')
    output = PROJECT/grant['evidence_directory']
    require(output.parent == BASE/'isolated' and output.name.startswith('SECONDARY_CLEANUP_')
        and not output.exists() and not output.is_symlink() and output.resolve() == output,
        'secondary_control_fresh_workspace')
    launch = dict(pending=False, count=0)
    fence(reads, output, launch)
    output.mkdir(mode=0o700)
    terminal = load(grant['terminal_ref'], 'stage08_repair03_production_terminal')
    timing = load(grant['timing_ref'], 'stage08_repair03_timing')
    timing.LIMITS = dict(timing.LIMITS, operation_seconds=10, native_seconds=5,
        cleanup_seconds=2, interrupt_grace_seconds=0.1, terminate_grace_seconds=0.1,
        kill_wait_seconds=0.8, status_seconds=0.1)
    started = time.monotonic_ns()
    clock = timing.Deadline(started, limits=timing.LIMITS)
    cleanup = timing.CleanupBoundary(started_ns=started, limits=timing.LIMITS)
    binding = sha(encode(dict(kind='synthetic_secondary_cleanup', started=started, parent=os.getpid())))
    receipt = dict(status='STARTED', first_failure=None, children_reaped=False,
        process_group_closed=False, events=[], owner_actual=False)
    displays = []
    paths = {name: output/('child_'+name+'.raw') for name in ('stdout', 'stderr')}
    console = terminal.ConsoleProgress(clock=clock, output_paths=paths, write=displays.append)
    def persist_primary(value):
        return save(output/'first_failure.json', value)
    def persist_secondary(value):
        path = output/'secondary_failures.json'
        return save(path, value, replace=path.exists())
    fail = terminal.FailureRecorder(receipt=receipt, cleanup=cleanup, started_ns=started,
        persist_primary=persist_primary, persist_secondary=persist_secondary, console=console)
    launch.update(pending=True, argv=[sys.executable, '-I', '-S', '-B', '-c', CHILD,
        str(started), binding, str(os.getpid())])
    worker, control_error, final_closure = None, None, None
    try:
        worker = subprocess.Popen(launch['argv'], cwd=str(PROJECT), env=ENV,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        launch.update(pending=False, child_pid=worker.pid)
        launch_ref = save(output/'child_launch.json', dict(schema='radik.stage08.stdlib_control_child.v01',
            parent_pid=os.getpid(), child_pid=worker.pid, process_group=worker.pid,
            command_sha256=sha(encode(launch['argv'])), started_monotonic_ns=started,
            owner_actual=False, child_kind='DECLARED_STDLIB_CONTROL'))
        class OnePollFault:
            pid, stdout, stderr = worker.pid, worker.stdout, worker.stderr
            injected = 0
            @property
            def returncode(self): return worker.returncode
            def poll(self):
                if receipt['first_failure'] is not None and self.injected == 0:
                    self.injected += 1
                    raise OSError(errno.EINTR, 'Declared synthetic cleanup observation fault')
                return worker.poll()
            def wait(self, timeout=None): return worker.wait(timeout=timeout)
        facade = OnePollFault()
        console.start()
        terminal.supervise_child(child=facade, timing=timing, clock=clock, cleanup=cleanup,
            run_binding=binding, receipt=receipt, output_paths=paths, readback=lambda value: exact(value),
            persist=lambda value: save(output/'receipt.json', value, replace=(output/'receipt.json').exists()),
            fail=fail, console=console)
        primary_raw = read(output/'first_failure.json')
        primary = json.loads(primary_raw)
        diagnostics = json.loads(read(output/'secondary_failures.json'))
        require(facade.injected == 1 and primary['code'] == 'fixture_original_primary'
            and primary['error_class'] == 'FixtureError', 'secondary_control_primary_or_injection')
        require(len(diagnostics['records']) == 1 and diagnostics['records'][0]['code'] == 'stage08_cleanup_poll_failed'
            and diagnostics['records'][0]['error_class'] == 'InterruptedError'
            and diagnostics['records'][0]['errno'] == errno.EINTR,
            'secondary_control_durable_synthetic_fault')
        row = diagnostics['records'][0]
        require(row['first_failure_sha256'] == terminal.sha(primary)
            and row['cleanup_stop_ns'] == cleanup.stop_ns == primary['at_monotonic_ns']
            and row['cleanup_deadline_ns'] == cleanup.end_ns()
            and receipt['secondary_failure_diagnostics_persisted'] is True,
            'secondary_control_first_cause_and_deadline')
        require(worker.wait(timeout=0) == -signal.SIGKILL and receipt['child_exit_code'] == worker.returncode
            and receipt['children_reaped'] and receipt['process_group_closed'] and receipt['raw_tails_complete'],
            'secondary_control_real_reap_and_raw_tails')
        try: os.killpg(worker.pid, 0)
        except ProcessLookupError: pass
        else: raise ValueError('secondary_control_group_still_present')
        require(b'SYNTHETIC_SECONDARY_CONTROL_TAIL' in read(paths['stdout'])
            and b'SYNTHETIC_SECONDARY_CONTROL_ERROR_STREAM' in read(paths['stderr']),
            'secondary_control_raw_evidence')
        console.closed(receipt)
        kinds = [row['kind'] for row in displays]
        require(kinds.count('PRIMARY_FAILURE') == kinds.count('SECONDARY_FAILURE') == 1
            and kinds.index('PRIMARY_FAILURE') < kinds.index('SECONDARY_FAILURE') < kinds.index('CHILD_CLOSED'),
            'secondary_control_display_order')
        require(read(output/'first_failure.json') == primary_raw, 'secondary_control_primary_replaced')
        def broken_display(*unused):
            raise BrokenPipeError(errno.EPIPE, 'Declared synthetic final display fault')
        broken_console = terminal.ConsoleProgress(clock=clock, output_paths=paths, write=broken_display)
        require(terminal.guarded_terminal_display(lambda:broken_console.closed(receipt,
                final_receipt_persisted=True, final_reservation_persisted=None), fail,
                'stage08_terminal_closure_display_failed') is False
            and terminal.guarded_terminal_display(broken_display, fail,
                'stage08_terminal_final_display_failed') is False,
            'secondary_control_final_display_guard')
        diagnostics = json.loads(read(output/'secondary_failures.json'))
        require([row['code'] for row in diagnostics['records']] == [
                'stage08_cleanup_poll_failed', 'stage08_terminal_closure_display_failed',
                'stage08_terminal_final_display_failed']
            and all(row['error_class'] == 'BrokenPipeError' and row['errno'] == errno.EPIPE
                for row in diagnostics['records'][1:])
            and all(row['first_failure_sha256'] == terminal.sha(primary)
                and row['cleanup_stop_ns'] == cleanup.stop_ns == primary['at_monotonic_ns']
                and row['cleanup_deadline_ns'] == cleanup.end_ns() for row in diagnostics['records'])
            and read(output/'first_failure.json') == primary_raw,
            'secondary_control_final_diagnostics_preserve_primary')
        receipt_ref = save(output/'receipt.json', receipt, replace=True)
        result = dict(schema='radik.stage08.repair03.secondary_cleanup_result.v01', status='PASS',
            classification='REAL_STDLIB_CHILD_WITH_DECLARED_SYNTHETIC_POLL_FAULT',
            historical_cleanup_exception_reconstructed=False, owner_actual=False,
            owner_admission_constructed=False, real_child_pid=worker.pid, real_exit_code=worker.returncode,
            production_supervision_and_failure_recorder=True, synthetic_fault_count=facade.injected,
            child_launch_ref=launch_ref, declared_synthetic_final_display_faults=2,
            guarded_display_false_result_verified=True, owner_finalization_not_executed=True,
            first_failure_unchanged=True, cleanup_deadline_unchanged=True,
            eventual_group_absence_independently_probed=True, receipt_ref=receipt_ref,
            diagnostics_ref=receipt['secondary_failure_diagnostics_ref'], displays=displays,
            application_native_Work_E_model_AUTH_SAVE_publisher_calls=0,
            wall_ns=time.monotonic_ns()-began)
        result_ref = save(output/'result.json', result)
    except BaseException as error:
        control_error = error
    finally:
        launch['pending'] = False
        if worker is not None:
            # The fixture uses the already saved production boundary even on
            # a control assertion failure; it never starts another grace clock.
            if cleanup.stop_ns is None: cleanup.begin(time.monotonic_ns())
            try:
                final_closure = terminal.cleanup_group(worker, cleanup, fail)
            except BaseException as error:
                if control_error is None: control_error = error
            for stream in (worker.stdout, worker.stderr):
                try:
                    if stream is not None and not stream.closed: stream.close()
                except BaseException as error:
                    if control_error is None: control_error = error
            try:
                save(output/'fixture_final_closure.json', dict(child_pid=worker.pid, process_group=worker.pid,
                    actual_returncode=worker.returncode, final_closure=final_closure,
                    cleanup=cleanup.measurement(), deadline_renewed=False,
                    control_error_class=None if control_error is None else type(control_error).__name__))
            except BaseException as error:
                if control_error is None: control_error = error
    if control_error is not None: raise control_error
    require(final_closure is not None and final_closure['children_reaped']
        and final_closure['process_group_closed'], 'secondary_control_finally_closure_unconfirmed')
    print(json.dumps(dict(status='PASS', result_ref=result_ref, wall_ns=result['wall_ns']), sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
