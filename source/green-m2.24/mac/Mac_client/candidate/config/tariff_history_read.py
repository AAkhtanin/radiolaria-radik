"""Passive verification of the original signed merchant outcome and kitchen applicability."""
import json
from pathlib import Path
import runpy
import sqlite3
import sys

ROOT=Path(__file__).resolve().parent.parent


def main():
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='settlement_passive_reader')
    build=entry['admit_sources']()
    entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    from app import settlement_tariff as tariff, settlement_ledger as ledger
    from app import network08_kitchen_protocol as kitchen, checkout_statement as statements
    c=tariff.c
    run=Path(sys.argv[1]).absolute()
    c.require(run.resolve(strict=True)==run and run.parent==ROOT.parent,'settlement_history_scope')
    bank=run/'ROOM/bank/STATE'
    merchant=run/'ROOM/pizzeria/STATE'
    item=tariff.get(merchant,'tariff_settlement_received.json')
    original=tariff.get(bank,'tariff_original_settlement.json')
    c.require(item==original,'settlement_history_merchant_join')
    order=item['order']
    keys=tariff.get(bank,'initial_roster.json')['peers']['bank']['public_keys']
    value=tariff.verify_statement(item['signed'],keys,order)
    dbpath=bank/'private/bank/game_ledger.sqlite'
    c.require(dbpath.resolve(strict=True)==dbpath,'settlement_history_owned_ledger')
    with sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True) as db:
        signed=ledger.committed(db,order)
        statement=json.loads(db.execute('SELECT body FROM merchant_statements WHERE order_id=?',(order['order_id'],)).fetchone()[0])
        private_receipt=json.loads(db.execute('SELECT receipt FROM orders WHERE id=?',(order['order_id'],)).fetchone()[0])
        entries=dict(db.execute('SELECT account,minor FROM movements WHERE order_id=?',(order['order_id'],)))
        balance=db.execute('SELECT balance FROM account WHERE id=1').fetchone()[0]
    c.require(signed==item['signed'] and value['paid_statement_sha256']==c.sha(statement),'settlement_history_original')
    paid=kitchen.paid_order(order,statement,(keys,))
    receipt=c.verify(private_receipt,keys,'GAME_RECEIPT',c.sha(order))
    c.shape(receipt,tariff.p.RECEIPT_FIELDS)
    c.require(receipt['order_sha256']==c.sha(order) and receipt['state']==paid['state']=='POSTED','settlement_history_bank_receipt')
    other=dict(order,intent_id='intent:independent-equal-priced-cart')
    other['order_id']='gameorder:'+c.sha({k:v for k,v in other.items() if k!='order_id'})
    tariff.p.validate_order(other)
    c.require(other['order_id']!=order['order_id'] and other['amount_minor']==order['amount_minor'],'settlement_equal_amount_control')
    try:
        kitchen.paid_order(other,statement,(keys,))
    except ValueError as error:
        c.require(error.args==('checkout_statement_not_applicable',),'settlement_wrong_order_refusal_origin')
    else:
        raise ValueError('settlement_wrong_order_accepted')
    if sys.argv[2:] == ['--ticket']:
        store=run/'ROOM/kitchen/STATE'
        custody=tariff.get(store,'private/kitchen/outcomes/'+c.sha(order)+'.json')
        anchors=tariff.get(bank,'initial_roster.json')['peers']
        c.require(custody['order']==order and custody['bank_receipt']==statement,'pizzeria_history_kitchen_join')
        ticket=kitchen.verify_receipt(custody['receipt'],order,statement,(anchors['kitchen']['public_keys'],))
        with sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True) as db:
            debits=db.execute('SELECT order_id,amount FROM debits').fetchall()
            settlements,=db.execute('SELECT count(*) FROM settlements').fetchone()
        ticket_db=store/'private/kitchen/kitchen_ledger.sqlite'
        c.require(ticket_db.resolve(strict=True)==ticket_db,'pizzeria_history_ticket_ledger')
        with sqlite3.connect(ticket_db.as_uri()+'?mode=ro',uri=True) as db:
            tickets,=db.execute('SELECT count(*) FROM tickets').fetchone()
        c.require(debits==[(order['order_id'],6700)] and settlements==tickets==1 and balance==1300,
                  'pizzeria_history_single_effect')
        attempts=tariff.get(run/'customer/state','console_model_turns.json')['attempts']
        c.require([(a['role'],a['outcome']) for a in attempts]==
                  [(role,'COMPLETED') for role in ('orchestrator','architect','critic')],
                  'pizzeria_history_role_ledger')
        print(json.dumps(dict(world_id=order['run_id'],order_id=order['order_id'],game_balance_minor=balance,
            game_debits=len(debits),kitchen_tickets=tickets,ticket_id=ticket['ticket_id'],
            merchant_receipt_id=paid['receipt_id'],signed_settlement_sha256=c.sha(signed),
            payment_sha256=c.sha(statement),ticket_sha256=c.sha(custody['receipt']),entries=entries,
            module=value['native']['module_sha256'],native=value['native'],role_attempts=len(attempts),
            external_provider_calls=0)))
        return
    print(json.dumps(dict(status='PASS_PASSIVE_CURRENT_AND_LEGACY_RECEIPTS',world=order['run_id'],order=order['order_id'],
        signed_settlement=c.sha(signed),entries=entries,balance=balance,paid_statement=paid['receipt_id'],
        native=value['native'],foreign_equal_amount='checkout_statement_not_applicable',provider_calls=0,effects=0)))


if __name__=='__main__':
    main()
