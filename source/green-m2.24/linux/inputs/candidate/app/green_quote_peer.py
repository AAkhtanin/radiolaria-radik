"""Customer-scoped read-only kitchen availability. The private fixture stays at the issuer."""

import secrets
import select
import time

from . import green_quote as quote, network08_identity as identity, network08_menu as menu

c=menu.c
WIRE='green.free_play.quote_stock_wire.v01'
MANIFEST=c.sha(dict(wire=WIRE,purpose='CUSTOMER_QUOTE',effects=0))


def _request(envelope, context):
    value=c.verify(envelope,context.config['peers']['customer']['public_keys'],'QUOTE_STOCK_READ',MANIFEST)
    c.shape(value,('world','nonce','recipient','issued_at','deadline'))
    c.hash_value(value['nonce'])
    now=int(time.time())
    c.require(value['world']==context.config['run_id']
        and value['recipient']==context.config['peers']['kitchen']['installation_id']
        and value['issued_at']<=now<value['deadline']<=value['issued_at']+60,'quote_stock_request_binding')
    return value


def kitchen(listener, context, folder):
    path=folder/'private/quote_stock.json'
    raw=identity.read(path,private=True)
    fixture=c.decode(raw)
    c.shape(fixture,('unit','quantity','other_capacity','lemonades','fresh','recipe','local_note'))
    c.require(type(fixture['fresh']) is bool and type(fixture['recipe']) in (type(None),int)
        and type(fixture['local_note']) is str,'quote_stock_private_fixture')
    now=int(time.time())
    world=context.config['run_id']
    observed=now if fixture['fresh'] else now-450
    stock=dict(world=world,stock_unit=fixture['unit'],mushroom_units=fixture['quantity'],
        other_pizza_capacity=fixture['other_capacity'],lemonade_units=fixture['lemonades'],
        observed_at=observed,valid_to=observed+300)
    recipe=None if fixture['recipe'] is None else dict(world=world,input_unit='mushroom_portion',
        output_unit='whole_pizza',portions_per_pizza=fixture['recipe'],recipe_id='training:mushroom_pizza:v1',
        observed_at=now,valid_to=now+300)
    reads=0
    identity.save(folder/'ready.json',dict(role='kitchen',status='READ_ONLY_QUOTE_STOCK',provider_calls=0,effects=0))
    while not (folder/'owner_stop.json').exists():
        if not select.select([listener],[],[],.25)[0]:
            continue
        frame=context.accept(listener,('customer',))
        if frame is None:
            continue
        try:
            request=frame.receive(WIRE,('READ',))['value']
            _request(request,context)
            context.current()
            c.require(identity.read(path,private=True)==raw and reads==0,'quote_stock_owned_fixture_changed_or_consumed')
            reads+=1
            recipient=context.config['peers']['customer']['installation_id']
            observations=[]
            for name,value in (('stock',stock),('recipe',recipe)):
                if value is not None:
                    body=dict(kind=name,request_sha256=c.sha(request),recipient=recipient,observation=value)
                    observations.append(c.sign(context.cap,context.keys,'QUOTE_KITCHEN_'+name.upper(),body,MANIFEST))
            frame.send(WIRE,'OBSERVATIONS',observations)
        finally:
            frame.close()
    return dict(status='CLOSED_QUOTE_STOCK_OWNER',provider_calls=0,effects=0,stock_reads=reads)


def verify_kitchen(request, envelopes, config):
    asked=c.verify(request,config['peers']['customer']['public_keys'],'QUOTE_STOCK_READ',MANIFEST)
    c.require(asked['world']==config['run_id']
        and asked['recipient']==config['peers']['kitchen']['installation_id'],'quote_stock_saved_request_scope')
    c.require(type(envelopes) is list and 1<=len(envelopes)<=2,'quote_kitchen_observations_count')
    results=[]
    keys=config['peers']['kitchen']['public_keys']
    for name,envelope in zip(('stock','recipe'),envelopes):
        held=c.verify(envelope,keys,'QUOTE_KITCHEN_'+name.upper(),MANIFEST)
        c.shape(held,('kind','request_sha256','recipient','observation'))
        c.require(held['kind']==name and held['request_sha256']==c.sha(request)
            and held['recipient']==config['peers']['customer']['installation_id']
            and held['observation']['world']==config['run_id'],'quote_kitchen_current_recipient')
        observed=held['observation']['observed_at']
        c.require(type(observed) is int and observed<asked['deadline'],'quote_stock_observation_after_receipt')
        row=dict(**held['observation'],type='quote_'+name,issuer='kitchen',evidence_sha256=c.sha(envelope),
                 captured_at=max(asked['issued_at'],observed))
        results.append(quote.record(row))
    return results


def acquire(context):
    grant=context.current()
    now=int(time.time())
    request=c.sign(context.cap,context.keys,'QUOTE_STOCK_READ',dict(world=context.config['run_id'],
        nonce=secrets.token_hex(32),recipient=context.config['peers']['kitchen']['installation_id'],
        issued_at=now,deadline=min(now+60,grant['valid_until'])),MANIFEST)
    connection=context.connect('kitchen')
    try:
        connection.send(WIRE,'READ',request)
        envelopes=connection.receive(WIRE,('OBSERVATIONS',))['value']
        _request(request,context)
        context.current()
        records=verify_kitchen(request,envelopes,context.config)
    finally:
        connection.close()
    return dict(request=request,envelopes=envelopes,records=records)


def menu_record(record, checked, checked_at, config):
    body=record['bundle']['body']
    offer=body['offer']
    release=record['bundle']['release']['value']
    pointer=record['descriptor']['value']
    c.require(body['source_revision']==pointer['source_revision']==offer['revision']==2
        and body['recipient']==release['recipient']=='root:radik:customer'
        and release['state']=='RELEASED' and release['use_class']=='LOCAL_CONTEXT'
        and release['request_ref']==record['request']['request_id']
        and pointer['body_sha256']==release['body_hash']==checked['body_sha256']
        and offer['currency']=='GAME_EUR','quote_current_menu_scope')
    by_name={row['item']:row for row in offer['items']}
    return quote.record(dict(type='quote_menu',world=config['run_id'],issuer='merchant',evidence_sha256=c.sha(record),
        observed_at=checked_at,captured_at=checked_at,valid_to=checked['effective_end'],revision=2,currency='GAME_EUR',
        body_sha256=pointer['body_sha256'],roster_sha256=c.sha(config),
        **{name:{k:by_name[name][k] for k in ('available','unit_price_minor')} for name in ('mushroom','lemonade')}))


def verify_menu_observation(evidence, config, owner_until):
    record=evidence['record']
    tick=evidence['checked_at']
    pointer=record['descriptor']['value']
    c.require(record['request']['use_class']=='LOCAL_CONTEXT','quote_observation_not_purchase_authority')
    scene=menu.WALLET_QUOTE if pointer['allowed_use_classes']==['LOCAL_CONTEXT','GAME_ORDER'] else menu.QUOTE_ONLY
    policy=menu.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config),
                         scene=scene)['recipient']
    replayed=c.check_bundle(record['bundle'],record['descriptor'],record['request'],record['status'],
                           policy,tick,{},{},profile=menu.profile())
    lease=min(replayed['source_end'],record['request']['deadline'],record['status']['value']['valid_until'],owner_until)
    c.require(c.sha(replayed['body'])==evidence['checked']['body_sha256']
        and evidence['checked']['effective_end']==lease and tick<lease,'quote_checked_menu_window')
    return menu_record(record,evidence['checked'],tick,config)


def respond_current(frame, request, context, folder):
    """Read the current owner simulation at an addressed, explicit read boundary."""
    asked=_request(request,context)
    context.current()
    path=folder/'private/quote_stock.json'
    raw=identity.read(path,private=True)
    fixture=c.decode(raw)
    c.shape(fixture,('unit','quantity','other_capacity','lemonades','fresh','recipe','local_note'))
    c.require(type(fixture['fresh']) is bool and type(fixture['recipe']) is int,'quote_stock_private_fixture')
    now=int(time.time())
    c.require(now<asked['deadline'],'quote_stock_read_expired')
    observed=now if fixture['fresh'] else now-450
    world=context.config['run_id']
    stock=dict(world=world,stock_unit=fixture['unit'],mushroom_units=fixture['quantity'],
        other_pizza_capacity=fixture['other_capacity'],lemonade_units=fixture['lemonades'],
        observed_at=observed,valid_to=observed+300)
    recipe=dict(world=world,input_unit='mushroom_portion',output_unit='whole_pizza',
        portions_per_pizza=fixture['recipe'],recipe_id='training:mushroom_pizza:v1',observed_at=now,valid_to=now+300)
    recipient=context.config['peers']['customer']['installation_id']
    envelopes=[c.sign(context.cap,context.keys,'QUOTE_KITCHEN_'+kind.upper(),
        dict(kind=kind,request_sha256=c.sha(request),recipient=recipient,observation=value),MANIFEST)
        for kind,value in (('stock',stock),('recipe',recipe))]
    verify_kitchen(request,envelopes,context.config)
    c.require(identity.read(path,private=True)==raw,'quote_stock_owned_fixture_changed')
    context.current()
    frame.send(WIRE,'OBSERVATIONS',envelopes)


def checked_confirmation(reply, request, initial):
    c.shape(reply,('request','status','proof'))
    c.require(reply['request']==request and reply['status'] in ('VERIFIED','UNAVAILABLE'),
        'quote_confirmation_transaction')
    if reply['status']=='UNAVAILABLE':
        c.require(reply['proof'] is None,'quote_confirmation_unavailable_proof')
        return None
    proof=reply['proof']
    c.shape(proof,('config','owner_valid_to','evidence'))
    c.require(c.sha(proof['config'])==initial['roster_sha256'],'quote_confirmation_exact_roster')
    current=verify_menu_observation(proof['evidence'],proof['config'],proof['owner_valid_to'])
    c.require(quote.same_terms(initial,current) and current['evidence_sha256']!=initial['evidence_sha256']
        and initial['captured_at']<=current['captured_at']<request['work_valid_to'],
        'quote_confirmation_same_signed_offer')
    return current
