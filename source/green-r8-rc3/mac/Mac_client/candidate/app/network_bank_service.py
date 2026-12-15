"""Actual checkout receiver/SQLite/native executor, public network response only."""
import time
from . import checkout_bank_service as accepted,checkout_statement as statements
from . import checkout_protocol as p,network_game_menu as m,game_bank_action as action
c=p.c

class Bank(accepted.Bank):
    def __init__(self,folder,cap,keys,boot,epoch,instrument,context):
        super().__init__(folder,cap,keys,boot,epoch,instrument)
        self.context=context
        self.recipient_policy=m.policies(boot['public_keys']['pizzeria'],transport_binding=context.sha)['recipient']
        # Restarted bank receives a new roster; historical offer evidence was
        # admitted under the immutable original menu roster, never the new one.
        self.recipient_policy=m.policies(boot['public_keys']['pizzeria'],transport_binding=boot['menu_roster_sha256'])['recipient']
    def current(self,operation):
        self.context.current()
        scope=super().current(operation)
        c.require(scope['key_id']==self.cap.key_id and scope['source_build']==self.context.config['source_build'],'network07_bank_current_key_source')
        return scope
    def response(self,request,state,*,receipt=None,merchant_statement=None,reason=None,duplicate=False):
        # Exact accepted Bank.handle, native proof and private receipt remain in
        # local durable custody. No balance/private reason crosses this channel.
        value=dict(version='green.network_bank_response.v01',request_ref=request['request_id'],
            order_id=None if request['order'] is None else request['order']['order_id'],bank=p.BANK_ROOT,recipient=p.CUSTOMER,
            state=state,merchant_statement=merchant_statement,duplicate=duplicate,epoch=self.epoch,
            reason=None if reason is None else 'GAME_REQUEST_NOT_ACCEPTED')
        return c.sign(self.cap,self.keys,'NETWORK_BANK_RESPONSE',value,p.POLICY_SHA)
