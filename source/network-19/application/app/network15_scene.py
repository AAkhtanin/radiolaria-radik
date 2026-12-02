"""One explicit training debit and read-only original-statement recovery."""
from . import network10_scene as base
from .network15_bank_context import alias

p,m,c,identity,statements,action = base.p,base.m,base.c,base.identity,base.statements,base.action


class PizzeriaView(base.OwnerScene):
    routes = ('network15_read_only',)

    def snapshot(self):
        return dict(super().snapshot(),bank_exercise=True)

    def command(self,name,body):
        raise ValueError('network15_pizzeria_observation_only')


class CustomerScene(base.CustomerScene):
    routes = ('discover','confirm','reconcile_payment','quit')

    def __init__(self,*args):
        super().__init__(*args,scene='bank_exercise')
        self.payment_order = None
        self.reconcile_attempted = False

    def snapshot(self):
        value = super().snapshot()
        recovery = (self.checkout_status == 'BANK_DELIVERY_UNKNOWN' and not self.reconcile_attempted
                    and (self.folder/'bank_recovery.json').is_file())
        value.update(bank_exercise=True,
            payment_order=None if self.payment_order is None else dict(order_alias=alias(self.payment_order['order_id']),
                order_id=self.payment_order['order_id'],amount_minor=self.payment_order['amount_minor'],
                currency=self.payment_order['currency']),
            reconciliation_available=bool(recovery),customer_received_tickets=0)
        return value

    def buy_first(self,intent):
        c.require(not self.attempted and self.prompt is not None and self.offer['revision']==1,
                  'network15_one_exact_checkout')
        order,evidence = self.confirm(m.MENU_TASKS[1],self.record,self.initial_draft,self.prompt,dict(kind='CONFIRM',intent=intent))
        self.attempted = True
        self.payment_order = order
        self.checkout_status = 'OUTCOME_UNCONFIRMED_NO_RETRY'
        response,_ = self.bank_client.request('POST',order,evidence)
        if response is None:
            self.checkout_status = 'BANK_DELIVERY_UNKNOWN'
            base.status.persist(self.folder,'BANK_ACK_LOST',order,None,None,self.bank_client.initial_bank,
                                (self.kitchen_client.initial_kitchen,))
            return
        if response['state'] == 'POSTED':
            # The selected demonstration expected a lost acknowledgement.
            # Preserve the actual reply as received and keep the kitchen out.
            statement = response['merchant_statement']
            statements.verify(statement,order,(self.bank_client.initial_bank,))
            identity.save(self.folder/'unexpected_direct_statement.json',dict(order=order,statement=statement))
            self.checkout_status = 'PAYMENT_CONFIRMED'
        else:
            self.checkout_status = response['state']

    def reconcile_payment(self,body):
        c.shape(body,('order_id',))
        order = self.payment_order
        c.require(order is not None and order['order_id']==body['order_id'] and self.snapshot()['reconciliation_available'],
                  'network15_current_read_only_payment')
        self.reconcile_attempted = True
        self.bank_client.recovery = True
        response,_ = self.bank_client.request('RECONCILE',order)
        c.require(response and response['state']=='POSTED' and response['duplicate'] is True,
                  'network15_original_statement_unconfirmed')
        statement = response['merchant_statement']
        verified = statements.verify(statement,order,(self.bank_client.initial_bank,))
        scope = action.current_owner()
        review = action.scoped_review('network15:bank_read:'+c.sha(statement),dict(order=order,statement=verified),
            dict(exact_order=True,original_issuer_verified=True,current_read_authority=True),
            root=p.CUSTOMER,task=order['order_id'],consent_ref='permission:network15_read:'+c.sha(scope))
        c.require(review[2].decision=='ACCEPT','network15_customer_bank_read_root')
        identity.save(self.folder/'accepted_statement.json',dict(order=order,statement=statement,review=action.root_plain(review)))
        self.checkout_status = 'PAYMENT_CONFIRMED'

    def command(self,name,body):
        if name == 'reconcile_payment':
            return self.reconcile_payment(body)
        return super().command(name,body)
