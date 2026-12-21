"""Current pizzeria authority issues one simulated kitchen ticket, never food/delivery."""
import select
import time
from . import kitchen_action as a,kitchen_ledger as storage,kitchen_protocol as k,game_protocol as p,game_menu as m
c=k.c


class Kitchen:
    def __init__(self,folder,cap,keys,boot,epoch):
        self.folder,self.cap,self.keys,self.boot,self.epoch=folder,cap,keys,boot,epoch
        self.ledger=storage.Ledger(folder,boot['run_id'],boot['initial_kitchen_keys'],require_existing=epoch==2)
    def current(self,capability):
        grant=a.current_owner()
        c.require(grant['root']==p.PIZZERIA and grant['service']=='kitchen' and grant['run_id']==self.boot['run_id']
            and grant['policy']==k.POLICY and capability in grant['capabilities'],'kitchen_current_scope')
        return grant
    def authenticate(self,envelope):
        value=c.verify(envelope,self.boot['public_keys']['customer'],'KITCHEN_REQUEST',k.POLICY_SHA)
        k.validate_request(value,self.cap.key_id,int(time.time()));return value
    def response(self,request,state,*,receipt=None,reason=None,duplicate=False):
        return c.sign(self.cap,self.keys,'KITCHEN_RESPONSE',dict(version='green.kitchen_response.v01',
            request_ref=request['request_id'],order_id=None if request['order'] is None else request['order']['order_id'],
            merchant=p.PIZZERIA,recipient=p.CUSTOMER,state=state,receipt=receipt,reason=reason,
            duplicate=duplicate,epoch=self.epoch),k.POLICY_SHA)
    def old_receipt(self,old,order,bank_receipt):
        body=k.verify_receipt(old['receipt'],order,bank_receipt,(self.boot['initial_kitchen_keys'],
            c.crypto.trusted_root_key_set_to_plain_dict_v01(self.keys)))
        proof=old['native_proof']
        c.require(proof and proof['executor_starts']==1 and proof['packet_id']==body['packet_ref']
            and c.sha(proof)==body['native_proof_sha256'] and c.sha(proof['effect_core'])==body['effect_core_sha256']
            and proof['receipt']['artifact_id']==body['native_receipt_ref'],'kitchen_old_native_custody')
        rows=self.ledger.db.execute('SELECT body FROM tickets WHERE id=? AND order_id=?',(body['ticket_id'],order['order_id'])).fetchall()
        c.require(len(rows)==1 and c.decode(rows[0][0].encode())==proof['effect_core'],'kitchen_old_ticket_custody')
        return body
    def handle(self,envelope):
        request=self.authenticate(envelope)
        if request['op']=='CLOSE':self.current('READ_KITCHEN_OUTCOME');return self.response(request,'CLOSED'),False
        grant=self.current('READ_KITCHEN_OUTCOME');order=request['order'];bank=request['bank_receipt']
        self.ledger.validate()
        try:old=self.ledger.lookup(order,bank)
        except ValueError as error:
            c.require(error.args==('kitchen_order_id_conflict',),'kitchen_lookup_failure')
            return self.response(request,'REFUSED_ORDER_ID_CONFLICT',reason='EXACT_ORDER_AND_PAYMENT_REQUIRED'),False
        if old:
            if old['state']=='TICKET_ISSUED':
                self.old_receipt(old,order,bank)
                review=a.scoped_review('kitchen:lookup:'+request['request_id'],dict(order=order,receipt_sha256=c.sha(old['receipt'])),
                    dict(current_lookup_permission=True,exact_durable_ticket=True),root=p.PIZZERIA,task=order['order_id'],
                    consent_ref='permission:kitchen_lookup:'+c.sha(grant))
                c.require(review[2].decision=='ACCEPT','kitchen_lookup_root')
                m._save(self.folder/'queries'/(c.sha(request)+'.json'),dict(request=request,review=a.root_plain(review),
                    receipt_sha256=c.sha(old['receipt']),counts=self.ledger.validate()))
                return self.response(request,'TICKET_ISSUED',receipt=old['receipt'],duplicate=True),False
            return self.response(request,'UNKNOWN_NO_RETRY',reason='NO_CONFIRMED_TICKET'),False
        if request['op']=='RECONCILE':return self.response(request,'NOT_FOUND_NO_RETRY',reason='NO_NEW_KITCHEN_ACTION'),False
        # Bank signatures cover the exact full order, not just its price. Historical
        # terms go back to their source owner; they supply facts, no current grant.
        try:k.paid_order(order,bank,(self.boot['initial_bank_keys'],self.boot['public_keys']['bank']))
        except ValueError as error:
            m._save(self.folder/'refusals'/(c.sha(request)+'.json'),dict(request=request,reason=str(error),counts=self.ledger.validate()))
            return self.response(request,'REFUSED_PAYMENT',reason='NO_POSTED_BANK_RECEIPT_FOR_EXACT_ORDER'),False
        c.require(order['run_id']==self.boot['run_id'],'kitchen_order_shift')
        k.checked_source(order,request['source'],self.boot['public_keys']['pizzeria'])
        grant=self.current('ISSUE_SIMULATED_KITCHEN_TICKET')
        if self.ledger.reserve(order,bank):return self.response(request,'UNKNOWN_NO_RETRY',reason='COMPETING_RESERVATION'),False
        db=self.ledger.db;db.execute('BEGIN IMMEDIATE');before=self.ledger.validate()
        fingerprint=c.sha(request);ticket='kitchenticket:'+c.sha(dict(run_id=self.boot['run_id'],order=order,bank_receipt=bank))
        job=dict(order=order,bank_receipt=bank,ledger=self.ledger,before=before,ticket_id=ticket,
            consent='permission:kitchen_ticket:'+c.sha(grant),dependencies=[c.sha(order),c.sha(bank),c.sha(request['source']),c.sha(grant)],
            effect_inputs=dict(order,order_sha256=c.sha(order),bank_receipt_sha256=c.sha(bank)))
        def authorize():
            current=self.current('ISSUE_SIMULATED_KITCHEN_TICKET');self.authenticate(envelope)
            c.require(c.sha(request)==fingerprint,'kitchen_acquired_request_changed')
            k.paid_order(order,bank,(self.boot['initial_bank_keys'],self.boot['public_keys']['bank']))
            k.checked_source(order,request['source'],self.boot['public_keys']['pizzeria'])
            c.require(db.in_transaction and self.ledger.validate()==job.get('after',before),'kitchen_current_locked_state')
            row=self.ledger.lookup(order,bank)
            c.require(row and row['state']==('TICKET_ISSUED' if job.get('after') else 'RESERVED'),'kitchen_reservation_current')
            end=min(current['valid_until'],request['deadline']);c.require(int(time.time())<end,'kitchen_current_expired')
            return end
        job['authorize']=authorize
        try:
            proof=a.dispatch(job);core=job['body'];body={n:v for n,v in core.items() if n not in ('core_id','version')}
            body.update(version='green.kitchen_receipt.v01',effect_core_sha256=c.sha(core),native_proof_sha256=c.sha(proof),
                native_receipt_ref=proof['receipt']['artifact_id'])
            body['receipt_id']='kitchenreceipt:'+c.sha(body)
            receipt=c.sign(self.cap,self.keys,'KITCHEN_RECEIPT',body,c.sha(order))
            self.ledger.finish(order,receipt,proof);db.commit()
            old=self.ledger.lookup(order,bank);self.old_receipt(old,order,bank)
            m._save(self.folder/'outcomes'/(c.sha(order)+'.json'),dict(order=order,bank_receipt=bank,receipt=receipt,
                native_proof=proof,counts=self.ledger.validate(),epoch=self.epoch))
            cut=self.epoch==1
            if cut:m._save(self.folder/'ack_cut.json',dict(order_id=order['order_id'],ticket_id=ticket,after_durable_commit=True,
                receipt_sha256=c.sha(receipt),counts=self.ledger.validate(),response_sent=False))
            return self.response(request,'TICKET_ISSUED',receipt=receipt),cut
        except BaseException as error:
            if db.in_transaction:db.rollback()
            old=self.ledger.lookup(order,bank)
            if old and old['state']!='TICKET_ISSUED':self.ledger.unknown(order,bank,type(error).__name__)
            raise
    def serve(self,channel):
        for _ in range(16):
            select.select([channel.read_fd],[],[],None)
            value=channel.receive();c.require(value['kind']=='REQUEST','kitchen_expected_request')
            response,cut=self.handle(value['value'])
            if cut:
                m._line('KITCHEN_ACK_CUT','kitchen',self.epoch,order_id=response['value']['order_id'])
                return dict(status='CLOSED_KITCHEN_ACK_WITHHELD',snapshot=self.ledger.snapshot())
            channel.send('RESPONSE',response)
            if response['value']['state']=='CLOSED':return dict(status='CLOSED',snapshot=self.ledger.snapshot())
        raise ValueError('kitchen_request_budget')
