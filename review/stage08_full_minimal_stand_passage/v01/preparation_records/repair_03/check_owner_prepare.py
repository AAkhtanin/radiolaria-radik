"""Admitted isolated real owner preparation, with no application or AUTH import.

Every case uses exact candidate code and explicitly projected metadata in its own
owned_simulated_project. Only project roots change. The real parent gate and real
launch -> prepare -> require_eligible functions execute without replacement.
"""
import argparse
import dataclasses
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shlex
import signal
import stat
import subprocess
import sys
import time
import types

ROOT = Path('/Users/admin/Projects/RadiolariaRadik')
REVIEWER = '/root/stage07_recovery_reviewer'
OUTPUT = 'review/stage08_full_minimal_stand_passage/isolated/OWNER_PREPARE_03'
CASE_IDS = ('POSITIVE', 'MISSING_ID', 'WRONG_ID')
MAX_FILE = 64 * 1024 * 1024
SELF = Path(__file__).absolute()


def require(value, code):
    if not value:raise ValueError(code)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
        allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def owned(relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/')),
        'owner_prepare_control_path')
    path = ROOT
    for component in relative.split('/'):
        path /= component
        require(not path.is_symlink(), 'owner_prepare_control_symlink')
    return path


def read_path(path):
    require(path.is_absolute() and path.resolve(strict=True) == path, 'owner_prepare_exact_path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= MAX_FILE, 'owner_prepare_regular_bound')
        raw = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and (before.st_dev, before.st_ino, before.st_size,
        before.st_mtime_ns, before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size,
        after.st_mtime_ns, after.st_ctime_ns), 'owner_prepare_read_changed')
    return raw


def exact(reference):
    require(type(reference) is dict and set(reference) == {'path', 'sha256', 'size_bytes'}
        and type(reference['size_bytes']) is int and 0 <= reference['size_bytes'] <= MAX_FILE
        and type(reference['sha256']) is str and re.fullmatch('[0-9a-f]{64}', reference['sha256']),
        'owner_prepare_reference_shape')
    path = Path(reference['path'])
    path = path if path.is_absolute() else owned(reference['path'])
    raw = read_path(path)
    require(len(raw) == reference['size_bytes'] and digest(raw) == reference['sha256'],
        'owner_prepare_reference_changed')
    return path, raw


def reference(path):
    data = read_path(path)
    return dict(path=str(path.relative_to(ROOT)), sha256=digest(data), size_bytes=len(data))


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    raw = encode(value) + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    require(read_path(path) == raw, 'owner_prepare_write_readback')
    return reference(path)


def load_grant(path, expected):
    raw = read_path(owned(path))
    require(digest(raw) == expected, 'owner_prepare_grant_changed')
    grant = json.loads(raw)
    require(grant.get('schema') == 'radik.stage08.owner_prepare_control_grant.v01'
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_TRUE_STAGE08_OWNER_PREPARE_CONTROL'
        and grant.get('reviewer') == REVIEWER and type(grant.get('author')) is str
        and bool(grant['author'].strip()) and grant['author'] != REVIEWER
        and grant.get('AUTH_model_Work_E_SAVE_owner_actual_allowed') is False
        and grant.get('evidence_directory') == OUTPUT
        and type(grant.get('max_wall_seconds')) is int and 0 < grant['max_wall_seconds'] <= 300
        and type(grant.get('cases')) is list and [c.get('id') for c in grant['cases']] == list(CASE_IDS),
        'owner_prepare_independent_grant')
    require(grant.get('helper_ref') == reference(SELF), 'owner_prepare_helper_pin')
    reads = {str(owned(path))}
    for ref in grant['read_refs']:
        p, _ = exact(ref);reads.add(str(p))
    for case in grant['cases']:
        spec = mirror_spec(case)
        reads.add(str(owned(case['mirror_manifest_ref']['path'])))
        for row in spec['files']:
            p, _ = exact(row['source_ref']);reads.add(str(p))
    for key in ('production_admission_ref', 'production_terminal_ref'):
        p, _ = exact(grant[key]);reads.add(str(p))
    require(str(SELF) in reads, 'owner_prepare_helper_read_pin')
    return grant, reads


def mirror_spec(case):
    _, raw = exact(case['mirror_manifest_ref'])
    spec = json.loads(raw)
    require(spec.get('schema') == 'radik.stage08.owner_prepare_mirror.v01'
        and spec.get('classification') == 'SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY'
        and spec.get('case') == case['id'] and spec.get('authority_issued') is False
        and spec.get('destination_root') == OUTPUT + '/' + case['id'] + '/owned_simulated_project'
        and type(spec.get('files')) is list and 1 <= len(spec['files']) <= 8192,
        'owner_prepare_mirror_scope')
    expected = None if case['id'] == 'POSITIVE' else 'stage08_owner_command_identity'
    require(case.get('expected_parent_reason') == case.get('expected_child_reason') == expected,
        'owner_prepare_expected_control')
    return spec


def copy_case(case):
    spec = mirror_spec(case)
    mirror = owned(spec['destination_root'])
    require(not mirror.exists(), 'owner_prepare_mirror_must_be_new')
    mirror.mkdir(parents=True, mode=0o700)
    copied = []
    seen = set()
    for row in spec['files']:
        require(set(row) == {'source_ref', 'destination_rel', 'kind'}
            and row['kind'] in ('EXACT_CODE_OR_RESOURCE', 'PROJECTED_METADATA'), 'owner_prepare_copy_shape')
        relative = row['destination_rel']
        require(type(relative) is str and relative and not relative.startswith('/')
            and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/'))
            and relative not in seen, 'owner_prepare_copy_path')
        seen.add(relative)
        source, raw = exact(row['source_ref'])
        target = mirror/relative
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:stream.write(raw)
        require(read_path(target) == raw, 'owner_prepare_copy_readback')
        copied.append(dict(source_ref=row['source_ref'], copy_ref=reference(target), kind=row['kind']))
    for relative, pin in spec['source_pins'].items():
        require(relative in seen and digest(read_path(mirror/relative)) == pin,
            'owner_prepare_source_exact')
    return spec, put(mirror.parent/'copy_readback.json', dict(
        schema='radik.stage08.owner_prepare_copy_readback.v01', case=case['id'],
        classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY', copies=copied,
        actual_code_bytes_changed=False, production_paths_written=False))


def compile_exact(path, name):
    data = read_path(path)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(data, str(path), 'exec'), module.__dict__)
    return module, dict(path=str(path.relative_to(ROOT)), sha256=digest(data), size_bytes=len(data))


def run_production_readback(grant, reads):
    """Read the real production admission; do not reserve, lock or spawn it."""
    output = owned(OUTPUT)/'production_command_result.json'
    phase = {'report': False, 'writes': 0}
    def audit(event, values):
        if event == 'import' and values and (values[0] == 'app' or values[0].startswith(('app.', 'hedgehog'))):
            raise PermissionError('owner_prepare_application_import_denied')
        if event == 'open':
            value, mode, flags = values
            if type(value) is int:
                if value in (0, 1, 2):return
                try:value = fcntl.fcntl(value, fcntl.F_GETPATH, bytes(1024)).split(b'\0', 1)[0].decode()
                except (OSError, ValueError):raise PermissionError('owner_prepare_unknown_descriptor')
            p = Path(os.path.abspath(os.fspath(value)))
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                require(phase['report'] and p == output, 'owner_prepare_production_write_denied')
                phase['writes'] += 1
            else:require(str(p) in reads or p == output, 'owner_prepare_production_read_scope')
        if event in ('socket.__new__', 'socket.connect', 'subprocess.Popen', 'os.system', 'os.fork',
                'os.posix_spawn', 'os.remove', 'os.rename', 'os.rmdir', 'os.link', 'os.symlink'):
            raise PermissionError('owner_prepare_production_effect_denied')
        if event == 'os.mkdir':
            require(phase['report'] and Path(os.path.abspath(values[0])) == output.parent,
                'owner_prepare_production_directory_denied')
    sys.addaudithook(audit)
    terminal_path = owned(grant['production_terminal_ref']['path'])
    terminal, terminal_ref = compile_exact(terminal_path, 'stage08_real_readonly_parent')
    require(terminal.PROJECT == ROOT, 'owner_prepare_production_root')
    admission_ref = grant['production_admission_ref']
    admission = json.loads(read_path(owned(admission_ref['path'])))
    admission, timing = terminal.load(admission_ref, admission['save_consent'])
    require(phase['writes'] == 0 and not owned(terminal.RESERVATION).exists(),
        'owner_prepare_production_side_effect')
    owner_argv = [str(ROOT/'.venv-plan/bin/python'), '-I', '-S', '-B', str(terminal_path),
        '--admission', admission_ref['path'], '--sha256', admission_ref['sha256'],
        '--save-consent', admission['save_consent']]
    synthetic = dict(lock_fd=99, started_ns=1000000000, started_utc=1,
        deadline_ns=1000000000 + admission['limits']['operation_seconds']*1000000000,
        run_binding='0'*64)
    child_argv = terminal.child_command(admission_ref, admission['save_consent'], **synthetic)
    receipt_ref = dict(path=admission['terminal_directory']+'/receipt.json', sha256='0'*64, size_bytes=0)
    tail_argv = terminal.return_command(admission_ref, receipt_ref)
    require('--console' in child_argv and '--stage08-admission' in child_argv
        and child_argv[child_argv.index('--stage08-admission')+1] == admission_ref['path']
        and child_argv[child_argv.index('--stage08-admission-sha256')+1] == admission_ref['sha256']
        and child_argv[child_argv.index('--stage08-save-consent')+1] == admission['save_consent']
        and tail_argv[tail_argv.index('--admission')+1] == admission_ref['path']
        and tail_argv[tail_argv.index('--receipt')+1] == receipt_ref['path'],
        'owner_prepare_complete_command_binding')
    phase['report'] = True
    report = dict(schema='radik.stage08.owner_prepare_production_command.v01', status='PASS',
        production_parent_load=True, production_owner_reservation_created=False, application_child_spawned=False,
        candidate_application_imports=0, AUTH_model_Work_E_SAVE_calls=0,
        admission_ref=admission_ref, terminal_ref=terminal_ref,
        owner_operation_id=admission['owner_operation_id'], save_consent=admission['save_consent'],
        owner_argv=owner_argv, owner_command=shlex.join(owner_argv), child_argv=child_argv,
        return_argv=tail_argv, synthetic_argv_fields=synthetic, synthetic_receipt_ref=receipt_ref,
        command_execution_performed=False, production_state_writes=False)
    put(output, report)
    print(json.dumps(dict(status='PASS', result_ref=reference(output))))


def run_case(args, grant, reads):
    case = next(c for c in grant['cases'] if c['id'] == args.case)
    spec = mirror_spec(case)
    mirror = owned(spec['destination_root'])
    source_rows = {row['destination_rel']: row for row in spec['files']}
    for relative, row in source_rows.items():
        raw = read_path(mirror/relative)
        require(digest(raw) == row['source_ref']['sha256'] and len(raw) == row['source_ref']['size_bytes'],
            'owner_prepare_mirror_changed')
        reads.add(str(mirror/relative))
    reads.add(str(owned(case['mirror_manifest_ref']['path'])))
    cache = mirror/json.loads(read_path(mirror/spec['admission_ref']['path']))['evidence_directory']/'bytecode_absent'
    phase = {'name': 'PARENT_READ_ONLY', 'writes': 0, 'denied_app_imports': 0}
    reservation_path = None
    result_path = mirror.parent/'case_result.json'
    lock_path = mirror/'review/direct_plan_passage/owner_start.lock'
    def audit(event, values):
        if event == 'import' and values and (values[0] == 'app' or values[0].startswith(('app.', 'hedgehog'))):
            phase['denied_app_imports'] += 1
            raise PermissionError('owner_prepare_application_import_denied')
        if event == 'open':
            value, mode, flags = values
            if type(value) is int:
                if value in (0, 1, 2):return
                try:value = fcntl.fcntl(value, fcntl.F_GETPATH, bytes(1024)).split(b'\0', 1)[0].decode()
                except (OSError, ValueError):raise PermissionError('owner_prepare_unknown_descriptor')
            p = Path(os.path.abspath(os.fspath(value)))
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                require(phase['name'] in ('SEED_ISOLATED_OWNER', 'CHILD_PREPARE', 'REPORT')
                    and p in {lock_path, reservation_path, result_path}, 'owner_prepare_write_scope')
                phase['writes'] += 1
            else:
                require(str(p) in reads or p in {reservation_path, result_path}
                    or (p.is_relative_to(cache) and not p.exists()), 'owner_prepare_read_scope')
        if event in ('socket.__new__', 'socket.connect', 'subprocess.Popen', 'os.system', 'os.fork', 'os.posix_spawn'):
            raise PermissionError('owner_prepare_external_effect_denied')
        if event in ('os.remove', 'os.rename', 'os.rmdir', 'os.link', 'os.symlink'):
            raise PermissionError('owner_prepare_mutation_denied')
        if event == 'os.mkdir':
            p = Path(os.path.abspath(values[0]))
            require(phase['name'] in ('SEED_ISOLATED_OWNER', 'REPORT')
                and p.is_relative_to(mirror.parent), 'owner_prepare_directory_scope')
    sys.addaudithook(audit)
    started = time.monotonic_ns()
    terminal, terminal_ref = compile_exact(mirror/spec['terminal_relative'], 'stage08_isolated_parent')
    terminal.PROJECT = mirror
    admission_ref = spec['admission_ref']
    admission = json.loads(read_path(mirror/admission_ref['path']))
    parent_reason = None
    try:terminal.load(admission_ref, admission['save_consent'])
    except ValueError as error:parent_reason = str(error)
    require(parent_reason == case['expected_parent_reason'], 'owner_prepare_parent_result')
    require(phase['writes'] == 0, 'owner_prepare_parent_must_be_read_only')
    reservation_path = mirror/terminal.RESERVATION
    require(not reservation_path.exists() and not (mirror/admission['evidence_directory']).exists(),
        'owner_prepare_parent_no_reservation')
    phase['name'] = 'SEED_ISOLATED_OWNER'
    reservation_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    operation_started_ns = time.monotonic_ns()
    operation_started_utc = int(time.time())
    run_binding = digest(encode(dict(admission_ref=admission_ref, operation_started_ns=operation_started_ns,
        operation_started_utc=operation_started_utc, owner_pid=os.getpid())))
    fixture_reservation = dict(schema='radik.stage08.owner_reservation.v01', state='RESERVED',
        admission_ref=admission_ref, operation_started_ns=operation_started_ns,
        owner_pid=os.getpid(), run_binding=run_binding, automatic_retry=False,
        fixture_only=True, production_owner_execution=False)
    fixture_reservation_ref = put(reservation_path, fixture_reservation)
    lock_fd = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW)
    child_reason = None
    boundary = None
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        launch, launch_ref = compile_exact(mirror/spec['launch_relative'], 'stage08_isolated_real_launch')
        launch.REAL_PROJECT = mirror
        phase['name'] = 'CHILD_PREPARE'
        parameters = argparse.Namespace(stage08_admission=admission_ref['path'],
            stage08_admission_sha256=admission_ref['sha256'], stage08_save_consent=admission['save_consent'],
            stage08_regular=False, owner_lock_fd=lock_fd, owner_operation_started_ns=operation_started_ns,
            owner_operation_deadline_ns=operation_started_ns + admission['limits']['operation_seconds'] * 1000000000,
            owner_operation_started_utc=operation_started_utc, owner_run_binding=run_binding)
        try:boundary = launch.stage08_main(parameters, stop_after_owner_prepare=True)
        except ValueError as error:child_reason = str(error)
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN);os.close(lock_fd)
    require(child_reason == case['expected_child_reason'], 'owner_prepare_child_result')
    forbidden = sorted(name for name in sys.modules if name == 'app' or name.startswith(('app.', 'hedgehog')))
    require(not forbidden and phase['denied_app_imports'] == 0, 'owner_prepare_no_application_imports')
    profile = sys.modules.get('config.stage08_profile')
    require(profile is not None, 'owner_prepare_real_profile_loaded')
    if case['id'] == 'POSITIVE':
        require(boundary['status'] == 'PASS_REAL_OWNER_PREPARE_BEFORE_APPLICATION_IMPORT'
            and boundary['boundary'] == 'AFTER_PREPARE_AND_REQUIRE_ELIGIBLE_BEFORE_SITE_AND_APP'
            and profile.current(mirror).mode == 'OWNER', 'owner_prepare_real_boundary')
    else:require(boundary is None and profile.current(mirror) is None, 'owner_prepare_failure_no_context')
    phase['name'] = 'REPORT'
    result = dict(schema='radik.stage08.owner_prepare_case_result.v01', status='PASS', case=case['id'],
        classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY', parent_reason=parent_reason,
        child_reason=child_reason, parent_writes=0, parent_reservation_created=False,
        actual_parent_load=True, actual_launch_stage08_main=True, actual_profile_prepare=True,
        actual_require_eligible=case['id'] == 'POSITIVE', stop_boundary=boundary,
        metadata_projection_ref=case['mirror_manifest_ref'], terminal_source_ref=terminal_ref,
        launch_source_ref=launch_ref, profile_source_ref=reference(Path(profile.__file__)),
        fixture_reservation_ref=fixture_reservation_ref, lock_released=True,
        forbidden_imports=forbidden, AUTH_model_Work_E_SAVE_calls=0, production_state_writes=False,
        elapsed_ns=time.monotonic_ns()-started)
    put(result_path, result)
    print(json.dumps(dict(status='PASS', case=args.case, result_ref=reference(result_path))))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--case', choices=CASE_IDS)
    parser.add_argument('--production-readback', action='store_true')
    args = parser.parse_args()
    started = time.monotonic_ns()
    grant, reads = load_grant(args.grant, args.sha256)
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
        and Path(sys.prefix) == ROOT/'.venv-plan', 'owner_prepare_control_interpreter')
    require(not (args.case and args.production_readback), 'owner_prepare_mode')
    if args.production_readback:return run_production_readback(grant, reads)
    if args.case:return run_case(args, grant, reads)
    output = owned(OUTPUT)
    require(not output.exists(), 'owner_prepare_output_must_be_new')
    output.mkdir(parents=True, mode=0o700)
    cases = []
    production_command = [sys.executable, '-I', '-S', '-B', str(SELF), '--grant', args.grant,
        '--sha256', args.sha256, '--production-readback']
    completed = subprocess.run(production_command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, cwd=ROOT, timeout=grant['max_wall_seconds'],
        env={'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'})
    for label, data in (('stdout', completed.stdout), ('stderr', completed.stderr)):
        require(len(data) <= 1024*1024, 'owner_prepare_child_output_bound')
        with (output/('production_'+label+'.raw')).open('xb') as stream:stream.write(data)
    require(completed.returncode == 0, 'owner_prepare_production_readback_failed')
    production_report = json.loads(read_path(output/'production_command_result.json'))
    for case in grant['cases']:
        require(time.monotonic_ns() < started + grant['max_wall_seconds']*1000000000,
            'owner_prepare_control_deadline')
        spec, copy_ref = copy_case(case)
        command = [sys.executable, '-I', '-S', '-B', str(SELF), '--grant', args.grant,
            '--sha256', args.sha256, '--case', case['id']]
        # Retain the outer check's process group. An interrupted helper cannot
        # leave a separately grouped case behind. Reserve one second for reap.
        remaining = grant['max_wall_seconds'] - (time.monotonic_ns()-started)/1e9
        require(remaining > 1, 'owner_prepare_control_deadline')
        child = None
        timed_out = False
        stdout = stderr = b''
        try:
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, cwd=ROOT,
                env={'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'})
            try:stdout, stderr = child.communicate(timeout=remaining-1)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                stdout, stderr = child.communicate(timeout=max(0.01,
                    grant['max_wall_seconds']-(time.monotonic_ns()-started)/1e9))
        finally:
            if child is not None and child.poll() is None:
                child.kill()
                child.wait(timeout=max(0.01, grant['max_wall_seconds']-(time.monotonic_ns()-started)/1e9))
            if child is not None:
                for stream in (child.stdout, child.stderr):
                    if stream is not None and not stream.closed:stream.close()
        for label, data in (('stdout', stdout), ('stderr', stderr)):
            require(len(data) <= 1024*1024, 'owner_prepare_child_output_bound')
            target = output/case['id']/(label+'.raw')
            with target.open('xb') as stream:stream.write(data)
        require(not timed_out and child.returncode == 0, 'owner_prepare_case_process_failed')
        case_result_path = output/case['id']/'case_result.json'
        result = json.loads(read_path(case_result_path))
        require(result['status'] == 'PASS', 'owner_prepare_case_not_passed')
        cases.append(dict(id=case['id'], copy_readback_ref=copy_ref, result_ref=reference(case_result_path),
            child_pid=child.pid, exit_code=child.returncode, reaped=True,
            stdout_ref=reference(output/case['id']/'stdout.raw'), stderr_ref=reference(output/case['id']/'stderr.raw')))
    result = dict(schema='radik.stage08.owner_prepare_control_result.v01', status='PASS', cases=cases,
        actual_candidate_code=True, projected_metadata_explicit=True, production_owner_actual=False,
        old_reservation_reused=False, AUTH_model_Work_E_SAVE_calls=0, candidate_application_imports=0,
        production_readback_ref=reference(output/'production_command_result.json'),
        owner_command=production_report['owner_command'], owner_argv=production_report['owner_argv'],
        elapsed_ns=time.monotonic_ns()-started)
    rr = put(output/'result.json', result)
    print(json.dumps(dict(status='PASS', result_ref=rr, elapsed_ns=result['elapsed_ns'])))


if __name__ == '__main__':main()
