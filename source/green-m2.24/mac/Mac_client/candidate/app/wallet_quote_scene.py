"""Customer owner flow from accepted Green quote to one wallet cart."""
import time

from . import free_play_quote, game_bank_action as action, green_quote_peer as stock
from . import network08_identity as identity, network08_menu as menu, network10_scene
from . import network11_cart, wallet_quote_contract as contract, wallet_scene
from . import game_trace

c,p=contract.c,contract.payment


class Customer(wallet_scene.Customer):
    contract=contract
    routes=('discover','read_quote_stock','wallet_quote_bind','wallet_register','wallet_select',
            'wallet_pay','reconcile_payment','wallet_read_original','submit_first_ticket','read_quote_correction_menu','read_quote_correction_stock','quit')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.stock=None
        self.read_number=0
        self.correction_number=0
        self.correction_stock_number=0

    def snapshot(self):
        return dict(super().snapshot(), quote_only=False, quote_cart=True, stock=self.stock)

    def discover_current(self):
        previous=self.record
        network10_scene.CustomerScene.discover_current(self)
        c.require(self.offer['revision']==2,'wallet_quote_menu_revision')
        if previous is None:
            pointer=self.record['descriptor']['value']['pointer_id']
            game_trace.mark(self.folder,'customer',self.context.config['run_id'],'menu.received',pointer)
            return
        c.require(previous is self.record,'free_play_offer_changed')
        free_play_quote.refresh_quote(self,previous)

    def observe_correction_menu(self, number):
        previous = self.record
        c.require(type(number) is int and number == self.correction_number + 1 and
                  number in menu.WALLET_QUOTE_CORRECTIONS and previous is not None and not self.attempted,
                  'wallet_quote_correction_menu_sequence')
        task = menu.WALLET_QUOTE_CORRECTIONS[number]
        descriptor = previous['descriptor']
        fetch, status = self.status(descriptor, task)
        response = self.io(fetch)
        c.require(response['kind']=='BUNDLE' and response['value']['body']==previous['bundle']['body'],
                  'wallet_quote_correction_offer_changed')
        record = dict(descriptor=descriptor,request=fetch,status=status,bundle=response['value'])
        checked = self.check(record)
        menu.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(
            len(c.canonical(record['bundle']['body'])))
        identity.save(self.folder/f'catalogue_2_correction_{number}.json',
                      dict(record=record,checked=checked,checked_at=int(time.time())))
        self.record = record
        self.correction_number = number

    def bind(self,body):
        c.shape(body,('result_id',))
        c.require(not self.attempted and self.case is None and self.record is not None,
                  'wallet_quote_bind_current_case')
        _,mandate=self.authority()
        evidence=mandate['quote']
        c.require(body['result_id']==evidence['result_id']
            and c.sha(self.record['bundle']['body'])==evidence['offer_body_sha256'],
            'wallet_quote_offer_changed')
        self.case=dict(world=evidence['world'],offer_sha256=evidence['offer_body_sha256'],
            amount_minor=contract.PRICE,currency=contract.CURRENCY,lines=contract.lines(),
            result_id=evidence['result_id'])
        self.prompt=dict(intent_id='gameintent:'+menu.secrets.token_hex(16),amount_minor=contract.PRICE,
            currency=contract.CURRENCY,lines=contract.lines(),result_id=evidence['result_id'])

    def select_method(self,body):
        c.shape(body,('result_id',))
        c.require(self.case is not None and self.proposal is None and not self.attempted,
                  'wallet_quote_lookup_scope')
        _,mandate=self.authority()
        c.require(body['result_id']==self.case['result_id']==mandate['quote']['result_id'],
                  'wallet_quote_lookup_result')
        proposal=dict(proposal=contract.LOOKUP,result_id=body['result_id'],
                      mandate_id=mandate['mandate_id'])
        try:
            self.selection=self.memory.select(proposal,mandate)
        except ValueError as error:
            if error.args!=('wallet_lookup_missing_or_ambiguous',):
                raise
            self.wallet_status='WALLET_LOOKUP_UNAVAILABLE'
            return
        self.proposal=proposal
        identity.save(self.folder/'wallet_proposal.json',proposal)
        self.wallet_status='WALLET_SELECTED'

    def prepare_order(self,intent,mandate,grant,order_current):
        c.require('CONFIRM_QUOTE_CART' in grant['capabilities'] and intent['lines']==mandate['cart'],
                  'wallet_quote_current_cart_scope')
        previous=self.record
        pointer=self.current_pointer(previous['descriptor'])
        fetch,status=self.status(previous['descriptor'],menu.WALLET_QUOTE_ORDER_TASK,use='GAME_ORDER')
        c.check_status(status,pointer,fetch,self.policy,int(time.time()),menu._read(self.store.path)['highwater'])
        reply=self.io(fetch)
        c.require(reply['kind']=='BUNDLE','wallet_quote_cart_bundle')
        record=dict(descriptor=previous['descriptor'],request=fetch,status=status,bundle=reply['value'])
        current=self.check(record)
        offer=record['bundle']['body']
        c.require(offer==previous['bundle']['body'] and c.sha(offer)==mandate['quote']['offer_body_sha256'],
                  'wallet_quote_offer_changed')
        menu.exchange.Budget(self.folder/'budgets'/(fetch['task_ref']+'.json'),fetch['task_ref']).received_body(
            len(c.canonical(offer)))
        cart=menu.pure.compute('catalogue_draft',dict(offer=offer['offer'],quantities={row['item']:row['quantity']
            for row in mandate['cart']},body_sha256=c.sha(offer)))
        c.require(cart['lines']==mandate['cart'] and cart['total_minor']==contract.PRICE,
                  'wallet_quote_signed_price_changed')

        receipt=stock.acquire(self.context)
        now=int(time.time())
        stock_record,recipe=receipt['records']
        c.require(stock_record['stock_unit']=='mushroom_portion' and recipe['portions_per_pizza']==2
            and stock_record['mushroom_units']>=8 and stock_record['other_pizza_capacity']>=4
            and stock_record['lemonade_units']>=4
            and all(row['observed_at']<=now<row['valid_to'] for row in (stock_record,recipe)),
            'wallet_quote_current_availability_insufficient')
        identity.save(self.folder/'wallet_quote_stock_at_payment.json',receipt)
        quote=mandate['quote']
        draft=dict(version=network11_cart.DRAFT_VERSION,output=cart,work_ref=quote['price_work_ref'],
                   work_sha256=quote['price_work_sha256'])
        draft['draft_id']='draft:'+c.sha(draft)
        end=min(current['effective_end'],grant['valid_until'],mandate['valid_until'],
                stock_record['valid_to'],recipe['valid_to'])
        c.require(order_current() and action.current_owner()==grant and now<end,
                  'wallet_quote_pre_payment_current')
        order=dict(version=p.QUOTE_CART_VERSION,run_id=mandate['world'],intent_id=intent['intent_id'],
            draft_id=draft['draft_id'],draft_sha256=c.sha(draft),offer_pointer_ref=pointer['pointer_id'],
            offer_body_sha256=c.sha(offer),consumed_work_ref=draft['work_ref'],lines=cart['lines'],
            cart_sha256=mandate['cart_sha256'],amount_minor=contract.PRICE,currency=contract.CURRENCY,
            payer=p.CUSTOMER,payee=p.PIZZERIA,bank=p.BANK_ROOT,confirmed_at=now,valid_until=end,source_revision=2)
        order['order_id']='gameorder:'+c.sha(order)
        contract.validate_terms(mandate,order)
        consent='permission:wallet_quote:'+c.sha(dict(mandate=mandate['mandate_id'],intent=intent,grant=grant))
        review=action.scoped_review('wallet:confirmed_cart:'+c.sha(order),
            dict(order=order,current_source=current,quote=quote,stock_evidence_sha256=c.sha(receipt)),
            dict(exact_owner_mandate=True,exact_current_offer=True,exact_accepted_quote=True,
                 stock_observed_current=True,game_only=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref=consent)
        c.require(review[2].decision=='ACCEPT','wallet_quote_cart_root')
        evidence=dict(record,draft=draft,customer_decision_ref=review[2].decision_id,consent_ref=consent)
        network11_cart.check_agreement(order,evidence,self.policy,int(time.time()),
            menu._read(self.store.path)['highwater'],self.store.conflicts())
        orders=self.folder/'orders'
        orders.mkdir(mode=0o700,exist_ok=True)
        identity.save(orders/(c.sha(order)+'.json'),
            dict(order=order,source=evidence,confirmation=intent,review=action.root_plain(review)))
        return order,evidence

    def observe_wallet(self,phase,order,ref=None):
        cause=self.case['result_id'] if phase=='wallet.mandate.checked' else None
        game_trace.mark(self.folder,'customer',order['run_id'],phase,order['order_id'],receipt=ref,cause=cause)

    def read_original(self,order_id):
        c.require(self.first is not None and self.statement is not None
                  and self.first[0]['order_id']==order_id,'wallet_quote_read_current_order')
        self.bank_client.recovery=(self.folder/'bank_recovery.json').is_file()
        order,_=self.first
        context=self.bank_context()
        request=p.request('RECONCILE',order,context.config['peers']['bank']['public_keys']['key_ids'][0],quote_cart=True)
        frame=context.connect('bank')
        try:
            frame.send(contract.WIRE,'RECONCILE',c.sign(context.cap,context.keys,'GAME_REQUEST',request,p.POLICY_SHA))
            signed=frame.receive(contract.WIRE,('RESPONSE',))['value']
            answer=self.response(context,request,signed)
            c.require(answer['state']=='POSTED' and answer['duplicate'] is True
                and answer['merchant_statement']==self.statement,'wallet_quote_read_original_join')
            self.read_number+=1
            identity.save(self.folder/f'wallet_original_read_{self.read_number}.json',signed)
        finally:
            frame.close()

    def command(self,name,body):
        if name=='read_quote_correction_menu':
            c.shape(body,('number',))
            self.observe_correction_menu(body['number'])
        elif name=='read_quote_correction_stock':
            c.shape(body,('number',))
            number=body['number']
            c.require(type(number) is int and number==self.correction_number==self.correction_stock_number+1
                      and not self.attempted,'wallet_quote_correction_stock_sequence')
            record=stock.acquire(self.context)
            identity.save(self.folder/f'quote_stock_correction_{number}.json',record)
            self.correction_stock_number=number
        elif name=='wallet_quote_bind':
            self.bind(body)
        elif name=='wallet_read_original':
            c.shape(body,('order_id',))
            self.read_original(body['order_id'])
        elif name=='read_quote_stock':
            c.shape(body,())
            c.require(self.stock is None,'quote_stock_read_already_used')
            record=stock.acquire(self.context)
            identity.save(self.folder/'quote_stock_receipt.json',record)
            self.stock=record['records']
        else:
            super().command(name,body)
