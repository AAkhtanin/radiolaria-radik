"""Private Green Home on Debian. An isolated owner channel and a loopback-only quotation service."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import shutil
import signal
import socket
import stat
import struct
import sys
import threading
import time
import traceback
import subprocess

os.umask(0o077)
inputs = Path('/inputs')
root = Path('/state')
client = root/'Radik Online Pizzeria/Mac_client'
code = client/'candidate'
project = client/'Green Station data'
address = '/tmp/green-rc2-owner.sock'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
read = lambda f: json.loads(f.read_bytes())

def require(cond, reason):
    if not cond:
        raise ValueError(reason)

def inventory(path):
    result = {}
    for f in path.rglob('*'):
        require(not f.is_symlink() and (f.is_file() or f.is_dir()),'entry_type')
        if f.is_file():
            result[str(f.relative_to(path))] = sha(f)
    return result

require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
        and __debug__ and os.getuid()==10001 and os.uname().machine=='aarch64'
        and sys.version_info[:3]==(3,14,7),'platform')
require(sys.argv[1:]==[sha(inputs/'pins.json')] and
        inventory(inputs)==dict(read(inputs/'pins.json'),**{'pins.json':sys.argv[1]}),'inputs')
require(root.stat().st_uid==os.getuid() and stat.S_IMODE(root.stat().st_mode)==0o700,'state_owner')
lock = os.open(root/'rc2.lock',os.O_NOFOLLOW|os.O_RDWR|os.O_CREAT,0o600)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
client.mkdir(mode=0o700,parents=True,exist_ok=True)
require(client.resolve()==client,'private_state')
if not code.exists():
    require(not project.exists(),'missing_code')
    shutil.copytree(inputs/'candidate',code)
require(code.resolve()==code and inventory(code)==inventory(inputs/'candidate'),'installed_code')
profile = read(code/'support/training_directory.json')
require(profile=={},'unbound_release_directory')
boot = secrets.token_hex(16)
audit_lock = threading.Lock()

def event(tag,**values):
    with audit_lock:
        line = json.dumps(dict(boot=boot,ns=time.time_ns(),event=tag,**values),
                          sort_keys=True,separators=(',',':'),allow_nan=False)
        with (root/'events.jsonl').open('a') as out:
            out.write(line+'\n')
            out.flush()
            os.fsync(out.fileno())
        print(line,flush=True)

def observe(name,args):
    if name in ('socket.getaddrinfo','socket.connect','socket.bind'):
        target = args[:2] if name=='socket.getaddrinfo' else args[1]
        require((name=='socket.bind' and target==address) or
                (type(target) is tuple and target[0]=='127.0.0.1' and type(target[1]) is int),'network_scope')
    if name in ('socket.sendto','socket.gethostbyname','socket.gethostbyaddr','os.system'):
        raise PermissionError(name)
    if name in ('green.domain.root','green.domain.created','green.domain.reply','green.owner.disconnected'):
        event(name,detail=args[0])
    if name=='green.domain.child_failure':
        event(name,entry=args[0],code=args[1],diagnostic=hashlib.sha256(args[2]).hexdigest())
        sys.stderr.buffer.write(args[2])
        sys.stderr.flush()

sys.addaudithook(observe)
runtime = runpy.run_path(str(inputs/'guest.py'))
runtime['verify_runtime']()
entry = runpy.run_path(str(code/'config/pilot_cli.py'))
build = entry['admit_sources']()
libraries = runtime['verify_wheels'](entry,build,root)
from config import menu_cli, pilot_genesis as genesis, pilot_installation as installation, pilot_layout
menu_cli.install_native(build)
from app.home_services import Home, owned_folder
from app.home_domains import Domains
from app import anchored, outbound, home_discovery, home_domain_package, home_domain_worker
from app import public_documents as p
from app import home_domain_wire as wire, home_public_terms as terms
from app.home_local_directory import LocalDirectory
pins = read(code/'BUILD.json')['pins']
callbacks = {}
for fn in (Home.__init__,Domains.command,Domains.admit,Domains.enable,Domains.publish_offer,Domains.stop,
           home_domain_package.relation_answer,home_discovery.Discovery.first,home_discovery.Discovery.route,
           home_domain_worker.Worker.decision,LocalDirectory.inspect,Home.command,
           terms.first_read,wire.offer,p.Listener.__init__,p.sign):
    file = Path(fn.__code__.co_filename)
    name = str(file.relative_to(code))
    require(sha(file)==pins[name] and str(file)==sys.modules[fn.__module__].__file__,'callback_source')
    callbacks[fn.__module__+'.'+fn.__qualname__] = pins[name]

class QuoteDomains(Domains):
    def serve(self,domain,op,value):
        require(op=='DOMAIN_QUOTE','one_unit_only')
        return super().serve(domain,op,value)

# Do not allow Home to create tables or initialise a conversation in an
# interrupted change. Recheck the selected manifest and installation first.
if (project/genesis.COMMIT).is_file():
    material=pilot_layout._basis(project)[1]
    selected=installation.current(project,material)
    require(selected['build']['build_id']==build.identity,'active_build')
    if material['initial_build_id']!=build.identity:
        import sqlite3
        ledger_file=client/'Training/Personal Green/home.sqlite'
        require(ledger_file.is_file() and ledger_file.resolve()==ledger_file,'existing_history')
        check_db=sqlite3.connect(ledger_file.as_uri()+'?mode=ro',uri=True)
        require(check_db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_admissions'").fetchone(),
                'finish_upgrade_first')
        check_db.close()
home = Home(owned_folder(client/'Training'),code)
domain = home.domains = QuoteDomains(home,project,build)
installation_end = int(time.time())+7*86400
identity = home.setting('owner')
ready = (project/genesis.COMMIT).is_file()

def current():
    genesis.recheck_build(build)
    state = installation.current(project,pilot_layout._basis(project)[1])
    require(state['build']['build_id']==build.identity,'active_build')
    return domain.owner()

if ready:
    current()

def snapshot():
    result = dict(server=identity,boot=boot,build=build.identity,configured=ready,
                  directory='Isolated on-device catalogue',
                  until=domain.lease() if ready else installation_end)
    if not ready:
        return dict(result,setup_limit=3)
    snap = domain.snapshot()
    with domain.db() as db:
        count = db.execute('SELECT COUNT(*) FROM domain_offers').fetchone()[0]
        last = db.execute('SELECT body FROM domain_offers ORDER BY rowid DESC LIMIT 1').fetchone()
        latest = json.loads(last[0]) if last else None
        items = []
        for row in snap['previews']:
            raw,data,info,exam,receipt = domain.package(db,row['id'],admitted=row['admitted'])
            src = json.loads(data)['source']
            items.append(dict(id=row['id'],title=info['name'],domain=info['domain'],terms=info['terms'],
                              label=src['label'],item=src['item'],stock=src['total'],admitted=row['admitted'],
                              passed=bool(exam and exam['passed'])))
    active = []
    for a in snap['services']:
        active.append({k:a[k] for k in ('domain','id','name','revision','until','signer','serving','available','reserved')})
        active[-1]['terms'] = domain.active[a['domain']]['policy']['material']['terms']
    result.update(items=items,active=active,installation=domain.owner()['installation'],
                  pending=len(snap['withdrawal_pending'])+len(snap['recovery']),offers=count,
                  latest=p.digest(latest['offer']) if latest else None)
    return result

def handle(request):
    global ready
    p.shape(request,'action value')
    action,value = request['action'],request['value']
    result = {}
    if action=='state':
        require(value is None,'state')
    elif action=='setup':
        require(not ready and value==dict(approval='APPROVE 3',until=installation_end,server=identity)
                and time.time()<installation_end,'explicit_setup')
        project.mkdir(mode=0o700)
        genesis.initialize(project,build,max_cumulative_attempts=3,expires_at=installation_end,
                           approval=value['approval'],exhibition=False)
        installation.initialize_archive(project,build)
        current()
        ready = True
        event('installed',installation=domain.owner()['installation'],until=domain.lease())
    else:
        require(ready and action in ('item_preview','exam','admit','discovery_list_here','stop'),'owner_read_only')
        current()
        if action=='stop':
            p.shape(value,'domain id revision')
            saved = domain.active.get(value['domain'])
            require(saved and all(saved['policy']['material'][k]==v for k,v in value.items()),'current_listing')
            value = value['domain']
        else:
            require(time.time()<domain.lease(),'policy_expired')
        if action=='discovery_list_here':
            require(not domain.active and not snapshot()['pending'],'another_listing')
            p.shape(value,'id terms')
            p.shape(value['terms'],'unit price_minor currency delivery quantity')
        event('choice',operation=action,binding=p.digest(value))
        if action=='discovery_list_here':
            # This explicit placement targets the isolated catalogue only.
            card=read(public)
            require(card['port']!=38461,'reserved_directory_slot')
            invite=LocalDirectory.invite(card)
            require(domain.command('domain_local_trust',invite)==dict(directory=card['signer']),'local_binding')
            try:
                result=domain.command('domain_offer_enable',value)
            finally:
                home.command(dict(action='stop_lookup',value=None),None)
            require(result['placement']['state']=='PUBLISHED','publication_indeterminate')
            event('listed',directory=card['signer'],listing=p.digest(result['listing']),
                  signer=result['listing']['value']['endpoint']['signer'])
        else:
            result = domain.command('domain_'+action,value)
            if action=='stop':event('withdrawn',domain=value)
        event('result',operation=action,result=result)
    return dict(state=snapshot(),result=result)

stopping = threading.Event()
listener = socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
listener.bind(address)
os.chmod(address,0o600)
listener.listen()
def stop(*_):
    stopping.set()
    listener.close()
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
def report():
    keys=[]
    with domain.db() as db:
        for key,body in db.execute('SELECT id,receipt FROM domain_admissions ORDER BY id'):
            domain.package(db,key)
            keys.append([key,hashlib.sha256(body).hexdigest()])
        previous=[]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_admissions'").fetchone():
            previous=[[k,hashlib.sha256(body).hexdigest()] for k,body in db.execute(
                'SELECT id,receipt FROM legacy_admissions ORDER BY id')]
        offers=[]
        for (body,) in db.execute('SELECT body FROM domain_offers ORDER BY case_id'):
            row=json.loads(body)
            wire.offer(row['card'],row['request'],row['listing'],row['offer'],current=False)
            offers.append(p.digest(row['offer']))
        history=[json.loads(body) for (body,) in db.execute('SELECT body FROM domain_listing ORDER BY rowid')]
        reserved=db.execute('SELECT count(*) FROM domain_reservations').fetchone()[0]
    event('history',admissions=keys,history=history,prior=previous,receipts=offers,reservations=reserved,
          lookup=home.lookup_policy is not None,installation=domain.owner()['installation'] if ready else None)

store=owned_folder(home.folder/'Loopback Directory')
public=store/'PUBLIC.json'
catalogue=inputs/'linux-drs'
require(sha(catalogue/'service-inventory.json')=='dcebcb521d2fabbbdddbd27c349eff90242f18ff873370aee0f1ace2321aaa21','directory_inventory')
child=subprocess.Popen([sys.executable,'-ISB','-c',
    "import runpy,sys;sys.path.insert(0,'/state/wheel-environment/lib/python3.14/site-packages');"
    "runpy.run_path('/inputs/linux-drs/public_service.py',run_name='__main__')",
    '--store',str(store)],cwd=catalogue,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
    env=dict(PATH='/usr/bin:/bin',HOME='/tmp',TMPDIR='/tmp',LANG='C'))
require(child.stdout.readline()==(str(public)+'\n').encode(),'catalogue_start')
report()
event('ready',server=identity,build=build.identity,platform=os.uname().machine,providers=0,
      distribution=Path('/etc/debian_version').read_text().strip(),python=sys.version.split()[0],
      uid=os.getuid(),gid=os.getgid(),state_mode=stat.S_IMODE(root.stat().st_mode),
      inputs=sys.argv[1],callbacks=callbacks,libraries=libraries,configured=ready)
owner_lock = threading.Lock()
def session(sock):
    with sock:
        if not owner_lock.acquire(False):
            return
        session_id = secrets.token_hex(12)
        try:
            pid,uid,_ = struct.unpack('3i',sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            require(uid==10001,'owner_peer')
            event('open',session=session_id,peer=pid)
            with sock.makefile('rb') as stream:
                while not stopping.is_set():
                    line = stream.readline(16385)
                    if not line or len(line)>16384 or not line.endswith(b'\n'):
                        break
                    try:
                        response = handle(json.loads(line))
                    except Exception as error:
                        stack = [[Path(f.filename).name,f.lineno] for f in traceback.extract_tb(error.__traceback__)]
                        reason = str(error) if type(error)==ValueError and re.fullmatch('[a-zA-Z_]{1,96}',str(error)) else type(error).__name__
                        event('interrupted',reason=reason,stack=stack)
                        response = dict(error=reason)
                    sock.sendall(p.raw(response)+b'\n')
        except (OSError,ValueError):
            pass
        finally:
            event('closed',session=session_id)
            owner_lock.release()

try:
    while not stopping.is_set():
        try:
            peer,_ = listener.accept()
        except OSError:
            if stopping.is_set():
                break
            raise
        threading.Thread(target=session,args=(peer,),daemon=True).start()
finally:
    domain.stop()
    domain.local.close()
    report()
    child.terminate()
    require(child.wait(timeout=10)==0,'catalogue_end')
    event('offline',server=identity)
