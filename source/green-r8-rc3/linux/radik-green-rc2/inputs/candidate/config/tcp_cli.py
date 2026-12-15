"""Independent source-admitted loopback roles and public owner provisioning."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import socket
import sys
import time
import traceback
import uuid
ROOT=Path(__file__).absolute().parent.parent


def raw(path):
    path=Path(path).absolute()
    if path.resolve()!=path or path.is_symlink():raise ValueError('tcp_owned_public_path')
    return path.read_bytes()


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    body=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.pending')
    with temp.open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
    try:os.link(temp,path)
    finally:temp.unlink()
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def prepare(build,root):
    root=root.absolute()
    if root.exists() or root.is_relative_to(ROOT) or root.resolve(strict=False)!=root:raise ValueError('tcp_new_experiment_root')
    root.mkdir(parents=True,mode=0o700)
    for role in ('pizzeria','drs','customer'):(root/role).mkdir(mode=0o700)
    save(root/'experiment.json',dict(version='green.tcp_experiment.v01',run_id='tcpdemo:'+uuid.uuid4().hex,source_build=build.identity))
    return root


def provision(build,root):
    setup=json.loads(raw(root/'experiment.json'));peers={}
    for role in ('pizzeria','drs','customer'):
        item=json.loads(raw(root/role/'public_identity.json'))
        if item['role']!=role or item['source_build']!=build.identity or item['run_id']!=setup['run_id']:
            raise ValueError('tcp_owner_public_provision_identity')
        peers[role]=item
    value=dict(version='green.loopback_tcp_peers.v01',run_id=setup['run_id'],source_build=build.identity,peers=peers)
    for role in peers:save(root/role/'public_peers.json',value)
    save(root/'provision_receipt.json',dict(version='green.tcp_public_provision_receipt.v01',source_build=build.identity,
        config_sha256=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        public_only=True,peer_roles=list(peers)))
    return value


def control(root,role,operation):
    if role not in ('pizzeria','drs','customer') or operation not in ('STOP','PUBLISH_REVISION_2') or operation=='PUBLISH_REVISION_2' and role!='pizzeria':
        raise ValueError('tcp_owner_control_scope')
    identity=json.loads(raw(root/role/'public_identity.json'))
    save(root/role/('owner_stop.json' if operation=='STOP' else 'owner_publish_next.json'),dict(instance=identity['instance'],op=operation))


def role_main(build,root,role,controlled=False):
    from config import menu_cli
    from app.tcp_boundary import Network,fence
    folder=(root/role).absolute();setup=json.loads(raw(root/'experiment.json'))
    if not folder.is_dir() or folder.resolve()!=folder or folder.is_relative_to(ROOT):raise ValueError('tcp_independent_role_store')
    network=Network();fence(folder,{0,1,2},network);menu_cli.install_native(build)
    from app import tcp_menu as m,tcp_transport as t,tcp_services as services
    c=m.c;roots=dict(pizzeria=m.ROOT_A,customer=m.ROOT_B,drs=services.DRS_ROOT)
    lock=os.open(folder/'service_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cap=c.crypto.generate_root_signer_capability_v01(root_id=roots[role]);keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    public=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys);listener=None
    try:
        if role!='customer':
            listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM);listener.bind(('127.0.0.1',0));listener.listen(8)
            address=dict(host='127.0.0.1',port=listener.getsockname()[1])
        else:address=None
        identity=dict(version='green.tcp_participant.v01',role=role,root=roots[role],process_id=os.getpid(),
            instance='tcpinstance:'+uuid.uuid4().hex,public_keys=public,endpoint=address,run_id=setup['run_id'],source_build=build.identity)
        save(folder/'public_identity.json',identity)
        # Public owner provisioning is an administrative input, not a business
        # payload or a pipe/transport between participants. No wait deadline.
        while not(folder/'public_peers.json').exists():
            if (folder/'owner_stop.json').exists():
                if listener:listener.close();listener=None
                m._save(folder/'closure.json',dict(status='CLOSED_BEFORE_PROVISION',process_id=os.getpid(),native_work=0));return 0
            time.sleep(0.1)
        config=c.decode(raw(folder/'public_peers.json'));c.shape(config,('version','run_id','source_build','peers'))
        c.require(config['version']=='green.loopback_tcp_peers.v01' and config['run_id']==setup['run_id']
            and config['source_build']==build.identity and set(config['peers'])==set(roots)
            and config['peers'][role]==identity,'tcp_fresh_owner_public_binding')
        for name,peer in config['peers'].items():
            c.require(peer['role']==name and peer['root']==roots[name] and c.keyset(peer['public_keys']).root_ids==(roots[name],)
                and peer['run_id']==setup['run_id'] and peer['source_build']==build.identity,'tcp_peer_root_scope')
            if name!='customer':t.endpoint(peer['endpoint'])
            else:c.require(peer['endpoint'] is None,'tcp_customer_outbound_identity')
        network.connects={t.endpoint(config['peers'][name]['endpoint']) for name in ('drs','pizzeria') if name!=role}
        context=t.Context(folder,config,identity);policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))
        now=int(time.time());grant=dict(version='green.tcp_menu_scope.v01',root=roots[role],process_id=os.getpid(),
            run_id=setup['run_id'],policy=policy,contexts=m.contexts(),key_id=cap.key_id,source_build=build.identity,
            menu_work_source_sha256=json.loads(build.manifest_bytes)['pins']['app/game_menu_work.py'],
            public_config_sha256=context.sha,transport_scope='owner:tcp_menu05:loopback_tcp',issued_at=now,valid_until=now+300,
            provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
        m._save(folder/'grant.json',grant);m.bind_owner_scope(folder,grant)
        if role=='drs':
            m._save(folder/'ready.json',dict(role=role,process_id=os.getpid(),endpoint=address))
            result=services.discovery(listener,context,cap,keys)
        elif role=='pizzeria':
            scenario=dict(revisions=[dict(item='margherita',revision=n,currency='GAME_EUR',unit_price_minor=price,
                bank_root='root:radik:game_bank') for n,price in ((1,1200),(2,1500))])
            m._save(folder/'scenario.json',scenario)
            def publisher_event(label,value):
                m._save(folder/'events'/(str(time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
                if label=='source_published':save(folder/('source_published_'+str(value['revision'])+'.json'),value)
            owner=m.Producer(folder,cap,keys,scenario,publisher_event)
            owner.discovery=t.DiscoveryClient(context,cap,keys,'pizzeria')
            try:owner.serve(t.GateServer(listener,context),dict(own_policy=policy['producer'],requester_policy=policy['recipient'],
                peer_keys=config['peers']['customer']['public_keys'],contexts=m.contexts()),1)
            except t.OwnerStopped:pass
            result=dict(status='CLOSED_BY_PUBLISHER_OWNER',process_id=os.getpid(),source_revisions=list(owner.sources),
                native_work=len(owner.sources),provider_calls=0,orders=0,payments=0)
            m._save(folder/'result.json',result)
        else:
            owner=services.Customer(build,folder,cap,keys,context)
            if controlled:
                while not(folder/'fetch_first.json').exists():
                    if (folder/'owner_stop.json').exists():
                        c.require(c.decode(raw(folder/'owner_stop.json'))==dict(instance=identity['instance'],op='STOP'),
                            'tcp_controlled_customer_owner_stop')
                        m._save(folder/'closure.json',dict(status='CLOSED_BEFORE_FIRST_OWNER_ACTION',process_id=os.getpid(),
                            provider_calls=0,orders=0,payments=0));return 0
                    time.sleep(0.1)
                owner.fetch();save(folder/'first_draft_ready.json',dict(ready=True))
                stopped=False
                while not(folder/'fetch_next.json').exists():
                    if (folder/'owner_stop.json').exists():
                        c.require(c.decode(raw(folder/'owner_stop.json'))==dict(instance=identity['instance'],op='STOP'),
                            'tcp_controlled_customer_owner_stop');stopped=True;break
                    time.sleep(0.1)
                if not stopped:owner.fetch()
                result=dict(status='CLOSED_CONTROLLED_CUSTOMER_BY_OWNER' if stopped else 'CLOSED_CONTROLLED_TCP_CUSTOMER')
            else:owner.browser();result=dict(status='CLOSED_GREEN_TCP_CUSTOMER')
        if listener:listener.close();listener=None
        m._save(folder/'closure.json',dict(status=result['status'],process_id=os.getpid(),listener_closed=True,
            process_scope_ended_on_return=True,provider_calls=0,orders=0,payments=0))
        return 0
    finally:
        if listener:listener.close()
        os.close(lock)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--role',choices=('pizzeria','drs','customer'))
    parser.add_argument('--experiment',type=Path);parser.add_argument('--prepare',type=Path);parser.add_argument('--provision',action='store_true')
    parser.add_argument('--control',choices=('STOP','PUBLISH_REVISION_2'));parser.add_argument('--target',choices=('pizzeria','drs'))
    parser.add_argument('--controlled',action='store_true');parser.add_argument('--demo',type=Path);parser.add_argument('--read',type=Path)
    args=parser.parse_args();entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='tcp_source_entry')
    build=entry['admit_sources']();entry['enter_environment'](build)
    if args.prepare:prepare(build,args.prepare);return 0
    if args.demo:
        from app.tcp_supervisor import run
        return run(build,args.demo,controlled=args.controlled)
    if args.read:
        from app.tcp_readback import run
        print(json.dumps(run(build,args.read),sort_keys=True));return 0
    root=args.experiment.absolute()
    if args.provision:provision(build,root);return 0
    if args.control:control(root,args.target,args.control);return 0
    if args.role:return role_main(build,root,args.role,args.controlled)
    parser.error('select a role or explicit owner operation')


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,
            code=error.args[0] if type(error) is ValueError and error.args else None,errno=getattr(error,'errno',None),
            filename=None if not getattr(error,'filename',None) else Path(error.filename).name,
            stack=[dict(file=Path(x.filename).name,line=x.lineno,function=x.name) for x in traceback.extract_tb(error.__traceback__)]),sort_keys=True),file=sys.stderr)
        raise SystemExit(1)
