"""Separately admitted grant inspection and explicit owner authorization only.

No Stage08 context, reservation, catalog, model, Work, E or SAVE is created.
The installed application eligibility gate remains effective. Private material
stays inside PlanAuth; only a bounded public projection leaves this module.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
SOURCE = PROJECT / 'review/stage08_full_minimal_stand_passage/candidate_checkout'
REVIEW = SOURCE / 'review/stage08_full_minimal_stand_passage/v01/auth_only_source_review_host_binding_01.json'
REVIEWER = '/root/source52_contract_reviewer'
REQUIRED = frozenset(('config/plan_auth_only.py', 'app/__init__.py',
    'app/plan_auth.py', 'config/application_profile_gate.py',
    'config/stage08_profile.py', 'config/stage08_regular.py', 'config/stage08_refresh.py', 'app/console_continuation.py',
    'review/transport/plan_dependencies.py',
    'review/transport/direct_plan_gate.py'))
OWNER_MINIMUM_SECONDS = 120


def require(ok, code):
    if not ok:
        raise ValueError(code)


def read(path):
    path = Path(path)
    require(path.is_absolute() and path.is_relative_to(PROJECT)
        and not any(part in ('.', '..') for part in path.parts), 'auth_only_owned_path')
    for node in (path, *path.parents):
        require(not node.is_symlink(), 'auth_only_symlink')
        if node == PROJECT:
            break
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= 8 * 1024 * 1024, 'auth_only_regular_file')
        raw = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
        value.st_mtime_ns, value.st_ctime_ns)
    require(identity(before) == identity(after) and len(raw) == before.st_size,
        'auth_only_changed_file')
    return raw


def admitted(project, source_root, review_sha256=None):
    require(Path(project) == PROJECT and Path(source_root) == SOURCE,
        'auth_only_project_identity')
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
        and Path(sys.prefix).absolute() == PROJECT / '.venv-plan',
        'auth_only_isolated_interpreter')
    raw = read(REVIEW)
    if review_sha256 is not None:
        require(hashlib.sha256(raw).hexdigest() == review_sha256,
            'auth_only_review_changed')
    review = json.loads(raw)
    require(review.get('schema') == 'radik.auth_only.source_review.v01'
        and review.get('status') == 'ACCEPTED_AUTH_ONLY_NO_EXAM'
        and review.get('reviewer') == REVIEWER
        and type(review.get('author')) is str and bool(review['author'].strip())
        and review.get('author') != REVIEWER
        and review.get('source_root') == str(SOURCE)
        and review.get('project_root') == str(PROJECT)
        and review.get('automatic_refresh_allowed') is False
        and review.get('exam_or_model_execution_allowed') is False
        and review.get('explicit_owner_recovery_allowed') is True,
        'auth_only_independent_scope')
    pins = review.get('pins')
    require(type(pins) is dict and set(pins) == REQUIRED, 'auth_only_source_closure')
    for relative, pin in pins.items():
        require(hashlib.sha256(read(SOURCE / relative)).hexdigest() == pin,
            'auth_only_source_changed')
    for relative in ('config/__init__.py', 'review/__init__.py',
            'review/transport/__init__.py', 'sitecustomize.py', 'usercustomize.py'):
        require(not (SOURCE / relative).exists(), 'auth_only_unadmitted_initializer')
    for name in ('config', 'review', 'review.transport'):
        loaded = sys.modules.get(name)
        if loaded is not None:
            require(tuple(getattr(loaded, '__path__', ()))
                == (str(SOURCE / name.replace('.', '/')),), 'auth_only_namespace_origin')
    for name in ('app', 'app.plan_auth', 'config.application_profile_gate',
            'config.stage08_profile', 'config.stage08_regular', 'config.stage08_refresh', 'review.transport.plan_dependencies',
            'review.transport.direct_plan_gate'):
        loaded = sys.modules.get(name)
        if loaded is not None:
            expected = SOURCE / ('app/__init__.py' if name == 'app'
                else name.replace('.', '/') + '.py')
            require(Path(getattr(loaded, '__file__', '')).absolute() == expected,
                'auth_only_loaded_origin')
    cache = PROJECT / 'review/stage08_full_minimal_stand_passage/v01/refresh_05' / (
        'bytecode_absent_' + str(os.getpid()) + '_' + str(time.monotonic_ns()))
    require(not cache.exists() and not cache.is_symlink(), 'auth_only_absent_bytecode_cache')
    sys.pycache_prefix = str(cache)
    if str(SOURCE) not in sys.path:
        sys.path.insert(0, str(SOURCE))
    from config import stage08_profile
    require(Path(stage08_profile.__file__).absolute() == SOURCE / 'config/stage08_profile.py',
        'auth_only_loaded_origin')
    require(stage08_profile.current(PROJECT) is None, 'auth_only_no_exam_context')
    from app.plan_auth import PlanAuth
    require(Path(sys.modules['app.plan_auth'].__file__).absolute() == SOURCE / 'app/plan_auth.py',
        'auth_only_loaded_origin')
    return PlanAuth


def public_projection(receipt, minimum_validity_seconds):
    require(type(minimum_validity_seconds) is int
        and 120 <= minimum_validity_seconds <= OWNER_MINIMUM_SECONDS,
        'auth_only_validity_bound')
    now = int(time.time())
    status = receipt.get('status')
    operation = receipt.get('operation', 'grant')
    require(type(status) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,95}', status)
        and type(operation) is str and re.fullmatch('[a-z][a-z0-9_]{0,63}', operation),
        'auth_only_curated_status')
    verified = status == 'OWN_PLAN_GRANT_VERIFIED'
    present = True if verified else receipt.get('grant_present')
    scopes = True if verified else receipt.get('required_scopes_present')
    expiry = receipt.get('expires_at')
    require(present is None or type(present) is bool, 'auth_only_presence_type')
    require(scopes is None or type(scopes) is bool, 'auth_only_scope_type')
    require(expiry is None or type(expiry) is int and expiry >= 0,
        'auth_only_expiry_type')
    remaining = None if expiry is None else expiry - now
    covered = bool(verified and scopes and remaining is not None
        and remaining >= minimum_validity_seconds)
    return dict(status=status, operation=operation, grant_present=present,
        required_scopes_present=scopes, expires_at=expiry, observed_at=now,
        remaining_seconds=remaining, minimum_validity_seconds=minimum_validity_seconds,
        current_grant_usable=covered, eligible=covered)


def check_existing(project, source_root, minimum_validity_seconds=OWNER_MINIMUM_SECONDS, *, review_sha256=None,
        regular_admission_ref=None, owner_lock_fd=None):
    PlanAuth = admitted(project, source_root, review_sha256)
    if regular_admission_ref is None:
        require(owner_lock_fd is None, 'auth_only_regular_lock_without_admission')
        auth = PlanAuth(project, allow_refresh=False)
        return public_projection(auth.connection_receipt(), minimum_validity_seconds)
    from config.stage08_regular import auth_preflight
    with auth_preflight(project, regular_admission_ref, lock_fd=owner_lock_fd):
        auth = PlanAuth(project, allow_refresh=False)
        return public_projection(auth.connection_receipt(), minimum_validity_seconds)


def check_for_owner(project, source_root, *, admission_ref, consent, refresh_consent,
        lock_fd, started_ns, minimum_validity_seconds=OWNER_MINIMUM_SECONDS):
    """Explicit one-operation consent may refresh before the exam reservation.

    Status and engineering inspection still use check_existing(False). This
    owner-only path never opens a browser and never creates an exam reservation.
    The child inherits the same finite refresh ledger; failures are not retried.
    """
    PlanAuth = admitted(project, source_root)
    require(json.loads(read(REVIEW)).get('explicit_owner_pre_reservation_refresh_allowed') is True,
        'auth_only_owner_refresh_not_admitted')
    from config.stage08_refresh import RefreshController
    controller = RefreshController.for_owner_preflight(project, admission_ref,
        consent=consent, refresh_consent=refresh_consent, lock_fd=lock_fd, started_ns=started_ns)
    primary=None;result=None
    try:
        auth = PlanAuth(project, allow_refresh=True, refresh_controller=controller)
        result=public_projection(auth.connection_receipt(), minimum_validity_seconds)
        return result
    except BaseException as error:
        primary=error
        raise
    finally:
        try:controller.checkpoint_preflight(failed=primary is not None or result is None or result.get('eligible') is not True,
            raised=primary is not None)
        except BaseException as secondary:
            if primary is None:raise
            # A checkpoint refusal cannot replace the original AUTH failure.
            # Its fixed public classification is supplementary evidence only.
            try:primary.add_note('stage08_refresh_preflight_checkpoint_failed')
            except BaseException:pass


def _progress(code):
    require(code in ('SEPARATE_RADIK_OWNER_AUTHORIZATION_REQUIRED',
        'OWNER_BROWSER_LOGIN_PENDING'), 'auth_only_progress_code')
    print(json.dumps(dict(status=code, operation='authorize')), flush=True)


@contextlib.contextmanager
def owner_recovery_head(args):
    """Hold the ordinary owner lock while binding an optional AUTH-only recovery.

    The unused admission is read and checked, never recreated or reserved. A
    consumed admission, stale pins or changed failure head still refuse entry.
    """
    supplied=args.owner_admission is not None or args.owner_admission_sha256 is not None
    if not supplied:
        yield None
        return
    require((args.recover_auth or args.authorize or args.owner_entry) and type(args.owner_admission) is str
        and type(args.owner_admission_sha256) is str
        and re.fullmatch('[0-9a-f]{64}',args.owner_admission_sha256), 'auth_only_recovery_admission_args')
    from config import stage08_profile as profile
    from config.stage08_refresh import RefreshController
    require(args.owner_admission==profile.ADMISSION,'auth_only_recovery_admission_path')
    raw=read(PROJECT/args.owner_admission)
    require(hashlib.sha256(raw).hexdigest()==args.owner_admission_sha256,
        'auth_only_recovery_admission_changed')
    admission=json.loads(raw)
    admission_ref=dict(path=args.owner_admission,sha256=args.owner_admission_sha256,size_bytes=len(raw))
    lock=os.open(PROJECT/profile.OWNER_LOCK,os.O_RDWR|os.O_NOFOLLOW)
    primary=None
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=RefreshController.recovery_request(PROJECT,admission_ref,
            consent=admission['save_consent'],refresh_consent=admission['refresh_consent'],lock_fd=lock)
        yield state
    except BaseException as error:
        primary=error
        raise
    finally:
        try:os.close(lock)
        except BaseException:
            if primary is None:raise
            try:primary.add_note('auth_only_owner_lock_close_failed')
            except BaseException:pass


@contextlib.contextmanager
def regular_recovery_head(args):
    """Bind explicit login to one unused ordinary admission, never an exam epoch.

    Current grant/account/Host checks remain PlanAuth's responsibility. This
    branch opens no operation, reservation, refresh controller or model scope.
    Existing usable access needs no login or recovery-proof write.
    """
    require(args.regular_entry and args.owner_admission is None
        and args.owner_admission_sha256 is None and type(args.regular_admission) is str
        and type(args.regular_admission_sha256) is str
        and re.fullmatch('[0-9a-f]{64}', args.regular_admission_sha256),
        'auth_only_regular_admission_args')
    from config import stage08_profile as profile
    from config.stage08_regular import validate
    require(re.fullmatch(r'state/stage08_regular_admissions/[0-9a-f]{32}\.json', args.regular_admission),
        'auth_only_regular_admission_path')
    raw = read(PROJECT / args.regular_admission)
    require(hashlib.sha256(raw).hexdigest() == args.regular_admission_sha256,
        'auth_only_regular_admission_changed')
    admission = json.loads(raw)
    admission_ref = dict(path=args.regular_admission,
        sha256=args.regular_admission_sha256, size_bytes=len(raw))
    def raw_reference(ref):
        require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'},
            'auth_only_regular_reference')
        profile._dependency_reference(ref)
        value = read(PROJECT / ref['path'])
        require(len(value) == ref['size_bytes'] and hashlib.sha256(value).hexdigest() == ref['sha256'],
            'auth_only_regular_reference_changed')
        return json.loads(value)
    lock = os.open(PROJECT / profile.OWNER_LOCK, os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(read(PROJECT / args.regular_admission) == raw,
            'auth_only_regular_admission_changed_under_lock')
        binding = validate(admission, admission_ref, read_ref=raw_reference,
            read_bytes=lambda name: read(PROJECT / name), now=int(time.time()))
        selected = profile.load_profile(PROJECT, admission['profile_ref'], verify_sources=True)
        require(admission['auth_only_review_ref'] == selected['manifest']['auth_only_review_ref']
            and admission['auth_only_review_ref']['path'] == str(REVIEW.relative_to(PROJECT)),
            'auth_only_regular_source_binding')
        for name in (binding['reservation'], binding['workspace'], admission['terminal_directory'],
                admission['evidence_directory'], 'state/stage08_save_operations/' + binding['compact_id']):
            path = profile.owned(PROJECT, name)
            require(not path.exists() and not path.is_symlink(), 'auth_only_regular_consumed_admission')
        require(read(PROJECT / 'state/console_model_turns.json')
                == read(PROJECT / admission['baseline_console_ledger_ref']['path'])
            and read(PROJECT / 'workspace/owner_documents/state/dynamic_tasks.json')
                == read(PROJECT / admission['baseline_task_state_ref']['path'])
            and not profile.owned(PROJECT, 'state/normal_session_active.json').exists(),
            'auth_only_regular_current_baseline')
        head = hashlib.sha256(json.dumps(dict(schema='radik.regular_auth_binding.v01',
            admission_ref=admission_ref, profile_ref=admission['profile_ref'],
            command_review_ref=admission['command_review_ref'],
            baseline_console_ledger_ref=admission['baseline_console_ledger_ref'],
            baseline_task_state_ref=admission['baseline_task_state_ref']),
            sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        from config.stage08_regular import auth_preflight
        with auth_preflight(PROJECT, admission_ref, lock_fd=lock):
            yield dict(required=False, binding=head, regular_only=True)
    finally:
        os.close(lock)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Inspect or explicitly restore only the owned plan grant.')
    parser.add_argument('--review-sha256', required=True)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--recover-auth', action='store_true')
    action.add_argument('--authorize', action='store_true')
    action.add_argument('--owner-entry', action='store_true',
        help='Explicit bound owner entry; choose authorization/recovery from the existing private-store status gates.')
    action.add_argument('--regular-entry', action='store_true',
        help='Explicit login/recovery for one unused ordinary admission; never an exam refresh epoch.')
    parser.add_argument('--regular-admission')
    parser.add_argument('--regular-admission-sha256')
    parser.add_argument('--owner-admission')
    parser.add_argument('--owner-admission-sha256')
    parser.add_argument('--preflight-only', action='store_true',
        help='Reach the recovery boundary without browser, AUTH HTTP or private replacement.')
    args = parser.parse_args(argv)
    require(args.regular_entry or args.regular_admission is None
        and args.regular_admission_sha256 is None, 'auth_only_regular_args_without_entry')
    owner_action = args.recover_auth or args.authorize or args.owner_entry or args.regular_entry
    require(not args.preflight_only or owner_action, 'auth_only_preflight_requires_owner_action')
    PlanAuth = admitted(PROJECT, SOURCE, args.review_sha256)
    if owner_action:
        from review.transport.plan_dependencies import verify_installed, site_directory
        verify_installed(PROJECT)
        site = str(site_directory(PROJECT / '.venv-plan'))
        if site not in sys.path:
            sys.path.insert(1, site)
    manager = regular_recovery_head(args) if args.regular_entry else owner_recovery_head(args)
    with manager as recovery_head:
        auth = PlanAuth(PROJECT, allow_refresh=False)
        result = public_projection(auth.connection_receipt(), OWNER_MINIMUM_SECONDS)
        if owner_action:
            registration = auth.pending_registration_status()
            present = registration.get('registration_present')
            require(type(present) is bool and type(result['grant_present']) is bool,
                'auth_only_registration_status_unknown')
            recovery_required = present or result['grant_present']
            if args.owner_entry or args.regular_entry:
                require(recovery_head is not None, 'auth_only_owner_entry_requires_admission')
                args.recover_auth = recovery_required
                args.authorize = not recovery_required
            require(args.recover_auth == recovery_required, 'auth_only_explicit_action_mismatch')
        if owner_action and args.preflight_only:
            print(json.dumps(dict(status='OWNER_AUTHORIZATION_BRANCH_REACHABLE',
                operation='authorize_preflight')), flush=True)
            print(json.dumps(result, sort_keys=True), flush=True)
            return 0
        bound_recovery=(recovery_head is not None and recovery_head['required'])
        proof=(auth.owner_recovery_proof(recovery_head['binding'])
            if bound_recovery and result['eligible'] else None)
        if owner_action and (not result['eligible'] or bound_recovery and proof is None):
            # Only this explicit owner action may open the browser and exchange a grant.
            # It never refreshes implicitly and never continues into an exam.
            auth.authorize_owner(recovery=args.recover_auth, progress=_progress, timeout_seconds=600,
                recovery_binding=recovery_head['binding'] if bound_recovery or args.regular_entry else None)
            result = public_projection(auth.connection_receipt(), OWNER_MINIMUM_SECONDS)
        if bound_recovery and result['eligible']:
            require(auth.owner_recovery_proof(recovery_head['binding']) is not None,
                'auth_only_bound_recovery_not_verified')
        print(json.dumps(result, sort_keys=True), flush=True)
        return 0 if result['eligible'] else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError) as error:
        code = getattr(error, 'code', 'AUTH_ONLY_BOOTSTRAP_REFUSED')
        operation = getattr(error, 'operation', 'source_gate')
        if not (type(code) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,95}', code)):
            code = 'AUTH_ONLY_BOOTSTRAP_REFUSED'
        if not (type(operation) is str and re.fullmatch('[a-z][a-z0-9_]{0,63}', operation)):
            operation = 'source_gate'
        diagnostic=dict(status=code, operation=operation)
        secondary=getattr(error,'auth_callback_cleanup',None)
        if (type(secondary) is dict and set(secondary)=={'phase','error_class','closure_state'}
                and secondary['phase']=='CALLBACK_SERVER_CLOSE' and secondary['closure_state']=='UNKNOWN'
                and type(secondary['error_class']) is str and secondary['error_class'].isidentifier()
                and len(secondary['error_class'])<=80):
            diagnostic['secondary_cleanup']=secondary
        print(json.dumps(diagnostic), flush=True)
        raise SystemExit(2) from None
