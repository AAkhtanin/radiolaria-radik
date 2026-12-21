"""Public receipts for the typed Home domain profile."""
import re
import time

from . import public_documents as p
from . import home_domain_package as pkg

ASK='domain.ask'
OFFER='domain.offer'
ORDER='domain.reserve'
RECEIPT='domain.reservation_receipt'


def identifier(value):
    p.require(type(value) is str and re.fullmatch('[a-f0-9]{32}',value),'public_domain_operation_id')
    return value


def question(card, envelope, ad, *, current=True):
    q=p.verify(card,ASK,envelope)
    target=p.advertisement(ad,current=current)
    descriptor=target['descriptor']
    p.shape(q,'case target listing quantity until')
    identifier(q['case'])
    p.require(q['target']==target['endpoint']['signer'] and q['listing']==p.digest(ad) and
              type(q['until']) is int and q['until']==target['until'],'public_domain_question_binding')
    pkg.integer(q['quantity'],descriptor['minimum'],descriptor['maximum'])
    return q


def offer(card, message, ad, reply, *, current=True):
    q=question(card,message,ad,current=current)
    listing=ad['value']
    result=p.verify(listing['endpoint'],OFFER,reply)
    p.shape(result,'case request_sha256 visitor issuer listing package_sha256 owner_data_sha256 issued until result_type document')
    p.require(result['case']==q['case'] and result['request_sha256']==p.digest(message)
              and result['visitor']==card['signer'] and result['issuer']==q['target']
              and result['listing']==q['listing'] and result['until']==q['until']
              and result['package_sha256']==listing['descriptor']['package_sha256']
              and result['result_type']==listing['descriptor']['result']
              and type(result['issued']) is int and listing['issued']<=result['issued']<result['until']
              and (not current or result['issued']<=time.time()<result['until']),'public_domain_offer_binding')
    p.digest_format(result['owner_data_sha256'])
    return result


def order(card,envelope,ad,ask,signed_offer,*,current=True):
    received=offer(card,ask,ad,signed_offer,current=current)
    request=p.verify(card,ORDER,envelope)
    p.shape(request,'operation case target offer_sha256 quantity')
    identifier(request['operation'])
    p.require(request['case']==received['case'] and request['target']==received['issuer']
              and request['offer_sha256']==p.digest(signed_offer) and request['quantity']==ask['value']['quantity']
              and type(request['quantity']) is int and ad['value']['descriptor']['reserve'] is not None,
              'public_domain_reservation_binding')
    return request


def receipt(card,envelope,ad,ask,signed_offer,signed_receipt):
    requested=order(card,envelope,ad,ask,signed_offer,current=False)
    result=p.verify(ad['value']['endpoint'],RECEIPT,signed_receipt)
    p.shape(result,'operation case request_sha256 offer_sha256 visitor issuer status reason item quantity available root_decision')
    p.require(result['operation']==requested['operation'] and result['case']==requested['case']
              and result['request_sha256']==p.digest(envelope) and result['offer_sha256']==p.digest(signed_offer)
              and result['issuer']==requested['target'] and result['visitor']==card['signer']
              and result['quantity']==requested['quantity'] and result['item']==signed_offer['value']['document']['item']
              and ((result['status']=='RESERVED' and result['reason'] is None and result['root_decision'])
                   or (result['status']=='REFUSED' and result['reason']=='INSUFFICIENT_STOCK' and result['root_decision'] is None)),
              'public_domain_receipt_binding')
    pkg.integer(result['available'],0,1000)
    return result


def intent(card,listing,ask,signed_offer):
    """One action name per exact exchange. Callers verify both signatures separately."""
    source=signed_offer['value']
    return p.digest(dict(schema='green.home.one_offer.v02',visitor=card['signer'],
        issuer=source['issuer'],case=source['case'],listing=p.digest(listing),
        revision=listing['value']['revision'],package=source['package_sha256'],
        inventory=source['owner_data_sha256'],question=p.digest(ask),
        offer=p.digest(signed_offer),quantity=ask['value']['quantity']))[:32]
