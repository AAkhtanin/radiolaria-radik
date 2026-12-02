"""Private five-installation network game; local owner controls and input only."""
import argparse,fcntl,json,os,runpy,socket,sys,time,traceback,uuid,select,stat,secrets
from pathlib import Path
from contextlib import nullcontext
ROOT=Path(__file__).absolute().parent.parent

def slot_for(root,role,epoch):
    if epoch==2:
        if role not in ('bank','kitchen'):raise ValueError('network08_service_restart_only')
        return root/'epochs/2'
    return root

def serve(build,root,epoch,fixture,*,scene=False,wallet_fd=None,wallet_cut=False,quote_stock=False):
    lock=os.open(root/'network_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(lock)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1:raise ValueError('network08_owner_lock_file')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return serve_locked(build,root,epoch,fixture,scene=scene,wallet_fd=wallet_fd,wallet_cut=wallet_cut,quote_stock=quote_stock)
    finally:os.close(lock)

def serve_locked(build,root,epoch,fixture,*,scene=False,wallet_fd=None,wallet_cut=False,quote_stock=False):
    from app import network08_identity as identity
    from config import menu_cli
    original=identity.load_setup(root,build.identity);role=original['role'];folder=slot_for(root,role,epoch)
    bank_exercise=scene=='bank_exercise'
    integrated=scene=='integrated16'
    quote_only=scene=='free_play_quote_v1'
    quote_cart=scene=='wallet_quote_cart_v2'
    wallet=scene=='wallet_v1' or quote_cart
    progress_mode=scene=='kitchen_progress' or bank_exercise or integrated
    second_order=scene in ('second_order','kitchen_progress') or integrated
    if (integrated or quote_only) and epoch!=1:
        raise ValueError('network16_single_world_original_owners')
    if bank_exercise and epoch==2:
        if role!='bank' or not (root/'network15_original_statement.json').is_file():
            raise ValueError('network15_bank_read_recovery_only')
    if second_order and epoch==2:
        if role!='kitchen' or not (root/'private/kitchen/ack_cut.json').is_file():
            raise ValueError('network11_kitchen_recovery_only')
    if epoch==2:
        ledger=root/('private/bank/game_ledger.sqlite' if role=='bank' else 'private/kitchen/kitchen_ledger.sqlite')
        if not ledger.is_file() or not(root/'closure.json').exists():raise ValueError('network08_restart_requires_closed_existing_service')
        (root/'epochs').mkdir(exist_ok=True)
        identity.initialize(folder,role,original['run_id'],original['bind']['host'],original['bind']['port'],build)
        for peer in identity.ROLES:
            if peer!=role:identity.save(folder/'trusted'/(peer+'.json'),identity.read(root/'trusted'/(peer+'.json')),raw=True)
    if (folder/'public_export.json').exists():raise ValueError('network08_epoch_consumed')
    setup=identity.load_setup(folder,build.identity)
    challenge_value=None
    if wallet and role in ('bank','customer') and epoch==1:
        import re
        if wallet_fd is None or wallet_fd<=2 or not stat.S_ISFIFO(os.fstat(wallet_fd).st_mode):
            raise ValueError('wallet_inherited_provisioning_pipe_required')
        try:
            challenge_value=os.read(wallet_fd,4).decode('ascii')
            if re.fullmatch('[0-9]{3}',challenge_value) is None:
                raise ValueError('wallet_provisioning_pipe_shape')
        finally:
            os.close(wallet_fd)
    elif wallet_fd is not None:
        raise ValueError('wallet_unexpected_provisioning_pipe')
    from app.network08_boundary import Network,fence
    routes=None
    if quote_cart and role=='bank' and epoch==1:
        menu_cli.install_native(build)
        from app.settlement_native import Routes
        routes=Routes(build,root,setup['run_id'])
    network=Network(role,setup['bind'],menu_scene=bool(scene),kitchen_progress=progress_mode and epoch==1)
    fence(root,{0,1,2},network,fee_routes=routes)
    def sqlite_scope(event,args):
        if event=='sqlite3.connect':
            path=Path(args[0]).absolute()
            if role not in ('bank','kitchen') or path!=root/('private/bank/game_ledger.sqlite' if role=='bank' else 'private/kitchen/kitchen_ledger.sqlite') or path.is_symlink():raise PermissionError('network08_sqlite_owned_service_only')
    sys.addaudithook(sqlite_scope)
    if routes is None:menu_cli.install_native(build)
    from app import network08_menu as m,network08_transport as t,network08_discovery as discovery
    from app import checkout_protocol as p,game_bank_action as action
    c=p.c;private_fixture=None
    if role=='bank' and not wallet and not quote_only:
        if fixture is None:raise ValueError('network08_bank_private_setup_required')
        c.require(fixture.is_relative_to(root/'private'),'network08_private_setup_owner_path')
        setup_body=json.loads(identity.read(fixture,private=True));c.shape(setup_body,('version','setup'))
        c.require(setup_body['version']=='green.network08_bank_setup.v01','network08_bank_setup_domain')
        if epoch==1:
            print('BANK_PRIVATE_CHALLENGE_REQUIRED: transient JSON kind PRIVATE_CHALLENGE with challenge, on this bank Terminal only.',flush=True)
            line=input();c.require(len(line)<=4096,'network08_private_challenge_bound');secret=json.loads(line);c.shape(secret,('kind','challenge'))
            c.require(secret['kind']=='PRIVATE_CHALLENGE','network08_private_challenge_domain');challenge=secret['challenge']
        else:
            # Epoch2 is READ-only. The legacy instrument needs an unused local
            # challenge slot; no payer challenge is requested or restored.
            challenge='%03d'%secrets.randbelow(1000)
        private_fixture=dict(version='green.checkout_private_fixture.v01',setup=setup_body['setup'],challenge=challenge)
    cap=c.crypto.generate_root_signer_capability_v01(root_id=identity.ROOTS[role]);keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    listener=None;context=None;bank=None;kitchen=None
    try:
        address=None
        if role!='customer':
            listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM);listener.bind((setup['bind']['host'],setup['bind']['port']));listener.listen(8)
            address=dict(host=setup['bind']['host'],port=listener.getsockname()[1])
        own=dict(version='green.network08_peer.v01',role=role,root=identity.ROOTS[role],installation_id=setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
            run_id=setup['run_id'],source_build=build.identity,public_keys=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys),endpoint=address,
            tls_certificate_pem=identity.read(folder/'tls_certificate.pem').decode(),tls_sha256=setup['tls_sha256'])
        identity.public(own,build.identity);identity.save(folder/'public_export.json',own)
        print(json.dumps(dict(status='PUBLIC_EXPORT_READY_WAITING_OWNER_TRUST',role=role,epoch=epoch,export_sha256=c.sha(own),endpoint=address)),flush=True)
        while not all((folder/'trusted'/(r+'.json')).exists() for r in identity.ROLES if r!=role):
            if (folder/'owner_stop.json').exists():return 0
            time.sleep(.1)
        config=identity.roster(folder,own,build.identity);identity.save(folder/'public_peers.json',config)
        outbound=dict(customer=('drs','pizzeria','bank','kitchen'),pizzeria=('drs',),drs=(),bank=(),kitchen=())[role]
        if quote_only and role=='customer':
            outbound=('drs','pizzeria','kitchen') if quote_stock else ('drs','pizzeria')
        network.connects={t.peer_endpoint(config['peers'][r]) for r in outbound}
        now=int(time.time());pins=json.loads(build.manifest_bytes)['pins'];policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config),scene=scene)
        lifetime=m.GAME_LIFETIME if integrated or wallet or quote_only else 300
        info=dict(version='green.network08_menu_scope.v01',root=own['root'],process_id=os.getpid(),run_id=own['run_id'],policy=policy,contexts=m.contexts(scene=scene),
            key_id=cap.key_id,source_build=build.identity,menu_work_source_sha256=pins['app/game_menu_work.py'],public_config_sha256=c.sha(config),
            transport_scope='owner:network08:mtls',issued_at=now,valid_until=now+lifetime,provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
        m._save(folder/'grant.json',info);material=identity.CheckedTransportMaterial.acquire(folder,config,own,build.identity,expected_setup=setup)
        m.bind_owner_scope(folder,info,transport_material=material);context=t.Context(folder,config,own,cap,keys,capture_plaintext=not wallet)
        action_folder=root/'private/bank' if role=='bank' else folder
        action_folder.mkdir(exist_ok=True)
        capabilities=dict(bank=['READ_GAME_OUTCOME']+(['GAME_BANK_DEBIT'] if epoch==1 else []),customer=['CONFIRM_GAME_ORDER','RECONCILE_GAME_ORDER','READ_GAME_OUTCOME','REQUEST_KITCHEN_TICKET','RECONCILE_KITCHEN_TICKET','READ_KITCHEN_OUTCOME','CREATE_LABELLED_KITCHEN_CONTROL'],pizzeria=[],drs=[],kitchen=[])[role]
        if wallet and role=='customer':
            capabilities=['WALLET_PRESENT_GAME_INPUT','RECONCILE_GAME_ORDER','READ_GAME_OUTCOME',
                          'REQUEST_KITCHEN_TICKET','READ_KITCHEN_OUTCOME']
        if (second_order or quote_cart and epoch==1) and role=='bank':capabilities.append('GAME_CART_SCOPE')
        if quote_cart and role=='customer':capabilities.append('CONFIRM_QUOTE_CART')
        if quote_only:capabilities=[]
        if second_order and role=='customer':capabilities.append('CONFIRM_CART_ORDER')
        if bank_exercise and role=='customer':
            capabilities=['CONFIRM_GAME_ORDER','RECONCILE_GAME_ORDER','READ_GAME_OUTCOME']
        elif progress_mode and role=='customer':capabilities.append('READ_KITCHEN_PROGRESS')
        if integrated and role=='customer':
            capabilities.remove('CREATE_LABELLED_KITCHEN_CONTROL')
        grant=dict(version='green.network08_action_scope.v01',root=own['root'],process_id=os.getpid(),epoch=epoch,run_id=own['run_id'],key_id=cap.key_id,
            source_build=build.identity,policy=p.QUOTE_CART_POLICY if quote_cart else p.POLICY,capabilities=capabilities,bank_action_source_sha256=pins['app/game_bank_action.py'],
            issued_at=now,valid_until=now+lifetime,provider_calls_allowed=0,real_bank_actions_allowed=0)
        m._save(action_folder/('game_grant_'+str(epoch)+'.json'),grant);action.bind_owner(action_folder,grant)
        if role=='drs':
            m._save(folder/'ready.json',dict(role=role,instance=own['instance']));result=discovery.discovery(listener,context,cap,keys,scene=scene)
        elif role=='pizzeria':
            scenario=dict(revisions=[dict(item='margherita',revision=n,currency='GAME_EUR',unit_price_minor=price,bank_root=p.BANK_ROOT) for n,price in ((1,1200),(2,1500))])
            if not scene:m._save(folder/'scenario.json',scenario)
            def event(label,value):
                m._save(folder/'events'/(str(time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
                if label=='source_published':m._save(folder/('source_published_'+str(value['revision'])+'.json'),value)
                if quote_cart and label=='source_published' and value['revision']==2:
                    from app import game_trace
                    game_trace.mark(folder,'pizzeria',own['run_id'],'menu.published',value['pointer_ref'])
            owner=m.Producer(folder,cap,keys,scenario,event,scene=scene)
            owner.discovery=t.DiscoveryClient(context,cap,keys,'pizzeria')
            boot=dict(own_policy=policy['producer'],requester_policy=policy['recipient'],
                peer_keys=config['peers']['customer']['public_keys'],contexts=m.contexts(scene=scene))
            try:
                if scene:
                    from app.network10_scene import OwnerScene
                    from app.network10_view import open_view
                    if integrated:
                        from app.network16_scene import Merchant
                        owner_view=Merchant
                    elif bank_exercise:
                        from app.network15_scene import PizzeriaView as OwnerScene
                    m._save(folder/'menu_inputs/1.json',dict(item='pepperoni',revision=1,currency='GAME_EUR',unit_price_minor=1350,bank_root=p.BANK_ROOT))
                    owner.build(1,policy['producer'])
                    if quote_only or quote_cart:
                        from app.free_play_quote import Merchant, initial_catalogue
                        m._save(folder/'menu_inputs/2.json',initial_catalogue(p.BANK_ROOT))
                        owner.build(2,policy['producer'])
                        merchant=Merchant(owner,policy['producer'])
                    elif wallet:
                        from app.wallet_scene import FixedMerchant
                        merchant=FixedMerchant(owner,policy['producer'])
                    else:
                        merchant=owner_view(owner,policy['producer'],own) if integrated else OwnerScene(owner,policy['producer'])
                    with open_view(build,merchant) as view:
                        owner.serve(t.GateServer(listener,context,owner_view=view),boot,1)
                else:
                    owner.serve(t.GateServer(listener,context),boot,1)
            except t.OwnerStopped:pass
            result=dict(status='CLOSED_BY_PIZZERIA_OWNER',native_Work=len(owner.sources),provider_calls=0)
        elif quote_only and quote_stock and role=='kitchen':
            from app.green_quote_peer import kitchen as quote_kitchen
            result=quote_kitchen(listener,context,folder)
        elif quote_only and role in ('bank','kitchen'):
            listener.close();listener=None
            result=dict(status='CLOSED_IDLE_QUOTE_PARTICIPANT',provider_calls=0,effects=0)
            m._save(folder/'ready.json',dict(role=role,status='IDLE_QUOTE_PARTICIPANT',provider_calls=0,effects=0))
            while not (folder/'owner_stop.json').exists():time.sleep(.25)
        elif role=='bank':
            from app.checkout_input import Instrument
            from app.network08_bank_service import Bank
            if wallet:
                from app.wallet_bank import Issuer, QuoteIssuer, WalletBank
                from app.wallet_contract import MANIFEST as wallet_manifest
                instrument=(QuoteIssuer if quote_cart else Issuer)(root,challenge_value)
            else:
                instrument=Instrument(action_folder,private_fixture,require_existing=epoch==2)
            if epoch==1:identity.save(root/'initial_roster.json',config)
            initial=c.decode(identity.read(root/'initial_roster.json'))
            c.require(initial['run_id']==config['run_id'] and initial['source_build']==build.identity,'network08_initial_bank_custody')
            boot=dict(public_keys={r:v['public_keys'] for r,v in config['peers'].items()},initial_bank_keys=initial['peers']['bank']['public_keys'],run_id=own['run_id'],menu_roster_sha256=c.sha(initial))
            if wallet:
                bank=WalletBank(root,action_folder,cap,keys,boot,epoch,instrument,context,withhold_ack=wallet_cut,quote_cart=quote_cart)
            else:
                bank=Bank(action_folder,cap,keys,boot,epoch,instrument,context,withhold_ack=not scene or bank_exercise or integrated,second_order=second_order,scene=scene)
            if routes is not None:
                from app import settlement_tariff as tariff
                from app.settlement_native import Machine
                c.require(json.loads(build.review_bytes).get('bank_settlement_profile')==tariff.VERSION,'unreviewed_settlement_profile')
                bank.fee_machine=Machine(routes,tariff.offer(config['run_id'],build.identity,grant['issued_at'],grant['valid_until']),
                    lambda:bank.current('GAME_BANK_DEBIT'))
                identity.save(root/'tariff_offer.json',bank.fee_machine.offer)
            m._save(folder/'ready.json',dict(role=role,epoch=epoch,debits=bank.ledger.validate()['debits']))
            if not wallet:
                print('BANK_PRIVATE_INPUT_READY: a new POST requires synthetic input on this bank Terminal; RECONCILE does not.',flush=True)
            requests=0
            while True:
                if routes is not None and (root/'tariff_owner_request.json').exists() and not (root/'tariff_activation.json').exists():
                    tariff.control(root,'bank',context,bank.fee_machine.qualification)
                    bank.ledger.db.execute('INSERT INTO tariff_scope VALUES(1,?)',(c.sha(tariff.get(root,'tariff_activation.json')),))
                if (folder/'owner_stop.json').exists():
                    result=dict(status='CLOSED_BY_BANK_OWNER',debits=bank.ledger.validate()['debits'])
                    if wallet:
                        wallet_count=dict(bank.counts,**result)
                        m._save(folder/'wallet_bank_counts.json',c.sign(cap,keys,'WALLET_BANK_COUNTS',wallet_count,
                                                                      wallet_manifest))
                    break
                if not select.select([listener],[],[],.25)[0]:continue
                frame=context.accept(listener,('customer',))
                if frame is None:continue
                try:
                    if wallet:
                        requests+=1
                        c.require(requests<=16,'network08_bank_request_budget')
                        try:
                            bank.receive(frame)
                        except (ValueError,EOFError,OSError):
                            identity.save(root/('wallet_receiver_refused_'+str(requests)+'.json'),
                                          dict(status='INPUT_OR_DELIVERY_REFUSED',retry=False))
                        continue
                    message=frame.receive('green.network08_bank_wire.v01',('REQUEST',));requests+=1;c.require(requests<=16,'network08_bank_request_budget')
                    response,cut=bank.handle(message['value'])
                    if cut:
                        debits=bank.ledger.validate()['debits']
                        if bank_exercise or integrated:
                            from app.checkout_statement import authenticate
                            signed=response['value']['merchant_statement']
                            statement=authenticate(signed,(boot['initial_bank_keys'],))
                            c.require(epoch==1 and debits==1 and statement['state']=='POSTED'
                                and statement['order_id']==response['value']['order_id'],'network15_original_posted_statement')
                            identity.save(root/'network15_original_statement.json',dict(
                                statement=signed,committed_debits=debits,withheld_after_commit=True,response_sent=False))
                        if integrated:
                            bank.withhold_ack=False
                            continue
                        result=dict(status='CLOSED_ACK_WITHHELD_AFTER_COMMIT',debits=debits,response_sent=False);break
                    if integrated and message['value']['value']['op']=='POST' and response['value']['state']=='POSTED':
                        current_statement=response['value']['merchant_statement']
                        identity.save(root/'network16_second_statement.json',dict(statement=current_statement,
                            committed_debits=bank.ledger.validate()['debits'],response_sent=True))
                    frame.send('green.network08_bank_wire.v01','RESPONSE',response)
                finally:frame.close()
        elif role=='kitchen':
            from app import kitchen_action as kitchen_action,network08_kitchen_protocol as k
            from app.network08_kitchen_service import Kitchen
            kitchen_folder=root/'private/kitchen';kitchen_folder.mkdir(exist_ok=True)
            kitchen_grant=dict(version='green.network08_kitchen_scope.v01',root=own['root'],service='kitchen',process_id=os.getpid(),epoch=epoch,
                run_id=own['run_id'],key_id=cap.key_id,source_build=build.identity,policy=k.policy(second_order,quote_cart=quote_cart),
                capabilities=['READ_KITCHEN_OUTCOME']+(['ISSUE_SIMULATED_KITCHEN_TICKET'] if epoch==1 else []),
                merchant_action_source_sha256=pins['app/kitchen_action.py'],issued_at=now,valid_until=now+lifetime,provider_calls_allowed=0,real_bank_actions_allowed=0)
            if progress_mode and epoch==1:
                from app.network12_progress import ADVANCE
                kitchen_grant['capabilities'].append(ADVANCE)
            m._save(kitchen_folder/('merchant_grant_'+str(epoch)+'.json'),kitchen_grant);kitchen_action.bind_owner(kitchen_folder,kitchen_grant)
            if epoch==1:identity.save(root/'initial_roster.json',config)
            initial=c.decode(identity.read(root/'initial_roster.json'))
            c.require(initial['run_id']==config['run_id'] and initial['source_build']==build.identity,'network08_initial_kitchen_custody')
            boot=dict(public_keys={r:v['public_keys'] for r,v in config['peers'].items()},initial_kitchen_keys=initial['peers']['kitchen']['public_keys'],
                initial_bank_keys=initial['peers']['bank']['public_keys'],run_id=own['run_id'],menu_roster_sha256=c.sha(initial))
            kitchen=Kitchen(kitchen_folder,cap,keys,boot,epoch,context,withhold_ack=not scene,second_order=second_order,scene=scene)
            m._save(folder/'ready.json',dict(role=role,epoch=epoch,counts=kitchen.ledger.validate()))
            progress_owner=None
            if progress_mode:
                from app.network12_kitchen import KitchenProgress
                from app.network10_view import open_view
                progress_owner=KitchenProgress(kitchen,initial)
            local=open_view(build,progress_owner) if progress_owner is not None and epoch==1 else nullcontext()
            with local as view:
                requests=0
                while True:
                    if (folder/'owner_stop.json').exists():
                        result=dict(status='CLOSED_BY_KITCHEN_OWNER',counts=kitchen.ledger.validate())
                        break
                    ready=select.select([listener] if view is None else [listener,view],[],[],.25)[0]
                    if view is not None and view in ready:
                        view.handle_request()
                    if listener not in ready:continue
                    frame=context.accept(listener,('customer',))
                    if frame is None:continue
                    try:
                        kinds=('REQUEST',) if progress_owner is None else ('REQUEST','PROGRESS_READ')
                        domains={'green.network08_kitchen_wire.v01':kinds}
                        if quote_cart and epoch==1:
                            from app import green_quote_peer as quote_kitchen
                            domains[quote_kitchen.WIRE]=('READ',)
                        message=frame.receive_typed(domains)
                        requests+=1;c.require(requests<=16,'network08_kitchen_request_budget')
                        if message['kind']=='READ':
                            quote_kitchen.respond_current(frame,message['value'],context,folder)
                            continue
                        if message['kind']=='PROGRESS_READ':
                            try:
                                progress_owner.serve_read(frame,message['value'])
                            except ValueError:
                                frame.send('green.network08_kitchen_wire.v01','PROGRESS_REFUSED',dict(status='REFUSED'))
                            continue
                        response,cut=kitchen.handle(message['value'])
                        if cut and integrated:
                            identity.save(root/'network16_kitchen_cut.json',dict(
                                order_id=response['value']['order_id'],receipt=response['value']['receipt'],
                                after_durable_commit=True,response_sent=False))
                            continue
                        if cut:
                            result=dict(status='CLOSED_KITCHEN_ACK_WITHHELD_AFTER_COMMIT',counts=kitchen.ledger.validate(),response_sent=False)
                            break
                        frame.send('green.network08_kitchen_wire.v01','RESPONSE',response)
                    finally:
                        frame.close()
        else:
            if scene:
                if quote_cart:
                    from app.wallet_quote_scene import Customer as CustomerScene
                elif quote_only:
                    from app.free_play_quote import Customer as CustomerScene
                elif wallet:
                    from app.wallet_scene import Customer as CustomerScene
                elif integrated:
                    from app.network16_scene import Customer as CustomerScene
                elif bank_exercise:
                    from app.network15_scene import CustomerScene
                elif progress_mode:
                    from app.network12_scene import CustomerScene
                elif second_order:
                    from app.network11_scene import CustomerScene
                else:
                    from app.network10_scene import CustomerScene
                from app.network10_view import open_view
                args=(build,folder,cap,keys,context,network)
                owner=(CustomerScene(*args,challenge=challenge_value,source_pin=pins['app/wallet_action.py'])
                       if wallet else CustomerScene(*args,stock_enabled=quote_stock) if quote_only else CustomerScene(*args))
                with open_view(build,owner) as view:
                    view.timeout=.25
                    while not owner.quit and not (folder/'owner_stop.json').exists():
                        view.handle_request()
            else:
                from app.network08_customer import Customer
                owner=Customer(build,folder,cap,keys,context,network)
                owner.browser()
            result=dict(status='CLOSED_GREEN_OWNER',provider_calls=0)
        m._save(folder/'result_summary.json',result)
        reporting=list(context.secondary_reporting)
        if role=='customer':reporting.extend(owner.bank_client.secondary_reporting+owner.kitchen_client.secondary_reporting)
        identity.save(folder/'closure.json',dict(status=result['status'],epoch=epoch,process_id=os.getpid(),provider_calls=0,real_payments=0,reporting_failures=reporting))
        return 2 if reporting else 0
    except BaseException as error:
        value=dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError else None,
            errno=getattr(error,'errno',None),stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
        identity.save(folder/'first_failure.json',value);raise
    finally:
        if bank is not None:bank.ledger.close()
        if kitchen is not None:kitchen.ledger.close()
        if listener is not None:listener.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('init','start','export','trust','enroll-bank','enroll-kitchen','stop','publish-next','tariff-activate','tariff-accept','tariff-import','tariff-retire','tariff-statement','read','read-kitchen','reopen-menu'))
    p.add_argument('--store',type=Path,required=True);p.add_argument('--role',choices=('customer','pizzeria','drs','bank','kitchen'));p.add_argument('--session')
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=0);p.add_argument('--epoch',type=int,choices=(1,2),default=1)
    p.add_argument('--integrated',action='store_true')
    p.add_argument('--wallet-offline',action='store_true')
    p.add_argument('--wallet-quote-cart',action='store_true')
    p.add_argument('--quote-only',action='store_true')
    p.add_argument('--quote-stock',action='store_true')
    p.add_argument('--wallet-challenge-fd',type=int)
    p.add_argument('--wallet-withhold-ack',action='store_true')
    p.add_argument('--bank-exercise',action='store_true');p.add_argument('--kitchen-progress',action='store_true');p.add_argument('--second-order',action='store_true');p.add_argument('--menu-scene',action='store_true');p.add_argument('--file',type=Path);p.add_argument('--sha256');p.add_argument('--fixture',type=Path);args=p.parse_args()
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='network08_source_entry');build=entry['admit_sources']();entry['enter_environment'](build)
    from app import network08_identity as identity
    root=args.store.absolute()
    if args.action=='init':
        if args.role is None or args.session is None:p.error('init requires --role and --session')
        print(json.dumps(identity.initialize(root,args.role,args.session,args.host,args.port,build)));return 0
    if root.resolve()!=root or not root.is_dir() or root.is_relative_to(ROOT):raise ValueError('network08_owned_store')
    if args.menu_scene and (args.action!='start' or args.epoch!=1):p.error('menu scene is a fresh-owner start only')
    if args.second_order and (args.action!='start' or args.menu_scene or args.kitchen_progress):
        p.error('second-order is a separate menu scope')
    if args.kitchen_progress and (args.action!='start' or args.menu_scene):
        p.error('kitchen-progress is a separate menu scope')
    if args.bank_exercise and (args.action!='start' or args.menu_scene or args.second_order or args.kitchen_progress):
        p.error('bank exercise is a separate scene')
    if args.integrated and (args.action not in ('start','reopen-menu') or args.epoch!=1 or
            any((args.bank_exercise,args.menu_scene,args.second_order,args.kitchen_progress))):
        p.error('integrated is a separate fresh-owner or passive history scope')
    wallet=args.wallet_offline or args.wallet_quote_cart
    if sum((args.wallet_offline,args.wallet_quote_cart,args.quote_only))>1:
        p.error('Select one wallet or quote scope.')
    if args.quote_only and (args.action!='start' or args.epoch!=1 or args.fixture is not None or
            any((args.integrated,args.bank_exercise,args.kitchen_progress,args.second_order,args.menu_scene))):
        p.error('Quote only is a separate fresh-owner scope.')
    if args.quote_stock and not args.quote_only:
        p.error('Quote stock requires the quote-only scope.')
    if wallet and (args.action!='start' or args.fixture is not None or
            args.epoch not in (1,2) or any((args.integrated,args.bank_exercise,args.kitchen_progress,args.second_order,args.menu_scene))):
        p.error('Wallet offline is an independent simulator profile.')
    if not wallet and (args.wallet_challenge_fd is not None or args.wallet_withhold_ack):
        p.error('Wallet provisioning requires the wallet profile.')
    if args.action=='start':
        return serve(build,root,args.epoch,args.fixture.absolute() if args.fixture else None,
            wallet_fd=args.wallet_challenge_fd,wallet_cut=args.wallet_withhold_ack,quote_stock=args.quote_stock,
            scene='wallet_quote_cart_v2' if args.wallet_quote_cart else 'wallet_v1' if args.wallet_offline else 'free_play_quote_v1' if args.quote_only else 'integrated16' if args.integrated else 'bank_exercise' if args.bank_exercise else 'kitchen_progress' if args.kitchen_progress else ('second_order' if args.second_order else args.menu_scene))
    if args.action=='reopen-menu':
        from app.network10_history import reopen
        return reopen(build,root,integrated=args.integrated)
    if args.action=='read-kitchen':
        from app.network08_kitchen_view import read
        print(json.dumps(read(build,root),sort_keys=True));return 0
    if args.action=='read':
        from app.network08_history import read
        print(json.dumps(read(build,root),sort_keys=True));return 0
    from config import menu_cli
    menu_cli.install_native(build);setup=identity.load_setup(root,build.identity);folder=slot_for(root,setup['role'],args.epoch)
    if args.action.startswith('tariff-'):
        from app import settlement_tariff as tariff
        return tariff.owner_entry(root,setup,args.action,args.file,args.sha256)
    if args.action=='trust':
        if args.file is None or args.sha256 is None:p.error('trust requires public --file and independently confirmed --sha256')
        print(json.dumps(identity.trust(folder,args.file.absolute(),args.sha256,build.identity)));return 0
    if args.action=='export':
        raw=identity.read(folder/'public_export.json');identity.public(json.loads(raw),build.identity)
        if args.file is None:p.error('export requires --file')
        identity.save(args.file.absolute(),raw,raw=True);print(json.dumps(dict(status='PUBLIC_ONLY_EXPORT',sha256=identity.sha(raw))));return 0
    if args.action in ('enroll-bank','enroll-kitchen'):
        role=args.action.split('-')[1]
        if setup['role']!='customer' or args.file is None or args.sha256 is None:p.error('customer enrollment requires --file and independently confirmed --sha256')
        raw=identity.read(args.file.absolute());identity.require(identity.sha(raw)==args.sha256,'network08_owner_'+role+'_fingerprint')
        peer=identity.public(json.loads(raw),build.identity);old=json.loads(identity.read(root/'trusted'/(role+'.json')))
        identity.require(peer['role']==role and peer['run_id']==setup['run_id'] and peer['instance']!=old['instance'],'network08_new_'+role+'_peer')
        value=dict(version='green.network08_'+role+'_reenrollment.v01',previous_export_sha256=identity.sha(identity.canonical(old)),peer=peer)
        identity.save(root/(role+'_recovery.json'),value);print(json.dumps(dict(status='OWNER_APPROVED_'+role.upper()+'_REENROLLED',new_instance=peer['instance'])));return 0
    own=json.loads(identity.read(folder/'public_export.json'))
    if args.action=='publish-next' and setup['role']!='pizzeria':raise ValueError('network08_publisher_only')
    op='STOP' if args.action=='stop' else 'PUBLISH_REVISION_2'
    identity.save(folder/('owner_stop.json' if op=='STOP' else 'owner_publish_next.json'),dict(instance=own['instance'],op=op))
    print(json.dumps(dict(status='LOCAL_OWNER_CONTROL_RECORDED',role=own['role'],epoch=args.epoch,operation=op)));return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError and error.args else None,
            errno=getattr(error,'errno',None),stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])),file=sys.stderr);raise SystemExit(1)
