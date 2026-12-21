"""A read-only v01 domain descriptor over the existing public directory wire."""
import json
import secrets
from . import home_terms_logic as logic, public_documents as p

INPUT='green.domain.terms_request.v01'
RESULT={r:'green.domain.terms_'+r+'.v01' for r in logic.ROLES}
TAG='publictermsvone'
READ='TERMS_READ'
ASK='visitor.contract.v01'
REPLY='owner.contract.v01'


def listing(ad,role,current=True):
    v=p.advertisement(ad,current=current)
    desc=v['descriptor']
    p.require(v['capability']==p.DOMAIN_CAPABILITY and TAG in v['terms'] and
              desc['input']==INPUT and desc['result']==RESULT[role] and desc['reserve'] is None and
              desc['minimum']==desc['default']==desc['maximum']==1,'terms_listing')
    return v


def select(result,text,current=True):
    p.shape(result,'advertisements resolution')
    ads=result['advertisements']
    records=result['resolution']['records']
    p.require(type(ads) is list and len(ads)<=32 and records==['offer:'+p.digest(a) for a in ads]
              and len(records)==len(set(records)),'terms_resolution')
    p.digest_format(result['resolution']['report_sha256'])
    matches={}
    words=set(p.words(text))-{TAG}
    for ad in ads:
        v=p.advertisement(ad,current=current)
        p.require(v['capability']==p.DOMAIN_CAPABILITY and TAG in v['terms'],'terms_search')
        desc=v['descriptor']
        if not words.intersection(v['terms']) or desc['input']!=INPUT:
            continue
        role=next((k for k,r in RESULT.items() if desc['result']==r),None)
        p.require(role and role not in matches,'terms_ambiguous_service')
        listing(ad,role,current)
        matches[role]=ad
    p.require(len(matches)==2,'terms_missing_service')
    cards=[a['value']['endpoint'] for a in matches.values()]
    p.require(len({c['signer'] for c in cards})==2 and
              len({p.endpoint(c).public_key().public_numbers().n for c in cards})==2,
              'terms_independent_issuers')
    return matches


def query(store,card,ad,role,case):
    v=listing(ad,role)
    value=dict(case=case,nonce=secrets.token_hex(32),listing=p.digest(ad),visitor=card['signer'],
               issuer=v['endpoint']['signer'],role=role,revision=v['revision'])
    return dict(card=card,request=p.sign(store,ASK,value))


def checked_request(data,ad,role,case,current=True):
    p.shape(data,'card request')
    q=p.verify(data['card'],ASK,data['request'])
    v=listing(ad,role,current)
    p.shape(q,'case nonce listing visitor issuer role revision')
    p.digest_format(q['nonce'])
    p.digest_format(case)
    p.require(q['case']==case and q['listing']==p.digest(ad) and q['role']==role and
              q['visitor']==data['card']['signer'] and q['issuer']==v['endpoint']['signer'] and
              type(q['revision']) is int and q['revision']==v['revision'],'terms_original_request')
    return q


def consume(result,data,ad,role,case,current=True):
    q=checked_request(data,ad,role,case,current)
    v=ad['value']
    p.shape(result,'offer')
    offer=p.verify(v['endpoint'],REPLY,result['offer'])
    p.shape(offer,'request_sha256 issuer document')
    p.require(offer['request_sha256']==p.digest(data['request']) and offer['issuer']==q['issuer'],
              'terms_foreign_return')
    doc=logic.validate(offer['document'])
    p.require(doc['role']==role and doc['revision']==v['revision'] and
              p.digest(doc)==v['descriptor']['package_sha256'],'terms_document_binding')
    return doc


class Publisher:
    """One public snapshot per independently running consenting owner."""
    def __init__(self,code,store,policy):
        p.shape(policy,'owner aliases document issued until allow_read')
        p.require(policy['allow_read'] is True,'public_read_not_granted')
        self.raw=p.raw(policy)
        doc=logic.validate(policy['document'])
        role=doc['role']
        self.listener=p.Listener(store,'pizzeria',self.serve,code)
        terms=sorted({TAG,*policy['aliases']})
        descriptor=dict(package_sha256=p.digest(doc),input=INPUT,result=RESULT[role],reserve=None,
                        label='Public service terms',minimum=1,maximum=1,default=1)
        body=dict(capability=p.DOMAIN_CAPABILITY,policy=p.digest(policy),owner=policy['owner'],
                  endpoint=self.listener.card,terms=terms,revision=doc['revision'],issued=policy['issued'],
                  until=policy['until'],descriptor=descriptor)
        self.ad=p.sign(store,'owner.public_listing',body)
        listing(self.ad,role)
        self.open=False

    def publish(self,directory):
        self.listener.start()
        self.open=True
        result,span=p.request(directory,'PUBLISH',dict(ad=self.ad))
        p.require(result['advertisement']==p.digest(self.ad) and result['decision'],'terms_publication')
        return span

    def serve(self,op,data):
        p.require(op==READ and self.open,'public_read_not_granted')
        source=json.loads(self.raw)
        doc=source['document']
        v=listing(self.ad,doc['role'])
        p.require(p.digest(source)==v['policy'] and source['allow_read'] is True,'public_read_not_granted')
        checked_request(data,self.ad,doc['role'],data['request']['value']['case'])
        body=dict(request_sha256=p.digest(data['request']),issuer=self.listener.card['signer'],document=doc)
        return dict(offer=p.sign(self.listener.store,REPLY,body))

    def close(self):
        self.open=False
        self.listener.close()
