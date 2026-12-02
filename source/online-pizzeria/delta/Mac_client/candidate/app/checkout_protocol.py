"""Closed authenticated local game messages; never a banking or provider connector."""
import os
import re
import select
import struct
import time
from hedgehog.external_drs import gate5_contracts_v01 as c

BANK_ROOT='root:radik:game_bank'
PIZZERIA='root:radik:pizzeria'
CUSTOMER='root:radik:customer'
POLICY=dict(version='green.private_checkout_policy.v01',currency='GAME_EUR',payer=CUSTOMER,payee=PIZZERIA,
    bank=BANK_ROOT,max_orders=2,max_debits=2,max_total_debit_minor=6000,
    max_order_amount_minor=3000,real_money=False,fulfillment=False)
POLICY_SHA=c.sha(POLICY)
QUOTE_CART_POLICY=dict(POLICY,version='green.private_checkout_quote_cart_policy.v01',max_orders=1,
    max_debits=1,max_total_debit_minor=6700,max_order_amount_minor=6700)
SHARED_CART_POLICY=dict(QUOTE_CART_POLICY,version='green.shared_world_checkout_policy.v02',
    max_orders=8,max_debits=8,max_total_debit_minor=8000)
ORDER_FIELDS=('version','order_id','run_id','intent_id','draft_id','draft_sha256','offer_pointer_ref',
    'offer_body_sha256','consumed_work_ref','item','quantity','amount_minor','currency','payer','payee',
    'bank','confirmed_at','valid_until','source_revision')


CART_VERSION='green.checkout_cart_order.v02'
QUOTE_CART_VERSION='green.checkout_quote_cart_order.v03'
SHARED_CART_VERSION='green.shared_world_cart_order.v01'
CART_FIELDS=tuple(name for name in ORDER_FIELDS if name not in ('item','quantity'))+('lines','cart_sha256')


def is_cart(order):
    return type(order) is dict and order.get('version') in (CART_VERSION,QUOTE_CART_VERSION,SHARED_CART_VERSION)


def is_quote_cart(order):
    return type(order) is dict and order.get('version') in (QUOTE_CART_VERSION,SHARED_CART_VERSION)


def cart_total(lines):
    c.require(type(lines) is list and 1<=len(lines)<=8,'cart_line_count')
    names=[]
    total=0
    for row in lines:
        c.shape(row,('item','quantity','unit_price_minor','amount_minor'))
        name=row['item']
        c.require(type(name) is str and re.fullmatch(r'[a-z][a-z0-9 -]{0,31}',name)
            and name==name.strip(),'cart_item_name')
        quantity,price=row['quantity'],row['unit_price_minor']
        c.require(type(quantity) is int and 1<=quantity<=10
            and type(price) is int and 1<=price<=100000
            and type(row['amount_minor']) is int and row['amount_minor']==c.mul(quantity,price),
            'cart_line_arithmetic')
        names.append(name)
        total+=row['amount_minor']
    c.require(names==sorted(set(names)),'cart_line_order_or_duplicate')
    return total


RECEIPT_FIELDS=('version','state','order_id','order_sha256','payer','payee','amount_minor','currency','draft_id',
    'draft_sha256','offer_pointer_ref','offer_body_sha256','consumed_work_ref','bank','balance_before_minor','balance_after_minor',
    'reason','packet_ref','root_decision_ref','simulated','fulfillment','effect_core_sha256','native_proof_sha256','native_receipt_ref','receipt_id')


def validate_order(order,*,identity=True):
    cart=is_cart(order)
    c.shape(order,CART_FIELDS if cart else ORDER_FIELDS)
    c.require(cart or order['version']=='green.checkout_order.v01','game_order_version')
    for name in ('order_id','run_id','intent_id','draft_id','offer_pointer_ref','consumed_work_ref','payer','payee','bank'):
        c.ref(order[name])
    for name in ('draft_sha256','offer_body_sha256'):c.hash_value(order[name])
    c.require(type(order['amount_minor']) is int and 0<order['amount_minor']<=1000000
        and order['currency']=='GAME_EUR','game_order_values')
    if cart:
        c.require(cart_total(order['lines'])==order['amount_minor'] and order['cart_sha256']==c.sha(order['lines']),
            'cart_order_amount_and_lines')
    else:
        c.require((order['item']=='margherita' or (order['item']=='pepperoni' and order['source_revision']==1))
            and type(order['quantity']) is int and 1<=order['quantity']<=10,'game_order_values')
    c.require(type(order['confirmed_at']) is int and type(order['valid_until']) is int
        and order['confirmed_at']<order['valid_until'],'game_order_time_shape')
    revisions=range(2,7) if order['version']==SHARED_CART_VERSION else (2,) if order['version']==QUOTE_CART_VERSION else (3,) if cart else (1,2)
    c.require(type(order['source_revision']) is int and order['source_revision'] in revisions,'checkout_order_revision')
    if identity:c.require(order['order_id']=='gameorder:'+c.sha({k:v for k,v in order.items() if k!='order_id'}),'game_order_identity')


def request(op,order,bank_key_id,*,evidence=None,quote_cart=False):
    c.require(op in ('POST','RECONCILE','CLOSE'),'game_request_operation')
    now=int(time.time())
    value=dict(version='green.checkout_request.v01',op=op,order=order,evidence=evidence,
        bank_key_id=bank_key_id,payer=CUSTOMER,recipient=BANK_ROOT,
        policy_sha256=c.sha(SHARED_CART_POLICY if is_cart(order) and order['version']==SHARED_CART_VERSION else QUOTE_CART_POLICY) if quote_cart else POLICY_SHA,
        nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
    value['request_id']='gamerequest:'+c.sha(value)
    return value


def validate_request(value,*,bank_key_id,now,allow_cart=False,quote_cart=False):
    c.shape(value,('version','op','order','evidence','bank_key_id','payer','recipient','policy_sha256',
        'nonce','issued_at','deadline','request_id'))
    c.require(value['version']=='green.checkout_request.v01' and value['op'] in ('POST','RECONCILE','CLOSE'),'game_request_shape')
    c.require(value['request_id']=='gamerequest:'+c.sha({k:v for k,v in value.items() if k!='request_id'}),'game_request_identity')
    c.hash_value(value['nonce'])
    c.require(value['payer']==CUSTOMER and value['recipient']==BANK_ROOT and value['bank_key_id']==bank_key_id
        and value['policy_sha256']==(c.sha(SHARED_CART_POLICY if is_cart(value['order']) and value['order']['version']==SHARED_CART_VERSION else QUOTE_CART_POLICY) if quote_cart else POLICY_SHA),'game_request_address')
    c.require(type(value['issued_at']) is int and type(value['deadline']) is int
        and value['issued_at']<=now<value['deadline']<=value['issued_at']+60,'game_request_expired')
    if value['op']=='CLOSE':c.require(value['order'] is None and value['evidence'] is None,'game_close_fields')
    else:
        c.require(quote_cart==is_quote_cart(value['order'])
            and (quote_cart or allow_cart or not is_cart(value['order'])),'game_cart_scope_required')
        validate_order(value['order'],identity=False)


class Channel:
    """Framing wait bounds incomplete external messages, never human/local work."""
    KINDS=('REQUEST','RESPONSE','NOTICE','NOTICE_ACK')
    def __init__(self,read_fd,write_fd,folder):
        self.read_fd,self.write_fd,self.folder=read_fd,write_fd,folder
        folder.mkdir(exist_ok=True);self.sent=self.received=0
    def send(self,kind,value):
        c.require(kind in self.KINDS,'game_channel_kind')
        raw=c.canonical(dict(version='green.game_wire.v01',kind=kind,value=value));c.decode(raw)
        c.require(len(raw)<=c.WIRE_MAX,'game_channel_bound')
        self.sent+=1
        (self.folder/('sent_%03d.json'%self.sent)).write_bytes(raw)
        data=struct.pack('!I',len(raw))+raw
        while data:
            count=os.write(self.write_fd,data);c.require(count>0,'game_pipe_write');data=data[count:]
    def exact(self,size):
        data=b''
        while len(data)<size:
            c.require(select.select([self.read_fd],[],[],60)[0],'game_external_frame_wait')
            chunk=os.read(self.read_fd,size-len(data))
            if not chunk:raise EOFError('game_peer_closed_without_confirmation')
            data+=chunk
        return data
    def receive(self):
        size=struct.unpack('!I',self.exact(4))[0];c.require(0<size<=c.WIRE_MAX,'game_channel_bound')
        raw=self.exact(size);msg=c.decode(raw);c.shape(msg,('version','kind','value'))
        c.require(msg['version']=='green.game_wire.v01' and msg['kind'] in self.KINDS,'game_wire_domain')
        self.received+=1;(self.folder/('received_%03d.json'%self.received)).write_bytes(raw)
        return msg
