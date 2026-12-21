"""Closed authenticated local game messages; never a banking or provider connector."""
import os
import select
import struct
import time
from hedgehog.external_drs import gate5_contracts_v01 as c

BANK_ROOT='root:radik:game_bank'
PIZZERIA='root:radik:pizzeria'
CUSTOMER='root:radik:customer'
POLICY=dict(version='green.game_bank_policy.v01',currency='GAME_EUR',payer=CUSTOMER,payee=PIZZERIA,
    bank=BANK_ROOT,initial_balance_minor=3000,max_orders=2,max_debits=2,max_total_debit_minor=6000,
    max_order_amount_minor=3000,real_money=False,fulfillment=False)
POLICY_SHA=c.sha(POLICY)
ORDER_FIELDS=('version','order_id','run_id','intent_id','draft_id','draft_sha256','offer_pointer_ref',
    'offer_body_sha256','consumed_work_ref','item','quantity','amount_minor','currency','payer','payee',
    'bank','confirmed_at','valid_until')


RECEIPT_FIELDS=('version','state','order_id','order_sha256','payer','payee','amount_minor','currency','draft_id',
    'draft_sha256','offer_pointer_ref','offer_body_sha256','consumed_work_ref','bank','balance_before_minor','balance_after_minor',
    'reason','packet_ref','root_decision_ref','simulated','fulfillment','effect_core_sha256','native_proof_sha256','native_receipt_ref','receipt_id')


def validate_order(order,*,identity=True):
    c.shape(order,ORDER_FIELDS)
    c.require(order['version']=='green.game_order.v01','game_order_version')
    for name in ('order_id','run_id','intent_id','draft_id','offer_pointer_ref','consumed_work_ref','payer','payee','bank'):
        c.ref(order[name])
    for name in ('draft_sha256','offer_body_sha256'):c.hash_value(order[name])
    c.require(order['item']=='margherita' and type(order['quantity']) is int and 1<=order['quantity']<=10
        and type(order['amount_minor']) is int and 0<order['amount_minor']<=1000000
        and order['currency']=='GAME_EUR','game_order_values')
    c.require(type(order['confirmed_at']) is int and type(order['valid_until']) is int
        and order['confirmed_at']<order['valid_until'],'game_order_time_shape')
    if identity:c.require(order['order_id']=='gameorder:'+c.sha({k:v for k,v in order.items() if k!='order_id'}),'game_order_identity')


def request(op,order,bank_key_id,*,evidence=None):
    c.require(op in ('POST','RECONCILE','CLOSE'),'game_request_operation')
    now=int(time.time())
    value=dict(version='green.game_request.v01',op=op,order=order,evidence=evidence,
        bank_key_id=bank_key_id,payer=CUSTOMER,recipient=BANK_ROOT,policy_sha256=POLICY_SHA,
        nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
    value['request_id']='gamerequest:'+c.sha(value)
    return value


def validate_request(value,*,bank_key_id,now):
    c.shape(value,('version','op','order','evidence','bank_key_id','payer','recipient','policy_sha256',
        'nonce','issued_at','deadline','request_id'))
    c.require(value['version']=='green.game_request.v01' and value['op'] in ('POST','RECONCILE','CLOSE'),'game_request_shape')
    c.require(value['request_id']=='gamerequest:'+c.sha({k:v for k,v in value.items() if k!='request_id'}),'game_request_identity')
    c.hash_value(value['nonce'])
    c.require(value['payer']==CUSTOMER and value['recipient']==BANK_ROOT and value['bank_key_id']==bank_key_id
        and value['policy_sha256']==POLICY_SHA,'game_request_address')
    c.require(type(value['issued_at']) is int and type(value['deadline']) is int
        and value['issued_at']<=now<value['deadline']<=value['issued_at']+60,'game_request_expired')
    if value['op']=='CLOSE':c.require(value['order'] is None and value['evidence'] is None,'game_close_fields')
    else:validate_order(value['order'],identity=False)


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
