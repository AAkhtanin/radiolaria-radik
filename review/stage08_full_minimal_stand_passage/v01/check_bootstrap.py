"""Exact-source, finite-I/O bootstrap for independently admitted Stage08 seams.

Only the selected fixture runs. A seam grant is neither production activation
nor an owner operation, model allowance, AUTH or production SAVE consent.
"""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = PROJECT/'review/stage08_full_minimal_stand_passage'
CANDIDATE = BASE/'candidate_checkout'
CBASE = CANDIDATE/'review/stage08_full_minimal_stand_passage/v01'
REVIEWER = '/root/stage07_recovery_reviewer'
FIXTURES = dict(EFFECT='check_effect.py', PEER='check_peer.py', U3='check_u3_route.py',
    REPLAY='check_replay.py', ROUTE='check_route.py')
PLATFORM = Path('/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14')
ROUTE_CHILD = "import signal,time;signal.signal(signal.SIGINT,signal.SIG_IGN);signal.signal(signal.SIGTERM,signal.SIG_IGN);print('ROUTE_FIXTURE_READY',flush=True);time.sleep(30)"


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def checked(path, sha256, size=None):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink()
        and (path.is_relative_to(PROJECT) or path.is_relative_to(PLATFORM))
        and not set(path.parts).intersection(('private', '.git', '.codex', '.aws', 'Arena', 'arena')),
        'stage08_seam_read_path')
    before = path.stat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1 and opened.st_size <= 64*1024*1024,
            'stage08_seam_read_bound')
        raw = stream.read(opened.st_size+1)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_nlink,
        info.st_mtime_ns, info.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(after)
        and len(raw) == opened.st_size and (size is None or len(raw) == size)
        and hashlib.sha256(raw).hexdigest() == sha256, 'stage08_seam_read_changed')
    return raw


def reference(ref):
    require(type(ref) is dict and {'path', 'sha256', 'size_bytes'} <= set(ref), 'stage08_seam_reference')
    path = Path(ref['path'])
    path = path if path.is_absolute() else PROJECT/path
    return path, checked(path, ref['sha256'], ref['size_bytes'])


def write(path, value):
    raw = canonical(value) + b'\n'
    require(len(raw) <= 16*1024*1024, 'stage08_seam_report_bound')
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, 'stage08_seam_report_readback')
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))


def _frame_contains(path, function):
    frame = sys._getframe()
    while frame is not None:
        if frame.f_code.co_filename == str(path) and frame.f_code.co_name == function:
            return True
        frame = frame.f_back
    return False


def fence(*, read_paths, directories, output, fixture_id, manifest, peer_launch):
    reads, dirs = set(read_paths), set(directories)
    route_launches = 0
    def path_of(value, dir_fd=None):
        if type(value) is int:
            require(sys.platform == 'darwin', 'stage08_seam_descriptor_platform')
            info = os.fstat(value)
            require(stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode), 'stage08_seam_descriptor_regular')
            value = fcntl.fcntl(value, 50, b'\0'*1024).split(b'\0', 1)[0]
        path = Path(os.fsdecode(value))
        if not path.is_absolute() and type(dir_fd) is int and dir_fd >= 0:
            path = path_of(dir_fd)/path
        return path.absolute()
    def own(path):
        return path.is_relative_to(output) and path.resolve().is_relative_to(output)
    def writable(value, dir_fd=None):
        require(own(path_of(value, dir_fd)), 'stage08_seam_write_outside_fixture')
    def audit(event, args):
        nonlocal route_launches
        if event == 'open':
            value, mode, flags = args
            if type(value) is int and value in (0, 1, 2):
                return
            if type(value) is int and stat.S_ISFIFO(os.fstat(value).st_mode):
                # Popen wraps only the freshly created stdio pipe ends here.
                # Inherited Gate5 wire descriptors use os.read/os.write and do
                # not require a general unknown-descriptor exception.
                constructor = _frame_contains(Path(subprocess.__file__), '__init__')
                peer_stdio = (fixture_id == 'PEER' and peer_launch.get('pending') is True
                    and _frame_contains(Path(__file__), 'spawn_producer'))
                route_stdio = fixture_id == 'ROUTE' and _frame_contains(CBASE/'check_route.py', 'run')
                worker_module = sys.modules.get('app.stage08_worker_route')
                active_worker = getattr(worker_module, '_ACTIVE', None)
                worker_stdio = (fixture_id == 'U3' and active_worker is not None
                    and active_worker.entered and getattr(worker_module, '_HOOK_INSTALLED', False)
                    and active_worker.folder.is_relative_to(output)
                    and _frame_contains(active_worker.worker_path, 'run_pure_wasm_worker_v01'))
                require(constructor and (peer_stdio or route_stdio or worker_stdio),
                    'stage08_seam_unowned_pipe_descriptor')
                return
            path = path_of(value)
            if fixture_id == 'ROUTE' and path == Path('/dev/null') and _frame_contains(CBASE/'check_route.py', 'run'):
                # Only subprocess.DEVNULL for the one declared sleep fixture.
                return
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            writing = writing or isinstance(mode, str) and any(c in mode for c in 'wa+')
            require(own(path) or not writing and str(path) in reads, 'stage08_seam_open_outside_scope')
        elif event in ('os.listdir', 'os.scandir'):
            path = path_of(args[0] if args and args[0] is not None else '.')
            require(own(path) or str(path) in dirs, 'stage08_seam_directory_outside_scope')
        elif event in ('os.remove', 'os.rmdir'):
            writable(args[0], args[1] if len(args) > 1 else None)
        elif event in ('os.mkdir', 'os.chmod'):
            writable(args[0], args[2] if len(args) > 2 else None)
        elif event == 'os.utime':
            writable(args[0], args[3] if len(args) > 3 else None)
        elif event == 'os.truncate':
            writable(args[0])
        elif event == 'os.rename':
            writable(args[0], args[2] if len(args) > 2 else None)
            writable(args[1], args[3] if len(args) > 3 else None)
        elif event in ('os.link', 'os.symlink', 'os.chdir', 'os.chroot'):
            raise ValueError('stage08_seam_filesystem_escalation')
        elif event == 'subprocess.Popen':
            executable, argv, cwd, env = args
            require(executable == sys.executable, 'stage08_seam_process_interpreter')
            if fixture_id == 'PEER':
                require(peer_launch.get('pending') is True and peer_launch.get('launches', 0) == 0
                    and argv == peer_launch['argv'] and cwd == str(PROJECT) and env == peer_launch['env']
                    and _frame_contains(CANDIDATE/'app/stage08_peer.py', 'start'), 'stage08_seam_peer_launch')
                peer_launch['launches'] = 1
            elif fixture_id == 'U3':
                module = sys.modules.get('app.stage08_worker_route')
                active = getattr(module, '_ACTIVE', None)
                require(active is not None and active.entered and getattr(module, '_HOOK_INSTALLED', False)
                    and argv == [sys.executable, '-B', '-m', 'hedgehog.wasm_pure_worker_v01']
                    and cwd is None and env == active.environment and active.folder.is_relative_to(output)
                    and _frame_contains(active.worker_path, 'run_pure_wasm_worker_v01'),
                    'stage08_seam_native_worker_launch')
                # The subsequently installed WorkerRoute audit hook validates
                # exact public callsite, request, source pins and the two slots.
            elif fixture_id == 'ROUTE':
                require(route_launches == 0 and argv == [sys.executable, '-I', '-S', '-B', '-c', ROUTE_CHILD]
                    and cwd is None and env is None and _frame_contains(CBASE/'check_route.py', 'run'),
                    'stage08_seam_route_fixture_launch')
                route_launches += 1
            else:
                raise ValueError('stage08_seam_process_not_admitted')
        elif event.startswith('socket.') or event in ('os.system', 'os.fork', 'os.forkpty', 'os.exec', 'os.posix_spawn'):
            raise ValueError('stage08_seam_network_or_process_refused')
        elif event == 'ctypes.dlopen' and args and args[0] is not None:
            require(str(path_of(args[0])) in reads, 'stage08_seam_unpinned_library')
    sys.addaudithook(audit)


def main():
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
        'stage08_seam_interpreter_flags')
    grant_path = PROJECT/args.grant
    require(grant_path.is_relative_to(BASE), 'stage08_seam_grant_path')
    raw = checked(grant_path, args.sha256)
    grant = json.loads(raw)
    fixture_id = grant.get('fixture_id')
    require(grant.get('schema') == 'radik.stage08.isolated_seam_grant.v01'
        and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_SEAM_CHECK'
        and fixture_id in FIXTURES
        and grant.get('AUTH_model_full_E_production_SAVE_owner_actual_allowed') is False
        and grant.get('production_state_writes_allowed') is False
        and grant.get('native_Work_allowed') is (fixture_id in ('EFFECT', 'PEER', 'U3'))
        and grant.get('isolated_file_effect_allowed') is (fixture_id == 'EFFECT'), 'stage08_seam_independent_grant')
    limit = grant.get('max_wall_seconds')
    require(type(limit) is int and 30 < limit <= 300, 'stage08_seam_wall_limit')
    output = PROJECT/grant['evidence_directory']
    require(output.parent == BASE/'isolated' and output.name.startswith(fixture_id+'_')
        and output.resolve() == output and not output.exists() and not output.is_symlink(), 'stage08_seam_output_scope')
    reads = {str(grant_path)}
    fixture_path = CBASE/FIXTURES[fixture_id]
    required_pins = (Path(__file__).absolute(), fixture_path, CANDIDATE/'config/stage08_profile.py',
        CANDIDATE/'config/native_profile_loader.py')
    require(all(str(path.relative_to(PROJECT)) in grant['pins'] for path in required_pins),
        'stage08_seam_bootstrap_and_fixture_pins')
    for relative, pin in grant['pins'].items():
        checked(PROJECT/relative, pin); reads.add(str(PROJECT/relative))
    profile_path, profile_raw = reference(grant['profile_ref'])
    manifest = json.loads(profile_raw)
    require(manifest['pins'] == grant['pins'], 'stage08_seam_profile_pins')
    reads.add(str(profile_path))
    metadata_refs = [grant['owner_admission_ref'], manifest['source_review_ref'], manifest['auth_source_review_ref'],
        manifest['source_admission_ref'], manifest['historical_source_inventory_ref'], manifest['source_inventory_ref']]
    metadata_refs.extend(grant['read_refs'])
    for key in ('worker_manifest_ref', 'peer_grant_ref', 'composition_ref'):
        if key in grant:
            metadata_refs.append(grant[key])
    for ref in metadata_refs:
        path, _ = reference(ref); reads.add(str(path))
    _, inventory_raw = reference(manifest['source_inventory_ref'])
    inventory = json.loads(inventory_raw)
    require(type(inventory.get('files')) is list and 1 <= len(inventory['files']) <= 8192,
        'stage08_seam_inventory_shape')
    for ref in inventory['files']:
        path, _ = reference(ref); reads.add(str(path))
    directories = set(grant['directory_paths']) | set(inventory['directory_paths'])
    directories.update(str(Path(path).parent) for path in reads)
    require(output.parent.is_dir() and not output.parent.is_symlink(), 'stage08_seam_isolated_parent')
    peer_launch = dict(pending=False, launches=0)
    if fixture_id == 'PEER':
        peer_path, peer_raw = reference(grant['peer_grant_ref'])
        peer_grant = json.loads(peer_raw)
        require(peer_grant['profile_ref'] == grant['profile_ref'] and peer_grant['pins'] == grant['pins']
            and peer_grant['allowed_producer_directory'] == str(output/'peer/producer'), 'stage08_seam_peer_grant_scope')
    if fixture_id == 'U3':
        _, worker_raw = reference(grant['worker_manifest_ref'])
        worker_manifest = json.loads(worker_raw)
        for ref in worker_manifest['files']:
            path, _ = reference(ref); reads.add(str(path))
        directories.update(worker_manifest['directory_paths'])
    fence(read_paths=reads, directories=directories, output=output, fixture_id=fixture_id,
        manifest=manifest, peer_launch=peer_launch)
    sys.path.insert(0, str(CANDIDATE))
    sys.path.insert(1, str(PROJECT/'.venv-plan/lib/python3.14/site-packages'))
    sys.pycache_prefix = str(output/'bytecode_absent')
    from config.stage08_profile import prepare_seam
    context, _ = prepare_seam(dict(path=args.grant, sha256=args.sha256, size_bytes=len(raw)))
    require(context.mode == 'ISOLATED_NATIVE_SEAM', 'stage08_seam_nonowner_context')
    from config.native_profile_loader import install
    install(PROJECT)
    module_name = 'stage08_checked_fixture_' + fixture_id.lower()
    spec = importlib.util.spec_from_file_location(module_name, fixture_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    fixture_raw = checked(fixture_path, grant['pins'][str(fixture_path.relative_to(PROJECT))])
    exec(compile(fixture_raw, str(fixture_path), 'exec'), module.__dict__)
    def spawn_producer(read_fd, write_fd, folder):
        require(fixture_id == 'PEER' and Path(folder) == output/'peer/producer'
            and peer_launch['launches'] == 0
            and all(type(fd) is int and fd > 2 and stat.S_ISFIFO(os.fstat(fd).st_mode) for fd in (read_fd, write_fd)),
            'stage08_seam_peer_spawner_scope')
        argv = [sys.executable, '-I', '-S', '-B', str(CBASE/'peer_bootstrap.py'),
            '--manifest', grant['profile_ref']['path'], '--manifest-sha256', grant['profile_ref']['sha256'],
            '--folder', str(folder), '--read-fd', str(read_fd), '--write-fd', str(write_fd), '--parent-pid', str(os.getpid()),
            '--engineering-grant', grant['peer_grant_ref']['path'],
            '--engineering-grant-sha256', grant['peer_grant_ref']['sha256']]
        env = dict(PATH='/usr/bin:/bin', LANG='en_US.UTF-8', PYTHONDONTWRITEBYTECODE='1')
        peer_launch.update(pending=True, argv=argv, env=env)
        try:
            return subprocess.Popen(argv, cwd=str(PROJECT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, pass_fds=(read_fd, write_fd), env=env)
        finally:
            peer_launch['pending'] = False
    def timeout(_signum, _frame):
        raise TimeoutError('stage08_seam_wall_limit')
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, limit-30-(time.monotonic_ns()-started)/1e9))
    try:
        if fixture_id == 'PEER':
            result_ref, result = module.run(output, spawn_producer)
        elif fixture_id == 'U3':
            worker_ref = dict(grant['worker_manifest_ref'])
            worker_ref['path'] = str(PROJECT/worker_ref['path']) if not Path(worker_ref['path']).is_absolute() else worker_ref['path']
            result_ref, result = module.run(output, worker_ref)
        elif fixture_id == 'REPLAY':
            composition_ref = dict(grant['composition_ref'])
            composition_ref['path'] = str(PROJECT/composition_ref['path']) if not Path(composition_ref['path']).is_absolute() else composition_ref['path']
            result_ref, result = module.run(output, composition_ref)
        elif fixture_id == 'EFFECT':
            result_ref, result = module.run(output)
        else:
            output.mkdir(mode=0o700)
            result = module.run(project=PROJECT, isolated=output)
            result_ref = write(output/'result.json', result)
        completion = write(output/'bootstrap_completion.json', dict(schema='radik.stage08.seam_bootstrap_completion.v01',
            fixture_id=fixture_id, result_ref=result_ref, result_status=result['status'],
            source_profile_ref=grant['profile_ref'], grant_sha256=args.sha256,
            isolated_fixture_only=True, production_state_writes=False, owner_actual=False,
            wall_ns=time.monotonic_ns()-started))
        print(json.dumps(dict(status='COMPLETED', completion_ref=completion, result_ref=result_ref)), flush=True)
        return 0
    except BaseException as error:
        if output.exists():
            try:
                code = error.args[0] if isinstance(error, (ValueError, TimeoutError)) and error.args and type(error.args[0]) is str else 'stage08_seam_failed'
                write(output/'bootstrap_failure.json', dict(schema='radik.stage08.seam_bootstrap_failure.v01',
                    fixture_id=fixture_id, code=code, error_class=type(error).__name__,
                    owner_actual=False, wall_ns=time.monotonic_ns()-started))
            except BaseException:
                pass
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    raise SystemExit(main())
