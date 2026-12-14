"""Portable public evidence for one bag at local pickup. No signing keys or bearer authority."""
import re

from . import public_documents as p, home_public_terms as terms
from .kitchen_stock import BAG

ADDRESS='pickup.receiver.v01'
APPROVAL='pickup.purchase_terms.v01'
TRANSFER='pickup.handoff.v01'
PERMIT='pickup.cook_scope.v01'
OBSERVE='pickup.observation.v01'
REVOKE='pickup.revoke.v01'
RECEIPT='pickup.disposition.v01'
ACTIONS=['ACCEPT','REFUSE']


def same(left,right):
    return p.raw(left)==p.raw(right)


def text(value,size=180):
    p.require(p.label(value,size)==value,'public_pickup_text')
    return value


def batch(value):
    p.require(type(value) is str and re.fullmatch('[A-Z0-9][A-Z0-9_-]{1,31}',value),'public_pickup_lot')
    return value


def identity(actor):
    p.shape(actor,'owner installation build')
    p.digest_format(actor['build'])
    for k in ('owner','installation'):
        text(actor[k],128)
    return actor


def reviewed(card,kind,record):
    p.shape(record,'statement review')
    value=p.verify(card,kind,record['statement'])
    p.shape(value,'material decision root_sha256')
    m=value['material']
    r=record['review']
    p.require(value['root_sha256']==p.digest(r),'public_pickup_review')
    result=r['result']
    root='root:green:installation:'+m['installation']
    p.require(result['decision']=='ACCEPT' and not result['permission_created']
              and result['target_root_id']==root==r['input']['target_root_id']
              and result['decision_id']==value['decision']
              and result['transaction_id']==r['input']['transaction_id']=='transaction:'+p.digest(m)
              and result['selected_candidate_id']=='candidate:'+p.digest(m),'public_pickup_review')
    identity({k:m[k] for k in ('owner','installation','build')})
    p.require(type(m['issued']) is type(m['until']) is int and m['issued']<m['until'],'public_pickup_window')
    return m


def receiver(value):
    p.shape(value,'card address')
    m=reviewed(value['card'],ADDRESS,value['address'])
    p.shape(m,'owner installation build issued until signer profile')
    p.require(m['signer']==value['card']['signer'] and m['profile']==BAG['version'],'public_pickup_recipient')
    return m


def quote(v):
    p.shape(v,'listing data response rule read')
    p.digest_format(v['read'])
    ad=p.advertisement(v['listing'],current=False)
    buyer=v['data']['card']
    c=terms.reply(ad['endpoint'],'DOMAIN_QUOTE',v['data'],v['response'])
    at=v['response']['ended_ns']//10**9
    verdict=terms.check_response(v['listing'],buyer,v['data']['request'],c,v['rule'],at,live=False)
    doc=c['document']['value']
    p.require(verdict['reason']=='FITS' and verdict['action'] is False
              and doc['product']==BAG['product'] and doc['terms']['unit']==BAG['unit']
              and doc['terms']['quantity']==1 and doc['terms']['delivery']=='local_pickup','public_pickup_terms')
    return c,doc,ad['endpoint'],buyer


def fields(v,lot):
    c,doc,seller,buyer=quote(v['quote'])
    kitchen=v['receiver']['card']
    p.require(len({seller['signer'],buyer['signer'],kitchen['signer']})==3,'public_pickup_independent_keys')
    return dict(lot=batch(lot),recipient=kitchen['signer'],seller=seller['signer'],buyer=buyer['signer'],
                product=doc['product'],item=doc['item'],quantity=1,unit=doc['terms']['unit'],
                document=p.digest(c['document']),terms=doc['terms'],rule=p.digest(v['quote']['rule']),
                ceiling_minor=v['quote']['rule']['ceiling_minor'],quote=p.digest(v['quote']),
                receiver=p.digest(v['receiver']))


def pack(ordered):
    p.shape(ordered,'quote receiver approval')
    address=receiver(ordered['receiver'])
    v=ordered['quote']
    c,doc,seller,buyer=quote(v)
    m=reviewed(buyer,APPROVAL,ordered['approval'])
    details=fields(ordered,m['lot'])
    p.shape(m,'owner installation build issued until '+' '.join(details))
    p.require(same({k:m[k] for k in details},details) and address['installation']!=m['installation']
              and max(address['issued'],c['offer']['value']['issued'],v['response']['ended_ns']//10**9)<=m['issued']
              and m['until']<=min(address['until'],doc['until'],c['credential']['value']['until']),
              'public_pickup_approval')
    return m,details


def handoff_fields(ordered,details):
    return dict(details,approval=p.digest(ordered['approval']),
                transfer=p.digest(dict(seller=details['seller'],lot=details['lot'],recipient=details['recipient'],
                                       approval=p.digest(ordered['approval']))))


def inspect(packet):
    p.shape(packet,'order handoff')
    order=packet['order']
    m,details=pack(order)
    sender=order['quote']['listing']['value']['endpoint']
    sent=reviewed(sender,TRANSFER,packet['handoff'])
    expected=handoff_fields(order,details)
    p.shape(sent,'owner installation build issued until '+' '.join(expected))
    p.require(same({k:sent[k] for k in expected},expected)
              and len({sent['installation'],m['installation'],receiver(order['receiver'])['installation']})==3
              and m['issued']<=sent['issued']<m['until'] and sent['until']<=sent['issued']+7200,
              'public_pickup_transfer')
    return sent


def decision_id(t):
    return p.digest(dict(recipient=t['recipient'],transfer=t['transfer']))
