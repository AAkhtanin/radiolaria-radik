"""One controlled procurement per enrolled Home. No authority restored from history."""
import json
from . import home_choices, home_pickup_wire as pickup, mill_contract as c
from . import operation_record as ops, public_documents as p
from .public_documents import digest, require, raw
from .print_journal import fresh, same, reference, READ


def entry(db,kind):
    row=db.execute('SELECT body FROM mill_home WHERE id=?',(kind,)).fetchone()
    require(row,'mill_not_enrolled')
    return json.loads(row[0])


def show(b):
    journal=b['journal']
    def state(k):
        return journal.get(k,{}).get('state')
    charge=journal.get('pay',{}).get('amount',0)
    posted=charge if state('pay')=='POSTED' else 0
    risk=charge if state('pay')=='UNKNOWN' else 0
    credit=charge if state('credit')=='REVERSED' else 0
    balance=b['opening']-posted+credit
    settled=bool(b.get('closed') and credit)
    return dict(need=b['need'],state=b['state'],opening=b['opening'],currency='GAME_EUR',
                debit=posted,credit=credit,posted_known=balance,holds=0,additional_risk=risk,
                safe=balance-risk,stock=sum(x['statement']['value']['material']['delta'] for x in b['inspections']),
                order=state('supply'),refund=state('refund'),replacement=state('replace'),
                seller_closure=b.get('closed'),financially_settled=settled,
                new_purchase_allowed=False,may_review_alternative=settled or (bool(b['abandoned']) and not journal),
                options=c.OPTIONS if b['state']=='REFUSED_REMEDY_REQUIRED' else [],
                pending=b['queue'],sent=b['sends'],reads=len(b['reads']),
                originals={k:dict(operation=r['operation'],body=r['sha256'],status=r['state'],
                    receipt=digest(r['receipt']) if 'receipt' in r else None) for k,r in journal.items()})


class Procurement:
    def __init__(self,d):
        self.d=d
        self.live=None

    def managed(self):
        with self.d.db() as db:
            return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='mill_home'").fetchone())

    def sign(self,purpose,**fields):
        if self.d.active:
            service,=self.d.active.values()
            card=service['server'].card
            store=service['server'].store
        else:
            card=self.d.card()
            store=self.d.home.folder/'domain-visitor'
        return p.sign(store,c.P+purpose,dict(issuer=card['signer'],at=c.now(),**fields))

    def plan(self,v):
        report=home_choices.reopen(self.d.discovery,v['comparison'])
        rule=self.d.discovery.get(report['rule'],'KITCHEN')['policy']
        require(report['status']=='LOWEST_COST' and len(report['candidates'])==2
                and all(not row['reasons'] for row in report['candidates']),'comparison_required')
        policy=dict(profile='green.read_policy.v01',**rule['supplier'],
          **{k:rule[k] for k in ('product','unit','quantity','currency','delivery','ceiling_minor')})
        mills={}
        old={}
        for key in v['reads']:
            q=self.d.pickup.quote(key)
            _,doc,seller,buyer=pickup.quote(q)
            sid=seller['signer']
            row=next(i for i in report['candidates'] if i['seller']==sid)
            h=self.d.discovery.history(row['read'])
            original=h['read']['proof']['reply']['value']['result']['document']
            c.match(p.verify(seller,c.terms.ALL_IN_PURPOSE,original),doc)
            require(q['rule']==policy and buyer==self.d.card() and digest(original)==row['document']
                    and c.now()<min(row['supplier']['until'],row['until']),'reconsider_supplier')
            old[sid]=row['document']
            mills[sid]=seller
        pickup.receiver(v['receiver'])
        p.endpoint(v['bank'])
        require(len(mills)==2 and len(set(mills)|{v['bank']['signer'],self.d.card()['signer'],
                v['receiver']['card']['signer']})==5,'independent_owners')
        cfg=dict(need=fresh(),buyer=self.d.card(),mills=mills,receiver=v['receiver'],bank=v['bank'],
          policy=policy,public=old,comparison=digest(report),report=report['id'],first=report['lowest'][0],
          rule=report['rule'],until=min(self.d.lease(),pickup.receiver(v['receiver'])['until'],
          *(min(i['until'],i['supplier']['until']) for i in report['candidates'])))
        return self.sign('plan',config=cfg)

    def enroll(self,db,v):
        require(v['confirm'] is True and not self.managed(),'local_enrollment')
        plan=v['plan']
        cfg=plan['value']['config']
        c.read(cfg['buyer'],'plan',plan)
        role=v['role']
        require(c.now()<cfg['until']<=self.d.lease() and v['buyer']==cfg['buyer']['signer']
                and role in ('bank','mill','buyer'),'local_policy')
        opening=v['opening']
        require(type(opening) is int and 0<=opening<=1000000,'opening')
        if role=='mill':
            service,=self.d.active.values()
            card=service['server'].card
            require(cfg['mills'][card['signer']]==card and opening==service['document']['value']['available'],
                    'mill_owner')
        else:
            require(self.d.card()==cfg[role],'local_role')
        pin=json.loads(self.d.build.manifest_bytes)['pins']['app/mill_action.py']
        policy=self.sign('policy',role=role,local=self.d.owner(),plan=digest(plan),opening=opening,
                         until=cfg['until'],callback=pin,training_only=True)
        db.execute('CREATE TABLE mill_home(id TEXT PRIMARY KEY,body BLOB NOT NULL)')
        db.execute('CREATE TABLE mill_account(balance INTEGER NOT NULL CHECK(balance>=0))')
        db.execute('INSERT INTO mill_account VALUES(?)',(opening,))
        db.execute("""CREATE TABLE mill_events(operation TEXT PRIMARY KEY,need TEXT,family TEXT,
            wire BLOB,effect BLOB,receipt BLOB,native BLOB,UNIQUE(need,family))""")
        db.execute('INSERT INTO mill_home VALUES(?,?)',('policy',raw(dict(plan=plan,policy=policy))))
        if role=='buyer':
            bank=c.read(cfg['bank'],'policy',v['account'])
            require(bank['role']=='bank' and bank['opening']==opening and bank['plan']==digest(plan)
                    and self.live==digest(plan),'bank_account')
            book=dict(need=cfg['need'],account=v['account'],opening=opening,state='SELECTED',
                      queue=[],journal={},reads=[],sends=[],inspections=[],abandoned=[],history=[])
            db.execute('INSERT INTO mill_home VALUES(?,?)',('book',raw(book)))
            self.live=None
        return policy

    def view(self):
        if not self.managed():
            return None
        with self.d.db() as db:
            db.execute('BEGIN')
            meta=entry(db,'policy')
            role=meta['policy']['value']['role']
            if role=='buyer':
                return dict(role=role,current=show(entry(db,'book')),active_approval=bool(self.live))
            return dict(role=role,balance=db.execute('SELECT balance FROM mill_account').fetchone()[0],
                events=[json.loads(r[0]) for r in db.execute('SELECT effect FROM mill_events ORDER BY rowid')])

    def source(self,db,cfg,proposal):
        doc=c.eligibility(cfg,proposal)
        q=proposal['quote']
        service,=self.d.active.values()
        self.d.current(db,service)
        t=q['response']['reply']['value']['result']
        row=db.execute('SELECT body FROM domain_offers WHERE case_id=?',(t['offer']['value']['case'],)).fetchone()
        require(row and same(json.loads(row[0]),dict(**q['data'],listing=q['listing'],offer=t['offer'],native=None))
                and service['credential']==t['credential'] and service['document']==t['document']
                and service['listing']==q['listing'],'current_supplier')
        return doc

    def guard(self,db,cfg,kind):
        rows=dict(db.execute('SELECT family,effect FROM mill_events WHERE need=?',(cfg['need'],)))
        if kind=='pay' and 'pay' in rows:
            ops.settled(json.loads(rows['pay'])['state'],'CLOSED_UNUSED')
        if kind in c.OPTIONS:
            require('remedy' not in rows,'exclusive_remedy')
        require(kind not in rows,'already_executed')
        return {k:json.loads(x) for k,x in rows.items()}

    def perform(self,db,cfg,policy,role,v):
        from . import mill_action
        wire=v['wire']
        w=c.read(cfg['buyer'],'operation',wire)
        kind=w['kind']
        require(role==c.TARGET[kind] and w['receiver']==policy['value']['issuer'],'mill_target')
        released=c.read(cfg['buyer'],'handoff',v['release'])
        require(released['body']==digest(wire) and released['operation']==w['operation']
                and w['at']<=released['at']<w['choice']['value']['until'],'unsent_operation')
        old=db.execute('SELECT wire,receipt FROM mill_events WHERE operation=?',(w['operation'],)).fetchone()
        if old:
            return ops.replay(old,wire)
        rows=self.guard(db,cfg,kind)
        e=c.effect(cfg,wire)
        policy_value=policy['value']
        if role=='mill':
            require(policy_value['issuer']==e['seller'],'wrong_mill')
            if kind in c.OPTIONS:
                require(rows.get('supply')==w['prior']['value']['effect'] and
                        db.execute("SELECT receipt FROM mill_events WHERE family='supply'").fetchone()==
                        (raw(w['prior']),),'not_our_supply')
        if kind=='credit':
            prior=rows.get('pay')
            require(prior and all(prior[k]==e[k] for k in ('debit','order','price','seller','offer','first_lot'))
                    and prior['amount']==e['amount'],'wrong_reversal')
        before=db.execute('SELECT balance FROM mill_account').fetchone()[0]
        require(before+e['delta']>=0,'insufficient_capacity')
        require(v['accept']==digest(wire),'explicit_local_action')
        permit=self.sign('allow',policy=digest(policy),wire=digest(wire),effect=digest(e),kind=kind)
        def authorize():
            require(db.in_transaction and policy_value['local']==self.d.owner() and entry(db,'policy')['policy']==policy
                    and c.now()<min(policy_value['until'],self.d.lease()) and same(c.effect(cfg,wire),e),
                    'receiver_current')
            if role=='mill':
                self.source(db,cfg,w['proposal'])
            return min(w['choice']['value']['until'],policy_value['until'],self.d.lease())
        packet,native=mill_action.dispatch(db,wire,dict(policy=policy,permit=permit),e,before,authorize,
                                         policy_value['callback'],self.d.pickup)
        receipt=self.sign('receipt',effect=e,wire=digest(wire),native=digest(native),permit=permit,
                          remaining=before+e['delta'],handoff=packet)
        c.check(cfg,wire,receipt)
        require(db.execute('UPDATE mill_events SET receipt=?,native=? WHERE operation=? AND receipt IS NULL',
                (raw(receipt),raw(native),e['operation'])).rowcount==1,'owner_commit')
        authorize()
        return receipt

    def lookup(self,db,cfg,policy,query):
        q=c.read(cfg['buyer'],'lookup',query)
        require(q['receiver']==policy['value']['issuer'] and q['scope']==READ and q['case']==cfg['need']
                and c.now()<q['until']<=cfg['until'],'status_scope')
        row=db.execute('SELECT wire,receipt FROM mill_events WHERE operation=?',(q['operation'],)).fetchone()
        receipt=None
        if row:
            body=json.loads(row[0])
            require(digest(body)==q['body_sha256'] and body['value']['kind']==q['kind']
                    and body['value']['issuer']==q['issuer'],'different_original')
            receipt=json.loads(row[1])
        return self.sign('status',query=digest(query),kind=q['kind'],operation=q['operation'],
                  body_sha256=q['body_sha256'],receipt=receipt,state='FOUND' if row else 'NOT_FOUND')

    def quote(self,db,cfg,v):
        require(home_choices.head(db)==cfg['rule'],'rule_changed')
        report=home_choices.reopen(self.d.discovery,cfg['report'])
        require(digest(report)==cfg['comparison'],'selection_changed')
        quote=self.d.pickup.quote(v['read'])
        seller=quote['listing']['value']['endpoint']['signer']
        item=next(x for x in report['candidates'] if x['seller']==seller)
        public=self.d.discovery.history(item['read'])['read']['proof']['reply']['value']['result']['document']
        proposal=dict(quote=quote,need=cfg['need'],comparison=digest(report),public=public,
                      bank=cfg['bank']['signer'],lot=pickup.batch(v['lot']),receiver=cfg['receiver'])
        c.eligibility(cfg,proposal)
        return proposal

    def prepare(self,db,cfg,b,v):
        kind=v['kind']
        j=b['journal']
        if kind=='pay':
            require(not b['sends'] and not j and b['state'] in ('SELECTED','UNSENT_CLOSED','NEW_DECISION_REQUIRED'),'existing_obligation')
        if kind in c.OPTIONS:
            require(b['state']=='REFUSED_REMEDY_REQUIRED' and not set(j).intersection(c.OPTIONS),'exclusive_remedy')
        require(not b['queue'] and kind not in j and v['confirm'] is True,'new_approval_required')
        previous=c.PRIOR[kind]
        prior=None
        if previous:
            require(j.get(previous,{}).get('state')==c.STATE[previous],'unconfirmed_dependency')
            prev=j[previous]
            prior=prev['receipt']
            c.check(cfg,prev['body'],prior)
        if kind in ('pay','replace'):
            proposal=self.quote(db,cfg,v)
            offer=v['offer']
            order=v['order']
            seller=c.firm(cfg,proposal,offer)['issuer']
            require((seller==cfg['first'])==(not b['abandoned']),'selection_mismatch')
        else:
            old=prev['body']['value']
            proposal,offer,order=old['proposal'],old['firm'],old['order']
            seller=offer['value']['issuer']
        grant=pickup.pack(order)[0]
        fields=dict(kind=kind,order=order,proposal=proposal,firm=offer,prior=prior,
                    disposition=b['inspections'][0] if kind in c.OPTIONS else None,
                    receiver=c.recipient(cfg,kind,seller)['signer'])
        require(v['review']==digest(dict(kind=kind,offer=offer,order=order,prior=prior,
                disposition=fields['disposition'])),'review_current_terms')
        intent=fresh()
        op=reference(cfg['need'],intent,digest(fields),kind)
        until=min(grant['until'],offer['value']['until'],self.d.lease(),cfg['until'])
        choice=self.sign('choice',confirmed=True,kind=kind,need=cfg['need'],scope=digest(fields),intent=intent,
                         until=until,actor='local_training_purchaser')
        wire=self.sign('operation',operation=op,choice=choice,**fields)
        e=c.effect(cfg,wire)
        require(kind!='pay' or show(b)['safe']>=e['amount'],'insufficient_available')
        row=ops.stage(b,kind,wire,amount=e['amount'],currency=e['currency'],recipient=fields['receiver'],
                      approval=digest(choice),until=until,dependency=digest(prior),case=cfg['need'])
        self.live=digest(choice)
        b['state']='PREPARED'
        return row

    def buyer(self,db,cfg,b,op,v):
        if op=='quote':
            return self.quote(db,cfg,v)
        if op=='alternate':
            proposal=self.quote(db,cfg,v)
            offer=v['offer']
            m=c.firm(cfg,proposal,offer)
            require(m['issuer']!=cfg['first'],'same_supplier')
            eligible=show(b)['may_review_alternative']
            result=dict(proposal=digest(proposal),offer=offer,new_decision_required=True,
                        review_only=not eligible,approved=False)
            b['alternative']=result
            if eligible:
                b['state']='NEW_DECISION_REQUIRED'
            return result
        if op=='prepare':
            return self.prepare(db,cfg,b,v)
        if op=='inspection':
            k='replace' if b['inspections'] else 'supply'
            prior=b['journal'][k]['receipt']
            require(len(b['inspections'])<2 and b['state']==c.STATE[k],'inspection_conflict')
            receipt=v['receipt']
            m=c.disposition(prior['value']['handoff'],receipt,receipt['statement']['value']['material']['choice'])
            require(m['choice'] in pickup.ACTIONS,'invalid_choice')
            b['inspections'].append(receipt)
            b['state']='RECEIVED' if m['choice']=='ACCEPT' else (
                'REFUSED_REMEDY_REQUIRED' if k=='supply' else 'REPLACEMENT_REFUSED')
            return m
        k=v['kind']
        row=b['journal'][k]
        wire=row['body']
        require(digest(wire)==row['sha256'],'journal_changed')
        if op=='close':
            require(k=='pay' and row['state']=='PREPARED' and not b['sends'] and not b['abandoned']
                    and b['queue']==[row['operation']] and 'release' not in row and v['confirm'] is True,
                    'possible_send')
            row.update(state='CLOSED_UNSENT',closure=self.sign('closed',operation=row['operation'],body=row['sha256']))
            b['abandoned'].append(b['journal'].pop(k))
            b['queue'].clear()
            b['state']='UNSENT_CLOSED'
            self.live=None
            return row['closure']
        if op=='release':
            require(row['state']=='PREPARED' and self.live==row['approval'],'no_current_authority')
            require(home_choices.head(db)==cfg['rule'],'rule_changed')
            c.effect(cfg,wire)
            ops.release(b,k,c.now())
            row['release']=self.sign('handoff',operation=row['operation'],body=row['sha256'])
            self.live=None
            b['state']='UNKNOWN'
            return dict(wire=wire,release=row['release'])
        if op=='query':
            require(k in b['sends'] and c.now()<cfg['until'],'status_scope')
            q=self.sign('lookup',scope=READ,case=cfg['need'],id=fresh(),kind=k,receiver=row['recipient'],
                        operation=row['operation'],body_sha256=row['sha256'],until=cfg['until'])
            b['reads'].append(dict(query=q,state='WAITING'))
            return q
        if op=='answer':
            last=b['reads'][-1]
            r=c.read(c.recipient(cfg,k,wire['value']['firm']['value']['issuer']),'status',v['status'])
            ops.answer(last,r,k,row)
            last.update(response=v['status'],state=r['state'])
            if r['state']=='NOT_FOUND':
                require(row['state']=='UNKNOWN' and r['receipt'] is None,'other_answer')
                return 'UNKNOWN'
            receipt=r['receipt']
            if k=='refund':
                b['closed']=digest(receipt)
        else:
            require(op=='ack' and row['state']=='UNKNOWN','not_in_flight')
            receipt=v['receipt']
        e=c.check(cfg,wire,receipt)
        require('receipt' not in row or same(receipt,row['receipt']),'different_receipt')
        if 'receipt' not in row:
            row.update(state=e['state'],receipt=receipt)
            b['state']=e['state']
        if show(b)['financially_settled']:
            b['state']='SETTLED_NO_REPLACEMENT'
        elif b['journal'].get('credit',{}).get('receipt'):
            b['state']='CREDIT_CONFIRMED_CHECK_SELLER'
        return e

    def command(self,op,v):
        with self.d.lock,self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if op=='plan':
                require(not self.managed(),'already_enrolled')
                plan=self.plan(v)
                self.live=digest(plan)
                return plan
            if op=='enroll':
                return self.enroll(db,v)
            meta=entry(db,'policy')
            policy=meta['policy']
            cfg=meta['plan']['value']['config']
            role=policy['value']['role']
            if op=='records':
                return dict(**meta,book=entry(db,'book') if role=='buyer' else None,
                     balance=db.execute('SELECT balance FROM mill_account').fetchone()[0],
                     events=[list(map(json.loads,row)) for row in db.execute(
                       'SELECT wire,effect,receipt,native FROM mill_events ORDER BY rowid')])
            require(policy['value']['local']==self.d.owner() and c.now()<min(cfg['until'],self.d.lease()),
                    'mill_policy_expired')
            if role=='buyer':
                b=entry(db,'book')
                result=self.buyer(db,cfg,b,op,v)
                require(len(set(b['sends']))==len(b['sends']) and b['queue']==[
                        x['operation'] for x in b['journal'].values() if x['state']=='PREPARED'],'journal_state')
                b['history'].append(dict(op=op,at=c.now(),result=digest(result),view=show(b)))
                db.execute("UPDATE mill_home SET body=? WHERE id='book'",(raw(b),))
                return result
            if op=='firm':
                require(role=='mill','supplier_only')
                doc=self.source(db,cfg,v)
                return self.sign('firm',request=digest(v),lot=v['lot'],basis=c.terms.ALL_IN,
                    amount=doc['terms']['price_minor'],currency=doc['terms']['currency'],
                    until=min(cfg['until'],doc['until']),options=c.OPTIONS,replacement_extra=0)
            if op=='lookup':
                return self.lookup(db,cfg,policy,v)
            if op=='consider':
                require((role=='bank' and v['kind']=='pay') or (role=='mill' and v['kind'] in c.OPTIONS),
                        'assessment_scope')
                c.firm(cfg,v['proposal'],v['offer'])
                self.guard(db,cfg,v['kind'])
                return dict(allowed_to_review=True,approved=False)
            require(op=='perform','mill_operation')
            return self.perform(db,cfg,policy,role,v)
