"""Read the exact final owner admission without consuming or supervising it.

This separately admitted engineering helper is outside the owner source closure.
It uses the real parent load/argv builders, a labelled future receipt placeholder,
and a fresh isolated report directory. It never imports an application module.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import time
import types

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage'
REVIEWER='/root/stage07_recovery_reviewer'


def require(value,code):
    if not value:raise ValueError(code)


def exact(ref):
    path=Path(ref['path']);path=path if path.is_absolute() else ROOT/path
    require(path.resolve(strict=True)==path and not path.is_symlink(),'command_check_path')
    raw=path.read_bytes()
    require(len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'command_check_bytes')
    return path,raw


def main():
    started=time.monotonic_ns()
    parser=argparse.ArgumentParser();parser.add_argument('--grant',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();grant_path=ROOT/args.grant;raw=grant_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==args.sha256,'command_check_grant_hash')
    grant=json.loads(raw)
    require(grant['reviewer']==REVIEWER and grant['author']!=REVIEWER
        and grant['status']=='SOURCE_ACCEPTED_FOR_FINAL_STAGE08_COMMAND_READBACK'
        and grant['AUTH_model_Work_E_SAVE_owner_actual_allowed'] is False,'command_check_independent_grant')
    reads={str(grant_path)}
    for ref in grant['read_refs']:
        path,_=exact(ref);reads.add(str(path))
    helper=Path(__file__).resolve()
    require(any(Path(ref['path']).resolve()==helper for ref in grant['read_refs']),'command_check_helper_pin')
    terminal_path,terminal_raw=exact(grant['terminal_ref'])
    admission_path,admission_raw=exact(grant['admission_ref']);admission=json.loads(admission_raw)
    output=ROOT/grant['evidence_directory']
    require(output.parent==BASE/'isolated' and output.name.startswith('COMMAND_') and not output.exists(),
        'command_check_fresh_output')
    def audit(event,args):
        if event=='open':
            path,mode,flags=args
            if type(path) is int:
                if path in (0,1,2):return
                require(sys.platform=='darwin' and stat.S_ISREG(os.fstat(path).st_mode),'command_check_fd')
                path=fcntl.fcntl(path,50,b'\0'*1024).split(b'\0',1)[0]
            name=Path(os.fsdecode(path)).absolute()
            owned=name.resolve().is_relative_to(output)
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            require(owned or not writing and str(name) in reads,'command_check_read_scope')
        elif event=='os.mkdir':
            require(Path(args[0]).resolve().is_relative_to(output),'command_check_write_scope')
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.exec','os.posix_spawn'):
            raise ValueError('command_check_external_execution_refused')
        elif event in ('os.remove','os.rmdir','os.rename','os.link','os.symlink','os.chmod','os.utime','os.truncate'):
            raise ValueError('command_check_mutation_refused')
    sys.addaudithook(audit)
    sys.pycache_prefix=str(output/'bytecode_absent')
    module=types.ModuleType('stage08_checked_final_parent');module.__file__=str(terminal_path)
    exec(compile(terminal_raw,str(terminal_path),'exec'),module.__dict__)
    loaded,timing=module.load(grant['admission_ref'],admission['save_consent'])
    require(loaded==admission,'command_check_final_admission')
    manifest=module.ref(admission['profile_ref'])
    altered=dict(admission,return_review_ref=dict(admission['return_review_ref'],sha256='0'*64))
    try:module.validate_return_admission(altered,manifest)
    except ValueError as error:
        require(error.args==('stage08_terminal_reference_changed',),'command_check_wrong_tail_refusal')
        tail_negative=dict(case='changed_return_review_bytes_refused_before_owner',reason=error.args[0],
            synthetic_admission_copy=True,persisted_admission_changed=False)
    else:raise ValueError('command_check_changed_return_review_accepted')
    require(not (ROOT/module.RESERVATION).exists() and not (ROOT/admission['terminal_directory']).exists(),
        'command_check_owner_already_started')
    scope=json.loads(exact(admission['save_scope_ref'])[1])
    target=ROOT/scope['output_directory']/scope['target']
    require(not target.exists() and not (ROOT/scope['quota_directory']).exists(), 'command_check_effect_already_exists')
    now=time.monotonic_ns();utc=int(time.time())
    child=module.child_command(grant['admission_ref'],admission['save_consent'],lock_fd=42,
        started_ns=now,started_utc=utc,deadline_ns=now+int(admission['limits']['operation_seconds']*1e9),
        run_binding='0'*64)
    future_receipt=dict(path=admission['terminal_directory']+'/receipt.json',sha256='0'*64,size_bytes=0)
    tail=module.return_command(grant['admission_ref'],future_receipt)
    owner=[str(ROOT/'.venv-plan/bin/python'),'-I','-S','-B',str(terminal_path),
        '--admission',grant['admission_ref']['path'],'--sha256',grant['admission_ref']['sha256'],
        '--save-consent',admission['save_consent']]
    require(child[:4]==tail[:4]==owner[:4] and '--console' in child
        and '--stage08-save-consent' in child and '--receipt-sha256' in tail,'command_check_complete_argv')
    require(not any(name=='app' or name.startswith('app.') or name=='hedgehog' or name.startswith('hedgehog.')
        for name in sys.modules),'command_check_no_application_imports')
    output.mkdir(mode=0o700)
    result=dict(schema='radik.stage08.final_owner_command_readback.v01',status='PASS_FINAL_COMMAND_SOURCE_READBACK',
        admission_ref=grant['admission_ref'],profile_ref=admission['profile_ref'],
        command_review_ref=admission['command_review_ref'],return_review_ref=admission['return_review_ref'],
        early_return_review_negative=tail_negative,
        owner_argv=owner,owner_command=shlex.join(owner),child_argv_shape=child,return_argv_shape=tail,
        synthetic_clock_lock_runbinding_and_future_receipt=True,full_child_and_tail_executed=False,
        owner_reservation_created=False,AUTH_model_Work_E_SAVE_calls=0,owner_actual=False,
        elapsed_ns=time.monotonic_ns()-started)
    report=output/'result.json';data=json.dumps(result,indent=2,sort_keys=True).encode()+b'\n'
    with report.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    require(report.read_bytes()==data,'command_check_report_readback')
    print(json.dumps(dict(path=str(report),sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data))))


if __name__=='__main__':main()
