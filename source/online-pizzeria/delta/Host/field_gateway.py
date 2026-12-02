"""A field guest's local bridge to its own invitation over an allowlisted SSH endpoint.

The outer account's forced command is a byte stream to one loopback-only world
relay. The inner Green SSH identity, mTLS role and signed admission remain required.
"""
import argparse
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import time

import vps_world as host

VERSION = 'green.world_field_access.v01'
REQUEST = 'green.world_field_key.v01'


def check_offer(offer):
    if set(offer) != {'version','world','offer_sha256','vps_ipv4','ssh_port','vps_key','account','local_port','expires'}:
        raise ValueError('unexpected_field_offer_fields')
    expected_user = 'rgw'+offer['world'].removeprefix('radik21-')
    if (offer['version']!=VERSION or not re.fullmatch(r'radik21-[0-9a-f]{16}',offer['world'])
            or offer['account']!=expected_user or not re.fullmatch(r'[0-9a-f]{64}',offer['offer_sha256'])):
        raise ValueError('invalid_field_world')
    for field,minimum in [('ssh_port',1),('local_port',1024)]:
        if type(offer[field]) is not int or not minimum<=offer[field]<=65535:raise ValueError('field_port')
    addr=ipaddress.IPv4Address(offer['vps_ipv4'])
    if str(addr)!=offer['vps_ipv4'] or addr.is_unspecified or addr.is_multicast or addr.is_link_local:
        raise ValueError('field_vps_address')
    host.public_key(offer['vps_key'])
    if type(offer['expires']) is not int or not time.time()<offer['expires']<=time.time()+3601:
        raise ValueError('field_offer_expired')
    return offer


def issue(folder):
    c=host.read(folder/'setup.json');cfg=host.read(folder/'operator-vps.json')
    if not re.fullmatch(r'radik21-[0-9a-f]{16}',c['name']):raise ValueError('owned_world_name')
    server=host.Server(cfg)
    port=cfg.get('port',22)
    address=cfg['address'] if port==22 else f"[{cfg['address']}]:{port}"
    known=subprocess.check_output(['/usr/bin/ssh-keygen','-F',address,'-f',str(Path(cfg['known_hosts']).expanduser())]).decode().splitlines()
    allowed=[row.split()[1:3] for row in known if not row.startswith('#') and len(row.split())>=3 and row.split()[1]=='ssh-ed25519']
    keys={' '.join(k) for k in allowed}
    if len(keys)!=1:raise ValueError('one_pinned_vps_host_key_required')
    inner=host.read(folder/'guest-offer.json')
    offer=check_offer(dict(version=VERSION,world=c['name'],offer_sha256=host.sha(host.canonical(inner)),vps_ipv4=server.address,
                           ssh_port=port,vps_key=keys.pop(),account='rgw'+c['name'][8:],local_port=c['guest_port'],expires=int(time.time())+2400))
    host.put(folder/'field-offer.json',offer)
    return offer


def request(offer, folder):
    check_offer(offer)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid!=os.getuid() or folder.stat().st_mode & 0o077:
        raise ValueError('private_guest_folder_required')
    pin=host.sha(host.canonical(offer))
    key=folder/'field_key'
    if (folder/'field-request.json').is_file():
        req=host.read(folder/'field-request.json')
        if req['field_offer_sha256']!=pin or host.read_public(key.with_suffix('.pub'))!=req['public_key']:
            raise ValueError('different_invitation_in_guest_folder')
        return req
    host.local_key(folder,'field_key')
    (folder/'known_hosts').write_text('radik-field-vps '+offer['vps_key']+'\n')
    public=dict(version=REQUEST,field_offer_sha256=pin,public_key=host.read_public(key.with_suffix('.pub')))
    host.put(folder/'field-request.json',public)
    return public


# Runs on the operator's VPS. Everything writable by the field user is outside
# the SSH configuration; the root-owned directory prevents key replacement.
MANAGE = '''
import json,os,pwd,re,subprocess,sys
from pathlib import Path
d=json.load(sys.stdin)
name=d["name"]
if not re.fullmatch(r"rgw[0-9a-f]{16}",name): raise ValueError("account")
base=Path("/var/lib/radik-field-gateways");home=base/name
if home.resolve()!=home or base.resolve()!=base: raise ValueError("directory")
if not base.exists():
    base.mkdir(mode=0o755);base.chmod(0o755)
if base.stat().st_uid!=0 or base.stat().st_mode & 0o022:raise ValueError("base_permissions")
def run(*cmd):subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
try:owner=pwd.getpwnam(name)
except KeyError:owner=None
if d["action"]=="admit":
    if not os.access("/usr/bin/nc",os.X_OK):raise ValueError("netcat_not_installed")
    if owner is None and not home.exists():
        home.mkdir(mode=0o755);home.chmod(0o755)
        (home/"world").write_text(name)
        run("/usr/sbin/useradd","--system","--no-create-home","--user-group","--home-dir",str(home),"--shell","/bin/sh",name)
        owner=pwd.getpwnam(name)
    if owner is None or owner.pw_dir!=str(home) or owner.pw_shell!="/bin/sh" or home.stat().st_uid!=0 or (home/"world").read_text()!=name:
        raise ValueError("refuse_existing_account")
    ssh=home/".ssh";ssh.mkdir(mode=0o755,exist_ok=True)
    if ssh.is_symlink() or ssh.stat().st_uid!=0 or ssh.stat().st_mode & 0o022:raise ValueError("ssh_directory")
    ssh.chmod(0o755)
    path=ssh/"authorized_keys";body=d["authorized_key"]+"\\n"
    if path.exists():
        if path.is_symlink() or path.read_text()!=body:raise ValueError("refuse_key_replacement")
    else:
        with path.open("x") as f: f.write(body)
        path.chmod(0o644)
elif d["action"]=="revoke":
    if owner is None:sys.exit(0)
    if owner.pw_dir!=str(home) or home.stat().st_uid!=0 or (home/"world").read_text()!=name:raise ValueError("not_our_world")
    (home/".ssh"/"authorized_keys").unlink(missing_ok=True)
    run("/usr/sbin/usermod","--expiredate","1",name)
else:raise ValueError("unknown_action")
'''


def admit(folder, requestfile, source):
    if (folder/'revoked.json').exists() or (folder/'field-revoked.json').exists():raise ValueError('world_revoked')
    cfg=host.read(folder/'operator-vps.json')
    offer=check_offer(host.read(folder/'field-offer.json'))
    req=host.read(requestfile)
    if set(req)!={'version','field_offer_sha256','public_key'} or req['version']!=REQUEST or req['field_offer_sha256']!=host.sha(host.canonical(offer)):
        raise ValueError('field_request_binding')
    if offer['offer_sha256']!=host.sha(host.canonical(host.read(folder/'guest-offer.json'))):
        raise ValueError('inner_offer_changed')
    ip=ipaddress.IPv4Address(source)
    if ip.is_unspecified or ip.is_multicast or ip.is_link_local or ip.is_loopback:raise ValueError('public_guest_ipv4_required')
    port=host.read(folder/'relay-bindings.json')['guest']
    if type(port) is not int or not 1024<=port<=65535:raise ValueError('world_relay_port')
    expiry=datetime.datetime.fromtimestamp(offer['expires'],datetime.timezone.utc).strftime('%Y%m%d%H%M%SZ')
    forced=f'from="{ip}/32",restrict,expiry-time="{expiry}",command="/usr/bin/nc 127.0.0.1 {port}" '
    line=forced+host.public_key(req['public_key'])
    host.Server(cfg).run(['/usr/bin/python3','-I','-c',MANAGE],data=host.canonical({'action':'admit','name':offer['account'],'authorized_key':line}))
    return {'field_key_enrolled':True,'expires':offer['expires'],'source':str(ip)+'/32'}


def remove(folder):
    offer=host.read(folder/'field-offer.json')
    name=offer['account']
    if not re.fullmatch(r'rgw[0-9a-f]{16}',name):raise ValueError('invalid_field_user')
    host.Server(host.read(folder/'operator-vps.json')).run(['/usr/bin/python3','-I','-c',MANAGE],data=host.canonical({'action':'revoke','name':name}))
    if not (folder/'field-revoked.json').exists():
        host.put(folder/'field-revoked.json',{'account':name,'revoked':int(time.time())})
    return {'new_field_logins_disabled':True}


def client_command(offer,folder):
    # No shell and no user-provided command string. The remote account's key
    # accepts one stream to the inner game relay through the forced command.
    command=['/usr/bin/ssh','-4','-F','/dev/null','-T','-i',str(folder/'field_key'),'-p',str(offer['ssh_port'])]
    for option in ['BatchMode=yes','IdentitiesOnly=yes','IdentityAgent=none','StrictHostKeyChecking=yes',
                   'UserKnownHostsFile='+json.dumps(str(folder/'known_hosts')),'HostKeyAlgorithms=ssh-ed25519',
                   'HostKeyAlias=radik-field-vps','GlobalKnownHostsFile=/dev/null','UpdateHostKeys=no',
                   'ConnectTimeout=10','ServerAliveInterval=15','ServerAliveCountMax=2']:
        command+=['-o',option]
    return command+[offer['account']+'@'+offer['vps_ipv4']]


def listen(offer,folder):
    req=request(offer,folder)
    print('Give the operator this public field-key request:',folder/'field-request.json',flush=True)
    print('Request fingerprint:',host.sha(host.canonical(req)),flush=True)
    children=[]
    def stop(*_):
        raise KeyboardInterrupt()
    with socket.create_server(('127.0.0.1',offer['local_port'])) as listener:
        listener.settimeout(1)
        print('Guest gateway is listening locally. Keep this window open until you quit Green.',flush=True)
        for sig in (signal.SIGTERM,signal.SIGHUP):
            signal.signal(sig,stop)
        try:
            while time.time()<offer['expires']:
                children[:]=[p for p in children if p.poll() is None]
                try:stream,_=listener.accept()
                except socket.timeout:continue
                with stream:
                    if len(children)<4:
                        children.append(subprocess.Popen(client_command(offer,folder),stdin=stream,stdout=stream))
        except KeyboardInterrupt:pass
        finally:
            for child in children:
                if child.poll() is None:child.terminate()
            for child in children:
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:child.kill();child.wait()


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    for action in ['offer','admit','revoke']:
        p=commands.add_parser(action);p.add_argument('world',type=Path)
        if action=='admit':p.add_argument('request',type=Path);p.add_argument('guest_public_ipv4')
    p=commands.add_parser('connect');p.add_argument('field_offer',type=Path);p.add_argument('--state',type=Path)
    args=parser.parse_args()
    if args.action=='connect':
        offer=check_offer(host.read(args.field_offer))
        folder=args.state or Path.home()/'Library/Application Support/Radik field access'/offer['world']
        listen(offer,folder);return
    root=args.world.resolve(strict=True)
    if args.action=='offer':result=issue(root)
    elif args.action=='admit':result=admit(root,args.request,args.guest_public_ipv4)
    else:result=remove(root)
    print(json.dumps(result))
if __name__=='__main__': main()
