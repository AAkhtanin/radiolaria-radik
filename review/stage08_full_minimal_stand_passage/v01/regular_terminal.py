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
            'radik.stage08.regular_admission.v02', 'radik.stage08.regular_admission.v03'),
        'stage08_regular_admission_required')
    manifest = reference(admission['profile_ref'])
    review = reference(manifest['source_review_ref'])
    require(manifest.get('profile_id') == 'stage08_connected_finite_minimal_stand_v01'
        and manifest.get('source_root') == CANDIDATE
        and review.get('reviewer') == '/root/source52_contract_reviewer'
        and type(review.get('author')) is str and bool(review['author'].strip())
        and review['author'] != review.get('reviewer')
        and review.get('status') == 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION'
        and review.get('pins') == manifest.get('pins'), 'stage08_regular_source_review')
    for name, expected in manifest['pins'].items():
        require(hashlib.sha256(read(name)).hexdigest() == expected, 'stage08_regular_source_changed')
    if admission.get('schema') == 'radik.stage08.regular_admission.v03':
        require(admission.get('input_consent') == consent == admission['input_scope_ref']['sha256'],
            'preview_explicit_input_consent')
    else:
        require(admission.get('save_consent') == consent == admission['save_scope_ref']['sha256'],
            'stage08_regular_explicit_SAVE_consent')
    gate = source_module(CANDIDATE+'/config/stage08_regular.py', manifest['pins'], 'stage08_regular_gate')
    binding = gate.validate(admission, admission_ref, read_ref=reference, read_bytes=read, now=int(time.time()))
    require(reference(admission['command_review_ref']).get('source_review_ref') == manifest['source_review_ref'],
        'stage08_regular_command_source_review')
    if gate.qualified_applicability(admission):
        descriptor = admission['archival_preservation']
        archived = reference(descriptor['inventory_ref'])
        require(archived.get('schema') == 'radik.stage08.archive_preservation_inventory.v01'
            and type(archived.get('files')) is list
            and len(archived['files']) == descriptor['reference_count']
            and sum(gate._dependency_ref(row)['size_bytes'] for row in archived['files'])
                == descriptor['total_bytes'], 'stage08_regular_archive_descriptor_binding')
        # Administrative metadata only; current decisions do not open these archive bodies.
    common = source_module(PASSAGE+'/owner_terminal.py', manifest['pins'], 'stage08_regular_monitor')
    for preserved in admission['preserved_guard_refs']:
        raw = read(preserved['path'])
        require(hashlib.sha256(raw).hexdigest() == preserved['sha256']
            and len(raw) == preserved['size_bytes'], 'stage08_regular_preserved_guard_changed')
    require(read('state/console_model_turns.json') == read(admission['baseline_console_ledger_ref']['path']),
        'stage08_regular_current_ledger_changed')
    if gate.qualified_applicability(admission):
        require(read('workspace/owner_documents/state/dynamic_tasks.json')
                == read(admission['baseline_task_state_ref']['path'])
            and not (PROJECT / 'state/normal_session_active.json').exists()
            and not (PROJECT / 'state/normal_session_active.json').is_symlink(),
            'stage08_regular_current_task_baseline_changed')
    raw = read(common.TIMING)
    require(hashlib.sha256(raw).hexdigest() == common.TIMING_SHA, 'stage08_regular_clock_changed')
    timing = types.ModuleType('stage08_regular_clock')
    timing.__file__ = str(PROJECT/common.TIMING)
    exec(compile(raw, timing.__file__, 'exec'), timing.__dict__)
    timing.LIMITS = dict(timing.LIMITS, **admission['limits'])
    return admission, binding, common, timing


def check_current_auth(admission, *, admission_ref, lock_fd):
    """Fresh no-network grant eligibility before consuming the ordinary scope."""
    manifest = reference(admission['profile_ref'])
    review_ref = admission['auth_only_review_ref']
    require(review_ref == manifest['auth_only_review_ref'], 'stage08_regular_AUTH_source_review')
    auth = source_module(CANDIDATE + '/config/plan_auth_only.py', manifest['pins'],
        'stage08_regular_AUTH_inspection')
    require(review_ref['path'] == str(auth.REVIEW.relative_to(PROJECT)),
        'stage08_regular_AUTH_review_path')
    observed = auth.check_existing(PROJECT, PROJECT / CANDIDATE,
        review_sha256=review_ref['sha256'], regular_admission_ref=admission_ref,
        owner_lock_fd=lock_fd)
    if admission.get('interaction_profile') == 'LOCAL_INTERACTIVE_PREVIEW_V01':
        print('Проверка текущего grant: '+str(observed.get('status'))+'; eligible='+str(observed.get('eligible')), flush=True)
    else:
        print('STAGE08 ' + json.dumps(dict(kind='REGULAR_AUTH_PRECHECK', **observed), sort_keys=True), flush=True)
    require(observed.get('status') == 'OWN_PLAN_GRANT_VERIFIED'
        and observed.get('eligible') is True and observed.get('current_grant_usable') is True
        and observed.get('grant_present') is True and observed.get('required_scopes_present') is True
        and type(observed.get('expires_at')) is int
        and observed['expires_at'] >= int(time.time()) + auth.OWNER_MINIMUM_SECONDS,
        'stage08_regular_current_grant_required')
    return observed


def recheck_before_reservation(admission_ref, admission, binding):
    """Finish the AUTH-read boundary with fresh bounded current observations."""
    require(reference(admission_ref) == admission
        and admission['issued_at'] <= int(time.time()) < admission['expires_at'],
        'stage08_regular_admission_changed_after_AUTH')
    require(read('state/console_model_turns.json') == read(admission['baseline_console_ledger_ref']['path']),
        'stage08_regular_ledger_changed_after_AUTH')
    if admission.get('applicability_profile') is not None:
        require(read('workspace/owner_documents/state/dynamic_tasks.json')
                == read(admission['baseline_task_state_ref']['path'])
            and not (PROJECT / 'state/normal_session_active.json').exists()
            and not (PROJECT / 'state/normal_session_active.json').is_symlink(),
            'stage08_regular_tasks_changed_after_AUTH')
    for guard in admission['preserved_guard_refs']:
        raw = read(guard['path'])
        require(len(raw) == guard['size_bytes']
            and hashlib.sha256(raw).hexdigest() == guard['sha256'],
            'stage08_regular_dependency_changed_after_AUTH')
    # Recheck direct executable bytes across the AUTH callback, not a full
    # deployment inventory or a traversal of historical evidence. The child
    # independently admits its own loaded code before application execution.
    for name, expected in reference(admission['profile_ref'])['pins'].items():
        require(hashlib.sha256(read(name)).hexdigest() == expected,
            'stage08_regular_source_changed_after_AUTH')
    for name in (binding['reservation'], binding['workspace'], admission['terminal_directory'],
            admission['evidence_directory'], 'state/stage08_save_operations/' + binding['compact_id']):
        target = PROJECT / name
        require(not target.exists() and not target.is_symlink(),
            'stage08_regular_scope_consumed_after_AUTH')


def child_command(common, admission_ref, consent, **clock):
    return common.child_command(admission_ref, consent, regular=True, **clock)


def supervise(admission_ref, consent):
    entry_at_ns, entry_cpu_ns = time.monotonic_ns(), time.process_time_ns()
    admission, binding, common, timing = load(admission_ref, consent)
    lock_fd = os.open(common.path('review/direct_plan_passage/owner_start.lock'), os.O_RDWR | os.O_NOFOLLOW)
    locked = False
    child, monitored, receipt, reservation = None, False, None, None
    folder = admission['terminal_directory']
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked = True
        require(not common.path(binding['reservation']).exists() and not common.path(folder).exists()
            and not common.path(binding['workspace']).exists()
            and not common.path('state/stage08_save_operations/'+binding['compact_id']).exists(),
            'stage08_regular_previous_attempt_present')
        # Recheck the current ledger and eligibility after acquiring the owner lock.
        admission, binding, common, timing = load(admission_ref, consent)
        auth_diagnostic = check_current_auth(admission, admission_ref=admission_ref, lock_fd=lock_fd)
        recheck_before_reservation(admission_ref, admission, binding)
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
            receipt=common.path(folder+'/receipt.json'), first_failure=common.path(folder+'/first_failure.json')),
            interactive=timing.InteractiveObservation(started),
            owner_operation_id=admission['owner_operation_id'], run_id=admission['run_id'],
            preview=admission.get('interaction_profile') == 'LOCAL_INTERACTIVE_PREVIEW_V01',
            escape_text=timing.display_text, preview_reader=common.ref,
            preview_evidence=admission['evidence_directory'])
        receipt = dict(schema='radik.stage08.regular_terminal_receipt.v01', status='STARTED',
            admission_ref=admission_ref, run_binding=run_binding, started_utc=started_utc,
            operation_started_ns=started, source_accepted=True, input_mode='INTERACTIVE',
            actual_acceptance='NOT_ASSERTED', automatic_retry=False, first_failure=None,
            AUTH_precheck=auth_diagnostic, owner_operation_id=admission['owner_operation_id'],
            run_id=admission['run_id'], entry_at_monotonic_ns=entry_at_ns,
            pre_reservation_preparation=dict(wall_ns=started-entry_at_ns,
                parent_process_cpu_ns=time.process_time_ns()-entry_cpu_ns,
                scope='SUPERVISE_ENTRY_BEFORE_LOAD_AUTH_AND_RESERVATION_TO_OPERATION_START'),
            session_mode='INTERACTIVE', failure_context='CURRENT_REGULAR_OPERATION_NOT_HISTORICAL_EXAM',
            children_reaped=False, process_group_closed=False, lock_released=False, events=[], signal_history=[])
        reservation = dict(schema='radik.stage08.owner_reservation.v01', state='RESERVED',
            admission_ref=admission_ref, run_binding=run_binding, operation_started_ns=started,
            owner_pid=os.getpid(), automatic_retry=False)
        fail = common.FailureRecorder(started_ns=started, receipt=receipt, cleanup=cleanup,
            persist_primary=lambda value: common.put(folder + '/first_failure.json', value),
            persist_secondary=lambda value: common.put(folder + '/secondary_failure_diagnostics.json',
                value, replace=common.path(folder + '/secondary_failure_diagnostics.json').exists()),
            console=console)
        try:
            console.start()
            preview = admission.get('interaction_profile') == 'LOCAL_INTERACTIVE_PREVIEW_V01'
            commands = None if preview else source_module(CANDIDATE+'/config/stage08_commands.py',
                reference(admission['profile_ref'])['pins'], 'stage08_regular_commands')
            require(timing.PREVIEW_PROFILE == 'LOCAL_INTERACTIVE_PREVIEW_V01' if preview else
                set(commands.PARAMETERS) == timing.INTERACTIVE_ACTIONS,
                'stage08_regular_interactive_action_protocol')
            common.put(binding['reservation'], reservation)
            common.put(folder+'/receipt.json', receipt)
            command = child_command(common, admission_ref, consent, lock_fd=lock_fd, started_ns=started,
                started_utc=started_utc, deadline_ns=clock.deadline_ns, run_binding=run_binding)
            receipt['child_launch_at_monotonic_ns'] = time.monotonic_ns()
            child = subprocess.Popen(command, cwd=PROJECT, stdin=None,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                pass_fds=(lock_fd,), env={'PATH':'/usr/bin:/bin', 'HOME':str(Path.home()), 'PYTHONDONTWRITEBYTECODE':'1'})
            receipt.update(child_pid=child.pid, process_group=child.pid, command=command)
            monitored = True
            def public_readback(ref):
                value = common.ref(ref)
                if commands is not None and value.get('status') == 'COMPLETED' and value.get('command') in commands.PARAMETERS:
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
            if locked:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)
    receipt['lock_released'] = True
    receipt['status'] = 'ORDINARY_CLOSED' if receipt['first_failure'] is None else 'FAILED_CLOSED_NO_RETRY'
    receipt['interactive_measurement'] = console.observation(time.monotonic_ns())
    receipt_ref = common.put(folder+'/receipt.json', receipt, replace=common.path(folder+'/receipt.json').exists())
    reservation_ref = None
    if common.path(binding['reservation']).exists() and common.ref(dict(path=binding['reservation'],
            sha256=common.sha(common.read(binding['reservation'])),
            size_bytes=len(common.read(binding['reservation'])))).get('run_binding') == run_binding:
        reservation.update(state='CLOSED', receipt_ref=receipt_ref, outcome=receipt['status'], retry_allowed=False)
        reservation_ref = common.put(binding['reservation'], reservation, replace=True)
    console.closed(receipt, final_receipt_persisted=True,
        final_reservation_persisted=reservation_ref is not None)
    print(json.dumps(dict(status=receipt['status'], receipt_ref=receipt_ref,
        owner_exam_executed=False, automatic_RETURN=False, new_acceptance_asserted=False)), flush=True)
    return 0 if receipt['first_failure'] is None else 2


def main():
    print('Радик: подготовка входа. Готовность ребёнка ещё не подтверждена.', flush=True)
    parser = argparse.ArgumentParser(description='One separately admitted interactive Stage08 operation.')
    parser.add_argument('--admission', required=True)
    parser.add_argument('--sha256', required=True)
    consents = parser.add_mutually_exclusive_group(required=True)
    consents.add_argument('--save-consent')
    consents.add_argument('--input-consent')
    args = parser.parse_args()
    require(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
        'stage08_regular_isolated_interpreter')
    raw = read(args.admission)
    admission=json.loads(raw)
    require((admission.get('interaction_profile') == 'LOCAL_INTERACTIVE_PREVIEW_V01') == (args.input_consent is not None),
        'preview_user_consent_option')
    return supervise(dict(path=args.admission, sha256=args.sha256, size_bytes=len(raw)),
        args.input_consent if args.input_consent is not None else args.save_consent)


if __name__ == '__main__':
    raise SystemExit(main())
