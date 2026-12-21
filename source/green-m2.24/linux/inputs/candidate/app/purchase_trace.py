"""Customer-owned OTLP/JSON for one simulated order. Telemetry carries no authority."""
from contextvars import ContextVar
from contextlib import contextmanager
import hashlib
import json
import re
import secrets
import time

from . import network08_identity as files

CURRENT = ContextVar('green_purchase_span', default=None)
BANK = 'green.shared_wallet_checkout.v01'
KITCHEN = 'green.network08_kitchen_wire.v01'
PEERS = {BANK: 'bank', KITCHEN: 'kitchen'}
NAMES = {'home_cart':'home.cart.native_review','home_confirm':'payment.confirm','discover':'menu.read','propose':'cart.review','prepare_live':'cart.prepare','import_live':'cart.accept',
         'confirm':'payment.confirm','reconcile':'payment.read_original','ticket':'kitchen.request_ticket'}
PUBLIC = re.compile(r'(?:gameorder|tcpdiscovery|g5pointer|merchantstatement|kitchenreceipt|kitchenticket|ticket):[0-9a-f]{64}|[0-9a-f]{64}')
PARENT = re.compile(r'00-([0-9a-f]{32})-([0-9a-f]{16})-01')

def attr(key,value):
    return {'key':key,'value':{'stringValue':value}}

def ref_digest(obj):
    return hashlib.sha256(files.canonical(obj)).hexdigest()

def observation(name,service,tid,sid,parent,start,end,refs=(),*,kind=1,status=1):
    attrs=[attr(key,value) for key,value in refs if isinstance(value,str) and PUBLIC.fullmatch(value)]
    span=dict(traceId=tid,spanId=sid,name=name,kind=kind,startTimeUnixNano=str(start),
              endTimeUnixNano=str(end),attributes=attrs,status={'code':status})
    if parent:span['parentSpanId']=parent
    return service,span

class Purchase:
    def __init__(self,folder):
        self.folder=folder
        self.trace_id=secrets.token_hex(16)
        self.root=secrets.token_hex(8)
        self.started=time.time_ns()
        self.spans=[]
        self.failed=False
        self.published=None

    @contextmanager
    def action(self,action):
        start=time.time_ns()
        sid=secrets.token_hex(8)
        refs=[]
        state=[self,sid,refs]
        token=CURRENT.set(state)
        ok=False
        try:
            yield
            ok=True
        finally:
            CURRENT.reset(token)
            self.spans.append(observation(NAMES[action],'customer',self.trace_id,sid,self.root,start,time.time_ns(),
                                          refs,kind=1,status=1 if ok else 2))

    def finish(self,order,statement,receipt):
        if self.published:return self.published
        try:
            # Exactly one immutable export per trace. No transport, payment or ticket is retried here.
            identifier=order['order_id']
            if not re.fullmatch(r'gameorder:[0-9a-f]{64}',identifier):raise ValueError('trace_order_identity')
            rows=[*self.spans,observation('purchase','customer',self.trace_id,self.root,None,self.started,time.time_ns(),
                     [('radik.order.id',identifier),('radik.bank.document.sha256',ref_digest(statement)),
                      ('radik.ticket.document.sha256',ref_digest(receipt))])]
            names = {span['name'] for _, span in rows}
            required = {'drs.discover', 'bank.post', 'bank.post.handle', 'kitchen.request', 'kitchen.request.handle'}
            if 'payment.read_original' in names:
                required.update(('bank.reconcile', 'bank.reconcile.handle'))
            missing = sorted(required - names)
            if self.failed:
                missing.append('observer_error')
            root_span = rows[-1][1]
            root_span['attributes'].extend((
                attr('radik.coverage.status', 'partial' if missing else 'complete'),
                attr('radik.coverage.missing', ','.join(missing)),
                attr('radik.drs.observation', 'validated signed response, client clock'),
                attr('radik.peer.observation', 'peer clock, authenticated TLS, joined to signed document'),
            ))
            services={}
            for service,row in rows:services.setdefault(service,[]).append(row)
            document={'resourceSpans':[dict(resource={'attributes':[attr('service.name','radik.'+service)]},
                    scopeSpans=[dict(scope={'name':'radik.online_pizzeria','version':'1'},spans=spans)])
                    for service,spans in services.items()]}
            name='purchase-'+self.trace_id+'.otlp.json'
            digest=files.save(self.folder/name,document,private=True)
            if digest!=hashlib.sha256(files.read(self.folder/name,private=True)).hexdigest():
                raise ValueError('trace_readback')
            self.published=dict(trace_id=self.trace_id,order_id=identifier,file=name,sha256=digest,
                                status='SAVED_WITH_GAPS' if missing else 'SAVED', missing=missing)
        except Exception:
            self.failed=True
            self.published=dict(trace_id=self.trace_id,order_id=order['order_id'],status='TRACE_UNAVAILABLE')
        return self.published

def discovery(request,response,pointer,start):
    state=CURRENT.get()
    if state and request['operation']=='DISCOVER':
        trace,parent,refs=state
        trace.spans.append(observation('drs.discover','customer',trace.trace_id,secrets.token_hex(8),parent,start,time.time_ns(),
            [('radik.request.id',request['request_id']),('radik.drs.response.sha256',ref_digest(response)),
             ('radik.menu.pointer',pointer)],kind=3))

def safe_order(value):
    return type(value) is str and re.fullmatch('gameorder:[0-9a-f]{64}',value)

def public_outcome(envelope):
    body=envelope['value']
    receipt=body.get('merchant_statement') or body.get('receipt')
    if not isinstance(receipt,dict):return None
    order=receipt['value']['order_id']
    if not safe_order(order):return None
    return order,ref_digest(receipt)

def server_result(frame,envelope):
    """The bank can persist a completed observation before deliberately dropping its response."""
    request=getattr(frame,'trace_request',None)
    if not request:return None
    outcome=public_outcome(envelope)
    if not outcome:return None
    tid,parent,role,operation,start=request
    order,digest=outcome
    summary=[tid,secrets.token_hex(8),parent,role,operation,start,time.time_ns(),order,digest]
    if role=='bank' and operation=='POST':
        path=frame.context.folder/('otel-post-'+tid+'-'+order.split(':')[1]+'.json')
        if not path.exists():files.save(path,summary,private=True)
    return summary

def outgoing(frame,version,kind,value):
    if version not in PEERS:return {}
    role=frame.context.identity['role']
    peer=PEERS[version]
    state=CURRENT.get()
    if role=='customer' and frame.peer==peer and state and kind in ('POST','RECONCILE','REQUEST'):
        trace,parent,_=state
        frame.trace_rpc=(trace.trace_id,secrets.token_hex(8),parent,peer,kind,time.time_ns())
        return {'traceparent':'00-'+trace.trace_id+'-'+frame.trace_rpc[1]+'-01'}
    if role!=peer or frame.peer!='customer' or kind!='RESPONSE' or not getattr(frame,'trace_request',None):return {}
    row=server_result(frame,value)
    if not row:return {}
    result=[row]
    if row[4]=='RECONCILE':
        path=frame.context.folder/('otel-post-'+row[0]+'-'+row[7].split(':')[1]+'.json')
        if path.exists():result.append(json.loads(files.read(path,private=True)))
    return {'traceObservations':result}

def incoming(frame,msg):
    version,kind=msg['version'],msg['kind']
    if version not in PEERS:return
    role=frame.context.identity['role']
    peer=PEERS[version]
    if set(msg)=={'version','kind','value','traceparent'} and role==peer and frame.peer=='customer' and kind in ('POST','RECONCILE','REQUEST'):
        value=msg.pop('traceparent')
        match=PARENT.fullmatch(value) if type(value) is str else None
        if match and int(match[1],16) and int(match[2],16):
            frame.trace_request=(match[1],match[2],role,kind,time.time_ns())
    elif set(msg)=={'version','kind','value','traceObservations'} and role=='customer' and frame.peer==peer and kind=='RESPONSE':
        rows=msg.pop('traceObservations')
        active=CURRENT.get()
        if active and getattr(frame,'trace_rpc',None):
            trace,rpc=active[0],frame.trace_rpc
            join=public_outcome(msg['value'])
            if not join or type(rows) is not list or not 1<=len(rows)<=2:
                trace.failed=True
                return
            for row in rows:
                if (type(row) is not list or len(row)!=9 or row[0]!=trace.trace_id or row[3]!=peer
                    or not all(type(v) is str and re.fullmatch('[0-9a-f]{16}',v) for v in row[1:3])
                    or not all(type(t) is int and 0<t<2**64 for t in row[5:7]) or row[6]<row[5]
                    or tuple(row[7:])!=join):
                    trace.failed=True
                    continue
                # A recovered original observation joins its own earlier client RPC, order and signed receipt.
                expected=(row[4]==rpc[4] and row[2]==rpc[1]) or (peer=='bank' and rpc[4]=='RECONCILE' and row[4]=='POST'
                    and any(span['spanId']==row[2] and span['name']=='bank.post' for _,span in trace.spans))
                if not expected:
                    trace.failed=True
                    continue
                if not any(span['spanId']==row[1] for _,span in trace.spans):
                    trace.spans.append(observation(peer+'.'+row[4].lower()+'.handle',peer,*row[:3],row[5],row[6],
                        [('radik.order.id',join[0]),('radik.signed.document.sha256',join[1])],kind=2))

def rpc_closed(frame):
    state=CURRENT.get()
    rpc=getattr(frame,'trace_rpc',None)
    if state and rpc:
        tid,sid,parent,role,operation,start=rpc
        state[0].spans.append(observation(role+'.'+operation.lower(),'customer',tid,sid,parent,start,time.time_ns(),
                                         kind=3,status=0))
        frame.trace_rpc=None

def optional(operation,*args):
    try:return operation(*args)
    except Exception:
        active=CURRENT.get()
        if active:active[0].failed=True
        return None
