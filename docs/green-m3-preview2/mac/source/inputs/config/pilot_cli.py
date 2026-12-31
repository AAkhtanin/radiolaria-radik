"""Relocatable pre-import entry for the source-reviewed Mac informational pilot.

The artifact/checksum establishes the initial bootstrap trust. Committed setup
pins the build thereafter. Every application import is from exact held source;
ordinary mutable state never becomes code or a restored live controller.
"""
import time
ENTRY_OBSERVED_NS=time.monotonic_ns()
import argparse
from datetime import datetime
import hashlib
import importlib.abc
import importlib.util
from importlib.machinery import ModuleSpec
import json
import os
from pathlib import Path
import stat
import sys
import uuid

REVIEWER='/root/green_revision_reviewer'
ROOT=Path(__file__).absolute().parent.parent


def require(value,code):
    if not value:raise ValueError(code)


def raw(name):
    require(type(name) is str and name and not name.startswith('/') and '\\' not in name
        and all(part not in ('','.','..') for part in name.split('/')),'pilot_bootstrap_owned_name')
    path=ROOT
    require(ROOT.resolve(strict=True)==ROOT,'pilot_bootstrap_root')
    for part in name.split('/'):
        path/=part;require(not path.is_symlink(),'pilot_bootstrap_symlink')
    before=path.lstat();fd=os.open(path,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno());body=stream.read(128*1024*1024+1);after=os.fstat(stream.fileno())
    stamp=lambda row:(row.st_dev,row.st_ino,row.st_size,row.st_mode,row.st_nlink,row.st_mtime_ns,row.st_ctime_ns)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==os.getuid()
        and stamp(before)==stamp(opened)==stamp(after)==stamp(path.lstat())
        and len(body)==before.st_size<=128*1024*1024,'pilot_bootstrap_regular_bound')
    return body


def admit_sources():
    require(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,'pilot_bootstrap_python_flags')
    require(not any(name.split('.')[0] in ('app','config','review','hedgehog','demo') for name in sys.modules),
        'pilot_bootstrap_requires_fresh_process')
    manifest_raw,review_raw=raw('BUILD.json'),raw('REVIEW.json')
    manifest,review=json.loads(manifest_raw),json.loads(review_raw)
    sha=lambda value:hashlib.sha256(value).hexdigest()
    manifest_ref=dict(path='BUILD.json',sha256=sha(manifest_raw),size_bytes=len(manifest_raw))
    review_ref=dict(path='REVIEW.json',sha256=sha(review_raw),size_bytes=len(review_raw))
    require(review.get('reviewer')==REVIEWER and review.get('author')=='/root'
        and review.get('status')=='ACCEPTED_EXACT_PILOT_SOURCE_IMPORT_IO'
        and review.get('manifest_ref')==manifest_ref and review.get('model_or_effect_execution_allowed') is False,
        'pilot_bootstrap_independent_review')
    require(type(manifest.get('pins')) is dict and 1<=len(manifest['pins'])<=4096
        and manifest['pins'].get('config/pilot_cli.py')==sha(raw('config/pilot_cli.py')),
        'pilot_bootstrap_entry_changed')
    held={}
    for name,pin in manifest['pins'].items():
        body=raw(name);require(sha(body)==pin,'pilot_bootstrap_source_changed')
        if name.endswith('.py'):held[name]=body
    # No pyc read may precede the source importer or runtime observation.
    sys.pycache_prefix=str(ROOT/'ABSENT_PYC_PREFIX')
    require(not Path(sys.pycache_prefix).exists(),'pilot_bootstrap_bytecode_prefix_exists')
    class Loader(importlib.abc.Loader):
        def __init__(self,name):self.name=name
        def create_module(self,spec):return None
        def exec_module(self,module):
            module.__file__=str(ROOT/self.name)
            exec(compile(held[self.name],module.__file__,'exec',dont_inherit=True),module.__dict__)
    class Finder(importlib.abc.MetaPathFinder):
        def find_spec(self,fullname,path=None,target=None):
            if fullname.split('.')[0] not in ('app','config','review'):return None
            logical=fullname.replace('.','/')
            names=[name for name in (logical+'.py',logical+'/__init__.py') if name in held]
            if not names and any(name.startswith(logical+'/') for name in held):
                spec=ModuleSpec(fullname,loader=None,is_package=True)
                spec.submodule_search_locations=[str(ROOT/logical)];return spec
            require(len(names)==1,'pilot_bootstrap_import_not_admitted')
            name=names[0]
            return importlib.util.spec_from_file_location(fullname,ROOT/name,loader=Loader(name),
                submodule_search_locations=[str((ROOT/name).parent)] if name.endswith('/__init__.py') else None)
    sys.meta_path.insert(0,Finder())
    from config import pilot_genesis as g
    return g.admit_build(ROOT,manifest_ref,review_ref,reviewer=REVIEWER)


def failure_record(error):
    import re
    import traceback
    code=getattr(error,'code',None)
    if type(code) is not str:code=error.args[0] if type(error) is ValueError and error.args else 'pilot_start_failed'
    if type(code) is not str or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}',code):code='pilot_start_failed'
    frames=[]
    for frame,line in traceback.walk_tb(error.__traceback__):
        path=Path(frame.f_code.co_filename)
        name=str(path.relative_to(ROOT)) if path.is_absolute() and path.is_relative_to(ROOT) else path.name
        frames.append(dict(file=name,line=line,function=frame.f_code.co_name))
        if len(frames)>=24:break
    value=dict(status='FAILED_NO_AUTOMATIC_RETRY',phase='BOOTSTRAP_OR_ACTION',
        error_class=type(error).__name__,code=code,errno=getattr(error,'errno',None),stack=frames)
    try:
        folder=ROOT/'bootstrap_failures'
        try:folder.mkdir(mode=0o700)
        except FileExistsError:pass
        info=folder.lstat()
        require(stat.S_ISDIR(info.st_mode) and not folder.is_symlink() and info.st_uid==os.getuid(),
            'pilot_bootstrap_failure_directory')
        parent=os.open(folder,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            name=str(uuid.uuid4())+'.json'
            fd=os.open(name,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600,dir_fd=parent)
            with os.fdopen(fd,'wb') as stream:
                stream.write(json.dumps(value,sort_keys=True,separators=(',',':')).encode())
                stream.flush();os.fsync(stream.fileno())
            os.fsync(parent)
            value['diagnostic_path']=str(folder/name)
        finally:os.close(parent)
    except BaseException as reporting:value['diagnostic_persistence_error_class']=type(reporting).__name__
    return value


def expiry(value):
    require(type(value) is str and value.endswith('Z'),'pilot_owner_policy_UTC_expiry_required')
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    return int(parsed.timestamp())


def enter_environment(build):
    from config.pilot_dependencies import verify_environment,ENVIRONMENT
    value=verify_environment(build)
    site=ROOT/(ENVIRONMENT+'/lib/python3.14/site-packages')
    require(str(site) not in sys.path,'pilot_environment_site_already_selected')
    sys.path.insert(0,str(site))
    return value


def setup(args,build, *, browser_approval=None):
    from config import pilot_genesis as g,pilot_layout,pilot_installation as installation
    from config import pilot_dependencies as dependency
    if (ROOT/dependency.ENVIRONMENT).exists():dependency.verify_environment(build)
    else:dependency.install_environment(build,output='install_logs/'+str(uuid.uuid4())+'.raw')
    # Existing warm history needs the same admitted wheel environment as RUN.
    if browser_approval is None:
        enter_environment(build)
    project=Path(args.data_root).expanduser().absolute()
    if not project.exists():project.mkdir(mode=0o700)
    if (project/g.GENESIS).exists():
        require(browser_approval is None,'pilot_browser_workspace_already_exists')
        _raw,material=pilot_layout._basis(project)
        state=installation.current(project,material)
        if state['build']['build_id']!=build.identity:
            print('Approve the independently reviewed implementation update. User data and cumulative accounting remain.',flush=True)
            print('Build: '+build.identity,flush=True)
            approval=input('Type APPROVE BUILD followed by the exact build hash: ')
            installation.approve_change(project,build,approval=approval)
        with installation.administrative_lock(project) as descriptor:
            with pilot_layout.entered(build,project,administrative_lock_fd=descriptor):
                from app.pilot_state import read_state
                state=read_state(project)
        return dict(status='EXISTING_INSTALLATION_PRESERVED',state=state)
    personal = browser_approval == g.PERSONAL_APPROVAL and args.max_attempts is None
    require(personal or args.expires_at is not None,'pilot_first_setup_expiry_required')
    until=None if personal else expiry(args.expires_at)
    print('First setup for build '+build.identity,flush=True)
    if personal:
        print('Personal Home. No local session quota or timer. Work requires separate permission.', flush=True)
    else:
        print('Cumulative model attempts: '+str(args.max_attempts)+'; per session:'+str(args.max_attempts if args.exhibition else 9)+'; profiles:compare/explain/verify; E0/SAVE0/no retries.',flush=True)
        print('Policy expires at UTC epoch '+str(until)+'. INSTALL does not start a model task or browser authorization.',flush=True)
    approved=(input('Type APPROVE '+str(args.max_attempts)+': ')
              if browser_approval is None else browser_approval)
    installed=g.initialize(project,build,max_cumulative_attempts=args.max_attempts,expires_at=until,approval=approved,exhibition=args.exhibition)
    installation.initialize_archive(project,build)
    for name in ('museum_a.txt','museum_b.txt'):
        source='examples/'+name;body=raw(source)
        require(build_fingerprint(build,source)==hashlib.sha256(body).hexdigest(),'pilot_example_source_changed')
        target='workspace/local_preview_materials/'+name
        if not (project/target).exists():g.exclusive(project,target,body)
    return dict(status='NEW_PILOT_INSTALLATION',installation_id=installed['installation_id'],
        data_root=str(project),AUTH_model_calls=0)


def build_fingerprint(build,name):
    return json.loads(build.manifest_bytes)['pins'].get(name)


def main():
    parser=argparse.ArgumentParser(description='Source-reviewed Mac informational Radik pilot.')
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--install',action='store_true');action.add_argument('--run',action='store_true')
    action.add_argument('--station-history-readback',action='store_true')
    action.add_argument('--status',action='store_true');action.add_argument('--collect',action='store_true')
    action.add_argument('--change-policy',action='store_true');action.add_argument('--child-launch')
    action.add_argument('--reconcile-preflight',action='store_true');action.add_argument('--reconcile-memory',action='store_true')
    action.add_argument('--inspect-stopped-shift',action='store_true')
    action.add_argument('--close-stopped-shift',metavar='OPERATION_ID')
    action.add_argument('--recorded',type=Path,metavar='ARCHIVE')
    action.add_argument('--browser',nargs='?',const=True,type=Path,metavar='OPTIONAL_RECORDING')
    parser.add_argument('--browser-recording',action='append',type=Path,default=[])
    parser.add_argument('--growth-recording',type=Path)
    parser.add_argument('--growth-recording-sha256')
    action.add_argument('--prepare-browser',action='store_true')
    parser.add_argument('--no-browser-open',action='store_true')
    parser.add_argument('--data-root')
    parser.add_argument('--cockpit',action='store_true')
    parser.add_argument('--plain',action='store_true')
    parser.add_argument('--recover-auth',action='store_true')
    parser.add_argument('--reconciliation-plan');parser.add_argument('--plan-sha256')
    parser.add_argument('--reconciliation-review');parser.add_argument('--plan-review-sha256')
    parser.add_argument('--exhibition',action='store_true')
    parser.add_argument('--portable-pizzeria',action='store_true')
    parser.add_argument('--max-attempts',type=int)
    parser.add_argument('--expires-at')
    selection=parser.add_mutually_exclusive_group()
    selection.add_argument('--operation-id');selection.add_argument('--start-failure-id')
    args=parser.parse_args()
    if args.max_attempts is None:
        args.max_attempts=99 if args.exhibition else 18
    if args.exhibition and not (args.install or args.browser is not None):
        parser.error('--exhibition requires --install or --browser')
    if args.recorded is None and not args.prepare_browser and args.data_root is None:
        parser.error('--data-root is required for installation and live operations')
    if args.browser_recording and args.browser is None:
        parser.error('--browser-recording requires --browser')
    if bool(args.growth_recording)!=bool(args.growth_recording_sha256) or (
            args.growth_recording and args.browser is None):
        parser.error('--growth-recording and --growth-recording-sha256 require --browser')
    if args.no_browser_open and args.browser is None:
        parser.error('--no-browser-open requires --browser')
    if args.cockpit and not args.run:
        parser.error('--cockpit requires --run')
    if args.plain and args.recorded is None:
        parser.error('--plain applies to --recorded')
    if args.recorded is not None:
        try:
            admit_sources()
            from app.pilot_cockpit_recording import open_recording
            return open_recording(args.recorded, plain=args.plain)
        except Exception as error:
            print('Recording unavailable ('+type(error).__name__+
                  '). Verify the recording and the local BUILD.',file=sys.stderr,flush=True)
            return 2
    if args.station_history_readback:
        data_root = Path(args.data_root).absolute().resolve(strict=True)
        roots = (ROOT.resolve(strict=True),Path(sys.base_prefix).resolve(strict=True),data_root)
        special = {Path('/dev/null'), Path('/System/Library/CoreServices/SystemVersion.plist')}
        forbidden = {'.private','.codex','.ssh','.aws','.env','registration.json','connection.json','host.json'}
        def data_only(event, args):
            if event.startswith(('socket.','subprocess.','sqlite3.','os.exec','os.spawn')) or event in (
                    'os.system','os.fork','os.forkpty','os.posix_spawn','os.remove','os.rmdir','os.mkdir',
                    'os.rename','os.chmod','os.chown','os.truncate','os.link','os.symlink','os.kill','os.chdir'):
                raise PermissionError('station_history_worker_read_only')
            if event=='open':
                filename, _mode, flags = args
                if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                    raise PermissionError('station_history_worker_read_only')
                if isinstance(filename,(str,bytes)):
                    path = Path(os.fsdecode(filename))
                    if path.is_absolute():
                        resolved = path.resolve(strict=False)
                        if resolved not in special and not any(resolved.is_relative_to(root) for root in roots):
                            raise PermissionError('station_history_worker_read_scope')
                        if resolved.is_relative_to(data_root):
                            relative = resolved.relative_to(data_root)
                            if relative.parts and relative.parts[0] not in (
                                    'state','workspace','review','pilot_setup_intent.json'):
                                raise PermissionError('station_history_worker_read_scope')
                            if any(part in forbidden or part=='private' for part in relative.parts):
                                raise PermissionError('station_history_worker_read_scope')
                    # Directory-relative reads inherit an already opened root. Each
                    # next component stays below it and is independently no-follow.
                    elif (len(path.parts) != 1 or path.name in forbidden | {'..','private'}
                            or not flags & os.O_NOFOLLOW):
                        raise PermissionError('station_history_worker_read_scope')
        sys.addaudithook(data_only)
    build=admit_sources()
    if args.prepare_browser:
        from config import pilot_dependencies as dependency
        if (ROOT/dependency.ENVIRONMENT).exists():
            dependency.verify_environment(build)
        else:
            dependency.install_environment(build,output='install_logs/'+str(uuid.uuid4())+'.raw')
        return 0
    if args.install:
        print(json.dumps(setup(args,build),sort_keys=True),flush=True);return 0
    from config import pilot_genesis as g,pilot_layout,pilot_installation as installation
    project=Path(args.data_root).expanduser().absolute()
    enter_environment(build)
    if args.station_history_readback:
        from app.station_history_dispatch import serve
        serve(build,project,sys.stdin.buffer,sys.stdout.buffer)
        return 0
    if args.inspect_stopped_shift or args.close_stopped_shift:
        from config import pilot_stopped_shift
        def consent(words):
            print('Record the stopped operation as FAILED_OR_UNKNOWN and retain its charged attempts. Enter '+words,flush=True)
            return input()
        result=pilot_stopped_shift.operate(project,build,args.close_stopped_shift,
                    approve=consent if args.close_stopped_shift else None)
        print(json.dumps(result,sort_keys=True),flush=True)
        return 0
    if args.browser is not None:
        # The immutable Preview launcher supplies pilot defaults. A new Personal
        # Home has a separate explicit setup receipt. Existing policy is read from disk.
        personal = args.portable_pizzeria and not args.exhibition and g.personal_home(build)
        if personal:
            args.max_attempts = args.expires_at = None
        require(personal or args.expires_at is not None,'pilot_browser_owner_policy_expiry_required')
        from app.pilot_airfare_example import SOURCES
        from app.pilot_browser import run_browser
        from config.pilot_parent import run
        names = ('index.html','cockpit.css','cockpit.js','station_plant.js','station_capture.js','station_desk.js','station_overview.js','station_recording.json')
        if args.exhibition:
            names += ('exhibition_view.js',)
        files = (*('support/browser/'+name for name in names),*SOURCES)
        material = {name:raw(name) for name in files}
        require(all(build_fingerprint(build,name)==g.digest(body) for name,body in material.items()),
                'pilot_browser_asset_pin')
        assets = {name:material['support/browser/'+name] for name in names}
        if args.exhibition:
            assets['station_capture.js'] = assets['exhibition_view.js']
        recordings = ([args.browser] if args.browser is not True else []) + args.browser_recording
        require(len(recordings)<=2,'pilot_browser_recording_limit')
        growth_records=()
        if args.growth_recording:
            from app.pilot_growth_evidence import open_recording
            growth_records=open_recording(args.growth_recording,args.growth_recording_sha256)
        pizzeria=None
        if args.portable_pizzeria:
            from config.portable_pizzeria import Pizzeria
            pizzeria=Pizzeria(build,project)
        return run_browser(project, recordings, assets,
            {name:material[name] for name in SOURCES}, None if personal else expiry(args.expires_at), args.max_attempts,
            lambda approval:setup(args,build,browser_approval=approval),
            lambda bridge:run(build,project,recover_auth=not getattr(bridge,'home_owned',False),browser=bridge),
            open_browser=not args.no_browser_open,growth_recordings=growth_records,exhibition=args.exhibition,build_id=build.identity,approved_build=build,
            pizzeria=pizzeria)
    if args.reconcile_preflight or args.reconcile_memory:
        from config import pilot_reconciliation as reconciliation
        plan_raw,plan,admission=reconciliation.load_plan(args.reconciliation_plan,args.plan_sha256,
            args.reconciliation_review,args.plan_review_sha256,build)
        require(args.operation_id in (None,plan['operation_id']),'reconciliation_operation_parameter')
        with reconciliation.existing_lock(project)as descriptor:
            with pilot_layout.entered(build,project,administrative_lock_fd=descriptor):
                checked=reconciliation.inspect_material(project,plan,plan_raw,build,descriptor,admission)
                if args.reconcile_preflight:
                    value=dict(status='RECONCILIATION_PREFLIGHT_VERIFIED',state=checked['state'],
                        confirmation=reconciliation.confirmation(plan,plan_raw),owner_writes=0,
                        native_observations=checked['native_observations'])
                else:
                    print(json.dumps(dict(status='EXPLICIT_ADMINISTRATIVE_DECISION_REQUIRED',installation_id=plan['installation_id'],operation_id=plan['operation_id'],
                        task_id=plan['task_id'],ledger_preserved=True,old_failure_preserved=True,new_model_calls=0)),flush=True)
                    print('Retain the already written result with late failure; preserve the failed grant/receipt and ledger. No model or SAVE will run.',flush=True)
                    print('Type '+reconciliation.confirmation(plan,plan_raw)+':',flush=True)
                    approval=input()
                    value=reconciliation.apply(project,plan,plan_raw,build,descriptor,approval,admission)
        print(json.dumps(value,sort_keys=True),flush=True);return 0
    if args.change_policy:
        require(args.expires_at is not None,'pilot_policy_change_expiry_required')
        until=expiry(args.expires_at)
        print('Cumulative bound '+str(args.max_attempts)+'; UTC expiry '+str(until)+'; no accounting reset.',flush=True)
        material=json.loads(g.read(project,g.GENESIS))
        selected=installation.current(project,material)
        prior=g.checked_json(project,selected['policy_ref'])
        spent=len(json.loads(g.read(project,g.LEDGER))['attempts'])
        require(not g.personal_policy(prior),'personal_use_home_owner_controls')
        reduced=args.max_attempts<prior['max_cumulative_attempts']
        approval=input('Type '+installation.policy_approval(args.max_attempts,until,reduced=reduced,counted=spent)+': ')
        value=installation.approve_change(project,build,approval=approval,maximum=args.max_attempts,expires_at=until)
        print(json.dumps(dict(status='EXPLICIT_POLICY_DECISION_RECORDED',policy_ref=value['policy_ref'])),flush=True)
        return 0
    if args.status or args.collect:
        with installation.administrative_lock(project) as descriptor:
            with pilot_layout.entered(build,project,administrative_lock_fd=descriptor):
                if args.status:
                    from app.pilot_state import read_state
                    value=read_state(project)
                else:
                    from config.pilot_diagnostics import collect
                    value=collect(project,operation_id=args.operation_id,start_failure_id=args.start_failure_id)
        print(json.dumps(value,sort_keys=True),flush=True);return 0
    if args.child_launch:
        launch_ref=json.loads(args.child_launch)
        launch=g.checked_json(project,launch_ref)
        descriptor=launch['owner_lock_fd']
        with pilot_layout.entered(build,project):
            from app import pilot_sessions
            from config import pilot_profile
            with pilot_sessions.child_session(project,launch['operation_ref'],lock_fd=descriptor):
                entry_owns_close=False
                try:
                    with pilot_profile.entered(project,launch_ref=launch_ref) as context:
                        from app.pilot_entry import run
                        entry_owns_close=True
                        return run(context, cockpit=launch.get("input_protocol") == "COCKPIT_V01")
                except BaseException as primary:
                    if not entry_owns_close:
                        # Profile entry/import failed under the live child claim.
                        # The entry's close-finally has never been called.
                        detail=dict(phase='PROFILE_OR_ENTRY_IMPORT',error_class=type(primary).__name__,
                            operation_ref=launch['operation_ref'],automatic_retry=False)
                        try:
                            from app.normal_session import close_operation
                            detail['normal_close_ref']=close_operation(project,owner_lock_fd=descriptor,
                                operation_ref=launch['operation_ref'],failed=True)
                        except BaseException as closing:detail['secondary_close_error_class']=type(closing).__name__
                        try:g.exclusive(project,'review/pilot_child_failures/'+str(uuid.uuid4())+'.json',g.canonical(detail))
                        except BaseException:pass
                    raise
    require(args.run,'pilot_action_required')
    from config.pilot_parent import run
    return run(build,project,recover_auth=args.recover_auth,started_ns=ENTRY_OBSERVED_NS,
        cockpit=args.cockpit and sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM") != "dumb")


if __name__=='__main__':
    try:
        if os.environ.get('RADIK_PORTABLE_ACCEPTANCE_DENY') and (
                '--portable-pizzeria' in sys.argv or '--prepare-browser' in sys.argv):
            name='support/pizzeria/acceptance_boundary.py'
            manifest=raw('BUILD.json')
            review=json.loads(raw('REVIEW.json'))
            sha=lambda blob:hashlib.sha256(blob).hexdigest()
            require(review.get('reviewer')==REVIEWER and review.get('author')=='/root'
                    and review.get('status')=='ACCEPTED_EXACT_PILOT_SOURCE_IMPORT_IO'
                    and review.get('model_or_effect_execution_allowed') is False
                    and review.get('manifest_ref')==dict(path='BUILD.json',sha256=sha(manifest),size_bytes=len(manifest)),
                    'portable_acceptance_review_binding')
            pins=json.loads(manifest)['pins']
            body=raw(name)
            require(sha(body)==pins[name] and sha(raw('config/pilot_cli.py'))==pins['config/pilot_cli.py'],
                    'portable_acceptance_source_pin')
            scope={'__file__':str(ROOT/name),'__name__':'portable_acceptance_boundary'}
            exec(compile(body,str(ROOT/name),'exec'),scope)
            scope['install']()
        raise SystemExit(main())
    except Exception as error:
        if '--station-history-readback' in sys.argv:
            # An incomplete private frame is a failed readback, never a PASS.
            raise SystemExit(2)
        if '--reconcile-preflight' in sys.argv or '--inspect-stopped-shift' in sys.argv:
            # Read-only operator preflight has no diagnostic-file side effect.
            code=error.args[0]if type(error)is ValueError and error.args else 'reconciliation_preflight_refused'
            print(json.dumps(dict(status='RECONCILIATION_PREFLIGHT_REFUSED',error_class=type(error).__name__,code=code)),flush=True)
        else:print(json.dumps(failure_record(error),sort_keys=True),flush=True)
        raise SystemExit(2)
