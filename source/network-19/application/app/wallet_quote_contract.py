"""One exact quote-bound training cart, with the legacy wallet kept distinct."""
import re
import time

from . import checkout_protocol as payment, network08_menu
from .wallet_contract import anchor, CURRENCY, CAPABILITY, LOOKUP, use_key, HEADER_FIELDS, CHALLENGE_FIELDS

c=payment.c
PROFILE=network08_menu.WALLET_QUOTE
MODE='green.local_wallet_quote_cart.v02'
TARIFF_MANDATE='green.local_wallet_quote_cart_mandate.v03'
WIRE='green.local_wallet_quote_checkout.v02'
PRICE=6700
LINES=(
    ('lemonade',4,250,1000),
    ('mushroom',4,1425,5700),
)
MANIFEST=c.sha(dict(profile=MODE,bank=payment.BANK_ROOT,customer=payment.CUSTOMER,
                    merchant=payment.PIZZERIA,cart=LINES,currency=CURRENCY,amount_minor=PRICE))
QUOTE=('task','result_id','result_sha256','price_work_ref','price_work_sha256','offer_body_sha256',
       'issuer','issuer_key','world','revision','amount_minor','cart_sha256','priced_at')
MANDATE=('version','mandate_id','wallet_root','world','build','bank_root','bank_anchor',
         'customer_anchor','merchant','currency','amount_minor','cart','cart_sha256','quote',
         'uses','issued_at','valid_until')


def lines():
    return [dict(zip(('item','quantity','unit_price_minor','amount_minor'),row,strict=True)) for row in LINES]


def checked_quote(value, config):
    c.shape(value,QUOTE)
    for field in ('result_sha256','price_work_sha256','offer_body_sha256','cart_sha256'):
        c.hash_value(value[field])
    c.require(re.fullmatch('radik-task:[0-9a-f]{32}',value['task'])
        and re.fullmatch('green-file-result:[0-9a-f]{64}',value['result_id'])
        and value['issuer']==payment.PIZZERIA
        and value['issuer_key']==config['peers']['pizzeria']['public_keys']['key_ids'][0]
        and value['world']==config['run_id'] and value['revision']==2
        and value['amount_minor']==PRICE and value['cart_sha256']==c.sha(lines())
        and type(value['priced_at']) is int and value['priced_at']<=int(time.time()),'wallet_quote_exact_accepted_subject')
    c.ref(value['price_work_ref'])


def validate_mandate(envelope, owner_keys, context, *, current=True, now=None):
    value=c.verify(envelope,owner_keys,'WALLET_QUOTE_OWNER_MANDATE',MANIFEST)
    tariff_bound='tariff' in value
    c.shape(value,(*MANDATE,'tariff') if tariff_bound else MANDATE)
    if tariff_bound:c.hash_value(value['tariff'])
    elif current:raise ValueError('tariff_mandate_required')
    checked_quote(value['quote'],context.config)
    c.require(value['version']==(TARIFF_MANDATE if tariff_bound else MODE) and value['mandate_id']=='mandate:'+c.sha({k:v for k,v in value.items() if k!='mandate_id'})
        and (value['world'],value['build'])==(context.config['run_id'],context.config['source_build'])
        and (value['wallet_root'],value['bank_root'],value['merchant'])==(payment.CUSTOMER,payment.BANK_ROOT,payment.PIZZERIA)
        and (value['customer_anchor'],value['bank_anchor'])==(anchor(context,'customer'),anchor(context,'bank'))
        and value['currency']==CURRENCY and value['amount_minor']==PRICE and value['cart']==lines()
        and value['cart_sha256']==value['quote']['cart_sha256']==c.sha(value['cart'])
        and type(value['uses']) is int and value['uses']==1
        and type(value['issued_at']) is int and type(value['valid_until']) is int
        and value['quote']['priced_at']<=value['issued_at']
        and 0<value['valid_until']-value['issued_at']<=2700,'wallet_quote_invalid_owner_mandate')
    if current:
        now=int(time.time()) if now is None else now
        c.require(value['issued_at']<=now<value['valid_until'],'wallet_owner_mandate_expired')
    return value


def validate_terms(mandate,order,*,current=True):
    payment.validate_order(order)
    quote=mandate['quote']
    c.require(payment.is_quote_cart(order) and order['run_id']==mandate['world']
        and (order['payer'],order['payee'],order['bank'])==(payment.CUSTOMER,payment.PIZZERIA,payment.BANK_ROOT)
        and order['lines']==mandate['cart'] and order['cart_sha256']==mandate['cart_sha256']
        and order['source_revision']==quote['revision'] and order['offer_body_sha256']==quote['offer_body_sha256']
        and order['consumed_work_ref']==quote['price_work_ref']
        and order['amount_minor']==mandate['amount_minor'] and order['currency']==mandate['currency'],
        'wallet_quote_order_outside_mandate')
    if current:
        c.require(mandate['issued_at']<=order['confirmed_at']<=int(time.time())<order['valid_until']<=mandate['valid_until'],
                  'wallet_order_authority_expired')


def verify_header(envelope, context, owner_keys, *, current=True):
    value=c.verify(envelope,context.config['peers']['customer']['public_keys'],'WALLET_CUSTOMER_USE',MANIFEST)
    c.shape(value,HEADER_FIELDS)
    mandate=validate_mandate(value['mandate'],owner_keys,context,current=current)
    request=c.verify(value['game_request'],context.config['peers']['customer']['public_keys'],
                     'GAME_REQUEST',payment.POLICY_SHA)
    payment.validate_request(request,bank_key_id=context.config['peers']['bank']['public_keys']['key_ids'][0],
                             now=int(time.time()) if current else request['issued_at'],quote_cart=True)
    order=request['order']
    validate_terms(mandate,order,current=current)
    c.require(value['version']==MODE and value['world']==mandate['world']
        and type(value['use_ordinal']) is int and value['use_ordinal']==1
        and (value['customer'],value['bank'])==(payment.CUSTOMER,payment.BANK_ROOT)
        and request['op']=='POST' and value['order_sha256']==c.sha(order)
        and value['offer']==order['offer_body_sha256'],'wallet_quote_header_binding')
    c.hash_value(value['selection_ref'])
    draft=request['evidence']['draft']
    c.require(draft['work_ref']==quote_ref(mandate) and draft['work_sha256']==mandate['quote']['price_work_sha256'],
              'wallet_quote_work_binding')
    return value,mandate,request


def quote_ref(mandate):
    return mandate['quote']['price_work_ref']


def challenge_value(header,mandate,request,nonce,now,end):
    order=request['order']
    return dict(version=MODE,world=mandate['world'],order_sha256=header['order_sha256'],
        header_sha256=c.sha(header),bank=payment.BANK_ROOT,customer=payment.CUSTOMER,
        mandate_id=mandate['mandate_id'],amount_minor=order['amount_minor'],currency=order['currency'],
        offer_sha256=header['offer'],nonce=nonce,issued_at=now,valid_until=end)


def verify_challenge(envelope,context,header,mandate,request,*,now=None):
    value=c.verify(envelope,context.config['peers']['bank']['public_keys'],'WALLET_BANK_INPUT_REQUEST',MANIFEST)
    c.shape(value,CHALLENGE_FIELDS)
    c.hash_value(value['nonce'])
    now=int(time.time()) if now is None else now
    c.require(type(value['issued_at']) is int and type(value['valid_until']) is int
        and value['issued_at']<=now<value['valid_until']<=min(value['issued_at']+60,request['deadline'],
            request['order']['valid_until'],mandate['valid_until'])
        and value==challenge_value(header,mandate,request,value['nonce'],value['issued_at'],value['valid_until']),
        'wallet_quote_bank_input_request_binding')
    return value
