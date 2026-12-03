"""Operator of an isolated game directory and role relay over a pinned VPS connection."""
import argparse
import base64
import contextlib
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import signal
import socket
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
# Linux/arm64 image config digests selected from the frozen 20.1 OCI indexes.
DONOR = 'sha256:af42e2f0d43ef413d313a7923ce4903e6d194e893eae69d01c52d02f72dda4df'
RELAY = 'sha256:c8f32f1320ccdc15db180f5010ddd7946d40e74ad761f50416d7235d2c4e97be'


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, obj):
    with path.open('xb') as f:
        f.write(canonical(obj))
        f.flush()
        os.fsync(f.fileno())


def read(path):
    return json.loads(path.read_bytes())


def public_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', value):
        raise ValueError('expected_ed25519_public_key')
    wire = base64.b64decode(value.split()[1], validate=True)
    if len(wire) != 51 or not wire.startswith(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'):
        raise ValueError('invalid_ed25519_key_encoding')
    return value


def local_key(root, name):
    key = root / name
    subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                    'radik-world-transport', '-f', str(key)], check=True)
    return key


def read_public(source):
    return public_key(' '.join(source.read_text().split()[:2]))


class Server:
    def __init__(self, cfg):
        address = str(ipaddress.IPv4Address(cfg['address']))
        port = cfg.get('port', 22)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('invalid_vps_port')
        user = cfg['user']
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,30}', user):
            raise ValueError('invalid_operator_name')
        identity = Path(cfg['identity']).expanduser().resolve(strict=True)
        known = Path(cfg['known_hosts']).expanduser().resolve(strict=True)
        pin = cfg['fingerprint']
        hostname = address if port == 22 else f'[{address}]:{port}'
        result = subprocess.run(['/usr/bin/ssh-keygen','-F',hostname,'-f',str(known)], capture_output=True, check=True)
        pins = subprocess.run(['/usr/bin/ssh-keygen','-lf','-'],input=result.stdout,capture_output=True,check=True)
        if {r.split()[1] for r in pins.stdout.decode().splitlines() if r.endswith('(ED25519)')} != {pin}:
            raise ValueError('operator_vps_host_fingerprint_mismatch')
        self.address = address
        self.target = user+'@'+address
        self.options = ['/usr/bin/ssh','-4','-F','/dev/null','-T','-i',str(identity),'-p',str(port),
                        '-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','IdentityAgent=none',
                        '-o','PreferredAuthentications=publickey','-o','StrictHostKeyChecking=yes',
                        '-o','HostKeyAlgorithms=ssh-ed25519','-o','GlobalKnownHostsFile=/dev/null',
                        '-o','UserKnownHostsFile='+json.dumps(str(known)),'-o','UpdateHostKeys=no',
                        '-o','ConnectTimeout=8','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3']

    def run(self, args, *, data=None):
        cmd = self.options+[self.target, shlex.join(args)]
        proc = subprocess.run(cmd,input=data or b'',stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        if proc.returncode:
            message = proc.stderr.decode(errors='replace')[-1200:]
            raise RuntimeError(f'operator command {args[0]} failed ({proc.returncode}): {message}')
        return proc.stdout

    def docker(self, *args, data=None):
        return self.run(['docker',*args],data=data)


def ensure_images(server):
    for handle, expected in [('radik-network18-drs:lab',DONOR), ('radik-network18-relay:lab',RELAY)]:
        observed = server.docker('image','inspect','--format','{{.Id}} {{.Os}}/{{.Architecture}}',handle).decode().strip()
        if observed != expected+' linux/arm64':
            raise ValueError('pinned_donor_image_unavailable')
    source = HERE.parent/'linux-drs'
    inv = (source/'service-inventory.json').read_bytes()
    for name, expected in json.loads(inv).items():
        item = (source/name).resolve(strict=True)
        if not item.is_relative_to(source) or sha(item.read_bytes()) != expected:
            raise ValueError('directory_source_inventory_mismatch')
    tag = 'radik-online-drs:'+sha(inv)[:32]
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload,mode='w') as tar:
        inputs = {'Dockerfile':b'FROM radik-network18-drs:lab\nCOPY service.py service-inventory.json /srv/drs/\n',
                  'service.py':(source/'service.py').read_bytes(),'service-inventory.json':inv}
        if 'shared.py' in json.loads(inv):
            inputs['shared.py']=(source/'shared.py').read_bytes()
            inputs['Dockerfile']+=b'COPY shared.py /srv/drs/\n'
        for name, value in inputs.items():
            header = tarfile.TarInfo(name)
            header.size = len(value)
            tar.addfile(header,io.BytesIO(value))
    server.docker('build','--network','none','--pull=false','-q','-t',tag,'-',data=payload.getvalue())
    image = server.docker('image','inspect','--format','{{.Id}}',tag).decode().strip()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',image):
        raise ValueError('directory_image_build')
    return image


def free_ports(count):
    with contextlib.ExitStack() as stack:
        listeners = [stack.enter_context(socket.socket()) for _ in range(count)]
        for listener in listeners:
            listener.bind(('127.0.0.1',0))
        return [s.getsockname()[1] for s in listeners]


def base(c):
    return ['--read-only','--security-opt','no-new-privileges','--cap-drop','ALL',
            '--label','radik.world='+c['name'],'--mount','type=volume,src='+c['name']+'-drs,dst=/state']


def directory(server,c,*args,data=None):
    return server.docker('run','--rm','-i','--network','none',*base(c),c['image'],*args,data=data)


def enrollment_volume(c, readonly=False):
    return 'type=volume,src='+c['name']+'-keys,dst=/enrollment'+(',readonly' if readonly else '')


def init(root,config,*,field=False):
    if any(root.iterdir()):
        raise ValueError('fresh_operator_folder_required')
    cfg=read(Path(config).expanduser().resolve(strict=True))
    server=Server(cfg)
    image=ensure_images(server)
    named='radik21-'+secrets.token_hex(8)
    host_port,guest_port,pizza,bank,kitchen = free_ports(5)
    c={'name':named,'vps':True,'image':image,'ports':{'directory':29443,'pizzeria':pizza,'bank':bank,'kitchen':kitchen},
       'host_port':host_port,'guest_port':guest_port}
    put(root/'operator-vps.json',cfg)
    put(root/'setup.json',c)
    for suffix in ['-drs','-keys']:
        server.docker('volume','create','--label','radik.world='+named,named+suffix)
    directory(server,c,'init','--port','29443')
    exported=server.docker('run','--rm','--network','none',*base(c),'--entrypoint','cat',image,'/state/world/PUBLIC.json')
    public=json.loads(exported)
    if public['source_build'] != sha((HERE.parent/'linux-drs/service-inventory.json').read_bytes()):
        raise ValueError('actual_directory_inventory_changed')
    put(root/'directory-public.json',public)
    server.docker('run','--rm','--network','none','--mount',enrollment_volume(c),'--entrypoint','/usr/bin/ssh-keygen',RELAY,
                  '-q','-t','ed25519','-N','','-C','radik-world-relay','-f','/enrollment/host_key')
    hostpub=server.docker('run','--rm','--network','none','--mount',enrollment_volume(c,True),'--entrypoint','cat',RELAY,
                          '/enrollment/host_key.pub').decode()
    key=public_key(' '.join(hostpub.split()[:2]))
    (root/'host_key.pub').write_text(key+'\n')
    (root/'known_hosts').write_text('radik-online-world '+key+'\n')
    if not field:
        for name in ('merchant','bank'):
            local_key(root,name)
    put(root/'online-host-setup.json',{'version':'green.online_host_setup.v01','directory':public,
                                      'ports':{k:v for k,v in c['ports'].items() if k!='directory'}})
    return c


def config_file(server,c,files):
    # Only world-scoped public keys and the reviewed sshd configuration are copied.
    allowed={'merchant.pub','guest.pub','sshd_config'}
    if not set(files)<=allowed: raise ValueError('invalid_enrollment_filename')
    script = 'import json,os,sys; from pathlib import Path\nfor k,v in json.load(sys.stdin).items():\n p=Path("/enrollment")/k; p.write_text(v); os.chmod(p,0o644)\n'
    server.docker('run','-i','--rm','--network','none','--mount',enrollment_volume(c),'--entrypoint','python',RELAY,
                  '-I','-c',script,data=canonical(files))


def register(server,root,c,payload):
    guest,bank=payload['guest'],payload['bank']
    offer=read(root/'guest-offer.json')
    if guest['version']!='green.guest_request.v01' or guest['offer_sha256']!=sha(canonical(offer)) or guest['peer']['role']!='customer' or bank['role']!='bank' or not guest['peer']['run_id']==bank['run_id']==offer['offer']['merchant']['run_id']:
        raise ValueError('wrong_world_registration')
    if (root/'revoked.json').exists() or (root/'registered.json').exists():
        raise ValueError('world_already_registered_or_revoked')
    one = read_public(root/'merchant.pub')
    two = read_public(root/'bank.pub')
    three = public_key(guest['ssh_public'])
    if len({one,two,three})!=3:
        raise ValueError('distinct_role_transport_keys_required')
    prefix='restrict,port-forwarding,permitopen="127.0.0.1:29443",'
    merchant=prefix+'permitlisten="127.0.0.1:29444",permitlisten="127.0.0.1:29446" '+one
    bank_key=prefix+'permitlisten="127.0.0.1:29445" '+two
    config_file(server,c,{'merchant.pub':merchant+'\n'+bank_key+'\n','guest.pub':'restrict,port-forwarding '+three+'\n',
                          'sshd_config':(HERE/'sshd_online.conf').read_text()})
    name=c['name']+'-relay'
    # Override the image entrypoint instead of inheriting its 20.1 local configuration.
    server.docker('run','-d','--init','--name',name,'--label','radik.world='+c['name'],
                  '--mount',enrollment_volume(c,True),'-p','127.0.0.1::2222','-p','127.0.0.1::2223',
                  '--entrypoint','/usr/sbin/sshd',RELAY,'-D','-e','-f','/enrollment/sshd_config')
    ports={}
    for role,service in [('host',2222),('guest',2223)]:
        binding=server.docker('port',name,str(service)+'/tcp').decode().strip()
        match=re.fullmatch(r'127\.0\.0\.1:(\d+)',binding)
        if not match: raise ValueError('relay_must_be_loopback_only')
        ports[role]=int(match.group(1))
    put(root/'relay-bindings.json',ports)
    put(root/'registered.json',guest)
    joins={'customer':guest['peer'],'bank':bank}
    put(root/'issue-peers.json',joins)
    return joins


def wait_listener(proc, port):
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        if proc.poll() is not None:
            raise RuntimeError('transport_process_exited')
        try:
            with socket.create_connection(('127.0.0.1',port),timeout=.3):
                return
        except OSError:
            time.sleep(.1)
    raise TimeoutError('transport_listener_unavailable')


def role_command(root, role, c):
    if role not in ('merchant','bank'):
        raise ValueError('invalid_host_transport_role')
    opts=['/usr/bin/ssh','-4','-F','/dev/null','-nNT','-i',str(root/role),'-p',str(c['host_port'])]
    for opt in ['BatchMode=yes','IdentitiesOnly=yes','IdentityAgent=none','ExitOnForwardFailure=yes',
                'HostKeyAlgorithms=ssh-ed25519','HostKeyAlias=radik-online-world',
                'UserKnownHostsFile='+json.dumps(str(root/'known_hosts')),'GlobalKnownHostsFile=/dev/null',
                'StrictHostKeyChecking=yes','UpdateHostKeys=no','ConnectTimeout=8',
                'ServerAliveInterval=15','ServerAliveCountMax=3','LogLevel=DEBUG1']:
        opts.extend(['-o',opt])
    if role=='merchant':
        opts+=['-L',f"127.0.0.1:{c['ports']['directory']}:127.0.0.1:29443"]
        roles=[('pizzeria',29444),('kitchen',29446)]
    else:
        roles=[('bank',29445)]
    for name,remote in roles:
        opts+=['-R',f"127.0.0.1:{remote}:127.0.0.1:{c['ports'][name]}"]
    return opts+['merchant@127.0.0.1']


def forward(server,root,c):
    if (root/'revoked.json').exists():raise ValueError('world_revoked')
    remote=read(root/'relay-bindings.json')
    cmd=server.options+['-N','-o','ExitOnForwardFailure=yes','-L',f"127.0.0.1:{c['host_port']}:127.0.0.1:{remote['host']}",
                        '-L',f"127.0.0.1:{c['guest_port']}:127.0.0.1:{remote['guest']}",server.target]
    children=[]
    def stop(*_):
        raise KeyboardInterrupt()
    previous=signal.signal(signal.SIGTERM,stop)
    try:
        gateway=subprocess.Popen(cmd,stdin=subprocess.DEVNULL)
        children.append(gateway)
        wait_listener(gateway,c['host_port'])
        wait_listener(gateway,c['guest_port'])
        for role in ('merchant','bank'):
            children.append(subprocess.Popen(role_command(root,role,c),stdin=subprocess.DEVNULL))
        while True:
            if any(child.poll() is not None for child in children):
                if (root/'revoked.json').is_file():
                    receipt=read(root/'revoked.json')
                    peer=read(root/'registered.json')['peer']
                    if (receipt.get('world')==peer['run_id'] and
                            receipt.get('customer')==peer['installation_id'] and
                            receipt.get('transport')=='per-world VPS relay'):
                        return
                raise RuntimeError('world_transport_interrupted')
            time.sleep(.25)
    except KeyboardInterrupt:
        pass
    finally:
        for child in reversed(children):
            if child.poll() is None: child.terminate()
        for child in children:
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        signal.signal(signal.SIGTERM,previous)


def serve(server,root,c,payload,*,field_end=None):
    roster=payload['roster'];guest=read(root/'registered.json')
    if (root/'revoked.json').exists() or roster['peers']['customer']!=guest['peer'] or roster['peers']['drs']!=read(root/'directory-public.json'):
        raise ValueError('enrollment_binding')
    build=sha((HERE.parent/'Mac_client/candidate/BUILD.json').read_bytes())
    if roster['source_build']!=build:raise ValueError('runtime_build_binding')
    pin=sha(canonical(roster))
    duration_args=[] if field_end is None else ['--field-end',str(field_end)]
    directory(server,c,'enroll','--offer','/dev/stdin','--sha256',pin,'--build',build,*duration_args,data=canonical(roster))
    server.docker('run','-d','--init','--name',c['name']+'-directory','--network','container:'+c['name']+'-relay',
                  *base(c),c['image'],'serve')
    deadline=time.monotonic()+15
    while True:
        logs=server.docker('logs',c['name']+'-directory')
        if b'ENROLLED_DIRECTORY_READY' in logs:break
        if time.monotonic()>=deadline: raise TimeoutError('directory_not_ready')
        time.sleep(.1)
    put(root/'invitation.json',payload)
    put(root/'activation-pin.json',pin)
    return pin


def stop_owned(server,c):
    for tail,image in [('-directory',c['image']),('-relay',RELAY)]:
        name=c['name']+tail
        ids=server.docker('ps','-q','--filter','name=^/'+name+'$','--filter','label=radik.world='+c['name']).strip()
        if ids:
            if server.docker('inspect','--format','{{.Image}}',name).decode().strip()!=image:
                raise ValueError('world_image_changed')
            server.docker('stop','-t','3',name)


def op(action,root,payload=None,*,relay_ipv4='127.0.0.1',relay_port=None,vps_config=None):
    if root.resolve()!=root or root.is_symlink() or not root.is_dir() or root.stat().st_uid!=os.getuid():
        raise ValueError('owned_operator_folder_required')
    if action=='init':
        return init(root,vps_config)
    c=read(root/'setup.json')
    if not re.fullmatch('radik21-[0-9a-f]{16}',c['name']):
        raise ValueError('unexpected_world_name')
    server=Server(read(root/'operator-vps.json'))
    if action=='offer':
        if payload['directory']!=read(root/'directory-public.json'):
            raise ValueError('wrong_directory')
        # Default ingress is the owner's local SSH gateway through the authorized admin port.
        if relay_ipv4!='127.0.0.1' or relay_port not in (None,c['guest_port']):
            raise ValueError('external_guest_ingress_requires_enrolled_gateway')
        result=dict(version='green.guest_offer.v01',offer=payload,relay_ipv4=relay_ipv4,guest_port=c['guest_port'],
                    host_key=read_public(root/'host_key.pub'))
        put(root/'guest-offer.json',result)
        return result
    if action=='register':return register(server,root,c,payload)
    if action=='forward':return forward(server,root,c)
    if action=='enroll':return serve(server,root,c,payload)
    if action=='report':return json.loads(directory(server,c,'report'))
    if action=='deliver':
        if (root/'revoked.json').exists():raise ValueError('world_revoked')
        result=dict(membership=read(root/'invitation.json'),instrument=payload)
        put(root/'redeem-guest.json',result)
        return result
    if action=='revoke':
        guest=read(root/'registered.json')['peer']
        if payload!=guest['installation_id']:raise ValueError('wrong_guest')
        receipt={'world':guest['run_id'],'customer':payload,'transport':'per-world VPS relay','at':int(time.time())}
        if not (root/'revoked.json').exists():put(root/'revoked.json',receipt)
        config_file(server,c,{'guest.pub':''})
        stop_owned(server,c)
        return read(root/'revoked.json')
    if action=='close':
        stop_owned(server,c)
        return {'closed':True}
    raise ValueError('unknown_operator_action')
