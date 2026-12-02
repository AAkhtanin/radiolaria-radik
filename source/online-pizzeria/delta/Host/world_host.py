"""Local staging operator for a disposable network-20 directory and scoped relay."""
import argparse
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
DRS = 'sha256:544b5586d78af1782762436862ed8194a6d514a3826023faa078ae7f1be7eae0'
RELAY = 'sha256:16bf1d9e0d712f5f614aa8fd1852ef4391e1af8d5f4677d51cec4ec23316fec7'
ROLES = ('directory','pizzeria','bank','kitchen')


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()


def save(path, value):
    with path.open('xb') as output:
        output.write(raw(value));output.flush();os.fsync(output.fileno())


def read(path):
    return json.loads(path.read_bytes())


def docker(*args, data=None):
    binary=shutil.which('docker') or str(Path.home()/'.docker/bin/docker')
    env={k:v for k,v in os.environ.items() if not k.startswith('DOCKER_')}
    return subprocess.run([binary,'--host','unix://'+str(Path.home()/'.docker/run/docker.sock'),*args],
                input=data,stdout=subprocess.PIPE,env=env,check=True).stdout


def mount(c):
    return 'type=volume,src='+c['name']+',dst=/state'


def directory(c,*args,data=None):
    return docker('run','--rm','-i','--network','none','--read-only','--cap-drop=ALL',
                  '--mount',mount(c),DRS,*args,data=data)


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));return s.getsockname()[1]


def op(action,root,payload=None,*,relay_ipv4='127.0.0.1',relay_port=None,vps_config=None):
    # A fresh operator explicitly selects the hosted backend; subsequent operations
    # stay bound to the same world folder even if the server is offline.
    if vps_config is not None or (root/'operator-vps.json').is_file():
        import importlib.util
        spec=importlib.util.spec_from_file_location('radik_vps_world',HERE/'vps_world.py')
        backend=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(backend)
        return backend.op(action,root,payload,relay_ipv4=relay_ipv4,relay_port=relay_port,vps_config=vps_config)
    if root.resolve()!=root or not root.is_dir() or root.stat().st_uid!=os.getuid():
        raise ValueError('fresh_owned_operator_folder_required')
    world_file=root/'setup.json'
    if action=='init':
        if any(root.iterdir()):raise ValueError('new_operator_folder_required')
        for image in (DRS,RELAY):
            item=json.loads(docker('image','inspect',image))[0]
            if (item['Id'],item['Os'],item['Architecture'])!=(image,'linux','arm64'):
                raise ValueError('local_staging_image_binding')
        ports=set()
        while len(ports)<6:ports.add(port())
        ports=iter(sorted(ports))
        c=dict(name='green20-'+secrets.token_hex(8),ports={r:next(ports) for r in ROLES},
               host_port=next(ports),guest_port=next(ports))
        save(world_file,c)
        for key in ('merchant','host_key'):
            subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(root/key)],check=True)
        host_key=' '.join((root/'host_key.pub').read_text().split()[:2])
        (root/'known_hosts').write_text('green20-host '+host_key+'\n')
        docker('volume','create',c['name'])
        directory(c,'init','--port',str(c['ports']['directory']))
        export=docker('run','--rm','--network','none','--read-only','--mount',mount(c),'--entrypoint','cat',DRS,'/state/world/PUBLIC.json')
        save(root/'directory-public.json',json.loads(export))
        return c
    c=read(world_file)
    if not re.fullmatch('green20-[0-9a-f]{16}',c['name']):raise ValueError('operator_scope')
    name=c['name']
    if action=='offer':
        if payload['directory']!=read(root/'directory-public.json'):raise ValueError('wrong_world')
        address=str(ipaddress.IPv4Address(relay_ipv4))
        if relay_port is not None and not 1024<=relay_port<=65535:raise ValueError('guest_ssh_port')
        result=dict(version='green.guest_offer.v01',offer=payload,relay_ipv4=address,
                    guest_port=relay_port or c['guest_port'],host_key=' '.join((root/'host_key.pub').read_text().split()[:2]))
        save(root/'guest-offer.json',result)
        return result
    if action=='register':
        if (root/'revoked.json').exists():raise ValueError('world_revoked')
        guest=payload['guest'];bank=payload['bank'];offer=read(root/'guest-offer.json')
        if (guest['version']!='green.guest_request.v01' or guest['offer_sha256']!=hashlib.sha256(raw(offer)).hexdigest()
            or guest['peer']['role']!='customer' or bank['role']!='bank'
            or not guest['peer']['run_id']==bank['run_id']==offer['offer']['merchant']['run_id']):
            raise ValueError('guest_request_wrong_world')
        key=guest['ssh_public']
        if not re.fullmatch('ssh-ed25519 [A-Za-z0-9+/]{68}',key) or not base64.b64decode(key.split()[1]).startswith(bytes.fromhex('0000000b')+b'ssh-ed25519'+bytes.fromhex('00000020')):
            raise ValueError('guest_public_key')
        save(root/'registered.json',guest)
        public=root/'relay-enrollment';public.mkdir(mode=0o700)
        shutil.copyfile(root/'host_key',public/'host_key');(public/'host_key').chmod(0o600)
        shutil.copyfile(root/'merchant.pub',public/'merchant.pub')
        (public/'guest.pub').write_text(key+'\n')
        keys='type=volume,src='+name+'-keys,dst=/enrollment'
        docker('volume','create',name+'-keys')
        docker('run','--rm','--network','none','--mount',keys,'--mount','type=bind,src='+str(public)+',dst=/src,readonly',
               '--entrypoint','sh',RELAY,'-ec','install -m 600 /src/host_key /enrollment/host_key; install -m 644 /src/merchant.pub /enrollment/merchant.pub; install -m 644 /src/guest.pub /enrollment/guest.pub')
        docker('run','-d','--init','--name',name+'-ssh','--label','green.world='+name,'--mount',keys+',readonly',
               '--mount','type=bind,src='+str(HERE/'sshd_config')+',dst=/etc/ssh/private_menu.conf,readonly',
               '-p',f"127.0.0.1:{c['host_port']}:2222",'-p',f"127.0.0.1:{c['guest_port']}:2223",RELAY)
        # Only the relay's own startup is observed here. The sale has no wall-clock deadline.
        ready_until=time.monotonic()+15
        try:
            while True:
                state=docker('inspect','--format','{{.State.Running}}',name+'-ssh').strip()
                logs=subprocess.run([shutil.which('docker') or str(Path.home()/'.docker/bin/docker'),'--host',
                    'unix://'+str(Path.home()/'.docker/run/docker.sock'),'logs',name+'-ssh'],capture_output=True,check=True)
                if state!=b'true':raise RuntimeError('relay_failed_to_listen')
                if b'port 2223' in logs.stderr+logs.stdout:break
                if time.monotonic()>=ready_until:raise RuntimeError('relay_socket_readiness_unconfirmed')
                time.sleep(.1)
        except BaseException:
            try:docker('stop',name+'-ssh')
            except Exception as cleanup:print('Secondary relay cleanup:',type(cleanup).__name__,file=sys.stderr)
            raise
        result=dict(customer=guest['peer'],bank=bank)
        save(root/'issue-peers.json',result)
        return result
    if action=='forward':
        if (root/'revoked.json').exists():raise ValueError('world_revoked')
        args=['/usr/bin/ssh','-4','-nNT','-F','/dev/null','-i',str(root/'merchant'),'-o','BatchMode=yes','-o',
              'ExitOnForwardFailure=yes','-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','HostKeyAlias=green20-host',
              '-o','StrictHostKeyChecking=yes','-o','GlobalKnownHostsFile=/dev/null','-o','UserKnownHostsFile='+json.dumps(str(root/'known_hosts'))]
        for index,role in enumerate(ROLES):
            args+=['-R',f"127.0.0.1:{29443+index}:127.0.0.1:{c['ports'][role]}"]
        os.execv(args[0],[*args,'-v','-p',str(c['host_port']),'merchant@127.0.0.1'])
    if action=='enroll':
        roster=payload['roster'];reg=read(root/'registered.json')
        if (root/'revoked.json').exists() or roster['peers']['customer']!=reg['peer'] or roster['peers']['drs']!=read(root/'directory-public.json'):
            raise ValueError('enrollment_binding')
        build=hashlib.sha256((HERE.parent/'Mac_client/candidate/BUILD.json').read_bytes()).hexdigest()
        if roster['source_build']!=build:raise ValueError('source_identity_changed')
        pin=hashlib.sha256(raw(roster)).hexdigest()
        directory(c,'enroll','--offer','/dev/stdin','--sha256',pin,'--build',roster['source_build'],data=raw(roster))
        portnum=c['ports']['directory']
        docker('run','-d','--init','--read-only','--security-opt','no-new-privileges','--cap-drop=ALL',
               '--name',name,'--mount',mount(c),'-p',f'127.0.0.1:{portnum}:{portnum}',DRS,'serve')
        save(root/'invitation.json',payload);save(root/'activation-pin.json',pin)
        return pin
    if action=='deliver':
        result=dict(membership=read(root/'invitation.json'),instrument=payload)
        save(root/'redeem-guest.json',result);return result
    if action=='revoke':
        guest=read(root/'registered.json')
        if payload!=guest['peer']['installation_id']:raise ValueError('wrong_guest_revocation')
        receipt=dict(world=guest['peer']['run_id'],customer=payload,transport='per-world SSH ingress',at=int(time.time()))
        if not (root/'revoked.json').exists():save(root/'revoked.json',receipt)
        keys='type=volume,src='+name+'-keys,dst=/enrollment'
        docker('run','--rm','--network','none','--mount',keys,'--entrypoint','sh',RELAY,'-ec',': > /enrollment/guest.pub')
        docker('stop',name+'-ssh')
        return receipt
    if action=='close':
        for target,image in ((name+'-ssh',RELAY),(name,DRS)):
            if docker('ps','-q','--filter','name=^/'+target+'$').strip():
                if docker('inspect','--format','{{.Image}}',target).decode().strip()!=image:raise ValueError('unexpected_container')
                docker('stop',target)
        return dict(closed=True)
    if action=='report':return json.loads(directory(c,'report'))
    raise ValueError('unknown_operator_action')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('init','offer','register','forward','enroll','deliver','revoke','report','close'))
    parser.add_argument('folder',type=Path);parser.add_argument('files',nargs='*',type=Path)
    parser.add_argument('--relay-ipv4',default='127.0.0.1');parser.add_argument('--relay-port',type=int)
    parser.add_argument('--vps-config',type=Path)
    a=parser.parse_args()
    docs=[read(f) for f in a.files]
    payload=dict(guest=docs[0],bank=docs[1]) if a.action=='register' else docs[0] if docs else None
    if a.action=='revoke':payload=read(a.folder/'registered.json')['peer']['installation_id']
    print(json.dumps(op(a.action,a.folder.resolve(strict=True),payload,relay_ipv4=a.relay_ipv4,relay_port=a.relay_port,vps_config=a.vps_config)))
