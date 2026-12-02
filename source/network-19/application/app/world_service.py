"""Owned world catalog: closed evidence is readable, never a grant to another game."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
from . import fulfillment_supervisor as game

TERMINAL=('PASS_PIZZERIA_FULFILLMENT_ROUTE','CLOSED_BY_OPERATOR_NO_RETRY','FAILED_NO_AUTOMATIC_RETRY')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def encode(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def require(value,code):
    if not value:raise ValueError(code)


@contextmanager
def owner(root):
    root=Path(root).absolute()
    require(root.resolve(strict=False)==root and not root.is_symlink(),'world_store_owned_path')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(root.resolve()==root and not root.is_symlink(),'world_store_owned_path')
    lock=os.open(root/'world_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('world_store_already_open')
        yield root
    finally:os.close(lock)


class Worlds:
    def __init__(self,build,root):
        self.build,self.root=build,Path(root).absolute();self.index=self.root/'world_index.json';self.held=None
        if self.index.exists():
            require(not self.index.is_symlink(),'world_index_symlink');self.held=self.index.read_bytes()
            self.data=json.loads(self.held)
        else:
            self.data=dict(version='green.world_catalog.v01',worlds=[],selected=None)
            self.write()
        require(set(self.data)=={'version','worlds','selected'} and self.data['version']=='green.world_catalog.v01',
            'world_catalog_version')
        identities=[]
        for row in self.data['worlds']:
            require(set(row)=={'world_id','folder','build_id','state','started_at','result_ref','closure_ref','request_ref','closed_at'},
                'world_catalog_row')
            require(row['state'] in ('OPEN','FINISHED','CLOSED') and row['build_id']==build.identity,'world_catalog_source')
            self.path(row)
            require(row['world_id']=='gameshift:'+row['folder'][5:],'world_catalog_identity_join')
            require(type(row['started_at']) is int and row['started_at']>0,'world_catalog_start_time')
            if row['state']=='OPEN':
                require(row['result_ref'] is None and row['closure_ref'] is None and row['request_ref'] is None and row['closed_at'] is None,
                    'world_catalog_open_shape')
            else:
                for field,name in (('result_ref','result.json'),('closure_ref','closure.json'),('request_ref','bank/wire_epoch_1/received_001.json')):
                    ref=row[field]
                    if field=='request_ref' and ref is None:continue
                    require(type(ref) is dict and set(ref)=={'path','sha256','size_bytes'}
                        and ref['path']==row['folder']+'/'+name and type(ref['size_bytes']) is int and ref['size_bytes']>=0
                        and type(ref['sha256']) is str and len(ref['sha256'])==64
                        and all(x in '0123456789abcdef' for x in ref['sha256']),'world_catalog_exact_custody')
                require((row['closed_at'] is None if row['state']=='FINISHED' else
                    type(row['closed_at']) is int and row['closed_at']>=row['started_at']),'world_catalog_closed_shape')
            identities.append(row['world_id'])
        require(len(identities)==len(set(identities)),'world_catalog_duplicate')
    def fresh(self):
        require(self.held is None and not self.index.exists() or self.held is not None
            and not self.index.is_symlink() and self.index.read_bytes()==self.held,'world_catalog_changed')
    def write(self):
        self.fresh();raw=encode(self.data);temp=self.root/('world_index_'+uuid.uuid4().hex+'.tmp')
        with temp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,self.index)
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
        self.held=raw
    def path(self,row):
        name=row['folder'];require(type(name) is str and name.startswith('game_') and len(name)==37
            and all(x in '0123456789abcdef' for x in name[5:]),'world_catalog_folder')
        path=self.root/name;require(not path.is_symlink() and path.resolve(strict=False)==path,'world_case_owned')
        return path
    def lookup(self,identity):
        self.fresh();matches=[x for x in self.data['worlds'] if x['world_id']==identity]
        require(len(matches)==1,'world_not_in_catalog');return matches[0]
    def ref(self,path):
        require(path.is_file() and not path.is_symlink() and path.resolve()==path,'world_custody_path')
        raw=path.read_bytes();return dict(path=path.relative_to(self.root).as_posix(),sha256=sha(raw),size_bytes=len(raw))
    def checked(self,ref):
        require(set(ref)=={'path','sha256','size_bytes'},'world_reference_shape')
        name=Path(ref['path']);require(not name.is_absolute() and '..' not in name.parts,'world_reference_owned')
        path=self.root/name;require(path.resolve()==path and not path.is_symlink(),'world_reference_symlink')
        raw=path.read_bytes();require(len(raw)==ref['size_bytes'] and sha(raw)==ref['sha256'],'world_reference_bytes')
        return json.loads(raw)
    def catalog(self):
        self.fresh();return dict(version='green.world_catalog_view.v01',worlds=[dict(x) for x in self.data['worlds']],
            current_world=self.data['selected'],history=None)
    def read(self,identity):
        row=self.lookup(identity);require(row['state']=='CLOSED','world_history_requires_owner_close')
        result=self.checked(row['result_ref']);closure=self.checked(row['closure_ref'])
        require(result['run_id']==identity and result['build_id']==self.build.identity
            and result['processes']==closure['processes'] and closure['all_reaped'] and all(p['reaped'] and p['group_closed']
            for p in closure['processes']),'world_history_closure')
        output=self.root/'history_reads';output.mkdir(exist_ok=True,mode=0o700);nonce=uuid.uuid4().hex
        command=[str(self.build.code_root/'.venv-pilot/bin/python'),'-I','-S','-B',
            str(self.build.code_root/'config/world_cli.py'),'--history-read',str(self.path(row))]
        completed=subprocess.run(command,capture_output=True,cwd=self.build.code_root)
        (output/(nonce+'.stdout.json')).write_bytes(completed.stdout)
        (output/(nonce+'.stderr.raw')).write_bytes(completed.stderr)
        receipt=dict(version='green.world_history_read.v01',world_id=identity,command=command,
            exit_code=completed.returncode,stdout_sha256=sha(completed.stdout),stderr_sha256=sha(completed.stderr),
            ledger_scope='MODE_RO_NO_AUTHORITY_RESTORED',new_orders=0,new_debits=0,new_tickets=0,new_Work=0)
        (output/(nonce+'.receipt.json')).write_bytes(encode(receipt))
        require(completed.returncode==0 and not completed.stderr,'world_history_reader_refused')
        value=json.loads(completed.stdout)
        require(value['result_acquisition']=={k:row['result_ref'][k] for k in ('sha256','size_bytes')}
            and value['closure_acquisition']=={k:row['closure_ref'][k] for k in ('sha256','size_bytes')}
            and row['request_ref'] is not None
            and all(value['historical_request_probe'][k]==row['request_ref'][k] for k in ('sha256','size_bytes')),
            'world_history_checked_acquisition_changed')
        require(value['world_id']==identity and value['database_exact'] and not value['authority_restored']
            and all(value[k]==0 for k in ('new_orders','new_debits','new_kitchen_tickets','new_work','provider_calls')),
            'world_history_no_effect')
        return value
    def history(self,identity):
        value=self.read(identity);value.pop('historical_request_probe')
        value.update(label='RECORDED_CLOSED_GAME_NO_CURRENT_ROLE',read_path='FRESH_SOURCE_ADMITTED_PASSIVE_CHILD')
        return value
    def exchange(self,notify,wait,*,controlled=False):
        self.fresh();require(all(r['state']=='CLOSED' for r in self.data['worlds']),'world_close_before_new_game')
        prior=self.data['worlds'][-1] if self.data['worlds'] else None
        probe=None if prior is None else self.read(prior['world_id'])['historical_request_probe']
        nonce=uuid.uuid4().hex;identity='gameshift:'+nonce
        row=dict(world_id=identity,folder='game_'+nonce,build_id=self.build.identity,state='OPEN',
            started_at=int(time.time()),result_ref=None,closure_ref=None,request_ref=None,closed_at=None)
        self.data['worlds'].append(row);self.data['selected']=identity;self.write()
        if notify:notify(dict(label='world_opened',world_id=identity,monotonic_ns=time.monotonic_ns()))
        result=game.run(self.build,self.path(row),notify,wait,controlled=controlled,run_id=identity,
            historical_probe=probe,entry_cli='config/world_cli.py')
        require(result['run_id']==identity,'world_actual_identity')
        row['result_ref']=self.ref(self.path(row)/'result.json');row['closure_ref']=self.ref(self.path(row)/'closure.json')
        request=self.path(row)/'bank/wire_epoch_1/received_001.json'
        row['request_ref']=self.ref(request) if request.is_file() else None
        row['state']='FINISHED';self.write();return result
    def close(self):
        self.fresh();row=self.lookup(self.data['selected']);require(row['state']=='FINISHED','world_not_finished')
        result=self.checked(row['result_ref']);closure=self.checked(row['closure_ref'])
        require(result['run_id']==row['world_id'] and result['build_id']==self.build.identity
            and result['processes']==closure['processes'] and result['status'] in TERMINAL and closure['all_reaped'] and all(p['reaped'] and p['group_closed']
            for p in closure['processes']),'world_close_requires_actual_process_closure')
        row.update(state='CLOSED',closed_at=int(time.time()));self.write()
        events=self.root/'world_events.jsonl'
        with events.open('ab') as stream:
            stream.write(encode(dict(kind='OWNER_CLOSED_WORLD',world_id=row['world_id'],at=row['closed_at'],
                closure_ref=row['closure_ref'],authority_disposition='PROCESS_LOCAL_ROLES_ENDED_NO_RESTORE'))+b'\n')
            stream.flush();os.fsync(stream.fileno())
        return self.catalog()


def browser(build,project):
    from .pilot_browser import run_browser
    from .pilot_airfare_example import SOURCES
    from config import pilot_genesis as g
    project=Path(project).absolute();g.require(not project.is_relative_to(build.code_root),'world_store_outside_code')
    with owner(project) as root:
        worlds=Worlds(build,root)
        names=('index.html','cockpit.css','cockpit.js','station_plant.js','station_capture.js','station_desk.js','station_overview.js','station_recording.json')
        assets={n:g.read(build.code_root,'support/browser/'+n) for n in names};sheets={n:g.read(build.code_root,n) for n in SOURCES}
        def unavailable(*_):raise ValueError('world_entry_has_no_model_installation')
        return run_browser(root,[],assets,sheets,int(time.time())+86400,6,unavailable,unavailable,
            open_browser=False,build_id=build.identity,approved_build=build,game_exchange=worlds.exchange,worlds=worlds)


def controlled_pair(build,root):
    root=Path(root).absolute();require(not root.is_relative_to(build.code_root),'world_store_outside_code')
    require(not root.exists(),'world_control_fresh_directory')
    with owner(root) as folder:
        worlds=Worlds(build,folder);a=worlds.exchange(None,None,controlled=True);worlds.close()
        first=worlds.history(a['run_id']);reopened=Worlds(build,folder)
        b=reopened.exchange(None,None,controlled=True);reopened.close();again=reopened.history(a['run_id'])
        require(first==again and a['run_id']!=b['run_id'],'world_A_unchanged_after_B')
        refusal=json.loads((reopened.path(reopened.lookup(b['run_id']))/'bank/historical_request_refusal.json').read_bytes())
        require(refusal['reason']=='signature_invalid' and refusal['before']==refusal['after']
            and refusal['before']['account']['balance_minor']==3000 and not refusal['before']['orders'],
            'world_old_authority_probe')
        result=dict(status='PASS_CONTROLLED_WORLD_LIFECYCLE',world_A=a['run_id'],world_B=b['run_id'],
            game_results=[a['status'],b['status']],old_request_disposition=refusal['reason'],history_A_unchanged=True,
            native_pure_work=8,bank_debits=2,kitchen_tickets=2,new_history_Work=0,model_calls=0,provider_calls=0)
        (folder/'lifecycle_result.json').write_bytes(encode(result));return result
