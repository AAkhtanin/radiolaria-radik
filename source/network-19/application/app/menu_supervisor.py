"""One explicit owner action supervises three isolated zero-provider menu owners."""
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import uuid


def save(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if path.read_bytes()!=raw:raise ValueError('menu_supervisor_readback')
    return dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))


def run(build,folder,notify=None):
    """No private account store, HTTP client, model adapter or order connector."""
    from config import pilot_genesis as g
    g.recheck_build(build)
    folder=Path(folder).absolute()
    if folder.exists() or folder.is_relative_to(build.code_root):raise ValueError('menu_fresh_output_outside_kit')
    folder.mkdir(mode=0o700,parents=True)
    run_id=str(uuid.uuid4());started=time.monotonic_ns()
    processes={};threads=[];fds=set();messages=queue.SimpleQueue();events=[];closure=[];primary=None
    def pair():
        ar,bw=os.pipe();br,aw=os.pipe();fds.update((ar,bw,br,aw));return (ar,aw),(br,bw)
    a,b=pair();da,ad=pair();db,bd=pair()
    descriptors={'pizzeria':(*a,*ad),'customer':(*b,*bd),'drs':(*da,*db)}
    def observe(role,process):
        for raw in process.stdout:
            with (folder/(role+'.stdout.jsonl')).open('a') as stream:stream.write(raw)
            try:value=json.loads(raw)
            except ValueError:value=dict(kind='UNEXPECTED_STDOUT',role=role)
            messages.put((role,value))
        messages.put((role,dict(kind='PROCESS_EOF')))
    def emit(label,**value):
        row=dict(sequence=len(events)+1,label=label,monotonic_ns=time.monotonic_ns(),**value)
        events.append(row)
        with (folder/'events.jsonl').open('a') as stream:
            stream.write(json.dumps(row,sort_keys=True)+'\n');stream.flush()
        if notify:notify(row)
    pending=[];done=set()
    def expect(role,kind):
        while True:
            for i,(r,value) in enumerate(pending):
                if (r,value.get('kind'))==(role,kind):return pending.pop(i)[1]
            r,value=messages.get();emit('owner_event',role=r,event=value)
            if value.get('kind')=='DONE':done.add(r)
            if value.get('kind')=='PROCESS_EOF' and r in done:continue
            if value.get('kind') in ('PROCESS_EOF','UNEXPECTED_STDOUT'):
                raise ValueError('menu_child_ended_before_'+kind.lower())
            if (r,value.get('kind'))==(role,kind):return value
            pending.append((r,value))
    try:
        for role,owned_fds in descriptors.items():
            own=folder/role;own.mkdir(mode=0o700)
            command=[str(build.code_root/'.venv-pilot/bin/python'),'-I','-S','-B',str(build.code_root/'config/menu_cli.py'),
                '--role',role,'--folder',str(own),'--fds',','.join(map(str,owned_fds))]
            stderr=(folder/(role+'.stderr.jsonl')).open('w')
            try:
                child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,
                    text=True,pass_fds=owned_fds,start_new_session=True,cwd=build.code_root)
            finally:stderr.close()
            processes[role]=child
            t=threading.Thread(target=observe,args=(role,child));t.start();threads.append(t)
            emit('process_started',role=role,pid=child.pid,pgid=os.getpgid(child.pid),store=str(own))
        for fd in tuple(fds):os.close(fd);fds.remove(fd)
        anchors={}
        for role,child in processes.items():
            hello=expect(role,'PUBLIC_KEYS')
            if hello.get('role')!=role or hello.get('process_id')!=child.pid:raise ValueError('menu_public_bootstrap_process')
            anchors[role]=hello['public_keys']
        boot=dict(public_keys=anchors,run_id=run_id,
            forbidden_peer_private_path=str(folder/'pizzeria/private/costs.json'))
        def enter(role):
            processes[role].stdin.write(json.dumps(boot)+'\n');processes[role].stdin.flush()
        enter('drs');expect('drs','READY')
        enter('pizzeria');expect('pizzeria','READY')
        enter('customer');expect('customer','DONE');expect('pizzeria','DONE');expect('drs','DONE')
    except BaseException as error:
        primary=dict(error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError and error.args else None)
        save(folder/'first_failure.json',primary)
    finally:
        for fd in tuple(fds):os.close(fd)
        for child in processes.values():
            try:child.stdin.close()
            except (OSError,BrokenPipeError):pass
        for role,child in processes.items():
            code=child.wait()
            try:os.killpg(child.pid,0);closed=False
            except ProcessLookupError:closed=True
            closure.append(dict(role=role,pid=child.pid,exit_code=code,reaped=True,group_closed=closed))
        for t in threads:t.join()
        save(folder/'closure.json',dict(processes=closure,all_reaped=len(closure)==3 and all(x['reaped'] and x['group_closed'] for x in closure)))
    result=dict(schema='green.menu_exchange_result.v01',run_id=run_id,build_id=build.identity,
        status='FAILED_NO_RETRY' if primary or any(x['exit_code'] for x in closure) else 'PASS_MENU_EXCHANGE',
        primary=primary,processes=closure,elapsed_ns=time.monotonic_ns()-started,
        provider_calls=0,auth_calls=0,model_calls=0,orders_submitted=0,payments=0,
        delivery='INHERITED_LOCAL_PIPES_GATE5',discovery='INDEPENDENT_LOCAL_DRS_PROCESS',
        public_base='8622a8b0cd17d65a7615db559a37fa9a557577e1')
    if result['status']=='PASS_MENU_EXCHANGE':
        customer=json.loads((folder/'customer/result.json').read_bytes())
        result['drafts']=customer['drafts'];result['refused_drafts']=customer['refusal']['accepted_drafts_for_request']
        result['native_work_count']=len(list(folder.glob('*/revision_*/native_work.json')))
        if result['native_work_count']!=4 or len({x['pid'] for x in closure})!=3:
            raise ValueError('menu_actual_process_or_work_count')
    save(folder/'result.json',result);emit('exchange_finished',status=result['status'])
    return result


def browser(build,project):
    from app.pilot_browser import run_browser
    from app.pilot_airfare_example import SOURCES
    from config import pilot_genesis as g
    project=Path(project).absolute()
    if project.is_relative_to(build.code_root):raise ValueError('menu_browser_data_outside_kit')
    project.mkdir(parents=True,exist_ok=True,mode=0o700)
    names=('index.html','cockpit.css','cockpit.js','station_plant.js','station_capture.js','station_desk.js','station_overview.js','station_recording.json')
    assets={name:g.read(build.code_root,'support/browser/'+name) for name in names}
    sheets={name:g.read(build.code_root,name) for name in SOURCES}
    def unavailable(*_):raise ValueError('menu_browser_has_no_model_installation')
    def exchange(notify):
        return run(build,project/('exchange_'+uuid.uuid4().hex),notify)
    return run_browser(project,[],assets,sheets,int(time.time())+86400,6,unavailable,unavailable,
        open_browser=False,build_id=build.identity,approved_build=build,menu_exchange=exchange)
