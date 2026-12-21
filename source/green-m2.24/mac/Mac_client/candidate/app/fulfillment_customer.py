"""One confirmed customer intent, separate bank and kitchen outcome consumption."""
import json
from . import game_roles as r,game_protocol as p,game_menu as m,game_bank_action as a,kitchen_protocol as k
c=p.c


class Customer(r.Customer):
    def configure_kitchen(self,channels):
        self.kitchen_channels=channels;self.kitchen=channels[0]
        self.kitchen_keys=self.game_boot['public_keys']['kitchen'];self.initial_kitchen_keys=self.game_boot['initial_kitchen_keys']
        self.kitchen_live=True;self.kitchen_receipts=[];self.kitchen_controls=[]
    def kitchen_request(self,op,order,bank,source=None):
        grant=a.current_owner()
        c.require(('RECONCILE_KITCHEN_TICKET' if op=='RECONCILE' else 'REQUEST_KITCHEN_TICKET') in grant['capabilities'],
            'kitchen_customer_current_scope')
        request=k.request(op,order,bank,self.kitchen_keys['key_ids'][0],source)
        envelope=c.sign(self.cap,self.keys,'KITCHEN_REQUEST',request,k.POLICY_SHA)
        m._save(self.folder/'kitchen_requests'/(c.sha(request)+'.json'),dict(request=request))
        self.kitchen.send('REQUEST',envelope)
        try:msg=self.kitchen.receive()
        except EOFError:
            c.require(op=='ACCEPT','kitchen_reconcile_unconfirmed');self.kitchen_live=False
            pending=dict(state='KITCHEN_UNKNOWN_DELIVERY',order_id=order['order_id'],bank_state='POSTED',
                bank_receipt_id=bank['value']['receipt_id'],bank_receipt_sha256=c.sha(bank),receipt_received=False,
                reconcile_only=True,new_intent_allowed=False)
            m._save(self.folder/'kitchen_pending'/(c.sha(order)+'.json'),pending)
            m._line('KITCHEN_DELIVERY_UNKNOWN','customer',1,pending=pending);return None
        c.require(msg['kind']=='RESPONSE','kitchen_customer_response')
        response=c.verify(msg['value'],self.kitchen_keys,'KITCHEN_RESPONSE',k.POLICY_SHA)
        c.require(response['request_ref']==request['request_id'] and response['order_id']==(None if order is None else order['order_id'])
            and response['merchant']==p.PIZZERIA and response['recipient']==p.CUSTOMER,'kitchen_response_binding')
        m._save(self.folder/'kitchen_responses'/(c.sha(request)+'.json'),dict(request=request,response=msg['value']))
        return response
    def consume_ticket(self,order,bank,response):
        c.require(response['state']=='TICKET_ISSUED' and response['receipt'] is not None,'kitchen_ticket_expected')
        receipt=response['receipt'];body=k.verify_receipt(receipt,order,bank,(self.initial_kitchen_keys,self.kitchen_keys))
        m._save(self.folder/'kitchen_receipt_bytes'/(c.sha(receipt)+'.json'),receipt)
        grant=a.current_owner();review=a.scoped_review('kitchen:customer_consumption:'+c.sha(receipt),dict(order=order,
            bank_receipt_sha256=c.sha(bank),merchant_receipt=body),dict(exact_paid_order=True,anchored_merchant_signature=True,
            ticket_not_cooking_or_delivery=True),root=p.CUSTOMER,task=order['order_id'],
            consent_ref='permission:customer_kitchen_read:'+c.sha(grant))
        c.require(review[2].decision=='ACCEPT','kitchen_customer_consumption_root')
        record=dict(order=order,bank_receipt=bank,receipt=receipt,review=a.root_plain(review),state='TICKET_ISSUED')
        m._save(self.folder/'accepted_kitchen_receipts'/(c.sha(receipt)+'.json'),record);self.kitchen_receipts.append(record)
        m._line('KITCHEN_RECEIPT_ACCEPTED','customer',1,order_id=order['order_id'],ticket_id=body['ticket_id'],
            merchant_receipt=receipt,bank_receipt=bank,state='TICKET_ISSUED',cooking=False,handover=False,delivery=False)
        return receipt
    def accept(self,order,response):
        bank=super().accept(order,response)
        source=json.loads((self.folder/'orders'/(c.sha(order)+'.json')).read_bytes())['source']
        if response['state']=='POSTED':
            c.require(self.kitchen_request('ACCEPT',order,bank,source) is None,'kitchen_expected_lost_reply')
            command=r.control();r.check_stop(command);c.shape(command,('kind','public_keys','epoch'))
            c.require(command['kind']=='KITCHEN_REBIND' and command['epoch']==2
                and c.keyset(command['public_keys']).root_ids==(p.PIZZERIA,),'kitchen_customer_rebind')
            self.kitchen_keys=command['public_keys'];self.kitchen=self.kitchen_channels[1];self.kitchen_live=True
            command=r.control();r.check_stop(command)
            c.require(command==dict(kind='RECONCILE',order_id=order['order_id']),'kitchen_explicit_reconciliation')
            recovered=self.kitchen_request('RECONCILE',order,bank);receipt=self.consume_ticket(order,bank,recovered)
            duplicate=self.kitchen_request('ACCEPT',order,bank)
            c.require(duplicate['state']=='TICKET_ISSUED' and duplicate['duplicate'] is True and duplicate['receipt']==receipt,
                'kitchen_duplicate_not_original')
            controls=[]
            for field,value in (('amount_minor',order['amount_minor']+1),('payee','root:foreign_merchant')):
                reply=self.kitchen_request('ACCEPT',dict(order,**{field:value}),bank)
                c.require(reply['state']=='REFUSED_ORDER_ID_CONFLICT' and reply['receipt'] is None,'kitchen_changed_order_refusal')
                controls.append(dict(field=field,state=reply['state']))
            record=dict(order_id=order['order_id'],original_receipt_sha256=c.sha(receipt),
                duplicate_receipt_sha256=c.sha(duplicate['receipt']),controls=controls)
            m._save(self.folder/'kitchen_duplicate_controls.json',record);self.kitchen_controls.append(record)
        else:
            c.require(response['state']=='REFUSED' and len(self.kitchen_receipts)==1,'kitchen_refused_bank_input')
            wrong=self.kitchen_request('ACCEPT',order,self.kitchen_receipts[0]['bank_receipt'],source)
            c.require(wrong['state']=='REFUSED_PAYMENT' and wrong['receipt'] is None,'kitchen_foreign_payment_refused')
            refused=self.kitchen_request('ACCEPT',order,bank,source)
            c.require(refused['state']=='REFUSED_PAYMENT' and refused['receipt'] is None,'kitchen_unpaid_order_refused')
            m._save(self.folder/'kitchen_refusals.json',dict(order_id=order['order_id'],
                wrong_paid_receipt=wrong,bank_refusal=refused,ticket_created=False))
            m._line('KITCHEN_REFUSED','customer',1,order_id=order['order_id'],bank_state='REFUSED',
                state='NO_KITCHEN_TICKET',ticket_created=False)
        return bank
    def run_game(self):
        try:
            result=super().run_game()
            result.update(kitchen_receipts=self.kitchen_receipts,kitchen_controls=self.kitchen_controls,
                kitchen_effect_scope='SIMULATED_TICKET_ONLY',cooking=False,handover=False,delivery=False)
            m._save(self.folder/'fulfillment_result.json',result);return result
        finally:
            if self.kitchen_live:
                response=self.kitchen_request('CLOSE',None,None)
                c.require(response['state']=='CLOSED','kitchen_customer_close');self.kitchen_live=False
