"""Actual checkout receiver/SQLite/native executor, public network response only."""
import time
from . import checkout_bank_service as accepted,checkout_statement as statements
from . import checkout_protocol as p,network08_menu as m,game_bank_action as action
c=p.c

class Bank(accepted.Bank):
    def __init__(self,folder,cap,keys,boot,epoch,instrument,context,*,withhold_ack=True,second_order=False,scene=False):
        super().__init__(folder,cap,keys,boot,epoch,instrument,withhold_ack=withhold_ack,shared=scene==m.SHARED_SALE,quote_cart=scene in (m.WALLET_QUOTE,m.SHARED_SALE))
        self.context=context
        self.second_order=second_order
        # Restarted bank receives a new roster; historical offer evidence was
        # admitted under the immutable original menu roster, never the new one.
        self.recipient_policy=m.policies(boot['public_keys']['pizzeria'],transport_binding=boot['menu_roster_sha256'],scene=scene)['recipient']
    def current(self,operation):
        self.context.current()
        scope=super().current(operation)
        c.require(scope['key_id']==self.cap.key_id and scope['source_build']==self.context.config['source_build'],'network08_bank_current_key_source')
        return scope
    def authenticate(self,envelope):
        if not self.second_order:
            return super().authenticate(envelope)
        request=c.verify(envelope,self.boot['public_keys']['customer'],'GAME_REQUEST',p.POLICY_SHA)
        p.validate_request(request,bank_key_id=self.cap.key_id,now=int(time.time()),allow_cart=True,quote_cart=self.ledger.quote_cart)
        if p.is_cart(request['order']):
            c.require((request['order']['version']==p.SHARED_CART_VERSION)==
                      (self.recipient_policy.get('shared_sale') is True),'network_shared_bank_order_profile')
            self.current('READ_GAME_OUTCOME' if self.ledger.quote_cart and request['op']=='RECONCILE' else 'GAME_CART_SCOPE')
            c.require(request['order']['run_id']==self.boot['run_id'],'network11_bank_cart_run')
        return request
    def source(self,request):
        if not p.is_cart(request['order']):
            return super().source(request)
        from . import network11_cart
        self.current('GAME_CART_SCOPE')
        return network11_cart.check_agreement(request['order'],request['evidence'],self.recipient_policy,
            int(time.time()),m._read(self.imports.path)['highwater'],self.imports.conflicts())
    def response(self,request,state,*,receipt=None,merchant_statement=None,reason=None,duplicate=False):
        # Exact accepted Bank.handle, native proof and private receipt remain in
        # local durable custody. No balance/private reason crosses this channel.
        value=dict(version='green.network08_bank_response.v01',request_ref=request['request_id'],
            order_id=None if request['order'] is None else request['order']['order_id'],bank=p.BANK_ROOT,recipient=p.CUSTOMER,
            state=state,merchant_statement=merchant_statement,duplicate=duplicate,epoch=self.epoch,
            reason=None if reason is None else 'GAME_REQUEST_NOT_ACCEPTED')
        return c.sign(self.cap,self.keys,'NETWORK08_BANK_RESPONSE',value,p.POLICY_SHA)
