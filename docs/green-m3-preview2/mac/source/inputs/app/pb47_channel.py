"""Two separate paths: native discovery and a pair-bound operator delivery service."""
import http.client
import ipaddress
import json
import ssl
import secrets
import time
from . import field_profile as field, home_discovery, home_public_terms as terms, lot_reader
from . import public_documents as p, pb47 as b, pb47_admission as a
from . import pb47_station as station, pb47_exchange as x, pb47_endpoint as endpoint

PAIR_HTTPS='green.pb47.pair-https/1'
ADMIT=x.PURPOSE+'ADMISSION'
WORDS=p.words(b.SERVICE)
DESC=dict(label=b.SERVICE,input='green.domain.reprint.v01',result='green.domain.reprint_quote.v01',
          minimum=24,maximum=24,default=24,reserve=None,package_sha256=x.PIN)
ERRORS=(TypeError,KeyError,IndexError,ValueError,OSError,EOFError,AttributeError,OverflowError,
        http.client.HTTPException,RecursionError)

def unpack(raw):
    b.need(type(raw) is bytes and 0<len(raw)<=endpoint.LIMIT,'field_length')
    value=json.loads(raw)
    b.need(p.raw(value)==raw,'field_canonical')
    return value

def context(doc):
    return b.base(doc['run'],doc['buyer'],doc['seller'])

def deployment(cfg):
    keys='operator directory route delivery'
    if type(cfg) is dict and 'transport' in cfg:
        keys+=' transport'
        b.need(cfg['transport']==PAIR_HTTPS,'field_pair_transport')
    p.shape(cfg,keys)
    p.endpoint(cfg['operator'])
    p.endpoint(cfg['route'])
    dr=cfg['directory']
    b.need(dr['profile']==field.VERSION and dr['mode']=='FIELD','field_training_only')
    field.validate(dr,live=False)
    if 'transport' in cfg:b.need(dr['ingress']==cfg['delivery'],'field_pair_origin')
    b.need(len({v['signer'] for v in (dr['card'],cfg['operator'],cfg['route'])})==3,'distinct_services')
    ip=ipaddress.IPv4Address(cfg['delivery'])
    b.need(str(ip)==cfg['delivery'] and ip.is_global and not (ip.is_multicast or ip.is_reserved),'field_destination')
    return cfg

def reader_scope(run,buyer,seller):
    # Ownership and the single entitled reader are distinct from the allowed verbs.
    return b.ref(dict(schema='green.field.pb47.readers.v1',service=b.SERVICE,
                      run=run,owner=seller,readers=[buyer],operation='READ_ORIGINAL'))

def check(cfg,permit,own,owner,phase='NEW'):
    deployment(cfg)
    value=p.verify(cfg['operator'],ADMIT,permit)
    p.shape(value,'public comparison_sha256 advertisement buyer_build installation_ref both_ready')
    doc=value['public']
    timing=a.check(doc)
    ctx=context(doc)
    b.need(len(set(ctx[k] for k in ('run','buyer','seller')))==3,'distinct_pair')
    b.need(doc['scope']==reader_scope(doc['run'],doc['buyer'],doc['seller']),
           'field_readers')
    b.need(doc['directory_id']==b.ref(cfg['directory']['card']) and doc['route_id']==b.ref(cfg['route']),
           'field_services')
    p.endpoint(own)
    b.need(value['both_ready'] is True and value['buyer_build']==owner['build']
           and value['installation_ref']==p.digest('root:green:installation:'+owner['installation'])
           and doc['buyer']==own['signer'] and value['comparison_sha256']==timing['comparison_sha256'],
           'field_join')
    b.need(all(c['signer'] not in (doc['seller'],doc['buyer']) for c in
               (cfg['operator'],cfg['directory']['card'],cfg['route'])),'field_roles')
    p.digest_format(value['advertisement'])
    if phase=='NEW':
        field.validate(cfg['directory'])
        b.need(timing['phase']=='NEW','field_new_window')
    elif phase=='READ':
        b.need(timing['phase'] in ('NEW','READ_ONLY'),'field_read_window')
    else:b.need(phase=='ARCHIVE','field_phase')
    return value

def ready(value,line):
    doc=value['public']
    expected=' | '.join(['PB47 READY',b.V,doc['run'],doc['seller'],value['advertisement'],x.PIN])
    b.need(type(line) is str and line==expected,'field_ready')

def listing(value,ad,current):
    doc=value['public']
    v=p.advertisement(ad,current=current)
    b.need(p.digest(ad)==value['advertisement'] and v['owner']==v['endpoint']['signer']==doc['seller']
           and v['capability']==p.DOMAIN_CAPABILITY and v['policy']==x.policy(doc['run'])
           and v['terms']==WORDS and b.raw(v['descriptor'])==b.raw(DESC),'field_listing')
    return v

def search_data(value):
    # The pinned order determines lot size, never the first seller's offer.
    units=b.inquiry(context(value['public']))['units']
    b.need(units==DESC['default'],'field_quantity')
    return lot_reader.query(WORDS,units)


def discovery(value,card,span,current,*,seller_card=None):
    doc=value['public']
    b.need(b.ref(card)==doc['directory_id'],'field_directory')
    data=search_data(value)
    if not current and 'quantity' not in span['request']['data']:
        # Historical pair-only proofs remain readable without rewriting the
        # signed request or allowing a live search to downgrade to terms-only.
        rows=terms.search(card,WORDS,span,live=False)
        b.need(len(rows)==1,'field_legacy_unique')
    else:
        rows=lot_reader.read(card,WORDS,data['quantity'],span,live=current)
    chosen=[ad for ad in rows if p.digest(ad)==value['advertisement']]
    b.need(len(chosen)==1,'field_unique')
    ad=chosen[0]
    listing(value,ad,current)
    if seller_card is not None:
        lot_reader.verified_route(seller_card,ad,live=current)
    return ad

def open_prefix(value,ad,own,packets):
    doc=value['public']
    p.endpoint(own)
    b.need(own['signer']==doc['buyer'],'field_visitor')
    seller=listing(value,ad,False)['endpoint']
    rows=[]
    for i,packet in enumerate(packets):
        card=own if x.SENDERS[i]=='buyer' else seller
        rows.append(p.verify(card,x.PURPOSE+x.KINDS[i],unpack(packet)))
    x.validate(context(doc),p.digest(ad),doc['scope'],rows)
    o=rows[1]['body'] if len(rows)>=2 else None
    if o:
        adval=ad['value']
        b.need(adval['issued']<o['expires_utc']<=adval['until'],'field_price_window')
    return rows

class NativeDirectory(home_discovery.Discovery):
    """MR01-only entry. The immutable source pin of the private build covers its profile."""
    def settings(self):
        cfg=deployment(station.APPROVED)
        return field.validate(cfg['directory'])

class Channel:
    def __init__(self,domains):
        self.d=domains
        self.path=domains.home.folder/'domain-visitor'

    def settings(self):
        from config import pilot_genesis as g
        build=self.d.build
        pins=json.loads(build.manifest_bytes)['pins']
        for name in ('app/pb47_station.py','app/pb47.py'):
            raw=g.read(build.code_root,name,131072)
            b.need(p.ident.sha(raw)==pins[name] and
                   (name!='app/pb47.py' or pins[name]==x.PIN),'field_build_pin')
        b.need(self.d.profile=='ordinary','field_ordinary')
        if station.APPROVED is None:return None
        return deployment(station.APPROVED)

    def permit(self):
        return unpack(p.ident.read(self.d.home.folder/'MR01-admission.json'))

    def verify_search(self,expected):
        cfg=self.settings()
        b.need(cfg and cfg.get('transport')==PAIR_HTTPS,'field_pair_route')
        now=check(cfg,self.permit(),self.d.card(),self.d.owner())
        b.need(p.raw(now)==p.raw(expected) and time.time()<self.d.lease(),'field_pair_session')
        return cfg

    def pair_search(self,expected):
        # Same HTTPS origin, two independent signed identities. No actor header,
        # customer history, or direct connection to another participant.
        valid=lambda:self.verify_search(expected)
        cfg=valid()
        card=cfg['directory']['card']
        operation='DOMAIN_SEARCH'
        directory=NativeDirectory(self.d)
        for words in ([],WORDS):
            query=search_data(expected) if words else dict(terms=[])
            body=dict(version=p.VERSION,operation=operation,nonce=secrets.token_hex(32),data=query)
            data=p.raw(body)
            start=time.time_ns()
            code,media,raw=self.transfer(valid,'POST',endpoint.BASE+'directory',
                {'Content-Type':'application/json','Content-Length':str(len(data))},data)
            b.need(code==200 and media=='application/json','field_pair_search')
            reply=unpack(raw)
            span=dict(operation=operation,request=body,reply=reply,signer=card['signer'],
                      started_ns=start,ended_ns=time.time_ns())
            v=reply['value']
            p.shape(v,'nonce request_sha256 received_ns finished_ns result')
            b.need(type(v['received_ns']) is type(v['finished_ns']) is int and
                v['received_ns']<=v['finished_ns'],'field_pair_reply')
            b.need(valid()==cfg,'field_pair_changed')
            if not words:
                b.need(not terms.search(card,[],span),'field_pair_identity')
                challenge=directory.record('PB47_SOURCE',directory=p.digest(card),binding=expected['comparison_sha256'],proof=span)
            else:
                ad=discovery(expected,card,span,True)
                rows=reply['value']['result']['advertisements']
                directory.record('PB47_SEARCH',scope=challenge['id'],binding=expected['comparison_sha256'],
                                 proof=span,matches=[p.digest(row) for row in rows],selected=p.digest(ad))
                return span

    def search(self,value):
        cfg=self.settings()
        if cfg and cfg.get('transport')==PAIR_HTTPS:
            return self.pair_search(value)
        directory=NativeDirectory(self.d)
        event=directory.first('browse',dict(words=WORDS,quantity=search_data(value)['quantity']))
        b.need(event['kind']=='SEARCH','field_no_search')
        grant=directory.source(event['scope'],'SEARCH')
        ad=discovery(value,grant['card'],event['proof'],True)
        rows=event['proof']['reply']['value']['result']['advertisements']
        b.need(event['matches']==[p.digest(row) for row in rows] and directory.origin(grant,ad['value']['endpoint']),
               'field_directory_source')
        return event['proof']

    def sign(self,kind,frame):
        b.need(kind in ('QUOTE_REQUEST','HOLD_ONE_SLOT','READ_ORIGINAL'),'field_buyer_kind')
        return p.raw(p.sign(self.path,x.PURPOSE+kind,frame))

    def authorize(self,s,mode):
        cfg=self.settings()
        b.need(cfg and p.raw(self.permit())==p.raw(s['permit']),'field_permit_changed')
        b.need(p.digest(self.d.owner())==s['owner'] and self.d.card()['signer']==s['visitor']['signer'],
               'field_owner_changed')
        value=check(cfg,s['permit'],s['visitor'],self.d.owner(),mode)
        if mode=='NEW':
            listing(value,s['ad'],True)
            if len(s['packets'])>=2:
                b.need(time.time()<s['packets'][1]['value']['body']['expires_utc'],'field_quote_expired')
            if 'decision' in s:b.need(time.time()<s['decision']['until'],'field_review_expired')
        return cfg

    def request(self,s,method,path,headers,body):
        kind=path.removeprefix(endpoint.BASE)
        b.need(path==endpoint.BASE+kind and (method,kind) in
               (('PUT','QUOTE_REQUEST'),('GET','QUOTE'),('PUT','HOLD_ONE_SLOT'),
                ('PUT','READ_ORIGINAL'),('GET','SLOT_HELD')),'field_client_direction')
        mode='READ' if kind in ('READ_ORIGINAL','SLOT_HELD') else 'NEW'
        return self.transfer(lambda:self.authorize(s,mode),method,path,headers,body)

    def transfer(self,valid,method,path,headers,body):
        cfg=valid()
        # This route must terminate at the reviewed, mutually authenticated
        # training service. No redirects, proxy, cookies, or provider session.
        card=cfg['route']
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        ctx.load_verify_locations(cadata=card['certificate'])
        ctx.load_cert_chain(self.path/'tls_certificate.pem',self.path/'private'/'tls_key.pem')
        port=443 if cfg.get('transport')==PAIR_HTTPS else card['port']
        conn=http.client.HTTPSConnection(cfg['delivery'],port,context=ctx,timeout=8)
        try:
            conn.connect()
            b.need(p.ident.sha(conn.sock.getpeercert(binary_form=True))==card['signer'],'field_peer')
            b.need(cfg==valid(),'field_recheck')
            conn.auto_open=0
            conn.request(method,path,body=body,headers=headers)
            response=conn.getresponse()
            media=response.headers.get_content_type()
            data=response.read(endpoint.LIMIT+1)
            b.need(len(data)<=endpoint.LIMIT,'field_response_size')
            return response.status,media,data
        finally:conn.close()
