"""Future finite interactive Stage08 entry; fresh authority must be issued first.

This launcher shares the admitted owner's process monitor and command handlers.
It never reuses the exam reservation, SAVE consent or automatic RETURN tail.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import types

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = 'review/stage08_full_minimal_stand_passage/candidate_checkout'
PASSAGE = CANDIDATE + '/review/stage08_full_minimal_stand_passage/v01'


def require(value, code):
    if not value:
        raise ValueError(code)


def read(relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/')),
        'stage08_regular_owned_path')
    path = PROJECT
    for part in relative.split('/'):
        path /= part
        require(not path.is_symlink(), 'stage08_regular_symlink')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= 64 * 1024 * 1024, 'stage08_regular_read_bound')
        raw = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
        (after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'stage08_regular_read_changed')
    return raw


def reference(ref):
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'},
        'stage08_regular_reference_shape')
    raw = read(ref['path'])
    require(hashlib.sha256(raw).hexdigest() == ref['sha256'] and len(raw) == ref['size_bytes'],
        'stage08_regular_reference_changed')
    return json.loads(raw)


def source_module(relative, pins, name):
    raw = read(relative)
    require(hashlib.sha256(raw).hexdigest() == pins.get(relative), 'stage08_regular_source_changed')
    module = types.ModuleType(name)
    module.__file__ = str(PROJECT/relative)
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    return module


def load(admission_ref, consent):
    """Read exact authority and source before importing any candidate module."""
    admission = reference(admission_ref)
    require(admission.get('schema') in ('radik.stage08.regular_admission.v01',
            'radik.stage08.regular_admission.v02'),
        'stage08_regular_admission_required')
    manifest = reference(admission['profile_ref'])
    review = reference(manifest['source_review_ref'])
    require(manifest.get('profile_id') == 'stage08_connected_finite_minimal_stand_v01'
        and manifest.get('source_root') == CANDIDATE
        and review.get('reviewer') == '/root/step2a_recovery_reviewer'
        and type(review.get('author')) is str and bool(review['author'].strip())
        and review['author'] != review.get('reviewer')
        and review.get('status') == 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION'
        and review.get('pins') == manifest.get('pins'), 'stage08_regular_source_review')
    for name, expected in manifest['pins'].items():
        require(hashlib.sha256(read(name)).hexdigest() == expected, 'stage08_regular_source_changed')
    require(admission.get('save_consent') == consent == admission['save_scope_ref']['sha256'],
        'stage08_regular_explicit_SAVE_consent')
    gate = source_module(CANDIDATE+'/config/stage08_regular.py', manifest['pins'], 'stage08_regular_gate')
    binding = gate.validate(admission, admission_ref, read_ref=reference, read_bytes=read, now=int(time.time()))
    require(reference(admission['command_review_ref']).get('source_review_ref') == manifest['source_review_ref'],
        'stage08_regular_command_source_review')
    common = source_module(PASSAGE+'/owner_terminal.py', manifest['pins'], 'stage08_regular_monitor')
    for preserved in admission['preserved_guard_refs']:
        raw = read(preserved['path'])
        require(hashlib.sha256(raw).hexdigest() == preserved['sha256']
            and len(raw) == preserved['size_bytes'], 'stage08_regular_preserved_guard_changed')
    require(read('state/console_model_turns.json') == read(admission['baseline_console_ledger_ref']['path']),
        'stage08_regular_current_ledger_changed')
    raw = read(common.TIMING)
    require(hashlib.sha256(raw).hexdigest() == common.TIMING_SHA, 'stage08_regular_clock_changed')
    timing = types.ModuleType('stage08_regular_clock')
    timing.__file__ = str(PROJECT/common.TIMING)
    exec(compile(raw, timing.__file__, 'exec'), timing.__dict__)
    timing.LIMITS = dict(timing.LIMITS, **admission['limits'])
    return admission, binding, common, timing


def child_command(common, admission_ref, consent, **clock):
    return common.child_command(admission_ref, consent, regular=True, **clock)


def supervise(admission_ref, consent):
    admission, binding, common, timing = load(admission_ref, consent)
    lock_fd = os.open(common.path('review/direct_plan_passage/owner_start.lock'), os.O_RDWR | os.O_NOFOLLOW)
    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    child, monitored, receipt, reservation = None, False, None, None
    folder = admission['terminal_directory']
    try:
        require(not common.path(binding['reservation']).exists() and not common.path(folder).exists()
            and not common.path(binding['workspace']).exists()
            and not common.path('state/stage08_save_operations/'+binding['compact_id']).exists(),
            'stage08_regular_previous_attempt_present')
        # Recheck the current ledger and eligibility after acquiring the owner lock.
        admission, binding, common, timing = load(admission_ref, consent)
        started, started_utc = time.monotonic_ns(), int(time.time())
        if admission['schema'] == 'radik.stage08.regular_admission.v01':
            require(started_utc + admission['limits']['operation_seconds'] <= admission['expires_at'],
                'stage08_regular_insufficient_admission_lifetime')
        clock = timing.Deadline(started, limits=timing.LIMITS)
        cleanup = timing.CleanupBoundary(started_ns=started, limits=timing.LIMITS)
        run_binding = common.sha(dict(admission_ref=admission_ref, operation_started_ns=started,
            operation_started_utc=started_utc, owner_pid=os.getpid()))
        outputs = {name: common.path(folder+'/'+name+'.raw') for name in ('stdout', 'stderr')}
        console = common.ConsoleProgress(clock=clock, output_paths=dict(outputs,
            receipt=common.path(folder+'/receipt.json'), first_failure=common.path(folder+'/first_failure.json')))
        receipt = dict(schema='radik.stage08.regular_terminal_receipt.v01', status='STARTED',
            admission_ref=admission_ref, run_binding=run_binding, started_utc=started_utc,
            operation_started_ns=started, source_accepted=True, input_mode='INTERACTIVE',
            actual_acceptance='NOT_ASSERTED', automatic_retry=False, first_failure=None,
            children_reaped=False, process_group_closed=False, lock_released=False, events=[], signal_history=[])
        reservation = dict(schema='radik.stage08.owner_reservation.v01', state='RESERVED',
            admission_ref=admission_ref, run_binding=run_binding, operation_started_ns=started,
            owner_pid=os.getpid(), automatic_retry=False)
        def fail(code, error_class='RuntimeError', at_ns=None):
            if receipt['first_failure'] is not None:
                return
            observed = time.monotonic_ns()
            stop = observed if at_ns is None else at_ns
            require(started <= stop <= observed, 'stage08_regular_failure_clock')
            cleanup.begin(observed, known_stop_ns=stop)
            if type(code) is not str or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', code):
                code = 'stage08_regular_failure'
            receipt['first_failure'] = dict(phase='STAGE08_REGULAR_TERMINAL', code=code,
                error_class=error_class, at_monotonic_ns=stop)
            try:
                common.put(folder+'/first_failure.json', receipt['first_failure'])
                receipt['primary_failure_persisted'] = True
            except BaseException:
                receipt['primary_failure_persisted'] = False
            try:
                console.failure(receipt['first_failure'], persisted=receipt['primary_failure_persisted'])
            except BaseException as display_error:
                receipt['failure_display_error_class'] = type(display_error).__name__
        try:
            console.start()
            commands = source_module(CANDIDATE+'/config/stage08_commands.py',
                reference(admission['profile_ref'])['pins'], 'stage08_regular_commands')
            print(json.dumps(dict(kind='STAGE08_COMMAND_HELP', input='One JSON action/parameters object per line; EOF exits.',
                commands=[commands.request(action, save_consent=consent) for action in commands.PARAMETERS],
                authority='Only this fresh admitted operation; no automatic retries.')), flush=True)
            common.put(binding['reservation'], reservation)
            common.put(folder+'/receipt.json', receipt)
            command = child_command(common, admission_ref, consent, lock_fd=lock_fd, started_ns=started,
                started_utc=started_utc, deadline_ns=clock.deadline_ns, run_binding=run_binding)
            child = subprocess.Popen(command, cwd=PROJECT, stdin=None,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                pass_fds=(lock_fd,), env={'PATH':'/usr/bin:/bin', 'HOME':str(Path.home()), 'PYTHONDONTWRITEBYTECODE':'1'})
            receipt.update(child_pid=child.pid, process_group=child.pid, command=command)
            monitored = True
            def public_readback(ref):
                value = common.ref(ref)
                if value.get('status') == 'COMPLETED' and value.get('command') in commands.PARAMETERS:
                    parsed = commands.parse(dict(action=value['command'], parameters=value.get('parameters')),
                        save_consent=consent)
                    print(json.dumps(dict(kind='STAGE08_COMMAND_COMPLETED', action=parsed['action'],
                        cumulative_attempts=value.get('cumulative_attempts'), verified_readback_ref=ref)), flush=True)
                return value
            common.supervise_child(child=child, timing=timing, clock=clock, cleanup=cleanup,
                run_binding=run_binding, receipt=receipt, output_paths=outputs,
                readback=public_readback, persist=lambda value: common.put(folder+'/receipt.json', value, replace=True),
                fail=fail, console=console)
        except BaseException as error:
            fail(error.args[0] if error.args else 'stage08_regular_failure', type(error).__name__)
        finally:
            if not monitored:
                cleanup.begin(time.monotonic_ns())
                try:
                    receipt.update(common.cleanup_group(child, cleanup, fail))
                except BaseException as error:
                    fail('stage08_regular_cleanup_failed', type(error).__name__)
                receipt.update(measurement=clock.measurement(time.monotonic_ns()), cleanup=cleanup.measurement(),
                    elapsed_wall_ns=time.monotonic_ns()-started,
                    elapsed_parent_cpu_ns=time.process_time_ns()-console.started_cpu_ns)
    finally:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)
    receipt['lock_released'] = True
    receipt['status'] = 'ORDINARY_CLOSED' if receipt['first_failure'] is None else 'FAILED_CLOSED_NO_RETRY'
    receipt_ref = common.put(folder+'/receipt.json', receipt, replace=common.path(folder+'/receipt.json').exists())
    if common.path(binding['reservation']).exists() and common.ref(dict(path=binding['reservation'],
            sha256=common.sha(common.read(binding['reservation'])),
            size_bytes=len(common.read(binding['reservation'])))).get('run_binding') == run_binding:
        reservation.update(state='CLOSED', receipt_ref=receipt_ref, outcome=receipt['status'], retry_allowed=False)
        common.put(binding['reservation'], reservation, replace=True)
    console.closed(receipt)
    print(json.dumps(dict(status=receipt['status'], receipt_ref=receipt_ref,
        owner_exam_executed=False, automatic_RETURN=False, new_acceptance_asserted=False)), flush=True)
    return 0 if receipt['first_failure'] is None else 2


def main():
    parser = argparse.ArgumentParser(description='One separately admitted interactive Stage08 operation.')
    parser.add_argument('--admission', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--save-consent', required=True)
    args = parser.parse_args()
    require(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
        'stage08_regular_isolated_interpreter')
    raw = read(args.admission)
    return supervise(dict(path=args.admission, sha256=args.sha256, size_bytes=len(raw)), args.save_consent)


if __name__ == '__main__':
    raise SystemExit(main())
