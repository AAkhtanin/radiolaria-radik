"""Public merchant purpose: authenticity is independent of order applicability."""
import secrets
from . import checkout_protocol as p
c=p.c
DOMAIN=dict(profile='green.private_checkout.v01',purpose='MERCHANT_PAYMENT_DISPOSITION',issuer=p.BANK_ROOT,audience=p.PIZZERIA)
DOMAIN_SHA=c.sha(DOMAIN)
FIELDS=('version','purpose','issuer','audience','order_id','order_sha256','run_id','payer','payee','amount_minor',
    'currency','source_revision','offer_pointer_ref','offer_body_sha256','state','opaque_reference','receipt_id')


def issue(cap,keys,order,state):
    p.validate_order(order);c.require(state in ('POSTED','REFUSED'),'checkout_statement_state')
    value=dict(version='green.checkout_merchant_statement.v01',purpose=DOMAIN['purpose'],issuer=p.BANK_ROOT,
        audience=p.PIZZERIA,order_id=order['order_id'],order_sha256=c.sha(order),run_id=order['run_id'],
        payer=order['payer'],payee=order['payee'],amount_minor=order['amount_minor'],currency=order['currency'],
        source_revision=order['source_revision'],offer_pointer_ref=order['offer_pointer_ref'],offer_body_sha256=order['offer_body_sha256'],
        state=state,opaque_reference='checkoutref:'+secrets.token_hex(32))
    value['receipt_id']='merchantstatement:'+c.sha(value)
    return c.sign(cap,keys,'CHECKOUT_MERCHANT_STATEMENT',value,DOMAIN_SHA)


def authenticate(statement,anchors):
    matching=[key for key in anchors if statement['signature']['key_id'] in key['key_ids']]
    c.require(matching,'checkout_statement_unanchored')
    value=c.verify(statement,matching[0],'CHECKOUT_MERCHANT_STATEMENT',DOMAIN_SHA);c.shape(value,FIELDS)
    c.require(value['version']=='green.checkout_merchant_statement.v01' and value['purpose']==DOMAIN['purpose']
        and value['issuer']==p.BANK_ROOT and value['audience']==p.PIZZERIA and value['payee']==p.PIZZERIA
        and value['payer']==p.CUSTOMER and value['currency']=='GAME_EUR' and value['state'] in ('POSTED','REFUSED'),
        'checkout_statement_domain')
    c.require(value['receipt_id']=='merchantstatement:'+c.sha({k:v for k,v in value.items() if k!='receipt_id'}),
        'checkout_statement_identity')
    c.ref(value['opaque_reference']);c.hash_value(value['order_sha256']);c.hash_value(value['offer_body_sha256'])
    return value


def verify(statement,order,anchors):
    value=authenticate(statement,anchors);p.validate_order(order)
    fields=('order_id','run_id','payer','payee','amount_minor','currency','source_revision','offer_pointer_ref','offer_body_sha256')
    c.require(value['order_sha256']==c.sha(order) and all(value[k]==order[k] for k in fields),
        'checkout_statement_not_applicable')
    return value
