"""Bind a selected cart to native draft evidence and a distinct GAME_ORDER release."""
from . import checkout_protocol as p, network08_menu as m

c=p.c
DRAFT_VERSION='green.network11_cart_draft.v01'


def draft_projection(row):
    return dict(version=DRAFT_VERSION,draft_id=row['draft_id'],output=row['output'],
        work_ref=row['work_ref'],work_sha256=row['work_sha256'])


def check_agreement(order,source,policy,now,history,conflicts):
    p.validate_order(order)
    c.require(p.is_cart(order),'network11_cart_agreement_version')
    c.shape(source,('descriptor','request','status','bundle','draft','customer_decision_ref','consent_ref'))
    request=source['request']
    expected_task=m.WALLET_QUOTE_ORDER_TASK if p.is_quote_cart(order) else m.CART_ORDER_TASK
    if order['version']==p.SHARED_CART_VERSION:
        c.require(request['task_ref'] in {m.shared_order_task(order['source_revision'],i) for i in range(1,9)},
                  'shared_order_task_revision')
        expected_task=request['task_ref']
    c.require(request['use_class']=='GAME_ORDER' and request['task_ref']==expected_task,
        'network11_cart_game_order_required')
    checked=c.check_bundle(source['bundle'],source['descriptor'],request,source['status'],policy,
        now,history,conflicts,profile=m.profile())
    body=checked['body']
    draft=source['draft']
    c.shape(draft,('version','draft_id','output','work_ref','work_sha256'))
    c.require(draft['version']==DRAFT_VERSION and draft['draft_id']==order['draft_id']
        and c.sha(draft)==order['draft_sha256'] and draft['work_ref']==order['consumed_work_ref'],
        'network11_cart_draft_binding')
    c.hash_value(draft['work_sha256'])
    quantities={row['item']:row['quantity'] for row in order['lines']}
    expected=m.pure.compute('catalogue_draft',dict(offer=body['offer'],quantities=quantities,body_sha256=c.sha(body)))
    c.require(draft['output']==expected and expected['lines']==order['lines']
        and expected['total_minor']==order['amount_minor'] and expected['currency']==order['currency']
        and expected['source_revision']==body['source_revision']==order['source_revision']
        and order['offer_body_sha256']==c.sha(body)
        and order['offer_pointer_ref']==source['descriptor']['value']['pointer_id']
        and (order['payer'],order['payee'],order['bank'])==(p.CUSTOMER,p.PIZZERIA,p.BANK_ROOT)
        and body['offer']['bank_root']==p.BANK_ROOT,'network11_cart_source_arithmetic')
    end=min(checked['source_end'],request['deadline'],source['status']['value']['valid_until'])
    c.require(request['issued_at']<=order['confirmed_at']<=now<order['valid_until']<=end,
        'network11_cart_confirmation_window')
    c.ref(source['customer_decision_ref']);c.ref(source['consent_ref'])
    return end
