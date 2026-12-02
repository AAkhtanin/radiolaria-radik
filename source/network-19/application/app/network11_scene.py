"""The explicit second-purchase scene over the existing Green owners."""
import json
import time

from . import network10_scene as base, network11_cart as cart

p,m,k,action,identity,c=base.p,base.m,base.kitchen,base.action,base.identity,base.c


def cart_view(order,ticket):
    return dict(order_id=order['order_id'],ticket_id=None if ticket is None else ticket['ticket_id'],
        lines=order['lines'],amount_minor=order['amount_minor'],currency=order['currency'],
        source_revision=order['source_revision'],kitchen='UNKNOWN' if ticket is None else 'TICKET_ISSUED')


class CustomerScene(base.CustomerScene):
    routes=base.CustomerScene.routes+('confirm_cart','reconcile_cart')

    def __init__(self,*args,scene='second_order'):
        super().__init__(*args,scene=scene)
        self.cart_prompt=None
        self.cart_attempted=False
        self.cart_payment=None
        self.cart_result=None
        self.draft_history=[]

    def save_draft(self,request):
        c.require(not self.cart_attempted,'network11_cart_already_attempted')
        super().save_draft(request)
        self.draft_history.append(self.latest)
        self.cart_prompt=None
        if self.received is not None and self.latest['source_revision']==3:
            row,_=self.checked_draft(self.sequence)
            value=cart.draft_projection(row)
            self.cart_prompt=dict(intent_id='gameintent:'+m.secrets.token_hex(16),draft_id=row['draft_id'],
                draft_sha256=c.sha(value),lines=value['output']['lines'],amount_minor=value['output']['total_minor'],
                currency=value['output']['currency'],source_revision=3)
            identity.save(self.folder/'network10_drafts'/str(self.sequence)/'confirmation_prompt.json',self.cart_prompt)

    def checked_draft(self,index):
        target=self.folder/'network10_drafts'/str(index)
        c.require(not (target/'declined.json').exists(),'network11_declined_draft')
        raw=identity.read(target/'draft.json')
        row=json.loads(raw)
        c.require(raw==c.canonical(row) and row['index']==index
            and row['draft_id']=='menudraft:'+c.sha({k:v for k,v in row.items() if k!='draft_id'})
            and base.draft_view(row,False)==self.latest,'network11_latest_draft_custody')
        witness=identity.read(target/'native_work.json')
        checked=json.loads(witness)
        c.require(identity.sha(witness)==row['work_sha256'] and witness==c.canonical(checked)
            and checked['artifact']['artifact_id']==row['work_ref'] and checked['output']==row['output']
            and checked['inputs']==row['input'] and checked['provider_calls']==0
            and checked['attempts']==1,'network11_cart_work_custody')
        return row,target

    def snapshot(self):
        value=super().snapshot()
        value.update(cart_confirmation=self.cart_prompt if not self.cart_attempted else None,
            second_purchase=self.cart_result, drafts=self.draft_history,
            cart_limit_minor=p.POLICY['max_order_amount_minor'],
            reconcile_order_id=self.cart_payment[0]['order_id'] if self.cart_payment and self.cart_result
                and self.cart_result['kitchen']=='UNKNOWN' and (self.folder/'kitchen_recovery.json').exists() else None,
            customer_received_payments=int(self.received is not None)+int(self.cart_payment is not None),
            customer_received_tickets=int(self.received is not None)+int(self.cart_result is not None
                and self.cart_result['kitchen']=='TICKET_ISSUED'))
        return value

    def confirm_cart(self,intent):
        c.require(not self.cart_attempted and self.received is not None and self.cart_prompt is not None
            and type(intent) is dict and c.canonical(intent)==c.canonical(self.cart_prompt)
            and self.offer['revision']==3,'network11_exact_current_cart_confirmation')
        grant=action.current_owner()
        c.require('CONFIRM_CART_ORDER' in grant['capabilities'],'network11_current_cart_scope')
        row,target=self.checked_draft(self.sequence)
        c.require(base.read(target,'confirmation_prompt.json')==self.cart_prompt
            and intent['draft_id']==row['draft_id'] and intent['draft_sha256']==c.sha(cart.draft_projection(row)),
            'network11_cart_confirmation_custody')
        c.require(0<intent['amount_minor']<=p.POLICY['max_order_amount_minor'],'game_order_limit')
        descriptor=self.record['descriptor']
        task=m.CART_ORDER_TASK
        fetch,signed_status=self.status(descriptor,task,use='GAME_ORDER')
        c.check_status(signed_status,descriptor['value'],fetch,self.policy,int(time.time()),m._read(self.store.path)['highwater'])
        response=self.io(fetch)
        c.require(response['kind']=='BUNDLE','network11_cart_bundle')
        record=dict(descriptor=descriptor,request=fetch,status=signed_status,bundle=response['value'])
        current=self.check(record)
        body=record['bundle']['body']
        c.require(body==self.record['bundle']['body'] and body==row['record']['bundle']['body'],
            'network11_cart_offer_changed')
        verified=c.check_bundle(record['bundle'],descriptor,fetch,signed_status,self.policy,int(time.time()),
            m._read(self.store.path)['highwater'],self.store.conflicts(),profile=m.profile())
        c.require(self.store.import_body(verified,descriptor['value'])=='DUPLICATE','network11_cart_original_body')
        m.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(body)))
        c.require(self.checked_draft(self.sequence)[0]==row and action.current_owner()==grant,
            'network11_cart_changed_during_fresh_use')
        now=int(time.time())
        end=min(current['effective_end'],grant['valid_until'])
        order=dict(version=p.CART_VERSION,run_id=self.game_boot['run_id'],intent_id=intent['intent_id'],
            draft_id=row['draft_id'],draft_sha256=intent['draft_sha256'],offer_pointer_ref=descriptor['value']['pointer_id'],
            offer_body_sha256=c.sha(body),consumed_work_ref=row['work_ref'],lines=intent['lines'],
            cart_sha256=c.sha(intent['lines']),amount_minor=intent['amount_minor'],currency=intent['currency'],
            payer=p.CUSTOMER,payee=p.PIZZERIA,bank=p.BANK_ROOT,confirmed_at=now,valid_until=end,source_revision=3)
        order['order_id']='gameorder:'+c.sha(order)
        p.validate_order(order)
        consent='permission:network11_cart:'+c.sha(dict(grant=grant,intent=intent))
        review=action.scoped_review('network11:confirmed_cart:'+c.sha(order),dict(order=order,current_source=current,
            exact_intent=intent,consumed_work=row['work_ref']),dict(explicit_current_confirmation=True,
            current_game_order_disclosure=True,exact_offer=True,exact_draft_and_work=True,game_only=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref=consent)
        c.require(review[2].decision=='ACCEPT','network11_cart_root')
        evidence=dict(record,draft=cart.draft_projection(row),customer_decision_ref=review[2].decision_id,consent_ref=consent)
        cart.check_agreement(order,evidence,self.policy,int(time.time()),
            m._read(self.store.path)['highwater'],self.store.conflicts())
        identity.save(self.folder/'orders'/(c.sha(order)+'.json'),
            dict(order=order,source=evidence,confirmation=intent,review=action.root_plain(review)))
        self.cart_attempted=True
        self.checkout_status='CART_OUTCOME_UNCONFIRMED_NO_RETRY'
        self.submit_cart(order,evidence)

    def submit_cart(self,order,evidence):
        response,_=self.bank_client.request('POST',order,evidence)
        if response is None:
            self.checkout_status='BANK_DELIVERY_UNKNOWN'
            base.status.persist(self.folder,'BANK_ACK_LOST',order,None,None,self.bank_client.initial_bank,
                (self.kitchen_client.initial_kitchen,))
            return
        if response['state']!='POSTED':
            self.checkout_status=response['state']
            return
        statement=response['merchant_statement']
        k.paid_order(order,statement,(self.bank_client.initial_bank,))
        identity.save(self.folder/'network11_cart_payment.json',dict(order=order,statement=statement))
        self.cart_payment=order,statement
        self.latest=dict(self.latest,disposition='CONFIRMED_AS_ORDER')
        self.draft_history[-1]=self.latest
        response,_=self.kitchen_client.request('ACCEPT',order,statement,evidence)
        if response is None:
            base.status.persist(self.folder,'KITCHEN_ACK_LOST',order,statement,None,self.bank_client.initial_bank,
                (self.kitchen_client.initial_kitchen,))
            self.cart_result=cart_view(order,None)
            self.checkout_status='KITCHEN_DELIVERY_UNKNOWN'
            return
        c.require(response['state']=='TICKET_ISSUED','network11_cart_kitchen_refused')
        self.accept_cart_ticket(order,statement,response['receipt'])

    def accept_cart_ticket(self,order,statement,receipt):
        ticket=k.verify_receipt(receipt,order,statement,(self.kitchen_client.initial_kitchen,))
        review=action.scoped_review('network11:cart_ticket:'+c.sha(receipt),dict(order=order,ticket=ticket),
            dict(exact_order=True,original_kitchen_issuer=True,current_read_authority=True),root=p.CUSTOMER,
            task=order['order_id'],consent_ref='permission:network11_ticket_read:'+c.sha(action.current_owner()))
        c.require(review[2].decision=='ACCEPT','network11_cart_ticket_root')
        identity.save(self.folder/'network11_cart_purchase.json',
            dict(order=order,statement=statement,receipt=receipt,review=m.native.root_plain(review)))
        self.cart_result=cart_view(order,ticket)
        self.checkout_status='TWO_TICKETS_RECEIVED'

    def reconcile_cart(self,body):
        c.shape(body,('order_id',))
        c.require(self.cart_payment is not None and self.cart_result is not None and self.cart_result['kitchen']=='UNKNOWN'
            and body['order_id']==self.cart_payment[0]['order_id']
            and (self.folder/'kitchen_recovery.json').is_file(),'network11_no_current_cart_reconciliation')
        order,statement=self.cart_payment
        c.require(base.read(self.folder,'network11_cart_payment.json')==dict(order=order,statement=statement),
            'network11_current_cart_payment_custody')
        self.kitchen_client.recovery=True
        response,_=self.kitchen_client.request('RECONCILE',order,statement)
        c.require(response is not None and response['state']=='TICKET_ISSUED' and response['duplicate'] is True,
            'network11_original_cart_ticket_unconfirmed')
        self.accept_cart_ticket(order,statement,response['receipt'])
        base.status.persist(self.folder,'KITCHEN_RECONCILED',order,statement,response['receipt'],
            self.bank_client.initial_bank,(self.kitchen_client.initial_kitchen,))

    def command(self,name,body):
        if name=='confirm_cart':
            c.shape(body,('intent',))
            self.confirm_cart(body['intent'])
        elif name=='reconcile_cart':
            self.reconcile_cart(body)
        else:
            if name=='decline_draft':
                c.require(not self.cart_attempted,'network11_no_decline_after_confirmation')
            super().command(name,body)
            if name=='decline_draft':
                self.draft_history[-1]=self.latest
                self.cart_prompt=None
