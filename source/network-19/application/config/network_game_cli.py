"""Private four-installation network game; local owner controls and input only."""
import argparse,fcntl,json,os,runpy,socket,sys,time,traceback,uuid,select,stat,secrets
from pathlib import Path
ROOT=Path(__file__).absolute().parent.parent

def slot_for(root,role,epoch):
    if epoch==2:
        if role!='bank':raise ValueError('network07_only_bank_restart')
        return root/'epochs/2'
    return root

def serve(build,root,epoch,fixture):
    lock=os.open(root/'network_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(lock)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1:raise ValueError('network07_owner_lock_file')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return serve_locked(build,root,epoch,fixture)
    finally:os.close(lock)

def serve_locked(build,root,epoch,fixture):
    from app import network_game_identity as identity
    from config import menu_cli
    original=identity.load_setup(root,build.identity);role=original['role'];folder=slot_for(root,role,epoch)
    if epoch==2:
        if not(root/'private/bank/game_ledger.sqlite').is_file() or not(root/'closure.json').exists():raise ValueError('network07_restart_requires_closed_existing_bank')
        (root/'epochs').mkdir(exist_ok=True)
        identity.initialize(folder,role,original['run_id'],original['bind']['host'],original['bind']['port'],build)
        for peer in identity.ROLES:
            if peer!=role:identity.save(folder/'trusted'/(peer+'.json'),identity.read(root/'trusted'/(peer+'.json')),raw=True)
    if (folder/'public_export.json').exists():raise ValueError('network07_epoch_consumed')
    setup=identity.load_setup(folder,build.identity)
    from app.network_game_boundary import Network,fence
    network=Network(role,setup['bind']);fence(root,{0,1,2},network)
    def sqlite_scope(event,args):
        if event=='sqlite3.connect':
            path=Path(args[0]).absolute()
            if role!='bank' or path!=root/'private/bank/game_ledger.sqlite' or path.is_symlink():raise PermissionError('network07_sqlite_owned_bank_only')
    sys.addaudithook(sqlite_scope);menu_cli.install_native(build)
    from app import network_game_menu as m,network_game_transport as t,network_game_discovery as discovery
    from app import checkout_protocol as p,game_bank_action as action
    c=p.c;private_fixture=None
    if role=='bank':
        if fixture is None:raise ValueError('network07_bank_private_setup_required')
        c.require(fixture.is_relative_to(root/'private'),'network07_private_setup_owner_path')
        setup_body=json.loads(identity.read(fixture,private=True));c.shape(setup_body,('version','setup'))
        c.require(setup_body['version']=='green.network_bank_setup.v01','network07_bank_setup_domain')
        if epoch==1:
            print('BANK_PRIVATE_CHALLENGE_REQUIRED: transient JSON kind PRIVATE_CHALLENGE with challenge, on this bank Terminal only.',flush=True)
            line=input();c.require(len(line)<=4096,'network07_private_challenge_bound');secret=json.loads(line);c.shape(secret,('kind','challenge'))
            c.require(secret['kind']=='PRIVATE_CHALLENGE','network07_private_challenge_domain');challenge=secret['challenge']
        else:
            # Epoch2 is READ-only. The legacy instrument needs an unused local
            # challenge slot; no payer challenge is requested or restored.
            challenge='%03d'%secrets.randbelow(1000)
        private_fixture=dict(version='green.checkout_private_fixture.v01',setup=setup_body['setup'],challenge=challenge)
    cap=c.crypto.generate_root_signer_capability_v01(root_id=identity.ROOTS[role]);keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    listener=None;context=None;bank=None
    try:
        address=None
        if role!='customer':
            listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM);listener.bind((setup['bind']['host'],setup['bind']['port']));listener.listen(8)
            address=dict(host=setup['bind']['host'],port=listener.getsockname()[1])
        own=dict(version='green.network_game07_peer.v01',role=role,root=identity.ROOTS[role],installation_id=setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
            run_id=setup['run_id'],source_build=build.identity,public_keys=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys),endpoint=address,
            tls_certificate_pem=identity.read(folder/'tls_certificate.pem').decode(),tls_sha256=setup['tls_sha256'])
        identity.public(own,build.identity);identity.save(folder/'public_export.json',own)
        print(json.dumps(dict(status='PUBLIC_EXPORT_READY_WAITING_OWNER_TRUST',role=role,epoch=epoch,export_sha256=c.sha(own),endpoint=address)),flush=True)
        while not all((folder/'trusted'/(r+'.json')).exists() for r in identity.ROLES if r!=role):
            if (folder/'owner_stop.json').exists():return 0
            time.sleep(.1)
        config=identity.roster(folder,own,build.identity);identity.save(folder/'public_peers.json',config)
        outbound=dict(customer=('drs','pizzeria','bank'),pizzeria=('drs',),drs=(),bank=())[role]
        network.connects={t.endpoint(config['peers'][r]['endpoint']) for r in outbound}
        now=int(time.time());pins=json.loads(build.manifest_bytes)['pins'];policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))
        info=dict(version='green.network_game07_menu_scope.v01',root=own['root'],process_id=os.getpid(),run_id=own['run_id'],policy=policy,contexts=m.contexts(),
            key_id=cap.key_id,source_build=build.identity,menu_work_source_sha256=pins['app/game_menu_work.py'],public_config_sha256=c.sha(config),
            transport_scope='owner:network_game07:mtls',issued_at=now,valid_until=now+300,provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
        m._save(folder/'grant.json',info);material=identity.CheckedTransportMaterial.acquire(folder,config,own,build.identity,expected_setup=setup)
        m.bind_owner_scope(folder,info,transport_material=material);context=t.Context(folder,config,own,cap,keys)
        action_folder=root/'private/bank' if role=='bank' else folder
        action_folder.mkdir(exist_ok=True)
        capabilities=dict(bank=['READ_GAME_OUTCOME']+(['GAME_BANK_DEBIT'] if epoch==1 else []),customer=['CONFIRM_GAME_ORDER','RECONCILE_GAME_ORDER','READ_GAME_OUTCOME'],pizzeria=[],drs=[])[role]
        grant=dict(version='green.network_game07_action_scope.v01',root=own['root'],process_id=os.getpid(),epoch=epoch,run_id=own['run_id'],key_id=cap.key_id,
            source_build=build.identity,policy=p.POLICY,capabilities=capabilities,bank_action_source_sha256=pins['app/game_bank_action.py'],
            issued_at=now,valid_until=now+300,provider_calls_allowed=0,real_bank_actions_allowed=0)
        m._save(action_folder/('game_grant_'+str(epoch)+'.json'),grant);action.bind_owner(action_folder,grant)
        if role=='drs':
            m._save(folder/'ready.json',dict(role=role,instance=own['instance']));result=discovery.discovery(listener,context,cap,keys)
        elif role=='pizzeria':
            scenario=dict(revisions=[dict(item='margherita',revision=n,currency='GAME_EUR',unit_price_minor=price,bank_root=p.BANK_ROOT) for n,price in ((1,1200),(2,1500))])
            m._save(folder/'scenario.json',scenario)
            def event(label,value):
                m._save(folder/'events'/(str(time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
                if label=='source_published':m._save(folder/('source_published_'+str(value['revision'])+'.json'),value)
            owner=m.Producer(folder,cap,keys,scenario,event);owner.discovery=t.DiscoveryClient(context,cap,keys,'pizzeria')
            try:owner.serve(t.GateServer(listener,context),dict(own_policy=policy['producer'],requester_policy=policy['recipient'],peer_keys=config['peers']['customer']['public_keys'],contexts=m.contexts()),1)
            except t.OwnerStopped:pass
            result=dict(status='CLOSED_BY_PIZZERIA_OWNER',native_Work=len(owner.sources),provider_calls=0)
        elif role=='bank':
            from app.checkout_input import Instrument
            from app.network_bank_service import Bank
            instrument=Instrument(action_folder,private_fixture,require_existing=epoch==2)
            if epoch==1:identity.save(root/'initial_roster.json',config)
            initial=c.decode(identity.read(root/'initial_roster.json'))
            c.require(initial['run_id']==config['run_id'] and initial['source_build']==build.identity,'network07_initial_bank_custody')
            boot=dict(public_keys={r:v['public_keys'] for r,v in config['peers'].items()},initial_bank_keys=initial['peers']['bank']['public_keys'],run_id=own['run_id'],menu_roster_sha256=c.sha(initial))
            bank=Bank(action_folder,cap,keys,boot,epoch,instrument,context)
            m._save(folder/'ready.json',dict(role=role,epoch=epoch,debits=bank.ledger.validate()['debits']))
            print('BANK_PRIVATE_INPUT_READY: a new POST requires synthetic input on this bank Terminal; RECONCILE does not.',flush=True)
            requests=0
            while True:
                if (folder/'owner_stop.json').exists():result=dict(status='CLOSED_BY_BANK_OWNER',debits=bank.ledger.validate()['debits']);break
                if not select.select([listener],[],[],.25)[0]:continue
                frame=context.accept(listener,('customer',))
                if frame is None:continue
                try:
                    message=frame.receive('green.network_bank_wire.v01',('REQUEST',));requests+=1;c.require(requests<=16,'network07_bank_request_budget')
                    response,cut=bank.handle(message['value'])
                    if cut:
                        result=dict(status='CLOSED_ACK_WITHHELD_AFTER_COMMIT',debits=bank.ledger.validate()['debits'],response_sent=False);break
                    frame.send('green.network_bank_wire.v01','RESPONSE',response)
                finally:frame.close()
        else:
            from app.network_game_customer import Customer
            owner=Customer(build,folder,cap,keys,context,network);owner.browser();result=dict(status='CLOSED_GREEN_OWNER',provider_calls=0)
        m._save(folder/'result_summary.json',result)
        reporting=list(context.secondary_reporting)
        if role=='customer':reporting.extend(owner.bank_client.secondary_reporting)
        identity.save(folder/'closure.json',dict(status=result['status'],epoch=epoch,process_id=os.getpid(),provider_calls=0,real_payments=0,reporting_failures=reporting))
        return 2 if reporting else 0
    except BaseException as error:
        value=dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError else None,
            errno=getattr(error,'errno',None),stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
        identity.save(folder/'first_failure.json',value);raise
    finally:
        if bank is not None:bank.ledger.close()
        if listener is not None:listener.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('init','start','export','trust','enroll-bank','stop','publish-next','read'))
    p.add_argument('--store',type=Path,required=True);p.add_argument('--role',choices=('customer','pizzeria','drs','bank'));p.add_argument('--session')
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=0);p.add_argument('--epoch',type=int,choices=(1,2),default=1)
    p.add_argument('--file',type=Path);p.add_argument('--sha256');p.add_argument('--fixture',type=Path);args=p.parse_args()
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='network07_source_entry');build=entry['admit_sources']();entry['enter_environment'](build)
    from app import network_game_identity as identity
    root=args.store.absolute()
    if args.action=='init':
        if args.role is None or args.session is None:p.error('init requires --role and --session')
        print(json.dumps(identity.initialize(root,args.role,args.session,args.host,args.port,build)));return 0
    if root.resolve()!=root or not root.is_dir() or root.is_relative_to(ROOT):raise ValueError('network07_owned_store')
    if args.action=='start':return serve(build,root,args.epoch,args.fixture.absolute() if args.fixture else None)
    if args.action=='read':
        from app.network_game_history import read
        print(json.dumps(read(build,root),sort_keys=True));return 0
    from config import menu_cli
    menu_cli.install_native(build);setup=identity.load_setup(root,build.identity);folder=slot_for(root,setup['role'],args.epoch)
    if args.action=='trust':
        if args.file is None or args.sha256 is None:p.error('trust requires public --file and independently confirmed --sha256')
        print(json.dumps(identity.trust(folder,args.file.absolute(),args.sha256,build.identity)));return 0
    if args.action=='export':
        raw=identity.read(folder/'public_export.json');identity.public(json.loads(raw),build.identity)
        if args.file is None:p.error('export requires --file')
        identity.save(args.file.absolute(),raw,raw=True);print(json.dumps(dict(status='PUBLIC_ONLY_EXPORT',sha256=identity.sha(raw))));return 0
    if args.action=='enroll-bank':
        if setup['role']!='customer' or args.file is None or args.sha256 is None:p.error('customer enroll-bank requires --file and independently confirmed --sha256')
        raw=identity.read(args.file.absolute());identity.require(identity.sha(raw)==args.sha256,'network07_owner_bank_fingerprint')
        peer=identity.public(json.loads(raw),build.identity);old=json.loads(identity.read(root/'trusted/bank.json'))
        identity.require(peer['role']=='bank' and peer['run_id']==setup['run_id'] and peer['instance']!=old['instance'],'network07_new_bank_peer')
        value=dict(version='green.network_bank_reenrollment.v01',previous_export_sha256=identity.sha(identity.canonical(old)),peer=peer)
        identity.save(root/'bank_recovery.json',value);print(json.dumps(dict(status='OWNER_APPROVED_BANK_REENROLLED',new_instance=peer['instance'])));return 0
    own=json.loads(identity.read(folder/'public_export.json'))
    if args.action=='publish-next' and setup['role']!='pizzeria':raise ValueError('network07_publisher_only')
    op='STOP' if args.action=='stop' else 'PUBLISH_REVISION_2'
    identity.save(folder/('owner_stop.json' if op=='STOP' else 'owner_publish_next.json'),dict(instance=own['instance'],op=op))
    print(json.dumps(dict(status='LOCAL_OWNER_CONTROL_RECORDED',role=own['role'],epoch=args.epoch,operation=op)));return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError and error.args else None,
            errno=getattr(error,'errno',None),stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])),file=sys.stderr);raise SystemExit(1)
