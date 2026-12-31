"""MR01 training. A separate local case in the owner's Home database.
This is a finite exercise, not a limit on a personal session.
"""
from contextlib import contextmanager
import hashlib
import json
import re
import secrets
import time

from . import pb47 as b, pb47_route as wire, public_documents as p

BUDGET=10000
INPUT='9c86196df002acaef9f3fd282b3f27e01dbf2b5a3c98dff0b0ff0f5a547273b7'
FAILURES=(ValueError,OSError,EOFError,KeyError,TypeError,IndexError)


def analyse(text):
    b.need(type(text) is str and hashlib.sha256(text.strip().encode()).hexdigest()==INPUT,
           'pb47_use_local_brief')
    have,goal=map(int,re.findall(r'\b[0-9]{3}\b',text))
    b.need(goal-have==24,'pb47_shortfall')
    return dict(available=have,target=goal,shortfall=goal-have,source=INPUT)


def fresh():
    return secrets.token_hex(16)


def amounts(s):
    return dict(free=BUDGET-s['pending']-s['committed'],pending=s['pending'],
                committed=s['committed'],payment=0)


def stamp(s,event,**proof):
    item=dict(sequence=len(s['events'])+1,event=event,at_ns=time.time_ns(),
              prior=s['head'],amounts=amounts(s),proof=proof)
    s['events'].append(item)
    s['head']=b.ref(item)


def journal_prefix(s):
    prior=None
    for n,row in enumerate(s['events'],1):
        b.need(row['sequence']==n and row['prior']==prior,'pb47_journal_chain')
        prior=b.ref(row)
    b.need(type(s['pending']) is int and type(s['committed']) is int and min(s['pending'],s['committed'])==0 and
           s['head']==prior and s['events'][-1]['amounts']==amounts(s)
           and 0<=s['pending']+s['committed']<=BUDGET,
           'pb47_balances')


def journal(s):
    journal_prefix(s)
    if 'w' in s:
        o=wire.offer(s,s['quote'],current=False)
        b.need(wire.same(s['w'],b.commit(s['q'],o,s['operation'])) and
               s['pending']+s['committed']==(0 if s['phase']=='NOT_DISPATCHED' else o['total_minor']),'pb47_command_binding')
        m=s['decision']
        wire.check_decision(m,s['review'])
        b.need(s['owner']==p.digest({k:m[k] for k in ('owner','installation','build')}) and
               m['case']==s['case'] and m['operation']==s['operation'] and
               m['listing']==p.digest(s['ad']) and m['quote']==p.digest(s['quote']) and
               m['total_minor']==o['total_minor'] and m['until']<=o['expires_utc'],
               'pb47_decision_binding')
    if s['phase']=='CLOSED':
        wire.receipt(s,s['reply'])
        b.need(s['pending']==0 and s['committed']==s['w']['total_minor'],'pb47_closed_amount')


class Buyer:
    def __init__(self,domains,route=None):
        self.d=domains
        self.route=wire.Field(domains) if route is None else route
        self.process=fresh()
        with self.d.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS mr01_buyer(id INTEGER PRIMARY KEY CHECK(id=1),body BLOB NOT NULL,digest TEXT NOT NULL)')
        with self.change() as s:
            if s and s.get('boot')!=self.process and s['phase'] in ('LOOKUP','REQUESTED'):
                s.update(phase='WAITING' if s['phase']=='LOOKUP' else 'QUOTE_UNKNOWN',reason='INTERRUPTED')
                stamp(s,'LOOKUP_INTERRUPTED',automatic_sends=0)
            if s and s['phase']=='RESERVED' and s['boot']!=self.process:
                # Only this exact pre-claim state proves no send was possible.
                b.need('claimed' not in s and s['events'][-1]['event']=='RESERVED','pb47_prior_claim')
                s.update(phase='NOT_DISPATCHED',pending=0,boot=self.process)
                stamp(s,'RELEASED_BEFORE_SEND',automatic_sends=0)
            if s and s['phase'] in ('DISPATCHING','UNKNOWN','READING') and s['boot']!=self.process:
                if s['phase']=='DISPATCHING':
                    stamp(s,'UNKNOWN',reason='Delivery not proven')
                if s['phase']=='READING':
                    stamp(s,'READ_UNRESOLVED')
                s.update(phase='UNKNOWN',boot=self.process)
                stamp(s,'RESTARTED',automatic_sends=0)

    @staticmethod
    def load(db):
        row=db.execute('SELECT body,digest FROM mr01_buyer WHERE id=1').fetchone()
        if not row:return {}
        s=json.loads(row[0])
        b.need(p.raw(s)==row[0] and p.digest(s)==row[1],'pb47_store_changed')
        journal(s)
        return s

    @contextmanager
    def change(self,expected=None):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            s=self.load(db)
            before=s.get('head')
            if expected is not None:b.need(before==expected,'pb47_stale_view')
            yield s
            if s and before!=s['head']:
                journal(s)
                db.execute('INSERT OR REPLACE INTO mr01_buyer VALUES(1,?,?)',(p.raw(s),p.digest(s)))

    def snapshot(self):
        with self.d.db() as db:s=self.load(db)
        if not s:return dict(phase='NEW',head=None,service=b.SERVICE)
        quote=s.get('quote',{}).get('value',{}).get('body')
        return dict(phase=s['phase'],case=s['case'],head=s['head'],need=s['need'],service=b.SERVICE,
                    reason=s.get('reason'),amounts=amounts(s),events=s['events'],
                    seller=s.get('q',{}).get('seller'),operation=s.get('operation'),
                    quote=quote,document=p.digest(s['quote']) if quote else None,
                    read_allowed=s['phase']=='UNKNOWN' and s.get('origin')!=self.process
                        and s.get('read_attempt') is None and s.get('claimed') is True,
                    original=s.get('original'),claims=int(bool(s.get('claimed'))),
                    read_claims=int(bool(s.get('read_attempt'))))

    def start(self,text):
        need=analyse(text)
        owner=self.d.owner()
        with self.change() as s:
            b.need(not s,'pb47_already_started')
            s.update(need=need,phase='LOCAL',case=fresh(),head=None,events=[],pending=0,committed=0,
                     owner=p.digest(owner),buyer=p.digest('root:green:installation:'+owner['installation']))
            stamp(s,'LOCAL_SHORTFALL',units=need['shortfall'])

    def find(self,head,ready):
        b.need(type(ready) is str and len(ready)<=512,'pb47_public_line')
        with self.change(head) as s:
            b.need(s['phase'] in ('LOCAL','WAITING') and s['owner']==p.digest(self.d.owner()),'pb47_wrong_case')
            reason=self.route.inspect()
            if reason:
                s.update(phase='WAITING',reason=reason)
                stamp(s,'WAITING',reason=reason)
                return
            s.update(phase='LOOKUP',reason=None,boot=self.process)
            stamp(s,'SEARCH_STARTED',service=b.SERVICE)
        # Native discovery records its own source and signed search in the same
        # database. Never hold a writer lock during this operation.
        try:
            ad,event=self.route.search(ready)
            run,seller=wire.listing(ad,ready)
            wire.ids(run,seller,s['buyer'])
            req=b.inquiry(b.base(run,s['buyer'],seller))
            b.need(req['units']==s['need']['shortfall'],'pb47_wrong_quantity')
            proposed=dict(s,ad=ad,search=event,ready=ready,q=req)
            self.route.scope(proposed)
            visitor=self.d.card()
        except FAILURES as error:
            reason={'pb47_no_unique_offer':'NO_UNIQUE_OFFER','public_training_route':'NO_HOLD_READ_ROUTE',
                    'pb47_readiness_mismatch':'READY_NOT_MATCHED'}.get(str(error),'NO_VERIFIED_ROUTE')
            with self.change(s['head']) as t:
                t.update(phase='WAITING',reason=reason)
                stamp(t,'WAITING',reason=reason)
            return
        with self.change(s['head']) as t:
            t.update(ad=ad,search=event,ready=ready,q=req,visitor=visitor,phase='REQUESTED',reason=None)
            stamp(t,'QUOTE_REQUESTED',listing=p.digest(ad),body=b.ref(req))
        s=t
        # Durable, single-use quote claim. Never turn a timeout into a second request.
        try:
            signed,span=self.route.exchange(s,req)
            with self.change(s['head']) as t:
                o=wire.offer(t,signed)
                t.update(phase='OFFER' if o['total_minor']<=BUDGET else 'OVER_BUDGET',
                         quote=signed,quote_span=span)
                stamp(t,'OFFER_VERIFIED',document=p.digest(signed),total=o['total_minor'])
        except FAILURES:
            with self.change(s['head']) as t:
                t.update(phase='QUOTE_UNKNOWN')
                stamp(t,'QUOTE_UNVERIFIED')

    def approve(self,head,document):
        with self.d.db() as db:preview=self.load(db)
        b.need(preview['phase']=='OFFER' and preview['head']==head
               and p.digest(preview['quote'])==document,'pb47_exact_approval')
        wire.offer(preview,preview['quote'])
        ad,event=self.route.search(preview['ready'])
        b.need(wire.same(ad,preview['ad']),'pb47_listing_replaced')
        with self.change(head) as s:
            s['search']=event
            b.need(s['phase']=='OFFER' and p.digest(s['quote'])==document,'pb47_exact_approval')
            self.route.scope(s)
            quote=wire.offer(s,s['quote'])
            o=self.d.owner()
            b.need(p.digest(o)==s['owner'] and s['visitor']['signer']==self.d.card()['signer'],
                   'pb47_buyer_changed')
            op=fresh()
            wire.ids(s['buyer'],quote['seller'],quote['run'],op,s['case'])
            m=dict(**o,issued=int(time.time()),until=min(self.d.lease(),quote['expires_utc']),
                   case=s['case'],operation=op,listing=p.digest(s['ad']),quote=document,
                   total_minor=quote['total_minor'],currency=b.CURRENCY,units=24,choice='HOLD_ONE_SLOT')
            checks=dict.fromkeys(wire.CHECKS.split(),True)
            wire.review_shape(m,checks)
            review=self.d.worker.decision(wire.SUBJECT,m,checks)
            wire.check_decision(m,review)
            wire.review_shape(m,checks)
            w=b.commit(s['q'],quote,op)
            s.update(operation=op,decision=m,review=review,w=w,boot=self.process,origin=self.process)
            stamp(s,'OWNER_ACCEPTED',document=document,approval=p.digest(review))
            s.update(phase='RESERVED',pending=quote['total_minor'])
            stamp(s,'RESERVED',action=b.ref(w))
        with self.change(s['head']) as t:
            b.need(t['phase']=='RESERVED','pb47_already_claimed')
            self.route.scope(t)
            wire.review_shape(t['decision'],checks)
            wire.offer(t,t['quote'])
            t.update(phase='DISPATCHING',claimed=True)
            stamp(t,'SEND_CLAIMED',action=b.ref(w))
        try:
            # The seller test harness withholds the reply. Do not discard a
            # valid unplanned response, or mistake it for the intended run.
            early,trace=self.route.exchange(t,w)
        except FAILURES:
            early=trace=None
        with self.change(t['head']) as u:
            if early is not None:
                u['early']=dict(response=early,trace=trace)
                stamp(u,'UNPLANNED_REPLY')
            u['phase']='UNKNOWN'
            stamp(u,'UNKNOWN',action=b.ref(w))

    def recover(self,head):
        with self.change(head) as s:
            b.need(s['phase']=='UNKNOWN' and s['origin']!=self.process and s.get('claimed') is True
                   and 'read_attempt' not in s and s['owner']==p.digest(self.d.owner())
                   and self.d.card()['signer']==s['visitor']['signer'],'pb47_read_scope')
            self.route.scope(s,reading=True)
            s.update(phase='READING',r=b.read(s['w']),read_attempt=fresh())
            stamp(s,'READ_ONLY',request=b.ref(s['r']))
        try:
            reply,trace=self.route.exchange(s,s['r'])
            with self.change(s['head']) as t:
                wire.receipt(t,reply)
                if 'early' in t:
                    b.need(wire.same(t['early']['response']['original'],reply['original']),'pb47_early_mismatch')
                t.update(reply=reply,read_span=trace,original=p.digest(reply['original']))
                stamp(t,'VERIFIED',original=t['original'])
                t.update(phase='CLOSED',committed=t['pending'],pending=0)
                stamp(t,'CLOSED')
        except FAILURES:
            with self.change(s['head']) as t:
                t.update(phase='UNKNOWN')
                stamp(t,'READ_UNVERIFIED')

    def command(self,value):
        p.shape(value,'window verb head argument')
        verb,arg,head=value['verb'],value['argument'],value['head']
        if verb=='local' and head is None:return self.start(arg)
        p.digest_format(head)
        if verb=='browse':return self.find(head,arg)
        if verb=='approve':return self.approve(head,arg)
        if verb=='read' and arg is None:return self.recover(head)
        raise ValueError('pb47_action')
