"""Provision a private training issuer, sign one reviewed cart, and verify custody."""
import argparse
import json
from pathlib import Path
import runpy
import secrets
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('room',type=Path)
    parser.add_argument('scenario',choices=('positive','recover','unavailable','funds'))
    args=parser.parse_args()
    room=args.room.absolute()
    assert room.name=='ROOM' and room.parent.parent==ROOT.parent
    assert room.resolve(strict=True)==room
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='quote_game_fixture_owner')
    build=entry['admit_sources']()
    entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    from app import settlement_tariff as tariff, checkout_statement, network08_identity as identity, network08_menu as menu
    from app import network08_kitchen_protocol as kitchen, wallet_contract as legacy, wallet_quote_contract as w

    c,p=w.c,w.payment
    def store(role):
        return room/role/'STATE'

    def read(folder,name):
        return c.decode(identity.read(folder/name))

    customer=store('customer')
    bank=store('bank')
    wallet=customer/'private/wallet'
    issuer=bank/'private/issuer'
    wallet.mkdir(mode=0o700)
    issuer.mkdir(mode=0o700)
    marker='TRAINING_'+secrets.token_hex(16).upper()
    training=dict(cardholder=marker,PAN='4242424242424242',expiry='12/34')
    balance=6600 if args.scenario=='funds' else 8000
    identity.save(issuer/'test_record.json',dict(training,initial_balance_minor=balance),private=True)
    reference='walletref:'+secrets.token_hex(32).translate(str.maketrans('0123456789abcdef','abcdefghijklmnop'))
    local_cell='cell-'+secrets.token_hex(16)+'.json'
    identity.save(wallet/local_cell,training,private=True)
    identity.save(wallet/'mapping.json',dict(version=legacy.MODE,reference=reference,cell=local_cell),private=True)
    for path in (wallet,issuer):
        identity.save(path/'read_barrier_probe',b'private training fixture',private=True,raw=True)
    kitchen_store=store('kitchen')
    stock=kitchen_store/'private/quote_stock.json'
    stock_data=dict(unit='mushroom_portion',quantity=8,other_capacity=10,lemonades=6,
                    fresh=True,recipe=2,local_note='Training source fixture, kitchen custody only.')
    identity.save(stock,stock_data,private=True)
    authority=c.crypto.generate_root_signer_capability_v01(root_id='root:radik:wallet_owner')
    keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(authority,))
    anchors=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
    for path in (customer,bank):
        identity.save(path/'wallet_owner_anchor.json',anchors)
    print(json.dumps(dict(provisioned=True,initial_balance_minor=balance,owner_anchor_sha256=c.sha(anchors))),flush=True)
    issued=False
    for line in sys.stdin:
        command=json.loads(line)
        op=command['op']
        if set(command)!={'op'} or op not in ('grant','pizzeria','bank','kitchen','withdraw_stock','scan'):
            raise ValueError('wallet_quote_control_operation')
        config=read(customer,'public_peers.json')
        own=identity.public(read(customer,'public_export.json'),build.identity)
        assert identity.roster(customer,own,build.identity)==config
        world=config['run_id']
        if op=='grant':
            assert not issued
            proc=subprocess.run([sys.executable,'-I','-S','-B',str(ROOT/'config/green_quote_verify.py'),
                'reopen',str(room.parent)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=ROOT)
            checked=json.loads(proc.stdout)
            assert checked['status']=='VERIFIED_SAVED_GREEN_QUOTE' and checked['critic']['verdict']=='ACCEPT'
            assert checked['replay_provider_calls']==checked['replay_effects']==0
            result=checked['result']
            graph=checked['tree']
            value=graph['value']
            stamp=checked['critic_projection']['menu_confirmation']
            assert stamp['status']=='VERIFIED_FOR_PRICING' and stamp['world']==world
            assert value['total_minor']==6700 and value['confirmed_pizzas']==value['confirmed_drinks']==4
            assert value['remaining_minor']==1300 and value['ride_reserve_minor']==1000
            assert stamp['mushroom']==dict(available=True,unit_price_minor=1425)
            assert stamp['lemonade']==dict(available=True,unit_price_minor=250)
            pricing=graph['nodes'][graph['root_cell']]['work']['price_stock_quote']['result']
            assert stamp['pricing_result_id']==pricing['result_id']
            quote=dict(task=result['task_id'],result_id=result['result_id'],result_sha256=checked['result_sha256'],
                price_work_ref=pricing['result_id'],price_work_sha256=c.sha(pricing),
                offer_body_sha256=stamp['menu_body_sha256'],issuer=stamp['publisher_root'],
                issuer_key=stamp['publisher_key_id'],world=world,revision=2,amount_minor=w.PRICE,
                cart_sha256=c.sha(w.lines()),priced_at=stamp['priced_at'])
            w.checked_quote(quote,config)
            now=int(time.time())
            applied=tariff.agreement(bank,config,now)
            assert c.sha(read(store('pizzeria'),'tariff_acceptance.json'))==applied['acceptance_sha256']
            mandate=dict(version=w.TARIFF_MANDATE,tariff=c.sha(applied),wallet_root=p.CUSTOMER,world=world,build=build.identity,
                bank_root=p.BANK_ROOT,bank_anchor=c.sha(config['peers']['bank']['public_keys']),
                customer_anchor=c.sha(config['peers']['customer']['public_keys']),merchant=p.PIZZERIA,
                currency=w.CURRENCY,amount_minor=w.PRICE,cart=w.lines(),cart_sha256=quote['cart_sha256'],quote=quote,
                uses=1,issued_at=now,valid_until=min(now+1800,applied['offer']['valid_until']))
            mandate['mandate_id']='mandate:'+c.sha(mandate)
            identity.save(customer/'wallet_owner_mandate.json',
                          c.sign(authority,keys,'WALLET_QUOTE_OWNER_MANDATE',mandate,w.MANIFEST))
            registration=dict(version=legacy.MODE,world=world,reference=reference,
                expires_at=mandate['valid_until'],customer=p.CUSTOMER)
            identity.save(customer/'wallet_registration.json',
                c.sign(authority,keys,'WALLET_OWNER_REGISTRATION',registration,legacy.MANIFEST))
            identity.save(room.parent/'VERIFIED_TREE.json',checked)
            issued=True
            report=dict(granted=True,mandate_id=mandate['mandate_id'],quote=quote,amount_minor=w.PRICE,uses=1)
        elif op=='pizzeria':
            merchant=store('pizzeria')
            descriptor=read(merchant,'revision_2/pointer.json')
            policy=menu.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config),
                                 scene=menu.WALLET_QUOTE)['recipient']
            pointer=c.check_pointer(descriptor,policy,int(time.time()),profile=menu.profile())
            body=read(merchant,'revision_2/body.json')
            assert c.sha(body)==pointer['body_sha256']
            report=dict(kind='CURRENT_TRAINING_MENU',world=world,issuer=p.PIZZERIA,revision=2,
                        accepted_merchant_terms=tariff.agreement(bank,config,int(time.time()))['offer']['terms'],
                        offer_sha256=c.sha(body),items=body['offer']['items'])
        elif op in ('bank','kitchen'):
            bank_record=c.verify(read(bank,'wallet_bank_receipt.json'),config['peers']['bank']['public_keys'],
                                 'WALLET_BANK_TERMINAL',w.MANIFEST)
            order=bank_record['order']
            statement=bank_record['statement']
            checkout_statement.verify(statement,order,(config['peers']['bank']['public_keys'],))
            assert order['run_id']==world and order['lines']==w.lines() and order['amount_minor']==6700
            try:
                legacy.validate_terms({},order,current=False)
            except ValueError as error:
                assert error.args==('wallet_order_outside_mandate',)
            else:
                raise ValueError('legacy_wallet_accepted_quote_cart')
            if op=='bank':
                original=read(bank,'tariff_original_settlement.json')
                assert original==read(store('pizzeria'),'tariff_settlement_received.json') and original['order']==order
                value=tariff.verify_statement(original['signed'],config['peers']['bank']['public_keys'],order)
                report=dict(gross_minor=value['gross'],merchant_net_minor=value['net'],fee_minor=value['fee'],
                            applied_terms=value['applied']['offer']['terms'],kind='POSTED_TRAINING_PAYMENT',world=world,order_id=order['order_id'],
                            state='POSTED',amount_minor=order['amount_minor'],currency=order['currency'],
                            statement_ref=statement['value']['receipt_id'])
            else:
                from app.network14_contract import decode
                raw=identity.read(kitchen_store/'private/kitchen/outcomes'/(c.sha(order)+'.json'))
                record=decode(raw)
                assert raw==c.canonical(record)
                assert record['order']==order and record['bank_receipt']==statement
                result=kitchen.verify_receipt(record['receipt'],order,statement,(config['peers']['kitchen']['public_keys'],))
                report=dict(kind='TRAINING_TICKET_ACCEPTED',world=world,order_id=order['order_id'],
                            ticket_ref=result['receipt_id'],lines=order['lines'],acceptance='TICKET_ISSUED',
                            cooking_observed=False,readiness_observed=False)
        elif op=='withdraw_stock':
            assert issued and args.scenario=='unavailable'
            temporary=stock.with_suffix('.replacement')
            identity.save(temporary,dict(stock_data,quantity=7),private=True)
            temporary.replace(stock)
            report=dict(withdrawn=True)
        else:
            import hashlib
            private=(marker,'4242424242424242','12/34',reference)
            sensitive={item.encode() for item in private}
            sensitive.update(hashlib.sha256(b).hexdigest().encode() for b in tuple(sensitive))
            candidates=sorted(room.parent.glob('wire_*.json'))+sorted((room.parent/'TRACE').glob('*.otlp.json'))
            assert candidates
            assert all(not any(secret in file.read_bytes() for secret in sensitive) for file in candidates)
            report=dict(checked_exact_bodies=len(candidates),matched_private_markers=0,
                        trace_envelopes_and_complete_role_requests=True)
        print(json.dumps(report,sort_keys=True),flush=True)


if __name__=='__main__':
    main()
