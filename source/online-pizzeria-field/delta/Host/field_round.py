"""Prepare three participant invitations and operate only the resources of one round."""
import argparse
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import time
import vps_world as host

HERE=Path(__file__).resolve().parent

def admin(server,folder,action,**extra):
    c=host.read(folder/'setup.json')
    req=dict(name=c['name'],action=action,**extra)
    raw=server.run(['/usr/bin/python3','-I','-B','-c',(HERE/'room_admin.py').read_text()],data=host.canonical(req))
    return json.loads(raw)

def digest_key(server,cfg):
    addr=cfg['address'] if cfg.get('port',22)==22 else '[%s]:%s'%(cfg['address'],cfg['port'])
    rows=subprocess.check_output(['/usr/bin/ssh-keygen','-F',addr,'-f',str(Path(cfg['known_hosts']).expanduser())]).decode().splitlines()
    keys={host.public_key(' '.join(r.split()[1:3])) for r in rows if not r.startswith('#') and r.split()[1]=='ssh-ed25519'}
    if len(keys)!=1:raise ValueError('one_pinned_vps_key')
    return keys.pop()

def enable_relay(server,folder,c):
    host.config_file(server,c,{'merchant.pub':'','guest.pub':'','sshd_config':(HERE/'sshd_online.conf').read_text()})
    name=c['name']+'-relay'
    server.docker('run','-d','--init','--name',name,'--label','radik.world='+c['name'],'--mount',host.enrollment_volume(c,True),
                  '-p','127.0.0.1::2222','-p','127.0.0.1::2223','--entrypoint','/usr/sbin/sshd',host.RELAY,'-D','-e','-f','/enrollment/sshd_config')
    ports={}
    for kind,port in [('host',2222),('guest',2223)]:
        binding=server.docker('port',name,str(port)+'/tcp').decode().strip()
        match=re.fullmatch(r'127\.0\.0\.1:(\d+)',binding)
        if not match:raise ValueError('relay_not_loopback')
        ports[kind]=int(match[1])
    host.put(folder/'relay-bindings.json',ports)
    return ports

def open_room(folder,cfg_file,entries):
    cfg=host.read(cfg_file);server=host.Server(cfg)
    players={}
    for label,(card,source) in zip('ABC',entries):
        record=host.read(Path(card))
        if set(record)!={'version','key'} or record['version']!='green.player_card.v1':raise ValueError('player_card')
        key=host.public_key(record['key'])
        ip=ipaddress.IPv4Address(source)
        if not ip.is_global:raise ValueError('use_guest_public_ipv4')
        players[label]=dict(key=key,ip=str(ip))
    if len(set(x['key'] for x in players.values()))!=3:raise ValueError('distinct_player_keys_required')
    folder.mkdir(mode=0o700,exist_ok=False)
    c=host.init(folder,cfg_file,field=True)
    ports=enable_relay(server,folder,c)
    now=int(time.time());directory=host.read(folder/'directory-public.json');key=digest_key(server,cfg)
    conf=dict(world=directory['run_id'],directory=directory,players=players,end=now+7200,join=now+2400,
              host_port=ports['host'],guest_port=ports['guest'],relay_key=host.read_public(folder/'host_key.pub'))
    code=(HERE/'room_service.py').read_text()
    admin(server,folder,'init',config=conf,service=code,service_sha256=host.sha(code.encode()))
    host.put(folder/'round.json',conf)
    for label,who in players.items():
        host.put(folder/('Player '+label+'.radik-room'),dict(version='green.field_invite.v1',room=c['name'],world=conf['world'],
                 player=label,key=who['key'],host=cfg['address'],port=cfg.get('port',22),host_key=key,join=conf['join'],end=conf['end']))
    print('Give each named player their own .radik-room file. Keep this operator window open.',flush=True)

def enroll_keys(server,folder,c,claims):
    by={r:host.public_key(key) for _,r,key in claims}
    if set(by)!={'pizzeria','bank','customer'} or len(set(by.values()))!=3:raise ValueError('three_distinct_seats')
    prefix='restrict,port-forwarding,permitopen="127.0.0.1:29443",'
    host.config_file(server,c,{'merchant.pub':prefix+'permitlisten="127.0.0.1:29444",permitlisten="127.0.0.1:29446" '+by['pizzeria']+'\n'+prefix+'permitlisten="127.0.0.1:29445" '+by['bank']+'\n','guest.pub':'restrict,port-forwarding '+by['customer']+'\n'})
    host.put(folder/'field-keys-enrolled.json',{'claims':claims})
    admin(server,folder,'relay.ready')

def watch(folder):
    conf=host.read(folder/'round.json');c=host.read(folder/'setup.json')
    server=host.Server(host.read(folder/'operator-vps.json'))
    try:
        while time.time()<conf['end']:
            try:state=admin(server,folder,'status')
            except RuntimeError:
                print('Operator connection unavailable. Preserving this round and checking its status again.',flush=True)
                time.sleep(4);continue
            if state['closed']:break
            if len(state['claims'])==3 and not (folder/'field-keys-enrolled.json').exists():
                enroll_keys(server,folder,c,state['claims']);print('Three scoped routes admitted.',flush=True)
            membership=state['membership']
            if membership and not (folder/'activation-pin.json').exists():
                roster=membership['roster']
                if roster['run_id']!=conf['world'] or membership['invitation']['value']['until']!=conf['end']:raise ValueError('wrong_round')
                exports=state['peers']
                expected=dict(customer=exports['customer'],bank=exports['bank'],kitchen=exports['kitchen'],
                              pizzeria=exports['merchant']['merchant'],drs=conf['directory'])
                if roster['peers']!=expected or membership['invitation']['value']['roles']!={r:host.sha(host.canonical(v)) for r,v in expected.items()}:
                    raise ValueError('roster_must_match_authenticated_owner_exports')
                host.put(folder/'registered.json',{'peer':roster['peers']['customer']})
                host.serve(server,folder,c,membership,field_end=conf['end'])
                admin(server,folder,'directory.ready');print('Signed roster enrolled at the remote directory.',flush=True)
            time.sleep(1)
    finally:
        if (folder/'activation-pin.json').exists() and not (folder/'field-directory-report.json').exists():
            try:host.put(folder/'field-directory-report.json',json.loads(host.directory(server,c,'report')))
            except (ValueError,RuntimeError) as error:print('Directory report unavailable:',type(error).__name__,flush=True)
        try:admin(server,folder,'close')
        finally:host.stop_owned(server,c)

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--vps',type=Path)
    parser.add_argument('--player',nargs=2,action='append',metavar=('PLAYER_CARD','PUBLIC_IPV4'))
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--close',action='store_true');parser.add_argument('--revoke-player',choices=list('ABC'))
    args=parser.parse_args();folder=args.folder.absolute()
    if args.vps:
        if len(args.player or [])!=3:parser.error('Provide three --player entries in A/B/C order.')
        if folder.exists():raise ValueError('fresh_operator_folder_required')
        try:open_room(folder,args.vps,args.player)
        except BaseException:
            if (folder/'setup.json').is_file() and (folder/'operator-vps.json').is_file():
                c=host.read(folder/'setup.json');server=host.Server(host.read(folder/'operator-vps.json'))
                try:admin(server,folder,'close')
                except RuntimeError:pass
                host.stop_owned(server,c)
            raise
    if args.close or args.revoke_player:
        c=host.read(folder/'setup.json');s=host.Server(host.read(folder/'operator-vps.json'))
        try:admin(s,folder,'revoke',person=args.revoke_player) if args.revoke_player else admin(s,folder,'close')
        finally:host.stop_owned(s,c)
        return
    if not args.prepare_only:watch(folder)
if __name__=='__main__':main()
