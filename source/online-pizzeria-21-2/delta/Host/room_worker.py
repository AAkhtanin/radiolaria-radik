"""Provision bounded, key-bound game rooms behind the dedicated player sshd."""
import argparse
import fcntl
import grp
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import shutil
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vps_world as host
import room_admin

JOBS = Path('/var/lib/radik-selfserve-lobby/jobs')
BASE = Path('/var/lib/radik-selfserve-worker')
RESULTS = BASE/'results'
WORLDS = BASE/'worlds'
SOCKETS = Path('/var/lib/radik-shared-drs/sockets')
SHARED = 'radik-shared-drs'
LIMIT = 3
JOB_RE = re.compile(r'[0-9a-f]{32}')
WORLD_RE = re.compile(r'radik21-[0-9a-f]{16}')
ROOM_TIME = 7200
JOIN_TIME = 2400

def save(path, data, mode=0o600, group=None):
    tmp = path.with_name('.'+path.name+'.tmp')
    with tmp.open('wb') as out:
        if group is not None and os.fstat(out.fileno()).st_gid != group:
            os.fchown(out.fileno(), -1, group)
        os.fchmod(out.fileno(), mode)
        out.write(host.canonical(data))
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def publish_result(job, value):
    save(RESULTS/(job+'.json'), value, 0o640, RESULTS.stat().st_gid)

def safe_job(path, now):
    if not JOB_RE.fullmatch(path.stem) or path.suffix != '.json':
        raise ValueError('bad_job_id')
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW), 'rb') as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 4096:
            raise ValueError('bad_job_file')
        raw = f.read(4097)
        if len(raw) > 4096:
            raise ValueError('bad_job_size')
    job = json.loads(raw)
    if set(job) != {'players', 'until'} or type(job['until']) is not int or not now < job['until'] <= now + ROOM_TIME:
        raise ValueError('expired_or_invalid_job')
    seats = job['players']
    if not isinstance(seats, list) or len(seats) != 3:
        raise ValueError('three_players_required')
    keys = set()
    for person in seats:
        if type(person) is not dict or set(person) != {'ip','key'}:
            raise ValueError('bad_enrollment')
        keys.add(host.public_key(person['key']))
        ip = ipaddress.IPv4Address(person['ip'])
        if str(ip) != person['ip'] or not ip.is_global or ip.is_multicast:
            raise ValueError('public_ipv4_required')
    if len(keys) != 3:
        raise ValueError('duplicate_player')
    return seats

def run(argv, data=None, timeout=25, check=True):
    result = subprocess.run(argv, input=data or b'', capture_output=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f'{Path(argv[0]).name}_failed_{result.returncode}')
    return result

def docker(*args, data=None, timeout=25):
    return run(['/usr/bin/docker', *args], data, timeout).stdout

def object_info(kind, name):
    result = run(['/usr/bin/docker',kind,'inspect',name], check=False)
    if result.returncode:
        if b'no such' in result.stderr.lower():
            return None
        raise RuntimeError('unavailable_docker_inspection')
    return json.loads(result.stdout)[0]

def shared(action, job, *args, data=None):
    if not JOB_RE.fullmatch(job) or action not in ('init','pin','enroll','report','close'):
        raise ValueError('invalid_shared_operation')
    return json.loads(docker('exec','-i',SHARED,'python','-I','-B','/srv/drs/shared.py',action,job,*args,data=data))

def admin(name, action, **kwargs):
    packet = dict(name=name,action=action,**kwargs)
    return json.loads(run(['/usr/bin/python3','-I','-B',str(HERE/'room_admin.py')],host.canonical(packet)).stdout)

def check_owned(info, name, job, kind):
    if info is None:
        return
    labels = (info['Labels'] if kind=='volume' else info['Config']['Labels']) or {}
    if labels.get('radik.world')!=name or labels.get('radik.selfserve')!=job or (kind=='container' and info['Image']!=host.RELAY):
        raise ValueError('resource_ownership_mismatch')

def prep_relay(folder, meta, job):
    name=meta['name']; volume=name+'-keys'; relay=name+'-relay'
    labels=['--label','radik.world='+name,'--label','radik.selfserve='+job]
    conf={'name':name}
    vol=object_info('volume',volume);check_owned(vol,name,job,'volume')
    if vol is None:
        docker('volume','create',*labels,volume)
    present=object_info('container',relay);check_owned(present,name,job,'container')
    if present is None:
        # A fresh volume, owned by this job, keeps its SSH host key after a process restart.
        script='set -eu; test -s /enrollment/host_key || /usr/bin/ssh-keygen -q -t ed25519 -N "" -C radik-room -f /enrollment/host_key; touch /enrollment/guest.pub /enrollment/merchant.pub'
        docker('run','--rm','--network','none','--mount',host.enrollment_volume(conf),'--entrypoint','/bin/sh',host.RELAY,'-c',script)
        class Local:
            def docker(self, *a, **kw): return docker(*a,**kw)
        host.config_file(Local(),conf,{'sshd_config':(HERE/'sshd_online.conf').read_text()})
        sock=SOCKETS/job
        if not sock.is_dir() or sock.resolve()!=sock:
            raise ValueError('missing_shared_directory_mount')
        portsfile=folder/'relay-ports.json'
        if not portsfile.exists():
            save(portsfile,host.free_ports(2))
        hostport,guestport=host.read(portsfile)
        docker('run','-d','--init','--restart','unless-stopped','--name',relay,*labels,'--memory','128m','--pids-limit','96','--cpus','0.5',
               '--mount',host.enrollment_volume(conf,True),'--mount',f'type=bind,src={sock},dst=/radik-directory,readonly',
               '-p',f'127.0.0.1:{hostport}:2222','-p',f'127.0.0.1:{guestport}:2223','--entrypoint','python',host.RELAY,
               '-I','-B','-c',(HERE/'room_worker_proxy.py').read_text())
    elif not present['State']['Running']:
        docker('start',relay)
    # Proxy/container assignment stays fixed and is never accepted from the lobby.
    keys=docker('exec',relay,'cat','/enrollment/host_key.pub').decode()
    ports={}
    for kind,port in [('host',2222),('guest',2223)]:
        match=re.fullmatch(r'127\.0\.0\.1:(\d+)',docker('port',relay,f'{port}/tcp').decode().strip())
        if not match:raise ValueError('relay_not_loopback')
        ports[kind]=int(match[1])
    return ports,host.public_key(' '.join(keys.split()[:2]))

def room_identity(folder, name, job):
    home=room_admin.BASE/name
    account='rfr'+name[8:]
    auth=room_admin.SELF_KEYS/account
    intent=folder/'account-intent.json'
    reference={'job':job,'name':name}
    if not intent.exists():
        if home.exists():
            # An installation from a prior worker can be resumed only with its exact durable marker.
            owned_room(name,job)
        else:
            try:pwd.getpwnam(account)
            except KeyError:pass
            else:raise ValueError('account_name_in_use')
            if auth.exists():raise ValueError('account_key_in_use')
        save(intent,reference)
    elif host.read(intent)!=reference:
        raise ValueError('account_intent_changed')
    if home.exists():
        if (home/'.selfserve-job').exists():
            owned_room(name,job)
        else:
            # Crash between the privileged mkdir and marker write. Only an empty pristine
            # reservation can be reset, never an account, another marker or pre-existing files.
            if (home.resolve()!=home or home.stat().st_uid!=0 or home.stat().st_mode&0o022 or auth.exists()):
                raise ValueError('unattributed_room_home')
            try:pwd.getpwnam(account)
            except KeyError:pass
            else:raise ValueError('unattributed_room_account')
            home.rmdir()
    return home


def retire_owned_account(home, name, job):
    if owned_room(name,job)!=home:raise ValueError('room_account_owner')
    account='rfr'+name[8:]
    try:user=pwd.getpwnam(account)
    except KeyError:user=None
    if user is not None:
        if user.pw_uid<100 or user.pw_dir!=str(home) or account not in grp.getgrnam(room_admin.SELF_GROUP).gr_mem:
            raise ValueError('room_account_changed')
        run(['/usr/bin/pkill','-TERM','-u',str(user.pw_uid)],check=False)
        run(['/usr/sbin/userdel',account])
    (room_admin.SELF_KEYS/account).unlink(missing_ok=True)
    shutil.rmtree(home)


def configure(folder, meta, job, address, port, host_key):
    name=meta['name']
    directory=shared('init',job)
    if directory.get('role')!='drs' or not re.fullmatch(r'portable:[0-9a-f]{32}',directory.get('run_id','')):
        raise ValueError('shared_identity')
    pins=folder/'directory.json'
    if pins.exists() and host.read(pins)!=directory:raise ValueError('shared_directory_changed')
    if not pins.exists(): save(pins,directory)
    ports,relay_key=prep_relay(folder,meta,job)
    conf=dict(world=directory['run_id'],directory=directory,players=dict(zip('ABC',meta['players'])),
              end=meta['end'],join=meta['join'],host_port=ports['host'],guest_port=ports['guest'],relay_key=relay_key)
    home=room_identity(folder,name,job)
    if home.exists() and (not (home/'state/room.sqlite').is_file() or not (room_admin.SELF_KEYS/('rfr'+name[8:])).is_file()):
        if (folder/'round.json').exists() or (RESULTS/(job+'.json')).exists():
            raise ValueError('cannot_reset_an_admitted_room')
        # A crash in account initialization, before any invitation was committed.
        retire_owned_account(home,name,job)
    if not home.exists():
        code=(HERE/'room_service.py').read_text()
        admin(name,'init',selfserve=True,job=job,config=conf,service=code,service_sha256=host.sha(code.encode()))
    actual=host.read(home/'config.json')
    if actual!={**conf,'state':str(home/'state')} or not (home/'state/room.sqlite').is_file():
        raise ValueError('room_state_incomplete')
    if not (room_admin.SELF_KEYS/('rfr'+name[8:])).is_file():
        raise ValueError('room_player_credentials_missing')
    confpath=folder/'round.json'
    if confpath.exists() and host.read(confpath)!=conf:raise ValueError('room_changed')
    if not confpath.exists():save(confpath,conf)
    invitations=[dict(version='green.field_invite.v1',room=name,world=conf['world'],player=label,key=p['key'],
                      host=address,port=port,host_key=host_key,join=meta['join'],end=meta['end'])
                 for label,p in conf['players'].items()]
    publish_result(job,dict(state='ready',invitations=invitations))
    save(folder/'prepared.json',True)

def advance(folder, meta, job):
    name=meta['name'];status=admin(name,'status')
    if status['closed']:
        return False
    conf=host.read(folder/'round.json'); claims=status['claims']
    if len(claims)<3 and time.time()>=conf['join']:
        return False
    if len(claims)==3:
        by={r:host.public_key(k) for _,r,k in claims}
        if set(by)!={'customer','bank','pizzeria'} or len(set(by.values()))!=3:
            raise ValueError('invalid_seats')
        marker=folder/'relay-keys.json'
        if not marker.exists():
            class Local:
                def docker(self,*a,**kw):return docker(*a,**kw)
            prefix='restrict,port-forwarding,permitopen="127.0.0.1:29443",'
            host.config_file(Local(),{'name':name},{
                'merchant.pub':prefix+'permitlisten="127.0.0.1:29444",permitlisten="127.0.0.1:29446" '+by['pizzeria']+'\n'+prefix+'permitlisten="127.0.0.1:29445" '+by['bank']+'\n',
                'guest.pub':'restrict,port-forwarding '+by['customer']+'\n'})
            admin(name,'relay.ready')
            save(marker,by)
        elif host.read(marker)!=by:raise ValueError('seat_bindings_changed')
    exports=status['peers']
    names={'customer','bank','kitchen','merchant'}
    if set(exports)==names:
        # These rows are populated independently of the single merchant-controlled
        # membership document. The room receiver restricts each export to its authenticated seat.
        if len(claims)!=3 or (not (folder/'relay-keys.json').exists()):
            raise ValueError('missing_authenticated_claims')
        if exports['merchant']['directory']!=conf['directory']:
            raise ValueError('different_merchant_directory')
        peers={role:exports[role] for role in ('customer','bank','kitchen')}
        peers['pizzeria']=exports['merchant']['merchant']
        for role,peer in peers.items():
            if peer['role']!=role or peer['run_id']!=conf['world']:
                raise ValueError('wrong_authenticated_peer')
        build=host.sha((HERE.parent/'Mac_client/candidate/BUILD.json').read_bytes())
        anchor=dict(tenant=job,build=build,until=conf['end'],peers=dict(peers,drs=conf['directory']))
        anchor_hash=host.sha(host.canonical(anchor))
        marker=folder/'authenticated-peers.json'
        if not marker.exists():
            response=shared('pin',job,'--build',build,'--field-end',str(conf['end']),data=host.canonical(peers))
            if response!={'pinned':True,'sha256':anchor_hash}:raise ValueError('directory_export_pin')
            save(marker,anchor_hash)
        elif host.read(marker)!=anchor_hash:raise ValueError('different_authenticated_peers')
        membership=status['membership']
        if membership:
            roster=membership['roster']
            if roster['peers']!=anchor['peers'] or roster['source_build']!=build or roster['run_id']!=conf['world']:
                raise ValueError('roster_must_match_authenticated_owner_exports')
            pin=host.sha(host.canonical(roster));raw=host.canonical(membership)
            proof=dict(sha256=pin,admission_sha256=host.sha(raw),anchor_sha256=anchor_hash)
            marker=folder/'enrolled.json'
            if marker.exists():
                if host.read(marker)!=proof:raise ValueError('different_enrollment_evidence')
            else:
                receipt=shared('enroll',job,'--build',build,'--field-end',str(conf['end']),'--sha256',pin,data=raw)
                if receipt!={'ready':True,'admission_sha256':proof['admission_sha256'],'anchor_sha256':anchor_hash}:
                    raise ValueError('shared_grant_not_ready')
                admin(name,'directory.ready')
                save(marker,proof)
    elif status['membership']:
        raise ValueError('membership_without_authenticated_exports')
    return True

def owned_room(name, job):
    home=room_admin.BASE/name
    if not home.exists():
        return None
    marker=home/'.selfserve-job'
    if (home.resolve()!=home or home.stat().st_uid!=0 or not marker.is_file() or marker.is_symlink()
            or marker.stat().st_uid!=0 or marker.read_text()!=job):
        raise ValueError('different_room_owner')
    return home

def close(folder, meta, job, now):
    name=meta['name']
    if not WORLD_RE.fullmatch(name):raise ValueError('invalid_worker_world')
    marker=folder/'closing.json'
    if not marker.exists():save(marker,now)
    result=RESULTS/(job+'.json')
    if not result.exists() or host.read(result)!={'state':'closed'}:
        publish_result(job,{'state':'closed'})
    try:
        home=owned_room(name,job)
    except ValueError:
        # Clean up a crash between mkdir and ownership marker if and only if
        # the recorded pre-existing state allows us to prove this reservation.
        if (folder/'account-intent.json').exists():
            try:room_identity(folder,name,job)
            except (ValueError,OSError):pass
        home=None
    account='rfr'+name[8:]
    auth=room_admin.SELF_KEYS/account
    if home and auth.is_file():
        try:
            if (home/'state/room.sqlite').is_file() and (home/'config.json').is_file():
                admin(name,'close')
        finally:
            auth.unlink(missing_ok=True)
    # Revoke local routing even while the shared directory is unavailable.
    for typ,resource in [('container',name+'-relay'),('volume',name+'-keys')]:
        info=object_info(typ,resource);check_owned(info,name,job,typ)
        if info:
            docker(typ,'rm',*(['-f'] if typ=='container' else []),resource)
    if now < host.read(marker)+15:
        return
    if home:
        retire_owned_account(home,name,job)
    if not (folder/'shared-closed.json').exists():
        response=shared('close',job)
        save(folder/'shared-closed.json',response)
    save(folder/'closed.json',now)

def tick(address,port,host_key,now):
    # Worker state, root-owned and capped, is authoritative after a job is accepted.
    dirs=sorted(WORLDS.iterdir())
    active=[];hourly=0
    for folder in dirs:
        if not JOB_RE.fullmatch(folder.name) or not folder.is_dir() or folder.is_symlink():continue
        meta_path=folder/'meta.json'
        if not meta_path.exists():
            # Crash after mkdir and before the first atomic input write. No side effects yet.
            temporary=folder/'.meta.json.tmp'
            if set(folder.iterdir())=={temporary} and temporary.is_file() and not temporary.is_symlink():
                temporary.unlink()
            if not list(folder.iterdir()):folder.rmdir()
            continue
        meta=host.read(meta_path);job=folder.name
        if meta['created']>now-3600:hourly+=1
        if (folder/'closed.json').exists():
            if now-host.read(folder/'closed.json')>86400 and not (JOBS/(job+'.json')).exists():
                (RESULTS/(job+'.json')).unlink(missing_ok=True)
                shutil.rmtree(folder)
            continue
        active.append(job)
        try:
            if now>=meta['end'] or (folder/'closing.json').exists():
                close(folder,meta,job,now)
            elif not (folder/'prepared.json').exists():
                if now>meta['create_deadline']:
                    close(folder,meta,job,now)
                else:
                    configure(folder,meta,job,address,port,host_key)
            elif not advance(folder,meta,job):
                close(folder,meta,job,now)
            (folder/'fault-since.json').unlink(missing_ok=True)
        except (ValueError,KeyError,TypeError,RuntimeError,OSError,subprocess.TimeoutExpired) as e:
            # Keep the first failure for diagnostics. A different action cannot inherit authority
            # from a malformed signed roster; bounded transient failures also end public access.
            fault=folder/'fault-since.json'
            if not fault.exists():save(fault,now)
            if not (folder/'error.json').exists():
                save(folder/'error.json',{'stage':'reconcile','error_type':type(e).__name__,'at':now})
                print('Room reconciliation deferred:',job,type(e).__name__,flush=True)
            if (folder/'prepared.json').exists() and not (folder/'closing.json').exists():
                if isinstance(e,(ValueError,KeyError,TypeError)) or now-host.read(fault)>=90:
                    publish_result(job,{'state':'closed'})
                    save(folder/'closing.json',now)

    # Tombstones for overloaded jobs do not allocate game resources and expire once
    # the lobby has acknowledged closure; the normal per-room retention is separate.
    for path in RESULTS.glob('*.json'):
        if not JOB_RE.fullmatch(path.stem) or (WORLDS/path.stem).exists():continue
        if not (JOBS/path.name).exists() and now-path.stat().st_mtime>86400:path.unlink()
    available=LIMIT-len(active)
    scans=0
    with os.scandir(JOBS) as entries:
        for item in entries:
            if scans>=512:break
            scans+=1;path=Path(item.path)
            if not JOB_RE.fullmatch(path.stem) or path.suffix!='.json':continue
            folder=WORLDS/path.stem
            if folder.exists() or (RESULTS/(path.stem+'.json')).exists():continue
            try:players=safe_job(path,now)
            except (ValueError,KeyError,TypeError,OSError):continue
            if available<=0 or hourly>=12:
                # A legitimate full three-person group can wait briefly for a slot.
                # It receives a terminal result instead of spending its whole join window in queue.
                try:age=now-path.stat(follow_symlinks=False).st_mtime
                except FileNotFoundError:continue
                if age>=90:publish_result(path.stem,{'state':'closed'})
                continue
            folder.mkdir(mode=0o700)
            meta=dict(players=players,name='radik21-'+secrets.token_hex(8),created=now,
                      create_deadline=min(now+180,now+JOIN_TIME),join=now+JOIN_TIME,end=now+ROOM_TIME)
            save(folder/'meta.json',meta);available-=1;hourly+=1

def main():
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    ap.add_argument('--public-address',required=True)
    ap.add_argument('--port',type=int,default=2443)
    args=ap.parse_args()
    ip=ipaddress.IPv4Address(args.public_address)
    if str(ip)!=args.public_address or not ip.is_global or ip.is_multicast or not 1<=args.port<=65535 or args.port==22:
        raise SystemExit('dedicated_public_player_endpoint_required')
    if os.geteuid()!=0:raise SystemExit('requires_local_worker_service')
    host_key=host.read_public(Path('/etc/ssh/ssh_host_ed25519_key.pub'))
    for folder in (BASE,WORLDS,RESULTS,room_admin.SELF_KEYS):
        if folder.resolve()!=folder or not folder.is_dir() or folder.stat().st_uid!=0 or folder.stat().st_mode&0o022:
            raise SystemExit('private_worker_directory_required')
    with (BASE/'.worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            tick(str(ip),args.port,host_key,int(time.time()))
            time.sleep(1.5)

if __name__ == '__main__':
    main()
