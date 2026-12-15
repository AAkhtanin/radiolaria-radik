"""Source-admitted local game entry. Real banking, AUTH and providers are absent."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import traceback
ROOT=Path(__file__).absolute().parent.parent


def role_main(args,build):
    from config import menu_cli
    folder=Path(args.folder).absolute()
    if not folder.is_dir() or folder.is_symlink() or folder.resolve()!=folder:raise ValueError('game_owned_store')
    descriptors=tuple(map(int,args.fds.split(',')))
    counts={'pizzeria':6,'customer':14,'drs':4,'bank':2,'kitchen':2}
    if len(descriptors)!=counts[args.role] or len(set(descriptors))!=len(descriptors):raise ValueError('game_descriptor_count')
    for index,fd in enumerate(descriptors):
        info=os.fstat(fd)
        if not stat.S_ISFIFO(info.st_mode) or info.st_uid!=os.getuid() or (fcntl.fcntl(fd,fcntl.F_GETFL)&os.O_ACCMODE)!=(os.O_RDONLY if index%2==0 else os.O_WRONLY):
            raise ValueError('game_pipe_direction')
    menu_cli.fence(folder,{0,1,2,*descriptors})
    def sqlite_scope(event,values):
        if event=='sqlite3.connect':
            path=Path(values[0]).absolute()
            if path!=folder/('kitchen_ledger.sqlite' if args.role=='kitchen' else 'game_ledger.sqlite') or path.is_symlink():raise PermissionError('game_sqlite_owned_file')
    sys.addaudithook(sqlite_scope)
    menu_cli.install_native(build)
    from app import game_menu as m,game_discovery as discovery,game_protocol as p,game_bank_action as a,game_roles as r
    c=p.c;roles={'pizzeria':p.PIZZERIA,'customer':p.CUSTOMER,'bank':p.BANK_ROOT,'drs':'root:green:game_discovery','kitchen':p.PIZZERIA}
    cap=c.crypto.generate_root_signer_capability_v01(root_id=roles[args.role])
    keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    public=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
    m._line('PUBLIC_KEYS',args.role,args.epoch,public_keys=public,process_id=os.getpid())
    boot=json.loads(input());c.shape(boot,('public_keys','initial_bank_keys','initial_kitchen_keys','run_id'))
    c.require(set(boot['public_keys'])==set(roles) and boot['public_keys'][args.role]==public,'game_boot_own_keys')
    for role,anchor in boot['public_keys'].items():c.require(c.keyset(anchor).root_ids==(roles[role],),'game_boot_peer_root')
    c.require(c.keyset(boot['initial_bank_keys']).root_ids==(p.BANK_ROOT,),'game_initial_bank_anchor')
    c.require(c.keyset(boot['initial_kitchen_keys']).root_ids==(p.PIZZERIA,),'kitchen_initial_anchor')
    pin=json.loads(build.manifest_bytes)['pins'];now=int(m.time.time())
    capabilities={'pizzeria':['READ_GAME_RECEIPT'],'customer':['CONFIRM_GAME_ORDER','RECONCILE_GAME_ORDER','READ_GAME_OUTCOME','REQUEST_KITCHEN_TICKET','RECONCILE_KITCHEN_TICKET'],
        'bank':['GAME_BANK_DEBIT','READ_GAME_OUTCOME'],'drs':[],'kitchen':[]}
    game_grant=dict(version='green.game_owner_scope.v01',root=roles[args.role],process_id=os.getpid(),epoch=args.epoch,
        run_id=boot['run_id'],key_id=cap.key_id,source_build=build.identity,policy=p.POLICY,
        capabilities=capabilities[args.role],bank_action_source_sha256=pin['app/game_bank_action.py'],
        issued_at=now,valid_until=now+300,provider_calls_allowed=0,real_bank_actions_allowed=0)
    m._save(folder/('game_grant_'+str(args.epoch)+'.json'),game_grant);a.bind_owner(folder,game_grant)
    policy=m.policies(boot['public_keys']['pizzeria'])
    if args.role not in ('bank','kitchen'):
        info=dict(version='green.game_menu_info_scope.v02',root=roles[args.role],process_id=os.getpid(),run_id=boot['run_id'],
            policy=policy,contexts=m.contexts(),key_id=cap.key_id,source_build=build.identity,
            menu_work_source_sha256=pin['app/game_menu_work.py'],issued_at=now,valid_until=now+300,
            provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
        m._save(folder/'grant.json',info);m.bind_owner_scope(folder,info)
    def event(label,value):m._save(folder/'events'/(str(m.time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
    try:
        if args.role=='kitchen':
            from app import kitchen_action as ka,kitchen_protocol as kp
            from app.kitchen_service import Kitchen
            grant=dict(version='green.kitchen_owner_scope.v01',root=p.PIZZERIA,service='kitchen',process_id=os.getpid(),
                epoch=args.epoch,run_id=boot['run_id'],key_id=cap.key_id,source_build=build.identity,policy=kp.POLICY,
                capabilities=['ISSUE_SIMULATED_KITCHEN_TICKET','READ_KITCHEN_OUTCOME'],
                merchant_action_source_sha256=pin['app/kitchen_action.py'],issued_at=now,valid_until=now+300,
                provider_calls_allowed=0,real_bank_actions_allowed=0)
            m._save(folder/('merchant_grant_'+str(args.epoch)+'.json'),grant);ka.bind_owner(folder,grant)
            lock=os.open(folder/'kitchen_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            try:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:raise ValueError('kitchen_owner_busy')
                owner=Kitchen(folder,cap,keys,boot,args.epoch)
                try:
                    m._line('READY','kitchen',args.epoch,counts=owner.ledger.validate())
                    result=owner.serve(p.Channel(*descriptors,folder/('wire_epoch_'+str(args.epoch))))
                    m._save(folder/('epoch_'+str(args.epoch)+'_result.json'),result)
                finally:owner.ledger.close()
            finally:os.close(lock)
        elif args.role=='bank':
            from app.game_bank_service import Bank
            lock=os.open(folder/'bank_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            try:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:raise ValueError('game_bank_owner_busy')
                owner=Bank(folder,cap,keys,boot,args.epoch)
                try:
                    if args.epoch==1 and (folder/'historical_request_probe.json').exists():
                        probe=m._read(folder/'historical_request_probe.json')
                        c.shape(probe,('version','from_world','original_request_utf8','sha256','size_bytes'))
                        c.require(probe['version']=='green.closed_game_request_probe.v01' and probe['from_world']!=boot['run_id'],
                            'world_probe_foreign_identity')
                        raw=probe['original_request_utf8'].encode()
                        c.require(len(raw)==probe['size_bytes'] and m.hashlib.sha256(raw).hexdigest()==probe['sha256'],
                            'world_probe_exact_bytes')
                        original=c.decode(raw);c.require(original['kind']=='REQUEST','world_probe_request')
                        order=original['value']['value']['order'];current_scope=owner.current('READ_GAME_OUTCOME');before=owner.ledger.snapshot()
                        c.require(order['run_id']==probe['from_world'] and order['amount_minor']==2400
                            and before['account']['balance_minor']==3000 and before['account']['debits']==0
                            and not before['orders'],'world_probe_otherwise_funded_empty')
                        try:owner.handle(original['value'])
                        except ValueError as error:
                            c.require(error.args==('signature_invalid',),'world_probe_unexpected_refusal')
                            reason=error.args[0]
                            refusal_stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                                for f in traceback.extract_tb(error.__traceback__)]
                        else:raise ValueError('world_probe_old_authority_accepted')
                        c.require(owner.ledger.snapshot()==before,'world_probe_changed_bank')
                        record=dict(status='REFUSED_OLD_ROLE_REQUEST',reason=reason,from_world=probe['from_world'],
                            to_world=boot['run_id'],source_sha256=probe['sha256'],source_size_bytes=len(raw),
                            observed_process_id=os.getpid(),current_role='bank',current_customer_keys=boot['public_keys']['customer'],
                            current_owner_scope_sha256=c.sha(current_scope),before=before,after=owner.ledger.snapshot(),
                            stack=refusal_stack,
                            boundary='Bank.handle->Bank.authenticate->gate5_contracts.verify',
                            classification='COMPONENT_RECEIVER_PROBE_NOT_A_GREEN_PURCHASE',new_orders=0,new_debits=0)
                        m._save(folder/'historical_request_refusal.json',record)
                        m._line('OLD_GAME_REQUEST_REFUSED','bank',args.epoch,from_world=probe['from_world'],
                            to_world=boot['run_id'],reason=reason,classification=record['classification'])
                    m._line('READY','bank',args.epoch,account=owner.ledger.validate())
                    channel=p.Channel(*descriptors,folder/('wire_epoch_'+str(args.epoch)))
                    result=owner.serve(channel)
                    m._save(folder/('epoch_'+str(args.epoch)+'_result.json'),result)
                finally:owner.ledger.close()
            finally:os.close(lock)
        elif args.role=='drs':
            m._line('READY','drs',1)
            result=discovery.serve(folder,discovery.DiscoveryChannel(*descriptors[:2]),
                discovery.DiscoveryChannel(*descriptors[2:]),policy['recipient'],roles['drs'])
        else:
            (folder/'wire').mkdir();gate=m.exchange.PipeChannel(*descriptors[:2],folder/'wire')
            index=discovery.DiscoveryChannel(*descriptors[2:4])
            if args.role=='pizzeria':
                scenario=dict(revisions=[dict(item='margherita',revision=rev,currency='GAME_EUR',unit_price_minor=price,bank_root=p.BANK_ROOT)
                    for rev,price in ((1,1200),(2,1500))])
                m._save(folder/'scenario.json',scenario)
                owner=m.Producer(folder,cap,keys,scenario,event);owner.discovery=index
                notice=p.Channel(*descriptors[4:6],folder/'merchant_wire')
                bridge=r.MerchantGate(gate,notice,folder,boot,cap,keys)
                owner.serve(bridge,dict(own_policy=policy['producer'],requester_policy=policy['recipient'],
                    peer_keys=boot['public_keys']['customer'],contexts=m.contexts()),1)
                result=dict(status='CLOSED',process_id=os.getpid(),notices=bridge.observed,
                    budget=m._read(folder/'publisher_budget.json'),provider_calls=0,fulfillment=False)
                m._save(folder/'game_result.json',result)
            else:
                m._save(folder/'scenario.json',dict(quantity=2))
                from app.fulfillment_customer import Customer
                owner=Customer(folder,cap,keys,dict(own_policy=policy['recipient']),gate,1,event);owner.discovery=index
                bank_channels=[p.Channel(*descriptors[4:6],folder/'bank_wire_1'),p.Channel(*descriptors[6:8],folder/'bank_wire_2')]
                merchant=p.Channel(*descriptors[8:10],folder/'merchant_wire')
                owner.configure_game(boot,bank_channels,merchant)
                owner.configure_kitchen([p.Channel(*descriptors[10:12],folder/'kitchen_wire_1'),p.Channel(*descriptors[12:14],folder/'kitchen_wire_2')])
                result=owner.run_game()
            index.send('CLOSE',dict(role=args.role));reply=index.receive();c.require(reply['kind']=='CLOSED','game_discovery_close')
        m._line('DONE',args.role,args.epoch,status=result['status']);return 0
    finally:
        for fd in descriptors:os.close(fd)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--role',choices=('pizzeria','customer','bank','drs','kitchen'))
    parser.add_argument('--epoch',type=int,choices=(1,2),default=1);parser.add_argument('--folder');parser.add_argument('--fds')
    parser.add_argument('--history-read',type=Path)
    parser.add_argument('--browser',type=Path);parser.add_argument('--controlled',type=Path)
    args=parser.parse_args()
    source=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='game_source_entry')
    build=source['admit_sources']();source['enter_environment'](build)
    if args.history_read:
        from config import menu_cli
        run=args.history_read.absolute()
        if not run.is_dir() or run.is_symlink() or run.resolve(strict=True)!=run:raise ValueError('world_history_owned_directory')
        menu_cli.fence(run,{0,1,2});menu_cli.install_native(build)
        from app.game_history import inspect
        print(json.dumps(inspect(run,build),sort_keys=True),flush=True);return 0
    if args.role:return role_main(args,build)
    from app import world_service as game_supervisor
    if args.browser:return game_supervisor.browser(build,args.browser)
    if args.controlled:
        result=game_supervisor.controlled_pair(build,args.controlled)
        print(json.dumps(result,sort_keys=True),flush=True);return 0 if result['status']=='PASS_CONTROLLED_WORLD_LIFECYCLE' else 1
    parser.error('choose --browser or --controlled')


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        value=dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,
            code=error.args[0] if type(error) is ValueError and error.args else None,errno=getattr(error,'errno',None),
            stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
        print(json.dumps(value,sort_keys=True),file=sys.stderr,flush=True);raise SystemExit(1)
