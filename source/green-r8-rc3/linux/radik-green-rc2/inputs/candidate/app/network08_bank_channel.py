"""Separate explicit bank-connection epoch; immutable menu roster is not reset."""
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
    original_bank_bytes:bytes
    @classmethod
    def acquire(cls,folder,original,*,recovery=False):
        folder=Path(folder);m.current_owner_scope();a.current_owner()
        name='bank_recovery.json' if recovery else 'trusted/bank.json'
        raw=identity.read(folder/name);bank=c.decode(raw)
        if recovery:
            c.shape(bank,('version','previous_export_sha256','peer'))
            c.require(bank['version']=='green.network08_bank_reenrollment.v01'
                and bank['previous_export_sha256']==c.sha(original['peers']['bank']),'network08_bank_previous_anchor')
            bank=bank['peer']
        identity.public(bank,original['source_build'])
        c.require(bank['role']=='bank' and bank['run_id']==original['run_id'],'network08_bank_enrollment_session')
        if recovery:c.require(bank['instance']!=original['peers']['bank']['instance'],'network08_bank_new_epoch_required')
        else:c.require(bank==original['peers']['bank'],'network08_bank_initial_enrollment')
        config=c.decode(c.canonical(original));config['peers']['bank']=bank
        return cls(folder,c.canonical(config),name,raw,c.canonical(original['peers']['bank']))
    def check(self):
        m.current_owner_scope();grant=a.current_owner()
        c.require(grant['root']==p.CUSTOMER and 'READ_GAME_OUTCOME' in grant['capabilities'],'network08_bank_customer_read_scope')
        c.require(self.folder==m._OWNER_SCOPE[0] and self.approval_name in ('trusted/bank.json','bank_recovery.json'),'network08_bank_enrollment_owned_domain')
        c.require(identity.read(self.folder/self.approval_name)==self.approval_bytes,'network08_bank_enrollment_changed')
        original=c.decode(m._OWNER_SCOPE[3].config_bytes)
        c.require(c.canonical(original['peers']['bank'])==self.original_bank_bytes,'network08_bank_initial_anchor_changed')
        value=c.decode(self.approval_bytes)
        if self.approval_name=='bank_recovery.json':
            c.shape(value,('version','previous_export_sha256','peer'))
            c.require(value['version']=='green.network08_bank_reenrollment.v01' and value['previous_export_sha256']==c.sha(original['peers']['bank']),'network08_bank_approval_predecessor')
            peer=value['peer'];c.require(peer['instance']!=original['peers']['bank']['instance'],'network08_bank_new_epoch_required')
        else:peer=value
        identity.public(peer,original['source_build'])
        c.require(peer['role']=='bank' and peer['run_id']==original['run_id'],'network08_bank_current_peer_scope')
        original['peers']['bank']=peer
        c.require(c.canonical(original)==self.config_bytes,'network08_bank_derived_roster_changed')
        return grant

class Context(t.Context):
    def __init__(self,folder,config,own,cap,keys,enrollment,*,capture_plaintext=True):
        c.require(type(enrollment) is Enrollment and c.canonical(config)==enrollment.config_bytes,'network08_bank_enrollment_origin')
        self.enrollment=enrollment
        super().__init__(folder,config,own,cap,keys,capture_plaintext=capture_plaintext)
        self.sequence=time.monotonic_ns()
    def current(self):
        grant=self.enrollment.check()
        c.require(c.canonical(self.config)==self.enrollment.config_bytes and c.canonical(self.identity)==self.own_raw,
            'network08_bank_current_connection_changed')
        c.require(grant['key_id']==self.cap.key_id,'network08_bank_current_signer')
        return grant

class Client:
    def __init__(self,folder,original,own,cap,keys,network):
        self.folder,self.original,self.own,self.cap,self.keys=folder,original,own,cap,keys
        self.network=network
        self.initial_bank=original['peers']['bank']['public_keys'];self.recovery=False;self.secondary_reporting=[]
    def request(self,op,order,evidence=None):
        scope=a.current_owner();m.current_owner_scope()
        needed='CONFIRM_GAME_ORDER' if op=='POST' else 'RECONCILE_GAME_ORDER'
        c.require(needed in scope['capabilities'],'network08_bank_customer_operation_scope')
        enrolled=Enrollment.acquire(self.folder,self.original,recovery=self.recovery);config=c.decode(enrolled.config_bytes)
        if self.recovery:self.network.admit_bank(enrolled)
        context=Context(self.folder,config,self.own,self.cap,self.keys,enrolled)
        context.route=self.network.destination
        if self.recovery and not(self.folder/'bank_enrollment_receipt.json').exists():
            m._save(self.folder/'bank_enrollment_receipt.json',c.sign(self.cap,self.keys,'NETWORK08_BANK_REENROLLMENT_RECORD',
                dict(previous_export_sha256=c.sha(self.original['peers']['bank']),peer=config['peers']['bank']),c.sha(self.original)))
        request=p.request(op,order,config['peers']['bank']['public_keys']['key_ids'][0],evidence=evidence)
        envelope=c.sign(self.cap,self.keys,'GAME_REQUEST',request,p.POLICY_SHA)
        m._save(self.folder/'bank_requests'/(c.sha(request)+'.json'),dict(request=request))
        frame=context.connect('bank')
        try:
            frame.send('green.network08_bank_wire.v01','REQUEST',envelope)
            try:message=frame.receive('green.network08_bank_wire.v01',('RESPONSE',))
            except EOFError:
                pending=dict(version='green.network08_bank_pending.v01',state='UNKNOWN_DELIVERY',request_ref=request['request_id'],
                    order_id=order['order_id'],receipt_received=False,new_intent_allowed=False,reconcile_only=True)
                m._save(self.folder/'pending'/(c.sha(request)+'.json'),pending)
                return None,pending
            response=c.verify(message['value'],config['peers']['bank']['public_keys'],'NETWORK08_BANK_RESPONSE',p.POLICY_SHA)
            c.shape(response,('version','request_ref','order_id','bank','recipient','state','merchant_statement','duplicate','epoch','reason'))
            c.require(response['version']=='green.network08_bank_response.v01' and response['request_ref']==request['request_id']
                and response['order_id']==order['order_id'] and response['bank']==p.BANK_ROOT and response['recipient']==p.CUSTOMER,'network08_bank_response_join')
            m._save(self.folder/'bank_responses'/(c.sha(request)+'.json'),dict(request=request,response=message['value'],
                authenticated_bank_instance=config['peers']['bank']['instance'],original_statement_issuer_keys=self.initial_bank))
            return response,request
        finally:
            frame.close();self.secondary_reporting.extend(context.secondary_reporting)
