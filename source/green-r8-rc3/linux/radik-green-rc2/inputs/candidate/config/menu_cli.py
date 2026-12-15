"""Private menu entry: exact source admission, fresh owner processes and finite I/O."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import stat
import traceback

ROOT=Path(__file__).absolute().parent.parent


def install_native(build):
    from config.native_profile_loader import _Finder
    from config import pilot_genesis as g
    pins=json.loads(build.manifest_bytes)['pins']
    prefix='review/stage08_full_minimal_stand_passage/v01/native_runtime/'
    rows={name[len(prefix):]:dict(path=name,sha256=pin) for name,pin in pins.items() if name.startswith(prefix)}
    modules={name:ref for name,ref in rows.items() if name.startswith(('hedgehog/','demo/')) and name.endswith('.py')}
    from config.pilot_profile import verify_native_inventory
    verify_native_inventory(json.loads(build.review_bytes),rows,modules)
    g.require(not any(x.split('.')[0] in ('hedgehog','demo') for x in sys.modules),'menu_native_fresh_process')
    for ref in rows.values():
        g.require(g.digest(g.read(ROOT,ref['path']))==ref['sha256'],'menu_native_source_changed')
    sys.meta_path.insert(0,_Finder(ROOT,modules,str(ROOT/prefix)))


def fence(folder,allowed_fds):
    """Code/runtime reads, own mutable store, inherited pipe descriptors only."""
    import fcntl
    from config import pilot_genesis as g
    anchored={g._parent.__wrapped__.__code__:'fd',g.read.__code__:'parent',
        g.exclusive.__code__:'parent'}
    roots=(ROOT/'app',ROOT/'config',ROOT/'review',ROOT/'support',ROOT/'.venv-pilot')
    exact={ROOT/'BUILD.json',ROOT/'REVIEW.json',ROOT/'pilot_environment.json'}
    # The store is outside the source kit, preventing code-realm access to peers.
    if folder.is_relative_to(ROOT):raise ValueError('menu_store_must_be_outside_code_kit')
    def path(value,caller):
        if type(value) is int:
            if value in allowed_fds:return None
            value=fcntl.fcntl(value,50,b'\0'*1024).split(b'\0',1)[0].decode()
        target=Path(os.fsdecode(value))
        if not target.is_absolute() and caller.f_code in anchored:
            descriptor=caller.f_locals.get(anchored[caller.f_code])
            if type(descriptor) is not int or not stat.S_ISDIR(os.fstat(descriptor).st_mode):
                raise PermissionError('menu_anchored_parent')
            parent=fcntl.fcntl(descriptor,50,b'\0'*1024).split(b'\0',1)[0].decode()
            target=Path(parent)/target
        return target.absolute()
    def audit(event,args):
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.fork','os.posix_spawn'):
            raise PermissionError('menu_owner_no_network_or_spawn')
        if event not in ('open','os.listdir','os.scandir','os.mkdir','os.remove','os.rmdir','os.rename','os.link','os.symlink','os.chmod','os.truncate','os.chdir'):
            return
        values=args[:2] if event in ('os.rename','os.link','os.symlink') else args[:1]
        for value in values:
            if value is None:continue
            target=path(value,sys._getframe(1))
            if target is None:continue
            resolved=target.resolve(strict=False)
            own=target.is_relative_to(folder) and resolved == target
            writing=event not in ('open','os.listdir','os.scandir')
            if event=='open':
                mode=args[1];flags=args[2]
                writing=(type(mode) is str and any(c in mode for c in 'wax+')) or (type(flags) is int and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)))
            root_open=event=='open' and target==ROOT and type(args[2]) is int and bool(args[2]&os.O_DIRECTORY)
            code=not writing and resolved==target and (root_open or target in exact or any(target.is_relative_to(r) for r in roots))
            if not (own or code):raise PermissionError('menu_owner_file_scope')
    sys.addaudithook(audit)


def role_main(args,build):
    folder=Path(args.folder).absolute()
    if not folder.is_dir() or folder.is_symlink() or folder.resolve()!=folder:raise ValueError('menu_role_store')
    descriptors=tuple(map(int,args.fds.split(',')))
    if len(descriptors)!=(4 if args.role=='drs' else 4) or len(set(descriptors))!=4:
        raise ValueError('menu_role_descriptors')
    import fcntl
    for index,fd in enumerate(descriptors):
        info=os.fstat(fd)
        if not stat.S_ISFIFO(info.st_mode) or info.st_uid != os.getuid() or (fcntl.fcntl(fd,fcntl.F_GETFL)&os.O_ACCMODE)!=(os.O_RDONLY if index%2==0 else os.O_WRONLY):
            raise ValueError('menu_inherited_pipe_direction')
    fence(folder,{0,1,2,*descriptors})
    install_native(build)
    from app import menu_exchange as m,menu_discovery as d
    c=m.c
    roots={'pizzeria':m.ROOT_A,'customer':m.ROOT_B,'drs':'root:green:menu_discovery'}
    cap=c.crypto.generate_root_signer_capability_v01(root_id=roots[args.role])
    keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    public=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
    m._line('PUBLIC_KEYS',args.role,1,public_keys=public,process_id=os.getpid())
    boot=json.loads(input());c.shape(boot,('public_keys','run_id','forbidden_peer_private_path'))
    c.require(set(boot['public_keys'])==set(roots),'menu_boot_owners')
    for role,anchor in boot['public_keys'].items():
        c.require(c.keyset(anchor).root_ids==(roots[role],),'menu_boot_anchor_identity')
    c.require(boot['public_keys'][args.role]==public,'menu_boot_own_key')
    policy=m.policies(boot['public_keys']['pizzeria'])
    # Each process establishes its finite current local policy. BOOT carries no
    # validation verdict, permission, private key, price or computation result.
    grant=dict(version='green.menu_owner_grant.v01',root=roots[args.role],process_id=os.getpid(),
        run_id=boot['run_id'],policy=policy,contexts=m.contexts(),key_id=cap.key_id,
        source_build=build.identity,menu_work_source_sha256=json.loads(build.manifest_bytes)['pins']['app/menu_work.py'],issued_at=int(m.time.time()),valid_until=int(m.time.time())+300,provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
    m._save(folder/'grant.json',grant)
    m.bind_owner_scope(folder,grant)
    def event(label,value):m._save(folder/'events'/(str(m.time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
    try:
        if args.role=='drs':
            a=d.DiscoveryChannel(*descriptors[:2]);b=d.DiscoveryChannel(*descriptors[2:])
            m._line('READY',args.role,1)
            result=d.serve(folder,a,b,policy['recipient'],roots[args.role])
        else:
            (folder/'wire').mkdir()
            channel=m.exchange.PipeChannel(*descriptors[:2],folder/'wire')
            discovery=d.DiscoveryChannel(*descriptors[2:])
            if args.role=='pizzeria':
                private=folder/'private';private.mkdir();m._save(private/'costs.json',dict(internal_cost_minor=317,private_nonce=m.secrets.token_hex(32)))
                scenario=dict(revisions=[dict(item='margherita',revision=1,currency='EUR',unit_price_minor=1200),
                    dict(item='margherita',revision=2,currency='EUR',unit_price_minor=1500)])
                m._save(folder/'scenario.json',scenario)
                owner=m.Producer(folder,cap,keys,scenario,event);owner.discovery=discovery
                owner.serve(channel,dict(own_policy=policy['producer'],requester_policy=policy['recipient'],
                    peer_keys=boot['public_keys']['customer'],contexts=m.contexts()),1)
                result=dict(status='CLOSED',process_id=os.getpid(),provider_calls=0,
                    budget=m._read(folder/'publisher_budget.json'),wire=channel.counters())
                m._save(folder/'result.json',result)
            else:
                m._save(folder/'scenario.json',dict(quantity=2))
                owner=m.Recipient(folder,cap,keys,dict(own_policy=policy['recipient'],
                    forbidden_peer_private_path=boot['forbidden_peer_private_path']),channel,1,event)
                owner.discovery=discovery;result=owner.run()
            discovery.send('CLOSE',dict(role=args.role))
            c.require(discovery.receive()==dict(version='green.menu_discovery.v01',kind='CLOSED',value=dict(role=args.role)),
                'menu_discovery_close')
        m._line('DONE',args.role,1,status=result['status']);return 0
    finally:
        for fd in descriptors:os.close(fd)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--role',choices=('pizzeria','customer','drs'))
    parser.add_argument('--folder');parser.add_argument('--fds')
    parser.add_argument('--run',type=Path)
    parser.add_argument('--browser',type=Path)
    args=parser.parse_args()
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='menu_source_bootstrap')
    build=entry['admit_sources']();entry['enter_environment'](build)
    if args.role:
        return role_main(args,build)
    if args.run:
        from app.menu_supervisor import run
        print(json.dumps(run(build,args.run),sort_keys=True),flush=True);return 0
    if args.browser:
        from app.menu_supervisor import browser
        return browser(build,args.browser)
    parser.error('select --run or --browser')


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        value=dict(status='FAILED_NO_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError and error.args else None,
            stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
        print(json.dumps(value,sort_keys=True),file=sys.stderr,flush=True)
        raise SystemExit(1)
