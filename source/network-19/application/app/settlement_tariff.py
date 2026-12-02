"""Bank-owned tariff qualification and merchant agreement for a single quoted cart."""
import json
import time
from pathlib import Path

from . import checkout_protocol as p, network08_identity as identity
c=p.c
MODULE='b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea'
VERSION='green.bank.merchant_tariff.v03'
OWNER_DOMAIN=c.sha(dict(version=VERSION,purpose='BANK_ACTIVATE_MERCHANT_ACCEPT'))
STATEMENT_DOMAIN=c.sha(dict(version=VERSION,purpose='MERCHANT_SETTLEMENT'))
RULE=dict(currency='GAME_EUR',funding='MERCHANT',rate_bps=200,rounding='INTEGER_HALF_UP',
          minimum_minor=10,maximum_minor=50,capped_at_gross=True,domain=[1,8000],wasm_sha256=MODULE)


def get(folder,name):
    return json.loads(identity.read(folder/name))


def offer(world,build,issued,until):
    return dict(version=VERSION,world=world,build=build,bank=p.BANK_ROOT,merchant=p.PIZZERIA,
                terms=RULE,issued_at=issued,valid_until=until)


def validate_offer(value,world,build,now):
    c.require(type(value.get('issued_at')) is int and type(value.get('valid_until')) is int
              and value==offer(world,build,value['issued_at'],value['valid_until'])
              and value['issued_at']<=now<value['valid_until'],'tariff_offer_scope_or_expiry')


def activation(envelope,config,now):
    body=c.verify(envelope,config['peers']['bank']['public_keys'],'BANK_TARIFF_ACTIVATION',OWNER_DOMAIN)
    c.shape(body,('offer','qualification','actor'))
    validate_offer(body['offer'],config['run_id'],config['source_build'],now)
    c.hash_value(body['qualification'])
    c.require(body['actor']==p.BANK_ROOT,'tariff_activation_actor')
    return body


def agreement(root,config,now):
    bank=get(root,'tariff_activation.json'); act=activation(bank,config,now)
    accepted=get(root,'tariff_acceptance.json')
    body=c.verify(accepted,config['peers']['pizzeria']['public_keys'],'MERCHANT_TARIFF_ACCEPTANCE',OWNER_DOMAIN)
    c.require(body==dict(activation_sha256=c.sha(bank),offer_sha256=c.sha(act['offer']),actor=p.PIZZERIA,
                         world=config['run_id']),'tariff_merchant_scope')
    c.require(not (root/'tariff_retired.json').exists(),'tariff_retired')
    return dict(offer=act['offer'],activation_sha256=c.sha(bank),acceptance_sha256=c.sha(accepted))


def control(folder,role,context,qualified=None):
    """Process a local owner's exact, instance-bound decision with the running actor's signer."""
    output='tariff_activation.json' if role=='bank' else 'tariff_acceptance.json'
    path=folder/'tariff_owner_request.json'
    if (folder/output).exists() or not path.exists():
        return
    context.current()
    command=get(folder,path.name)
    c.require(command['instance']==context.identity['instance'] and command['actor']==role
              and command['operation']==('ACTIVATE' if role=='bank' else 'ACCEPT'),'tariff_owner_instance')
    now=int(time.time())
    if role=='bank':
        terms=command['material']
        validate_offer(terms,context.config['run_id'],context.config['source_build'],now)
        c.require(qualified and terms==qualified['offer'] and qualified['module_sha256']==MODULE,'tariff_qualification_binding')
        body=dict(actor=p.BANK_ROOT,offer=terms,qualification=c.sha(qualified))
        purpose='BANK_TARIFF_ACTIVATION'
    else:
        bank=command['material']
        material=activation(bank,context.config,now)
        body=dict(activation_sha256=c.sha(bank),offer_sha256=c.sha(material['offer']),actor=p.PIZZERIA,world=context.config['run_id'])
        purpose='MERCHANT_TARIFF_ACCEPTANCE'
    identity.save(folder/output,c.sign(context.cap,context.keys,purpose,body,OWNER_DOMAIN))


def verify_statement(signed,bank_keys,order):
    value=c.verify(signed,bank_keys,'MERCHANT_TARIFF_SETTLEMENT',STATEMENT_DOMAIN)
    c.shape(value,('version','order_id','order_sha256','world','payee','currency','gross','fee','net',
                   'applied','native','paid_statement_sha256'))
    c.shape(value['applied'],('offer','activation_sha256','acceptance_sha256'))
    native=value['native']
    c.shape(native,('task','order_sha256','module_sha256','qualification','admission','revision','guest','parent','gross','fee','net'))
    offer=value['applied']['offer']
    validate_offer(offer,order['run_id'],offer['build'],order['confirmed_at'])
    for digest in (offer['build'],value['applied']['activation_sha256'],value['applied']['acceptance_sha256'],
                   value['paid_statement_sha256'],native['qualification']):
        c.hash_value(digest)
    for name in ('admission','revision','guest','parent'):
        c.ref(native[name])
    c.require(native['task']=='task:bank:settlement:'+order['run_id'].split(':')[-1]
              and native['order_sha256']==c.sha(order) and all(type(value[k]) is int and type(native[k]) is int
                and native[k]==value[k] for k in ('gross','fee','net')),'tariff_signed_native_join')
    c.require(value['version']==VERSION and value['order_sha256']==c.sha(order)
              and value['order_id']==order['order_id'] and value['world']==order['run_id']
              and value['payee']==order['payee']==p.PIZZERIA and value['currency']==order['currency']
              and value['gross']==order['amount_minor'] and 0<=value['fee']<=value['gross']
              and value['net']==value['gross']-value['fee'] and value['applied']['offer']['terms']==RULE
              and value['native']['module_sha256']==MODULE,'tariff_statement_binding')
    return value


def owner_entry(root,setup,operation,path,pin):
    import hashlib
    import sys
    actors={'tariff-activate':'bank','tariff-accept':'pizzeria','tariff-import':'bank','tariff-retire':'bank','tariff-statement':'pizzeria'}
    c.require(actors[operation]==setup['role'] and path is not None,'tariff_owner_control_role')
    allowed={'tariff-activate':('bank','tariff_offer.json'), 'tariff-accept':('bank','tariff_activation.json'),
             'tariff-import':('pizzeria','tariff_acceptance.json'), 'tariff-retire':('bank','tariff_activation.json'),
             'tariff-statement':('bank','tariff_original_settlement.json')}
    sender,name=allowed[operation]
    expected=root.parent.parent/sender/'STATE'/name
    c.require(path.absolute()==expected and expected.resolve(strict=True)==expected,'tariff_owner_public_material_only')
    raw=identity.read(expected)
    c.require(hashlib.sha256(raw).hexdigest()==pin,'tariff_owner_material_pin')
    value=json.loads(raw)
    config=get(root,'public_peers.json')
    if operation in ('tariff-activate','tariff-accept','tariff-retire'):
        expected=operation.upper()+' '+pin
        c.require(sys.stdin.readline().strip()==expected,'tariff_explicit_owner_decision')
    if operation in ('tariff-activate','tariff-accept'):
        if operation=='tariff-activate':
            validate_offer(value,config['run_id'],config['source_build'],int(time.time()))
            c.require(value==get(root,'tariff_offer.json'),'tariff_received_offer_changed')
        else:activation(value,config,int(time.time()))
        identity.save(root/'tariff_owner_request.json',dict(instance=config['peers'][setup['role']]['instance'],
            actor=setup['role'],operation='ACTIVATE' if operation=='tariff-activate' else 'ACCEPT',material=value))
    elif operation=='tariff-import':
        act=activation(get(root,'tariff_activation.json'),config,int(time.time()))
        body=c.verify(value,config['peers']['pizzeria']['public_keys'],'MERCHANT_TARIFF_ACCEPTANCE',OWNER_DOMAIN)
        c.require(body==dict(activation_sha256=c.sha(get(root,'tariff_activation.json')),offer_sha256=c.sha(act['offer']),
            actor=p.PIZZERIA,world=config['run_id']),'tariff_acceptance_import')
        identity.save(root/'tariff_acceptance.json',value)
    elif operation=='tariff-retire':
        c.require(value==get(root,'tariff_activation.json'),'tariff_retirement_subject')
        activation(value,config,int(time.time()))
        import sqlite3
        database=root/'private/bank/game_ledger.sqlite'
        c.require(database.resolve(strict=True)==database,'tariff_bank_ledger_custody')
        with sqlite3.connect(database.as_uri()+'?mode=rw',uri=True) as db:
            db.execute('BEGIN IMMEDIATE')
            changed=db.execute('UPDATE tariff_scope SET active=NULL WHERE id=1 AND active=?',(c.sha(value),)).rowcount
            c.require(changed==1,'tariff_retire_current_version')
        identity.save(root/'tariff_retired.json',dict(world=config['run_id'],activation=c.sha(value),retired_at=int(time.time())))
    else:
        order=value['order']
        p.validate_order(order)
        body=verify_statement(value['signed'],config['peers']['bank']['public_keys'],order)
        accepted=get(root,'tariff_acceptance.json')
        decoded=c.verify(accepted,config['peers']['pizzeria']['public_keys'],'MERCHANT_TARIFF_ACCEPTANCE',OWNER_DOMAIN)
        applied=body['applied']
        c.require(applied['offer']['build']==config['source_build'] and decoded==dict(
            activation_sha256=applied['activation_sha256'],offer_sha256=c.sha(applied['offer']),actor=p.PIZZERIA,
            world=config['run_id']),'tariff_settlement_accepted_terms')
        c.require(body['applied']['acceptance_sha256']==c.sha(accepted) and
            body['world']==config['run_id'],'tariff_merchant_statement_applicability')
        identity.save(root/'tariff_settlement_received.json',value)
    return 0
