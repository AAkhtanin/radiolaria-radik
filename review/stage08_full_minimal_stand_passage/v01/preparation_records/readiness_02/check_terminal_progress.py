"""Real outer observer / production monitor / stdlib-child display control.

This source requires an independent exact grant before execution. It constructs
no owner admission and invokes no owner launcher, application, native Work, E,
model, AUTH, SAVE or publisher. Synthetic event rows exercise the existing
event protocol and production supervise_child control only.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import selectors
import signal
import stat
import subprocess
import sys
import time
import types

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = PROJECT/'review/stage08_full_minimal_stand_passage'
SELF = BASE/'v01/readiness_02/check_terminal_progress.py'
TERMINAL = BASE/'candidate_checkout/review/stage08_full_minimal_stand_passage/v01/owner_terminal.py'
TIMING = PROJECT/'review/stage05_qualified_experience_passage/v09/integration/supervisor_timing.py'
REVIEWER = '/root/stage07_recovery_reviewer'
ENV = dict(PATH='/usr/bin:/bin', PYTHONDONTWRITEBYTECODE='1')
RAW_MARKER = 'SYNTHETIC_RAW_PAYLOAD_MUST_NOT_ENTER_PROGRESS_DISPLAY'
TAIL_MARKER = 'SYNTHETIC_FAILURE_RAW_TAIL'
LIMITS = dict(operation_seconds=10, native_seconds=5, cleanup_seconds=2,
    interrupt_grace_seconds=0.2, terminate_grace_seconds=0.2, kill_wait_seconds=0.6,
    status_seconds=0.1)


def require(value, code):
    if not value:
        raise ValueError(code)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def read(path, cap=67108864):
    path = Path(path)
    require(path.is_absolute() and path.is_relative_to(PROJECT)
        and path.resolve(strict=True) == path and not path.is_symlink(), 'terminal_control_read_path')
    before = path.lstat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1 and opened.st_size <= cap,
            'terminal_control_read_bound')
        raw = stream.read(opened.st_size+1)
        after = os.fstat(stream.fileno())
    identity = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(after) and len(raw) == opened.st_size,
        'terminal_control_read_changed')
    return raw


def exact(reference):
    path = Path(reference['path'])
    path = path if path.is_absolute() else PROJECT/path
    raw = read(path)
    require(digest(raw) == reference['sha256'] and len(raw) == reference['size_bytes'],
        'terminal_control_exact_source')
    return path, raw


def write(path, value, *, replace=False):
    raw = encoded(value)+b'\n'
    target = path.with_name(path.name+'.pending') if replace else path
    with target.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if replace: os.replace(target, path)
    require(read(path) == raw, 'terminal_control_readback')
    return dict(path=str(path), sha256=digest(raw), size_bytes=len(raw))


def emit(kind, **value):
    print('CONTROL '+json.dumps(dict(kind=kind, **value), sort_keys=True), flush=True)


def load(reference, name):
    path, raw = exact(reference)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def fence(*, reads, output, pending, role):
    launches = 0
    def frame(name):
        item = sys._getframe()
        while item is not None:
            if item.f_code.co_filename == str(SELF) and item.f_code.co_name == name:
                return True
            item = item.f_back
        return False
    def path_of(value):
        if type(value) is int:
            require(stat.S_ISREG(os.fstat(value).st_mode), 'terminal_control_unowned_descriptor')
            value = fcntl.fcntl(value, 50, b'\0'*1024).split(b'\0', 1)[0]
        return Path(os.fsdecode(value)).absolute()
    def own(value):
        path = path_of(value)
        return path.is_relative_to(output) and path.resolve().is_relative_to(output)
    def audit(event, values):
        nonlocal launches
        if event == 'open':
            name, mode, flags = values
            if type(name) is int and name in (0, 1, 2): return
            if type(name) is int and stat.S_ISFIFO(os.fstat(name).st_mode):
                require(pending.get('active') is True and frame('spawn'), 'terminal_control_pipe_scope')
                return
            path = path_of(name)
            if path == Path('/dev/null') and pending.get('active') is True and frame('spawn'): return
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            require(own(path) or not writing and str(path) in reads, 'terminal_control_open_scope')
        elif event in ('os.listdir', 'os.scandir'):
            require(own(values[0]), 'terminal_control_directory_scope')
        elif event in ('os.mkdir', 'os.remove', 'os.rmdir', 'os.chmod', 'os.utime', 'os.truncate'):
            require(own(values[0]), 'terminal_control_write_scope')
        elif event == 'os.rename':
            require(own(values[0]) and own(values[1]), 'terminal_control_rename_scope')
        elif event == 'subprocess.Popen':
            executable, argv, cwd, env = values
            require(role != 'child' and pending.get('active') is True and executable == sys.executable
                and argv == pending['argv'] and cwd == str(PROJECT) and env == ENV
                and launches < (2 if role == 'check' else 1) and frame('spawn'), 'terminal_control_process_scope')
            launches += 1
        elif event.startswith('socket.') or event in ('os.system', 'os.fork', 'os.forkpty', 'os.exec',
                'os.posix_spawn', 'os.chdir', 'os.chroot', 'os.link', 'os.symlink'):
            raise ValueError('terminal_control_external_operation_refused')
    sys.addaudithook(audit)


def spawn(pending, argv, *, stdin):
    pending.update(active=True, argv=argv)
    try:
        return subprocess.Popen(argv, cwd=str(PROJECT), env=ENV, stdin=stdin,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    finally:
        pending['active'] = False


def command(args, role, case, extra=()):
    return [sys.executable, '-I', '-S', '-B', str(SELF), '--grant', args.grant,
        '--sha256', args.sha256, '--role', role, '--case', case,
        '--parent-pid', str(os.getpid()), *extra]


def child(args, grant, output):
    timing = load(grant['timing_ref'], 'stage08_control_child_timing')
    timing.LIMITS = dict(timing.LIMITS, **LIMITS)
    started, binding = args.started_ns, args.run_binding
    require(type(started) is int and re.fullmatch('[0-9a-f]{64}', binding or ''),
        'terminal_control_child_clock')
    writer = timing.EventWriter(started_ns=started,
        deadline_ns=started+int(LIMITS['operation_seconds']*10**9), run_binding=binding)
    if args.case == 'failure':
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    checkpoint = write(output/args.case/'checkpoint.json', dict(classification='SYNTHETIC_STDLIB_CONTROL',
        case=args.case, owner_actual=False, native_execution=False))
    print(RAW_MARKER, flush=True)
    print(RAW_MARKER, file=sys.stderr, flush=True)
    writer.emit('PHASE_ENTER', 'SETUP', span_id='fixture_stdlib_interval', native=False)
    writer.emit('REPORT_READBACK_ACK', 'SETUP', useful=False, milestone='fixture_durable_checkpoint',
        readback_ref=checkpoint)
    # The outer observer releases this child only after receiving live display
    # rows. Success cannot race ahead of the before-exit observation test.
    deadline = started+int(LIMITS['operation_seconds']*10**9)
    while True:
        require(os.getppid() == args.parent_pid, 'terminal_control_parent_lost')
        require(time.monotonic_ns() < deadline, 'terminal_control_release_timeout')
        ready, _, _ = select.select([sys.stdin], [], [], 0.05)
        if ready:
            require(sys.stdin.readline() == 'RELEASE\n', 'terminal_control_release_message')
            break
    if args.case == 'failure':
        failure_ns = time.monotonic_ns()
        writer.emit('PRIMARY_FAILURE', 'SETUP', first_failure_ns=failure_ns,
            failure=dict(phase='SETUP', error_class='FixtureError', code='fixture_primary_failure'))
        print(TAIL_MARKER, flush=True)
        while os.getppid() == args.parent_pid and time.monotonic_ns() < deadline:
            time.sleep(0.05)
        return 87
    writer.emit('PHASE_EXIT', 'SETUP', span_id='fixture_stdlib_interval', native=False)
    writer.emit('FINAL', 'FINALIZATION', success=True, readback_ref=checkpoint)
    return 0


def parent(args, grant, output, pending):
    terminal = load(grant['terminal_ref'], 'stage08_control_production_terminal')
    timing = load(grant['timing_ref'], 'stage08_control_parent_timing')
    timing.LIMITS = dict(timing.LIMITS, **LIMITS)
    folder = output/args.case
    started = time.monotonic_ns()
    clock = timing.Deadline(started, limits=timing.LIMITS)
    cleanup = timing.CleanupBoundary(started_ns=started, limits=timing.LIMITS)
    binding = digest(encoded(dict(case=args.case, started_ns=started, parent_pid=os.getpid())))
    receipt = dict(schema='radik.stage08.synthetic_terminal_control.v01', status='STARTED',
        classification='SYNTHETIC_STDLIB_CONTROL_NO_OWNER_ADMISSION', owner_actual=False,
        first_failure=None, children_reaped=False, process_group_closed=False, events=[])
    paths = {name: folder/('child_'+name+'.raw') for name in ('stdout', 'stderr')}
    console = terminal.ConsoleProgress(clock=clock, output_paths=dict(paths,
        receipt=folder/'receipt.json', first_failure=folder/'first_failure.json'))
    def persist(value):
        return write(folder/'receipt.json', value, replace=(folder/'receipt.json').exists())
    def readback(reference):
        path, data = exact(reference)
        require(path == folder/'checkpoint.json', 'terminal_control_checkpoint_scope')
        return json.loads(data)
    def fail(code, error_class='RuntimeError', at_ns=None):
        if receipt['first_failure'] is not None: return
        observed = time.monotonic_ns()
        stop = observed if at_ns is None else at_ns
        cleanup.begin(observed, known_stop_ns=stop)
        receipt['first_failure'] = dict(phase='STDLIB_CONTROL', code=code,
            error_class=error_class, at_monotonic_ns=stop)
        write(folder/'first_failure.json', receipt['first_failure'])
        console.failure(receipt['first_failure'], persisted=True)
    console.start()
    worker = None
    monitored = False
    try:
        worker = spawn(pending, command(args, 'child', args.case,
            ('--started-ns', str(started), '--run-binding', binding)), stdin=sys.stdin)
        emit('CHILD_PID', child_pid=worker.pid, case=args.case)
        monitored = True
        terminal.supervise_child(child=worker, timing=timing, clock=clock, cleanup=cleanup,
            run_binding=binding, receipt=receipt, output_paths=paths, readback=readback,
            persist=persist, fail=fail, console=console)
    finally:
        if worker is not None and not monitored:
            cleanup.begin(time.monotonic_ns())
            terminal.cleanup_group(worker, cleanup, fail)
    require(receipt['children_reaped'] and receipt['process_group_closed'], 'terminal_control_real_closure')
    require(clock.last_useful_ns is None and clock.first_checkpoint_ns is None,
        'terminal_control_display_minted_progress')
    if args.case == 'failure':
        require(receipt['first_failure']['code'] == 'fixture_primary_failure', 'terminal_control_original_failure')
        original = dict(receipt['first_failure'])
        stop, end = cleanup.stop_ns, cleanup.end_ns()
        fail('fixture_secondary_cleanup_failure')
        cleanup.begin(time.monotonic_ns())
        require(receipt['first_failure'] == original and cleanup.stop_ns == stop and cleanup.end_ns() == end
            and stop == original['at_monotonic_ns'], 'terminal_control_cleanup_clock_renewed')
        require(TAIL_MARKER.encode() in read(paths['stdout']), 'terminal_control_raw_tail_missing')
        require(worker.returncode == -signal.SIGKILL, 'terminal_control_expected_kill_and_reap')
    else:
        require(receipt['first_failure'] is None and worker.returncode == 0, 'terminal_control_success')
    for path in paths.values():
        require(RAW_MARKER.encode() in read(path), 'terminal_control_raw_capture_missing')
    persist(receipt)
    console.closed(receipt)
    emit('RETURN_BOUNDARY_NOT_EXECUTED', case=args.case, publisher_calls=0)
    return 0


def observe_case(args, grant, output, pending, case):
    folder = output/case
    folder.mkdir(mode=0o700)
    process = spawn(pending, command(args, 'parent', case), stdin=subprocess.PIPE)
    selector = selectors.DefaultSelector()
    buffers = dict(stdout=bytearray(), stderr=bytearray())
    rows, before_exit, child_pid = [], [], None
    released, boundary, sampled_status = False, False, False
    deadline = time.monotonic_ns()+12*10**9
    streams = {}
    for name in ('stdout', 'stderr'):
        stream = getattr(process, name)
        os.set_blocking(stream.fileno(), False); selector.register(stream, selectors.EVENT_READ, name)
        streams[name] = (output/(case+'_parent_'+name+'.raw')).open('xb')
    def child_alive():
        if child_pid is None: return False
        try: os.kill(child_pid, 0); return True
        except ProcessLookupError: return False
    try:
        while selector.get_map() or process.poll() is None:
            require(time.monotonic_ns() < deadline, 'terminal_control_outer_deadline')
            for key, _mask in selector.select(0.05):
                data = os.read(key.fileobj.fileno(), 65536)
                if not data:
                    selector.unregister(key.fileobj); continue
                name = key.data
                streams[name].write(data); streams[name].flush()
                require(streams[name].tell() <= 1048576, 'terminal_control_outer_output_bound')
                if name != 'stdout': continue
                buffers[name].extend(data)
                while b'\n' in buffers[name]:
                    line, _, tail = buffers[name].partition(b'\n'); buffers[name] = bytearray(tail)
                    observed = time.monotonic_ns()
                    require(RAW_MARKER.encode() not in line and TAIL_MARKER.encode() not in line,
                        'terminal_control_raw_payload_displayed')
                    if line.startswith(b'STAGE08 '):
                        row = json.loads(line[len(b'STAGE08 '):])
                        rows.append(dict(observed_ns=observed, display=row))
                        if row['kind'] == 'START':
                            require(child_pid is None, 'terminal_control_start_after_spawn_notice')
                        elif row['kind'] in ('PHASE', 'CHECKPOINT_COMPLETED', 'STATUS', 'PRIMARY_FAILURE') and (
                                not released or row['kind'] == 'PRIMARY_FAILURE'):
                            require(child_alive() and process.poll() is None, 'terminal_control_display_only_after_exit')
                            before_exit.append(row['kind'])
                        if row['kind'] == 'STATUS':
                            require(row['semantic_progress_credited'] is False, 'terminal_control_status_is_not_progress')
                            if row['child_cpu_seconds_last_observed'] is None:
                                require(row['last_child_observation_age_seconds'] is None
                                    and row['child_cpu_sample_age_seconds'] is None,
                                    'terminal_control_unavailable_cpu_sample')
                            else:
                                require(row['last_child_observation_age_seconds'] >= 0
                                    and row['child_cpu_sample_age_seconds'] >= row['last_child_observation_age_seconds'],
                                    'terminal_control_honest_cpu_sample')
                                sampled_status = True
                        if not released and sampled_status and {'PHASE', 'CHECKPOINT_COMPLETED', 'STATUS'} <= set(before_exit):
                            process.stdin.write(b'RELEASE\n'); process.stdin.flush(); released = True
                    elif line.startswith(b'CONTROL '):
                        row = json.loads(line[len(b'CONTROL '):])
                        if row['kind'] == 'CHILD_PID':
                            child_pid = row['child_pid']
                            require(rows and rows[0]['display']['kind'] == 'START', 'terminal_control_missing_live_start')
                        elif row['kind'] == 'RETURN_BOUNDARY_NOT_EXECUTED':
                            require(rows[-1]['display']['kind'] == 'CHILD_CLOSED', 'terminal_control_return_before_closure')
                            boundary = True
                    else:
                        raise ValueError('terminal_control_unstructured_parent_output')
        require(process.wait(timeout=1) == 0 and released and boundary, 'terminal_control_parent_failed')
        failures = [r for r in rows if r['display']['kind'] == 'PRIMARY_FAILURE']
        require(len(failures) == (1 if case == 'failure' else 0), 'terminal_control_failure_display_count')
        if failures:
            require(failures[0]['observed_ns']-failures[0]['display']['first_failure_at_monotonic_ns'] < 10**9,
                'terminal_control_failure_display_delayed')
        return dict(case=case, observed_display_rows=rows, received_before_child_exit=before_exit,
            release_sent_after_live_progress=True, observed_nonnull_child_cpu_before_release=sampled_status,
            child_pid=child_pid, parent_reaped=True,
            child_closed_before_return_boundary=True, publisher_calls=0)
    finally:
        if process.poll() is None:
            if child_pid is not None:
                try: os.killpg(child_pid, signal.SIGKILL)
                except ProcessLookupError: pass
            try: os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            try: process.wait(timeout=1)
            except subprocess.TimeoutExpired: pass
        selector.close()
        for stream in streams.values():
            stream.flush(); os.fsync(stream.fileno()); stream.close()
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None: stream.close()


def main():
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True); parser.add_argument('--sha256', required=True)
    parser.add_argument('--role', choices=('check', 'parent', 'child'), default='check')
    parser.add_argument('--case', choices=('success', 'failure'))
    parser.add_argument('--parent-pid', type=int); parser.add_argument('--started-ns', type=int)
    parser.add_argument('--run-binding')
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'terminal_control_interpreter')
    grant_path = PROJECT/args.grant
    raw = read(grant_path)
    require(digest(raw) == args.sha256, 'terminal_control_grant_digest')
    grant = json.loads(raw)
    require(grant.get('schema') == 'radik.stage08.readiness02.terminal_control_grant.v01'
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_STAGE08_TERMINAL_CONTROL'
        and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
        and grant.get('AUTH_model_Work_E_SAVE_owner_actual_allowed') is False
        and grant.get('publisher_allowed') is False, 'terminal_control_independent_grant')
    reads = {str(grant_path)}
    for reference in grant['read_refs']:
        path, _ = exact(reference); reads.add(str(path))
    require(reads == {str(grant_path), str(SELF), str(TERMINAL), str(TIMING)}
        and Path(__file__).absolute() == SELF, 'terminal_control_exact_read_closure')
    require(exact(grant['terminal_ref'])[0] == TERMINAL and exact(grant['timing_ref'])[0] == TIMING
        and grant['timing_ref']['sha256'] == '2f793adecf280708d585b4ee5e3bb751056f1679e3e18b056fb521d73098d3af',
        'terminal_control_exact_dependencies')
    require(type(grant.get('max_wall_seconds')) is int and 30 <= grant['max_wall_seconds'] <= 60,
        'terminal_control_outer_wall_bound')
    output = PROJECT/grant['evidence_directory']
    require(output.parent == BASE/'isolated' and output.name.startswith('TERMINAL_CONTROL_')
        and output.resolve() == output and not output.is_symlink(), 'terminal_control_output_scope')
    if args.role == 'check':
        require(not output.exists() and args.case is None and args.parent_pid is None, 'terminal_control_fresh_outer')
    else:
        require(output.is_dir() and args.case in ('success', 'failure') and os.getppid() == args.parent_pid,
            'terminal_control_exact_parent')
    pending = dict(active=False)
    fence(reads=reads, output=output, pending=pending, role=args.role)
    if args.role == 'child': return child(args, grant, output)
    if args.role == 'parent': return parent(args, grant, output, pending)
    output.mkdir(mode=0o700)
    results = [observe_case(args, grant, output, pending, case) for case in ('success', 'failure')]
    result = dict(schema='radik.stage08.readiness02.terminal_control_result.v01', status='PASS',
        classification='REAL_STDLIB_PROCESS_CONTROL_NOT_OWNER_ACTUAL', owner_actual=False,
        production_monitor_used=True, cases=results, owner_admission_constructed=False,
        model_AUTH_Work_E_SAVE_publisher_calls=0, wall_ns=time.monotonic_ns()-started)
    reference = write(output/'result.json', result)
    print(json.dumps(dict(status='PASS', result_ref=reference, wall_ns=result['wall_ns']), sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
