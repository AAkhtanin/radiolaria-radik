"""Participant-owned game menu, confirmations and receipt consumption."""
import json
import os
import select
import time
from pathlib import Path
from . import game_menu as m,game_protocol as p,game_bank_action as a
c=p.c


class GameStopped(Exception):pass


def check_stop(value):
    if value==dict(kind="STOP"):raise GameStopped()


def control():
    raw=input();c.require(len(raw)<=65536,'game_control_bound')
    value=json.loads(raw);c.require(type(value) is dict and type(value.get('kind')) is str,'game_control_shape')
    return value


def verify_receipt(receipt,order,anchors):
    matches=[key for key in anchors if receipt['signature']['key_id'] in key['key_ids']]
    c.require(matches,'game_receipt_key_not_anchored')
    body=c.verify(receipt,matches[0],'GAME_RECEIPT',c.sha(order));c.shape(body,p.RECEIPT_FIELDS)
    c.require(body['version']=='green.game_receipt.v01','game_receipt_version')
    c.require(body['receipt_id']=='gamereceipt:'+c.sha({k:v for k,v in body.items() if k!='receipt_id'}),'game_receipt_identity')
    c.require((body['order_id'],body['order_sha256'],body['payer'],body['payee'],body['amount_minor'],body['currency'],
        body['draft_id'],body['draft_sha256'],body['offer_pointer_ref'],body['offer_body_sha256'],body['consumed_work_ref'])==
        (order['order_id'],c.sha(order),order['payer'],order['payee'],order['amount_minor'],order['currency'],
         order['draft_id'],order['draft_sha256'],order['offer_pointer_ref'],order['offer_body_sha256'],order['consumed_work_ref']),
        'game_receipt_order_tuple')
    c.require(body['bank']==p.BANK_ROOT and body['simulated'] is True and body['fulfillment'] is False
        and body['state'] in ('POSTED','REFUSED'),'game_receipt_state')
    c.require(type(body['balance_before_minor']) is int and type(body['balance_after_minor']) is int
        and body['balance_before_minor']>=0 and body['balance_after_minor']>=0,'game_receipt_balance_types')
    c.require(body['balance_after_minor']==body['balance_before_minor']-(order['amount_minor'] if body['state']=='POSTED' else 0),
        'game_receipt_balance_delta')
    return body


class MerchantGate:
    """Existing Gate5 producer plus a separate authenticated observation channel."""
    def __init__(self,gate,notice,folder,boot,cap,keys):
        self.gate,self.notice,self.folder,self.boot,self.cap,self.keys=gate,notice,folder,boot,cap,keys
        self.bank_keys=boot['initial_bank_keys'];self.observed=[]
    def send(self,kind,value):return self.gate.send(kind,value)
    def receive(self):
        while True:
            ready=select.select([self.gate.read_fd,self.notice.read_fd,0],[],[],None)[0]
            if 0 in ready:
                value=control();c.shape(value,('kind','public_keys','epoch'))
                c.require(value['kind']=='BANK_REBIND' and value['epoch']==2
                    and c.keyset(value['public_keys']).root_ids==(p.BANK_ROOT,),'game_merchant_rebind')
                self.bank_keys=value['public_keys']
            if self.notice.read_fd in ready:
                msg=self.notice.receive();c.require(msg['kind']=='NOTICE','game_merchant_notice_kind')
                value=c.verify(msg['value'],self.boot['public_keys']['customer'],'GAME_NOTICE',p.POLICY_SHA)
                c.shape(value,('order','receipt'));order=value['order'];p.validate_order(order)
                body=verify_receipt(value['receipt'],order,(self.boot['initial_bank_keys'],self.bank_keys))
                c.require(body['payee']==p.PIZZERIA,'game_merchant_payee')
                grant=a.current_owner();c.require('READ_GAME_RECEIPT' in grant['capabilities'],'game_merchant_scope')
                review=a.scoped_review('game:merchant_notice:'+c.sha(value),dict(order_id=order['order_id'],receipt=body),
                    dict(authenticated_customer=True,verified_bank_receipt=True,correct_payee=True,no_fulfillment=True),
                    root=p.PIZZERIA,task=order['order_id'],consent_ref='permission:game_notice:'+c.sha(grant))
                c.require(review[2].decision=='ACCEPT','game_merchant_review')
                record=dict(order=order,receipt=value['receipt'],review=a.root_plain(review),
                    observed_state='BANK_'+body['state']+'_OBSERVED_NO_FULFILLMENT',fulfillment=False)
                m._save(self.folder/'notices'/(c.sha(value)+'.json'),record);self.observed.append(record)
                self.notice.send('NOTICE_ACK',c.sign(self.cap,self.keys,'GAME_NOTICE_ACK',
                    dict(order_id=order['order_id'],receipt_sha256=c.sha(value['receipt']),observed_state=record['observed_state']),p.POLICY_SHA))
            if self.gate.read_fd in ready:return self.gate.receive()


class Customer(m.Recipient):
    def configure_game(self,boot,bank_channels,merchant):
        self.game_boot=boot;self.bank_channels=bank_channels;self.bank=bank_channels[0]
        self.bank_keys=boot['public_keys']['bank'];self.original_bank_keys=boot['initial_bank_keys']
        self.merchant=merchant;self.bank_live=True;self.gate_live=True;self.orders=[];self.receipts=[];self.drafts=[];self.actions=[]
    def prepare(self,revision):
        task=m.TASKS['revision'+str(revision)]
        descriptor=self.describe(task);record,draft=self.consume(descriptor,task)
        self.drafts.append(draft)
        prompt=dict(intent_id='gameintent:'+m.secrets.token_hex(16),draft_id=draft['draft_id'],draft_sha256=c.sha(draft),
            item=draft['output']['item'],quantity=draft['output']['quantity'],amount_minor=draft['output']['amount_minor'],
            currency=draft['output']['currency'],bank=p.BANK_ROOT)
        m._save(self.folder/'prompts'/(prompt['intent_id'].split(':')[1]+'.json'),dict(prompt=prompt,draft=draft))
        m._line('DRAFT_READY','customer',1,prompt=prompt,draft=draft,revision=revision)
        return task,record,draft,prompt
    def confirm(self,task,record,draft,prompt):
        command=control();check_stop(command);c.shape(command,('kind','intent'))
        c.require(command['kind']=='CONFIRM' and command['intent']==prompt,'game_explicit_confirmation_binding')
        grant=a.current_owner();c.require('CONFIRM_GAME_ORDER' in grant['capabilities'],'game_customer_consent_scope')
        # A distinct current GAME_ORDER disclosure replaces expired informational
        # delivery authority; the previously accepted native result remains data.
        pointer=self.current_pointer(record['descriptor'])
        fetch=m._request(self.policy,'FETCH',task,pointer,use='GAME_ORDER')
        query=m._request(self.policy,'STATUS',task,pointer,use='GAME_ORDER',subject=fetch['request_id'],nonce=fetch['nonce'])
        response=self.io(query);c.require(response['kind']=='STATUS','game_confirm_status')
        self.store.observe(response['value'],pointer,fetch,self.policy,int(time.time()))
        status=response['value'];response=self.io(fetch);c.require(response['kind']=='BUNDLE','game_confirm_bundle')
        current_record=dict(descriptor=record['descriptor'],request=fetch,status=status,bundle=response['value'])
        checked=self.check(current_record)
        c.require(response['value']['body']==record['bundle']['body'],'game_confirm_offer_changed')
        self.store.import_body(c.check_bundle(response['value'],record['descriptor'],fetch,status,self.policy,int(time.time()),
            m._read(self.store.path)['highwater'],self.store.conflicts(),profile=m.profile()),pointer)
        m.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(response['value']['body'])))
        target=self.folder/('revision_'+str(draft['output']['source_revision']))/'accepted.json'
        raw=target.read_bytes();c.require(len(raw)==draft['witness_ref']['size_bytes'] and m.hashlib.sha256(raw).hexdigest()==draft['witness_ref']['sha256'],
            'game_confirm_native_witness_changed')
        witness=json.loads(raw)
        c.require(witness['actual_output']==draft['output']==witness['work']['output']
            and witness['work']['artifact']['artifact_id']==draft['consumed_work_ref'],'game_confirm_consumed_return')
        now=int(time.time());end=min(checked['effective_end'],grant['valid_until'])
        c.require(now<end,'game_confirmation_expired')
        order=dict(version='green.game_order.v01',run_id=self.game_boot['run_id'],intent_id=prompt['intent_id'],draft_id=draft['draft_id'],
            draft_sha256=c.sha(draft),offer_pointer_ref=draft['offer_pointer_ref'],offer_body_sha256=draft['offer_body_sha256'],
            consumed_work_ref=draft['consumed_work_ref'],item=prompt['item'],quantity=prompt['quantity'],amount_minor=prompt['amount_minor'],
            currency=prompt['currency'],payer=p.CUSTOMER,payee=p.PIZZERIA,bank=p.BANK_ROOT,confirmed_at=now,valid_until=end)
        order['order_id']='gameorder:'+c.sha(order);p.validate_order(order)
        consent='permission:game_confirm:'+c.sha(dict(grant=grant,intent=prompt))
        review=a.scoped_review('game:confirmed_order:'+c.sha(order),dict(order=order,current_source=checked,
            source_use='GAME_ORDER',native_return=draft['consumed_work_ref']),dict(explicit_current_confirmation=True,
                exact_current_offer=True,exact_accepted_native_return=True,game_only=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref=consent)
        c.require(review[2].decision=='ACCEPT','game_customer_order_root_refused')
        evidence=dict(current_record,draft=draft,customer_decision_ref=review[2].decision_id,consent_ref=consent)
        m._save(self.folder/'orders'/(c.sha(order)+'.json'),dict(order=order,source=evidence,confirmation=prompt,review=a.root_plain(review)))
        self.orders.append(order);self.actions.append(dict(kind='EXPLICIT_CONFIRM',intent=prompt['intent_id'],order=order['order_id']))
        return order,evidence
    def bank_request(self,op,order,evidence=None):
        if op!='CLOSE':
            grant=a.current_owner()
            c.require(('RECONCILE_GAME_ORDER' if op=='RECONCILE' else 'CONFIRM_GAME_ORDER') in grant['capabilities'],'game_customer_request_scope')
        request=p.request(op,order,self.bank_keys['key_ids'][0],evidence=evidence)
        envelope=c.sign(self.cap,self.keys,'GAME_REQUEST',request,p.POLICY_SHA)
        m._save(self.folder/'bank_requests'/(c.sha(request)+'.json'),dict(request=request))
        self.bank.send('REQUEST',envelope)
        try:message=self.bank.receive()
        except EOFError:
            c.require(op=='POST','game_reconcile_unconfirmed')
            self.bank_live=False
            pending=dict(version='green.game_pending.v01',state='UNKNOWN_DELIVERY',order_id=order['order_id'],
                request_ref=request['request_id'],receipt_received=False,new_intent_allowed=False,reconcile_only=True)
            m._save(self.folder/'pending'/(c.sha(order)+'.json'),pending)
            m._line('DELIVERY_UNKNOWN','customer',1,pending=pending)
            return None
        c.require(message['kind']=='RESPONSE','game_customer_bank_response')
        response=c.verify(message['value'],self.bank_keys,'GAME_RESPONSE',p.POLICY_SHA)
        c.require(response['request_ref']==request['request_id'] and response['order_id']==(None if order is None else order['order_id'])
            and response['recipient']==p.CUSTOMER and response['bank']==p.BANK_ROOT,'game_response_binding')
        m._save(self.folder/'bank_responses'/(c.sha(request)+'.json'),dict(request=request,response=message['value']))
        return response
    def accept(self,order,response):
        c.require(response['state'] in ('POSTED','REFUSED') and response['receipt'] is not None,'game_receipt_expected')
        receipt=response['receipt'];body=verify_receipt(receipt,order,(self.original_bank_keys,self.bank_keys))
        c.require(response['state']==body['state'],'game_response_receipt_state')
        # Persist exact observed outcome before later optional reporting/Root work.
        m._save(self.folder/'receipt_bytes'/(c.sha(receipt)+'.json'),receipt)
        grant=a.current_owner();review=a.scoped_review('game:receipt_consumption:'+c.sha(receipt),dict(order=order,receipt=body),
            dict(exact_order=True,anchored_bank_signature=True,simulated_only=True),root=p.CUSTOMER,task=order['order_id'],
            consent_ref='permission:game_receipt_read:'+c.sha(grant))
        c.require(review[2].decision=='ACCEPT','game_receipt_local_root')
        accepted=dict(order=order,receipt=receipt,review=a.root_plain(review),state=body['state'],fulfillment=False)
        m._save(self.folder/'accepted_receipts'/(c.sha(receipt)+'.json'),accepted);self.receipts.append(accepted)
        self.merchant.send('NOTICE',c.sign(self.cap,self.keys,'GAME_NOTICE',dict(order=order,receipt=receipt),p.POLICY_SHA))
        ack=self.merchant.receive();c.require(ack['kind']=='NOTICE_ACK','game_merchant_ack_kind')
        value=c.verify(ack['value'],self.game_boot['public_keys']['pizzeria'],'GAME_NOTICE_ACK',p.POLICY_SHA)
        c.require(value['order_id']==order['order_id'] and value['receipt_sha256']==c.sha(receipt),'game_merchant_ack_binding')
        m._save(self.folder/'merchant_readback'/(c.sha(receipt)+'.json'),ack)
        m._line('RECEIPT_ACCEPTED','customer',1,order_id=order['order_id'],state=body['state'],receipt=receipt,
            merchant_observed=value['observed_state'],fulfillment=False)
        return receipt
    def _run_game(self):
        task,record,draft,prompt=self.prepare(1);order,evidence=self.confirm(task,record,draft,prompt)
        c.require(self.bank_request('POST',order,evidence) is None,'game_expected_first_ack_cut')
        command=control();check_stop(command);c.shape(command,('kind','public_keys','epoch'))
        c.require(command['kind']=='BANK_REBIND' and command['epoch']==2
            and c.keyset(command['public_keys']).root_ids==(p.BANK_ROOT,),'game_customer_bank_rebind')
        self.bank_keys=command['public_keys'];self.bank=self.bank_channels[1];self.bank_live=True
        command=control();check_stop(command);c.shape(command,('kind','order_id'))
        c.require(command==dict(kind='RECONCILE',order_id=order['order_id']),'game_explicit_reconciliation')
        first=self.bank_request('RECONCILE',order);receipt=self.accept(order,first)
        duplicate=self.bank_request('POST',order)
        c.require(duplicate['state']=='POSTED' and duplicate['receipt']==receipt and duplicate['duplicate'] is True,
            'game_duplicate_not_original_receipt')
        controls=[]
        for name,value in (('amount_minor',order['amount_minor']+1),('payee','root:foreign_payee')):
            changed=dict(order,**{name:value});response=self.bank_request('POST',changed)
            c.require(response['state']=='REFUSED_ORDER_ID_CONFLICT' and response['receipt'] is None,'game_changed_order_not_refused')
            controls.append(dict(field=name,state=response['state'],new_debit=False))
        m._save(self.folder/'duplicate_controls.json',dict(order_id=order['order_id'],original_receipt_sha256=c.sha(receipt),
            duplicate_receipt_sha256=c.sha(duplicate['receipt']),controls=controls))
        task,record,draft,prompt=self.prepare(2);second,evidence=self.confirm(task,record,draft,prompt)
        refused=self.bank_request('POST',second,evidence);self.accept(second,refused)
        c.require(refused['state']=='REFUSED' and refused['receipt']['value']['reason']=='INSUFFICIENT_GAME_FUNDS','game_expected_funds_refusal')
        closed=self.bank_request('CLOSE',None);c.require(closed['state']=='CLOSED','game_bank_close');self.bank_live=False
        close=m._request(self.policy,'CLOSE',m.TASKS['restart']);reply=self.io(close)
        c.require(reply['kind']=='CLOSED' and c.verify(reply['value'],self.policy['peer_keys'],'CLOSE',c.sha(self.policy))==
            dict(request_ref=close['request_id'],session=1),'game_pizzeria_close')
        self.gate_live=False
        result=dict(status='PASS_GAME_CUSTOMER',process_id=os.getpid(),drafts=self.drafts,orders=self.orders,
            receipts=self.receipts,actions=self.actions,provider_calls=0,real_payments=0,fulfillment=False)
        m._save(self.folder/'game_result.json',result);return result

    def run_game(self):
        try:return self._run_game()
        except GameStopped:
            if self.bank_live:
                result=self.bank_request('CLOSE',None)
                c.require(result and result['state']=='CLOSED','game_stop_bank_close');self.bank_live=False
            if self.gate_live:
                request=m._request(self.policy,'CLOSE',m.TASKS['restart'])
                result=self.io(request);c.require(result['kind']=='CLOSED','game_stop_pizzeria_close')
                self.gate_live=False
            result=dict(status='CLOSED_BY_OPERATOR_NO_RETRY',drafts=self.drafts,orders=self.orders,receipts=self.receipts,
                pending_outcome_not_relabelled=True,provider_calls=0,real_payments=0)
            m._save(self.folder/'game_result.json',result);return result
