"""A world-bound, one-use wallet mandate for a verified shared cart."""
import time
from . import network08_menu as menu, wallet_quote_contract as prior, wallet_contract as wallet
from . import checkout_protocol as p, settlement_tariff as tariff

c=p.c
PROFILE=menu.SHARED_SALE
MODE='green.shared_wallet.v01'
WIRE='green.shared_wallet_checkout.v01'
MANIFEST=c.sha(dict(mode=MODE,profile=PROFILE,scope='ONE_SIMULATED_EXACT_CART'))
use_key=wallet.use_key


def validate_mandate(envelope, owner_keys, context, *, current=True, now=None):
    key=context.config['peers']['customer']['public_keys']
    c.require(key==owner_keys and c.keyset(key).root_ids==(p.CUSTOMER,),'shared_wallet_owner')
    value=c.verify(envelope,key,'WALLET_QUOTE_OWNER_MANDATE',MANIFEST)
    c.shape(value,(*prior.MANDATE,'tariff'))
    quote=value['quote']
    c.shape(quote,('proposal','body','revision','work_ref','work_sha256','cart','amount_minor'))
    for digest in (quote['proposal'],quote['body'],quote['work_sha256'],quote['cart'],value['tariff']):
        c.hash_value(digest)
    c.ref(quote['work_ref'])
    c.require((value['world'],value['build'])==(context.config['run_id'],context.config['source_build'])
              and (value['wallet_root'],value['merchant'],value['bank_root'])==(p.CUSTOMER,p.PIZZERIA,p.BANK_ROOT)
              and value['customer_anchor']==c.sha(key)
              and value['bank_anchor']==c.sha(context.config['peers']['bank']['public_keys'])
              and value['version']==MODE and value['currency']=='GAME_EUR' and value['uses']==1
              and value['mandate_id']=='mandate:'+c.sha({k:v for k,v in value.items() if k!='mandate_id'})
              and type(quote['revision']) is int and quote['revision'] in menu.SHARED_MENU_REVISIONS and value['cart_sha256']==c.sha(value['cart'])==quote['cart']
              and p.cart_total(value['cart'])==value['amount_minor']==quote['amount_minor']
              and 1<=value['amount_minor']<=p.QUOTE_CART_POLICY['max_order_amount_minor']
              and type(value['issued_at']) is type(value['valid_until']) is int
              and 0<value['valid_until']-value['issued_at']<=menu.GAME_LIFETIME,'shared_wallet_bound_mandate')
    now=int(time.time()) if now is None else now
    if current:c.require(value['issued_at']<=now<value['valid_until'],'shared_wallet_mandate_expired')
    return value


def validate_terms(mandate,order,*,current=True):
    p.validate_order(order)
    q=mandate['quote']
    c.require(order['version']==p.SHARED_CART_VERSION and order['run_id']==mandate['world']
        and (order['payer'],order['payee'],order['bank'])==(p.CUSTOMER,p.PIZZERIA,p.BANK_ROOT)
        and order['lines']==mandate['cart'] and order['cart_sha256']==q['cart']
        and order['offer_body_sha256']==q['body'] and order['source_revision']==q['revision']
        and order['consumed_work_ref']==q['work_ref'] and order['amount_minor']==q['amount_minor'],
        'shared_wallet_exact_order')
    if current:
        c.require(mandate['issued_at']<=order['confirmed_at']<=int(time.time())<order['valid_until']<=mandate['valid_until'],
                  'shared_wallet_order_expired')


def verify_header(envelope,context,owner_keys,*,current=True):
    header=c.verify(envelope,context.config['peers']['customer']['public_keys'],'WALLET_CUSTOMER_USE',MANIFEST)
    c.shape(header,wallet.HEADER_FIELDS)
    mandate=validate_mandate(header['mandate'],owner_keys,context,current=current)
    request=c.verify(header['game_request'],context.config['peers']['customer']['public_keys'],'GAME_REQUEST',p.POLICY_SHA)
    p.validate_request(request,bank_key_id=context.config['peers']['bank']['public_keys']['key_ids'][0],
                       now=int(time.time()) if current else request['issued_at'],quote_cart=True)
    order=request['order'];validate_terms(mandate,order,current=current)
    c.require(header['version']==MODE and header['world']==mandate['world'] and header['use_ordinal']==1
              and (header['customer'],header['bank'])==(p.CUSTOMER,p.BANK_ROOT)
              and request['op']=='POST' and header['order_sha256']==c.sha(order)
              and header['offer']==order['offer_body_sha256'],'shared_wallet_header_join')
    c.hash_value(header['selection_ref'])
    draft=request['evidence']['draft'];q=mandate['quote']
    c.require((draft['work_ref'],draft['work_sha256'])==(q['work_ref'],q['work_sha256']),'shared_wallet_draft_join')
    return header,mandate,request


def challenge_value(header,mandate,request,nonce,now,end):
    return dict(prior.challenge_value(header,mandate,request,nonce,now,end),version=MODE)


def verify_challenge(envelope,context,header,mandate,request,*,now=None):
    v=c.verify(envelope,context.config['peers']['bank']['public_keys'],'WALLET_BANK_INPUT_REQUEST',MANIFEST)
    c.shape(v,wallet.CHALLENGE_FIELDS);c.hash_value(v['nonce'])
    now=int(time.time()) if now is None else now
    c.require(v['issued_at']<=now<v['valid_until']<=min(v['issued_at']+60,request['deadline'],
        request['order']['valid_until'],mandate['valid_until'])
        and v==challenge_value(header,mandate,request,v['nonce'],v['issued_at'],v['valid_until']),
        'shared_wallet_challenge_join')
    return v
