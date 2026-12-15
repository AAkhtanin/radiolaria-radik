"""Owned Green peer for one private shared training sale."""
import json
import os
from pathlib import Path
import re
import runpy
import select
import socket
import sys
import time
import uuid

CODE=Path(__file__).resolve().parent.parent
ADMISSION='green.shared_training_world.v01'
PURPOSE='SHARED_TRAINING_WORLD_MEMBERSHIP'
FIELD='green.field_training_world.v01'
PORTS={'drs':29443,'pizzeria':29444,'bank':29445,'kitchen':29446}


class Session:
    def __init__(self,build,folder,start):
        from app import network08_identity as i, hosted_drs
        from app import network08_menu as m, network08_transport as t, network08_boundary
        from app import checkout_protocol as p
        self.i,self.m,self.t,self.c,self.p=i,m,t,m.c,p
        self.build,self.folder,self.start=build,folder,start
        self.role=start['role']
        self.field='field_end' in start
        self.stock_binding=None
        self.stock_exchange=None
        if self.role in ('pizzeria','kitchen') and 'stock' in start:
            from app.kitchen_stock_checkout import checked_binding
            self.stock_binding=checked_binding(start['stock'])
            if self.role=='kitchen':
                from config.stock_bridge import child_exchange
                self.stock_exchange=child_exchange(start['stock_pipe'])
        if self.field:
            self.c.require(type(start['field_end']) is int and time.time()<start['field_end']<=time.time()+7201,'field_round_expired')
        self.directory=hosted_drs.identity(start['directory'] if self.role=='pizzeria' else start['offer']['directory'])
        self.world=self.directory['run_id']
        self.c.require(self.directory['endpoint']['host']=='127.0.0.1','shared_directory_loopback')
        if self.role!='pizzeria':
            self.c.shape(start['offer'],('version','directory','merchant'))
            merchant=i.public(start['offer']['merchant'],build.identity)
            self.c.require(start['offer']['version']==ADMISSION and merchant['role']=='pizzeria'
                          and merchant['run_id']==self.world,'shared_merchant_offer')
        self.port=start.get('port',0)
        self.c.require(self.role=='customer' or type(self.port) is int and 1024<=self.port<65536,
                       'shared_listener_port')
        i.initialize(folder,self.role,self.world,'127.0.0.1',self.port,build)
        self.setup=i.load_setup(folder,build.identity)
        self.network=network08_boundary.Network(self.role,self.setup['bind'])
        self.routes=None
        if self.role=='bank':
            from app import settlement_native
            self.routes=settlement_native.Routes(build,folder,self.world,shared=True)
        network08_boundary.fence(folder,{0,1,2},self.network,fee_routes=self.routes)
        c=self.c
        self.cap=c.crypto.generate_root_signer_capability_v01(root_id=i.ROOTS[self.role])
        self.keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(self.cap,))
        self.public=c.crypto.trusted_root_key_set_to_plain_dict_v01(self.keys)
        self.own=dict(version='green.network08_peer.v01',role=self.role,root=self.cap.root_id,
             installation_id=self.setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
             run_id=self.world,source_build=build.identity,endpoint=None if self.role=='customer' else dict(host='127.0.0.1',port=PORTS[self.role] if self.field else self.port),
             tls_certificate_pem=i.read(folder/'tls_certificate.pem').decode(),tls_sha256=self.setup['tls_sha256'],public_keys=self.public)
        i.public(self.own,build.identity);i.save(folder/'public_export.json',self.own)
        proposal=dict(version=ADMISSION,directory=self.directory,merchant=self.own) if self.role=='pizzeria' else self.own
        self.view=dict(role=self.role,world=self.world,identity=self.own['installation_id'],completed=0,stage='WAITING',
                       exchange=proposal,error=None,result=None)
        self.roster=self.invite=None
        self.active=False
        self.show()

    def show(self,**new):
        self.view.update(new)
        self.m._state(self.folder/'view.json',self.view)

    def record_order(self,result,**extra):
        orders=list(self.view.get('orders',[]))
        known=next((row for row in orders if row['order_id']==result['order_id']),None)
        self.c.require(known is None or known==result,'shared_order_history_conflict')
        if known is None:
            orders.append(result)
        self.show(orders=orders,result=result,**extra)

    def read(self,name):
        return self.c.decode(self.i.read(self.folder/name))

    def step(self,actions,*,wait=False):
        c=self.c
        number=self.view['completed']+1
        name=f'input_{number}.json'
        while not (self.folder/name).is_file():
            if not wait:return
            time.sleep(.1)
        raw=self.i.read(self.folder/name)
        # Local owned UI messages may contain human UTF-8 or signed Home evidence.
        # The external Gate5 socket still uses its original strict ASCII decoder.
        envelope=json.loads(raw)
        if type(envelope) is dict and envelope.get('action') in ('preview_catalogue','home_cart','home_confirm'):
            self.c.shape(envelope,('action','value'))
            from config import pilot_genesis as g
            self.c.require(len(raw)<=262144 and g.canonical(envelope)==raw,'home_local_command_encoding')
            row=envelope
        else:
            row=self.c.decode(raw)
        if row['action']=='close':raise self.t.OwnerStopped()
        try:
            c.require(row['action'] in actions,'shared_role_action_refused')
            self.show(error=None)
            actions[row['action']](row['value'])
        except (ValueError,KeyError,TypeError,OSError,EOFError) as error:
            reason=str(error) if re.fullmatch('[a-z0-9_]{1,120}',str(error)) else type(error).__name__
            import traceback
            self.m._save(self.folder/f'refusal_{number}.json',dict(action=row['action'],code=reason,
                stack=[dict(file=Path(fr.filename).name,line=fr.lineno,function=fr.name) for fr in traceback.extract_tb(error.__traceback__)]))
            self.show(error=reason)
        finally:self.show(completed=number)

    def issue(self, peers):
        c=self.c
        c.require(self.roster is None,'shared_membership_already_issued')
        c.shape(peers,('customer','bank','kitchen'))
        for name,peer in peers.items():
            self.i.public(peer,self.build.identity)
            c.require(peer['role']==name and peer['run_id']==self.world,'shared_join_world_role')
        members=dict(peers,pizzeria=self.own,drs=self.directory)
        for field in ('installation_id','instance','tls_sha256'):
            c.require(len({v[field] for v in members.values()})==5,'shared_distinct_peer_custody')
        self.roster=dict(version='green.network08_roster.v01',run_id=self.world,source_build=self.build.identity,peers=members)
        now=int(time.time())
        value=dict(version=FIELD if self.field else ADMISSION,world=self.world,profile=self.m.SHARED_SALE,
                   roles={name:c.sha(peer) for name,peer in members.items()},
                   issued=now,until=self.start['field_end'] if self.field else now+2400,nonce=os.urandom(32).hex())
        if self.stock_binding:value['stock']=self.stock_binding
        self.invite=c.sign(self.cap,self.keys,PURPOSE,value,c.sha(self.roster))
        data=dict(invitation=self.invite,roster=self.roster)
        self.i.save(self.folder/'admission.json',data)
        self.show(stage='INVITATION_ISSUED',exchange=data,roster=self.roster)

    def redeem(self,value):
        c=self.c
        sealed=None
        wallet_delivery=self.role=='customer' and ('guest_ports' in self.start or self.field)
        if wallet_delivery:
            c.shape(value,('membership','instrument'))
            value,sealed=value['membership'],value['instrument']
        c.shape(value,('invitation','roster'))
        roster=value['roster']
        c.shape(roster,('version','run_id','source_build','peers'))
        c.require(roster['version']=='green.network08_roster.v01' and roster['run_id']==self.world and
                  roster['source_build']==self.build.identity and set(roster['peers'])==set(self.i.ROLES),'shared_roster')
        peers=roster['peers']
        c.require(peers[self.role]==self.own and peers['pizzeria']==self.start['offer']['merchant'] and
                  peers['drs']==self.directory,'shared_exact_peer_membership')
        for name,peer in peers.items():
            self.i.public(peer,self.build.identity)
            c.require(peer['run_id']==self.world and peer['role']==name,'shared_roster_member')
        for field in ('installation_id','instance','tls_sha256'):
            c.require(len({v[field] for v in peers.values()})==5,'shared_distinct_peer_custody')
        invite=c.verify(value['invitation'],peers['pizzeria']['public_keys'],PURPOSE,c.sha(roster))
        fields=('version','world','profile','roles','issued','until','nonce')
        c.shape(invite,fields+(('stock',) if 'stock' in invite else ()));c.hash_value(invite['nonce'])
        if 'stock' in invite:
            from app.kitchen_stock_checkout import checked_binding
            stock=checked_binding(invite['stock'])
            if self.role=='kitchen':c.require(self.stock_exchange and self.stock_binding==stock,'stock_current_kitchen_owner_required')
            self.stock_binding=stock
        else:c.require(self.stock_binding is None,'stock_managed_admission_required')
        c.require((invite['version'],invite['world'],invite['profile'])==(FIELD if self.field else ADMISSION,self.world,self.m.SHARED_SALE)
            and invite['roles']=={name:c.sha(peer) for name,peer in peers.items()},'shared_membership_contract')
        c.require(type(invite['issued']) is type(invite['until']) is int and
                  invite['issued']<=int(time.time())<invite['until']<=invite['issued']+(7200 if self.field else 2400),'shared_membership_expired')
        if self.field:c.require(invite['until']==self.start['field_end'],'field_membership_deadline')
        self.roster,self.invite=roster,value['invitation']
        if wallet_delivery:
            from app import guest_instrument
            self.start['private_setup']=guest_instrument.redeem(self,sealed)
        self.i.save(self.folder/'admission.json',value)
        self.invite,self.active=value['invitation'],True

    def activate(self,pin):
        self.c.require(self.roster is not None and pin==self.c.sha(self.roster),'shared_directory_enrollment_binding')
        self.active=True

    def listen(self):
        listener=socket.socket()
        listener.bind(('127.0.0.1',self.port));listener.listen(4)
        return listener

    def run(self):
        i,m,t,c,p=self.i,self.m,self.t,self.c,self.p
        from app import game_bank_action as b,kitchen_action
        while not self.active:
            actions=dict(issue=self.issue,activate=self.activate) if self.role=='pizzeria' else dict(redeem=self.redeem)
            self.step(actions,wait=True)
        for role,peer in self.roster['peers'].items():
            if role!=self.role:i.save(self.folder/'trusted'/(role+'.json'),peer)
        i.save(self.folder/'public_peers.json',self.roster)
        pinned=i.CheckedTransportMaterial.acquire(self.folder,self.roster,self.own,self.build.identity,expected_setup=self.setup,field_role=self.role if self.field else None)
        self.scene=m.SHARED_SALE
        now=int(time.time());expiry=self.invite['value']['until']
        c.require(now<expiry,'shared_membership_expired')
        self.until=expiry
        if self.field or self.invite['value']['version']==ADMISSION:
            member=self.read('admission.json')
            checked=c.verify(member['invitation'],self.roster['peers']['pizzeria']['public_keys'],PURPOSE,c.sha(self.roster))
            c.require(member['roster']==self.roster and checked['roles'][self.role]==c.sha(self.own)
                      and checked['world']==self.world and checked['until']==expiry,'field_advice_signed_membership')
            i.save(self.folder/'field_verified_membership.json',dict(membership=c.sha(member),own=c.sha(self.own),pid=os.getpid()))
        self.policy=m.policies(self.roster['peers']['pizzeria']['public_keys'],transport_binding=c.sha(self.roster),scene=self.scene)
        self.pins=json.loads(self.build.manifest_bytes)['pins']
        scope=dict(root=self.cap.root_id,process_id=os.getpid(),run_id=self.world,policy=self.policy,
            contexts=m.contexts(scene=self.scene),key_id=self.cap.key_id,public_config_sha256=c.sha(self.roster),
            issued_at=now,valid_until=expiry,menu_work_source_sha256=self.pins['app/game_menu_work.py'],
            provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
        m._save(self.folder/'grant.json',scope);m.bind_owner_scope(self.folder,scope,transport_material=pinned)
        if self.field:
            ports=self.start['field_routes']
            expected={'customer':set(PORTS),'pizzeria':{'drs'},'bank':set(),'kitchen':set()}[self.role]
            c.require(set(ports)==expected and all(type(v) is int and 1024<=v<=65535 for v in ports.values())
                      and len(set(ports.values()))==len(ports),'field_routes')
            for name in PORTS:
                c.require(self.roster['peers'][name]['endpoint']==dict(host='127.0.0.1',port=PORTS[name]),'field_advertised_endpoint')
            self.network.install_field_routes({('127.0.0.1',PORTS[name]):('127.0.0.1',port) for name,port in ports.items()})
        elif 'guest_ports' in self.start:
            ports=self.start['guest_ports']
            c.shape(ports,('drs','pizzeria','bank','kitchen'))
            c.require(self.role=='customer' and len(set(ports.values()))==4 and all(
                type(v) is int and 1024<=v<=65535 for v in ports.values()),'guest_route_ports')
            routes={t.peer_endpoint(self.roster['peers'][role]):('127.0.0.1',port) for role,port in ports.items()}
            c.require(len(routes)==4 and not set(routes).intersection(routes.values()),'guest_routes_overlap')
            self.network.install_guest_routes(routes)
        self.context=t.Context(self.folder,self.roster,self.own,self.cap,self.keys,capture_plaintext=False)
        targets={'customer':('drs','pizzeria','bank','kitchen'),'pizzeria':('drs',),'bank':(),'kitchen':()}[self.role]
        self.context.route=self.network.destination
        self.network.connects={self.network.destination(t.peer_endpoint(self.roster['peers'][role])) for role in targets}
        private=self.folder/'private'
        action_folder=private/'bank' if self.role=='bank' else self.folder
        action_folder.mkdir(exist_ok=True,mode=0o700)
        keys={role:peer['public_keys'] for role,peer in self.roster['peers'].items()}
        self.boot=dict(public_keys=keys,initial_bank_keys=keys['bank'],initial_kitchen_keys=keys['kitchen'],
                      run_id=self.world,menu_roster_sha256=c.sha(self.roster))
        base=dict(root=self.cap.root_id,process_id=os.getpid(),run_id=self.world,key_id=self.cap.key_id,
              source_build=self.build.identity,epoch=1,issued_at=now,valid_until=expiry,provider_calls_allowed=0,real_bank_actions_allowed=0)
        if self.role in ('bank','customer'):
            caps={'bank':['READ_GAME_OUTCOME','GAME_BANK_DEBIT','GAME_CART_SCOPE'],
                'customer':['WALLET_PRESENT_GAME_INPUT','READ_GAME_OUTCOME','REQUEST_KITCHEN_TICKET',
                            'RECONCILE_KITCHEN_TICKET','READ_KITCHEN_OUTCOME']}[self.role]
            action=dict(base,policy=p.SHARED_CART_POLICY,capabilities=caps,bank_action_source_sha256=self.pins['app/game_bank_action.py'])
            m._save(action_folder/'game_grant_1.json',action);b.bind_owner(action_folder,action)
        if self.role=='kitchen':
            from app import network08_kitchen_protocol as k
            action_folder=private/'kitchen';action_folder.mkdir(mode=0o700)
            action=dict(base,service='kitchen',policy=k.policy(False,quote_cart=True,shared=True),
                        capabilities=['READ_KITCHEN_OUTCOME','ISSUE_SIMULATED_KITCHEN_TICKET'],
                        merchant_action_source_sha256=self.pins['app/kitchen_action.py'])
            if self.stock_binding:action['capabilities'].append('RESERVE_MANAGED_STOCK')
            m._save(action_folder/'merchant_grant_1.json',action);kitchen_action.bind_owner(action_folder,action)
        self.show(stage='ADMITTED',expires=expiry,exchange=None,roster=None)
        if self.role=='customer':self.customer()
        elif self.role=='bank':self.bank(action_folder)
        elif self.role=='pizzeria':self.merchant()
        else:self.kitchen(action_folder)

    def sample_instrument(self):
        # Only the two local instrument owners receive this transient setup.
        checked=self.start.pop('private_setup')
        self.c.shape(checked,('cardholder','challenge'))
        self.c.require(re.fullmatch(r'TRAINING_[A-Z0-9]{24}',checked['cardholder']) and
                       re.fullmatch('[0-9]{3}',checked['challenge']),'shared_private_instrument')
        return dict(cardholder=checked['cardholder'],PAN='4242424242424242',expiry='12/34'),checked['challenge']

    def customer(self):
        from app import shared_cart, wallet_contract, settlement_tariff as fee
        i,m,c=self.i,self.m,self.c
        data,challenge=self.sample_instrument()
        private=self.folder/'private/wallet';private.mkdir(mode=0o700)
        reference='walletref:'+os.urandom(32).hex().translate(str.maketrans('0123456789abcdef','abcdefghijklmnop'))
        cell='cell-'+os.urandom(16).hex()+'.json'
        i.save(private/cell,data,private=True)
        i.save(private/'mapping.json',dict(version=wallet_contract.MODE,reference=reference,cell=cell),private=True)
        i.save(self.folder/'wallet_owner_anchor.json',self.public)
        owner=shared_cart.Customer(self.build,self.folder,self.cap,self.keys,self.context,self.network,
                    challenge=challenge,source_pin=self.pins['app/wallet_action.py'],show=self.show,
                    live_author=self.start.get('live_author'))
        owner.stock_binding=self.stock_binding
        def home_cart(proof):
            from app.home_trade import prepare
            prepare(owner,proof)
        def import_terms(data):
            self.context.current()
            c.shape(data,('activation','acceptance'))
            respect_terms(self,data['activation'],data['acceptance'])
            self.show(tariff=fee.shared_terms(self.folder,self.roster,data['activation'],data['acceptance']))
        def revoke(pin):
            c.require(pin==self.world,'shared_revoke_exact_world')
            i.save(self.folder/'wallet_revoked.json',dict(world=self.world))
            # The read-only verified menu and historical order stay visible.
            self.show(revoked=True)
        self.show(live_author_enrolled=owner.live_author is not None)
        actions=dict(home_cart=home_cart,home_confirm=lambda args:owner.confirm(args['proposal'],home_confirmation=args['proof']),next_order=owner.next_order,prepare_live=owner.prepare_live,import_live=owner.import_live,terms=import_terms,discover=lambda _:owner.discover_current(),propose=owner.propose_cart,
             decline=owner.decline,confirm=owner.confirm,reconcile=lambda _:owner.order_action('reconcile'),
             ticket=lambda _:owner.order_action('ticket'),revoke=revoke)
        from app.purchase_trace import NAMES
        for name in actions.keys() & NAMES.keys():
            fn=actions[name]
            actions[name]=lambda value,name=name,fn=fn:owner.traced_action(name,fn,value)
        while True:self.step(actions,wait=True)

    def merchant(self):
        from app.network10_scene import OwnerScene
        from app.free_play_quote import initial_catalogue
        from app import settlement_tariff as fee
        i,m,t,c,p=self.i,self.m,self.t,self.c,self.p
        def event(label,value):
            if label=='source_published':m._save(self.folder/f"published_{value['revision']}.json",value)
        owner=m.Producer(self.folder,self.cap,self.keys,{},event,scene=self.scene)
        owner.discovery=t.DiscoveryClient(self.context,self.cap,self.keys,'pizzeria')
        view=OwnerScene(owner,self.policy['producer'])
        pending=None
        pending_sequence=None
        def home_link(signer):
            from app.home_trade import merchant_link
            self.show(home_sale=merchant_link(self,owner,signer))
        from app.network14_contract import wire_item, public_item
        def visible_menu():
            native=view.snapshot()
            return dict(native,items=[dict(row,item=public_item(row['item'])) for row in native['items']])
        def native_rows(rows):
            return [dict(row,item=wire_item(row['item'])) for row in rows]
        def preview_catalogue(change):
            nonlocal pending,pending_sequence
            self.context.current()
            c.shape(change,('previous_revision','items'))
            revision=view.snapshot()['revision']
            c.require(type(change['previous_revision']) is int and change['previous_revision']==revision
                and revision+1 in m.SHARED_MENU_REVISIONS,'shared_menu_preview_revision')
            m.pure.compute('catalogue_offer',dict(items=native_rows(change['items']),revision=revision+1,currency='GAME_EUR',bank_root=p.BANK_ROOT))
            pending=dict(previous_revision=revision,items=change['items'])
            pending_sequence=self.view['completed']+1
            price=next((row['unit_price_minor'] for row in change['items'] if row['item']=='mushroom'),None)
            self.show(preview=dict(mushroom_minor=price,items=change['items'],digest=c.sha(pending)))
        def preview(price):
            c.require(type(price) is int and 100<=price<=100000,'shared_menu_preview')
            menu=visible_menu()
            c.require(any(row['item']=='mushroom' for row in menu['items']),'shared_mushroom_not_in_menu')
            rows=[dict(row,unit_price_minor=price) if row['item']=='mushroom' else row for row in menu['items']]
            preview_catalogue(dict(previous_revision=menu['revision'],items=rows))
        def publish(pin):
            c.require(pending and c.sha(pending)==pin,'shared_menu_exact_preview')
            from app.home_trade import publication_origin
            origin=publication_origin(self,pending,pending_sequence)
            view.command('publish',dict(pending,items=native_rows(pending['items'])))
            self.published_role=dict(origin,body=c.sha(owner.sources[max(owner.sources)]['body'])) if origin else None
            self.show(stage='MENU_READY',menu=visible_menu(),preview=None)
        def accept_tariff(activation):
            self.context.current()
            proposal=fee.activation(activation,self.roster,int(time.time()))
            accepted=c.sign(self.cap,self.keys,'MERCHANT_TARIFF_ACCEPTANCE',
                dict(activation_sha256=c.sha(activation),offer_sha256=c.sha(proposal['offer']),actor=p.PIZZERIA,world=self.world),
                fee.OWNER_DOMAIN)
            agreement=fee.shared_terms(self.folder,self.roster,activation,accepted)
            self.show(tariff=agreement,exchange=dict(activation=activation,acceptance=accepted))
        def settle(value):
            # A public bank statement reaches the merchant only. No customer ledger crosses this boundary.
            c.shape(value,('order','signed'))
            body=fee.verify_statement(value['signed'],self.boot['public_keys']['bank'],value['order'])
            historical=fee.get(self.folder/'tariffs',body['applied']['activation_sha256']+'.json')
            act=fee.activation(historical['activation'],self.roster,value['order']['confirmed_at'])
            c.require(body['applied']==dict(offer=act['offer'],activation_sha256=c.sha(historical['activation']),
                acceptance_sha256=c.sha(historical['acceptance'])) and body['world']==self.world,'shared_settlement_applicable')
            m._save(self.folder/'settlements'/(c.sha(value['order'])+'.json'),value)
            if not (self.folder/'merchant_settlement.json').exists():
                m._save(self.folder/'merchant_settlement.json',value)
            result={name:body[name] for name in ('order_id','gross','fee','net','currency')}
            self.record_order(result)
        actions=dict(home_link=home_link,preview=preview,preview_catalogue=preview_catalogue,publish=publish,accept_tariff=accept_tariff,settlement=settle)
        with self.listen() as listener:
            m._save(self.folder/'menu_inputs/1.json',dict(item='pepperoni',revision=1,currency='GAME_EUR',unit_price_minor=1350,bank_root=p.BANK_ROOT))
            m._save(self.folder/'menu_inputs/2.json',initial_catalogue(p.BANK_ROOT))
            for rev in (1,2):owner.build(rev,self.policy['producer'])
            self.show(stage='MENU_READY',menu=visible_menu())
            owner.serve(t.GateServer(listener,self.context,owner_step=lambda:self.step(actions)),
                        dict(own_policy=self.policy['producer'],requester_policy=self.policy['recipient'],
                             peer_keys=self.boot['public_keys']['customer'],contexts=m.contexts(scene=self.scene)),1)

    def bank(self,action_folder):
        from app import settlement_tariff as fee, settlement_native, wallet_bank, shared_wallet
        i,c=self.i,self.c
        from app import guest_instrument
        delivery=guest_instrument.issue(self)
        data,challenge=self.sample_instrument()
        private=self.folder/'private/issuer';private.mkdir(mode=0o700)
        i.save(private/'test_record.json',dict(data,initial_balance_minor=8000),private=True)
        bank=wallet_bank.WalletBank(self.folder,action_folder,self.cap,self.keys,self.boot,1,
            wallet_bank.QuoteIssuer(self.folder,challenge),self.context,
            withhold_ack=True,quote_cart=True,shared_contract=shared_wallet)
        offer=fee.offer(self.world,self.build.identity,int(time.time()),self.until)
        current_activation=None
        def preview_tariff(basis_points):
            nonlocal offer
            bank.current('GAME_BANK_DEBIT')
            c.require(current_activation is not None and (self.folder/'shared_current_terms.json').exists()
                and self.read('shared_current_terms.json')['activation']==current_activation,'shared_tariff_requires_accepted_version')
            offer=fee.offer(self.world,self.build.identity,int(time.time()),self.until,basis_points=basis_points,
                            previous=c.sha(current_activation))
            self.show(stage='TARIFF_REVIEW',offer=offer,offer_sha256=c.sha(offer))
        def activate(pin):
            nonlocal current_activation
            c.require(pin==c.sha(offer),'shared_bank_exact_tariff_approval')
            bank.current('GAME_BANK_DEBIT')
            if current_activation and current_activation['value']['offer']==offer:
                self.show(exchange=current_activation,stage='BANK_ACTIVE')
                return
            c.require(offer.get('previous_activation_sha256')==(c.sha(current_activation) if current_activation else None),
                      'shared_bank_stale_tariff')
            group=self.routes.next_group() if current_activation is not None else self.routes
            machine=settlement_native.Machine(group,offer,lambda:bank.current('GAME_BANK_DEBIT'),shared=True)
            machine.pool=self.routes
            activation=c.sign(self.cap,self.keys,'BANK_TARIFF_ACTIVATION',
                dict(actor=self.p.BANK_ROOT,offer=offer,qualification=c.sha(machine.qualification)),fee.OWNER_DOMAIN)
            fee.activation(activation,self.roster,int(time.time()))
            self.m._save(self.folder/'activations'/(c.sha(activation)+'.json'),activation)
            if current_activation is None:
                bank.ledger.db.execute('INSERT INTO tariff_scope VALUES(1,?)',(c.sha(activation),))
            else:
                changed=bank.ledger.db.execute('UPDATE tariff_scope SET active=? WHERE id=1 AND active=?',
                    (c.sha(activation),c.sha(current_activation))).rowcount
                c.require(changed==1,'shared_bank_previous_activation')
            current_activation,bank.fee_machine=activation,machine
            self.show(stage='BANK_ACTIVE',exchange=activation)
        bank.stock_binding=self.stock_binding
        def import_terms(data):
            c.shape(data,('activation','acceptance'))
            self.context.current()
            c.require(data['activation']==current_activation,'shared_activation_bytes')
            respect_terms(self,data['activation'],data['acceptance'])
            self.show(tariff=fee.shared_terms(self.folder,self.roster,data['activation'],data['acceptance']))
        self.show(stage='TARIFF_REVIEW',wallet_delivery=delivery,offer=offer,offer_sha256=c.sha(offer),account=bank.ledger.validate())
        try:
            with self.listen() as listener:
                def accept(frame):
                    bank.receive(frame)
                    account=bank.ledger.validate()
                    original=getattr(bank,'latest_settlement',None)
                    if original:
                        value=original['signed']['value']
                        self.record_order({key:value[key] for key in ('order_id','gross','fee','net','currency')},
                                          stage='POSTED',exchange=original,account=account)
                self.service(listener,dict(preview_tariff=preview_tariff,activate_tariff=activate,terms=import_terms),accept)
        finally:bank.ledger.db.close()

    def kitchen(self,action_folder):
        from app import network08_kitchen_service as service
        c=self.c
        kitchen=service.Kitchen(action_folder,self.cap,self.keys,self.boot,1,self.context,
                                withhold_ack=False,second_order=False,scene=self.scene)
        self.show(stage='KITCHEN_READY',counts=kitchen.ledger.validate())
        try:
            with self.listen() as listener:
                def accept(frame):
                    kitchen_wire='green.network08_kitchen_wire.v01'
                    domains={kitchen_wire:('REQUEST',)}
                    if self.stock_binding:
                        from app import kitchen_stock_checkout as stock
                        domains[stock.WIRE]=('RESERVE','READ')
                    msg=frame.receive_typed(domains)
                    if msg['version']!=kitchen_wire:
                        reply=stock.kitchen_reply(kitchen,msg['value'],self.stock_binding,self.stock_exchange,msg['kind'])
                        frame.send(stock.WIRE,'RESULT',reply)
                        return
                    reply,cut=kitchen.handle(msg['value'])
                    c.require(not cut,'shared_kitchen_unexpected_cut')
                    frame.send('green.network08_kitchen_wire.v01','RESPONSE',reply)
                    result=reply['value']
                    if result['receipt']:
                        body=result['receipt']['value']
                        self.record_order({key:body[key] for key in ('order_id','ticket_id','state','amount_minor')},
                                          stage='KITCHEN_ACCEPTED',counts=kitchen.ledger.validate())
                self.service(listener,{},accept)
        finally:kitchen.ledger.close()

    def service(self,listener,actions,handler):
        count=0
        while True:
            self.step(actions)
            if not select.select([listener],[],[],.25)[0]:continue
            frame=self.context.accept(listener,('customer',))
            if frame is None:continue
            count+=1
            try:
                self.c.require(count<=64,'shared_peer_request_budget')
                handler(frame)
            except (ValueError,EOFError,OSError) as error:
                code=str(error) if re.fullmatch('[a-z0-9_]{1,120}',str(error)) else type(error).__name__
                self.m._save(self.folder/f'receiver_refused_{count}.json',dict(code=code,retry=False))
            finally:frame.close()


def respect_terms(seat,activation,acceptance):
    from app import settlement_tariff as fee
    c=seat.c
    body=fee.activation(activation,seat.roster,int(time.time()))
    received=c.verify(acceptance,seat.boot['public_keys']['pizzeria'],'MERCHANT_TARIFF_ACCEPTANCE',fee.OWNER_DOMAIN)
    c.require(received==dict(activation_sha256=c.sha(activation),offer_sha256=c.sha(body['offer']),
                            actor=seat.p.PIZZERIA,world=seat.world),'shared_tariff_consent_join')


def main():
    folder=Path(sys.argv[1]).absolute()
    start=json.loads(sys.stdin.readline(65536))
    entry=runpy.run_path(str(CODE/'config/pilot_cli.py'),run_name='shared_world_source_entry')
    build=entry['admit_sources']();entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    from app import network08_transport as transport
    seat=Session(build,folder,start)
    try:seat.run()
    except transport.OwnerStopped:
        seat.show(stage='CLOSED',exchange=None,roster=None)
        seat.i.save(folder/'closure.json',dict(status='CLOSED',role=seat.role,world=seat.world,provider_calls=0))


if __name__=='__main__':main()
