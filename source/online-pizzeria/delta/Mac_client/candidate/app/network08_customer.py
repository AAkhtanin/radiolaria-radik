"""Normal Green game controls; one exact confirmation, no automatic POST retry."""
import json,time,traceback
from pathlib import Path
from . import network08_menu as m,network08_bank_channel as channel,checkout_protocol as p
from . import checkout_statement as statements,game_bank_action as a,network08_kitchen_channel as kitchen_channel
from . import network08_kitchen_protocol as k,network08_status as status
c=p.c

class Customer(m.Recipient):
    def __init__(self,build,folder,cap,keys,context,network,*,scene=False):
        self.build,self.context=build,context
        self.game_boot=dict(run_id=context.config['run_id'])
        self.orders=[];self.actions=[]
        self.bank_client=channel.Client(folder,context.config,context.identity,cap,keys,network)
        self.kitchen_client=kitchen_channel.Client(folder,context.config,context.identity,cap,keys,network,
            second_order=scene in ('second_order','kitchen_progress',m.INTEGRATED),
            capture_plaintext=context.capture_plaintext,shared=scene==m.SHARED_SALE,quote_cart=scene in (m.WALLET_QUOTE,m.SHARED_SALE))
        m._save(folder/'scenario.json',dict(quantity=1 if scene else 2))
        super().__init__(folder,cap,keys,dict(own_policy=m.policies(context.config['peers']['pizzeria']['public_keys'],transport_binding=context.sha,scene=scene)['recipient']),
            m_transport(context),1,self.event,scene=scene)
        from .network08_transport import DiscoveryClient
        self.discovery=DiscoveryClient(context,cap,keys,'customer');self.observer=None
    def event(self,label,value):
        m._save(self.folder/'events'/(str(time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
    def emit(self,kind,**value):
        record=dict(name='customer',event=dict(kind=kind,**value));self.observer(record)
        m._save(self.folder/'public_events'/(str(time.monotonic_ns())+'_'+kind+'.json'),record)
    def confirm(self,task,record,draft,prompt,command):
        c.shape(command,('kind','intent'))
        c.require(command['kind']=='CONFIRM' and command['intent']==prompt,'game_explicit_confirmation_binding')
        grant=a.current_owner();c.require('CONFIRM_GAME_ORDER' in grant['capabilities'],'game_customer_consent_scope')
        return self.make_order(task,record,draft,prompt,grant,lambda: int(time.time())<grant['valid_until'],
                               'EXPLICIT_CONFIRM')

    def make_order(self,task,record,draft,prompt,grant,authority_check,decision_kind,*,authority_end=None):
        c.require(authority_check(),'game_order_current_authority')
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
        c.require(authority_check(),'game_order_current_authority')
        now=int(time.time());end=min(checked['effective_end'],grant['valid_until'],
                                      grant['valid_until'] if authority_end is None else authority_end)
        c.require(now<end,'game_confirmation_expired')
        order=dict(version='green.checkout_order.v01',run_id=self.game_boot['run_id'],intent_id=prompt['intent_id'],draft_id=draft['draft_id'],
            draft_sha256=c.sha(draft),offer_pointer_ref=draft['offer_pointer_ref'],offer_body_sha256=draft['offer_body_sha256'],
            consumed_work_ref=draft['consumed_work_ref'],item=prompt['item'],quantity=prompt['quantity'],amount_minor=prompt['amount_minor'],
            currency=prompt['currency'],payer=p.CUSTOMER,payee=p.PIZZERIA,bank=p.BANK_ROOT,confirmed_at=now,valid_until=end,source_revision=draft['output']['source_revision'])
        order['order_id']='gameorder:'+c.sha(order);p.validate_order(order)
        consent='permission:game_confirm:'+c.sha(dict(grant=grant,intent=prompt))
        review=a.scoped_review('game:confirmed_order:'+c.sha(order),dict(order=order,current_source=checked,
            source_use='GAME_ORDER',native_return=draft['consumed_work_ref']),dict(current_confirmation_authorized=True,
                exact_current_offer=True,exact_accepted_native_return=True,game_only=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref=consent)
        c.require(review[2].decision=='ACCEPT','game_customer_order_root_refused')
        evidence=dict(current_record,draft=draft,customer_decision_ref=review[2].decision_id,consent_ref=consent)
        m._save(self.folder/'orders'/(c.sha(order)+'.json'),dict(order=order,source=evidence,confirmation=prompt,review=a.root_plain(review)))
        self.orders.append(order);self.actions.append(dict(kind=decision_kind,intent=prompt['intent_id'],order=order['order_id']))
        if self.scene:
            return order,evidence
        # The receiver control is not a second purchase. Create its independent
        # typed intent under explicit laboratory authority while the exact source
        # is genuinely current, before any external observer or network callback.
        grant=a.current_owner();c.require('CREATE_LABELLED_KITCHEN_CONTROL' in grant['capabilities'],'network08_lab_scope')
        fresh=self.check(current_record);lab_now=int(time.time())
        c.require(lab_now<min(end,fresh['effective_end']),'network08_lab_source_expired')
        other=dict(order,intent_id='kitchencontrol:'+m.secrets.token_hex(16),confirmed_at=lab_now)
        other.pop('order_id');other['order_id']='gameorder:'+c.sha(other);p.validate_order(other)
        lab_consent='permission:network08_receiver_control:'+c.sha(dict(grant=grant,order=other))
        lab_review=a.scoped_review('network08:receiver_control:'+c.sha(other),dict(order=other,current_source=fresh,native_return=draft['consumed_work_ref']),
            dict(independent_intent=True,same_terms=True,current_source=True,no_second_purchase=True,labelled_receiver_control=True),
            root=p.CUSTOMER,task=other['order_id'],consent_ref=lab_consent)
        c.require(lab_review[2].decision=='ACCEPT','network08_lab_root_refused')
        lab_source=dict(evidence,customer_decision_ref=lab_review[2].decision_id,consent_ref=lab_consent)
        self.lab_order,self.lab_source=other,lab_source
        m._save(self.folder/'kitchen_applicability_intent.json',dict(label='INDEPENDENT_RECEIVER_CONTROL_NOT_A_SECOND_PURCHASE',
            order=other,source=lab_source,review=a.root_plain(lab_review)))
        return order,evidence

    def run(self,observer,control):
        try:return self._run(observer,control)
        except BaseException as error:
            # Preserve first failure even though the ordinary UI contains the
            # exception and keeps the local operator/history surface available.
            value=dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,
                code=error.args[0] if type(error) is ValueError and error.args else None,errno=getattr(error,'errno',None),
                stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
            try:m._save(self.folder/'game_first_failure.json',value)
            except BaseException as secondary:
                print(json.dumps(dict(status='SECONDARY_REPORTING_FAILURE',error_class=type(secondary).__name__)),file=m.sys.stderr,flush=True)
            raise
    def _run(self,observer,control):
        self.observer=observer;task=m.TASKS['revision1'];descriptor=self.describe(task);record,draft=self.consume(descriptor,task)
        prompt=dict(intent_id='gameintent:'+m.secrets.token_hex(16),draft_id=draft['draft_id'],draft_sha256=c.sha(draft),
            item=draft['output']['item'],quantity=draft['output']['quantity'],amount_minor=draft['output']['amount_minor'],currency='GAME_EUR',bank=p.BANK_ROOT)
        m._save(self.folder/'draft_prompt.json',dict(prompt=prompt,draft=draft));self.emit('DRAFT_READY',prompt=prompt,draft=draft)
        command=control()
        if command==dict(kind='STOP'):return dict(status='CLOSED_BY_OPERATOR_NO_RETRY',orders=[],provider_calls=0)
        order,evidence=self.confirm(task,record,draft,prompt,command)
        self.emit('CHECKOUT_ORDER_CONFIRMED',order_id=order['order_id'])
        response,pending=self.bank_client.request('POST',order,evidence)
        c.require(response is None,'network08_expected_labelled_reply_loss')
        status.persist(self.folder,'BANK_ACK_LOST',order,None,None,self.bank_client.initial_bank,(self.kitchen_client.initial_kitchen,))
        self.emit('DELIVERY_UNKNOWN',pending=pending)
        command=control()
        if command==dict(kind='STOP'):
            partial=dict(status='CLOSED_BY_OPERATOR_NO_RETRY',orders=[order],pending=pending,
                receipt_received=False,reconcile_only=True,provider_calls=0,real_payments=0)
            m._save(self.folder/'game_partial.json',partial);return partial
        c.require(command==dict(kind='RECONCILE',order_id=order['order_id']),'network08_explicit_reconcile')
        self.bank_client.recovery=True
        response,request=self.bank_client.request('RECONCILE',order)
        c.require(response is not None and response['state']=='POSTED','network08_recovery_unconfirmed')
        receipt=response['merchant_statement'];body=statements.verify(receipt,order,(self.bank_client.initial_bank,))
        scope=a.current_owner();review=a.scoped_review('network08:receipt:'+c.sha(receipt),dict(order=order,statement=body),
            dict(exact_order=True,original_issuer_verified=True,current_read_authority=True),root=p.CUSTOMER,task=order['order_id'],
            consent_ref='permission:network08_read:'+c.sha(scope))
        c.require(review[2].decision=='ACCEPT','network08_customer_receipt_root')
        m._save(self.folder/'accepted_statement.json',dict(order=order,statement=receipt,review=a.root_plain(review)))
        self.emit('RECEIPT_ACCEPTED',order_id=order['order_id'],state='POSTED',receipt=receipt,merchant_observed='PAYMENT_CONFIRMED_KITCHEN_NOT_YET_ACKNOWLEDGED')
        # Fixed, declared readback control: a second fresh READ, never a POST
        # retry or a second order. Its response is counted independently.
        again,second_request=self.bank_client.request('RECONCILE',order)
        c.require(again and again['state']=='POSTED' and again['duplicate'] is True and again['merchant_statement']==receipt,
            'network08_original_statement_readback')
        # This normal receiver gets an authentic P1 for O1 with an independent
        # otherwise eligible O2. Same terms do not establish applicability.
        refused,_=self.kitchen_client.request('ACCEPT',self.lab_order,receipt,self.lab_source)
        c.require(refused and refused['state']=='REFUSED_PAYMENT' and refused['reason']=='MERCHANT_STATEMENT_NOT_APPLICABLE'
            and refused['receipt'] is None,'network08_other_order_not_refused')
        m._save(self.folder/'kitchen_applicability_result.json',dict(order_id=self.lab_order['order_id'],payment_order_id=order['order_id'],
            statement_authentic=True,response=refused,second_purchase=False))
        accepted,pending=self.kitchen_client.request('ACCEPT',order,receipt,evidence)
        c.require(accepted is None,'network08_expected_kitchen_reply_loss')
        status.persist(self.folder,'KITCHEN_ACK_LOST',order,receipt,None,self.bank_client.initial_bank,(self.kitchen_client.initial_kitchen,))
        self.emit('KITCHEN_DELIVERY_UNKNOWN',pending=pending)
        command=control()
        if command==dict(kind='STOP'):
            partial=dict(status='CLOSED_BY_OPERATOR_NO_RETRY',orders=[order],statement=receipt,pending=pending,
                kitchen_receipt_received=False,reconcile_only=True,provider_calls=0,real_payments=0)
            m._save(self.folder/'game_partial.json',partial);return partial
        c.require(command==dict(kind='RECONCILE',order_id=order['order_id']),'network08_explicit_kitchen_reconcile')
        self.kitchen_client.recovery=True
        response,_=self.kitchen_client.request('RECONCILE',order,receipt)
        c.require(response and response['state']=='TICKET_ISSUED' and response['duplicate'] is True,'network08_kitchen_recovery_unconfirmed')
        ticket=response['receipt'];ticket_body=k.verify_receipt(ticket,order,receipt,(self.kitchen_client.initial_kitchen,))
        scope=a.current_owner();review=a.scoped_review('network08:kitchen_receipt:'+c.sha(ticket),dict(order=order,statement_sha256=c.sha(receipt),ticket=ticket_body),
            dict(exact_order=True,original_kitchen_issuer=True,current_read_authority=True),root=p.CUSTOMER,task=order['order_id'],
            consent_ref='permission:network08_kitchen_read:'+c.sha(scope))
        c.require(review[2].decision=='ACCEPT','network08_customer_kitchen_receipt_root')
        m._save(self.folder/'accepted_kitchen_receipt.json',dict(order=order,statement=receipt,receipt=ticket,review=a.root_plain(review)))
        status.persist(self.folder,'KITCHEN_RECONCILED',order,receipt,ticket,self.bank_client.initial_bank,(self.kitchen_client.initial_kitchen,))
        self.emit('KITCHEN_RECEIPT_ACCEPTED',order_id=order['order_id'],state='TICKET_ISSUED',ticket_id=ticket_body['ticket_id'],merchant_receipt=ticket,bank_receipt=receipt)
        again,_=self.kitchen_client.request('RECONCILE',order,receipt)
        c.require(again and again['state']=='TICKET_ISSUED' and again['duplicate'] is True and again['receipt']==ticket,'network08_original_ticket_readback')
        bank_enrollment=channel.Enrollment.acquire(self.folder,self.context.config,recovery=True)
        kitchen_enrollment=kitchen_channel.Enrollment.acquire(self.folder,self.context.config,recovery=True)
        result=dict(status='PASS_PIZZERIA_FULFILLMENT_ROUTE',version='green.network08_result.v01',drafts=[draft],orders=[order],
            statement=receipt,kitchen_receipt=ticket,bank_POST_requests=1,reconcile_requests=2,received_confirmations=2,
            kitchen_ACCEPT_requests=2,kitchen_reconcile_requests=2,kitchen_received_responses=3,kitchen_ticket_confirmations=2,kitchen_applicability_refusals=1,
            original_issuer_key_id=receipt['signature']['key_id'],current_connection_key_id=c.decode(bank_enrollment.config_bytes)['peers']['bank']['public_keys']['key_ids'][0],
            original_kitchen_issuer_key_id=ticket['signature']['key_id'],current_kitchen_connection_key_id=c.decode(kitchen_enrollment.config_bytes)['peers']['kitchen']['public_keys']['key_ids'][0],
            provider_calls=0,real_payments=0,fulfillment='ONE_KITCHEN_ACCEPTANCE_NOT_COOKING_OR_DELIVERY',authority_restored=False)
        c.require(result['original_issuer_key_id']!=result['current_connection_key_id'] and result['original_kitchen_issuer_key_id']!=result['current_kitchen_connection_key_id'],
            'network08_distinct_issuers_and_connections')
        m._save(self.folder/'game_result.json',result);return result
    def browser(self):
        from .pilot_browser import run_browser
        from .pilot_airfare_example import SOURCES
        from config import pilot_genesis as g
        names=('index.html','cockpit.css','cockpit.js','station_plant.js','station_capture.js','station_desk.js','station_overview.js','station_recording.json')
        assets={n:g.read(self.build.code_root,'support/browser/'+n) for n in names};sheets={n:g.read(self.build.code_root,n) for n in SOURCES}
        page=assets['index.html'].decode().replace('Start game — no order yet','Discover network menu — no order yet')
        for old,new in (
            ('Private local game · simulated funds · zero model calls','Private network game · mutual TLS 1.3 · zero model calls'),
            ('Pizzeria → Customer → Game bank → Kitchen','DRS → Pizzeria → Green → Game bank → Kitchen'),
            ('Local simulated funds and kitchen tickets only. A bank receipt is not merchant acceptance. A kitchen ticket means the kitchen received this exact order, not cooking, handover or delivery.',
             'One simulated debit and one kitchen ticket. Separate lost replies are recovered under fresh read authority. A ticket means acceptance, not cooking or delivery. No real payment.')):
            c.require(page.count(old)==1,'network08_reviewed_html_anchor');page=page.replace(old,new,1)
        assets['index.html']=page.encode()
        script=assets['cockpit.js'].decode()
        replacements=(
            ("Complete: one simulated debit, one funds refusal, exact duplicate recovery, all processes closed.",
             "Original signed statement recovered. Kitchen acceptance is a separate observation. Other owners stop their services independently."),
            ("Restarting the bank on its existing ledger and reading the original outcome.",
             "Reading the original outcome from the explicitly re-enrolled bank. No new POST."),
            ("Bank ${body.state}: ${(body.amount_minor/100).toFixed(2)} GAME EUR · ${body.reason} · balance ${(body.balance_after_minor/100).toFixed(2)} GAME EUR · ${body.receipt_id}. Merchant: ${row.merchant_observed}.",
             "Bank ${body.state}: ${(body.amount_minor/100).toFixed(2)} GAME EUR · ${body.receipt_id}. Original issuer key ${row.receipt.signature.key_id}. Current bank connection key ${game.result?.current_connection_key_id||'read result pending'}. Payment confirmed; see the separate kitchen observation."))
        replacements+=(("Restarting the pizzeria kitchen on its existing ledger; reading the original ticket and receipt.","Reading the original ticket from the explicitly re-enrolled kitchen. No new ACCEPT."),)
        replacements+=(("Complete: one bank debit, one kitchen ticket, exact receipt recovery and one refused unpaid order. All processes closed.",
            "Complete: one simulated debit, one kitchen ticket and exact original receipt recovery. A different order with the same payment was refused before execution. Other owners stop independently."),)
        for old,new in replacements:
            c.require(script.count(old)==1,'network08_reviewed_game_ui_anchor');script=script.replace(old,new,1)
        assets['cockpit.js']=script.encode()
        def unavailable(*_):raise ValueError('network08_has_no_model_account')
        return run_browser(self.folder,[],assets,sheets,int(time.time())+86400,6,unavailable,unavailable,
            open_browser=False,build_id=self.build.identity,approved_build=self.build,game_exchange=self.run,owner_stop=self.folder/'owner_stop.json')

def m_transport(context):
    from .network08_transport import GateClient
    return GateClient(context)
