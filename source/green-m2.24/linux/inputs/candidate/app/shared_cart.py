"""Public controlled cart proposal and verified native pricing for a shared world."""
import time
from . import network08_menu as m, network11_cart, shared_wallet as w
from . import network10_scene, wallet_scene, wallet_local, wallet_contract
from . import checkout_statement, game_bank_action as action, network08_identity as identity
from . import settlement_tariff as tariff
from . import typed_cart, network14_contract as bridge, shared_cart_author as authoring

c,p=w.c,w.p
class Customer(wallet_scene.Customer):
    contract=w

    def __init__(self,*args,challenge,source_pin,show,live_author=None):
        super().__init__(*args,challenge=challenge,source_pin=source_pin)
        self.show=show
        from .purchase_trace import Purchase
        self.trace=Purchase(self.folder)
        self.selected_cart=None
        self.proposal_number=0
        self.completed_orders=[]
        self.live_case=None
        self.live_author=live_author
        if live_author is not None:
            bridge.shape(live_author,'public_key runtime_build','shared_live_author_shape')
            c.require(bridge.hash_value(live_author['public_key']) and
                      live_author['runtime_build']==self.context.config['source_build'],'shared_live_author_exact_build')
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        self.controlled_signer=Ed25519PrivateKey.generate()

    def discover_current(self):
        m.current_owner_scope()
        c.require(not self.attempted,'shared_payment_already_started')
        network10_scene.CustomerScene.discover_current(self, refresh_shared=True)
        self.display_menu()

    def display_menu(self):
        body=self.record['bundle']['body']
        self.show(menu=dict(revision=self.offer['revision'],items=self.offer['items'],body_sha256=c.sha(body),
            publisher=self.record['descriptor']['value']['publisher_root_id']),
            stage='PROPOSAL' if self.selected_cart else 'MENU_VERIFIED')

    def current_cart_menu(self, expected):
        network10_scene.CustomerScene.discover_current(self)
        if c.sha(self.record['bundle']['body'])!=expected:
            self.display_menu()
            raise ValueError('shared_proposal_menu_changed')

    def traced_action(self, name, fn, value):
        with self.trace.action(name):
            result=fn(value)
        if self.checkout_status=='TICKET_RECEIVED' and self.completed_orders and self.trace.published is None:
            try:
                purchase=wallet_local.read_control(self.order_folder,'network10_purchase.json')
                ref=self.trace.finish(purchase['order'],purchase['statement'],purchase['receipt'])
                self.completed_orders[-1]['trace']=ref
                self.show(result=self.completed_orders[-1],orders=list(self.completed_orders))
            except Exception:
                self.trace.failed=True
                self.show(trace_warning='The purchase was recorded. Trace readback is unavailable.')
        return result

    def cart_case(self,question):
        m.current_owner_scope()
        c.require(self.record is not None and self.offer['revision'] in m.SHARED_MENU_REVISIONS and self.selected_cart is None and not self.attempted,
                  'shared_cart_proposal_scope')
        self.current_cart_menu(c.sha(self.record['bundle']['body']))
        body=self.record['bundle']['body']
        self.check(self.record)
        return authoring.make_case(self.context.config['run_id'],c.sha(body),body['offer'],question)

    def prepare_live(self,question):
        c.require(self.live_author is not None,'shared_live_author_not_enrolled')
        case=self.cart_case(question)
        self.live_case=case
        path=self.folder/('cart_case_'+bridge.digest(case))
        identity.save(path.with_suffix('.json'),case)
        identity.save(path.with_suffix('.txt'),authoring.document(case),raw=True)
        self.show(live_case=dict(case=case,criterion=typed_cart.CRITERION,
                  document=authoring.document(case).decode()),stage='AUTHOR_INPUT_READY')

    def import_live(self,packet):
        c.require(self.live_case is not None and self.live_author is not None,'shared_live_case_required')
        product = bridge.verified_packet(packet,self.live_author['public_key'],'LIVE',case_domain='shared-cart-case')
        # Renew the read disclosure after the model session, under the existing
        # peer contract. A fresh disclosure may carry only the original menu body.
        m.current_owner_scope()
        self.discovery.send('DISCOVER', dict(revision='CURRENT'))
        found = self.discovery.receive()
        c.require(found['kind'] == 'FOUND', 'shared_live_current_menu_unavailable')
        descriptor = found['value']['descriptor']
        c.require(descriptor == self.record['descriptor'], 'shared_author_case_changed')
        request, status = self.status(descriptor, m.MENU_QUOTE_TASKS[self.offer['revision']])
        received = self.io(request)
        c.require(received['kind'] == 'BUNDLE', 'shared_live_current_menu_bundle')
        record = dict(descriptor=descriptor, request=request, status=status, bundle=received['value'])
        checked = self.check(record)
        c.require(checked['body_sha256'] == self.live_case['body_sha256'], 'shared_author_case_changed')
        m.exchange.Budget(self.folder/'budgets'/(request['task_ref']+'.json'),
                          request['task_ref']).received_body(len(c.canonical(record['bundle']['body'])))
        self.record = record
        c.require(product['version']==typed_cart.PACKET,'shared_live_typed_product_required')
        self.accept_author(packet,self.live_case,'LIVE',self.live_author['public_key'])

    def propose_cart(self,question):
        case=self.cart_case(question)
        statement=authoring.controlled_statement(case)
        result_sha=bridge.digest(dict(label=authoring.LABEL,statement=statement,case=case))
        proof=dict(task_id='control-task:'+bridge.digest(case),result_id='control-result:'+result_sha,
                   result_sha256=result_sha,model_dispatches=0,model_completions=0,label=authoring.LABEL)
        packet=bridge.sign_packet(self.controlled_signer,'CONTROLLED','shared-cart-case:'+bridge.digest(case),
            authoring.document(case),self.context.config['source_build'],statement,proof)
        self.accept_author(packet,case,'CONTROLLED',self.controlled_signer.public_key().public_bytes_raw().hex())

    def accept_author(self,packet,case,mode,public_key):
        question=case['question']
        c.require(self.cart_case(question)==case,'shared_author_case_changed')
        body=self.record['bundle']['body']
        checked=self.check(self.record)
        product=bridge.verified_packet(packet,public_key,mode,case_domain='shared-cart-case')
        c.require(product['case_id']=='shared-cart-case:'+bridge.digest(case)
                  and product['input_sha256']==bridge.sha(authoring.document(case))
                  and product['runtime_build']==self.context.config['source_build'],'shared_author_exact_case')
        if mode=='LIVE':
            c.require(product['version']==typed_cart.PACKET,'shared_live_typed_product_required')
            held=product['checked_cart']
            c.require((held['world'],held['menu_revision'],held['menu_sha256'])==
                      (case['world'],case['revision'],case['body_sha256']), 'cart_transfer_menu')
            quantities=typed_cart.quantities(held['selection'],case)
            if quantities is None:
                c.require(held['draft'] is None, 'cart_clarification_has_draft')
                identity.save(self.folder/('clarification_'+bridge.digest(packet)+'.json'),packet)
                self.live_case=None
                self.show(stage='CLARIFICATION',live_case=None,proposal=None,clarification=held['selection']['clarification'])
                return
        else:
            quantities=authoring.quantities(product['statement'],case)
        author=dict(author=authoring.LABEL if mode=='CONTROLLED' else 'VERIFIED_GREEN_PUBLIC_PROPOSAL',
                    quantities=quantities,
                    task_id=product['task_id'],result_id=product['result_id'],
                    proof_sha256=product['proof_sha256'],packet_sha256=bridge.digest(packet))
        material=dict(offer=body['offer'],quantities=author['quantities'],body_sha256=c.sha(body))
        self.proposal_number+=1
        path=self.folder/f'proposal_work_{self.proposal_number}'
        path.mkdir(mode=0o700)
        def current():
            m.current_owner_scope()
            verified=self.check(self.record)
            c.require(verified==checked,'shared_cart_source_changed')
            return dict(offer=c.sha(body),proposal=c.sha(author),request_sha256=c.sha(question))
        work=m._work(p.CUSTOMER,f'task:shared_cart:proposal:{self.proposal_number}','catalogue_draft',
                     material,current,path,None)
        cart=work['output']
        if mode=='LIVE':
            c.require(cart==held['draft'],'cart_transfer_native_total_changed')
            author.update(green_work_ref=product['work_ref'],green_work_sha256=product['work_sha256'],
                          selected_product_sha256=product['architect_product_sha256'])
        c.require(cart['total_minor']<=p.QUOTE_CART_POLICY['max_order_amount_minor'],'shared_cart_over_world_cap')
        proposal=dict(version='green.shared_cart_proposal.v01',world=self.context.config['run_id'],
                      tariff_sha256=c.sha(tariff.agreement(self.folder,self.context.config,int(time.time()))),
                      question_sha256=c.sha(question),author=author,cart=cart,body_sha256=c.sha(body),
                      work_ref=work['artifact']['artifact_id'],work_sha256=c.sha(work))
        proposal['proposal_sha256']=c.sha(proposal)
        identity.save(self.folder/f'proposal_{self.proposal_number}.json',proposal)
        identity.save(self.folder/f'author_{self.proposal_number}.json',
                      dict(case=case,packet=packet,public_key=public_key))
        self.selected_cart=proposal
        self.live_case=None
        self.show(proposal=proposal,live_case=None,stage='PROPOSAL',error=None)

    def decline(self,pin):
        m.current_owner_scope()
        selected=self.selected_cart
        c.require(selected is not None and selected['proposal_sha256']==pin and not self.attempted,'shared_decline_exact')
        identity.save(self.folder/f'decline_{self.proposal_number}.json',dict(proposal_sha256=pin,state='DECLINED_NO_EFFECT'))
        self.selected_cart=None
        self.show(proposal=None,stage='DECLINED')

    def confirm(self,pin,*,home_confirmation=None):
        current=m.current_owner_scope()
        c.require(not (self.folder/'wallet_revoked.json').exists(),'shared_wallet_revoked')
        selected=self.selected_cart
        c.require(selected is not None and selected['proposal_sha256']==pin and not self.attempted,'shared_confirm_exact')
        if selected['author']['author']=='VERIFIED_GREEN_PUBLIC_PROPOSAL':
            typed_cart.require_spend(selected['cart'])
        self.current_cart_menu(selected['body_sha256'])
        if selected['author']['author']=='EXPLICIT_HOME_CART_SELECTION':
            from .home_trade import verify_selection
            c.require(home_confirmation is not None and
                      all(home_confirmation[k]==self.home_proof[k] for k in ('turn','offer','quantities')) and
                      home_confirmation['request']['nonce']!=self.home_proof['request']['nonce'],'home_fresh_confirm_required')
            verify_selection(self,home_confirmation)
        c.require(not (self.folder/'wallet_revoked.json').exists(),'shared_wallet_revoked')
        applied=tariff.agreement(self.folder,self.context.config,int(time.time()))
        c.require(c.sha(applied)==selected['tariff_sha256'],'shared_proposal_tariff_changed')
        c.require(self.offer['revision']==selected['cart']['source_revision'] and
                  c.sha(self.record['bundle']['body'])==selected['body_sha256'],'shared_proposal_menu_changed')
        order_cart=selected['cart']
        context=self.context;now=int(time.time())
        verified=self.check(self.record)
        until=min(current['valid_until'],applied['offer']['valid_until'],verified['effective_end'],now+m.GAME_LIFETIME)
        c.require(now<until,'shared_wallet_mandate_expired')
        q=dict(proposal=pin,body=selected['body_sha256'],revision=order_cart['source_revision'],work_ref=selected['work_ref'],
               work_sha256=selected['work_sha256'],cart=c.sha(order_cart['lines']),amount_minor=order_cart['total_minor'])
        mandate=dict(version=w.MODE,world=context.config['run_id'],build=context.config['source_build'],wallet_root=p.CUSTOMER,
            bank_root=p.BANK_ROOT,bank_anchor=c.sha(context.config['peers']['bank']['public_keys']),
            customer_anchor=c.sha(context.identity['public_keys']),merchant=p.PIZZERIA,currency='GAME_EUR',
            amount_minor=q['amount_minor'],cart=order_cart['lines'],cart_sha256=q['cart'],quote=q,uses=1,issued_at=now,valid_until=until,
            tariff=c.sha(applied))
        mandate['mandate_id']='mandate:'+c.sha(mandate)
        identity.save(self.order_folder/'wallet_owner_mandate.json',
                      c.sign(context.cap,context.keys,'WALLET_QUOTE_OWNER_MANDATE',mandate,w.MANIFEST))
        reference=wallet_local.read_control(self.folder,'private/wallet/mapping.json')['reference']
        if not self.completed_orders:
            self.memory.register(reference,current['valid_until'])
        self.selection=self.memory.select(dict(proposal=wallet_contract.LOOKUP,quote_sha256=pin),mandate)
        self.case={'offer_sha256':q['body']}
        self.prompt=dict(intent_id='gameintent:'+m.secrets.token_hex(16),proposal_sha256=pin)
        self.post(self.prompt)
        self.show(stage=self.checkout_status,order_id=self.first[0]['order_id'] if self.first else None)

    def prepare_order(self,intent,mandate,grant,order_current):
        pointer=self.current_pointer(self.record['descriptor'])
        request,status=self.status(self.record['descriptor'],m.shared_order_task(mandate['quote']['revision'],len(self.completed_orders)+1),use='GAME_ORDER')
        got=self.io(request)
        c.require(got['kind']=='BUNDLE','shared_cart_effect_bundle')
        record=dict(descriptor=self.record['descriptor'],request=request,status=status,bundle=got['value'])
        checked=self.check(record);body=got['value']['body']
        c.require(c.sha(body)==mandate['quote']['body'],'shared_cart_price_changed')
        m.exchange.Budget(self.folder/'budgets'/(request['task_ref']+'.json'),request['task_ref']).received_body(len(c.canonical(body)))
        cart=self.selected_cart
        draft=dict(version=network11_cart.DRAFT_VERSION,output=cart['cart'],work_ref=cart['work_ref'],work_sha256=cart['work_sha256'])
        draft['draft_id']='draft:'+c.sha(draft)
        now=int(time.time());end=min(checked['effective_end'],grant['valid_until'],mandate['valid_until'])
        c.require(order_current() and action.current_owner()==grant and now<end,'shared_cart_authority_current')
        order=dict(version=p.SHARED_CART_VERSION,run_id=mandate['world'],intent_id=intent['intent_id'],
            draft_id=draft['draft_id'],draft_sha256=c.sha(draft),offer_pointer_ref=pointer['pointer_id'],
            offer_body_sha256=c.sha(body),consumed_work_ref=draft['work_ref'],lines=draft['output']['lines'],
            cart_sha256=mandate['cart_sha256'],amount_minor=mandate['amount_minor'],currency=mandate['currency'],
            payer=p.CUSTOMER,payee=p.PIZZERIA,bank=p.BANK_ROOT,confirmed_at=now,valid_until=end,source_revision=body['source_revision'])
        order['order_id']='gameorder:'+c.sha(order)
        w.validate_terms(mandate,order)
        consent='permission:shared_cart:'+c.sha(dict(mandate=mandate['mandate_id'],intent=intent))
        review=action.scoped_review('shared:confirmed_cart:'+c.sha(order),dict(order=order,verified=checked),
            dict(exact_owner_mandate=True,exact_current_offer=True,exact_native_cart=True,game_only=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref=consent)
        c.require(review[2].decision=='ACCEPT','shared_cart_root_refused')
        evidence=dict(record,draft=draft,customer_decision_ref=review[2].decision_id,consent_ref=consent)
        network11_cart.check_agreement(order,evidence,self.policy,int(time.time()),{}, {})
        m._save(self.order_folder/'shared_order.json',dict(order=order,source=evidence,root=action.root_plain(review)))
        return order,evidence

    def order_action(self,name):
        m.current_owner_scope()
        c.require(self.first is not None,'shared_order_not_started')
        order,_=self.first;key=order['order_id']
        if self.checkout_status.startswith('STOCK_'):
            c.require(name=='reconcile' and self.checkout_status=='STOCK_RESERVATION_UNKNOWN','stock_original_check_only')
            from .kitchen_stock_checkout import customer_reserve
            customer_reserve(self,*self.first,self.stock_binding,read_only=True)
            return
        if self.checkout_status=='TICKET_RECEIVED' or (name=='reconcile' and self.checkout_status=='PAYMENT_CONFIRMED'):
            return
        if name=='reconcile':self.reconcile(key)
        elif name=='ticket':self.ticket(key)
        self.show(stage=self.checkout_status,order_id=key)
        if self.received is not None:
            receipt=wallet_local.read_control(self.order_folder,'network10_purchase.json')
            result=dict(order_id=key,amount_minor=order['amount_minor'],source_revision=order['source_revision'],
                ticket=receipt['receipt']['value']['ticket_id'],payment='POSTED',kitchen='TICKET_ISSUED')
            self.completed_orders.append(result)
            self.show(result=result,orders=list(self.completed_orders))

    def next_order(self,previous):
        m.current_owner_scope()
        c.require(self.first is not None and self.checkout_status=='TICKET_RECEIVED' and self.completed_orders
                  and self.completed_orders[-1]['order_id']==previous==self.first[0]['order_id']
                  and len(self.completed_orders)<p.SHARED_CART_POLICY['max_orders'],'shared_next_order_scope')
        from .purchase_trace import Purchase
        self.trace=Purchase(self.folder)
        self.order_folder=self.folder/'orders'/str(len(self.completed_orders)+1)
        self.order_folder.mkdir(mode=0o700,parents=True)
        self.memory.evidence_folder=self.order_folder
        self.first=self.statement=self.case=self.selection=self.prompt=self.received=self.selected_cart=self.live_case=None
        self.attempted=self.ticket_started=self.payment_read_used=False
        self.checkout_status='READY'
        self.show(stage='MENU_VERIFIED',proposal=None,order_id=None,result=None,live_case=None,
                  orders=list(self.completed_orders))
