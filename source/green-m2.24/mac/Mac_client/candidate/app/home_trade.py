"""Explicit bridge from a signed Home document to one already admitted private sale.

Only the merchant's active peer can delegate a public signer to this roster and
this exact native menu. A discovered advertisement alone is never a mandate.
"""
import time
from datetime import datetime, timezone
from . import checkout_protocol

from . import public_documents as public
from . import network08_menu as menu
from . import settlement_tariff as tariff
from . import network08_identity as custody
from .network14_contract import wire_item, public_item

c=menu.c
PURPOSE='HOME_PRICE_LIST_FOR_CURRENT_SALE'
AUTHOR='EXPLICIT_HOME_CART_SELECTION'


def public_items(body):
    return [dict(item=public_item(row['item']),available=row['available'],unit_price_minor=row['unit_price_minor'])
            for row in body['offer']['items']]


def merchant_link(session, producer, signer):
    public.digest_format(signer)
    session.context.current()
    scope=menu.current_owner_scope()
    source=producer.sources[max(producer.sources)]
    body=source['body']
    c.require(session.role=='pizzeria' and body['publisher']==scope['root']==session.own['root']
              and source['descriptor']['value']['body_sha256']==c.sha(body),'home_merchant_current_publication')
    row=dict(version='green.home_sale_link.v01',public_signer=signer,world=session.world,
             roster=c.sha(session.roster),merchant_installation=session.own['installation_id'],
             merchant_tls=session.own['tls_sha256'],body_sha256=c.sha(body),revision=body['source_revision'],
             items_sha256=public.digest(public_items(body)),until=min(scope['valid_until'],body['time_envelope']['valid_to']))
    result=getattr(session,'published_role',None)
    if result and result['body']==row['body_sha256']:
        row['origin']=result
    c.require(time.time()<row['until'],'home_merchant_source_expired')
    link=c.sign(session.cap,session.keys,PURPOSE,row,c.sha(session.roster))
    return dict(delegation=link,items=public_items(body))


def verify_selection(owner, proof):
    public.shape(proof,'turn offer response request quantities')
    public.digest_format(proof['turn'])
    ad=public.advertisement(proof['offer'])
    card=ad['endpoint']
    req=proof['request']
    public.shape(req,'version operation nonce data')
    public.digest_format(req['nonce'])
    c.require(req==dict(version=public.VERSION,operation='READ',nonce=req['nonce'],data=dict(
              advertisement=public.digest(proof['offer']),capability=public.CAPABILITY)), 'home_public_request_join')
    reply=public.verify(card,'reply.READ',proof['response'])
    c.require(reply['nonce']==req['nonce'] and reply['request_sha256']==public.digest(req),'home_public_read_join')
    doc=reply['result']['document']
    public.shape(doc,'currency revision items sale')
    public.inventory(doc['items'])
    c.require(public.digest(doc)==ad['menu_sha256'] and doc['revision']==ad['revision'] and doc['currency']=='GAME_EUR',
              'home_public_body_join')
    owner.context.current()
    scope=menu.current_owner_scope()
    roster=owner.context.config
    seller=roster['peers']['pizzeria']
    link=c.verify(doc['sale'],seller['public_keys'],PURPOSE,c.sha(roster))
    body=owner.record['bundle']['body']
    if 'origin' in link:
        observation=link['origin']
        public.shape(observation,'body result roles')
        c.require(observation['body']==c.sha(body),'home_role_menu_binding')
        checked_role_rows(observation)
        link={k:v for k,v in link.items() if k!='origin'}
    c.require(scope['root']==menu.ROOT_B and link==dict(version='green.home_sale_link.v01',
              public_signer=card['signer'],world=roster['run_id'],roster=c.sha(roster),
              merchant_installation=seller['installation_id'],merchant_tls=seller['tls_sha256'],
              body_sha256=c.sha(body),revision=body['source_revision'],items_sha256=public.digest(public_items(body)),
              until=link['until']) and type(link['until']) is int and time.time()<link['until']
              and public_items(body)==doc['items'],'home_private_seller_or_price_changed')
    quantities=proof['quantities']
    available={i['item'] for i in doc['items'] if i['available']}
    c.require(type(quantities) is dict and 1<=len(quantities)<=len(available) and set(quantities)<=available and
              all(type(q) is int and 1<=q<=6 for q in quantities.values()),'home_cart_selection')
    return body


def utc_ns(stamp):
    # The ordinary carrier writes a UTC timestamp with microsecond precision.
    point=datetime.fromisoformat(stamp)
    c.require(point.tzinfo is not None and point.utcoffset().total_seconds()==0,'home_role_clock')
    delta=point-datetime(1970,1,1,tzinfo=timezone.utc)
    return ((delta.days*86400+delta.seconds)*1000000+delta.microseconds)*1000


def checked_role_rows(origin):
    public.digest_format(origin['result'])
    c.require(type(origin['roles']) is list and 1<=len(origin['roles'])<=16,'home_role_sample_count')
    for sample in origin['roles']:
        public.shape(sample,'role carrier body start end')
        c.require(sample['role'] in ('orchestrator','architect','critic') and
                  0<utc_ns(sample['start'])<=utc_ns(sample['end']),'home_role_observation')
        public.digest_format(sample['carrier'])
        public.digest_format(sample['body'])
    return origin['roles']


def publication_origin(peer,preview,sequence):
    # A manual editor has no originating model work. Export only verified role
    # carrier hashes and measured client intervals of the selected proposal.
    from config import pilot_genesis as g
    import json
    rows=list(peer.folder.glob('advice_*_selection_'+str(sequence)+'.json'))
    if not rows:
        return None
    c.require(len(rows)==1,'home_ambiguous_publication_origin')
    selected=json.loads(g.read(peer.folder,rows[0].name))
    case=selected['case_id']
    import re
    c.require(re.fullmatch('[a-f0-9]{32}',case) and rows[0].name==f'advice_{case}_selection_{sequence}.json'
              and selected['preview_sha256']==g.digest(preview)
              and selected['command_ref']['path']==f'input_{sequence}.json'
              and json.loads(g.checked_bytes(peer.folder,selected['command_ref']))==dict(action='preview_catalogue',value=preview),
              'home_preview_origin_changed')
    verified=json.loads(g.read(peer.folder,'advice_'+case+'_verified.json'))
    proof=verified['proof']
    c.require(proof['result_sha256']==verified['result']['result_sha256']==selected['result_sha256']
              and selected['selected_minor'] in verified['result']['values'] and
              any(r['item']==selected['item'] and r['unit_price_minor']==selected['selected_minor']
                  for r in preview['items']),'home_role_result_changed')
    origin=dict(result=proof['result_sha256'],roles=[
        dict(role=r['role'],carrier=r['carrier_sha256'],body=r['body_sha256'],
             start=r['transport_started_utc'],end=r['transport_finished_utc']) for r in proof['roles']])
    checked_role_rows(origin)
    return origin


def record_public_spans(owner,card,ad,history):
    from . import purchase_trace as trace
    public.endpoint(card)
    c.require(type(history) is list and 2<=len(history)<=3,'home_discovery_trace_missing')
    selected=public.digest(ad)
    operations=[row['operation'] for row in history]
    c.require(operations in (['INDEX','SEARCH','READ'],['SEARCH','READ']),'home_discovery_order')
    spans=[]
    for row in history:
        operation=row['operation']
        source='home.directory' if operation!='READ' else 'home.seller'
        peer=card if operation!='READ' else ad['value']['endpoint']
        req=row['request']
        reply=public.verify(peer,'reply.'+operation,row['reply'])
        c.require(reply['request_sha256']==public.digest(req) and reply['nonce']==req['nonce']
                  and req['operation']==operation and row['signer']==peer['signer']
                  and type(row['started_ns']) is int and type(row['ended_ns']) is int and
                  0<row['started_ns']<=row['ended_ns'],'home_trace_join')
        if operation=='SEARCH':
            c.require(any(public.digest(a)==selected for a in reply['result']['advertisements']),'home_search_result_join')
        if operation=='READ':
            c.require(req['data']['advertisement']==selected and public.digest(reply['result']['document'])==
                      ad['value']['menu_sha256'],'home_seller_result_join')
        client=trace.secrets.token_hex(8)
        name=source+'.'+operation.lower()
        refs=[('radik.reply.sha256',public.digest(row['reply'])),('radik.request.sha256',reply['request_sha256'])]
        spans.extend([trace.observation(name,'customer',owner.trace.trace_id,client,owner.trace.root,
                      row['started_ns'],row['ended_ns'],refs,kind=3),
                      trace.observation(name+'.handle',source,owner.trace.trace_id,trace.secrets.token_hex(8),client,
                      reply['received_ns'],reply['finished_ns'],refs,kind=2)])
    origin=history[-1]['reply']['value']['result']['document']['sale']['value'].get('origin')
    if origin:
        for sample in checked_role_rows(origin):
            refs=[('radik.role.carrier.sha256',sample['carrier']),('radik.role.body.sha256',sample['body']),
                  ('radik.accepted.result.sha256',origin['result']),('radik.published.menu.sha256',origin['body'])]
            spans.append(trace.observation('green.role.'+sample['role'],'pizzeria',owner.trace.trace_id,
                trace.secrets.token_hex(8),owner.trace.root,utc_ns(sample['start']),utc_ns(sample['end']),refs,kind=3))
    owner.trace.started=min(owner.trace.started,min(int(span['startTimeUnixNano']) for _,span in spans))
    owner.trace.spans.extend(spans)


def prepare(owner,data):
    public.shape(data,'selection directory history')
    proof=data['selection']
    c.require(not owner.attempted and owner.selected_cart is None,'home_cart_already_pending')
    owner.discover_current()
    body=verify_selection(owner,proof)
    record_public_spans(owner,data['directory'],proof['offer'],data['history'])
    checked=owner.check(owner.record)
    pin=c.sha(body)
    selection=dict(author=AUTHOR,turn=proof['turn'],offer=public.digest(proof['offer']),quantities=proof['quantities'])
    def current():
        owner.context.current()
        menu.current_owner_scope()
        c.require(owner.check(owner.record)==checked and c.sha(verify_selection(owner,proof))==pin,
                  'home_cart_current_source')
        return dict(offer=pin,proposal=c.sha(selection),request_sha256=public.digest(proof['request']))
    owner.proposal_number+=1
    folder=owner.folder/f'proposal_work_{owner.proposal_number}'
    folder.mkdir(mode=0o700)
    work=menu._work(menu.ROOT_B,f'task:home_cart:proposal:{owner.proposal_number}','catalogue_draft',
                    dict(offer=body['offer'],quantities={wire_item(k):v for k,v in proof['quantities'].items()},body_sha256=pin),
                    current,folder,None)
    cart=work['output']
    c.require(cart['total_minor']<=checkout_protocol.QUOTE_CART_POLICY['max_order_amount_minor'],'shared_cart_over_world_cap')
    proposal=dict(version='green.home_cart_proposal.v01',world=owner.context.config['run_id'],
        tariff_sha256=c.sha(tariff.agreement(owner.folder,owner.context.config,int(time.time()))),
        question_sha256=proof['turn'],author=selection,cart=cart,body_sha256=pin,
        work_ref=work['artifact']['artifact_id'],work_sha256=c.sha(work))
    proposal['proposal_sha256']=c.sha(proposal)
    custody.save(folder/'public_read_and_selection.json',proof,private=True)
    custody.save(owner.folder/f'proposal_{owner.proposal_number}.json',proposal)
    owner.home_proof=proof
    owner.selected_cart=proposal
    owner.show(stage='PROPOSAL',proposal=proposal,error=None)
