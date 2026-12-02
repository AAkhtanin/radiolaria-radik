"""Green synthetic O/A/C file transport under the owned Green audit fence.

Green adaptation: /root. Fence adapted from the independent 17E observer. No live endpoints, APP
controller substitutions, native stubs or restored owner permission.
"""
import time
HELPER_ENTRY_NS=time.monotonic_ns()
import argparse
import ast
import fcntl
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import runpy
import signal
import ssl
import socket
import stat
import subprocess
import sys
import tarfile
import time
import traceback
import types
import uuid

R=W=None
ROOT=CODE_ROOT=DATA_ROOT=WRONG_ROOT=None
EXTRA_READS=()
ALLOW_SYNTHETIC_POSTS=False
POST_CAP=3
SELF=Path(__file__).absolute()
MEMORY_DIRECTORY='workspace/owner_documents/state/document_memory'


def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def require(value,code):
    if not value:raise ValueError(code)


def report(error):
    frames=[]
    for frame,line in traceback.walk_tb(error.__traceback__):
        path=Path(frame.f_code.co_filename)
        name=str(path.relative_to(R)) if path.is_absolute() and path.is_relative_to(R) else path.name
        frames.append(dict(file=name,line=line,function=frame.f_code.co_name))
    return dict(error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError else None,
        errno=getattr(error,'errno',None),stack=frames)


def check_ref(ref):
    path=R/ref['path'];require(path.is_relative_to(W) and not path.is_symlink(),'control_reference_scope')
    raw=path.read_bytes();require(sha(raw)==ref['sha256'] and len(raw)==ref['size_bytes'],'control_reference_changed')
    return raw


ALLOW_BROWSER_LOOPBACK = False
BROWSER_BINDINGS = []

def fence(code,data,profile,helper,grants,system_version):
    """Finite exact runtime reads; all mutable I/O is in this owned fresh fixture."""
    base=Path(sys.base_prefix).resolve(strict=True)
    allowed={base/name for name in profile['runtime_files']}
    require(profile['schema']=='radik.mac_pilot.runtime_profile.v02' and profile['base_launcher_ref']['path']=='bin/python3.14',
        'control_reviewed_runtime_profile')
    allowed.add(base/profile['base_launcher_ref']['path'])
    allowed.update((SELF,Path(__file__),*grants,system_version))
    runtime_dirs={base}
    external_read_dirs={Path(path).parent for path in grants}
    runtime_names=set(profile['runtime_files'])
    runtime_names.add(profile['base_launcher_ref']['path'])
    for name in runtime_names:
        for parent in (base/name).parents:
            if not parent.is_relative_to(base):break
            runtime_dirs.add(parent)
    denied=[];executed=[];processes=set();primitive={};anonymous_pipes=[]
    popen_init=subprocess.Popen.__init__.__code__
    # Normalize a relative audit path only from exact admitted executable code.
    # The actual descriptor path is still checked against this owned fixture;
    # this table supplies no permission to another installation or private store.
    def index_code(value,file):
        primitive[(file,value.co_qualname,value.co_firstlineno)]=value
        for item in value.co_consts:
            if type(item) is types.CodeType:index_code(item,file)
    for path in code.rglob('*.py'):
        if '.venv-pilot' not in path.parts:index_code(compile(path.read_bytes(),str(path),'exec'),str(path))
    for source in (SELF,Path(__file__)):
        index_code(compile(source.read_bytes(),str(source),'exec'),str(source))
    def descriptor_path(fd):
        return Path(os.fsdecode(fcntl.fcntl(fd,fcntl.F_GETPATH,bytes(1024)).split(b'\0',1)[0]))
    def owned(path):
        return path.is_absolute() and any(path.is_relative_to(root) and path.resolve(strict=False).is_relative_to(root) for root in (ROOT,CODE_ROOT,DATA_ROOT,WRONG_ROOT))
    def target(value, descriptor=None):
        if type(value) is int:return descriptor_path(value)
        path=Path(os.fsdecode(value))
        if path.is_absolute():return path
        if type(descriptor) is int and descriptor >= 0:
            directory=descriptor_path(descriptor)
            return directory/path if directory.is_absolute() else None
        frame=sys._getframe(2)
        while frame is not None:
            key=(frame.f_code.co_filename,frame.f_code.co_qualname,frame.f_code.co_firstlineno)
            if key in primitive and primitive[key]==frame.f_code:
                candidates=[]
                for name in ('parent','fd','directory_fd','dir_fd'):
                    candidate=frame.f_locals.get(name)
                    if type(candidate) is int:
                        try:current=descriptor_path(candidate)
                        except OSError:continue
                        runtime_reader=(frame.f_code.co_filename==str(code/'config/pilot_dependencies.py')
                            and frame.f_code.co_name=='platform_bytes' and current in runtime_dirs)
                        external_reader=(frame.f_code.co_filename==str(code/'config/pilot_genesis.py')
                            and frame.f_code.co_name=='read' and current in external_read_dirs)
                        if current.is_dir() and (owned(current) or runtime_reader or external_reader):candidates.append(current/path)
                if candidates:
                    require(all(item==candidates[0] for item in candidates),'control_ambiguous_dir_fd')
                    return candidates[0]
            frame=frame.f_back
        return None
    def refuse(event,access,path):
        denied.append(dict(event=event,access=access,path=None if path is None else str(path)))
        raise ValueError('pilot_product_control_IO_scope')
    def admitted_command(command):
        # Real child bootstrap or exact offline pip; no shell/browser/network.
        require(type(command) in (list,tuple),'control_no_shell')
        worker=[str(code/'.venv-pilot/bin/python'),'-B','-m','hedgehog.wasm_pure_worker_v01']
        if list(command)==worker:
            worker_source=code/'review/stage08_full_minimal_stand_passage/v01/native_runtime/hedgehog/wasm_pure_worker_v01.py'
            frame=sys._getframe(1)
            while frame is not None:
                key=(frame.f_code.co_filename,frame.f_code.co_qualname,frame.f_code.co_firstlineno)
                if (key[0]==str(worker_source) and frame.f_code.co_name=='run_pure_wasm_worker_v01'
                        and primitive.get(key)==frame.f_code):
                    return True
                frame=frame.f_back
            raise ValueError('control_exact_native_worker_callsite')
        if str(SELF) in command:
            require(command[0] in (str(base/'bin/python3.14'),str(code/'.venv-pilot/bin/python'))
                and command[1:4]==['-I','-S','-B'] and '--bootstrap' in command,'control_child_command')
        else:
            require(command[0]==str(code/'.venv-pilot/bin/python') and command[1:4]==['-I','-S','-B']
                and '--no-index' in command and '--no-compile' in command
                and '--no-deps' in command and '--isolated' in command,'control_offline_pip_command')
        return True
    def owned_pipe(fd,writing):
        frame=sys._getframe(2)
        while frame is not None:
            if frame.f_code is popen_init and frame.f_globals is vars(subprocess):
                local=frame.f_locals
                admitted_command(local['args'])
                slots=(('p2cwrite','stdin',True),('c2pread','stdout',False),('errread','stderr',False))
                for descriptor,stream,direction in slots:
                    if local.get(descriptor)==fd and local.get(stream)==subprocess.PIPE and writing==direction:
                        anonymous_pipes.append(dict(slot=descriptor,access='WRITE' if writing else 'READ',
                            predicate='EXACT_PINNED_POPEN_INIT_CREATED_PIPE'))
                        return True
                return False
            frame=frame.f_back
        return False
    def audit(event,args):
        if event=='sqlite3.connect':
            project_file=data/'state/pilot_station_requests.sqlite'
            path=target(args[0])
            shared=ROOT/'shared_game_budget.sqlite'
            caller=sys._getframe(1)
            shared_ok=(args[0]==shared.as_uri()+'?mode=rw' and not shared.is_symlink()
                and shared.resolve(strict=True)==shared and data.parent==ROOT
                and caller.f_code.co_filename==str(code/'app/game_role_budget.py') and caller.f_code.co_name=='book')
            if not shared_ok and (path != project_file or not owned(path)):
                return refuse(event,'SQLITE_SCOPE',path)
        if event.startswith('socket.'):
            if ALLOW_BROWSER_LOOPBACK and event in ('socket.__new__','socket.bind'):
                frame=sys._getframe(1)
                while frame is not None:
                    if (frame.f_code.co_filename==str(code/'app/pilot_browser.py') and
                            frame.f_code.co_name in ('run_browser','server_bind')):
                        if event=='socket.__new__' and args[1:3]==(socket.AF_INET,socket.SOCK_STREAM):
                            return
                        if event=='socket.bind' and args[1]==('127.0.0.1',0) and not BROWSER_BINDINGS:
                            BROWSER_BINDINGS.append(dict(address='127.0.0.1',ephemeral_port=True))
                            return
                        break
                    # The accepted stream wraps an existing socket FD. This
                    # branch admits no connect, DNS, extra bind or shell call.
                    if event=='socket.__new__' and frame.f_code.co_filename==socket.__file__ and frame.f_code.co_name=='accept':
                        require(BROWSER_BINDINGS and args[1:3]==(socket.AF_INET,socket.SOCK_STREAM),
                                'control_browser_accept_family')
                        return
                    frame=frame.f_back
            return refuse(event,'NETWORK_OR_EXEC',None)
        if event in ('os.system','os.fork') or event.startswith(('os.exec','os.spawn')):
            return refuse(event,'NETWORK_OR_EXEC',None)
        if event=='subprocess.Popen':
            command=args[1];admitted_command(command)
            kind='CHILD' if str(SELF) in command else 'PURE_WORKER' if command[1]=='-B' else 'OFFLINE_PIP'
            if kind=='PURE_WORKER':
                require(sum(row['kind']==kind for row in executed)<4,'control_finite_worker_launches')
                environment=args[3]
                require(args[2] is None and set(environment)=={'PATH','LANG','PYTHONDONTWRITEBYTECODE',
                    'PYTHONNOUSERSITE','PYTHONSAFEPATH','PYTHONPATH','PYTHONPYCACHEPREFIX','TMPDIR',
                    'STAGE07_WORKER_LAUNCH','STAGE07_WORKER_PARENT_PID'}
                    and owned(Path(environment['TMPDIR'])) and owned(Path(environment['STAGE07_WORKER_LAUNCH'])),
                    'control_native_worker_scope')
            executed.append(dict(executable=command[0],kind=kind))
        elif event=='open':
            flags=args[2];writing=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if type(args[0]) is int and stat.S_ISFIFO(os.fstat(args[0]).st_mode):
                if owned_pipe(args[0],writing):return
                return refuse(event,'FOREIGN_PIPE_DESCRIPTOR',None)
            path=target(args[0])
            if path==Path('/dev/null'):return
            directory_read=(not writing and bool(flags & os.O_DIRECTORY) and path in runtime_dirs|external_read_dirs)
            if path is None or not (owned(path) or not writing and path in allowed or directory_read):
                refuse(event,'WRITE' if writing else 'READ',path)
        elif event in ('os.listdir','os.scandir'):
            path=target(args[0]);allowed_dir=path in runtime_dirs
            if path is None or not (owned(path) or allowed_dir):refuse(event,'DIRECTORY',path)
        elif event in ('os.mkdir','os.remove','os.rmdir','os.rename','os.link','os.symlink','os.truncate','os.utime','os.chmod','os.chown'):
            if event in ('os.rename','os.link'):
                operands=tuple(zip(args[:2],args[2:4]))
            elif event in ('os.remove','os.rmdir'):
                operands=((args[0],args[1]),)
            elif event in ('os.mkdir','os.chmod'):
                operands=((args[0],args[2]),)
            elif event=='os.symlink':
                operands=((args[0],None),(args[1],args[2]))
            else:
                operands=((args[0],None),)
            for value,descriptor in operands:
                path=target(value,descriptor)
                if path is None or not owned(path):refuse(event,'MUTATION',path)
        elif event in ('os.kill','os.killpg'):
            if args[0] not in processes|{os.getpid(),os.getpgrp()}:
                refuse(event,'FOREIGN_PROCESS',None)
        elif event=='os.chdir':
            if not owned(target(args[0])):refuse(event,'CWD',target(args[0]))
    sys.addaudithook(audit)
    return denied,executed,processes,anonymous_pipes


class FixtureSocket:
    def __init__(self,body=b''):self.body=body
    def settimeout(self,_seconds):pass
    def shutdown(self,_how):pass
    def close(self):pass
    def makefile(self,*_args,**_kw):return io.BufferedReader(io.BytesIO(self.body))


class CatalogueOnlyHTTPS:
    def __init__(self,host,port=None,**kw):
        require(host=='api.openai.com' and port==443,'control_fixed_catalogue_origin')
        self.host,self.port,self.sock=host,port,None
        self.used=False;self.method=None
    def connect(self):self.sock=FixtureSocket()
    def request(self,method,path,body=None,headers=None):
        require(not self.used and ((method=='GET' and path=='/v1/models' and body is None)
            or (method=='POST' and path=='/v1/responses' and type(body) is bytes)),
            'control_exact_bounded_synthetic_HTTP')
        self.used=True;self.method=method;self.body=body
        if method=='POST':
            context=json.loads(json.loads(body)['input'][0]['content'][0]['text'])
            require(context['role'] in ('orchestrator','architect','critic')
                and context['topic']=='green_file_investigation_v01','control_closed_role_domain')
            ledger=json.loads((DATA_ROOT/'state/console_model_turns.json').read_bytes())
            row=ledger['attempts'][-1]
            require(row['role']==context['role'] and row['outcome']=='PENDING'
                and ledger['active_attempt_id']==row['attempt_id']
                and row['round_binding']['normal_round_scope']['mode']=='GREEN_FILE_WORK_V01'
                and row['round_binding']['task_id']==context['task_id']
                and row['round_index']==('orchestrator','architect','critic').index(context['role'])
                and row['context_sha256']==sha(json.loads(body)['input'][0]['content'][0]['text'].encode()),
                'control_genuine_durable_pending_before_POST')
            for source in context['sources']:
                require(sha(source['text'].encode())==source['sha256'],'wire source bytes')
                for line in source['text'].splitlines():
                    row_fields=set(json.loads(line))
                    require(row_fields in ({'type','item','usable','unit'},{'type','item','pieces_per_unit','unit'}),'public source shape')
            folder=ROOT/'synthetic_POSTs' ;folder.mkdir(exist_ok=True)
            require(type(POST_CAP) is int and POST_CAP == 6
                and len(list(folder.glob('*.json')))<POST_CAP,'control_exhibition_synthetic_POST_limit')
            record=dict(role=context['role'],attempt_id=row['attempt_id'],body_sha256=sha(body),
                context_sha256=sha(json.loads(body)['input'][0]['content'][0]['text'].encode()),
                serialized_request=body.decode('utf-8'),
                at_monotonic_ns=time.monotonic_ns(),child_pid=os.getpid(),real_provider_request=False)
            with (folder/(row['attempt_id'].split(':')[-1]+'.json')).open('xb') as stream:
                stream.write(canonical(record));stream.flush();os.fsync(stream.fileno())
    def getresponse(self):
        require(self.used,'control_catalogue_request_required')
        raw=(synthetic_stream(json.loads(self.body)) if self.method=='POST'
            else canonical(dict(models=[dict(slug='gpt-6.1-sol',visibility='list')])))
        media=b'text/event-stream' if self.method=='POST' else b'application/json'
        if self.method=='POST':
            context=json.loads(json.loads(self.body)['input'][0]['content'][0]['text'])
            role=context['role']
            ledger=json.loads((DATA_ROOT/'state/console_model_turns.json').read_bytes())
            attempt=ledger['attempts'][-1]['attempt_id']
            folder=ROOT/'synthetic_responses';folder.mkdir(exist_ok=True)
            text=canonical(semantic_body(context))
            observation=dict(status='PREPARED_SYNTHETIC_BYTES_NOT_CLIENT_TERMINAL',role=role,
                attempt_id=attempt,transfer_encoding='chunked' if role=='architect' else 'content-length',
                chunk_bytes=1000 if role=='architect' else None,entity_bytes=len(raw),
                longest_data_line_bytes=max(len(line) for line in raw.splitlines(keepends=True) if line.startswith(b'data:')),
                public_proposal_bytes=len(text),public_text_sha256=sha(text),real_provider_request=False)
            with (folder/(attempt.split(':')[-1]+'.json')).open('xb') as stream:
                stream.write(canonical(observation));stream.flush();os.fsync(stream.fileno())
        if self.method=='POST' and role=='architect':
            frames=[]
            for offset in range(0,len(raw),1000):
                part=raw[offset:offset+1000]
                frames.extend((f'{len(part):x}\r\n'.encode(),part,b'\r\n'))
            wire=b'HTTP/1.1 200 OK\r\nContent-Type: '+media+b'\r\nTransfer-Encoding: chunked\r\n\r\n'+b''.join(frames)+b'0\r\n\r\n'
        else:
            wire=b'HTTP/1.1 200 OK\r\nContent-Type: '+media+b'\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
        result=http.client.HTTPResponse(FixtureSocket(wire),method=self.method);result.begin();return result
    def close(self):
        if self.sock is not None:self.sock.close()


def semantic_body(context):
    role=context['role']
    require(context['topic']=='green_file_investigation_v01','file role scope')
    uncertainty='The total applies to the supplied records only.'
    if role=='orchestrator':
        return dict(route='decomposed',evidence_requests=context['available_exact_spans'],
                    file_operation='aggregate_units',uncertainty=uncertainty)
    if role=='architect':
        rows=context['admitted_fragments']
        stocks=[r for r in rows if r['record']['type']=='stock']
        # Comparable records are selected from the wire, independent of locators, names or goal wording.
        stocks.sort(key=lambda r:(r['record']['unit']!='piece',r['record']['usable'],r['fragment_id']))
        packing=next((r['fragment_id'] for r in rows if r['record']['type']=='packing'),None)
        return dict(file_check='reconcile_units',selection=dict(left=stocks[0]['fragment_id'],right=stocks[1]['fragment_id'],packing=packing),
                    claims=[dict(fragment_id=r['fragment_id'],kind='support') for r in rows],
                    program=dict(route='decomposed',optional_exceptions=False),statement='Reconcile the usable units from the selected records.',
                    uncertainty=uncertainty)
    require(role=='critic' and context['work']['root_return'],'file Critic must receive executed Work')
    return dict(verdict='ACCEPT',checks=[dict(name=n,passed=True) for n in
                ('source_binding','candidate_binding','profile_contract','native_work_binding','uncertainty')],
                supporting_claims=[0],uncertainty=uncertainty)


def synthetic_stream(body):
    context=json.loads(body['input'][0]['content'][0]['text']);text=canonical(semantic_body(context)).decode()
    require(len(text.encode())<=4096 and len(canonical(dict(delta=text)))<=8192,'control_bounded_public_SSE_text')
    response_id='resp_pilot_'+sha(canonical(body))[:24];item_id='msg_pilot_'+sha(canonical(body))[:24]
    item=dict(id=item_id,type='message',role='assistant',status='completed',content=[dict(type='output_text',text=text,annotations=[])])
    events=[dict(type='response.created',response=dict(id=response_id,status='in_progress',output=[]))]
    output=[]
    if context['role']=='architect':
        # Explicit harmless synthetic public summary bodies exercise the actual
        # terminal-envelope size. They are not a recovered live model response.
        for index in (0,1):
            summary=dict(id='r_control_'+str(index),type='reasoning',status='completed',
                summary=[dict(type='summary_text',text='observed '*3944)])
            output.append(summary)
            events.extend((dict(type='response.output_item.added',output_index=index,
                item=dict(summary,status='in_progress',summary=[])),
                dict(type='response.output_item.done',output_index=index,item=summary)))
    index=len(output);output.append(item)
    events.extend((dict(type='response.output_item.added',output_index=index,item=dict(item,status='in_progress',content=[])),
        dict(type='response.output_text.delta',output_index=index,content_index=0,item_id=item_id,delta=text),
        dict(type='response.output_text.done',output_index=index,content_index=0,item_id=item_id,text=text),
        dict(type='response.output_item.done',output_index=index,item=item),
        dict(type='response.completed',response=dict(id=response_id,status='completed',output=output,model=body['model'],
            reasoning=body['reasoning'],service_tier=body['service_tier'],usage=dict(input_tokens=1,output_tokens=1,total_tokens=2)))))
    return b''.join(('event: '+event['type']+'\ndata: ').encode()+canonical(dict(event,sequence_number=index))+b'\n\n'
        for index,event in enumerate(events))


def _bootstrap(args,grant,lifecycle):
    code=CODE_ROOT;data=DATA_ROOT
    manifest_raw=(code/'BUILD.json').read_bytes()
    require(sha(manifest_raw)==grant['manifest_ref']['sha256'],'control_bootstrap_manifest_changed')
    manifest=json.loads(manifest_raw)
    profile_raw=(code/'support/runtime_profile.json').read_bytes()
    require(sha(profile_raw)==manifest['pins']['support/runtime_profile.json'],'control_bootstrap_profile_changed')
    profile=json.loads(profile_raw)
    system_path=Path('/System/Library/CoreServices/SystemVersion.plist')
    require(not (ROOT/'ABSENT_PYC_PREFIX').exists(),'control_pyc_prefix')
    sys.pycache_prefix=str(ROOT/'ABSENT_PYC_PREFIX')
    denied,executed,processes,anonymous_pipes=fence(code,data,profile,SELF,[R/args.review,*EXTRA_READS],system_path)
    original_popen=subprocess.Popen
    def child(command,*pos,**kw):
        if type(command) is list and str(code/'config/pilot_cli.py') in command and '--child-launch' in command:
            index=command.index(str(code/'config/pilot_cli.py'))
            command=command[:index]+[str(SELF),'--review',args.review,'--sha256',args.sha256,
                '--bootstrap','--']+command[index+1:]
        process=original_popen(command,*pos,**kw);processes.add(process.pid);return process
    subprocess.Popen=child
    http.client.HTTPSConnection=CatalogueOnlyHTTPS
    ssl.create_default_context=lambda *a,**kw:ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    failure=None;result=None;diagnostic_unit=None
    lifecycle['boundary_owned']=True
    try:
        try:(W/'DENIED_CANARY.txt').read_bytes()
        except ValueError as refused:
            require(refused.args==('pilot_product_control_IO_scope',),'control_wrong_owner_denial')
        else:raise ValueError('control_owner_state_read_not_denied')
        pipe_read,pipe_write=os.pipe()
        try:
            try:io.open(pipe_read,'rb',closefd=False)
            except ValueError as refused:
                require(refused.args==('pilot_product_control_IO_scope',),'control_wrong_pipe_denial')
            else:raise ValueError('control_foreign_pipe_not_denied')
        finally:os.close(pipe_read);os.close(pipe_write)
        if EXTRA_READS:
            # A declared parent FD never grants its siblings or directory list.
            for denied_read in(lambda:(EXTRA_READS[0].parent/'UNDECLARED_SIBLING_CANARY').read_bytes(),
                                lambda:os.listdir(EXTRA_READS[0].parent)):
                try:denied_read()
                except ValueError as refused:require(refused.args==('pilot_product_control_IO_scope',),'control_external_parent_wrong_denial')
                else:raise ValueError('control_external_parent_scope_expanded')
        if args.replay:
            require(not args.seed and not args.cli,'control_read_only_mode')
            namespace=runpy.run_path(str(code/'config/pilot_cli.py'),run_name='pilot_control_reader')
            build=namespace['admit_sources']();namespace['enter_environment'](build)
            from config import pilot_installation,pilot_layout
            from config.native_profile_loader import ensure_pilot_data_native
            path=ROOT/'replay_green.py'
            executable=path.read_bytes()
            require(sha(executable)==grant['replay_check_ref']['sha256'] and len(executable)==grant['replay_check_ref']['size_bytes'],'control_history_reader_bytes')
            check=ROOT/'native_check.py';body=check.read_bytes();ref=grant['native_check_ref']
            require(sha(body)==ref['sha256'] and len(body)==ref['size_bytes'],'control_native_reader_bytes')
            extra={'__file__':str(check),'__name__':'reviewed_native_reader'}
            exec(compile(body,str(check),'exec'),extra)
            reader={'__file__':str(path),'__name__':'reviewed_history_reader'}
            exec(compile(executable,str(path),'exec'),reader)
            with pilot_installation.administrative_lock(data) as descriptor:
                with pilot_layout.entered(build,data,administrative_lock_fd=descriptor):
                    ensure_pilot_data_native(data)
                    observed=reader['replay'](data,ROOT,code,native_check=extra['check_case'])
            with (ROOT/'REPLAY.json').open('xb') as stream:
                stream.write(canonical(observed));stream.flush();os.fsync(stream.fileno())
            result=0
        elif getattr(args,'drive',False):
            namespace=runpy.run_path(str(code/'config/pilot_cli.py'),run_name='pilot_control_driver')
            build=namespace['admit_sources']();namespace['enter_environment'](build)
            source=(ROOT/'drive.py').read_bytes();ref=grant['drive_ref']
            require(sha(source)==ref['sha256'] and len(source)==ref['size_bytes'],'control_drive_bytes')
            driver={'__file__':str(ROOT/'drive.py'),'__name__':'reviewed_green_driver'}
            exec(compile(source,str(ROOT/'drive.py'),'exec'),driver)
            result=driver['drive'](build,code,data,ROOT)
        elif args.seed:
            namespace=runpy.run_path(str(code/'config/pilot_cli.py'),run_name='pilot_control_seed')
            build=namespace['admit_sources']();namespace['enter_environment'](build)
            from config.pilot_parent import _failure
            diagnostic_unit=_failure(OSError(9,'INERT_SYNTHETIC_DIAGNOSTIC',17),'DIAGNOSTIC_DATA_ONLY')
            require(diagnostic_unit['error_class']=='OSError' and diagnostic_unit['errno']==9
                and diagnostic_unit['filename'] is None,'control_fd_filename_primary_preservation')
            from config import pilot_layout,pilot_installation
            from app import pilot_sessions
            from app.plan_auth import PlanAuth,REQUESTED_SCOPES,ISSUER
            with pilot_installation.administrative_lock(data) as descriptor:
                with pilot_layout.entered(build,data):
                    with pilot_sessions.auth_preflight(data,lock_fd=descriptor):
                        auth=PlanAuth(data,allow_refresh=False)
                        now=int(time.time());connection='radik-plan:'+str(uuid.uuid4())
                        with auth.store.locked(create=True) as fd:
                            host=auth._host(fd)
                            auth.store.write(fd,'connection.json',dict(schema='radik.private_plan_grant.v01',
                                connection_id=connection,host_id=host,issuer=ISSUER,client_id='pilot-fixture-client',
                                subject='synthetic-owned-fixture',access_token='synthetic-not-a-token',
                                refresh_token='synthetic-never-sent',id_token='synthetic-not-a-jwt',id_nonce='synthetic',
                                scopes=sorted(REQUESTED_SCOPES),expires_at=now+86400,earliest_refresh_at=now,
                                saved_at=now,grant_status='ACTIVE'))
                            auth.store.write(fd,'registration.json',dict(schema='radik.private_plan_registration.v01',
                                host_id=host,issuer=ISSUER,client_id='pilot-fixture-client',registration_status='BOUND',
                                identity_status='VERIFIED',subject='synthetic-owned-fixture',connection_id=connection,
                                created_at=now,updated_at=now))
                        require(auth.connection_receipt()['status']=='OWN_PLAN_GRANT_VERIFIED','control_fixture_auth')
            result=0
        else:
            sys.argv=[str(code/'config/pilot_cli.py'),*args.cli]
            try:runpy.run_path(str(code/'config/pilot_cli.py'),run_name='__main__')
            except SystemExit as end:result=end.code
    except BaseException as error:
        failure=report(error);raise
    finally:
        path=ROOT/('boundary_'+str(os.getpid())+'.json')
        try:
            with path.open('xb') as stream:
                stream.write(canonical(dict(result=result,first_failure=failure,
                    audit_denials=denied,executed=executed,anonymous_pipes=anonymous_pipes,
                    synthetic_diagnostic_unit=diagnostic_unit,real_model_requests=0,AUTH_HTTP=0,loopback_bindings=BROWSER_BINDINGS,
                    controlled_provider='INERT_GRANT_SYNTHETIC_SSE_NO_EXTERNAL_IO',child_bootstrap=args.bootstrap)))
                stream.flush();os.fsync(stream.fileno())
        except BaseException as reporting:
            # Reporting cannot replace an already-unwinding application error.
            print(json.dumps(dict(status='BOUNDARY_REPORT_UNCONFIRMED',
                original_exit_code=result,primary_preserved=failure is not None,
                reporting_error_class=type(reporting).__name__)),file=sys.stderr,flush=True)
            if failure is None and result==0:result=2
    return result


def bootstrap(args,grant):
    lifecycle=dict(boundary_owned=False)
    try:return _bootstrap(args,grant,lifecycle)
    except BaseException as primary:
        if not lifecycle['boundary_owned']:
            value=dict(result=None,phase='PRE_IMPORT_CONTROL_PREPARATION',first_failure=report(primary),
                audit_denials=None,model_requests=0,AUTH_HTTP=0,secondary=[])
            try:
                with (ROOT/('boundary_'+str(os.getpid())+'.json')).open('xb') as stream:
                    stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
            except BaseException as reporting:
                print(json.dumps(dict(status='EARLY_BOUNDARY_REPORT_UNCONFIRMED',
                    original_error_class=type(primary).__name__,reporting_error_class=type(reporting).__name__)),
                    file=sys.stderr,flush=True)
        raise



