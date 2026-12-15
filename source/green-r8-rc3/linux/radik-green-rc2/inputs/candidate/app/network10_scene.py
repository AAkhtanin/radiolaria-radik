"""Current owner publishing and a customer scene with exactly one purchase path."""
import time
import traceback

from . import checkout_protocol as p, checkout_statement as statements, game_bank_action as action
from . import network08_identity as identity, network08_kitchen_protocol as kitchen
from . import network08_menu as m, network08_status as status
from .network08_customer import Customer

c = m.c


def read(folder, name):
    return c.decode(identity.read(folder / name))


def items(offer):
    if 'items' in offer:
        return offer['items']
    return [dict(item=offer['item'], category='pizza', available=True,
        unit_price_minor=offer['unit_price_minor'])]


class OwnerScene:
    role = 'pizzeria'
    routes = ('publish',)

    def __init__(self, producer, policy):
        self.producer, self.policy = producer, policy

    def snapshot(self):
        source = self.producer.sources[max(self.producer.sources)]
        offer = source['body']['offer']
        return dict(role=self.role, revision=offer['revision'], items=items(offer),
            currency=offer['currency'], offer_valid_until=source['body']['time_envelope']['valid_to'])

    def command(self, name, body, *, confirmation_guard=None):
        c.shape(body, ('previous_revision', 'items'))
        scope = m.current_owner_scope()
        c.require(scope['root'] == m.ROOT_A and scope['contexts'] == m.contexts(scene=self.producer.scene)
            and scope['policy']['producer'] == self.policy, 'network10_publish_owner_required')
        previous = self.snapshot()['revision']
        c.require(type(body['previous_revision']) is int and body['previous_revision'] == previous < (max(m.SHARED_MENU_REVISIONS) if self.producer.scene==m.SHARED_SALE else 3),
            'network10_publish_revision_conflict')
        source = dict(items=body['items'], revision=previous+1, currency='GAME_EUR',
            bank_root=p.BANK_ROOT)
        m.pure.compute('catalogue_offer', source)
        identity.save(self.producer.folder/'menu_inputs'/f'{previous+1}.json', source)
        self.producer.build(previous+1, self.policy, confirmation_guard=confirmation_guard)


class CustomerScene(Customer):
    role = 'customer'
    routes = ('discover','confirm','save_draft','decline_draft','quit')

    def __init__(self, *args, scene=True):
        super().__init__(*args, scene=scene)
        self.offer = self.record = self.initial_draft = self.prompt = self.received = None
        self.latest = None
        self.attempted = self.quit = False
        self.checkout_status = 'NOT_CONFIRMED'
        self.sequence = 0

    def snapshot(self):
        offer = self.offer
        return dict(role=self.role, revision=None if offer is None else offer['revision'],
            items=[] if offer is None else items(offer), currency='GAME_EUR',
            confirmation=None if self.attempted else self.prompt, purchase=self.received,
            checkout_status=self.checkout_status, draft=self.latest,
            customer_received_payments=int(self.checkout_status in ('PAYMENT_CONFIRMED','TICKET_RECEIVED')),
            customer_received_tickets=int(self.received is not None))

    def discover_current(self, *, refresh_shared=False, expected_body=None):
        self.discovery.send('DISCOVER', dict(revision='CURRENT'))
        found = self.discovery.receive()
        c.require(found['kind'] == 'FOUND', 'tcp_discovery_reference_unavailable')
        descriptor = found['value']['descriptor']
        pointer = self.current_pointer(descriptor)
        revision = pointer['source_revision']
        review = m._review(m.ROOT_B, 'menu_discovery', found['value'],
            dict(signed_discovery=True, current_signed_pointer=True, pinned_route=True, metadata_only=True))
        c.require(review[2].decision == 'ACCEPT', 'network10_discovery_root')
        if expected_body is not None:
            c.require(pointer['body_sha256'] == expected_body and self.record is not None
                      and descriptor == self.record['descriptor'], 'shared_proposal_menu_changed')
        if self.record and descriptor == self.record['descriptor'] and self.scene == m.SHARED_SALE:
            if refresh_shared or int(time.time()) >= min(self.record['request']['deadline'],
                    self.record['status']['value']['valid_until']):
                task = m.MENU_QUOTE_TASKS.get(revision, m.MENU_TASKS[revision])
                fetch, signed_status = self.status(descriptor, task)
                response = self.io(fetch)
                c.require(response['kind'] == 'BUNDLE', 'game_menu02_expected_bundle')
                fresh = dict(descriptor=descriptor, request=fetch, status=signed_status, bundle=response['value'])
                checked = self.check(fresh)
                c.require(checked['body_sha256'] == pointer['body_sha256']
                          and fresh['bundle']['body'] == self.record['bundle']['body'], 'shared_proposal_menu_changed')
                m.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(fresh['bundle']['body'])))
                identity.save(self.folder/'requests'/(c.sha(fetch)+'-verified.json'), fresh)
                self.record = fresh
            self.check(self.record)
            return
        if self.record and descriptor == self.record['descriptor']:
            # Discovery re-establishes the identity and time of the visible
            # terms. The recorded body is display data; saving a draft obtains
            # its own current signed disclosure and never reuses this release.
            return
        task = m.MENU_TASKS[revision]
        if revision == 1:
            record, draft = self.consume(descriptor, task)
            self.initial_draft = draft
            output = draft['output']
            self.prompt = dict(intent_id='gameintent:'+m.secrets.token_hex(16), draft_id=draft['draft_id'],
                draft_sha256=c.sha(draft), source_revision=revision, item=output['item'], quantity=output['quantity'],
                amount_minor=output['amount_minor'], currency=output['currency'], bank=p.BANK_ROOT)
            identity.save(self.folder/'draft_prompt.json', dict(prompt=self.prompt, draft=draft))
        else:
            fetch, signed_status = self.status(descriptor, task)
            c.check_status(signed_status,pointer,fetch,self.policy,int(time.time()),m._read(self.store.path)['highwater'])
            response = self.io(fetch)
            c.require(response['kind']=='BUNDLE', 'game_menu02_expected_bundle')
            record = dict(descriptor=descriptor, request=fetch, status=signed_status, bundle=response['value'])
            checked = self.check(record)
            body = record['bundle']['body']
            m.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(body)))
            verified = c.check_bundle(record['bundle'],descriptor,fetch,signed_status,self.policy,int(time.time()),
                m._read(self.store.path)['highwater'],self.store.conflicts(),profile=m.profile())
            c.require(verified['body'] == body and self.store.import_body(verified,pointer)=='NEW_SOURCE',
                'network10_new_catalogue')
            self.remember_current(pointer)
            identity.save(self.folder/f'catalogue_{revision}.json', dict(record=record,
                discovery=found['value'], review=m.native.root_plain(review), checked=checked, checked_at=int(time.time())))
            self.prompt = None
        self.record = record
        self.offer = record['bundle']['body']['offer']

    def buy_first(self, intent):
        c.require(not self.attempted and self.prompt is not None and self.offer['revision']==1,
            'network10_no_current_first_confirmation')
        order, evidence = self.confirm(m.MENU_TASKS[1], self.record, self.initial_draft, self.prompt,
            dict(kind='CONFIRM', intent=intent))
        self.attempted = True
        phase = 'BANK_REQUEST'
        try:
            response, _ = self.bank_client.request('POST',order,evidence)
            if response is None:
                self.checkout_status = 'BANK_DELIVERY_UNKNOWN'
                status.persist(self.folder,'BANK_ACK_LOST',order,None,None,self.bank_client.initial_bank,
                    (self.kitchen_client.initial_kitchen,))
                return
            if response['state'] != 'POSTED':
                self.checkout_status = response['state']
                return
            statement = response['merchant_statement']
            statements.verify(statement,order,(self.bank_client.initial_bank,))
            identity.save(self.folder/'accepted_statement.json',dict(order=order,statement=statement))
            self.checkout_status = 'PAYMENT_CONFIRMED'
            phase = 'KITCHEN_REQUEST'
            response, _ = self.kitchen_client.request('ACCEPT',order,statement,evidence)
            if response is None:
                self.checkout_status = 'KITCHEN_DELIVERY_UNKNOWN'
                status.persist(self.folder,'KITCHEN_ACK_LOST',order,statement,None,self.bank_client.initial_bank,
                    (self.kitchen_client.initial_kitchen,))
                return
            if response['state'] != 'TICKET_ISSUED':
                self.checkout_status = response['state']
                return
            receipt = response['receipt']
            ticket = kitchen.verify_receipt(receipt,order,statement,(self.kitchen_client.initial_kitchen,))
            review = action.scoped_review('network10:ticket:'+c.sha(receipt),dict(order=order,ticket=ticket),
                dict(exact_order=True,original_kitchen_issuer=True,current_read_authority=True),
                root=p.CUSTOMER,task=order['order_id'],consent_ref='permission:network10_kitchen:'+c.sha(action.current_owner()))
            c.require(review[2].decision=='ACCEPT','network10_customer_ticket_root')
            identity.save(self.folder/'network10_purchase.json',
                dict(order=order,statement=statement,receipt=receipt,review=m.native.root_plain(review)))
            self.received = purchase_view(order,ticket)
            self.checkout_status = 'TICKET_RECEIVED'
        except BaseException as error:
            self.checkout_status = 'OUTCOME_UNCONFIRMED_NO_RETRY'
            identity.save(self.folder/'network10_checkout_failure.json',dict(phase=phase,error_class=type(error).__name__,
                code=error.args[0] if type(error) is ValueError and error.args else None,
                stack=[dict(file=frame.name,line=frame.lineno) for frame in traceback.extract_tb(error.__traceback__)]))
            raise

    def save_draft(self, request):
        c.shape(request, ('revision', 'quantities'))
        c.require(self.offer is not None and type(request['revision']) is int
            and request['revision']==self.offer['revision'] and request['revision'] in (2, 3), 'network10_draft_revision_conflict')
        revision = request['revision']
        material = dict(offer=self.offer, quantities=request['quantities'], body_sha256=c.sha(self.record['bundle']['body']))
        output = m.pure.compute('catalogue_draft', material)
        original = self.record
        task = m.MENU_QUOTE_TASKS[revision]
        descriptor = original['descriptor']
        fetch, signed_status = self.status(descriptor,task)
        pointer = descriptor['value']
        c.check_status(signed_status,pointer,fetch,self.policy,int(time.time()),m._read(self.store.path)['highwater'])
        response = self.io(fetch)
        c.require(response['kind']=='BUNDLE','game_menu02_expected_bundle')
        record = dict(descriptor=descriptor,request=fetch,status=signed_status,bundle=response['value'])
        c.require(record['bundle']['body']==original['bundle']['body'],'network10_catalogue_exact_redisclosure')
        verified = c.check_bundle(record['bundle'],descriptor,fetch,signed_status,self.policy,int(time.time()),
            m._read(self.store.path)['highwater'],self.store.conflicts(),profile=m.profile())
        m.exchange.Budget(self.folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(verified['body'])))
        def checked():
            c.require(original is self.record and c.canonical(material['offer'])==c.canonical(record['bundle']['body']['offer']),
                'network10_catalogue_selection_changed')
            return self.check(record)
        checked()
        index = self.sequence + 1
        target = self.folder/'network10_drafts'/str(index)
        target.mkdir(parents=True)
        result = m._work(m.ROOT_B,m.MENU_TASKS[revision]+f':draft:{index}','catalogue_draft',material,checked,target,None)
        current = checked()
        c.require(result['output']==output,'network10_draft_work_output')
        review = m._review(m.ROOT_B,'catalogue_draft',dict(output=result['output'],checked=current,work=result['artifact']['artifact_id']),
            dict(current_source=True,exact_work_output=True,no_purchase=True),
            window=(record['bundle']['body']['time_envelope']['valid_from'],current['effective_end']))
        c.require(review[2].decision=='ACCEPT','network10_draft_root')
        row = dict(version='green.network10_saved_draft.v01', index=index, record=record, input=material, output=result['output'],
            use_time=int(time.time()), work_sha256=c.sha(result), work_ref=result['artifact']['artifact_id'],
            root=m.native.root_plain(review))
        row['draft_id']='menudraft:'+c.sha(row)
        identity.save(target/'draft.json',row)
        self.sequence = index
        self.latest = draft_view(row,False)

    def command(self, name, body):
        if name == 'discover':
            c.shape(body,())
            self.discover_current()
        elif name == 'confirm':
            c.shape(body,('intent',))
            self.buy_first(body['intent'])
        elif name == 'save_draft':
            self.save_draft(body)
        elif name == 'decline_draft':
            c.shape(body,('draft_id',))
            c.require(self.latest is not None and self.latest['disposition']=='UNCONFIRMED'
                and body['draft_id']==self.latest['draft_id'],'network10_decline_binding')
            identity.save(self.folder/'network10_drafts'/str(self.sequence)/'declined.json',
                dict(draft_id=body['draft_id'], disposition='DECLINED_NO_EFFECT'))
            self.latest = dict(self.latest,disposition='DECLINED_NO_EFFECT')
        elif name == 'quit':
            c.shape(body,())
            self.quit = True


def purchase_view(order,ticket):
    return dict(order_id=order['order_id'], ticket_id=ticket['ticket_id'], item=ticket['item'], quantity=ticket['quantity'],
        amount_minor=ticket['amount_minor'], currency=ticket['currency'], source_revision=ticket['source_revision'])


def draft_view(row,declined):
    return dict(row['output'],draft_id=row['draft_id'],disposition='DECLINED_NO_EFFECT' if declined else 'UNCONFIRMED')
