"""Private Green Home on Debian. A local owner channel and an outbound quote responder."""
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
require(profile['port']==38561,'directory')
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
                (name!='socket.bind' and target==(profile['address'],38561)),'network_scope')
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
anchored.settings(profile)
pins = read(code/'BUILD.json')['pins']
callbacks = {}
for fn in (Home.__init__,Domains.command,Domains.admit,Domains.enable,Domains.publish_offer,Domains.stop,
           home_domain_package.relation_answer,home_discovery.Discovery.first,home_discovery.Discovery.route,
           outbound.Owner.work,home_domain_worker.Worker.decision,anchored.settings,p.sign):
    file = Path(fn.__code__.co_filename)
    name = str(file.relative_to(code))
    require(sha(file)==pins[name] and str(file)==sys.modules[fn.__module__].__file__,'callback_source')
    callbacks[fn.__module__+'.'+fn.__qualname__] = pins[name]

class QuoteDomains(Domains):
    def serve(self,domain,op,value):
        require(op=='DOMAIN_QUOTE','one_unit_only')
        return super().serve(domain,op,value)

home = Home(owned_folder(client/'Training'),code)
domain = home.domains = QuoteDomains(home,project,build)
installation_end = int(time.time())+14*86400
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
                  directory='Isolated directory' if anchored.laboratory(profile) else 'Public directory',
                  until=domain.lease() if ready else installation_end)
    if not ready:
        return result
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
        require(not ready and value==dict(approval='APPROVE 90',until=installation_end,server=identity)
                and time.time()<installation_end,'explicit_setup')
        project.mkdir(mode=0o700)
        genesis.initialize(project,build,max_cumulative_attempts=90,expires_at=installation_end,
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
        result = domain.command('domain_'+action,value)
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
event('ready',server=identity,build=build.identity,platform=os.uname().machine,providers=0,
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
    event('offline',server=identity)
