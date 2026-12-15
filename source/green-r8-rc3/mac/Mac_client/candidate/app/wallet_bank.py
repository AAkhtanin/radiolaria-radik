"""Wallet receiver. The existing native bank remains the sole debit writer."""

import hmac
import secrets
import time
from datetime import datetime, timezone

from . import checkout_statement, game_bank_action as action, network08_bank_service
from . import network08_identity as identity, wallet_contract as w, wallet_local as local
from .wallet_transport import PrivateInput

c,p = w.c,w.payment


def read_control(folder):
    keys=local.read_control(folder,'wallet_owner_anchor.json')
    c.require(c.keyset(keys).root_ids==('root:radik:wallet_owner',),'wallet_bank_owner_anchor')
    return keys


class Issuer:
    balance_ceiling=6000

    def __init__(self,folder,challenge):
        with local.held_private(folder/'private/issuer/test_record.json') as setup:
            c.shape(setup,('cardholder','PAN','expiry','initial_balance_minor'))
            c.require(type(setup['cardholder']) is str and setup['cardholder'].startswith('TRAINING_')
                and setup['PAN']=='4242424242424242' and setup['expiry']=='12/34'
                and type(setup['initial_balance_minor']) is int and 0<=setup['initial_balance_minor']<=self.balance_ceiling,
                'wallet_issuer_training_record')
            self._record=setup
        self._challenge=challenge
        self.setup={'initial_balance_minor':self._record['initial_balance_minor']}

    def validate(self,fields):
        now=datetime.now(timezone.utc)
        month,year=map(int,self._record['expiry'].split('/'))
        accepted=(2000+year,month)>=(now.year,now.month)
        accepted=accepted and all(hmac.compare_digest(fields[name],self._record[name])
                                  for name in ('cardholder','PAN','expiry'))
        return accepted and hmac.compare_digest(fields['challenge'],self._challenge)


class QuoteIssuer(Issuer):
    balance_ceiling=8000


class WalletBank(network08_bank_service.Bank):
    def __init__(self, root, folder, cap, keys, boot, epoch, issuer, context, *, withhold_ack=False,quote_cart=False,shared_contract=None):
        if shared_contract is not None:
            self.contract=shared_contract
        elif quote_cart:
            from . import wallet_quote_contract
            self.contract=wallet_quote_contract
        else:
            self.contract=w
        super().__init__(folder,cap,keys,boot,epoch,issuer,context,withhold_ack=withhold_ack,
                         scene=self.contract.PROFILE,second_order=quote_cart)
        self.settlement_required=quote_cart
        self.fee_machine=None
        if quote_cart:
            from . import settlement_ledger
            settlement_ledger.schema(self.ledger.db)
        self.root=root
        self.shared_contract=shared_contract
        self.owner_keys=self.read_owner_keys()
        self._active=None
        self.counts=dict(post_headers=0,private_inputs=0,issuer_refusals=0,reconciliation_reads=0)
        self.ledger.db.execute("""CREATE TABLE IF NOT EXISTS wallet_uses(
            use_key TEXT PRIMARY KEY, order_sha TEXT NOT NULL, order_id TEXT NOT NULL UNIQUE,
            state TEXT NOT NULL CHECK(state IN ('BOUND','POSTED','REFUSED')))""")

    def current_tariff(self,request):
        from . import settlement_tariff as tariff
        self._check_owner()
        self.current('GAME_BANK_DEBIT')
        applied=tariff.agreement(self.root,self.context.config,int(time.time()))
        grant=self._active['envelope'] if self._active else None
        c.require(grant is not None and self._active['request']==request,'tariff_bound_order_required')
        pinned=grant['value']['mandate']['value']['tariff']
        c.require(pinned==c.sha(applied) and self.fee_machine is not None and
            c.sha(self.fee_machine.qualification)==tariff.activation((tariff.get(self.root,'shared_current_terms.json')['activation'] if self.shared_contract is not None else tariff.get(self.root,'tariff_activation.json')),
                self.context.config,int(time.time()))['qualification'],'tariff_mandate_or_qualification_changed')
        current=self.ledger.db.execute('SELECT active FROM tariff_scope WHERE id=1').fetchone()
        c.require(current==(applied['activation_sha256'],),'tariff_version_not_active')
        return applied

    def sign_settlement(self,order,applied,native,statement,receipt):
        from . import settlement_tariff as tariff, settlement_ledger
        db=self.ledger.db
        settlement_ledger.check(db,order)
        value=dict(version=tariff.VERSION,order_id=order['order_id'],order_sha256=c.sha(order),world=order['run_id'],
            payee=order['payee'],currency=order['currency'],gross=native['gross'],fee=native['fee'],net=native['net'],
            applied=applied,native=native,paid_statement_sha256=c.sha(statement))
        c.require(self.ledger.lookup(order)['receipt']==receipt,'tariff_private_receipt_join')
        signed=c.sign(self.cap,self.keys,'MERCHANT_TARIFF_SETTLEMENT',value,tariff.STATEMENT_DOMAIN)
        tariff.verify_statement(signed,self.boot['initial_bank_keys'],order)
        written=db.execute('UPDATE settlements SET signed=? WHERE order_id=? AND signed IS NULL',
            (c.canonical(signed).decode(),order['order_id'])).rowcount
        c.require(written==1 and settlement_ledger.committed(db,order)==signed,'tariff_signed_settlement_join')

    def export_settlement(self,order,statement,*,request=None):
        from . import settlement_tariff as tariff, settlement_ledger
        db=self.ledger.db
        # Prior-format paid orders have no settlement tariff. Keep their signed read path.
        if not db.execute('SELECT 1 FROM settlements WHERE order_id=?',(order['order_id'],)).fetchone():
            old=self.ledger.lookup(order)
            c.require(not (self.root/'tariff_activation.json').exists() and old['state']=='POSTED','tariff_expected_original')
            return
        signed=settlement_ledger.committed(db,order)
        value=tariff.verify_statement(signed,self.boot['initial_bank_keys'],order)
        old=self.ledger.lookup(order)
        self.old_receipt(old,order)
        c.require(old['state']=='POSTED' and value['paid_statement_sha256']==c.sha(statement),'tariff_original_outcome_join')
        envelope=dict(signed=signed,order=order)
        destination=self.root/'tariff_original_settlement.json'
        if self.shared_contract is not None:
            self.latest_settlement=envelope
            by_order=self.root/'settlements'/ (c.sha(order)+'.json')
            from . import network08_menu
            network08_menu._save(by_order,envelope)
            if destination.exists():
                destination=by_order
        if destination.exists():
            c.require(identity.read(destination)==c.canonical(envelope),'tariff_original_export_changed')
        else:
            identity.save(destination,envelope)
        if request is not None:
            identity.save(self.folder/'queries'/('settlement_'+c.sha(request)+'.json'),dict(
                world=order['run_id'],request_id=request['request_id'],op=request['op'],epoch=self.epoch,
                order_id=order['order_id'],signed_sha256=c.sha(signed),settlement=envelope))

    def read_owner_keys(self):
        if self.shared_contract is not None:
            return self.context.config['peers']['customer']['public_keys']
        return read_control(self.root)

    def _check_owner(self):
        c.require(self.read_owner_keys()==self.owner_keys
            and not (self.root/'wallet_revoked.json').exists(),'wallet_bank_owner_binding_changed')

    def _find_use(self,key):
        return self.ledger.db.execute('SELECT order_sha,order_id,state FROM wallet_uses WHERE use_key=?',(key,)).fetchone()

    def _claim(self,mandate,order):
        db=self.ledger.db
        key=w.use_key(mandate)
        db.execute('BEGIN IMMEDIATE')
        try:
            row=self._find_use(key)
            if row is None:
                limit=self.ledger.policy['max_orders'] if self.shared_contract is not None else 1
                c.require(db.execute('SELECT COUNT(*) FROM wallet_uses').fetchone()[0]<limit,'wallet_bank_world_cap')
                db.execute('INSERT INTO wallet_uses VALUES(?,?,?,?)',(key,c.sha(order),order['order_id'],'BOUND'))
            else:
                c.require(row[:2]==(c.sha(order),order['order_id']),'wallet_bank_use_conflict')
            db.commit()
            return row
        except BaseException:
            db.rollback()
            raise

    def _refuse_input(self,key,request):
        self.ledger.db.execute("UPDATE wallet_uses SET state='REFUSED' WHERE use_key=? AND state='BOUND'",(key,))
        self.counts['issuer_refusals']+=1
        return self.response(request,'REFUSED_AUTHORIZATION',reason='PAYMENT_NOT_AUTHORIZED')

    def acquire_input(self,request):
        c.require(self._active is not None and self._active['request']==request
                  and not self._active['consumed'],'wallet_scoped_input_required')
        self._active['consumed']=True
        return self._active['decision']

    def use_input(self,request,decision):
        active=self._active
        c.require(active is not None and active['request']==request and active['consumed']
                  and active['decision'] is decision and decision['accepted'] is True,
                  'wallet_scoped_input_changed')
        self._check_owner()
        header,mandate,verified=self.contract.verify_header(active['envelope'],self.context,self.owner_keys)
        challenge=self.contract.verify_challenge(active['challenge'],self.context,header,mandate,verified)
        key=w.use_key(mandate)
        c.require(self._find_use(key)==(c.sha(request['order']),request['order']['order_id'],'BOUND'),
                  'wallet_bank_use_not_bound')
        return challenge['valid_until']

    def finalize_use(self,request,state):
        active=self._active
        c.require(self.ledger.db.in_transaction and active is not None and active['request']==request
                  and state in ('POSTED','REFUSED'),'wallet_settlement_binding')
        count=self.ledger.db.execute("UPDATE wallet_uses SET state=? WHERE use_key=? AND state='BOUND'",
                                     (state,active['key'])).rowcount
        c.require(count==1,'wallet_terminal_use_missing')

    def receive(self,frame):
        contract=self.contract
        message=frame.receive(contract.WIRE,('POST','RECONCILE'))
        envelope=message['value']
        if message['kind']=='RECONCILE':
            request=self.authenticate(envelope)
            c.require(request['op']=='RECONCILE','wallet_read_only_request')
            self.counts['reconciliation_reads']+=1
            response,cut=self.handle(envelope)
            c.require(not cut,'wallet_read_cut_invalid')
            frame.send(contract.WIRE,'RESPONSE',response)
            return
        self._check_owner()
        binding=getattr(self,'stock_binding',None)
        if binding:
            c.shape(envelope,('use','stock'))
            stock_receipt=envelope['stock'];envelope=envelope['use']
        header,mandate,request=contract.verify_header(envelope,self.context,self.owner_keys)
        order=request['order']
        if binding:
            from .kitchen_stock_checkout import bank_preflight
            bank_preflight(stock_receipt,self.context.config,binding,order,request['evidence'])
        grant=self.current('GAME_BANK_DEBIT')
        self.counts['post_headers']+=1
        end=min(self.source(request),grant['valid_until'],request['deadline'],mandate['valid_until'])
        existing=self.ledger.lookup(order)
        row=self._claim(mandate,order)
        if existing is not None or row is not None:
            if existing is not None and existing['state'] in ('POSTED','REFUSED'):
                c.require(row is not None and row[2]==existing['state'],'wallet_existing_outcome_use_join')
                response,cut=self.handle(header['game_request'])
                c.require(not cut,'wallet_duplicate_cut_invalid')
            elif row is not None and row[2]=='REFUSED':
                response=self.response(request,'REFUSED_AUTHORIZATION',reason='PAYMENT_NOT_AUTHORIZED',duplicate=True)
            else:
                response=self.response(request,'UNKNOWN_NO_RETRY',reason='WALLET_USE_ALREADY_BOUND')
            frame.send(contract.WIRE,'RESPONSE',response)
            return
        now=int(time.time())
        c.require(now<end,'wallet_bank_request_expired')
        challenge=contract.challenge_value(header,mandate,request,secrets.token_hex(32),now,min(now+60,end))
        signed=c.sign(self.cap,self.keys,'WALLET_BANK_INPUT_REQUEST',challenge,contract.MANIFEST)
        frame.send(contract.WIRE,'CHALLENGE',signed)
        try:
            fields=PrivateInput(frame,challenge).receive()
        except ValueError:
            frame.send(contract.WIRE,'RESPONSE',self._refuse_input(w.use_key(mandate),request))
            return
        self.counts['private_inputs']+=1
        accepted=self.instrument.validate(fields)
        del fields
        if not accepted:
            frame.send(contract.WIRE,'RESPONSE',self._refuse_input(w.use_key(mandate),request))
            return
        decision=dict(accepted=True,ref='wallet-bank-input:'+secrets.token_hex(32))
        self._active=dict(request=request,decision=decision,envelope=envelope,challenge=signed,
                          key=w.use_key(mandate),consumed=False)
        try:
            response,cut=self.handle(header['game_request'])
            value=response['value']
            if value['state']=='POSTED':
                checkout_statement.verify(value['merchant_statement'],order,(self.boot['initial_bank_keys'],))
                public=dict(version=contract.MODE,world=mandate['world'],order=order,customer_use=envelope,
                            bank_challenge=signed,statement=value['merchant_statement'],
                            private_validation='ACCEPTED',input_decision_ref=decision['ref'],
                            terminal_use='POSTED',response_withheld=cut)
                receipt_path=self.root/'wallet_bank_receipt.json'
                if self.shared_contract is not None and receipt_path.exists():
                    receipt_path=self.root/('wallet_bank_receipt_'+c.sha(order)+'.json')
                identity.save(receipt_path,
                              c.sign(self.cap,self.keys,'WALLET_BANK_TERMINAL',public,contract.MANIFEST))
            if p.is_quote_cart(order) and value['state'] in ('POSTED','REFUSED'):
                from . import game_trace
                game_trace.mark(self.root,'bank',order['run_id'],'bank.'+value['state'].lower(),
                    order['order_id'],receipt=value['merchant_statement']['value']['receipt_id'])
            if cut and self.shared_contract is not None:
                from . import purchase_trace as trace
                trace.optional(trace.server_result,frame,response)
            if not cut:
                frame.send(contract.WIRE,'RESPONSE',response)
        finally:
            self._active=None
