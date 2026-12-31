"""MR01 field buyer. Outgoing business commands are never replayed by the delivery poll."""
import json
import time
from contextlib import contextmanager
from . import public_documents as p, pb47 as b, pb47_route as root
from . import pb47_channel as c, pb47_exchange as x
from .pb47_home import INPUT, analyse, fresh, amounts, stamp, journal_prefix
from .pb47_endpoint import Link

PRICE=9720

def frame(s,attempt,body):
    doc=s['permit']['value']['public']
    return x.frame(c.context(doc),p.digest(s['ad']),doc['scope'],attempt,body)

def lot_binding(s,span):
    # The local journal retains case provenance alongside the original signed
    # receipt. Nothing from the case is appended to a public search.
    return b.ref(dict(case=s['case'],buyer=s['buyer'],comparison=s['permit']['value']['comparison_sha256'],
                      listing=p.digest(s['ad']),span=p.digest(span)))


def check_search(s,v,key,event):
    span=s[key]
    rows=[item['proof'] for item in s['events'] if item['event']==event]
    b.need(len(rows)==1,'field_search_event')
    if 'quantity' in span['request']['data'] or 'lot_binding' in rows[0]:
        b.need('quantity' in span['request']['data'] and rows[0].get('lot_binding')==lot_binding(s,span),
               'field_search_binding')
    ad=c.discovery(v,s['station']['directory']['card'],span,False)
    b.need(p.raw(s['ad'])==p.raw(ad),'field_search_history')


def checked(s):
    journal_prefix(s)
    events=[row['event'] for row in s['events']]
    b.need(s['claims']==events.count('SEND_CLAIMED')<=1 and s['reads']==events.count('READ_ONLY')<=1
           and s['gets']==events.count('POLL_CLAIMED') and
           events.count('CLOSED')==int(s['phase']=='CLOSED'),'field_event_counts')
    if not s['packets']:
        b.need(s['phase'] in ('LOCAL','WAITING','LOOKUP') and s['committed']==s['pending']==0,
               'field_empty_case')
        return []
    v=c.check(s['station'],s['permit'],s['visitor'],s['identity'],'ARCHIVE')
    c.ready(v,s['ready'])
    b.need(s['owner']==p.digest(s['identity']) and s['buyer']==s['visitor']['signer']
           and s['need']['source']==INPUT and type(s['need']['shortfall']) is int
           and s['need']['shortfall']==s['need']['target']-s['need']['available']==c.search_data(v)['quantity'],
           'field_history')
    check_search(s,v,'search','QUOTE_REQUESTED')
    rows=c.open_prefix(v,s['ad'],s['visitor'],[p.raw(d) for d in s['packets']])
    count=len(rows)
    b.need(s['phase'] in {1:('REQUESTED',),2:('OFFER',),3:('RESERVED','NOT_DISPATCHED','DISPATCHING','UNKNOWN'),
                          4:('READING','READ_PENDING'),5:('CLOSED',)}[count],'field_phase_record')
    if count>=2:
        q,o=rows[0]['body'],rows[1]['body']
        w=b.commit(q,o,s['operation'])
        b.need(s['action']==frame(s,s['hold_attempt'],w) and rows[0]['attempt']!=s['hold_attempt'],
               'field_order_changed')
        root.ids(q['run'],q['buyer'],q['seller'],s['operation'],s['case'])
    if count>=3:
        check_search(s,v,'recheck','OWNER_ACCEPTED')
        m=s['decision']
        root.check_decision(m,s['review'])
        compare=dict(**s['identity'],case=s['case'],operation=s['operation'],listing=p.digest(s['ad']),
            quote=p.digest(s['packets'][1]),units=24,total_minor=PRICE,currency=b.CURRENCY,
            choice='HOLD_ONE_SLOT',command_sha256=b.ref(s['action']),hold_attempt=s['hold_attempt'],
            comparison_sha256=v['comparison_sha256'],scope=v['public']['scope'],issued=m['issued'],until=m['until'])
        b.need(root.same(compare,m) and m['issued']<m['until']<=min(o['expires_utc'],v['public']['until_utc'])
               and root.same(rows[2],s['action']),'field_owner_binding')
    b.need(s['claims']==int(count>=3 and s['phase'] not in ('RESERVED','NOT_DISPATCHED'))
           and s['reads']==int(count>=4),'field_once')
    expected=(0,0) if count<3 or s['phase']=='NOT_DISPATCHED' else ((0,PRICE) if count==5 else (PRICE,0))
    b.need((s['pending'],s['committed'])==expected,'field_balance')
    if count==5:b.need(s['original']==p.digest(s['packets'][4]),'field_original')
    return rows

class Buyer:
    def __init__(self,domains,route=None):
        self.d=domains
        if route is None and getattr(c.station,'SHARED',None) is not None:
            from .lot_exchange import BuyerChannel
            route=BuyerChannel.from_build(domains)
        self.channel=c.Channel(domains) if route is None else route
        self.process=fresh()
        with self.d.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS mr01_field(id INTEGER PRIMARY KEY CHECK(id=1),body BLOB NOT NULL,digest TEXT NOT NULL)')
        with self.change() as s:
            if not s:return
            if s['phase']=='LOOKUP':
                s.update(phase='WAITING',reason='INTERRUPTED')
                stamp(s,'LOOKUP_INTERRUPTED')
            if s['phase']=='RESERVED':
                b.need(not s['claims'] and s['events'][-1]['event']=='RESERVED','field_preclaim')
                s.update(phase='NOT_DISPATCHED',pending=0)
                stamp(s,'RELEASED_BEFORE_SEND')
            if s['phase']=='DISPATCHING':
                s.update(phase='UNKNOWN')
                stamp(s,'UNKNOWN',reason='NO_DELIVERY_PROOF')
            if s['phase']=='READING':
                s.update(phase='READ_PENDING')
                stamp(s,'READ_UNRESOLVED')
            if s['phase'] in ('UNKNOWN','READ_PENDING','REQUESTED'):
                stamp(s,'RESTARTED',automatic_sends=0)

    @staticmethod
    def load(db):
        r=db.execute('SELECT body,digest FROM mr01_field WHERE id=1').fetchone()
        if not r:return {}
        s=json.loads(r[0])
        b.need(p.raw(s)==r[0] and p.digest(s)==r[1],'field_record')
        checked(s)
        return s

    @contextmanager
    def change(self,head=None):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            s=self.load(db)
            before=s.get('head')
            if head is not None:b.need(before==head,'field_stale')
            yield s
            if before!=s.get('head'):
                checked(s)
                db.execute('INSERT OR REPLACE INTO mr01_field VALUES(1,?,?)',(p.raw(s),p.digest(s)))

    def snapshot(self):
        with self.d.db() as db:s=self.load(db)
        if not s:return dict(phase='NEW',head=None,service=b.SERVICE)
        n=len(s['packets'])
        v=s.get('permit',{}).get('value',{})
        return dict(phase=s['phase'],case=s['case'],head=s['head'],need=s['need'],service=b.SERVICE,
            reason=s.get('reason'),amounts=amounts(s),events=s['events'],buyer=s['buyer'],
            seller=v.get('public',{}).get('seller'),comparison=v.get('comparison_sha256'),
            operation=s.get('operation'),quote=s['packets'][1]['value']['body'] if n>=2 else None,
            document=p.digest(s['packets'][1]) if n>=2 else None,command=b.ref(s['action']) if n>=2 else None,
            read_allowed=s['phase']=='UNKNOWN' and s['origin']!=self.process and not s['reads'],
            original=s.get('original'),claims=s['claims'],read_claims=s['reads'],gets=s['gets'])

    def start(self,text):
        need=analyse(text)
        owner=self.d.owner()
        card=self.d.card()
        p.endpoint(card)
        with self.change() as s:
            b.need(not s,'field_exists')
            s.update(need=need,phase='LOCAL',case=fresh(),head=None,events=[],pending=0,committed=0,packets=[],
                     claims=0,reads=0,gets=0,owner=p.digest(owner),identity=owner,visitor=card,buyer=card['signer'])
            stamp(s,'LOCAL_SHORTFALL',units=need['shortfall'])

    def local(self,s):
        b.need(s['owner']==p.digest(self.d.owner()) and self.d.card()['signer']==s['buyer'],'field_owner')

    def lookup(self,head,line):
        with self.change(head) as s:
            self.local(s)
            b.need(s['phase'] in ('LOCAL','WAITING') and type(line) is str and len(line)<=512,'field_stage')
            s.update(phase='LOOKUP',reason=None)
            stamp(s,'PROFILE_CHECK')
        try:
            reason='PROFILE_NOT_ADMITTED'
            cfg=self.channel.settings()
            if cfg is None:
                reason='OPERATOR_REQUIRED'
                raise ValueError(reason)
            reason='ENROLMENT_REQUIRED'
            grant=self.channel.permit()
            value=c.check(cfg,grant,s['visitor'],s['identity'])
            reason='READY_NOT_MATCHED'
            c.ready(value,line)
            reason='NO_VERIFIED_ROUTE'
            b.need(c.search_data(value)['quantity']==s['need']['shortfall'],'field_quantity')
            span=self.channel.search(value)
            ad=c.discovery(value,cfg['directory']['card'],span,True)
            ctx=c.context(value['public'])
            with self.change(s['head']) as t:
                t.update(permit=grant,station=cfg,ready=line,ad=ad,search=span)
                self.channel.authorize(t,'NEW')
                q=frame(t,fresh(),b.inquiry(ctx))
                t['packets'].append(c.unpack(self.channel.sign('QUOTE_REQUEST',q)))
                t.update(phase='REQUESTED')
                stamp(t,'QUOTE_REQUESTED',ad=p.digest(ad),comparison=value['comparison_sha256'],
                      request=p.digest(t['packets'][0]),lot_binding=lot_binding(t,span))
        except c.ERRORS:
            with self.change(s['head']) as t:
                t.update(phase='WAITING',reason=reason)
                stamp(t,'WAITING',reason=reason)
            return
        self.send(t,0)

    def send(self,s,n):
        # Claims are durable before I/O. An error never creates a second claim.
        doc=p.raw(s['packets'][n])
        status='NO_CONFIRMATION'
        try:
            result=Link(lambda *args:self.channel.request(s,*args)).put(x.KINDS[n],doc)
            status=result['status']
        except c.ERRORS:pass
        with self.change(s['head']) as t:
            stamp(t,'DELIVERY_STATUS',kind=x.KINDS[n],storage=status,document=x.checksum(doc))
            if n==2:
                t.update(phase='UNKNOWN')
                stamp(t,'UNKNOWN',hold=PRICE)
            if n==3:
                t.update(phase='READ_PENDING')
                stamp(t,'AWAITING_ORIGINAL')

    def collect(self,head):
        # A poll only retrieves bytes. Neither a missing reply nor an unsigned
        # transport status authorizes clearing a hold or issuing a command.
        with self.change(head) as s:
            self.local(s)
            b.need(s['phase'] in ('REQUESTED','READ_PENDING'),'field_collection')
            n=1 if s['phase']=='REQUESTED' else 4
            mode='NEW' if n==1 else 'READ'
            self.channel.authorize(s,mode)
            s['gets']+=1
            stamp(s,'POLL_CLAIMED',kind=x.KINDS[n])
        try:
            doc=Link(lambda *args:self.channel.request(s,*args)).get(x.KINDS[n])
            if doc is None:
                with self.change(s['head']) as t:stamp(t,'NOT_AVAILABLE',http=204)
                return
            with self.change(s['head']) as t:
                self.channel.authorize(t,mode)
                rows=c.open_prefix(t['permit']['value'],t['ad'],t['visitor'],[p.raw(v) for v in t['packets']]+[doc])
                t['packets'].append(c.unpack(doc))
                if n==1:
                    q,o=rows[0]['body'],rows[1]['body']
                    b.need(time.time()<o['expires_utc'] and o['total_minor']==PRICE,'field_price')
                    op,attempt=fresh(),fresh()
                    t.update(phase='OFFER',operation=op,hold_attempt=attempt,action=frame(t,attempt,b.commit(q,o,op)))
                    stamp(t,'OFFER_VERIFIED',quote=x.checksum(doc),command=b.ref(t['action']))
                else:
                    # validate() joins the original with w, not with the later r.
                    t.update(original=x.checksum(doc))
                    stamp(t,'VERIFIED',original=t['original'],read=b.ref(rows[3]))
                    t.update(phase='CLOSED',committed=t['pending'],pending=0)
                    stamp(t,'CLOSED')
        except c.ERRORS:
            with self.change(s['head']) as t:stamp(t,'POLL_UNVERIFIED')

    def approve(self,head,approval):
        with self.d.db() as db:s=self.load(db)
        b.need(s['head']==head and s['phase']=='OFFER' and
               approval==dict(quote=p.digest(s['packets'][1]),command=b.ref(s['action'])),'field_approval')
        self.local(s)
        self.channel.authorize(s,'NEW')
        v=s['permit']['value']
        proof=self.channel.search(v)
        b.need(c.discovery(v,s['station']['directory']['card'],proof,True)==s['ad'],'field_recheck')
        with self.change(head) as t:
            self.channel.authorize(t,'NEW')
            doc=v['public']
            quote=t['packets'][1]['value']['body']
            m=dict(**t['identity'],case=t['case'],operation=t['operation'],listing=p.digest(t['ad']),
                   quote=approval['quote'],total_minor=PRICE,currency=b.CURRENCY,units=24,choice='HOLD_ONE_SLOT',
                   issued=int(time.time()),until=min(doc['until_utc'],self.d.lease(),quote['expires_utc']),
                   comparison_sha256=v['comparison_sha256'],scope=doc['scope'],hold_attempt=t['hold_attempt'],
                   command_sha256=approval['command'])
            checks=dict.fromkeys(root.CHECKS.split(),True)
            root.review_shape(m,checks)
            review=self.d.worker.decision(root.SUBJECT,m,checks)
            root.check_decision(m,review)
            root.review_shape(m,checks)
            t.update(review=review,decision=m,recheck=proof)
            stamp(t,'OWNER_ACCEPTED',review=p.digest(review),command=approval['command'],lot_binding=lot_binding(t,proof))
            t['packets'].append(c.unpack(self.channel.sign('HOLD_ONE_SLOT',t['action'])))
            t.update(phase='RESERVED',pending=PRICE)
            stamp(t,'RESERVED',action=p.digest(t['packets'][2]))
        with self.change(t['head']) as u:
            self.channel.authorize(u,'NEW')
            b.need(u['phase']=='RESERVED' and not u['claims'],'field_single_hold')
            u.update(phase='DISPATCHING',claims=1,origin=self.process)
            stamp(u,'SEND_CLAIMED',action=p.digest(u['packets'][2]))
        self.send(u,2)

    def recover(self,head):
        with self.change(head) as s:
            self.local(s)
            b.need(s['phase']=='UNKNOWN' and s['origin']!=self.process and s['claims']==1 and not s['reads'],
                   'field_read_only')
            self.channel.authorize(s,'READ')
            r=frame(s,fresh(),b.read(s['action']['body']))
            s['packets'].append(c.unpack(self.channel.sign('READ_ORIGINAL',r)))
            s.update(phase='READING',reads=1)
            stamp(s,'READ_ONLY',request=p.digest(s['packets'][3]))
        self.send(s,3)

    def command(self,value):
        p.shape(value,'window verb head argument')
        verb,arg,head=value['verb'],value['argument'],value['head']
        if verb=='local' and head is None:return self.start(arg)
        p.digest_format(head)
        if verb=='browse':return self.lookup(head,arg)
        if verb=='approve':return self.approve(head,arg)
        if verb=='read' and arg is None:return self.recover(head)
        if verb=='collect' and arg is None:return self.collect(head)
        raise ValueError('field_action')
