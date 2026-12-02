"""Current bank authority owns simulated funds and durable order outcomes only."""
import json
import time
from . import game_bank_action as a,checkout_bank_ledger as storage,checkout_protocol as p,checkout_menu as menu
from . import checkout_statement as statements
c=p.c


class Bank:
    def __init__(self,folder,cap,keys,boot,epoch,instrument,*,withhold_ack=True,quote_cart=False,shared=False):
        self.folder,self.cap,self.keys,self.boot,self.epoch=folder,cap,keys,boot,epoch
        self.instrument=instrument
        self.withhold_ack=withhold_ack
        self.ledger=storage.Ledger(folder,boot['run_id'],boot['initial_bank_keys'],initial_balance_minor=instrument.setup['initial_balance_minor'],require_existing=epoch==2,quote_cart=quote_cart,shared=shared)
        self.recipient_policy=menu.policies(boot['public_keys']['pizzeria'])['recipient']
        self.imports=menu.lifecycle.ImportStore(folder/'source_status')
    def current(self,operation):
        grant=a.current_owner()
        c.require(grant['root']==p.BANK_ROOT and operation in grant['capabilities']
            and grant['run_id']==self.boot['run_id'] and grant['policy']==self.ledger.policy,'game_bank_current_scope')
        return grant
    def authenticate(self,envelope):
        request=c.verify(envelope,self.boot['public_keys']['customer'],'GAME_REQUEST',p.POLICY_SHA)
        p.validate_request(request,bank_key_id=self.cap.key_id,now=int(time.time()))
        return request
    def source(self,request):
        order=request['order'];e=request['evidence']
        c.shape(e,('descriptor','request','status','bundle','draft','customer_decision_ref','consent_ref'))
        policy=self.recipient_policy
        c.require(e['request']['use_class']=='GAME_ORDER','game_order_source_use')
        checked=c.check_bundle(e['bundle'],e['descriptor'],e['request'],e['status'],policy,int(time.time()),
            menu._read(self.imports.path)['highwater'],self.imports.conflicts(),profile=menu.profile())
        draft=e['draft']
        c.shape(draft,('version','customer_root','output','offer_pointer_ref','offer_body_sha256','import_ref',
            'consumed_work_ref','witness_ref','root_decision_ref','request_ref','remaining_validity_seconds',
            'order_submitted','payment_requested','draft_id'))
        c.require(draft['version']=='green.game_menu_draft.v02' and draft['customer_root']==p.CUSTOMER,'game_draft_domain')
        d=dict(draft);draft_id=d.pop('draft_id')
        c.require(draft_id=='draft:'+c.sha(d) and c.sha(draft)==order['draft_sha256'] and draft_id==order['draft_id'],
            'game_order_draft_binding')
        offer=checked['body']['offer'];output=draft['output']
        c.shape(output,('state','item','currency','quantity','unit_price_minor','bank_root','amount_minor','source_revision'))
        c.require(all(type(output[name]) is int for name in ('quantity','unit_price_minor','amount_minor','source_revision'))
            and output['source_revision']==order['source_revision']==checked['body']['source_revision'],'game_draft_output_revision')
        c.require((output['item'],output['quantity'],output['amount_minor'],output['currency'],output['bank_root'])==
            (order['item'],order['quantity'],order['amount_minor'],order['currency'],p.BANK_ROOT)
            and output['item']==offer.get('item') and output['unit_price_minor']==offer['unit_price_minor']
            and output['amount_minor']==c.mul(output['quantity'],offer['unit_price_minor'])
            and output['state']=='DRAFT_NOT_SUBMITTED' and draft['order_submitted'] is False and draft['payment_requested'] is False,
            'game_order_amount_from_received_offer')
        c.require((order['offer_pointer_ref'],order['offer_body_sha256'],order['consumed_work_ref'])==
            (e['descriptor']['value']['pointer_id'],c.sha(checked['body']),draft['consumed_work_ref'])
            and draft['offer_pointer_ref']==order['offer_pointer_ref'] and draft['offer_body_sha256']==order['offer_body_sha256'],
            'game_order_source_return_join')
        c.require(offer['bank_root']==p.BANK_ROOT and order['run_id']==self.boot['run_id']
            and order['payer']==p.CUSTOMER and order['payee']==p.PIZZERIA and order['bank']==p.BANK_ROOT
            and order['currency']==p.POLICY['currency'],'game_order_business_scope')
        c.ref(e['customer_decision_ref']);c.ref(e['consent_ref'])
        return min(checked['source_end'],e['request']['deadline'],e['status']['value']['valid_until'],order['valid_until'])
    def response(self,request,state,*,receipt=None,merchant_statement=None,reason=None,duplicate=False):
        value=dict(version='green.checkout_response.v01',request_ref=request['request_id'],order_id=None if request['order'] is None else request['order']['order_id'],
            bank=p.BANK_ROOT,recipient=p.CUSTOMER,state=state,receipt=receipt,merchant_statement=merchant_statement,reason=reason,duplicate=duplicate,epoch=self.epoch)
        return c.sign(self.cap,self.keys,'GAME_RESPONSE',value,p.POLICY_SHA)
    def merchant_statement(self,order):
        row=self.ledger.db.execute('SELECT body FROM merchant_statements WHERE order_id=?',(order['order_id'],)).fetchone()
        c.require(row is not None,'checkout_missing_committed_statement')
        statement=json.loads(row[0])
        body=statements.verify(statement,order,(self.boot['initial_bank_keys'],c.crypto.trusted_root_key_set_to_plain_dict_v01(self.keys)))
        c.require(body['state']==self.ledger.lookup(order)['state'],'checkout_statement_durable_join')
        return statement
    def old_receipt(self,row,order):
        c.require(row['state'] in ('POSTED','REFUSED') and row['receipt'] is not None,'game_outcome_not_confirmed')
        anchors=(self.boot['initial_bank_keys'],c.crypto.trusted_root_key_set_to_plain_dict_v01(self.keys))
        matching=[x for x in anchors if row['receipt']['signature']['key_id'] in x['key_ids']]
        c.require(matching,'game_receipt_unanchored_key')
        body=c.verify(row['receipt'],matching[0],'GAME_RECEIPT',c.sha(order))
        c.require(body['order_id']==order['order_id'] and body['order_sha256']==c.sha(order)
            and body['state']==row['state'],'game_old_receipt_binding')
        if body['state']=='POSTED':
            proof=row['native_proof']
            c.require(proof and proof['executor_starts']==1 and proof['packet_id']==body['packet_ref']
                and proof['body_sha256']==c.sha(proof['effect_core'])==body['effect_core_sha256']
                and c.sha(proof)==body['native_proof_sha256'] and proof['receipt']['artifact_id']==body['native_receipt_ref']
                and all(proof['effect_core'][name]==body[name] for name in ('order_id','order_sha256','payer','payee','amount_minor',
                    'currency','balance_before_minor','balance_after_minor','packet_ref','root_decision_ref')),'game_native_receipt_custody')
        return body
    def acquire_input(self,request):
        return self.instrument.consume(input())

    def use_input(self,request,decision):
        c.require(self.instrument.current(decision),'checkout_private_input_changed')
        return request['deadline']

    def finalize_use(self,request,state):
        """The original checkout has no separate delegated-use journal."""

    def handle(self,envelope):
        request=self.authenticate(envelope)
        if request['op']=='CLOSE':return self.response(request,'CLOSED'),False
        grant=self.current('READ_GAME_OUTCOME');order=request['order']
        # Matching stored intent is read/reconciled even if its old offer expired.
        # Current query authority is required; old evidence grants no new debit.
        self.ledger.validate()
        try:existing=self.ledger.lookup(order)
        except ValueError as error:
            c.require(error.args==('game_order_id_conflict',),'game_lookup_failure')
            return self.response(request,'REFUSED_ORDER_ID_CONFLICT',reason='ORDER_ID_CONTENT_CONFLICT'),False
        if existing:
            if existing['state'] in ('POSTED','REFUSED'):
                self.old_receipt(existing,order)
                consent='permission:game_query:'+c.sha(grant)
                review=a.scoped_review('game:query:'+request['request_id'],dict(order_sha256=c.sha(order),state=existing['state']),
                    dict(authenticated_query=True,exact_durable_outcome=True,current_query_consent=True),
                    root=p.BANK_ROOT,task=request['request_id'],consent_ref=consent)
                c.require(review[2].decision=='ACCEPT','game_query_root_refused')
                menu._save(self.folder/'queries'/(c.sha(request)+'.json'),dict(request=request,review=a.root_plain(review),
                    receipt_sha256=c.sha(existing['receipt']),account=self.ledger.validate()))
                statement=self.merchant_statement(order)
                if existing['state']=='POSTED' and getattr(self,'settlement_required',False):
                    self.export_settlement(order,statement,request=request)
                return self.response(request,existing['state'],receipt=existing['receipt'],merchant_statement=statement,duplicate=True),False
            return self.response(request,'UNKNOWN_NO_RETRY',reason='RESERVATION_HAS_NO_FINAL_OUTCOME'),False
        if request['op']=='RECONCILE':return self.response(request,'NOT_FOUND_NO_RETRY',reason='NO_AUTOMATIC_NEW_POST'),False
        p.validate_order(order);grant=self.current('GAME_BANK_DEBIT')
        decision=self.acquire_input(request)
        if not decision['accepted']:return self.response(request,'REFUSED_AUTHORIZATION',reason='PAYMENT_NOT_AUTHORIZED'),False
        c.require(order['confirmed_at']<=int(time.time())<order['valid_until'],'game_confirmation_expired')
        end=min(self.source(request),grant['valid_until'],request['deadline'])
        policy=self.ledger.policy
        c.require(order['amount_minor']<=policy['max_order_amount_minor'],'game_order_limit')
        self.imports.observe(request['evidence']['status'],request['evidence']['descriptor']['value'],
            request['evidence']['request'],self.recipient_policy,int(time.time()))
        existing=self.ledger.reserve(order)
        if existing is not None:return self.response(request,'UNKNOWN_NO_RETRY',reason='COMPETING_RESERVATION'),False
        db=self.ledger.db;db.execute('BEGIN IMMEDIATE');before=self.ledger.validate()
        consent='permission:game_bank:'+c.sha(grant)
        try:
            fresh=min(self.source(request),self.current('GAME_BANK_DEBIT')['valid_until'],request['deadline'])
            funds=before['balance_minor']>=order['amount_minor']
            limits=before['debits']<policy['max_debits'] and before['total_debit_minor']+order['amount_minor']<=policy['max_total_debit_minor']
            if not funds or not limits:
                review=a.scoped_review('game:bank_review:'+order['order_id'],dict(order=order,account=before),
                    dict(current_consent=True,authenticated_payer=True,current_game_offer=True,
                        available_game_funds=funds,cumulative_limits=limits),root=p.BANK_ROOT,task=order['order_id'],consent_ref=consent)
                c.require(review[2].decision!='ACCEPT','game_expected_bank_refusal')
                body=dict(version='green.game_receipt.v01',state='REFUSED',order_id=order['order_id'],order_sha256=c.sha(order),
                    payer=order['payer'],payee=order['payee'],amount_minor=order['amount_minor'],currency=order['currency'],
                    draft_id=order['draft_id'],draft_sha256=order['draft_sha256'],offer_pointer_ref=order['offer_pointer_ref'],
                    offer_body_sha256=order['offer_body_sha256'],consumed_work_ref=order['consumed_work_ref'],bank=p.BANK_ROOT,
                    balance_before_minor=before['balance_minor'],balance_after_minor=before['balance_minor'],
                    reason='INSUFFICIENT_GAME_FUNDS' if not funds else 'GAME_POLICY_LIMIT',packet_ref=None,
                    root_decision_ref=review[2].decision_id,simulated=True,fulfillment=False)
                body['receipt_id']='gamereceipt:'+c.sha(body)
                proof=None;menu._save(self.folder/'refusals'/(c.sha(order)+'.json'),a.root_plain(review))
            else:
                job=dict(order=order,ledger=self.ledger,before=before,consent=consent,
                    dependencies=[c.sha(order),c.sha(request['evidence']),c.sha(grant),c.sha(before)])
                if getattr(self,'settlement_required',False):
                    applied=self.current_tariff(request)
                    native=self.fee_machine.run(order,applied)
                    job.update(tariff_scope=applied,tariff_native=native)
                    job['dependencies'] += [c.sha(applied),c.sha(native)]
                def authorize():
                    current=self.current('GAME_BANK_DEBIT');self.authenticate(envelope)
                    effective=min(self.source(request),current['valid_until'],request['deadline'],
                                  self.use_input(request,decision))
                    c.require(int(time.time())<effective and db.in_transaction,'game_current_effect_boundary')
                    if 'tariff_scope' in job:
                        c.require(self.current_tariff(request)==job['tariff_scope'],'tariff_changed_before_effect')
                    expected=job.get('after',before)
                    c.require(self.ledger.validate()==expected,'game_locked_account_changed')
                    row=self.ledger.lookup(order)
                    c.require(row and row['state']==('POSTED' if job.get('after') else 'RESERVED'),'game_reservation_current')
                    return effective
                job['authorize']=authorize;proof=a.dispatch(job);body=job['body']
            if proof is not None:
                body={k:v for k,v in body.items() if k not in ('version','core_id')}
                body['version']='green.game_receipt.v01'
            body.pop('receipt_id',None)
            body.update(effect_core_sha256=None if proof is None else proof['body_sha256'],
                native_proof_sha256=None if proof is None else c.sha(proof),
                native_receipt_ref=None if proof is None else proof['receipt']['artifact_id'])
            body['receipt_id']='gamereceipt:'+c.sha(body)
            receipt=c.sign(self.cap,self.keys,'GAME_RECEIPT',body,c.sha(order))
            self.ledger.finish(order,receipt,proof,body['root_decision_ref'])
            statement=statements.issue(self.cap,self.keys,order,body['state'])
            db.execute('INSERT INTO merchant_statements VALUES(?,?)',(order['order_id'],storage.text(statement)))
            if proof is not None and 'tariff_native' in job:
                self.sign_settlement(order,applied,native,statement,receipt)
            self.finalize_use(request,body['state'])
            if proof is not None and 'tariff_native' in job:
                c.require(self.current_tariff(request)==applied,'tariff_changed_before_commit')
            db.commit()
            # The only economic transaction is committed before any response or report.
            actual=self.ledger.lookup(order);self.old_receipt(actual,order)
            c.require(self.merchant_statement(order)==statement,'checkout_original_statement_after_commit')
            menu._save(self.folder/'outcomes'/(c.sha(order)+'.json'),dict(order=order,receipt=actual['receipt'],
                native_proof=actual['native_proof'],account=self.ledger.validate(),epoch=self.epoch))
            if proof is not None and 'tariff_native' in job:
                self.export_settlement(order,statement)
            cut=self.withhold_ack and self.epoch==1 and body['state']=='POSTED' and not (self.folder/'ack_cut.json').exists()
            if cut:menu._save(self.folder/'ack_cut.json',dict(order_id=order['order_id'],after_durable_commit=True,
                receipt_sha256=c.sha(receipt),account=self.ledger.validate(),response_sent=False))
            return self.response(request,body['state'],receipt=receipt,merchant_statement=statement),cut
        except BaseException as error:
            if db.in_transaction:db.rollback()
            # A committed outcome survives later evidence/publication errors.
            row=self.ledger.lookup(order)
            if row and row['state'] not in ('POSTED','REFUSED'):
                self.ledger.unknown(order,type(error).__name__)
            raise
    def serve(self,channel):
        import select
        for _ in range(16):
            select.select([channel.read_fd],[],[],None)
            message=channel.receive();c.require(message['kind']=='REQUEST','game_expected_bank_request')
            response,cut=self.handle(message['value'])
            if cut:
                menu._line('ACK_CUT','bank',self.epoch,order_id=response['value']['order_id'])
                return dict(status='CLOSED_ACK_WITHHELD_AFTER_COMMIT',snapshot=self.ledger.snapshot())
            channel.send('RESPONSE',response)
            if response['value']['state']=='CLOSED':return dict(status='CLOSED',snapshot=self.ledger.snapshot())
        raise ValueError('game_bank_request_budget')
