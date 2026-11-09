"""One independently reviewed isolated check with durable finite accounting."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time

ROOT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = ROOT/'review/stage08_full_minimal_stand_passage/v01'
REVIEWER = '/root/stage07_recovery_reviewer'
OUTPUT_CAP = 64 * 1024 * 1024


def require(value, code):
    if not value:raise ValueError(code)


def raw_ref(reference):
    path=Path(reference['path']);path=path if path.is_absolute() else ROOT/path
    require(path.resolve(strict=True)==path and not path.is_symlink(),'stage08_check_ref_path')
    raw=path.read_bytes()
    require(len(raw)==reference['size_bytes'] and hashlib.sha256(raw).hexdigest()==reference['sha256'],
        'stage08_check_ref_changed')
    return raw


def write(path,value,replace=False):
    raw=json.dumps(value,sort_keys=True,indent=2).encode()+b'\n'
    target=path.with_suffix(path.suffix+'.pending') if replace else path
    with target.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if replace:os.replace(target,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--grant',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();start=time.monotonic_ns()
    path=ROOT/args.grant;raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==args.sha256,'stage08_check_grant_changed')
    grant=json.loads(raw)
    require(grant['reviewer']==REVIEWER and grant['author']!=REVIEWER
        and grant['status']=='ACCEPTED_FOR_ONE_ISOLATED_STAGE08_CHECK'
        and grant['model_AUTH_full_E_production_SAVE_owner_actual_allowed'] is False,
        'stage08_check_independent_grant')
    for reference in grant['source_refs']:raw_ref(reference)
    require(any(Path(ref['path']).resolve()==Path(__file__).resolve() for ref in grant['source_refs']),
        'stage08_check_runner_pin_required')
    limit=grant['max_wall_seconds']
    require(type(limit) in (int,float) and 31<limit<=300,'stage08_check_wall_limit')
    command=grant['argv']
    require(type(command) is list and command[:4]==[str(ROOT/'.venv-plan/bin/python'),'-I','-S','-B']
        and all(type(item) is str for item in command),'stage08_check_interpreter')
    run=BASE/'check_runs'/grant['check_id']
    require(run.parent==BASE/'check_runs' and not run.exists(),'stage08_check_once')
    budget_path=BASE/'engineering_budget.json'
    with (BASE/'engineering_budget.lock').open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget_raw=budget_path.read_bytes();budget=json.loads(budget_raw)
        require(hashlib.sha256(budget_raw).hexdigest()==grant['predecessor_budget_sha256'],
            'stage08_check_budget_predecessor_changed')
        require(not any(e.get('state') in ('RESERVED','UNKNOWN') for e in budget['entries']),
            'stage08_previous_check_not_closed')
        require(budget['charged_seconds']+limit<=budget['ceiling_seconds'],'stage08_check_remaining_budget')
        run.mkdir(parents=True)
        reservation=dict(id=grant['check_id'],kind='CHECK_RESERVATION',state='RESERVED',seconds=limit,
            grant_path=args.grant,grant_sha256=args.sha256,started_ns=start)
        budget['entries'].append(reservation);budget['charged_seconds']+=limit
        budget['remaining_seconds']=budget['ceiling_seconds']-budget['charged_seconds']
        write(budget_path,budget,replace=True)
        # Keep the record allowance inside the admitted total.
        deadline=start+int((limit-0.1)*1e9)
        process=None;failure=None;stop=None;signals=[];output_sizes={};persistence_error=None;tail_complete=True
        selector=selectors.DefaultSelector();outputs={}
        def fail(code):
            nonlocal failure,stop,persistence_error
            if failure is None:
                failure=code;stop=time.monotonic_ns()
                try:write(run/'first_failure.json',dict(code=code,at_monotonic_ns=stop))
                except BaseException as error:persistence_error=type(error).__name__
        def alive():
            if process is None:return False
            process.poll()
            try:os.killpg(process.pid,0);return True
            except ProcessLookupError:return False
        def drain(timeout):
            for key,_ in selector.select(timeout):
                stream=key.fileobj;data=os.read(stream.fileno(),65536)
                if not data:selector.unregister(stream);continue
                output_sizes[stream]+=len(data)
                if output_sizes[stream]<=OUTPUT_CAP:outputs[stream].write(data)
                else:fail('stage08_check_output_bound')
        try:
            process=subprocess.Popen(command,cwd=str(ROOT),stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,
                env=dict(PATH='/usr/bin:/bin',LANG='en_US.UTF-8',PYTHONDONTWRITEBYTECODE='1'))
            for stream,name in ((process.stdout,'stdout.raw'),(process.stderr,'stderr.raw')):
                os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ)
                outputs[stream]=(run/name).open('xb');output_sizes[stream]=0
            while process.poll() is None or selector.get_map():
                if time.monotonic_ns()>=deadline-30_000_000_000:fail('stage08_check_timeout')
                if failure is not None:break
                drain(0.05)
            if process.returncode not in (None,0):fail('stage08_check_child_failed')
            if alive():fail('stage08_check_residual_group')
        except BaseException as error:fail(type(error).__name__)
        finally:
            if failure is not None and process is not None:
                cleanup_end=min(deadline,stop+30_000_000_000)
                try:
                    for name,number,offset in (('SIGTERM',signal.SIGTERM,0),('SIGKILL',signal.SIGKILL,1)):
                        until=min(cleanup_end,stop+int(offset*1e9))
                        while alive() and time.monotonic_ns()<until:
                            drain(min(0.05,max(0,(until-time.monotonic_ns())/1e9)))
                        if alive() and time.monotonic_ns()<cleanup_end:
                            try:os.killpg(process.pid,number);signals.append(name)
                            except ProcessLookupError:pass
                    while alive() and time.monotonic_ns()<cleanup_end:
                        drain(min(0.05,max(0,(cleanup_end-time.monotonic_ns())/1e9)))
                    while selector.get_map() and time.monotonic_ns()<cleanup_end:
                        drain(min(0.05,max(0,(cleanup_end-time.monotonic_ns())/1e9)))
                    tail_complete=not selector.get_map()
                except BaseException as cleanup_error:
                    tail_complete=False
                    persistence_error=persistence_error or type(cleanup_error).__name__
                finally:
                    if alive():
                        try:os.killpg(process.pid,signal.SIGKILL);signals.append('SIGKILL_CLEANUP_FINAL')
                        except ProcessLookupError:pass
                    if process.poll() is None:
                        try:process.wait(timeout=max(0.001,(cleanup_end-time.monotonic_ns())/1e9))
                        except subprocess.TimeoutExpired:pass
            if process is not None:process.poll()
            for stream,output in outputs.items():
                output.flush();os.fsync(output.fileno());output.close();stream.close()
            selector.close()
        group_closed=not alive();reaped=process is None or process.returncode is not None
        elapsed=(time.monotonic_ns()-start)/1e9
        accounting_uncertain=not group_closed or not reaped or elapsed+0.1>limit
        result=dict(schema='radik.stage08.isolated_check_execution.v01',check_id=grant['check_id'],
            argv=command,grant_path=args.grant,grant_sha256=args.sha256,
            exit_code=None if process is None else process.returncode,reaped=reaped,
            process_group_closed=group_closed,signals=signals,failure=failure,
            failure_persistence_error=persistence_error,elapsed_seconds=elapsed,max_wall_seconds=limit,
            owner_actual=False,accounting_uncertain=accounting_uncertain,raw_tail_complete=tail_complete)
        result_ref=write(run/'execution.json',result)
        if accounting_uncertain:
            reservation.update(state='UNKNOWN',result_ref=result_ref,observed_elapsed_seconds=elapsed)
        else:
            reservation.update(kind='MEASURED_CHECK',state='CLOSED',seconds=elapsed+0.1,
                measured_seconds=elapsed,conservative_record_tail_seconds=0.1,result_ref=result_ref)
            budget['charged_seconds']+=elapsed+0.1-limit
        budget['remaining_seconds']=budget['ceiling_seconds']-budget['charged_seconds']
        write(budget_path,budget,replace=True)
        print(json.dumps(dict(result_ref=result_ref,**result,charged_seconds=budget['charged_seconds'],
            remaining_seconds=budget['remaining_seconds'])),flush=True)
        return 0 if result['exit_code']==0 and failure is None and not accounting_uncertain else 1


if __name__=='__main__':raise SystemExit(main())
