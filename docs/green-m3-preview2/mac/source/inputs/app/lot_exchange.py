"""Private fixed-lot adapter for the general DRS. No public profile or registration."""
import json
import secrets
import time

from . import pb47 as b, pb47_exchange as x, pb47_channel as c, public_documents as p
from . import shared_packets, public_reader


def lane(client, buyer, seller, ad, admitted, authorize):
    doc = admitted['public']
    p.require(admitted['both_ready'] is True and buyer['signer']==doc['buyer']
              and seller['signer']==doc['seller'] and admitted['comparison_sha256']==p.digest(doc)
              and doc['scope']==c.reader_scope(doc['run'],doc['buyer'],doc['seller']), 'lot_join')
    if client.directory_id is None:
        client.directory_id=doc['directory_id']
    p.require(client.directory_id==doc['directory_id'],'lot_directory_pin')
    c.listing(admitted,ad,False)
    return shared_packets.Lane(client,buyer,seller,ad,admitted['comparison_sha256'],authorize)


class BuyerChannel(c.Channel):
    """A verified field grant remains mandatory. No default configuration or address."""
    def __init__(self, domains, client, seller_card):
        super().__init__(domains)
        self.client = client
        self.seller = seller_card

    @classmethod
    def from_build(cls,domains):
        approved=c.Channel(domains).settings()
        p.require(approved and 'transport' not in approved,'lot_profile')
        shared=c.station.SHARED
        p.shape(shared,'release seller attestation')
        p.endpoint(shared['seller'])
        profile=shared['release']
        public_reader.check_profile(profile)
        directory=approved['directory']
        p.require(profile['address']==directory['ingress']==approved['delivery'], 'lot_origin')
        route = approved['route']
        binding = p.verify(route,'green.shared.route.v1',shared['attestation'])
        p.require(binding==dict(transport='green-exchange/1',directory=p.digest(directory['card']),
                                release=p.digest(profile),issuer=p.digest(approved['operator']),
                                seller=p.digest(shared['seller'])), 'lot_route_attestation')
        # Browser port and customer identity only exist after native Home setup.
        channel=cls(domains,None,shared['seller'])
        channel.profile=profile
        channel.directory_id=binding['directory']
        return channel

    def for_case(self,s):
        if self.client is not None:
            return self.client
        from .shared_client import Client
        current=self.d.card()
        original=s['visitor']
        p.endpoint(current)
        p.endpoint(original)
        p.require(all(current[key]==original[key] for key in ('signer','certificate')),
                  'lot_local_identity')
        # The browser can reopen on a different port. The first signed envelope
        # includes the original card, including its port, and must remain exact.
        return Client(self.profile,self.path,original,directory_id=self.directory_id)

    def search(self,value):
        cfg = self.settings()
        checked = c.check(cfg,self.permit(),self.d.card(),self.d.owner())
        p.require(p.raw(value)==p.raw(checked),'lot_current_grant')
        data = c.search_data(value)
        req = dict(operation='DOMAIN_SEARCH',version=p.VERSION,data=data,nonce=secrets.token_hex(32))
        if self.client is None:
            p.require(value['public']['seller']==self.seller['signer'],'lot_seller')
            sock,dc,_ = public_reader.connect(self.profile)
        else:
            sock,dc,_ = public_reader.connect(self.client.profile,laboratory=self.client.laboratory)
        with sock as conn:
            p.require(dc==cfg['directory']['card'] and conn.selected_alpn_protocol()=='green-listing/1',
                      'lot_directory')
            start = time.time_ns()
            p.send(conn,req)
            reply = p.receive(conn)
        span = dict(operation=req['operation'],request=req,reply=reply,signer=dc['signer'],
                    started_ns=start,ended_ns=time.time_ns())
        c.discovery(value,dc,span,True,seller_card=self.seller)
        return span

    def request(self,s,method,path,headers,body):
        kind = path.removeprefix(c.endpoint.BASE)
        index = x.KINDS.index(kind)
        mode = 'NEW' if index<3 else 'READ'
        self.authorize(s,mode)
        p.require(path==c.endpoint.BASE+kind and len(s['packets'])==index+(method=='PUT')
                  and method==('PUT' if x.SENDERS[index]=='buyer' else 'GET'),'lot_direction')
        pipe = lane(self.for_case(s),s['visitor'],self.seller,s['ad'],s['permit']['value'],
                    lambda _: self.authorize(s,mode))
        purpose = x.PURPOSE+kind
        if method=='PUT':
            p.require(body==p.raw(s['packets'][index]),'lot_changed_packet')
            pipe.send(purpose,s['packets'][index],'REQUEST' if index==0 else 'MESSAGE')
            # A signed transport ACK describes storage only.
            return 201,'application/json',p.raw(dict(status='STORED',sha256=x.checksum(body)))
        request = pipe.envelope(pipe.local,'REQUEST',s['packets'][0])
        result = pipe.read(purpose,'CONFIRMED' if index==4 else 'MESSAGE',request=request)
        if result is None:
            return 204,c.endpoint.MIME,b''
        return 200,c.endpoint.MIME,p.raw(result[0])


class Provider:
    """One teaching slot per seller and print run. Only the provider commits it."""
    def __init__(self, domains, client, customer, seller, ad, admitted, authorize):
        self.d,self.client = domains,client
        self.customer,self.ad,self.value = customer,ad,admitted
        self.ctx = c.context(admitted['public'])
        self.run = self.ctx['run']
        self.authorize = authorize
        p.require(seller['signer']==client.card['signer']==domains.card()['signer'], 'lot_provider')
        self.pipe = lane(client,customer,seller,ad,admitted,authorize)
        self.row = (client.card['signer'],self.run)
        with domains.db() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS lot_offers(
                 owner TEXT, run TEXT, request BLOB, response BLOB, envelope BLOB, PRIMARY KEY(owner,run));
              CREATE TABLE IF NOT EXISTS lot_slots(
                 owner TEXT, run TEXT, operation TEXT, command BLOB, receipt BLOB,
                 PRIMARY KEY(owner,run), UNIQUE(owner,operation));
            """)

    def signed(self,n,attempt,body):
        frame=x.frame(self.ctx,self.pipe.listing,self.value['public']['scope'],attempt,body)
        return p.sign(self.client.store,x.PURPOSE+x.KINDS[n],frame)

    def original(self):
        with self.d.db() as db:
            row=db.execute('SELECT receipt FROM lot_slots WHERE owner=? AND run=?',self.row).fetchone()
            return row[0] if row else None

    def prefix(self,packets):
        return c.open_prefix(self.value,self.ad,self.customer,[p.raw(pkt) for pkt in packets])

    def quote(self,total_minor,expires):
        p.require(type(total_minor) is int and type(expires) is int and time.time()<expires, 'lot_terms')
        q,outer=self.pipe.read(x.PURPOSE+x.KINDS[0],'REQUEST')
        inquiry,=self.prefix([q])
        answer=self.signed(1,inquiry['attempt'],b.quote(inquiry['body'],total_minor,expires))
        self.prefix([q,answer])
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.authorize(x.PURPOSE+'QUOTE')
            c.listing(self.value,self.ad,True)
            db.execute('INSERT OR IGNORE INTO lot_offers VALUES(?,?,?,?,?)',(*self.row,p.raw(q),p.raw(answer),p.raw(outer)))
            saved=db.execute('SELECT request,response FROM lot_offers WHERE owner=? AND run=?',self.row).fetchone()
            p.require(saved==(p.raw(q),p.raw(answer)), 'lot_terms_changed')
        self.pipe.send(x.PURPOSE+'QUOTE',answer)
        return answer

    def order(self):
        with self.d.db() as db:
            record=db.execute('SELECT request,response FROM lot_offers WHERE owner=? AND run=?',self.row).fetchone()
        p.require(record,'lot_no_quote')
        q,o=map(json.loads,record)
        action=self.pipe.read(x.PURPOSE+'HOLD_ONE_SLOT')
        p.require(action,'lot_no_order')
        packets=[q,o,action[0]]
        self.prefix(packets)
        return packets

    def confirm(self,approved_order):
        packets=self.order()
        order=packets[2]
        p.require(p.digest(order)==approved_order,'lot_order_changed')
        command=order['value']['body']
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.authorize(x.PURPOSE+'HOLD_ONE_SLOT')
            previous=db.execute('SELECT command,receipt FROM lot_slots WHERE owner=? AND run=?',self.row).fetchone()
            if previous:
                p.require(previous[0]==p.raw(order),'lot_busy')
                return previous[1]
            c.listing(self.value,self.ad,True)
            p.require(time.time()<packets[1]['value']['body']['expires_utc'],'lot_expired')
            receipt=self.signed(4,order['value']['attempt'],b.result(command,secrets.token_hex(16)))
            db.execute('INSERT INTO lot_slots VALUES(?,?,?,?,?)',(*self.row,command['operation'],
                       p.raw(order),p.raw(receipt)))
            return p.raw(receipt)

    def answer_read(self):
        # No write to inventory. A read can neither create nor replace the original.
        original=self.original()
        p.require(original is not None,'lot_unresolved')
        with self.d.db() as db:
            stored=db.execute('SELECT request,response,envelope,command FROM lot_offers '
                    'JOIN lot_slots USING(owner,run) WHERE owner=? AND run=?',self.row).fetchone()
        p.require(stored,'lot_unresolved')
        initial,quote,request,order=map(json.loads,stored)
        incoming=p.verify(self.customer,'exchange.document.v1',request)
        p.require(p.raw(incoming['body']['document'])==p.raw(initial) and
                  incoming['listing']==self.pipe.listing and incoming['case']==self.pipe.thread
                  and incoming['recipient']==self.pipe.local,'lot_original_join')
        query=self.pipe.read(x.PURPOSE+'READ_ORIGINAL')
        p.require(query is not None,'lot_no_read_request')
        result=json.loads(original)
        self.prefix([initial,quote,order,query[0],result])
        self.authorize(x.PURPOSE+'SLOT_HELD')
        self.pipe.send(x.PURPOSE+'SLOT_HELD',result,'CONFIRMED',request=request)
        return original
