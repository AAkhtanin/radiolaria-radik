"""Informational customer and merchant views for the private free-play fixture."""

from . import network08_menu as menu
from .network10_scene import CustomerScene, OwnerScene

c = menu.c


def initial_catalogue(bank_root):
    # Fictional starting terms. No participant can edit or publish from this view.
    return dict(revision=2, currency='GAME_EUR', bank_root=bank_root, items=[
        dict(item='pepperoni', category='pizza', available=False, unit_price_minor=1350),
        dict(item='mushroom', category='pizza', available=True, unit_price_minor=1425),
        dict(item='lemonade', category='drink', available=True, unit_price_minor=250),
    ])


def refresh_quote(customer, previous):
    descriptor=previous['descriptor']
    task=menu.MENU_TASKS[2]
    fetch,status=customer.status(descriptor,task)
    response=customer.io(fetch)
    c.require(response['kind']=='BUNDLE','free_play_expected_addressed_offer')
    bundle=response['value']
    c.require(bundle['body']==previous['bundle']['body'],'free_play_offer_changed')
    record=dict(descriptor=descriptor,request=fetch,status=status,bundle=bundle)
    checked=customer.check(record)
    menu.exchange.Budget(customer.folder/'budgets'/(task+'.json'),task).received_body(
        len(c.canonical(bundle['body'])))
    menu._save(customer.folder/'catalogue_2_fresh.json',
        dict(record=record,checked=checked,checked_at=int(menu.time.time())))
    customer.record=record


class Merchant(OwnerScene):
    routes = ('refresh',)

    def snapshot(self):
        return dict(super().snapshot(), quote_only=True)

    def command(self, name, body):
        c.require(name == 'refresh', 'free_play_merchant_read_only')
        c.shape(body, ())


class Customer(CustomerScene):
    routes = ('discover', 'save_draft', 'quit')

    def __init__(self, *args, stock_enabled=False):
        super().__init__(*args, scene=menu.QUOTE_ONLY)
        self.checkout_status = 'QUOTE ONLY'
        self.stock_enabled = stock_enabled
        self.stock = None
        if stock_enabled:
            self.routes = (*self.routes,'read_quote_stock')

    def snapshot(self):
        return dict(super().snapshot(), quote_only=True, confirmation=None,
                    stock_enabled=self.stock_enabled, stock=self.stock)

    def discover_current(self):
        previous = self.record
        super().discover_current()
        c.require(self.offer['revision'] == 2 and self.prompt is None,
            'free_play_starting_catalogue_binding')
        if previous is None:
            return
        c.require(previous is self.record, 'free_play_offer_changed')
        refresh_quote(self,previous)

    def command(self, name, body):
        c.require(name in self.routes, 'free_play_customer_quote_only')
        if name=='read_quote_stock':
            from . import green_quote_peer, network08_identity
            c.shape(body,())
            c.require(self.stock is None,'quote_stock_read_already_used')
            record=green_quote_peer.acquire(self.context)
            network08_identity.save(self.folder/'quote_stock_receipt.json',record)
            self.stock=record['records']
        elif name == 'save_draft':
            self.save_draft(body)
            self.latest = dict(self.latest, disposition='INFORMATIONAL_QUOTE')
        else:
            super().command(name, body)
