"""Ordinary Green customer view with one delegated, simulator-only purchase."""

import time

from . import game_bank_action as action, network08_identity as identity, network08_menu as menu
from . import network10_scene as scene, wallet_contract as w, wallet_local as local, wallet_action
from .network08_bank_channel import Enrollment, Context

c,p = w.c,w.payment


class FixedMerchant(scene.OwnerScene):
    routes=('refresh',)

    def snapshot(self):
        return dict(super().snapshot(),proposal_mode='READ_ONLY',bank_exercise=True)

    def command(self,name,body):
        c.require(name=='refresh','wallet_merchant_read_only')
        c.shape(body,())


class Customer(scene.CustomerScene):
    routes=('discover','wallet_register','wallet_select','wallet_pay','reconcile_payment','submit_first_ticket','quit')
    contract=w

    def __init__(self,*args,challenge,source_pin):
        super().__init__(*args,scene=self.contract.PROFILE)
        self.order_folder=self.folder
        self.challenge=challenge
        self.source_pin=source_pin
        self.memory=local.WalletMemory(self.folder,self.context)
        self.owner_keys=local.read_control(self.folder,'wallet_owner_anchor.json')
        expected=(p.CUSTOMER,) if self.contract.PROFILE==menu.SHARED_SALE else ('root:radik:wallet_owner',)
        c.require(c.keyset(self.owner_keys).root_ids==expected,'wallet_owner_identity')
        admission=self.folder/'wallet_green_admission.json'
        self.green_anchor=local.read_control(self.folder,admission.name) if admission.exists() or admission.is_symlink() else None
        self.case=self.selection=self.proposal=self.first=self.statement=None
        self.wallet_status='WALLET_NOT_SELECTED'
        self.payment_read_used=self.ticket_started=False

    def snapshot(self):
        state=super().snapshot()
        order=None if self.first is None else self.first[0]
        state.update(wallet_scene=True,bank_exercise=True,wallet_status=self.wallet_status,
            wallet_case=self.case,method_alias=None if self.selection is None else local.ALIAS,
            confirmation=self.prompt if self.selection is not None and not self.attempted else None,
            payment_order=None if order is None else dict(order_id=order['order_id'],
               order_alias='order-'+order['order_id'].split(':',1)[1][:12],
               amount_minor=order['amount_minor'],currency=order['currency']),
            reconciliation_available=self.checkout_status=='BANK_DELIVERY_UNKNOWN' and not self.payment_read_used,
            first_ticket_available=self.statement is not None and not self.ticket_started)
        return state

    def authority(self,envelope=None):
        scope=action.current_owner()
        c.require(w.CAPABILITY in scope['capabilities'] and scope['root']==p.CUSTOMER
            and local.read_control(self.folder,'wallet_owner_anchor.json')==self.owner_keys
            and not (self.folder/'wallet_revoked.json').exists(),'wallet_customer_scope')
        owned=local.read_control(self.order_folder,'wallet_owner_mandate.json')
        c.require(envelope is None or owned==envelope,'wallet_owner_mandate_changed')
        return owned,self.contract.validate_mandate(owned,self.owner_keys,self.context)

    def discover_current(self):
        super().discover_current()
        c.require(self.offer['revision']==1 and self.prompt is not None
            and (self.prompt['item'],self.prompt['quantity'],self.prompt['amount_minor'],self.prompt['currency'])==
            ('pepperoni',1,w.PRICE,w.CURRENCY),'wallet_exact_pepperoni_offer_unavailable')
        self.case=dict(version=w.MODE,world=self.context.config['run_id'],
            offer_sha256=c.sha(self.record['bundle']['body']),offer_revision=1,
            item=self.prompt['item'],quantity=self.prompt['quantity'],amount_minor=self.prompt['amount_minor'],
            currency=self.prompt['currency'],issuer=p.BANK_ROOT,payee=p.PIZZERIA)

    def register(self):
        registered=c.verify(local.read_control(self.folder,'wallet_registration.json'),self.owner_keys,
                            'WALLET_OWNER_REGISTRATION',w.MANIFEST)
        c.shape(registered,('version','world','reference','expires_at','customer'))
        c.require(registered['version']==w.MODE and (registered['world'],registered['customer'])==
            (self.context.config['run_id'],p.CUSTOMER),'wallet_registration_scope')
        self.memory.register(registered['reference'],registered['expires_at'])

    def select_method(self, envelope):
        c.require(self.case is not None and self.proposal is None and not self.attempted,'wallet_proposal_scope')
        admission=self.folder/'wallet_green_admission.json'
        if self.green_anchor is not None:
            c.require(local.read_control(self.folder,admission.name)==self.green_anchor,'wallet_green_admission_changed')
            admitted=w.green_admission(self.green_anchor,self.owner_keys,
                self.context.config['run_id'],self.context.config['source_build'])
            received=w.green_proposal(envelope,admitted,self.case)
        else:
            received=c.verify(envelope,self.owner_keys,'WALLET_CONTROLLED_PROPOSAL',w.MANIFEST)
            c.shape(received,('classification','world','case_sha256','proposal','role_boundary_sha256'))
            c.require(received['classification']=='CONTROLLED_NO_PROVIDER' and received['proposal']==w.LOOKUP
                and received['case_sha256']==c.sha(self.case) and received['world']==self.case['world'],
                'wallet_proposal_scope')
            c.hash_value(received['role_boundary_sha256'])
        _,mandate=self.authority()
        try:
            self.selection=self.memory.select(received,mandate)
        except ValueError as error:
            if error.args!=('wallet_lookup_missing_or_ambiguous',):
                raise
            self.wallet_status='WALLET_LOOKUP_UNAVAILABLE'
            return
        self.proposal=envelope
        identity.save(self.folder/'wallet_proposal.json',envelope)
        self.wallet_status='WALLET_SELECTED'

    def bank_context(self):
        enrollment=Enrollment.acquire(self.folder,self.context.config,recovery=self.bank_client.recovery)
        if self.bank_client.recovery:
            self.bank_client.network.admit_bank(enrollment)
        # Keep the exact enrollment verifier while opting the wallet connection
        # out of all raw recording, including authenticated HELLO frames.
        context=Context(self.folder,c.decode(enrollment.config_bytes),self.context.identity,
                        self.context.cap,self.context.keys,enrollment,capture_plaintext=False)
        context.route=self.context.route
        return context

    def response(self,context,request,envelope):
        response=c.verify(envelope,context.config['peers']['bank']['public_keys'],
                          'NETWORK08_BANK_RESPONSE',p.POLICY_SHA)
        c.shape(response,('version','request_ref','order_id','bank','recipient','state',
                          'merchant_statement','duplicate','epoch','reason'))
        c.require((response['request_ref'],response['order_id'],response['bank'],response['recipient'])==
            (request['request_id'],request['order']['order_id'],p.BANK_ROOT,p.CUSTOMER)
            and response['version']=='green.network08_bank_response.v01'
            and response['state'] in ('POSTED','REFUSED','REFUSED_AUTHORIZATION','UNKNOWN_NO_RETRY','NOT_FOUND_NO_RETRY')
            and type(response['duplicate']) is bool,'wallet_response_join')
        if response['state']=='POSTED':
            scene.statements.verify(response['merchant_statement'],request['order'],(self.bank_client.initial_bank,))
        else:
            c.require(response['merchant_statement'] is None or response['state']=='REFUSED','wallet_refusal_statement')
        return response

    def prepare_order(self,intent,mandate,grant,order_current):
        c.require(self.case['amount_minor']<=mandate['maximum_minor']
              and self.case['item']==mandate['item'] and self.case['quantity']==mandate['quantity'],
              'wallet_offer_outside_owner_mandate')
        return self.make_order(menu.MENU_TASKS[1],self.record,self.initial_draft,intent,grant,
                       order_current,'WALLET_DELEGATED_USE',authority_end=mandate['valid_until'])

    def observe_wallet(self,phase,order,ref=None):
        pass

    def post(self,intent):
        c.require(self.case is not None and self.selection is not None and not self.attempted
            and intent==self.prompt and not (self.order_folder/'wallet_use_claim.json').exists(),
            'wallet_one_delegated_use')
        contract=self.contract
        envelope,mandate=self.authority()
        selected=self.memory.current(self.selection)
        grant=action.current_owner()

        def order_current():
            self.authority(envelope)
            if self.green_anchor is not None:
                c.require(local.read_control(self.folder,'wallet_green_admission.json')==self.green_anchor,
                          'wallet_green_admission_changed')
            c.require(self.memory.current(self.selection)==selected,'wallet_current_selection_changed')
            return True

        order,evidence=self.prepare_order(intent,mandate,grant,order_current)
        contract.validate_terms(mandate,order)
        c.require(order['offer_body_sha256']==self.case['offer_sha256'],'wallet_offer_changed')
        stock_binding=getattr(self,'stock_binding',None)
        stock_receipt=None
        if stock_binding:
            from . import kitchen_stock_checkout as stock
            if stock.shared_portions(order):
                stock_receipt=stock.customer_reserve(self,order,evidence,stock_binding)
        self.observe_wallet('wallet.mandate.checked',order,mandate['mandate_id'])
        selection_sha=c.sha(self.selection)
        # Exclusive, synced write. The order binding remains present even if
        # the launcher dies before observing a response.
        identity.save(self.order_folder/'wallet_use_claim.json',dict(version=contract.MODE,use_key=contract.use_key(mandate),
            order_sha256=c.sha(order),order_id=order['order_id'],selection_sha256=selection_sha,
            state='BOUND_NO_NEW_PURCHASE'))
        self.attempted=True
        self.first=order,evidence
        self.checkout_status='BANK_DELIVERY_UNKNOWN'
        context=self.bank_context()
        request=p.request('POST',order,context.config['peers']['bank']['public_keys']['key_ids'][0],evidence=evidence,
            quote_cart=p.is_quote_cart(order))
        header=dict(version=contract.MODE,mandate=envelope,world=mandate['world'],order_sha256=c.sha(order),use_ordinal=1,
            game_request=c.sign(context.cap,context.keys,'GAME_REQUEST',request,p.POLICY_SHA),
            selection_ref=selection_sha,customer=p.CUSTOMER,bank=p.BANK_ROOT,offer=order['offer_body_sha256'])
        signed=c.sign(context.cap,context.keys,'WALLET_CUSTOMER_USE',header,contract.MANIFEST)
        identity.save(self.order_folder/'wallet_customer_use.json',signed)
        frame=context.connect('bank')
        try:
            frame.send(contract.WIRE,'POST',dict(use=signed,stock=stock_receipt) if stock_binding else signed)
            msg=frame.receive(contract.WIRE,('CHALLENGE','RESPONSE'))
            if msg['kind']=='CHALLENGE':
                request_input=contract.verify_challenge(msg['value'],context,header,mandate,request)
                identity.save(self.order_folder/'wallet_challenge.json',msg['value'])

                def authorize():
                    order_current()
                    c.require(context.current()
                        and frame.peer=='bank' and frame.peer_native_sha256==mandate['bank_anchor'],
                        'wallet_effect_current_enrollment')
                    contract.validate_terms(mandate,order)
                    current=self.check({k:evidence[k] for k in ('descriptor','request','status','bundle')})
                    c.require(current['body_sha256']==order['offer_body_sha256'],'wallet_effect_offer_changed')
                    req=contract.verify_challenge(msg['value'],context,header,mandate,request)
                    return min(current['effective_end'],req['valid_until'],mandate['valid_until'])

                def before_input():
                    identity.save(self.order_folder/'wallet_input_may_have_left.json',dict(version=contract.MODE,
                        order_id=order['order_id'],order_sha256=c.sha(order),release_may_have_started=True,
                        automatic_retry_allowed=False))
                    self.observe_wallet('wallet.presentation.started',order)

                proof=wallet_action.present(folder=self.folder,reference=selected['reference'],
                    challenge=self.challenge,input_request=request_input,frame=frame,order=order,mandate=mandate,
                    selection=self.selection,consent=evidence['consent_ref'],authorize=authorize,
                    before_input=before_input,source_pin=self.source_pin)
                release=dict(version=contract.MODE,world=mandate['world'],use_key=contract.use_key(mandate),order_sha256=c.sha(order),
                    role='customer',audience=p.BANK_ROOT,customer_use_sha256=c.sha(signed),
                    signed_challenge_sha256=c.sha(msg['value']),selection_sha256=selection_sha,
                    packet_id=proof['packet_id'],receipt_ref=proof['receipt_ref'],presentations=1)
                identity.save(self.order_folder/'wallet_release.json',
                              c.sign(context.cap,context.keys,'WALLET_CUSTOMER_RELEASE',release,contract.MANIFEST))
                identity.save(self.order_folder/'wallet_native_presentation.json',proof)
                self.observe_wallet('wallet.presented',order)
                msg=frame.receive(contract.WIRE,('RESPONSE',))
            answer=self.response(context,request,msg['value'])
            self.record_reply(order,answer,msg['value'],recovered=False)
        except (EOFError,ConnectionError,TimeoutError):
            # Once bound or potentially transmitted, only an explicit read can continue.
            return
        finally:
            frame.close()

    def record_reply(self,order,answer,signed,*,recovered):
        name='wallet_read_response.json' if recovered else 'wallet_post_response.json'
        identity.save(self.order_folder/name,signed)
        self.checkout_status=answer['state']
        if answer['state']=='POSTED':
            self.statement=answer['merchant_statement']
            identity.save(self.order_folder/'accepted_statement.json',dict(order=order,statement=self.statement))
            self.checkout_status='PAYMENT_CONFIRMED'

    def reconcile(self,order_id):
        c.require(self.first is not None and self.first[0]['order_id']==order_id
                  and not self.payment_read_used and self.checkout_status=='BANK_DELIVERY_UNKNOWN',
                  'wallet_read_current_order')
        self.payment_read_used=True
        self.bank_client.recovery=(self.folder/'bank_recovery.json').is_file()
        order,_=self.first
        context=self.bank_context()
        request=p.request('RECONCILE',order,context.config['peers']['bank']['public_keys']['key_ids'][0],quote_cart=p.is_quote_cart(order))
        frame=context.connect('bank')
        try:
            frame.send(self.contract.WIRE,'RECONCILE',c.sign(context.cap,context.keys,'GAME_REQUEST',request,p.POLICY_SHA))
            signed=frame.receive(self.contract.WIRE,('RESPONSE',))['value']
            answer=self.response(context,request,signed)
            if answer['state']=='POSTED':
                c.require(answer['duplicate'] is True,'wallet_read_original_statement')
            self.record_reply(order,answer,signed,recovered=True)
        finally:
            frame.close()

    def ticket(self,order_id):
        c.require(self.first is not None and self.first[0]['order_id']==order_id
                  and self.statement is not None and not self.ticket_started,'wallet_ticket_once')
        order,evidence=self.first
        self.ticket_started=True
        self.checkout_status='KITCHEN_DELIVERY_UNKNOWN'
        response,_=self.kitchen_client.request('ACCEPT',order,self.statement,evidence)
        c.require(response and response['state']=='TICKET_ISSUED','wallet_ticket_unconfirmed')
        signed=response['receipt']
        ticket=scene.kitchen.verify_receipt(signed,order,self.statement,(self.kitchen_client.initial_kitchen,))
        identity.save(self.order_folder/'network10_purchase.json',dict(order=order,statement=self.statement,receipt=signed))
        if p.is_quote_cart(order):
            from .network11_scene import cart_view
            self.received=cart_view(order,ticket)
        else:
            self.received=scene.purchase_view(order,ticket)
        self.observe_wallet('kitchen.received',order,ticket['receipt_id'])
        self.checkout_status='TICKET_RECEIVED'

    def command(self,name,body):
        c.require(name in self.routes,'wallet_ui_route')
        if name=='wallet_register':
            c.shape(body,())
            self.register()
        elif name=='wallet_select':
            self.select_method(body)
        elif name=='wallet_pay':
            c.shape(body,('intent',))
            self.post(body['intent'])
        elif name=='reconcile_payment':
            c.shape(body,('order_id',))
            self.reconcile(body['order_id'])
        elif name=='submit_first_ticket':
            c.shape(body,('order_id',))
            self.ticket(body['order_id'])
        else:
            super().command(name,body)
