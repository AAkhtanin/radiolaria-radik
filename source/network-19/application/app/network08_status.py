"""Customer-held public facts at actual receive cutoffs; no sibling-store reads.

These frozen documents are historical input to ordinary Green explain. They
carry no live authority and assert neither cooking nor delivery. UNKNOWN means
no verified acknowledgement; it does not mean refusal or absence of a commit.
"""
from . import checkout_protocol as p,network08_kitchen_protocol as k,network08_menu as m
c=p.c
PHASES={'BANK_ACK_LOST':(1,'UNCONFIRMED','NOT_SENT'),
        'KITCHEN_ACK_LOST':(2,'CONFIRMED','UNKNOWN'),
        'KITCHEN_RECONCILED':(3,'CONFIRMED','ACCEPTED')}

def persist(folder,phase,order,bank,ticket,bank_anchor,kitchen_anchors):
    c.require(phase in PHASES,'checkout_status_phase')
    seq,payment,kitchen=PHASES[phase]
    c.require((bank is not None)==(seq>=2) and (ticket is not None)==(seq==3),'checkout_status_evidence_shape')
    if bank is not None:
        body=k.statements.verify(bank,order,(bank_anchor,))
        c.require(body['state']=='POSTED','checkout_status_payment_not_confirmed')
    if ticket is not None:k.verify_receipt(ticket,order,bank,kitchen_anchors)
    alias='Checkout O2' if p.is_cart(order) else 'Checkout O1'
    target_folder=folder/'status_cutoffs' if not p.is_cart(order) else folder/'network11_status'/order['order_id'].split(':')[1]
    row=dict(version='green.checkout_customer_status.v01',phase=phase,sequence=seq,
        public_order_alias=alias,order_id=order['order_id'],order_sha256=c.sha(order),
        run_id=order['run_id'],payment=payment,kitchen=kitchen,
        merchant_statement=bank,kitchen_ticket=ticket,
        evidence_origin='CUSTOMER_VERIFIED_RECEIVED_ONLY',cooking=False,delivery=False,
        observation_monotonic_ns=m.time.monotonic_ns())
    text=('Order alias: '+alias+'.\nPayment: '+payment+'.\nKitchen: '+kitchen+'.\n'
        +'These are customer-received facts; acceptance does not establish cooking or delivery.\n')
    m._save(target_folder/(str(seq)+'.json'),row)
    target=target_folder/(str(seq)+'.txt')
    with target.open('x') as out:out.write(text);out.flush();__import__('os').fsync(out.fileno())
    return row
