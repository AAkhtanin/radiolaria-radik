"""Order-specific prepayment proof between the enrolled customer, kitchen and bank."""
import uuid
from . import checkout_protocol as pay, network08_kitchen_protocol as kitchen, network08_menu as menu
from .kitchen_stock import RECIPE_SHA,shared_portions

c=pay.c
WIRE='green.kitchen_stock.checkout.v01'
REQUEST='KITCHEN_STOCK_CHECKOUT_REQUEST'
RESULT='KITCHEN_STOCK_CHECKOUT_RESULT'

def checked_binding(value):
    c.shape(value,('version','installation','recipe_sha256'))
    c.require(value['version']=='green.kitchen_stock.binding.v01' and type(value['installation']) is str
              and str(uuid.UUID(value['installation']))==value['installation'] and value['recipe_sha256']==RECIPE_SHA,
              'stock_checkout_binding')
    return value

def domain(roster,binding):
    return c.sha(dict(roster=c.sha(roster),binding=checked_binding(binding)))

def checked_receipt(envelope,roster,binding,order,evidence,*,positive):
    result=c.verify(envelope,roster['peers']['kitchen']['public_keys'],RESULT,domain(roster,binding))
    c.shape(result,('stock','order_id','order_sha256','source_sha256','state','portions','receipt_sha256','receipt'))
    c.require(result['stock']==binding and result['order_id']==order['order_id'] and
              result['order_sha256']==c.sha(order) and result['source_sha256']==c.sha(evidence) and
              result['portions']==shared_portions(order)>0 and result['state'] in ('RESERVED','REFUSED') and
              result['receipt_sha256']==c.sha(result['receipt']), 'stock_checkout_receipt_join')
    if positive:c.require(result['state']=='RESERVED','stock_checkout_insufficient_mushroom_portions')
    return result

def customer_reserve(owner,order,evidence,binding,*,read_only=False):
    context=owner.context
    context.current()
    operation='READ' if read_only else 'RESERVE'
    held=dict(world=order['run_id'],stock=binding,order=order,evidence=evidence)
    from . import network08_identity as identity
    intent=owner.order_folder/'stock_reservation_intent.json'
    if read_only:
        c.require(identity.read(intent)==c.canonical(held),'stock_original_intent_changed')
    else:
        identity.save(intent,held)
        owner.first=(order,evidence)
        owner.attempted=True
        owner.checkout_status='STOCK_RESERVATION_UNKNOWN'
        owner.show(stage=owner.checkout_status,order_id=order['order_id'])
    request=dict(held,operation=operation)
    signed=c.sign(context.cap,context.keys,REQUEST,request,domain(context.config,binding))
    frame=context.connect('kitchen')
    try:
        frame.send(WIRE,operation,signed)
        response=frame.receive(WIRE,('RESULT',))['value']
    finally:frame.close()
    body=checked_receipt(response,context.config,binding,order,evidence,positive=False)
    menu._save(owner.order_folder/'stock_reservation.json',response)
    if read_only or body['state']=='REFUSED':
        owner.checkout_status='STOCK_REFUSED' if body['state']=='REFUSED' else 'STOCK_RESERVED_NO_PAYMENT'
        owner.show(stage=owner.checkout_status,order_id=order['order_id'])
    if not read_only:checked_receipt(response,context.config,binding,order,evidence,positive=True)
    return response

def kitchen_reply(service,request,binding,exchange,operation):
    service.current('RESERVE_MANAGED_STOCK')
    roster=service.context.config
    data=c.verify(request,roster['peers']['customer']['public_keys'],REQUEST,domain(roster,binding))
    c.shape(data,('world','stock','order','evidence','operation'))
    c.require(operation in ('RESERVE','READ') and data['operation']==operation,'stock_checkout_operation')
    order=data['order'];pay.validate_order(order)
    c.require(data['stock']==binding and data['world']==order['run_id']==roster['run_id'] and
              order['version']==pay.SHARED_CART_VERSION and shared_portions(order)>0,'stock_checkout_scope')
    source=kitchen.checked_source(order,data['evidence'],roster['peers']['pizzeria']['public_keys'],
                                 c.sha(roster),scene=menu.SHARED_SALE)
    # The cockpit is reached only on the inherited pipes of this exact kitchen process.
    row=exchange(dict(operation=operation,order=order,source_sha256=source))
    body=row['body'];input_value=dict(version='green.kitchen_stock.confirmed_order.v01',order=order,source_sha256=source)
    c.require(body['event_id']==order['order_id'] and body['kitchen_installation']==binding['installation']
              and body['input_sha256']==c.sha(input_value) and row['receipt_sha256']==c.sha(row['receipt']) and
              body['operation']=='RESERVE_ORDER' and body['recipe_sha256']==RECIPE_SHA and
              body['portions']==shared_portions(order) and body['state'] in ('RESERVED','REFUSED'),'stock_checkout_owner_receipt')
    result=dict(stock=binding,order_id=order['order_id'],order_sha256=c.sha(order),source_sha256=source,
        state=body['state'],portions=body['portions'],receipt_sha256=row['receipt_sha256'],receipt=row['receipt'])
    return c.sign(service.cap,service.keys,RESULT,result,domain(roster,binding))

def bank_preflight(envelope,roster,binding,order,evidence):
    if not shared_portions(order):
        c.require(envelope is None,'stock_unrelated_order_proof')
        return
    checked_receipt(envelope,roster,binding,order,evidence,positive=True)
