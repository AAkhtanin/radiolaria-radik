"""Typed pizzeria kitchen requests and historical merchant-receipt verification."""
import os
import time
from . import checkout_protocol as p, network08_menu as m
from . import checkout_statement as statements
c = p.c
POLICY = dict(version='green.network08_kitchen_policy.v01',agreement_eligibility='RECORDED_CONFIRMED_PAID_SOURCE_WITH_FRESH_KITCHEN_AUTHORITY',merchant=p.PIZZERIA,customer=p.CUSTOMER,
    bank=p.BANK_ROOT,currency='GAME_EUR',max_tickets=1,simulated=True,cooking=False,handover=False,delivery=False)
CART_POLICY = dict(POLICY,version='green.network11_kitchen_policy.v02',max_tickets=2)
QUOTE_CART_POLICY = dict(POLICY,version='green.wallet_quote_kitchen_policy.v03')


SHARED_POLICY = dict(QUOTE_CART_POLICY,version='green.shared_world_kitchen_policy.v02',max_tickets=8)


def policy(second_order, *, quote_cart=False,shared=False):
    return SHARED_POLICY if shared else QUOTE_CART_POLICY if quote_cart else CART_POLICY if second_order else POLICY


POLICY_SHA = c.sha(POLICY)
RECEIPT_FIELDS = ('version','state','order_id','order_sha256','ticket_id','bank_receipt_sha256','bank_receipt_ref',
    'payer','payee','item','quantity','amount_minor','currency','draft_sha256','packet_ref','root_decision_ref',
    'simulated','cooking','handover','delivery','effect_core_sha256','native_proof_sha256','native_receipt_ref','receipt_id','source_revision','audience')


def request(op,order,bank_receipt,key_id,source=None,*,policy_sha=POLICY_SHA):
    c.require(op in ('ACCEPT','RECONCILE','CLOSE'),'kitchen_request_op')
    now=int(time.time())
    value=dict(version='green.checkout_kitchen_request.v01',op=op,order=order,bank_receipt=bank_receipt,source=source,
        merchant_key_id=key_id,payer=p.CUSTOMER,recipient=p.PIZZERIA,policy_sha256=policy_sha,
        nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
    value['request_id']='kitchenrequest:'+c.sha(value)
    return value


def validate_request(value,key_id,now,*,second_order=False,quote_cart=False,shared=False):
    c.shape(value,('version','op','order','bank_receipt','source','merchant_key_id','payer','recipient','policy_sha256',
        'nonce','issued_at','deadline','request_id'))
    c.require(value['version']=='green.checkout_kitchen_request.v01' and value['op'] in ('ACCEPT','RECONCILE','CLOSE'),
        'kitchen_request_version')
    c.require(value['request_id']=='kitchenrequest:'+c.sha({k:v for k,v in value.items() if k!='request_id'}),
        'kitchen_request_identity')
    c.hash_value(value['nonce'])
    c.require(value['merchant_key_id']==key_id and value['payer']==p.CUSTOMER and value['recipient']==p.PIZZERIA
        and value['policy_sha256']==c.sha(policy(second_order,quote_cart=quote_cart,shared=shared)),'kitchen_request_address')
    c.require(type(value['issued_at']) is int and type(value['deadline']) is int
        and value['issued_at']<=now<value['deadline']<=value['issued_at']+60,'kitchen_request_expired')
    if value['op']=='CLOSE':
        c.require(value['order'] is None and value['bank_receipt'] is None and value['source'] is None,'kitchen_close_fields')
    else:
        c.require(quote_cart==p.is_quote_cart(value['order'])
            and (quote_cart or second_order or not p.is_cart(value['order'])),'kitchen_cart_scope_required')
        p.validate_order(value['order'],identity=False)


def paid_order(order,receipt,anchors):
    p.validate_order(order)
    body=statements.verify(receipt,order,anchors)
    c.require(body['state']=='POSTED' and body['payee']==p.PIZZERIA and body['currency']=='GAME_EUR'
        and order['bank']==p.BANK_ROOT,'kitchen_payment_not_posted_for_order')
    return body


def checked_source(order,source,menu_keys,transport_binding,*,scene=False):
    """Validate the captured agreement at its recorded use, never as live authority."""
    c.shape(source,('descriptor','request','status','bundle','draft','customer_decision_ref','consent_ref'))
    policy=m.policies(menu_keys,transport_binding=transport_binding,scene=scene)['recipient']
    if p.is_cart(order):
        from . import network11_cart
        c.require(order['confirmed_at']<=int(time.time()),'network11_future_recorded_confirmation')
        network11_cart.check_agreement(order,source,policy,order['confirmed_at'],{}, {})
        return c.sha(source)
    checked=c.check_bundle(source['bundle'],source['descriptor'],source['request'],source['status'],policy,
        order['confirmed_at'],{}, {},profile=m.profile())
    c.require(source['request']['use_class']=='GAME_ORDER','kitchen_agreement_use')
    draft=source['draft'];value=dict(draft);identity=value.pop('draft_id')
    c.require(identity=='draft:'+c.sha(value) and identity==order['draft_id'] and c.sha(draft)==order['draft_sha256']
        and draft['version']=='green.game_menu_draft.v02' and draft['customer_root']==p.CUSTOMER,'kitchen_agreement_draft')
    offer=checked['body']['offer'];output=draft['output']
    c.require((output['item'],output['quantity'],output['amount_minor'],output['currency'],output['bank_root'])==
        (order['item'],order['quantity'],order['amount_minor'],order['currency'],p.BANK_ROOT)
        and output['item']==offer.get('item') and output['unit_price_minor']==offer['unit_price_minor']
        and output['amount_minor']==c.mul(output['quantity'],offer['unit_price_minor'])
        and output['source_revision']==order['source_revision']==checked['body']['source_revision']
        and output['state']=='DRAFT_NOT_SUBMITTED' and draft['order_submitted'] is False
        and draft['payment_requested'] is False,'kitchen_agreed_values')
    c.require(order['offer_body_sha256']==draft['offer_body_sha256']==c.sha(checked['body'])
        and order['offer_pointer_ref']==draft['offer_pointer_ref']==source['descriptor']['value']['pointer_id']
        and order['consumed_work_ref']==draft['consumed_work_ref'],'kitchen_agreement_source_join')
    c.require(order['confirmed_at']<=int(time.time()) and order['confirmed_at']<order['valid_until']<=min(checked['source_end'],source['request']['deadline'],source['status']['value']['valid_until']),'network08_recorded_agreement_window')
    c.ref(source['customer_decision_ref']);c.ref(source['consent_ref'])
    return c.sha(source)


def verify_receipt(receipt,order,bank_receipt,anchors):
    matching=[key for key in anchors if receipt['signature']['key_id'] in key['key_ids']]
    c.require(matching,'kitchen_receipt_key_not_anchored')
    body=c.verify(receipt,matching[0],'CHECKOUT_KITCHEN_RECEIPT',c.sha(order))
    cart=p.is_cart(order)
    terms=('lines','cart_sha256') if cart else ('item','quantity')
    fields=tuple(k for k in RECEIPT_FIELDS if k not in ('item','quantity'))+terms if cart else RECEIPT_FIELDS
    c.shape(body,fields)
    c.require(body['version']==('green.checkout_kitchen_cart_receipt.v02' if cart else 'green.checkout_kitchen_receipt.v01') and body['state']=='TICKET_ISSUED',
        'kitchen_receipt_state')
    c.require(body['receipt_id']=='kitchenreceipt:'+c.sha({k:v for k,v in body.items() if k!='receipt_id'}),
        'kitchen_receipt_identity')
    c.require(all(body[k]==order[k] for k in ('order_id','payer','payee','amount_minor','currency','draft_sha256')+terms)
        and body['order_sha256']==c.sha(order) and body['bank_receipt_sha256']==c.sha(bank_receipt)
        and body['bank_receipt_ref']==bank_receipt['value']['receipt_id'],'kitchen_receipt_order_binding')
    c.require(body['simulated'] is True and body['cooking'] is False and body['handover'] is False
        and body['delivery'] is False and body['source_revision']==order['source_revision'] and body['audience']==p.CUSTOMER,'kitchen_receipt_effect_scope')
    return body
