"""Current pizzeria authority issues one simulated kitchen ticket, never food/delivery."""
import select
import time
from . import kitchen_action as a,network08_kitchen_ledger as storage,network08_kitchen_protocol as k,checkout_protocol as p,network08_menu as m
c=k.c


class Kitchen:
    def __init__(self,folder,cap,keys,boot,epoch,context,*,withhold_ack=True,second_order=False,scene=False):
        self.folder,self.cap,self.keys,self.boot,self.epoch=folder,cap,keys,boot,epoch
        self.withhold_ack=withhold_ack
        self.scene=scene
        self.second_order=second_order
        self.quote_cart=scene in (m.WALLET_QUOTE,m.SHARED_SALE)
        self.policy=k.policy(second_order,quote_cart=self.quote_cart,shared=self.scene==m.SHARED_SALE)
        self.policy_sha=c.sha(self.policy)
        self.context=context
        self.dispatch_starts=0
        self.ledger=storage.Ledger(folder,boot['run_id'],boot['initial_kitchen_keys'],require_existing=epoch==2,
                                   second_order=second_order,quote_cart=self.quote_cart,shared=self.scene==m.SHARED_SALE)
    def current(self,capability):
        self.context.current();grant=a.current_owner()
        c.require(grant['root']==p.PIZZERIA and grant['service']=='kitchen' and grant['run_id']==self.boot['run_id']
            and grant['policy']==self.policy and capability in grant['capabilities'],'kitchen_current_scope')
        c.require(grant['key_id']==self.cap.key_id and grant['source_build']==self.context.config['source_build'],'network08_kitchen_current_service_identity')
        return grant
    def authenticate(self,envelope):
        value=c.verify(envelope,self.boot['public_keys']['customer'],'KITCHEN_REQUEST',self.policy_sha)
        k.validate_request(value,self.cap.key_id,int(time.time()),second_order=self.second_order,quote_cart=self.quote_cart,shared=self.scene==m.SHARED_SALE)
        if value['order'] is not None:
            c.require((value['order']['version']==p.SHARED_CART_VERSION)==(self.scene==m.SHARED_SALE),'network_shared_kitchen_order_profile')
        return value
    def response(self,request,state,*,receipt=None,reason=None,duplicate=False):
        return c.sign(self.cap,self.keys,'KITCHEN_RESPONSE',dict(version='green.kitchen_response.v01',
            request_ref=request['request_id'],order_id=None if request['order'] is None else request['order']['order_id'],
            merchant=p.PIZZERIA,recipient=p.CUSTOMER,state=state,receipt=receipt,reason=reason,
            duplicate=duplicate,epoch=self.epoch),self.policy_sha)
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
        # Establish otherwise-admissible current receiver prerequisites before
        # the independent authenticity/applicability test; no reservation yet.
        grant=self.current('ISSUE_SIMULATED_KITCHEN_TICKET')
        c.require(order['run_id']==self.boot['run_id'],'kitchen_order_shift')
        if request['source'] is not None:
            checked_source=k.checked_source(order,request['source'],self.boot['public_keys']['pizzeria'],self.boot['menu_roster_sha256'],scene=self.scene)
        else:checked_source=None
        c.require(checked_source is not None,'checkout_new_action_requires_source')
        # Explicit NETWORK08 policy: paid agreement is verified at its actual
        # recorded use, not revived as an expired present-tense disclosure.
        # Fresh current kitchen ISSUE authority is separately required here and
        # at every native installation/dispatch/execution boundary.
        try:k.paid_order(order,bank,(self.boot['initial_bank_keys'],self.boot['public_keys']['bank']))
        except ValueError as error:
            m._save(self.folder/'refusals'/(c.sha(request)+'.json'),dict(request=request,reason=str(error),counts=self.ledger.validate(),executor_starts=0,
                native_dispatch_starts=self.dispatch_starts,current_issue_scope=True,source_checked_sha256=checked_source,
                recorded_agreement_confirmed_at=order['confirmed_at'],current_issue_checked_at=int(time.time()),agreement_policy=self.policy['agreement_eligibility'],
                statement_authentic=k.statements.authenticate(bank,(self.boot['initial_bank_keys'],self.boot['public_keys']['bank'])) is not None))
            return self.response(request,'REFUSED_PAYMENT',reason='MERCHANT_STATEMENT_NOT_APPLICABLE' if str(error)=='checkout_statement_not_applicable' else 'PAYMENT_NOT_AUTHORIZED'),False
        c.require(order['run_id']==self.boot['run_id'],'kitchen_order_shift')
        k.checked_source(order,request['source'],self.boot['public_keys']['pizzeria'],self.boot['menu_roster_sha256'],scene=self.scene)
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
            k.checked_source(order,request['source'],self.boot['public_keys']['pizzeria'],self.boot['menu_roster_sha256'],scene=self.scene)
            c.require(db.in_transaction and self.ledger.validate()==job.get('after',before),'kitchen_current_locked_state')
            row=self.ledger.lookup(order,bank)
            c.require(row and row['state']==('TICKET_ISSUED' if job.get('after') else 'RESERVED'),'kitchen_reservation_current')
            end=min(current['valid_until'],request['deadline']);c.require(int(time.time())<end,'kitchen_current_expired')
            return end
        job['authorize']=authorize
        try:
            self.dispatch_starts+=1
            m._save(self.folder/'dispatch_starts'/(c.sha(order)+'.json'),dict(order_id=order['order_id'],native_dispatch_start=self.dispatch_starts))
            proof=a.dispatch(job);core=job['body'];body={n:v for n,v in core.items() if n not in ('core_id','version')}
            body.update(version='green.checkout_kitchen_cart_receipt.v02' if p.is_cart(order) else 'green.checkout_kitchen_receipt.v01',source_revision=order['source_revision'],audience=p.CUSTOMER,effect_core_sha256=c.sha(core),native_proof_sha256=c.sha(proof),
                native_receipt_ref=proof['receipt']['artifact_id'])
            body['receipt_id']='kitchenreceipt:'+c.sha(body)
            receipt=c.sign(self.cap,self.keys,'CHECKOUT_KITCHEN_RECEIPT',body,c.sha(order))
            self.ledger.finish(order,receipt,proof);db.commit()
            old=self.ledger.lookup(order,bank);self.old_receipt(old,order,bank)
            if self.quote_cart:
                from . import game_trace
                game_trace.mark(self.context.folder,'kitchen',order['run_id'],'kitchen.ticket',
                                order['order_id'],receipt=body['receipt_id'],cause=bank['value']['receipt_id'])
            m._save(self.folder/'outcomes'/(c.sha(order)+'.json'),dict(order=order,bank_receipt=bank,receipt=receipt,
                native_proof=proof,counts=self.ledger.validate(),epoch=self.epoch))
            cut=self.epoch==1 and (self.withhold_ack or self.second_order and p.is_cart(order))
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
