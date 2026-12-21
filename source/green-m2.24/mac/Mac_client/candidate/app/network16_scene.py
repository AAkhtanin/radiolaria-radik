"""Integrated menu decisions and two purchases under the original owner identities."""
from . import network12_scene as progress, network14_scene as proposal
from . import network10_scene as menu, network08_status as status

c = menu.c


class Merchant(proposal.ProposalOwner):
    routes = proposal.ProposalOwner.routes + ('publish',)

    def snapshot(self):
        state = super().snapshot()
        state['ordinary_edit_available'] = state['revision']==2 and self.outcome is not None and self.outcome['status']=='PUBLISHED'
        return state

    def command(self, name, body):
        if name != 'publish':
            return super().command(name,body)
        c.require(self.snapshot()['ordinary_edit_available'],'network16_signed_proposal_must_finish_first')
        return menu.OwnerScene.command(self,name,body)


class Customer(progress.CustomerScene):
    routes = progress.CustomerScene.routes + ('reconcile_payment','submit_first_ticket')

    def __init__(self,*args):
        super().__init__(*args,scene=menu.m.INTEGRATED)
        self.first = None
        self.statement = None
        self.payment_read_used = False
        self.first_ticket_used = False
        self.cart_read_used = False

    def snapshot(self):
        value = super().snapshot()
        order = None if self.first is None else self.first[0]
        value.update(bank_exercise=True, integrated_scene=True,
            payment_order=None if order is None else dict(order_id=order['order_id'],
                order_alias='order-'+order['order_id'].split(':',1)[1][:12],
                amount_minor=order['amount_minor'],currency=order['currency']),
            reconciliation_available=self.checkout_status=='BANK_DELIVERY_UNKNOWN' and order is not None
                and not self.payment_read_used and self.cart_payment is None,
            first_ticket_available=self.checkout_status=='PAYMENT_CONFIRMED' and self.statement is not None
                and not self.first_ticket_used,
            customer_received_payments=int(self.statement is not None)+int(self.cart_payment is not None))
        if self.cart_result and self.cart_result['kitchen']=='UNKNOWN' and not self.cart_read_used:
            value['reconcile_order_id'] = self.cart_result['order_id']
        return value

    def buy_first(self,intent):
        c.require(not self.attempted and self.prompt is not None and self.offer['revision']==1,
                  'network16_one_exact_first_checkout')
        order,evidence = self.confirm(menu.m.MENU_TASKS[1],self.record,self.initial_draft,self.prompt,
                                     dict(kind='CONFIRM',intent=intent))
        self.attempted = True
        self.first = order,evidence
        self.checkout_status = 'OUTCOME_UNCONFIRMED_NO_RETRY'
        response,_ = self.bank_client.request('POST',order,evidence)
        if response is None:
            self.checkout_status = 'BANK_DELIVERY_UNKNOWN'
            status.persist(self.folder,'BANK_ACK_LOST',order,None,None,self.bank_client.initial_bank,
                           (self.kitchen_client.initial_kitchen,))
        else:
            # Record the observed response as delivered; it does not qualify
            # for the intentional withheld-acknowledgement demonstration.
            self.checkout_status = response['state']
            menu.identity.save(self.folder/'network16_unexpected_direct_response.json',
                               dict(order_id=order['order_id'],state=response['state']))

    def reconcile_payment(self,body):
        c.shape(body,('order_id',))
        c.require(self.snapshot()['reconciliation_available'] and self.first[0]['order_id']==body['order_id'],
                  'network16_original_payment_read_scope')
        order,_ = self.first
        self.payment_read_used = True
        response,_ = self.bank_client.request('RECONCILE',order)
        c.require(response and response['state']=='POSTED' and response['duplicate'] is True,
                  'network16_original_statement_unconfirmed')
        statement = response['merchant_statement']
        verified = menu.statements.verify(statement,order,(self.bank_client.initial_bank,))
        scope = menu.action.current_owner()
        review = menu.action.scoped_review('network16:bank_read:'+c.sha(statement),dict(order=order,statement=verified),
            dict(exact_order=True,original_issuer_verified=True,current_read_authority=True),
            root=menu.p.CUSTOMER,task=order['order_id'],consent_ref='permission:network16_bank_read:'+c.sha(scope))
        c.require(review[2].decision=='ACCEPT','network16_customer_bank_read_root')
        menu.identity.save(self.folder/'accepted_statement.json',dict(order=order,statement=statement,
                           review=menu.action.root_plain(review)))
        self.statement = statement
        self.checkout_status = 'PAYMENT_CONFIRMED'

    def submit_first_ticket(self,body):
        c.shape(body,('order_id',))
        c.require(self.snapshot()['first_ticket_available'] and self.first[0]['order_id']==body['order_id'],
                  'network16_first_ticket_once')
        order,evidence = self.first
        self.first_ticket_used = True
        self.checkout_status = 'KITCHEN_DELIVERY_UNKNOWN'
        response,_ = self.kitchen_client.request('ACCEPT',order,self.statement,evidence)
        c.require(response and response['state']=='TICKET_ISSUED','network16_first_kitchen_unconfirmed')
        receipt = response['receipt']
        validated = menu.kitchen.verify_receipt(receipt,order,self.statement,(self.kitchen_client.initial_kitchen,))
        review = menu.action.scoped_review('network16:first_ticket:'+c.sha(receipt),dict(order=order,ticket=validated),
            dict(first_confirmed_order=True,exact_applicable_ticket=True,original_kitchen_issuer=True),
            root=menu.p.CUSTOMER,task=order['order_id'],consent_ref='permission:network16_first_kitchen:'+c.sha(menu.action.current_owner()))
        c.require(review[2].decision=='ACCEPT','network16_first_ticket_root')
        menu.identity.save(self.folder/'network10_purchase.json',dict(order=order,statement=self.statement,receipt=receipt,
                           review=menu.action.root_plain(review)))
        self.received = menu.purchase_view(order,validated)
        self.checkout_status = 'TICKET_RECEIVED'

    def reconcile_cart(self,body):
        c.shape(body,('order_id',))
        c.require(self.cart_payment is not None and self.snapshot()['reconcile_order_id']==body['order_id'],
                  'network16_original_cart_read_scope')
        order,statement = self.cart_payment
        c.require(menu.read(self.folder,'network11_cart_payment.json')==dict(order=order,statement=statement),
                  'network16_original_cart_payment_custody')
        self.cart_read_used = True
        response,_ = self.kitchen_client.request('RECONCILE',order,statement)
        c.require(response and response['state']=='TICKET_ISSUED' and response['duplicate'] is True,
                  'network16_original_cart_ticket_unconfirmed')
        self.accept_cart_ticket(order,statement,response['receipt'])
        status.persist(self.folder,'KITCHEN_RECONCILED',order,statement,response['receipt'],
                       self.bank_client.initial_bank,(self.kitchen_client.initial_kitchen,))

    def command(self,name,body):
        if name=='reconcile_payment':
            return self.reconcile_payment(body)
        if name=='submit_first_ticket':
            return self.submit_first_ticket(body)
        return super().command(name,body)
