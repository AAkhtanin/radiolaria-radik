"""Trusted pre-import pin gate; no candidate imports in status mode."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

PROJECT = Path(__file__).resolve().parents[1]
REAL_PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
INTERPRETER_PREFIX = REAL_PROJECT / '.venv-plan'
# Trusted current-reviewer code binding; historical reviewers remain separate.
STAGE08_INDEPENDENT_REVIEWER = '/root/source52_contract_reviewer'
APP_FILES = ('app/__init__.py', 'app/contracts.py', 'app/intake.py', 'app/budget.py',
             'app/memory.py', 'app/native_authority.py', 'app/native_document.py',
             'app/evidence.py', 'app/codex_transport.py', 'app/controller.py', 'app/runtime.py',
             'app/save_quota.py', 'app/semantic_membrane.py')


def pins_match(review, required):
    pins = review.get('pins', {})
    for name in required:
        path = PROJECT / name
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('preimport_dependency_path_invalid:' + name)
        if path.is_symlink() or not path.is_file() or pins.get(name) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('preimport_pin_mismatch:' + name)


def load_review(name, *, status, scope, required):
    path = PROJECT / 'review' / name
    if path.is_symlink() or not path.is_file():
        raise ValueError('required_independent_review_missing:' + name)
    review = json.loads(path.read_bytes())
    if review.get('status') != status or review.get('scope') != scope or not review.get('reviewer'):
        raise ValueError('required_independent_review_not_accepted:' + name)
    pins_match(review, required)
    pins_match(review, tuple(review.get('pins', {})))
    return review


def status():
    report = PROJECT / 'review/canonical_semantic_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/before_owner_run_fix_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/direct_plan_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/fix_transport_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/after_login_live_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/login_local_deny_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/bootstrap_live_passage/status.json'
    if not report.is_file(): report = PROJECT / 'review/current_passage/status.json'
    value = json.loads(report.read_bytes()) if report.is_file() else {
        'status': 'CANDIDATE_UNDER_IMPLEMENTATION', 'runtime': 'NOT_ADMITTED',
        'primary_gap': 'Own initialize/catalog and effective model boundary are not confirmed.'}
    ledger_path = PROJECT / 'state/model_turns.json'
    ledger = json.loads(ledger_path.read_bytes()) if ledger_path.is_file() else {'attempts': []}
    return dict(value, shared_counted_attempts=len(ledger['attempts']), shared_attempt_ceiling=16)


def preimport_phase(phase, *, save_target=None, interactive=False):
    """Source admission authorizes only its phase, never general runtime access."""
    if phase == 'demo':
        raise ValueError('general_runtime_not_authorized_by_bounded_handoff')
    if phase == 'live_exam':
        raise ValueError('direct_plan_requires_reviewed_owner_start_entry')
    elif phase == 'exam':
        load_review('current_passage/source_review.json', status='ACCEPTED_FOR_RESEARCH',
            scope='APPLICATION_ISOLATED_RESEARCH_ONLY', required=APP_FILES +
                ('review/exam_document.py', 'config/launch.py', 'config/preflight.py'))
    else:
        raise ValueError('execution_phase_not_supported')


def _early_failure(args,error):
    import time
    import re
    code=getattr(error,'code',None)
    if type(code)is not str:code=error.args[0]if error.args and type(error.args[0])is str else'ordinary_bootstrap_failure'
    if not re.fullmatch('[a-z][a-z0-9_]{1,159}',code):code='ordinary_bootstrap_failure'
    failure=dict(phase='AUTH'if type(error).__name__=='PlanAuthError'else'ORDINARY_BOOTSTRAP',
        error_class=type(error).__name__,code=code)
    print('PRIMARY_FAILURE phase='+failure['phase']+' code='+code+' error_class='+failure['error_class'],flush=True)
    started=getattr(args,'owner_operation_started_ns',None)if args is not None else None
    binding=getattr(args,'owner_run_binding',None)if args is not None else None
    if type(started)is int and re.fullmatch('[0-9a-f]{64}',binding or''):
        for sequence,kind in ((1,'PRIMARY_FAILURE'),(2,'FINAL')):
            observed_ns=time.monotonic_ns()
            row=dict(schema='radik.p28.owner_event.v01',child_pid=os.getpid(),run_binding=binding,
                operation_started_ns=started,sequence=sequence,kind=kind,phase='FINALIZATION',
                at_monotonic_ns=observed_ns,elapsed_wall_ns=max(0,observed_ns-started),
                elapsed_process_cpu_ns=time.process_time_ns(),elapsed_main_thread_cpu_ns=time.thread_time_ns(),failure=failure)
            if kind=='FINAL':row['success']=False
            print(json.dumps(row,sort_keys=True,separators=(',',':')),flush=True)
    return 2


def main():
    parser = argparse.ArgumentParser(description='Консоль Radik с проверкой допуска до импорта приложения.')
    parser.add_argument('--console', action='store_true', help='Open the admitted ordinary informational console.')
    parser.add_argument('--stage08-admission')
    parser.add_argument('--stage08-admission-sha256')
    parser.add_argument('--stage08-save-consent')
    parser.add_argument('--stage08-refresh-consent')
    parser.add_argument('--stage08-ack-unknown')
    parser.add_argument('--stage08-ack-consent')
    parser.add_argument('--stage08-ack-receipt')
    parser.add_argument('--stage08-ack-receipt-sha256')
    parser.add_argument('--stage08-ack-receipt-size',type=int)
    parser.add_argument('--stage08-regular', action='store_true')
    parser.add_argument('--owner-scenario',action='store_true')
    parser.add_argument('--owner-operation-started-ns',type=int)
    parser.add_argument('--owner-operation-deadline-ns',type=int)
    parser.add_argument('--owner-operation-started-utc',type=int)
    parser.add_argument('--owner-supervisor-launch')
    parser.add_argument('--owner-run-binding')
    parser.add_argument('--owner-lock-fd',type=int)
    parser.add_argument('--rehearsal-seal-sha256')
    parser.add_argument('--rehearsal-action',choices=('entry','ordinary_console','ordinary_controls','restart_read','grant_stage','grant_review'),default='entry')
    parser.add_argument('--status', action='store_true', help='Показать текущее состояние и модельный счётчик.')
    parser.add_argument('--exam', action='store_true', help='Запустить принятый изолированный исследовательский экзамен без модели.')
    parser.add_argument('--demo', action='store_true', help='Запустить допущенный первый живой срез.')
    parser.add_argument('--live-exam', action='store_true', help='Запустить только допущенный ограниченный live-экзамен.')
    parser.add_argument('--save', metavar='NAME.txt', help='Явно сохранить принятый результат в output/.')
    parser.add_argument('--interactive', action='store_true', help='После сравнения принимать команды обновления и сохранения.')
    parser.add_argument('--preflight', action='store_true', help='Проверить неизменность public reference.')
    args = parser.parse_args()
    global _LAUNCH_ARGS
    _LAUNCH_ARGS=args
    if sum((args.exam,args.demo,args.live_exam,args.preflight,args.console)) > 1:
        parser.error('Choose exactly one execution phase.')
    if args.live_exam and (args.save or args.interactive):
        parser.error('The bounded live exam fixes its scenario and single SAVE target.')
    if (args.save or args.interactive) and not args.demo:
        parser.error('--save and --interactive require --demo')
    if not sys.dont_write_bytecode:
        parser.error('launcher requires Python -B')
    if any(getattr(args, name) is not None for name in
            ('stage08_admission', 'stage08_admission_sha256', 'stage08_save_consent', 'stage08_refresh_consent',
                'stage08_ack_unknown', 'stage08_ack_consent', 'stage08_ack_receipt',
                'stage08_ack_receipt_sha256', 'stage08_ack_receipt_size')):
        if not args.console or args.owner_scenario or args.rehearsal_seal_sha256 is not None:
            parser.error('Stage08 requires its explicit ordinary console operation.')
        return stage08_main(args)
    if args.stage08_regular:
        parser.error('Stage08 regular operation requires its separate exact admission.')
    if args.preflight:
        import preflight
        result = preflight.inspect()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result['reference_bytes_unchanged'] else 2
    if args.console:
        require_profile=PROJECT/'state/application_profile.json'
        if not require_profile.is_file():raise ValueError('ordinary_console_current_profile_activation_required')
        activation=json.loads(require_profile.read_bytes());reference=activation['profile_ref']
        manifest=json.loads((PROJECT/reference['path']).read_bytes())
        if hashlib.sha256((PROJECT/reference['path']).read_bytes()).hexdigest()!=reference['sha256']:
            raise ValueError('ordinary_launch_manifest_changed')
        gate_path=PROJECT/'config/application_profile_gate.py'
        if hashlib.sha256(gate_path.read_bytes()).hexdigest()!=manifest['pins']['config/application_profile_gate.py']:
            raise ValueError('ordinary_launch_gate_changed')
        if (PROJECT/'config/__init__.py').exists():raise ValueError('ordinary_launch_namespace_initializer')
        sys.path.insert(0,str(PROJECT))
        from config.application_profile_gate import select,rehearsal_context,environment_root
        context=rehearsal_context(PROJECT,args.rehearsal_seal_sha256)
        if args.rehearsal_action!='entry'and context is None:raise ValueError('ordinary_rehearsal_action_refused')
        selected=select(PROJECT)
        if selected is None:raise ValueError('ordinary_console_current_profile_activation_required')
        python=environment_root(PROJECT)/'.venv-plan/bin/python'
        forwarded=[]
        if args.owner_scenario:forwarded.append('--owner-scenario')
        for name in ('owner_operation_started_ns','owner_operation_deadline_ns','owner_operation_started_utc',
                'owner_supervisor_launch','owner_run_binding','owner_lock_fd','rehearsal_seal_sha256'):
            value=getattr(args,name)
            if value is not None:forwarded.extend(('--'+name.replace('_','-'),str(value)))
        if context is not None:forwarded.extend(('--rehearsal-action',args.rehearsal_action))
        os.execv(str(python),[str(python),'-I','-S','-B',str(PROJECT/'review/transport/radik_owner_start.py'),'--console',*forwarded])
    if not args.exam and not args.demo and not args.live_exam:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
        return 0
    try:
        preimport_phase('exam' if args.exam else 'live_exam' if args.live_exam else 'demo',
            save_target=args.save, interactive=args.interactive)
        sys.path.insert(0, str(PROJECT / 'source/reference'))
        sys.path.insert(0, str(PROJECT))
        os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
        if args.exam:
            from review.exam_document import main as exam_main
            return exam_main()
        if args.live_exam:
            from app.runtime import bounded_live_exam
            return bounded_live_exam()
        from app.runtime import main as runtime_main
        return runtime_main(save_target=args.save, interactive=args.interactive)
    except (ValueError, OSError, KeyError) as error:
        print(json.dumps({'status': 'FAIL_CLOSED_LAUNCH', 'reason': str(error), 'runtime': 'NOT_ADMITTED'}, ensure_ascii=False))
        return 2


def stage08_main(args, *, stop_after_owner_prepare=False):
    """Pin the full selected source before importing its process-local reader."""
    import stat
    root = REAL_PROJECT
    if type(stop_after_owner_prepare) is not bool:
        raise ValueError('stage08_owner_prepare_probe_flag')
    if stop_after_owner_prepare and not (root.name == 'owned_simulated_project'
            and root.is_relative_to(INTERPRETER_PREFIX.parent/'review/stage08_full_minimal_stand_passage/isolated')):
        raise ValueError('stage08_owner_prepare_probe_isolated_only')
    candidate = root / 'review/stage08_full_minimal_stand_passage/candidate_checkout'
    passage = 'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01'
    def read(relative):
        if type(relative) is not str or relative.startswith('/') or any(
                p in ('', '.', '..') for p in relative.split('/')):
            raise ValueError('stage08_bootstrap_path')
        path = root
        for part in relative.split('/'):
            path /= part
            if path.is_symlink():raise ValueError('stage08_bootstrap_symlink')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 64 * 1024 * 1024:
                raise ValueError('stage08_bootstrap_file_bound')
            raw = stream.read(info.st_size + 1)
        if len(raw) != info.st_size:raise ValueError('stage08_bootstrap_file_changed')
        return raw
    def ref(value):
        raw = read(value['path'])
        if hashlib.sha256(raw).hexdigest() != value['sha256'] or len(raw) != value['size_bytes']:
            raise ValueError('stage08_bootstrap_reference_changed')
        return json.loads(raw)
    regular_path = type(args.stage08_admission) is str and re.fullmatch(
        r'state/stage08_regular_admissions/[0-9a-f]{32}\.json', args.stage08_admission)
    if PROJECT != candidate or (not regular_path if args.stage08_regular
            else args.stage08_admission != passage + '/owner_admission_successor_25.json'):
        raise ValueError('stage08_bootstrap_candidate_identity')
    raw = read(args.stage08_admission)
    if hashlib.sha256(raw).hexdigest() != args.stage08_admission_sha256:
        raise ValueError('stage08_bootstrap_admission_changed')
    admission_ref = dict(path=args.stage08_admission, sha256=args.stage08_admission_sha256, size_bytes=len(raw))
    admission = json.loads(raw)
    manifest = ref(admission['profile_ref'])
    review = ref(manifest['source_review_ref'])
    if review.get('reviewer') != STAGE08_INDEPENDENT_REVIEWER or review.get('author') == review.get('reviewer') \
            or review.get('status') != 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION' \
            or review.get('pins') != manifest.get('pins'):
        raise ValueError('stage08_bootstrap_independent_source_required')
    for name, expected in manifest['pins'].items():
        if hashlib.sha256(read(name)).hexdigest() != expected:
            raise ValueError('stage08_bootstrap_source_changed')
    for name in ('config/__init__.py', 'review/__init__.py', 'review/transport/__init__.py',
            'sitecustomize.py', 'usercustomize.py'):
        if (candidate/name).exists():raise ValueError('stage08_bootstrap_namespace_initializer')
    if Path(sys.prefix).absolute() != INTERPRETER_PREFIX or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError('stage08_bootstrap_interpreter')
    cache = root/admission['evidence_directory']/'bytecode_absent'
    if cache.exists() or cache.is_symlink():raise ValueError('stage08_bootstrap_cache_must_be_absent')
    sys.pycache_prefix = str(cache)
    sys.path.insert(0, str(candidate))
    from config import stage08_profile
    if stop_after_owner_prepare:
        stage08_profile.REAL_PROJECT = root
    context = stage08_profile.prepare(admission_ref, consent=args.stage08_save_consent,
        refresh_consent=getattr(args, 'stage08_refresh_consent', None),
        ack_unknown=getattr(args, 'stage08_ack_unknown', None),
        ack_consent=getattr(args, 'stage08_ack_consent', None),
        ack_receipt_ref=(None if args.stage08_regular else dict(
            path=getattr(args, 'stage08_ack_receipt', None),
            sha256=getattr(args, 'stage08_ack_receipt_sha256', None),
            size_bytes=getattr(args, 'stage08_ack_receipt_size', None))),
        lock_fd=args.owner_lock_fd, started_ns=args.owner_operation_started_ns,
        deadline_ns=args.owner_operation_deadline_ns, started_utc=args.owner_operation_started_utc,
        run_binding=args.owner_run_binding, regular=args.stage08_regular)
    if stop_after_owner_prepare:
        if args.stage08_regular or context.mode != 'OWNER' or context.project != root:
            raise ValueError('stage08_owner_prepare_probe_scope')
        return dict(status='PASS_REAL_OWNER_PREPARE_BEFORE_APPLICATION_IMPORT',
            boundary='AFTER_PREPARE_AND_REQUIRE_ELIGIBLE_BEFORE_SITE_AND_APP',
            project=str(context.project), owner_operation_id=context.owner_admission['owner_operation_id'],
            admission_ref=context.admission_ref, mode=context.mode,
            application_imported=False, AUTH_model_Work_E_SAVE_calls=0,
            synthetic_mirror_authority_only=True)
    site = root / ('.venv-plan/lib/python' + str(sys.version_info.major) + '.' + str(sys.version_info.minor) + '/site-packages')
    sys.path.insert(1, str(site))
    from app.stage08_entry import run
    return run(context)


if __name__ == '__main__':
    try:code=main()
    except (ValueError,OSError,KeyError)as error:code=_early_failure(globals().get('_LAUNCH_ARGS'),error)
    raise SystemExit(code)
