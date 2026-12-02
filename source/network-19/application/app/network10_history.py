"""Reopen the exact recorded customer results in a fresh, read-only Green process."""
import json
import os
import sys

from config import menu_cli

# Independently reviewed producer of the first connected scene. This is an
# explicit historical compatibility edge, never a live source or grant.
RECORDED_PRODUCERS = (
    'bacf66ec3a761f53ca70a9e64b4d414bbafaf9118b0e4d3360d5a798cfaccd9c',
    '53b9c75e36bd4abc3e1d748a1eb831bd978dd4a88fc54d7e43a497c12d80eee5',
)


PREVIOUS_CART_PRODUCER='99e31011a701329a04fab4ee546696d1bfb82662f5662e5a69ece7a78f969749'


def reopen(build,folder,*,integrated=False):
    from .network08_boundary import Network, fence
    network=Network('customer',None,menu_scene=True)
    fence(folder,{0,1,2},network)
    def passive(event,args):
        if event=='open':
            mode,flags=args[1:3]
            if type(mode) is str and any(x in mode for x in 'wax+') or type(flags) is int and flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):
                raise PermissionError('network10_history_read_only')
        if event in ('sqlite3.connect','os.mkdir','os.remove','os.rename','os.symlink','os.link','os.chmod','os.truncate'):
            raise PermissionError('network10_history_read_only')
    sys.addaudithook(passive)
    menu_cli.install_native(build)
    from . import network08_menu as m, network10_scene as scene
    from .network10_view import open_view
    c=m.c

    def record(directory,name):
        raw=scene.identity.read(directory/name)
        value=json.loads(raw)
        c.require(type(value) is dict and raw==c.canonical(value),'network10_history_local_record')
        return value

    c.require(scene.read(folder,'closure.json')['status']=='CLOSED_GREEN_OWNER','network10_history_requires_closed')
    cfg=scene.read(folder,'public_peers.json')
    producer_build=cfg['source_build']
    own=scene.read(folder,'public_export.json')
    setup=scene.read(folder,'owner_setup.json')
    c.shape(setup,('version','installation_id','role','run_id','source_build','bind','tls_sha256'))
    c.require(setup['version']=='green.network08_owner_setup.v01' and setup['bind'] is None,
        'network10_history_customer_setup')
    c.require(producer_build in (build.identity,PREVIOUS_CART_PRODUCER,*RECORDED_PRODUCERS)
        and scene.identity.public(own,producer_build)==cfg['peers']['customer']
        and own['role']==setup['role']=='customer'
        and all(own[key]==setup[key] for key in ('source_build','run_id','installation_id','tls_sha256'))
        and scene.identity.roster(folder,own,producer_build)==cfg,'network10_history_source_identity')
    keys={role:peer['public_keys'] for role,peer in cfg['peers'].items()}
    scope=record(folder,'grant.json') if integrated else None
    active_scene=m.INTEGRATED if integrated else False
    if integrated:
        c.require(producer_build==build.identity and scope['source_build']==build.identity and
            scope['run_id']==cfg['run_id'] and scope['key_id'] in keys['customer']['key_ids'] and
            scope['contexts']==m.contexts(scene=active_scene),'network16_history_recorded_profile')
    policy=m.policies(keys['pizzeria'],transport_binding=c.sha(cfg),scene=active_scene)['recipient']
    if integrated:
        c.require(scope['policy']['recipient']==policy,'network16_history_recorded_policy')
    purchase=None
    if (folder/'network10_purchase.json').exists():
        saved=record(folder,'network10_purchase.json')
        c.shape(saved,('order','receipt','statement','review'))
        order,receipt,statement=(saved[k] for k in ('order','receipt','statement'))
        scene.kitchen.paid_order(order,statement,(keys['bank'],))
        ticket=scene.kitchen.verify_receipt(receipt,order,statement,(keys['kitchen'],))
        confirmation=record(folder,'orders/'+c.sha(order)+'.json')
        c.shape(confirmation,('confirmation','order','review','source'))
        c.require(confirmation['order']==order and order['run_id']==cfg['run_id'],'network10_history_confirmed_order')
        scene.kitchen.checked_source(order,confirmation['source'],keys['pizzeria'],c.sha(cfg),scene=active_scene)
        draft=confirmation['source']['draft']
        raw=scene.identity.read(folder/'revision_1/accepted.json')
        c.require(len(raw)==draft['witness_ref']['size_bytes']
            and scene.identity.sha(raw)==draft['witness_ref']['sha256'],'network10_history_first_work_bytes')
        witness=json.loads(raw)
        c.require(raw==c.canonical(witness) and witness['actual_output']==draft['output']==witness['work']['output']
            and witness['work']['artifact']['artifact_id']==order['consumed_work_ref']
            and witness['work']['provider_calls']==0,'network10_history_first_work_consumed')
        purchase=scene.purchase_view(order,ticket)
    draft=None
    drafts=[]
    rows={}
    path=folder/'network10_drafts'
    if path.exists():
        for index, target in enumerate(sorted(path.iterdir(),key=lambda p:int(p.name)),1):
            c.require(target.name==str(index),'network10_history_draft_sequence')
            row=record(target,'draft.json')
            c.shape(row,('draft_id','index','input','output','record','root','use_time','version','work_ref','work_sha256'))
            received=row['record']
            c.shape(received,('bundle','descriptor','request','status'))
            bundle=c.check_bundle(received['bundle'],received['descriptor'],received['request'],received['status'],
                policy,row['use_time'],{},{},profile=m.profile())
            raw=scene.identity.read(target/'native_work.json')
            c.require(scene.identity.sha(raw)==row['work_sha256'],'network10_history_exact_work_bytes')
            work=json.loads(raw)
            c.require(raw==c.canonical(work),'network10_history_canonical_work')
            identifier='menudraft:'+c.sha({k:v for k,v in row.items() if k!='draft_id'})
            c.require(row['version']=='green.network10_saved_draft.v01' and row['draft_id']==identifier and row['index']==index
                and row['input']['offer']==bundle['body']['offer'] and row['input']['body_sha256']==c.sha(bundle['body'])
                and m.pure.compute('catalogue_draft',row['input'])==row['output']==work['output']
                and work['inputs']==row['input'] and work['artifact']['artifact_id']==row['work_ref']
                and c.sha(work)==row['work_sha256'] and work['provider_calls']==0,'network10_history_draft_binding')
            declined=(target/'declined.json').exists()
            if declined:
                c.require(scene.read(target,'declined.json')==dict(draft_id=identifier,disposition='DECLINED_NO_EFFECT'),
                    'network10_history_decline_binding')
            draft=scene.draft_view(row,declined)
            drafts.append(draft)
            c.require(row['draft_id'] not in rows,'network11_history_draft_duplicate')
            rows[row['draft_id']]=row,declined,target

    second=None
    if (folder/'network11_cart_payment.json').exists():
        from . import network11_cart as cart, network11_scene
        paid=record(folder,'network11_cart_payment.json')
        c.shape(paid,('order','statement'))
        order,statement=paid['order'],paid['statement']
        c.require(producer_build in (build.identity,PREVIOUS_CART_PRODUCER) and purchase is not None and order['run_id']==cfg['run_id']
            and order['order_id']!=purchase['order_id'],'network11_history_cart_origin')
        scene.kitchen.paid_order(order,statement,(keys['bank'],))
        confirmation=record(folder,'orders/'+c.sha(order)+'.json')
        c.shape(confirmation,('confirmation','order','review','source'))
        row,declined,target=rows[order['draft_id']]
        intent=scene.read(target,'confirmation_prompt.json')
        expected=dict(intent_id=order['intent_id'],draft_id=order['draft_id'],draft_sha256=order['draft_sha256'],
            lines=order['lines'],amount_minor=order['amount_minor'],currency=order['currency'],
            source_revision=order['source_revision'])
        c.require(not declined and confirmation['order']==order and confirmation['confirmation']==intent==expected
            and confirmation['source']['draft']==cart.draft_projection(row)
            and confirmation['source']['bundle']['body']==row['record']['bundle']['body'],
            'network11_history_cart_exact_draft')
        scene.kitchen.checked_source(order,confirmation['source'],keys['pizzeria'],c.sha(cfg),scene=active_scene)
        ticket=None
        if (folder/'network11_cart_purchase.json').exists():
            saved=record(folder,'network11_cart_purchase.json')
            c.shape(saved,('order','statement','receipt','review'))
            c.require(saved['order']==order and saved['statement']==statement,'network11_history_paid_ticket_join')
            ticket=scene.kitchen.verify_receipt(saved['receipt'],order,statement,(keys['kitchen'],))
            c.require(ticket['ticket_id']!=purchase['ticket_id'],'network11_history_distinct_ticket')
        second=network11_scene.cart_view(order,ticket)
        drafts=[dict(entry,disposition='CONFIRMED_AS_ORDER') if entry['draft_id']==order['draft_id']
            else entry for entry in drafts]
        draft=drafts[-1]

    from .network12_scene import read_history
    observed_progress=read_history(folder,cfg,(purchase,second))

    class RecordedView:
        role='customer-history'
        routes=('quit',)
        quit=False
        def snapshot(self):
            return dict(role=self.role,purchase=purchase,draft=draft,
                checkout_status='RECORDED_TICKET' if purchase else 'NO_RECORDED_TICKET',
                second_purchase=second,drafts=drafts,kitchen_progress=observed_progress,
                customer_received_payments=int(purchase is not None)+int(second is not None),
                customer_received_tickets=int(purchase is not None)+int(second is not None
                    and second['kitchen']=='TICKET_ISSUED'),
                recorded_source_build=producer_build,reader_source_build=build.identity)
        def command(self,name,body):
            c.shape(body,())
            self.quit=True

    cockpit=RecordedView()
    with open_view(build,cockpit) as view:
        view.handle_request()
        while not cockpit.quit:
            view.handle_request()
    return 0
