"""MR01 buyer. Closed, typed interface between Home and a training directory.
No endpoint supplied by a user, no authoring or fallback to loopback.
"""
import json
import re
import time

from . import pb47 as b, public_documents as p, home_public_terms as terms

PIN='306a2a919f7288851398a8e0460d9ba0175042c7bb0c969933f6ad48feb8be3e'
WORDS=p.words(b.SERVICE)
OPS={'QUOTE_REQUEST':'DOMAIN_QUOTE','HOLD_ONE_SLOT':'DOMAIN_RESERVE','READ_ORIGINAL':'DOMAIN_ORIGINAL'}
MARKER='green.pb47.envelope.v1'
CHECKS='approved_exact_terms original_buyer verified_offer within_budget'
SUBJECT='approve_pb47_hold'


def same(left,right):
    return b.raw(left)==b.raw(right)


def ids(*items):
    for v in items:
        b.check_id(v)
    b.need(len(items)==len(set(items)),'pb47_identity_collision')


def binding(run,seller,signer):
    # Proposed signed metadata, one valid directory term. It links the
    # public line to the listing, but does not replace Root admission.
    return b.ref(dict(schema=MARKER,version=b.V,service=b.SERVICE,run=run,
                      seller=seller,signer=signer,body_profile=PIN))


def listing(signed,ready,*,current=True):
    # A compatibility line never supplies a trust anchor. The endpoint is
    # selected only from an independently checked, signed directory span.
    ad=p.advertisement(signed,current=current)
    bits=ready.split(' | ')
    b.need(len(bits)==6 and bits[:2]==['PB47 READY',b.V] and bits[4:]==[p.digest(signed),PIN],
           'pb47_readiness_mismatch')
    run,seller=bits[2:4]
    ids(run,seller)
    desc=ad['descriptor']
    b.need(ad['capability']==p.DOMAIN_CAPABILITY and ad['owner']==seller
           and binding(run,seller,ad['endpoint']['signer']) in ad['terms']
           and set(WORDS).issubset(ad['terms']) and desc['label']==b.SERVICE
           and desc['input']=='green.domain.pb_reprint.v01'
           and desc['result']=='green.domain.pb_quote.v01'
           and desc['reserve']=='green.domain.reservation.v01'
           and desc['minimum']<=24<=desc['maximum'],'pb47_wrong_service')
    return run,seller


def select(card,span,ready):
    rows=terms.search(card,WORDS,span)
    b.need(len(rows)==1,'pb47_no_unique_offer')
    row=rows[0]
    b.need(row['value']['endpoint']['signer']!=card['signer'],'pb47_wrong_endpoint')
    listing(row,ready)
    return row


def packet(s,body):
    return dict(schema=MARKER,listing=p.digest(s['ad']),revision=s['ad']['value']['revision'],
                case=s['case'],buyer_signer=s['visitor']['signer'],seller_signer=s['ad']['value']['endpoint']['signer'],
                body=body)


def verified(s,kind,signed,expected):
    card=s['ad']['value']['endpoint']
    got=p.verify(card,MARKER+'.'+kind,signed)
    b.need(same(got,packet(s,expected)),'pb47_document_mismatch')
    return got['body']


def offer(s,signed,*,current=True):
    run,seller=listing(s['ad'],s['ready'],current=current)
    ids(run,s['buyer'],seller)
    req=b.inquiry(b.base(run,s['buyer'],seller))
    b.need(same(req,s['q']) and s['visitor']['signer']!=s['ad']['value']['endpoint']['signer'],
           'pb47_wrong_inquiry')
    doc=signed['value']['body']
    o=verified(s,'QUOTE',signed,b.quote(req,doc['total_minor'],doc['expires_utc']))
    ad=s['ad']['value']
    b.need(ad['issued']<o['expires_utc']<=ad['until'] and (not current or time.time()<o['expires_utc']),
           'pb47_quote_expired')
    return o


def receipt(s,response):
    # A fresh signed read reply must carry the exact original signed result.
    # The original can outlive the quote. A new hold cannot.
    o=offer(s,s['quote'],current=False)
    w=b.commit(s['q'],o,s['operation'])
    b.need(same(w,s['w']) and same(b.read(w),s['r']),'pb47_original_command')
    p.shape(response,'original acknowledgement')
    signed=response['original']
    rid=signed['value']['body']['receipt']
    ids(w['run'],w['buyer'],w['seller'],w['operation'],rid)
    value=verified(s,'SLOT_HELD',signed,b.result(w,rid))
    ack=dict(read=b.ref(s['r']),attempt=s['read_attempt'],original=p.digest(signed))
    verified(s,'READ_REPLY',response['acknowledgement'],ack)
    return value


def review_shape(material,checks):
    base='owner installation build issued until case listing operation quote total_minor currency units choice'
    fields='command_sha256 comparison_sha256 hold_attempt scope'
    if any(key in material for key in fields.split()):
        p.shape(material,base+' '+fields)
        for name in ('command_sha256','comparison_sha256','scope'):p.digest_format(material[name])
        ids(material['case'],material['operation'],material['hold_attempt'])
        b.need(re.fullmatch('[a-f0-9]{32}',material['hold_attempt']) and
               material['total_minor']==9720,'field_exact_order')
    else:p.shape(material,base)
    for k in ('listing','quote','build'):p.digest_format(material[k])
    ids(material['case'],material['operation'])
    b.need(type(material['units']) is int and material['units']==24
           and type(material['issued']) is type(material['until']) is int
           and material['issued']<=time.time()<material['until']
           and b.amount(material['total_minor'])<=10000 and material['currency']==b.CURRENCY
           and material['choice']=='HOLD_ONE_SLOT' and same(checks,dict.fromkeys(CHECKS.split(),True)),
           'pb47_approval_terms')


def check_decision(m,review):
    root='root:green:installation:'+m['installation']
    data,r=review['input'],review['result']
    packet=data['root_review_packet']
    claims=packet['synthesis_proposal']['normalized_claims']
    key=p.digest(m)
    b.need(len(claims)==1 and claims[0]['subject']==claims[0]['predicate']==SUBJECT and
           claims[0]['claim_id']=='candidate:'+key and same(claims[0]['object_or_value'],m)
           and sorted(packet['required_validator_ids'])==sorted(CHECKS.split())
           and data['post_vv_bundle']['post_vv_passed'] is True
           and data['permission_state']['permission_ref'] is None
           and data['decision_input_id']==r['decision_input_id']
           and r['effect_requested'] is False and r['permission_created'] is False
           and r['decision']=='ACCEPT' and r['target_root_id']==data['target_root_id']==root
           and r['selected_candidate_id']=='candidate:'+key
           and r['transaction_id']==data['transaction_id']=='transaction:'+key,'pb47_owner_decision')


class Field:
    def __init__(self,domains):
        self.d=domains
        self.discovery=domains.discovery

    def inspect(self):
        from . import field_profile as f
        try:
            info=self.discovery.settings()
        except (ValueError,TypeError,KeyError,OSError) as error:
            from config import pilot_genesis as g
            build=self.d.build
            name='support/training_directory.json'
            raw=g.read(build.code_root,name,16384)
            if (self.d.profile=='ordinary' and p.ident.sha(raw)==json.loads(build.manifest_bytes)['pins'][name]
                    and raw==b'{}'):
                return 'NO_PINNED_TRAINING_PROFILE'
            return 'PROFILE_NOT_ADMITTED'
        if (self.d.profile!='ordinary' or info.get('profile')!=f.VERSION or info.get('mode')!='FIELD'):
            return 'NO_EXTERNAL_TRAINING_SCOPE'
        f.validate(info)
        return None

    def search(self,ready):
        b.need(not self.inspect(),'pb47_not_available')
        event=self.discovery.first('browse',dict(words=WORDS))
        b.need(event['kind']=='SEARCH','pb47_directory_unverified')
        grant=self.discovery.source(event['scope'],'SEARCH')
        signed=select(grant['card'],event['proof'],ready)
        b.need(event['matches']==[p.digest(signed)],'pb47_search_changed')
        return signed,event['id']

    def scope(self,s,reading=False):
        # Use only the release route. Current FIELD permits discovery and
        # quotes but not these two additional operations. Never map to a
        # different service to obtain a side effect.
        from . import field_profile as f
        b.need(not self.inspect(),'pb47_route_missing')
        event=self.discovery.get(s['search'],'SEARCH')
        if reading:
            grant=self.discovery.get(event['scope'],'SOURCE')
            b.need(self.discovery.origin(grant,s['ad']['value']['endpoint']),'pb47_origin')
            profile=self.discovery.settings()
            b.need(profile['card']==grant['card'],'pb47_directory_changed')
        else:
            grant=self.discovery.source(event['scope'],'SEARCH')
            profile=self.discovery.route_for(grant)
        rows=terms.search(grant['card'],WORDS,event['proof'],live=not reading)
        b.need(same(rows,[s['ad']]),'pb47_directory_changed')
        listing(s['ad'],s['ready'],current=not reading)
        for op in ([OPS['READ_ORIGINAL']] if reading else OPS.values()):
            try:
                f.destination(profile,s['ad']['value']['endpoint'],op)
            except ValueError as error:
                raise ValueError('public_training_route') from error
        return profile

    def exchange(self,s,body):
        kind=body['kind']
        profile=self.scope(s,kind=='READ_ORIGINAL')
        fields=packet(s,body)
        if kind=='READ_ORIGINAL':
            fields['attempt']=s['read_attempt']
        elif kind=='HOLD_ONE_SLOT':
            check_decision(s['decision'],s['review'])
            b.need(time.time()<s['decision']['until'],'pb47_approval_expired')
        card=s['visitor']
        signed=p.sign(self.d.home.folder/'domain-visitor',MARKER+'.'+kind,fields)
        b.need(same(p.verify(card,MARKER+'.'+kind,signed),fields),'pb47_visitor_changed')
        data=dict(card=card,document=signed)
        peer=s['ad']['value']['endpoint']
        result,span=p.request(peer,OPS[kind],data,profile=profile)
        b.need(same(result,terms.reply(peer,OPS[kind],data,span)),'pb47_transport_reply')
        return result,span
