"""Public, closed contracts for one purely simulated wallet purchase."""

import re
import time

from . import checkout_protocol as payment

c = payment.c
PROFILE = 'wallet_v1'
PURPOSE = 'game_payment'
CAPABILITY = 'WALLET_PRESENT_GAME_INPUT'
CURRENCY = 'GAME_EUR'
MAXIMUM = 1500
PRICE = 1350
MODE = 'green.local_wallet.v01'
WIRE = 'green.local_wallet_checkout.v01'
LOOKUP = dict(version='green.wallet_intent.v01', operation='lookup',
              target='payment_method', purpose=PURPOSE)
GREEN_ADMISSION = 'green.wallet_green_admission.v01'
GREEN_PROPOSAL = 'green.wallet_green_proposal.v01'
MANIFEST = c.sha(dict(profile=MODE, bank=payment.BANK_ROOT, customer=payment.CUSTOMER,
                      payee=payment.PIZZERIA, maximum=MAXIMUM, currency=CURRENCY))
MANDATE_FIELDS = ('version','mandate_id','wallet_root','world','build','bank_root',
                  'bank_anchor','customer_anchor','merchant','item','quantity',
                  'currency','maximum_minor','uses','issued_at','valid_until')
HEADER_FIELDS = ('version','mandate','world','order_sha256','use_ordinal',
                 'game_request','selection_ref','customer','bank','offer')
CHALLENGE_FIELDS = ('version','world','order_sha256','header_sha256','bank','customer',
                    'mandate_id','amount_minor','currency','offer_sha256','nonce',
                    'issued_at','valid_until')


def anchor(context, role):
    return c.sha(context.config['peers'][role]['public_keys'])


def green_admission(envelope, owner_keys, world, build):
    value = c.verify(envelope,owner_keys,'WALLET_GREEN_ADMISSION',MANIFEST)
    c.shape(value,('version','mode','world','build','bridge_public'))
    c.require(value['version']==GREEN_ADMISSION and value['mode'] in ('CONTROLLED_GREEN','LIVE_GREEN')
        and (value['world'],value['build'])==(world,build)
        and re.fullmatch('[a-f0-9]{64}',value['bridge_public']),'wallet_green_admission_binding')
    return value


def green_proposal(envelope, admitted, case):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    c.shape(envelope,('body','signature'))
    value = envelope['body']
    c.shape(value,('version','classification','world','build','case_sha256','proposal',
                   'task_id','result_id','result_sha256','operation','proof_sha256'))
    c.require(value['version']==GREEN_PROPOSAL and value['classification']==admitted['mode']
        and (value['world'],value['build'])==(admitted['world'],admitted['build'])
        and value['case_sha256']==c.sha(case) and value['proposal']==LOOKUP
        and re.fullmatch('radik-task:[a-f0-9]{32}',value['task_id'])
        and re.fullmatch('radik:dynamic_result:[a-f0-9]{64}',value['result_id'])
        and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',value['operation'])
        and re.fullmatch('[a-f0-9]{128}',envelope['signature']),'wallet_green_proposal_binding')
    for name in ('result_sha256','proof_sha256'):
        c.hash_value(value[name])
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(admitted['bridge_public'])).verify(
            bytes.fromhex(envelope['signature']),c.canonical(value))
    except (ValueError,InvalidSignature):
        raise ValueError('wallet_green_proposal_signature') from None
    return value


def validate_mandate(envelope, owner_keys, context, *, current=True, now=None):
    value = c.verify(envelope, owner_keys, 'WALLET_OWNER_MANDATE', MANIFEST)
    c.shape(value, MANDATE_FIELDS)
    c.require(value['version']==MODE and re.fullmatch('mandate:[0-9a-f]{64}',value['mandate_id'])
        and (value['world'],value['build'])==(context.config['run_id'],context.config['source_build'])
        and (value['wallet_root'],value['bank_root'],value['merchant'])==
            (payment.CUSTOMER,payment.BANK_ROOT,payment.PIZZERIA)
        and (value['customer_anchor'],value['bank_anchor'])==
            (anchor(context,'customer'),anchor(context,'bank'))
        and value['item']=='pepperoni' and type(value['quantity']) is int and value['quantity']==1
        and value['currency']==CURRENCY and type(value['maximum_minor']) is int
        and 0<value['maximum_minor']<=MAXIMUM and type(value['uses']) is int and value['uses']==1
        and type(value['issued_at']) is int and type(value['valid_until']) is int
        and 0<value['valid_until']-value['issued_at']<=2700,
        'wallet_invalid_owner_mandate')
    if current:
        now = int(time.time()) if now is None else now
        c.require(value['issued_at']<=now<value['valid_until'],'wallet_owner_mandate_expired')
    return value


def validate_terms(mandate, order, *, current=True):
    payment.validate_order(order)
    c.require(not payment.is_cart(order)
        and (order['payer'],order['bank'],order['payee'],order['run_id'])==
        (mandate['wallet_root'],mandate['bank_root'],mandate['merchant'],mandate['world'])
        and (order['item'],order['quantity'],order['currency'],order['source_revision'])==
        (mandate['item'],mandate['quantity'],mandate['currency'],1)
        and order['amount_minor']==PRICE<=mandate['maximum_minor'], 'wallet_order_outside_mandate')
    if current:
        c.require(order['confirmed_at']>=mandate['issued_at']
            and order['confirmed_at']<=int(time.time())<order['valid_until']<=mandate['valid_until'],
            'wallet_order_authority_expired')


def use_key(mandate):
    return c.sha([mandate['wallet_root'],mandate['world'],mandate['mandate_id'],1])


def verify_header(envelope, context, owner_keys, *, current=True):
    value = c.verify(envelope,context.config['peers']['customer']['public_keys'],
                     'WALLET_CUSTOMER_USE',MANIFEST)
    c.shape(value,HEADER_FIELDS)
    c.require(value['version']==MODE and value['world']==context.config['run_id']
        and value['customer']==payment.CUSTOMER and value['bank']==payment.BANK_ROOT
        and type(value['use_ordinal']) is int and value['use_ordinal']==1,
        'wallet_use_domain')
    c.hash_value(value['selection_ref'])
    mandate = validate_mandate(value['mandate'],owner_keys,context,current=current)
    request = c.verify(value['game_request'],context.config['peers']['customer']['public_keys'],
                       'GAME_REQUEST',payment.POLICY_SHA)
    order = request['order']
    payment.validate_request(request,bank_key_id=context.config['peers']['bank']['public_keys']['key_ids'][0],
                             now=int(time.time()) if current else request['issued_at'])
    c.require(request['op']=='POST' and value['order_sha256']==c.sha(order)
        and value['offer']==order['offer_body_sha256'],'wallet_order_header_binding')
    validate_terms(mandate,order,current=current)
    return value, mandate, request


def challenge_value(header, mandate, request, nonce, now, end):
    order=request['order']
    return dict(version=MODE,world=mandate['world'],order_sha256=header['order_sha256'],
                header_sha256=c.sha(header),bank=payment.BANK_ROOT,customer=payment.CUSTOMER,
                mandate_id=mandate['mandate_id'],amount_minor=order['amount_minor'],
                currency=order['currency'],offer_sha256=header['offer'],
                nonce=nonce,issued_at=now,valid_until=end)


def verify_challenge(envelope, context, header, mandate, request, *, now=None):
    value=c.verify(envelope,context.config['peers']['bank']['public_keys'],
                   'WALLET_BANK_INPUT_REQUEST',MANIFEST)
    c.shape(value,CHALLENGE_FIELDS)
    c.hash_value(value['nonce'])
    now=int(time.time()) if now is None else now
    c.require(type(value['issued_at']) is int and type(value['valid_until']) is int
              and value['issued_at']<=now<value['valid_until']<=min(value['issued_at']+60,
                   request['deadline'],request['order']['valid_until'],mandate['valid_until'])
              and value==challenge_value(header,mandate,request,value['nonce'],
                                           value['issued_at'],value['valid_until']),
              'wallet_bank_input_request_binding')
    return value
