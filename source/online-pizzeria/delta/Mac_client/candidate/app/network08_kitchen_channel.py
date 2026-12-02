"""Separate explicit kitchen-connection epoch; immutable menu roster is not reset."""
from dataclasses import dataclass
from pathlib import Path
import os,time
from . import network08_transport as t,network08_identity as identity,network08_menu as m
from . import checkout_protocol as p,game_bank_action as a
c=p.c

@dataclass(frozen=True)
class Enrollment:
    folder:Path
    config_bytes:bytes
    approval_name:str
    approval_bytes:bytes
    original_kitchen_bytes:bytes
    @classmethod
    def acquire(cls,folder,original,*,recovery=False):
        folder=Path(folder);m.current_owner_scope();a.current_owner()
        name='kitchen_recovery.json' if recovery else 'trusted/kitchen.json'
        raw=identity.read(folder/name);kitchen=c.decode(raw)
        if recovery:
            c.shape(kitchen,('version','previous_export_sha256','peer'))
            c.require(kitchen['version']=='green.network08_kitchen_reenrollment.v01'
                and kitchen['previous_export_sha256']==c.sha(original['peers']['kitchen']),'network08_kitchen_previous_anchor')
            kitchen=kitchen['peer']
        identity.public(kitchen,original['source_build'])
        c.require(kitchen['role']=='kitchen' and kitchen['run_id']==original['run_id'],'network08_kitchen_enrollment_session')
        if recovery:c.require(kitchen['instance']!=original['peers']['kitchen']['instance'],'network08_kitchen_new_epoch_required')
        else:c.require(kitchen==original['peers']['kitchen'],'network08_kitchen_initial_enrollment')
        config=c.decode(c.canonical(original));config['peers']['kitchen']=kitchen
        return cls(folder,c.canonical(config),name,raw,c.canonical(original['peers']['kitchen']))
    def check(self):
        m.current_owner_scope();grant=a.current_owner()
        c.require(grant['root']==p.CUSTOMER and 'READ_KITCHEN_OUTCOME' in grant['capabilities'],'network08_kitchen_customer_read_scope')
        c.require(self.folder==m._OWNER_SCOPE[0] and self.approval_name in ('trusted/kitchen.json','kitchen_recovery.json'),'network08_kitchen_enrollment_owned_domain')
        c.require(identity.read(self.folder/self.approval_name)==self.approval_bytes,'network08_kitchen_enrollment_changed')
        original=c.decode(m._OWNER_SCOPE[3].config_bytes)
        c.require(c.canonical(original['peers']['kitchen'])==self.original_kitchen_bytes,'network08_kitchen_initial_anchor_changed')
        value=c.decode(self.approval_bytes)
        if self.approval_name=='kitchen_recovery.json':
            c.shape(value,('version','previous_export_sha256','peer'))
            c.require(value['version']=='green.network08_kitchen_reenrollment.v01' and value['previous_export_sha256']==c.sha(original['peers']['kitchen']),'network08_kitchen_approval_predecessor')
            peer=value['peer'];c.require(peer['instance']!=original['peers']['kitchen']['instance'],'network08_kitchen_new_epoch_required')
        else:peer=value
        identity.public(peer,original['source_build'])
        c.require(peer['role']=='kitchen' and peer['run_id']==original['run_id'],'network08_kitchen_current_peer_scope')
        original['peers']['kitchen']=peer
        c.require(c.canonical(original)==self.config_bytes,'network08_kitchen_derived_roster_changed')
        return grant

class Context(t.Context):
    def __init__(self,folder,config,own,cap,keys,enrollment,*,capture_plaintext=True):
        c.require(type(enrollment) is Enrollment and c.canonical(config)==enrollment.config_bytes,'network08_kitchen_enrollment_origin')
        self.enrollment=enrollment
        super().__init__(folder,config,own,cap,keys,capture_plaintext=capture_plaintext)
        self.sequence=time.monotonic_ns()
    def current(self):
        grant=self.enrollment.check()
        c.require(c.canonical(self.config)==self.enrollment.config_bytes and c.canonical(self.identity)==self.own_raw,
            'network08_kitchen_current_connection_changed')
        c.require(grant['key_id']==self.cap.key_id,'network08_kitchen_current_signer')
        return grant

class Client:
    def __init__(self,folder,original,own,cap,keys,network,*,second_order=False,capture_plaintext=True,quote_cart=False,shared=False):
        self.folder,self.original,self.own,self.cap,self.keys=folder,original,own,cap,keys
        self.network=network
        self.second_order=second_order
        self.quote_cart=quote_cart
        self.shared=shared
        self.capture_plaintext=capture_plaintext
        self.initial_kitchen=original['peers']['kitchen']['public_keys'];self.recovery=False;self.secondary_reporting=[]
    def request(self,op,order,bank_statement,evidence=None):
        scope=a.current_owner();m.current_owner_scope()
        needed='REQUEST_KITCHEN_TICKET' if op=='ACCEPT' else 'RECONCILE_KITCHEN_TICKET'
        c.require(needed in scope['capabilities'],'network08_kitchen_customer_operation_scope')
        enrolled=Enrollment.acquire(self.folder,self.original,recovery=self.recovery);config=c.decode(enrolled.config_bytes)
        if self.recovery:self.network.admit_kitchen(enrolled)
        context=Context(self.folder,config,self.own,self.cap,self.keys,enrolled,capture_plaintext=self.capture_plaintext)
        context.route=self.network.destination
        if self.recovery and not(self.folder/'kitchen_enrollment_receipt.json').exists():
            m._save(self.folder/'kitchen_enrollment_receipt.json',c.sign(self.cap,self.keys,'NETWORK08_KITCHEN_REENROLLMENT_RECORD',
                dict(previous_export_sha256=c.sha(self.original['peers']['kitchen']),peer=config['peers']['kitchen']),c.sha(self.original)))
        from . import network08_kitchen_protocol as k
        policy_sha=c.sha(k.policy(self.second_order,quote_cart=self.quote_cart,shared=self.shared))
        request=k.request(op,order,bank_statement,config['peers']['kitchen']['public_keys']['key_ids'][0],source=evidence,policy_sha=policy_sha)
        envelope=c.sign(self.cap,self.keys,'KITCHEN_REQUEST',request,policy_sha)
        m._save(self.folder/'kitchen_requests'/(c.sha(request)+'.json'),dict(request=request))
        frame=context.connect('kitchen')
        try:
            frame.send('green.network08_kitchen_wire.v01','REQUEST',envelope)
            try:message=frame.receive('green.network08_kitchen_wire.v01',('RESPONSE',))
            except EOFError:
                pending=dict(version='green.network08_kitchen_pending.v01',state='KITCHEN_UNKNOWN_DELIVERY',request_ref=request['request_id'],
                    order_id=order['order_id'],receipt_received=False,new_intent_allowed=False,reconcile_only=True)
                m._save(self.folder/'pending'/(c.sha(request)+'.json'),pending)
                return None,pending
            response=c.verify(message['value'],config['peers']['kitchen']['public_keys'],'KITCHEN_RESPONSE',policy_sha)
            c.shape(response,('version','request_ref','order_id','merchant','recipient','state','receipt','reason','duplicate','epoch'))
            c.require(response['version']=='green.kitchen_response.v01' and response['request_ref']==request['request_id']
                and response['order_id']==order['order_id'] and response['merchant']==p.PIZZERIA and response['recipient']==p.CUSTOMER,'network08_kitchen_response_join')
            m._save(self.folder/'kitchen_responses'/(c.sha(request)+'.json'),dict(request=request,response=message['value'],
                authenticated_kitchen_instance=config['peers']['kitchen']['instance'],original_ticket_issuer_keys=self.initial_kitchen))
            return response,request
        finally:
            frame.close();self.secondary_reporting.extend(context.secondary_reporting)
