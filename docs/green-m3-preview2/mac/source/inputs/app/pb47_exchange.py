"""PB47 application exchange for one already admitted two-party installation.
No listener, credentials or discovery. An operator must attach native verifier,
live admission, authenticated role binding and a private transport separately.
Verify each document independently at the receiving Root. Storage != execution.
"""
import hashlib
from . import pb47 as p
KINDS=('QUOTE_REQUEST','QUOTE','HOLD_ONE_SLOT','READ_ORIGINAL','SLOT_HELD')
SENDERS=('buyer','seller','buyer','buyer','seller')
PIN='306a2a919f7288851398a8e0460d9ba0175042c7bb0c969933f6ad48feb8be3e'
PROFILE='green.pb47.exchange/1'
PURPOSE='green.field.pb47.v1.'
def checksum(blob):return hashlib.sha256(blob).hexdigest()
def policy(run):
    p.check_id(run)
    return p.ref(dict(mode='FIELD',run=run,service=p.SERVICE,v=p.V,exchange=PROFILE,protocol_sha256=PIN))
def frame(ctx,ad,scope,attempt,body):
    p.check_id(scope);p.check_id(attempt)
    return dict(peer=ctx['buyer'],advertisement=ad,scope=scope,attempt=attempt,body=body)
def validate(ctx,ad,scope,rows):
    """Rows are already verified inner values. Check the complete application prefix."""
    p.need(1<=len(rows)<=5,'prefix')
    q=p.inquiry(ctx);expected=[q]
    if len(rows)>1:
        o=p.quote(q,9720,rows[1]['body']['expires_utc'])
        expected.append(o)
    if len(rows)>2:
        order=p.commit(q,o,rows[2]['body']['operation'])
        expected.append(order)
        p.need(order['operation'] not in (ctx['buyer'],ctx['seller'],ctx['run']),'operation identity')
    if len(rows)>3:expected.append(p.read(order))
    if len(rows)>4:
        rid=rows[4]['body']['receipt']
        p.need(rid not in (order['operation'],ctx['buyer'],ctx['seller'],ctx['run']),'receipt identity')
        expected.append(p.result(order,rid))
    ids=[]
    for i,r in enumerate(rows):
        n=(0,0,2,3,2)[i]
        a=rows[n]['attempt']
        if n==i:
            p.need(a not in ids,'new attempt required')
            ids.append(a)
        p.need(p.raw(r)==p.raw(frame(ctx,ad,scope,a,expected[i])),'document binding')
    return True
