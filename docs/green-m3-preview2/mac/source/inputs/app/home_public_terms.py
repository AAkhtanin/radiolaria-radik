"""Read-only terms, independent supplier attributes and bounded buyer judgement."""
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import public_documents as p, home_domain_package as pkg, home_domain_wire as wire

PURPOSE='domain.public_terms.v01'
ALL_IN_PURPOSE='domain.public_terms.v02'
ALL_IN='ALL_IN_AT_PICKUP'
ATTRIBUTE='green.supplier_attribute.v01'


def fixed_quantity(descriptor):
    """The signed price covers the default quantity. Multi-unit quotes require a fixed lot."""
    n=pkg.integer(descriptor['default'],1,1440)
    if n!=1:
        p.require(pkg.integer(descriptor['minimum'],1,1440)==n==pkg.integer(descriptor['maximum'],1,1440),
                  'public_fixed_offer')
    return n


def terms(value,*,quantity=1):
    fields='unit price_minor currency delivery quantity'
    if type(value) is dict and 'basis' in value:
        p.require(value['basis']==ALL_IN,'public_terms_contract')
        fields+=' basis'
    p.shape(value,fields)
    p.require(value['currency']=='GAME_EUR' and value['delivery']=='local_pickup'
              and value['unit']==p.label(value['unit'],32)
              and pkg.integer(value['quantity'],1,1440)==pkg.integer(quantity,1,1440),
              'public_terms_contract')
    pkg.integer(value['price_minor'],1,100000)
    return value


def rule(value):
    p.shape(value,'profile product unit quantity ceiling_minor currency delivery issuer attribute')
    p.require(value['profile']=='green.read_policy.v01' and value['product']==p.label(value['product'],80)
              and value['attribute']==p.label(value['attribute'],64),'public_terms_policy')
    p.digest_format(value['issuer'])
    terms(dict(unit=value['unit'],price_minor=value['ceiling_minor'],currency=value['currency'],
               delivery=value['delivery'],quantity=value['quantity']))
    return value


def attribute(doc,subject,at):
    p.shape(doc,'value signature')
    v=doc['value']
    p.shape(v,'schema issuer subject attribute issued until')
    p.digest_format(v['issuer'])
    p.require(v['schema']==ATTRIBUTE and v['subject']==subject and v['attribute']==p.label(v['attribute'],64)
              and type(v['issued']) is type(v['until']) is int and v['issued']<=at<v['until']<=v['issued']+86400
              and type(doc['signature']) is str and re.fullmatch('[0-9a-f]{128}',doc['signature']),
              'public_attribute_scope')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(v['issuer'])).verify(
            bytes.fromhex(doc['signature']),p.raw(v))
    except InvalidSignature as exc:
        raise ValueError('public_attribute_signature') from exc
    return v


def subject(listing,contract,source,data_hash,available):
    v=p.advertisement(listing)
    return dict(schema=ALL_IN_PURPOSE if 'basis' in contract else PURPOSE,issuer=v['endpoint']['signer'],listing=p.digest(listing),revision=v['revision'],
                owner=v['owner'],package=v['descriptor']['package_sha256'],inventory=data_hash,
                product=source['label'],item=source['item'],available=available,
                terms=terms(contract,quantity=fixed_quantity(v['descriptor'])),
                issued=v['issued'],until=v['until'])


def check_response(listing,visitor,ask,bundle,policy,at,*,live=True):
    """The enclosing TLS reply binds this bundle, including its stable document, to this read."""
    rule(policy)
    return _checked(listing,visitor,ask,bundle,policy,at,live)


def first_read(listing,visitor,ask,bundle,at,*,live=True):
    """Verify the complete public answer. No procurement classification is requested."""
    return _checked(listing,visitor,ask,bundle,None,at,live)


def _checked(listing,visitor,ask,bundle,policy,at,live):
    p.shape(bundle,'offer document credential')
    ad=p.advertisement(listing,current=live)
    card=ad['endpoint']
    p.require(ad['descriptor']['reserve'] is None and ad['issued']<=at<ad['until'],'public_terms_window')
    answer=wire.offer(visitor,ask,listing,bundle['offer'],current=live)
    purpose=bundle['document']['purpose']
    p.require(purpose==PURPOSE or (purpose==ALL_IN_PURPOSE and policy is None
              and bundle['credential'] is None),'public_terms_read_only')
    s=p.verify(card,purpose,bundle['document'])
    p.shape(s,'schema issuer listing revision owner package inventory product item available terms issued until')
    quantity=fixed_quantity(ad['descriptor'])
    p.require(quantity==1 or (policy is None and card['port']==38565),'public_fixed_offer')
    contract=terms(s['terms'],quantity=quantity)
    result=answer['document']
    p.shape(result,'item label available eligible')
    pkg.integer(s['available'],0,1000)
    p.require(type(s['revision']) is type(s['issued']) is type(s['until']) is int and
              type(result['available']) is type(result['eligible']) is int and
              s['schema']==purpose==(ALL_IN_PURPOSE if 'basis' in contract else PURPOSE) and s['listing']==p.digest(listing)==answer['listing']
              and s['issuer']==card['signer']==answer['issuer'] and s['owner']==ad['owner']
              and s['package']==answer['package_sha256'] and s['inventory']==answer['owner_data_sha256']
              and s['issued']==ad['issued']<=answer['issued']<=at and s['until']==ad['until']
              and s['revision']==ad['revision'] and s['item']==result['item']==p.label(s['item'],40)
              and s['product']==result['label']==p.label(s['product'],80)
              and s['available']==result['available'] and result['eligible']==(quantity if s['available']>=quantity else 0)
              and ask['value']['quantity']==contract['quantity'],'public_terms_binding')
    verdict=dict(document=p.digest(bundle['document']),seller=card['signer'],signature='VERIFIED',
                 admitted=False,applicable=None,action=False)
    if policy is None:
        return dict(verdict,reason='PUBLIC_INFORMATION_ONLY')
    if not bundle['credential']:
        return dict(verdict,reason='ATTRIBUTE_REQUIRED')
    att=attribute(bundle['credential'],card['signer'],at)
    if att['issuer']!=policy['issuer'] or att['attribute']!=policy['attribute']:
        return dict(verdict,reason='SUPPLIER_NOT_ELIGIBLE')
    applies=(policy['product'].casefold()==s['product'].casefold() and
             all(policy[k]==contract[k] for k in ('unit','quantity','currency','delivery')) and
             contract['price_minor']<=policy['ceiling_minor'] and s['available']>=contract['quantity'])
    return dict(verdict,admitted=True,applicable=applies,reason='FITS' if applies else 'OUTSIDE_RULE')


def reply(card,operation,data,span):
    """Recheck exact caller and signed return when opening immutable local records."""
    request=span['request']
    p.shape(request,'version operation nonce data')
    p.digest_format(request['nonce'])
    value=p.verify(card,'reply.'+operation,span['reply'])
    p.shape(value,'nonce request_sha256 received_ns finished_ns result')
    p.require(span['operation']==request['operation']==operation and span['signer']==card['signer']
              and p.raw(request['data'])==p.raw(data) and request['version']==p.VERSION and request['nonce']==value['nonce']
              and type(value['received_ns']) is type(value['finished_ns']) is int
              and value['received_ns']<=value['finished_ns']
              and value['request_sha256']==p.digest(request),'public_document_origin')
    return value['result']


def search(card,words,span,*,live=True,quantity=None):
    if quantity is not None:
        from . import lot_reader
        return lot_reader.read(card,words,quantity,span,live=live)
    result=reply(card,'DOMAIN_SEARCH',dict(terms=words),span)
    p.shape(result,'advertisements resolution')
    rows=result['advertisements']
    p.require(type(rows) is list and len(rows)<=32 and
              result['resolution']['records']==['offer:'+p.digest(row) for row in rows],
              'public_directory_candidates')
    signers=set()
    for row in rows:
        ad=p.advertisement(row,current=live)
        p.require(ad['capability']==p.DOMAIN_CAPABILITY and set(ad['terms']).intersection(words)
                  and ad['endpoint']['signer'] not in signers and ad['endpoint']['signer']!=card['signer'],
                  'public_directory_candidates')
        signers.add(ad['endpoint']['signer'])
    return rows
