"""Transfer an accepted Green lookup without transferring payment authority."""

import argparse
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('key','customer','bank','bank-source'))
    parser.add_argument('room', type=Path)
    args = parser.parse_args()
    room = args.room.absolute()
    if room.resolve(strict=True) != room or room.is_relative_to(ROOT) or room.name != 'game':
        raise ValueError('wallet_bridge_owned_game')
    entry = runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='wallet_bridge_entry')
    build = entry['admit_sources']()
    entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    from app import network08_identity as identity, wallet_contract as w, wallet_model
    from app.contracts import canonical, digest
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    c = w.c
    key = room/'private_bridge/signing.key'
    if args.action == 'key':
        key.parent.mkdir(mode=0o700)
        signer = Ed25519PrivateKey.generate()
        identity.save(key,signer.private_bytes_raw(),private=True,raw=True)
        identity.save(room/'wallet_bridge_public.json',dict(
            bridge_public=signer.public_key().public_bytes_raw().hex(),build=build.identity))
        return
    customer = room/'customer/STATE'
    configuration = c.decode(identity.read(customer/'public_peers.json'))
    world = configuration['run_id']
    owner_keys = c.decode(identity.read(customer/'wallet_owner_anchor.json'))
    admitted = w.green_admission(c.decode(identity.read(customer/'wallet_green_admission.json')),
                                 owner_keys,world,build.identity)
    if args.action == 'bank-source':
        from app import checkout_statement
        keys = configuration['peers']['bank']['public_keys']
        record = c.verify(c.decode(identity.read(room/'bank/STATE/wallet_bank_receipt.json')),keys,
                          'WALLET_BANK_TERMINAL',w.MANIFEST)
        order = record['order']
        c.require(order['run_id']==world and order['amount_minor']==w.PRICE
            and record['terminal_use']=='POSTED','wallet_bank_terminal_not_posted')
        checkout_statement.verify(record['statement'],order,(keys,))
        projection = wallet_model.public.observation(order,record['statement'])
        identity.save(room/'bank_model_source.json',dict(world=world,projection=projection,
            order_id=order['order_id'],statement_sha256=c.sha(record['statement'])))
        return
    from config.network14_bridge import verify_green_result
    from app.network14_contract import decode as decode_green
    participant = args.action
    project = room.parent/('wallet-'+participant)
    marker = decode_green(identity.read(project/wallet_model.SCOPE))
    projection = wallet_model.checked_scope(marker,canonical,decode_green,participant)
    goal = wallet_model.CUSTOMER_GOAL if participant=='customer' else wallet_model.BANK_GOAL
    c.require(marker['world']==world and marker['goal']==goal,'wallet_green_owner_text_or_world')
    if participant=='customer':
        approved = decode_green(identity.read(room/'customer_model_source.json'))
        c.require(approved==projection,'wallet_green_offer_changed')
    else:
        approved = c.decode(identity.read(room/'bank_model_source.json'))
        c.require(projection==approved['projection'] and world==approved['world'],'wallet_green_bank_source_changed')
    statement, proof = verify_green_result(build,project,goal,marker['criterion'],marker['source'].encode(),
                                            wallet_scope=marker)
    # The proof's classification is the signed per-game admission. Only the
    # separately pinned controller can use the inert provider under that mode.
    proof.update(status='VERIFIED_WALLET_GREEN_RESULT',mode=admitted['mode'],participant=participant,
                 world=world,public_statement_sha256=digest(statement.encode()))
    if participant=='customer':
        c.require(len(statement.encode())<=512 and decode_green(statement.encode())==w.LOOKUP,
                  'wallet_green_lookup_not_accepted')
        signer = Ed25519PrivateKey.from_private_bytes(identity.read(key,private=True))
        c.require(signer.public_key().public_bytes_raw().hex()==admitted['bridge_public'],
                  'wallet_green_bridge_key_changed')
        value = dict(version=w.GREEN_PROPOSAL,classification=admitted['mode'],world=world,build=build.identity,
            case_sha256=c.sha(projection),proposal=w.LOOKUP,task_id=proof['task_id'],result_id=proof['result_id'],
            result_sha256=proof['result_sha256'],operation=proof['operation'],proof_sha256=c.sha(proof))
        packet = dict(body=value,signature=signer.sign(c.canonical(value)).hex())
        w.green_proposal(packet,admitted,projection)
        identity.save(room/'customer_green_packet.json',packet)
    identity.save(room/(participant+'_green_proof.json'),proof)
    identity.save(room/(participant+'_green_answer.json'),dict(statement=statement,result_id=proof['result_id']))


if __name__=='__main__':
    main()
