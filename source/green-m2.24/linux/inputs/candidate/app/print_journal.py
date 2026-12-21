"""Local training only. Atomic receiver receipts over separately owned Green stores."""
import json
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from . import print_action, public_documents as p

require, raw, digest = p.require, p.raw, p.digest
DEBIT = 'print_debit'
ORDER = 'production_and_slot'
PAY = 'delivery_debit'
BOOK = 'carrier_instruction'
TEST = 'funds_control'
TARGET = {DEBIT:'bank', ORDER:'printer', PAY:'bank', BOOK:'carrier', TEST:'bank'}
PRINT = 'one debit and one atomic production order plus slot'
DELIVERY = 'one delivery debit, optionally held then captured, and instruction after confirmed print order and slot'
READ = 'read original outcome only'
V = 'green.training.print.v01.'


def fresh():
    return uuid.uuid4().hex


def same(left, right):
    return raw(left) == raw(right)


class Identity:
    def __init__(self, home, role, cards, offset, action_pin):
        self.action_pin=action_pin
        require(set(cards)=={'buyer','bank','printer','carrier'} and
                len({c['signer'] for c in cards.values()})==4 and
                cards[role]==home.domains.card(), 'training_parties')
        for c in cards.values():
            p.endpoint(c)
        self.role, self.cards, self.offset = role, cards, offset
        self.store = home.folder/'domain-visitor'

    def now(self):
        return int(time.time()) + self.offset

    def sign(self, purpose, **data):
        wall=int(time.time())
        return p.sign(self.store,V+purpose,dict(issuer=self.cards[self.role]['signer'],
                      wall=wall,at=wall+self.offset,**data))

    def read(self, role, purpose, doc):
        v=p.verify(self.cards[role],V+purpose,doc)
        require(v['issuer']==self.cards[role]['signer'] and v['wall']<=int(time.time())
                and v['wall']<=v['at']<=self.now(),'issuer_or_time')
        return v


def reference(case, intent, estimate, kind):
    return digest(dict(case=case,intent=intent,estimate=estimate,kind=kind))


def references(case, intent, estimate):
    return {k:reference(case,intent,estimate,k) for k in (DEBIT,ORDER,'slot',PAY,BOOK)}


def valid(v, at):
    require(v['at']<=at<v['expires']<=v['scope']['until'],'line_expired')


def request(actor, decision, kind, terms=None, payment=None):
    v=actor.read('buyer','decision',decision)
    s=v['scope']
    return actor.sign('command',operation=s['refs'][kind],kind=kind,receiver=s[TARGET[kind]],
                      decision=decision,terms=terms,payment=payment)


def identity(wire):
    v=wire['value']
    grant=v['decision']['value']
    s=grant['scope']
    return dict(operation=v['operation'],kind=v['kind'],body_sha256=digest(wire),
                owner=v['issuer'],receiver=v['receiver'],beneficiary=s['carrier'] if v['kind'] in (PAY,BOOK) else s['printer'],
                case=s['case'],intent=s['intent'],estimate=s['estimate'],currency=s['currency'],
                amount=s['amount'],grant=digest(v['decision']),offer=s['offer'])


def check_receipt(actor, wire, doc):
    r=actor.read(TARGET[wire['value']['kind']],'receipt',doc)
    expected=identity(wire)
    require(r['binding']['operation']==expected['operation'],'other_original_operation')
    require(same(r['binding'],expected),'wrong_receipt_binding')
    grant=wire['value']['decision']['value']
    s=grant['scope']
    valid(grant,r['at'])
    require(wire['value']['at']<=r['at'],'receipt_before_command')
    effect=r['effect']
    if expected['kind']==ORDER:
        require(effect['state']=='PRODUCTION_CONFIRMED' and effect['order']==s['refs'][ORDER]
                and effect['slot']==s['refs']['slot'] and effect['payment']==digest(wire['value']['payment']['receipt'])
                and same(effect['production'],s['production']) and effect['route_independent'] is True
                and effect['delivery_committed'] is False,'order_not_bound')
    else:
        require(effect['state']=='POSTED' and effect['debit']==s['amount']
                and effect['before']-s['amount']==effect['posted']>=0,'bank_amount')
        if 'schema' not in effect:
            require(set(effect)=={'state','debit','before','posted','holds'} and effect['holds']==0,
                    'legacy_print_receipt')
        else:
            from . import funds
            require(effect['schema']==funds.SCHEMA and effect['scope']=='whole_account'
                    and all(type(effect[k]) is int for k in ('debit','posted','before','holds','available'))
                    and effect['holds']>=0 and effect['available']==effect['posted']-effect['holds']>=0,
                    'receipt_account')
    return r


class Receiver:
    """Only this owner opens the database. There is no forwarding queue."""
    def __init__(self,home,actor,trial=False):
        self.home,self.actor,self.trial=home,actor,trial
        self.role=actor.role
        require(self.role in ('bank','printer','carrier') and (not trial or self.role=='bank'),'receiver')
        self.path=home.folder/'funds-test.sqlite' if trial else home.path
        require(not self.path.is_symlink(),'store')
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS print_state(id INTEGER PRIMARY KEY CHECK(id=1),
              config BLOB NOT NULL, available INTEGER NOT NULL CHECK(available>=0));
            CREATE TABLE IF NOT EXISTS print_originals(
              id TEXT PRIMARY KEY, buyer TEXT NOT NULL, subject TEXT NOT NULL, kind TEXT NOT NULL,
              body BLOB NOT NULL, receipt BLOB NOT NULL, proof BLOB NOT NULL, UNIQUE(buyer,subject,kind));
            CREATE TABLE IF NOT EXISTS print_debits(
              id TEXT PRIMARY KEY REFERENCES print_originals(id), amount INTEGER NOT NULL CHECK(amount>0));
            CREATE TABLE IF NOT EXISTS print_orders(
              id TEXT PRIMARY KEY REFERENCES print_originals(id), quantity INTEGER NOT NULL CHECK(quantity>0));
            CREATE TABLE IF NOT EXISTS print_slots(
              slot TEXT PRIMARY KEY, job TEXT UNIQUE NOT NULL REFERENCES print_orders(id),
              ready INTEGER UNIQUE NOT NULL);
            """)

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA synchronous=FULL')
            yield db

    def initialize(self, initial, until, offer=None):
        require(type(initial) is int and initial>=0,'initial_amount')
        if self.role=='printer':
            terms=p.verify(self.actor.cards['printer'],'estimate.terms',offer)
            require(terms['role']=='printer' and terms['record']['available']==initial,'initial_stock')
        with self.db() as db:
            policy=self.actor.sign('receiver_policy',account=fresh(),trial=self.trial,owner=self.role,
                     buyer=self.actor.cards['buyer']['signer'],opening=initial,until=until,
                     offer=digest(offer),action_pin=self.actor.action_pin,allowed=([TEST] if self.trial else
                     [DEBIT] if self.role=='bank' else [ORDER] if self.role=='printer' else []),real_actions=0)
            cfg=dict(cards=digest(self.actor.cards),owner=self.role,trial=self.trial,opening=initial,terms=offer,policy=policy)
            db.execute('INSERT INTO print_state VALUES(1,?,?)',(raw(cfg),initial))

    def renew_idle(self,prior):
        # A fresh owner policy may replace an unused policy. Never reopen a spent business key.
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            cfg,left=self.state(db)
            old=self.actor.read(self.role,'receiver_policy',cfg['policy'])
            require(digest(cfg)==prior and left==cfg['opening'] and not
                    db.execute('SELECT 1 FROM print_originals').fetchone() and
                    old['trial']==self.trial and old['owner']==self.role and old['opening']==left and
                    old['buyer']==self.actor.cards['buyer']['signer'] and old['real_actions']==0
                    and old['offer']==digest(cfg['terms']) and old['until']>self.actor.now(),'not_idle')
            policy=self.actor.sign('receiver_policy',account=old['account'],trial=self.trial,owner=self.role,
                     buyer=old['buyer'],opening=left,until=old['until'],offer=old['offer'],
                     action_pin=self.actor.action_pin,allowed=old['allowed'],real_actions=0,prior=digest(cfg['policy']))
            updated=dict(cfg,policy=policy,prior_policy=cfg['policy'])
            require(db.execute('UPDATE print_state SET config=? WHERE id=1 AND config=?',
                    (raw(updated),raw(cfg))).rowcount==1,'concurrent_policy')

    def state(self,db):
        row=db.execute('SELECT config,available FROM print_state WHERE id=1').fetchone()
        require(row,'missing_receiver_state')
        cfg=json.loads(row[0])
        require(cfg['cards']==digest(self.actor.cards) and cfg['owner']==self.role and
                cfg['trial']==self.trial,'different_book')
        return cfg,row[1]

    def snapshot(self):
        with self.db() as db:
            db.execute('BEGIN')
            cfg,left=self.state(db)
            debits=db.execute('SELECT * FROM print_debits ORDER BY id').fetchall()
            orders=db.execute('SELECT * FROM print_orders ORDER BY id').fetchall()
            slots=db.execute('SELECT * FROM print_slots ORDER BY slot').fetchall()
            docs=[dict(body=json.loads(x),receipt=json.loads(y),proof=json.loads(z)) for x,y,z in
                  db.execute('SELECT body,receipt,proof FROM print_originals ORDER BY id')]
            for item in docs:
                require(item['receipt']['value']['native']==digest(item['proof']),'lost_native_witness')
            extra=self.freight_snapshot(db) if hasattr(self,'freight_snapshot') else {}
            require(cfg['opening']==left+sum(v for _,v in debits+orders)+extra.get('debited',0)+extra.get('booked',0) and len(orders)==len(slots)
                    and len(docs)==len(orders)+len(debits),'effect_reconciliation')
            return dict(config=cfg,remaining=left,debits=debits,orders=orders,slots=slots,
                        originals=docs,holds=extra.get("held",0),bookings=extra.get("booked",0),freight=extra)

    def validate(self, db, wire):
        a=self.actor
        v=a.read('buyer','command',wire)
        grant=a.read('buyer','decision',v['decision'])
        s=grant['scope']
        kind=v['kind']
        require(kind in ((TEST,) if self.trial else (DEBIT,ORDER)) and TARGET[kind]==self.role,
                'operation_not_enabled')
        require(v['receiver']==a.cards[self.role]['signer']==s[self.role] and
                s['buyer']==v['issuer']==grant['issuer'] and s['printer']==a.cards['printer']['signer']
                and s['bank']==a.cards['bank']['signer'],'recipient')
        require(v['operation']==s['refs'][kind]==reference(s['case'],s['intent'],s['estimate'],kind),
                'operation_not_authorized')
        require(grant['at']<=v['at'] and s['currency']=='EUR' and type(s['amount']) is int and
                s['amount']>0 and grant['actor']=='simulated_owner' and grant['approved'] is True,'authority')
        if self.trial:
            require(s['permission']==TEST and v['terms'] is None and v['payment'] is None,'trial_only')
            return v,grant,s
        require(s['permission']==PRINT and s['refs']==references(s['case'],s['intent'],s['estimate'])
                and s['beneficiary']==s['printer'] and s['amount']==s['print_minor']
                and s['dependency']=={ORDER:s['refs'][DEBIT]},'print_only')
        offer=p.verify(a.cards['printer'],'estimate.terms',v['terms'])
        product=s['production']
        rec=offer['record']
        require(offer['training'] is True and offer['role']=='printer' and offer['all_in'] is True and
            offer['issuer']==s['printer'] and offer['case']==s['case'] and offer['destination']==s['address']
            and offer['currency']==s['currency'] and offer['version']==s['version']
            and digest(v['terms'])==s['offer'] and offer['issued']<=grant['at']<s['until']<=offer['until']
            and offer['total_minor']==s['amount']==product['copies']*rec['per_copy_minor']
            and product['copies']==offer['layout_check']['quantity'] and product['gsm']==rec['paper_gsm']
            and product['layout']==offer['layout_check']['layout'] and same(product['paper'],rec['paper'])
            and product['ready']==rec['ready'] and product['handoff']==rec['handoff']
            and rec['handoff'][0]<=s['timing']['pickup']<rec['handoff'][1]
            and s['timing']['delivered']<=s['deadline'],'terms_or_price')
        if kind==DEBIT:
            require(v['payment'] is None,'unexpected_dependency')
        else:
            bank=v['payment']['request']
            paid=a.read('buyer','command',bank)
            require(paid['kind']==DEBIT and paid['operation']==s['refs'][DEBIT]
                    and paid['receiver']==s['bank'] and same(paid['decision'],v['decision'])
                    and same(paid['terms'],v['terms']),'other_payment')
            debit=check_receipt(a,bank,v['payment']['receipt'])
            require(debit['at']<=v['at'],'payment_not_prior')
        return v,grant,s

    def original(self,db,wire):
        op=wire['value']['operation']
        prior=db.execute('SELECT body,receipt FROM print_originals WHERE id=?',(op,)).fetchone()
        if prior:
            from .operation_record import replay
            return replay(prior,wire)

    def stop_finance(self,document):
        """Local bank owner only. This operation is never exposed on the peer transport."""
        from . import funds
        require(self.role=='bank' and not self.trial,'stop_owner')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            cfg,_=self.state(db)
            policy=self.actor.read('bank','receiver_policy',cfg['policy'])
            require(policy['owner']=='bank' and not policy['real_actions'] and not policy['trial']
                    and policy['action_pin']==self.actor.action_pin,'not_training')
            return funds.freeze(db,self.actor,document)

    def apply(self, wire, rendezvous=None):
        """Serialize consent, business-key uniqueness, receipt and mutation in one local commit."""
        with self.db() as db:
            if rendezvous is not None:
                require(self.trial,'test_account_only')
                rendezvous.wait()
            db.execute('BEGIN IMMEDIATE')
            cfg,before=self.state(db)
            op=wire['value']['operation']
            prior=self.original(db,wire)
            if prior:
                return prior
            v,grant,s=self.validate(db,wire)
            business=(v['issuer'],s['case'],v['kind'])
            require(not db.execute('SELECT 1 FROM print_originals WHERE buyer=? AND subject=? AND kind=?',
                                   business).fetchone(),'already_committed')
            if self.role=='bank':
                from . import funds
                funds.require_open(db,self.actor)
                opening=funds.owner(db,cfg['opening'],before)
                cost=s['amount']
                require(cost<=opening['available'],'insufficient_funds')
                effect=dict(state='POSTED',debit=cost,before=before,posted=before-cost,
                            schema=funds.SCHEMA,scope='whole_account',holds=opening['holds'],
                            available=opening['available']-cost)
            else:
                production=s['production']
                cost=production['copies']
                require(same(cfg['terms'],v['terms']) and type(cost) is int and 0<cost<=before and
                        not db.execute('SELECT 1 FROM print_slots WHERE ready=?',(production['ready'],)).fetchone(),
                        'print_capacity')
                effect=dict(state='PRODUCTION_CONFIRMED',order=op,slot=s['refs']['slot'],production=production,
                            payment=digest(v['payment']['receipt']),route_independent=True,delivery_committed=False)
            def authorize():
                require(db.in_transaction and self.actor.offset==0,'outside_commit')
                if self.role=='bank':
                    funds.require_open(db,self.actor)
                current,available=self.state(db)
                require(same(current,cfg) and available in (before,before-cost),'current_store')
                policy=self.actor.read(self.role,'receiver_policy',current['policy'])
                require(policy['buyer']==v['issuer'] and policy['owner']==self.role and
                     policy['trial']==self.trial and policy['action_pin']==self.actor.action_pin and
                     policy['opening']==current['opening'] and policy['offer']==digest(current['terms']) and
                     policy['real_actions']==0 and v['kind'] in policy['allowed'],'receiver_scope')
                self.validate(db,wire)
                now=self.actor.now()
                valid(grant,now)
                require(now<policy['until'],'receiver_policy_expired')
                return min(policy['until'],grant['expires'])

            proof=print_action.dispatch(self.role,db,wire,cfg['policy'],effect,before,authorize,self.actor.action_pin)
            if self.role=='bank':
                final=funds.owner(db,cfg['opening'],self.state(db)[1])
                require(final['posted']==effect['posted'] and final['holds']==effect['holds']
                        and final['available']==effect['available'] and final['print_debits'][op]==cost,
                        'post_conservation')
            receipt=self.actor.sign('receipt',id=fresh(),binding=identity(wire),effect=effect,native=digest(proof))
            check_receipt(self.actor,wire,receipt)
            require(db.execute('UPDATE print_originals SET receipt=?,proof=? WHERE id=? AND body=?',
                    (raw(receipt),raw(proof),op,raw(wire))).rowcount==1,'native_outcome_join')
            authorize()
        return receipt

    def lookup(self, query):
        a=self.actor
        q=a.read('buyer','lookup',query)
        require(q['scope']==READ and q['receiver']==a.cards[self.role]['signer'] and a.now()<q['until'],'read_grant')
        with self.db() as db:
            db.execute('BEGIN')
            cfg,left=self.state(db)
            row=db.execute('SELECT body,receipt FROM print_originals WHERE id=?',(q['operation'],)).fetchone()
            require(row and digest(json.loads(row[0]))==q['body_sha256'],'no_verified_original')
            wire=json.loads(row[0])
            require(identity(wire)['case']==q['case'] and wire['value']['issuer']==q['issuer'],'read_owner')
            return a.sign('status',query=digest(query),receipt=json.loads(row[1]),remaining=left,holds=0)
