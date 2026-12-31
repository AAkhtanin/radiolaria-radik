"""PB47 / 1. Offline semantic payloads, no I/O, transport, funds or authority.
Only use within an admitted native envelope. SHA-256 names a body, never its author.
"""
import hashlib,json,re
V='green.pb47/1'
SERVICE='PB47-CLUB-REPRINT-01'
CURRENCY='GAME_EUR'
def need(ok,label):
    if not ok: raise ValueError(label)
def raw(o):
    return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def ref(o):return hashlib.sha256(raw(o)).hexdigest()
def check_id(x):
    need(type(x) is str and re.fullmatch('[A-Za-z0-9_.-]{8,128}',x),'public ID')
def amount(n):
    need(type(n) is int and 0<n<=10**8,'integer minor units')
    return n
def base(run,buyer,seller):
    for x in (run,buyer,seller):check_id(x)
    need(buyer!=seller,'distinct parties')
    return dict(v=V,service=SERVICE,run=run,buyer=buyer,seller=seller)
def inquiry(ctx):
    need(ctx==base(ctx['run'],ctx['buyer'],ctx['seller']),'context')
    return dict(ctx,kind='QUOTE_REQUEST',sku='PB-47',units=24,currency=CURRENCY,fulfilment='pickup',slot='next-print-run')
def quote(q,price,expires_utc):
    need(type(expires_utc) is int and expires_utc>0,'quote expiry')
    return dict(q,kind='QUOTE',request=ref(q),total_minor=amount(price),expires_utc=expires_utc)
def commit(q,o,op):
    check_id(op)
    need(o==quote(q,o['total_minor'],o['expires_utc']),'quote link')
    return dict(q,kind='HOLD_ONE_SLOT',quote=ref(o),operation=op,total_minor=o['total_minor'])
def result(order,slot_receipt):
    check_id(slot_receipt)
    return dict(order,kind='SLOT_HELD',action=ref(order),receipt=slot_receipt,held_slots=1)
def read(order):
    return dict(order,kind='READ_ORIGINAL',action=ref(order))
def assemble(ctx,price,expiry,op,rid):
    q=inquiry(ctx);o=quote(q,price,expiry);w=commit(q,o,op)
    return dict(request=q,quote=o,action=w,read=read(w),result=result(w,rid))
def validate(objects,ctx,expected_price,op,rid):
    expected=assemble(ctx,expected_price,objects['quote']['expires_utc'],op,rid)
    need(raw(objects)==raw(expected),'body or link mismatch')
    return {k:ref(obj) for k,obj in expected.items()}
