"""Typed pizzeria kitchen requests and historical merchant-receipt verification."""
import os
import time
from . import game_protocol as p, game_roles as roles, game_menu as m
c = p.c
POLICY = dict(version='green.pizzeria_kitchen_policy.v01',merchant=p.PIZZERIA,customer=p.CUSTOMER,
    bank=p.BANK_ROOT,currency='GAME_EUR',max_tickets=1,simulated=True,cooking=False,handover=False,delivery=False)
POLICY_SHA = c.sha(POLICY)
RECEIPT_FIELDS = ('version','state','order_id','order_sha256','ticket_id','bank_receipt_sha256','bank_receipt_ref',
    'payer','payee','item','quantity','amount_minor','currency','draft_sha256','packet_ref','root_decision_ref',
    'simulated','cooking','handover','delivery','effect_core_sha256','native_proof_sha256','native_receipt_ref','receipt_id')


def request(op,order,bank_receipt,key_id,source=None):
    c.require(op in ('ACCEPT','RECONCILE','CLOSE'),'kitchen_request_op')
    now=int(time.time())
    value=dict(version='green.kitchen_request.v01',op=op,order=order,bank_receipt=bank_receipt,source=source,
        merchant_key_id=key_id,payer=p.CUSTOMER,recipient=p.PIZZERIA,policy_sha256=POLICY_SHA,
        nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
    value['request_id']='kitchenrequest:'+c.sha(value)
    return value


def validate_request(value,key_id,now):
    c.shape(value,('version','op','order','bank_receipt','source','merchant_key_id','payer','recipient','policy_sha256',
        'nonce','issued_at','deadline','request_id'))
    c.require(value['version']=='green.kitchen_request.v01' and value['op'] in ('ACCEPT','RECONCILE','CLOSE'),
        'kitchen_request_version')
    c.require(value['request_id']=='kitchenrequest:'+c.sha({k:v for k,v in value.items() if k!='request_id'}),
        'kitchen_request_identity')
    c.hash_value(value['nonce'])
    c.require(value['merchant_key_id']==key_id and value['payer']==p.CUSTOMER and value['recipient']==p.PIZZERIA
        and value['policy_sha256']==POLICY_SHA,'kitchen_request_address')
    c.require(type(value['issued_at']) is int and type(value['deadline']) is int
        and value['issued_at']<=now<value['deadline']<=value['issued_at']+60,'kitchen_request_expired')
    if value['op']=='CLOSE':
        c.require(value['order'] is None and value['bank_receipt'] is None and value['source'] is None,'kitchen_close_fields')
    else:p.validate_order(value['order'],identity=False)


def paid_order(order,receipt,anchors):
    p.validate_order(order)
    body=roles.verify_receipt(receipt,order,anchors)
    c.require(body['state']=='POSTED' and body['payee']==p.PIZZERIA and body['currency']=='GAME_EUR'
        and order['bank']==p.BANK_ROOT,'kitchen_payment_not_posted_for_order')
    return body


def checked_source(order,source,menu_keys):
    """Validate the captured agreement at its recorded use, never as live authority."""
    c.shape(source,('descriptor','request','status','bundle','draft','customer_decision_ref','consent_ref'))
    policy=m.policies(menu_keys)['recipient']
    checked=c.check_bundle(source['bundle'],source['descriptor'],source['request'],source['status'],policy,
        order['confirmed_at'],{}, {},profile=m.profile())
    c.require(source['request']['use_class']=='GAME_ORDER','kitchen_agreement_use')
    draft=source['draft'];value=dict(draft);identity=value.pop('draft_id')
    c.require(identity=='draft:'+c.sha(value) and identity==order['draft_id'] and c.sha(draft)==order['draft_sha256']
        and draft['version']=='green.game_menu_draft.v02' and draft['customer_root']==p.CUSTOMER,'kitchen_agreement_draft')
    offer=checked['body']['offer'];output=draft['output']
    c.require((output['item'],output['quantity'],output['amount_minor'],output['currency'],output['bank_root'])==
        (order['item'],order['quantity'],order['amount_minor'],order['currency'],p.BANK_ROOT)
        and output['unit_price_minor']==offer['unit_price_minor']
        and output['amount_minor']==c.mul(output['quantity'],offer['unit_price_minor'])
        and output['source_revision']==checked['body']['source_revision']
        and output['state']=='DRAFT_NOT_SUBMITTED' and draft['order_submitted'] is False
        and draft['payment_requested'] is False,'kitchen_agreed_values')
    c.require(order['offer_body_sha256']==draft['offer_body_sha256']==c.sha(checked['body'])
        and order['offer_pointer_ref']==draft['offer_pointer_ref']==source['descriptor']['value']['pointer_id']
        and order['consumed_work_ref']==draft['consumed_work_ref'],'kitchen_agreement_source_join')
    c.ref(source['customer_decision_ref']);c.ref(source['consent_ref'])
    return c.sha(source)


def verify_receipt(receipt,order,bank_receipt,anchors):
    matching=[key for key in anchors if receipt['signature']['key_id'] in key['key_ids']]
    c.require(matching,'kitchen_receipt_key_not_anchored')
    body=c.verify(receipt,matching[0],'KITCHEN_RECEIPT',c.sha(order));c.shape(body,RECEIPT_FIELDS)
    c.require(body['version']=='green.kitchen_receipt.v01' and body['state']=='TICKET_ISSUED',
        'kitchen_receipt_state')
    c.require(body['receipt_id']=='kitchenreceipt:'+c.sha({k:v for k,v in body.items() if k!='receipt_id'}),
        'kitchen_receipt_identity')
    c.require(all(body[k]==order[k] for k in ('order_id','payer','payee','item','quantity','amount_minor','currency','draft_sha256'))
        and body['order_sha256']==c.sha(order) and body['bank_receipt_sha256']==c.sha(bank_receipt)
        and body['bank_receipt_ref']==bank_receipt['value']['receipt_id'],'kitchen_receipt_order_binding')
    c.require(body['simulated'] is True and body['cooking'] is False and body['handover'] is False
        and body['delivery'] is False,'kitchen_receipt_effect_scope')
    return body
