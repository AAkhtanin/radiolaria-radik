"""Training Home. A receiver owns the only transaction that may accept or fence its operation."""
import json
import time
from . import print_journal as j, print_action, home_estimate as est
from .print_journal import (PAY, BOOK, DEBIT, ORDER, DELIVERY, READ, TARGET, digest,
                            p, same, raw, require, fresh, valid)


class Identity(j.Identity):
    """Monotone, explicitly advanced contract instants. Native Host time is always physical."""
    tick=0

    def advance(self,t):
        require(type(t) is int and t>=self.now(),'clock_reversal')
        self.tick=t

    def now(self):
        return max(int(time.time()),self.tick)

    def sign(self,purpose,**data):
        wall=int(time.time())
        return p.sign(self.store,j.V+purpose,dict(issuer=self.cards[self.role]['signer'],
                      wall=wall,at=max(wall,self.tick),**data))


def basis(job,book):
    entry=job['history'][-1]
    order=book['journal'][ORDER]
    return dict(terms=entry['work']['documents'][1],quote=entry['quote'],shipment=entry['work']['shipping'],
                production=order['receipt'],production_request=order['body'])


def binding(wire):
    v=wire['value']
    s=v['decision']['value']['scope']
    return dict(j.identity(wire),revision=s['revision'],address=s['address'],quote=s['quote'],
                shipment=s['shipping'],timing=s['timing'],scope=digest(s),objective=digest([s['buyer'],s['case']]))


def check(actor,wire,doc):
    v=wire['value']
    kind=v['kind']
    receipt=actor.read(TARGET[kind],'receipt',doc)
    require(receipt['binding']['operation']==v['operation'],'other_original_operation')
    require(same(receipt['binding'],binding(wire)) and receipt['at']>=v['at'],'delivery_binding')
    e=receipt['effect']
    state=e['state']
    s=v['decision']['value']['scope']
    if state=='CLOSED_UNUSED':
        require(e['amount_moved']==0 and receipt['phase']=='close','no_final_fence')
        choice=actor.read(TARGET[kind],'local_decision',receipt['permit'])
        require(choice['kind']=='close' and choice['wire']==digest(wire) and choice['confirm'] is True
                and choice['at']<=receipt['at']<choice['until'],'close_permission')
        if 'released' in e:
            require(kind==PAY and e['released']==s['amount'] and e['held_receipt']==choice['release_of']
                    and choice['actor']=='simulated_receiver_owner','hold_release')
    else:
        valid(v['decision']['value'],receipt['at'])
        if kind==PAY:
            require(state in ('HELD','POSTED') and e['amount']==s['amount'] and
                    e['balance']==e['before']-(s['amount'] if state=='POSTED' else 0)
                    and e['available']==e['balance']-e['held']>=0 and
                    type(e['held']) is int and e['held']>=(s['amount'] if state=='HELD' else 0)
                    and (e.get('hold_scope')=='whole_account' or
                         ('hold_scope' not in e and e['held']==(s['amount'] if state=='HELD' else 0))),
                    'monetary_effect')
        else:
            require(state=='BOOKED' and e['payment']==digest(v['payment']['receipt'])
                    and e['booking']==v['operation'] and e['dispatch'] is False,'booking_effect')
    return state


def signed_basis(a,wire):
    """Admission of a new action always needs a future handoff."""
    result = recorded_basis(a,wire)
    if 'predecessor' not in result[2]:
        require(est.now() < result[2]['timing']['pickup'], 'no_common_pickup')
    return result


def recorded_basis(a,wire):
    """Validate documents independently at both destinations, without accessing Home or another store."""
    v=a.read('buyer','command',wire)
    if 'predecessor' in v['decision']['value']['scope']:
        from . import route_change
        return route_change.signed_command(a,wire)
    decision=a.read('buyer','decision',v['decision'])
    s=decision['scope']
    k=v['kind']
    require(k in (PAY,BOOK) and v['receiver']==s[TARGET[k]] and
            all(s[name]==card['signer'] for name,card in a.cards.items()),'wrong_delivery_owner')
    refs=j.references(s['case'],s['intent'],s['estimate'])
    require(v['operation']==refs[k] and s['refs']==refs,'operation_not_authorized')
    require(decision['approved'] is True and decision['actor']=='simulated_owner' and
            s['permission']==DELIVERY and s['beneficiary']==a.cards['carrier']['signer'] and
            s['dependency']=={PAY:refs[ORDER],BOOK:refs[PAY]} and
            s['currency']=='EUR' and type(s['amount']) is int and s['amount']==s['delivery_minor']>0,
            'wrong_delivery_decision')
    valid(decision,v['at'])
    b=v['terms']
    raw_order=b['production_request']
    order=a.read('buyer','command',raw_order)
    prior=a.read('buyer','decision',order['decision'])
    print_scope=prior['scope']
    common={key:value for key,value in s.items() if key not in ('amount','permission','beneficiary','dependency')}
    require(order['kind']==ORDER and order['operation']==refs[ORDER] and order['receiver']==s['printer']
            and same(print_scope,dict(common,amount=s['print_minor'],permission=j.PRINT,
                     beneficiary=s['printer'],dependency={ORDER:refs[DEBIT]})),'wrong_print_scope')
    made=j.check_receipt(a,raw_order,b['production'])
    require(made['at']<=v['at'] and made['effect']['route_independent'] is True,'print_not_confirmed')
    def verified(role,kind,doc,sha):
        value=p.verify(a.cards[role],'estimate.'+kind,doc)
        require(digest(doc)==sha and value['issuer']==s[role] and value['case']==s['case'] and
                value['issued']<=decision['at']<s['until']<=value['until'] and
                value['currency']==s['currency'],'signed_carriage_basis')
        return value
    schedule=verified('carrier','terms',b['terms'],s['carrier_terms'])
    quote=verified('carrier','quote',b['quote'],s['quote'])
    shipment=verified('buyer','shipping',b['shipment'],s['shipping'])
    require(schedule['role']=='carrier' and schedule['training'] is True and schedule['all_in'] is True
            and schedule['destination']==shipment['destination']==s['address']
            and quote['all_in'] is True and quote['total_minor']==s['amount']
            and quote['terms']==shipment['terms']==s['carrier_terms'] and quote['request']==s['shipping']
            and quote['use']==shipment['use']==s['use'] and same(shipment['manifest'],quote['manifest'])
            and shipment['deadline']==s['deadline'] and shipment['handoff']==s['production']['handoff']
            and same(quote['timing'],s['timing']) and type(v['at']) is int and v['at'] < s['timing']['pickup']
            and same(s['timing'],est.intersection(shipment['handoff'],
                shipment['receiving'],schedule['record'],shipment['deadline'])),'wrong_shipping_terms')
    if k==BOOK:
        pay=v['payment']
        command=a.read('buyer','command',pay['request'])
        require(command['operation']==refs[PAY] and command['kind']==PAY and command['receiver']==s['bank']
                and command['payment'] is None and same(command['decision'],v['decision'])
                and same(command['terms'],b),'other_freight_payment')
        require(check(a,pay['request'],pay['receipt'])=='POSTED' and
                pay['receipt']['value']['at']<=v['at'],'payment_not_posted')
    else:
        require(v['payment'] is None,'unexpected_payment')
    return v,decision,s


class Receiver(j.Receiver):
    def __init__(self,home,actor,trial=False):
        super().__init__(home,actor,trial)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS freight_policy(id INTEGER PRIMARY KEY CHECK(id=1), decision BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS freight_objectives(
              buyer TEXT NOT NULL,subject TEXT NOT NULL,operation TEXT UNIQUE NOT NULL,
              state TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),held INTEGER NOT NULL CHECK(held>=0),
              PRIMARY KEY(buyer,subject,operation));
            CREATE UNIQUE INDEX IF NOT EXISTS one_effect_per_case ON freight_objectives(buyer,subject)
                WHERE state!='CLOSED_UNUSED';
            CREATE TABLE IF NOT EXISTS route_quotes(
              case_id TEXT, terms TEXT UNIQUE NOT NULL, response BLOB NOT NULL, PRIMARY KEY(case_id,terms));
            CREATE TABLE IF NOT EXISTS freight_events(
              operation TEXT NOT NULL REFERENCES freight_objectives(operation),phase TEXT NOT NULL,
              wire BLOB NOT NULL,permission BLOB NOT NULL,receipt BLOB NOT NULL,proof BLOB NOT NULL,
              PRIMARY KEY(operation,phase));
            """)

    def activate(self,quote=None,hold_first=False):
        require(self.role in ('bank','carrier') and not self.trial,'freight_owner')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            cfg,_=self.state(db)
            base=self.actor.read(self.role,'receiver_policy',cfg['policy'])
            if self.role=='carrier':
                require(quote and quote['value']['terms']==digest(cfg['terms'])
                        and p.verify(self.actor.cards['carrier'],'estimate.quote',quote)['all_in'] is True,
                        'no_live_carrier_offer')
            doc=self.actor.sign('freight_policy',owner=self.role,account=base['account'],buyer=base['buyer'],
                receiver_pin=self.actor.action_pin,exclusive_until=base['until'],real_actions=0,
                quote=digest(quote) if quote else None,hold_first=hold_first,
                successor='verified_predecessor_and_current_offer',
                allowed=['hold','capture','close','release'] if hold_first else
                    ['debit','close'] if self.role=='bank' else ['book','close'])
            db.execute('INSERT INTO freight_policy VALUES(1,?)',(raw(doc),))

    def freight_snapshot(self,db):
        policy=db.execute('SELECT decision FROM freight_policy').fetchone()
        objectives=db.execute('SELECT * FROM freight_objectives ORDER BY operation').fetchall()
        events=[dict(operation=op,phase=k,wire=json.loads(v),decision=json.loads(d),receipt=json.loads(r),
                     proof=json.loads(n)) for op,k,v,d,r,n in db.execute('SELECT * FROM freight_events ORDER BY rowid')]
        require(all(digest(x['proof'])==x['receipt']['value']['native'] for x in events),'native_link')
        quotes=[json.loads(row[0]) for row in db.execute('SELECT response FROM route_quotes ORDER BY rowid')]
        return dict(policy=json.loads(policy[0]) if policy else None,objectives=objectives,events=events,quotes=quotes,
            held=sum(o[5] for o in objectives),debited=sum(o[4] for o in objectives if o[3]=='POSTED'),
            booked=sum(o[3]=='BOOKED' for o in objectives))

    def account(self,db):
        cfg,posted=self.state(db)
        facts=self.freight_snapshot(db)
        print_rows=dict(db.execute('SELECT id,amount FROM print_debits'))
        movements={o[2]:dict(amount=o[4],state=o[3]) for o in facts['objectives']}
        require(cfg['opening']==posted+sum(print_rows.values())+facts['debited'] and posted>=facts['held'],
                'bank_conservation')
        return dict(opening=cfg['opening'],posted=posted,holds=facts['held'],available=posted-facts['held'],
                    print_debits=print_rows,freight=movements)

    def choose(self,kind,wire,confirm):
        require(kind in ('capture','close','release') and confirm is True,'local_owner_required')
        with self.db() as db:
            cfg,_=self.state(db)
            extra={}
            if kind=='release':
                require(self.role=='bank' and wire['value']['kind']==PAY,'bank_release_only')
                row=db.execute("""SELECT wire,receipt FROM freight_events JOIN freight_objectives USING(operation)
                    WHERE operation=? AND phase='hold' AND state='HELD'""",(wire['value']['operation'],)).fetchone()
                require(row and row[0]==raw(wire),'missing_hold')
                extra['release_of']=digest(json.loads(row[1]))
                kind='close'
            return self.actor.sign('local_decision',kind=kind,confirm=True,wire=digest(wire),**extra,
                    actor='simulated_receiver_owner',until=cfg['policy']['value']['until'])

    def apply(self,wire,rendezvous=None,local=None):
        if wire['value']['kind'] not in (PAY,BOOK):
            require(local is None,'not_delivery')
            return super().apply(wire,rendezvous)
        a=self.actor
        require(not self.trial,'wrong_account')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            cfg,posted=self.state(db)
            v,grant,s=signed_basis(a,wire)
            op,amount=v['operation'],s['amount']
            require(self.role==TARGET[v['kind']],'not_recipient')
            row=db.execute('SELECT decision FROM freight_policy').fetchone()
            require(row,'owner_unavailable')
            policy=json.loads(row[0])
            rule=a.read(self.role,'freight_policy',policy)
            require(rule['account']==cfg['policy']['value']['account'] and rule['owner']==self.role
                    and rule['buyer']==v['issuer'] and rule['receiver_pin']==a.action_pin
                    and rule['real_actions']==0,'wrong_account')
            successor='predecessor' in s
            if successor:
                from . import route_change
                require(local is None and not rule['hold_first'],'route_policy')
                require(rule['successor']=='verified_predecessor_and_current_offer' and not self.trial,
                        'successor_policy')
            if self.role=='carrier' and not successor:
                require(rule['quote']==s['quote'] and same(v['terms']['terms'],cfg['terms']),'other_tariff')
            if self.role=='bank':
                original=v['terms']['production_request']['value']['payment']
                paid=self.original(db,original['request'])
                require(paid and same(paid,original['receipt']) and
                        paid['value']['binding']['operation']==s['refs'][DEBIT],'missing_print_payment')
            permit=v['decision']
            phase='book' if self.role=='carrier' else 'hold' if rule['hold_first'] else 'debit'
            if local is not None:
                choice=a.read(self.role,'local_decision',local)
                phase=choice['kind']
                require(phase in ('capture','close') and choice['wire']==digest(wire)
                        and choice['actor']=='simulated_receiver_owner' and choice['confirm'] is True,'local_owner_required')
                permit=local
            require(phase in rule['allowed'],'policy_scope')
            prior=db.execute('SELECT operation,state FROM freight_objectives WHERE buyer=? AND subject=? AND operation=?',
                             (v['issuer'],s['case'],op)).fetchone()
            if prior:
                require(prior[0]==op,'objective_conflict')
                stored,receipt=db.execute('SELECT wire,receipt FROM freight_events WHERE operation=? ORDER BY rowid DESC LIMIT 1',
                                          (op,)).fetchone()
                require(stored==raw(wire),'original_body_conflict')
                if prior[1]=='CLOSED_UNUSED':
                    require(phase=='close','closed_original')
                    return json.loads(receipt)
                if phase=='close':
                    require(self.role=='bank' and prior[1]=='HELD' and 'release' in rule['allowed']
                            and choice.get('release_of')==digest(json.loads(receipt)),'already_committed')
                if phase not in ('capture','close') or prior[1]=='POSTED':
                    return json.loads(receipt)
                require(prior[1]=='HELD','hold_missing')
            else:
                require(phase!='capture' and (not local or 'release_of' not in choice),'hold_missing')
                if successor:
                    route_change.allowed(self,db,v['terms']['prior'],v['terms']['quote'])
                else:
                    require(not db.execute('SELECT 1 FROM freight_objectives WHERE buyer=? AND subject=?',
                                          (v['issuer'],s['case'])).fetchone(),'objective_conflict')
            p.shape(v,'kind operation receiver decision terms payment issuer wall at')
            now=a.now()
            cap=rule['exclusive_until']
            if local:
                cap=min(cap,choice['until'])
            if phase!='close':
                valid(grant,now)
                cap=min(cap,grant['expires'],s['until'],s['timing']['pickup'])
            require(now<cap,'policy_expired')
            if phase=='close':
                effect=dict(state='CLOSED_UNUSED',amount_moved=0)
                if prior:
                    effect.update(released=amount,held_receipt=choice['release_of'])
            elif phase=='book':
                require(posted>0,'no_capacity')
                effect=dict(state='BOOKED',booking=op,payment=digest(v['payment']['receipt']),dispatch=False)
            else:
                balance=self.account(db)
                if successor:
                    require(same(balance,v['terms']['balance']['value']['account']),'changed_account')
                reserve=amount if phase=='hold' else 0
                require(phase=='capture' or balance['available']>=amount,'insufficient_funds')
                charge=0 if reserve else amount
                new_held=balance['holds']+reserve-(amount if phase=='capture' else 0)
                effect=dict(state='HELD' if reserve else 'POSTED',before=posted,amount=amount,
                    balance=posted-charge,held=new_held,available=posted-charge-new_held,hold_scope='whole_account')
            def authorize():
                require(db.in_transaction and now<=a.now()<cap,'commit_expired')
                if self.role=='bank' and phase!='close':
                    from . import funds
                    funds.require_open(db,a)
                require(same(self.state(db)[0],cfg),'changed_receiver')
                require(db.execute('SELECT decision FROM freight_policy').fetchone()[0]==raw(policy),'changed_policy')
                if phase!='close':
                    valid(grant,a.now())
                    if successor:
                        route_change.allowed(self,db,v['terms']['prior'],v['terms']['quote'],wire)
                return cap
            authorize()
            proof=print_action.dispatch(self.role,db,wire,policy,effect,posted,authorize,a.action_pin,(phase,permit))
            receipt=a.sign('receipt',id=fresh(),binding=binding(wire),effect=effect,
                           native=digest(proof),phase=phase,permit=permit)
            check(a,wire,receipt)
            require(db.execute('UPDATE freight_events SET receipt=?, proof=? WHERE operation=? AND phase=?',
                    (raw(receipt),raw(proof),op,phase)).rowcount==1,'freight_witness')
            if self.role=='bank':
                self.account(db)
            authorize()
        return receipt

    def lookup(self,query):
        a=self.actor
        q=a.read('buyer','lookup',query)
        k=q['kind']
        require(q['scope']==READ and q['receiver']==a.cards[self.role]['signer'] and
                TARGET[k]==self.role and a.now()<q['until'],'read_grant')
        with self.db() as db:
            db.execute('BEGIN')
            self.state(db)
            if k in (PAY,BOOK):
                row=db.execute('SELECT wire,receipt FROM freight_events WHERE operation=? ORDER BY rowid DESC LIMIT 1',
                               (q['operation'],)).fetchone()
            else:
                row=db.execute('SELECT body,receipt FROM print_originals WHERE id=?',(q['operation'],)).fetchone()
            receipt=None
            result='NOT_FOUND'
            if row:
                wire=json.loads(row[0])
                require(digest(wire)==q['body_sha256'] and j.identity(wire)['case']==q['case']
                        and wire['value']['issuer']==q['issuer'] and wire['value']['kind']==k,'different_original')
                receipt=json.loads(row[1])
                result=receipt['value']['effect']['state'] if k in (PAY,BOOK) else 'CONFIRMED'
            return a.sign('status',query=digest(query),kind=k,operation=q['operation'],
                body_sha256=q['body_sha256'],state=result,receipt=receipt,
                account=self.account(db) if self.role=='bank' else None)
