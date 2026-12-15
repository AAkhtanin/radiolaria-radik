"""Fresh read-only bank and kitchen custody check. Public signatures are data, never authority."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import quote


def inspect(run,build):
    run=Path(run).absolute()
    if not run.is_dir() or run.is_symlink() or run.resolve(strict=True)!=run:raise ValueError('world_history_owned_path')
    dbfile=run/'bank/game_ledger.sqlite';uri='file:'+quote(str(dbfile),safe='/')+'?mode=ro'
    kitchenfile=run/'kitchen/kitchen_ledger.sqlite';kitchenuri='file:'+quote(str(kitchenfile),safe='/')+'?mode=ro'
    def passive(event,values):
        if event=='open':
            mode,flags=values[1:3]
            writing=(type(mode) is str and any(x in mode for x in 'wax+')) or (type(flags) is int and bool(flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR)))
            if writing:raise PermissionError('game_passive_write_forbidden')
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.remove','os.rename','os.mkdir','os.symlink','os.link','os.truncate','os.chmod','os.rmdir','os.chdir'):
            raise PermissionError('game_passive_effect_forbidden')
        if event=='sqlite3.connect' and values[0] not in (uri,kitchenuri):raise PermissionError('game_passive_database_readonly')
    sys.addaudithook(passive)
    from app import game_protocol as p,game_menu as m,game_roles as roles,game_bank_action as a
    c=p.c
    def raw(name):
        path=run
        for part in Path(name).parts:
            c.require(part not in ('','..','.') and not Path(name).is_absolute(),'game_read_owned_path')
            path/=part;c.require(not path.is_symlink(),'game_read_symlink')
        return path.read_bytes()
    def data(name):return json.loads(raw(name))
    result_raw=raw('result.json');result=json.loads(result_raw)
    closure_raw=raw('closure.json');closure=json.loads(closure_raw)
    c.require(closure['all_reaped'] and closure['processes']==result['processes']
        and all(p['reaped'] and p['group_closed'] for p in closure['processes']),'world_history_held_closure')
    c.require(result['status']=='PASS_PIZZERIA_FULFILLMENT_ROUTE' and result['build_id']==build.identity,'game_read_completed_source')
    dbsha=hashlib.sha256(raw('bank/game_ledger.sqlite')).hexdigest()
    anchors={}
    for name in ('pizzeria','customer','drs','bank1','bank2'):
        events=[json.loads(line) for line in raw(name+'.stdout.jsonl').splitlines()]
        hello=next(x for x in events if x['kind']=='PUBLIC_KEYS')
        process=next(x for x in result['processes'] if x['name']==name)
        c.require(process['exit_code']==0 and process['reaped'] and process['group_closed']
            and hello['process_id']==process['pid'],'game_read_actual_process')
        anchors[name]=hello['public_keys']
    c.require(anchors['bank1']['key_ids']!=anchors['bank2']['key_ids'],'game_read_fresh_bank_key')
    with sqlite3.connect(uri,uri=True) as db:
        genesis=json.loads(db.execute('SELECT body FROM genesis WHERE id=1').fetchone()[0])
        c.require(genesis['run_id']==result['run_id'] and genesis['policy']==p.POLICY
            and genesis['initial_bank_keys']==anchors['bank1'],'game_read_genesis_custody')
        balance=db.execute('SELECT balance FROM account WHERE id=1').fetchone()[0]
        debit_rows=db.execute('SELECT order_id,amount FROM debits').fetchall()
        order_rows=db.execute('SELECT body,state,receipt,native_proof FROM orders ORDER BY rowid').fetchall()
    c.require(balance==600 and len(debit_rows)==1 and debit_rows[0][1]==2400
        and balance==3000-sum(x[1] for x in debit_rows),'game_read_accounting')
    customer=data('customer/game_result.json');c.require(customer['receipts']==result['accepted_receipts']
        and customer['drafts']==result['drafts'],'world_history_original_bank_outcomes')
    c.require(customer['orders']==result['orders'] and len(order_rows)==2,'game_read_order_count')
    summaries=[]
    for encoded,state,encoded_receipt,encoded_proof in order_rows:
        order=json.loads(encoded);receipt=json.loads(encoded_receipt);proof=None if encoded_proof is None else json.loads(encoded_proof)
        p.validate_order(order)
        accepted=next(row for row in customer['receipts'] if row['order']==order)
        c.require(accepted['receipt']==receipt and accepted['state']==state,'game_read_consumed_bank_receipt')
        body=roles.verify_receipt(receipt,order,(anchors['bank1'],anchors['bank2']))
        evidence=data('customer/orders/'+c.sha(order)+'.json')['source'];draft=evidence['draft']
        c.require(draft==data('customer/drafts/'+draft['draft_id'].split(':')[1]+'.json')
            and c.sha(draft)==order['draft_sha256'],'game_read_exact_draft')
        revision=draft['output']['source_revision'];name='customer/revision_'+str(revision)+'/accepted.json'
        witness_raw=raw(name);witness=json.loads(witness_raw)
        c.require(Path(draft['witness_ref']['path']).parts[-3:]==tuple(Path(name).parts)
            and len(witness_raw)==draft['witness_ref']['size_bytes']
            and hashlib.sha256(witness_raw).hexdigest()==draft['witness_ref']['sha256'],'game_read_native_witness_bytes')
        producer=data('pizzeria/revision_'+str(revision)+'/native_work.json')
        offer=evidence['bundle']['body']['offer']
        c.require(producer['output']==offer and producer['artifact']['artifact_id']==evidence['bundle']['body']['source_work_ref']
            and witness['work']['artifact']['artifact_id']==order['consumed_work_ref']
            and witness['actual_output']==witness['work']['output']==draft['output'],'game_read_native_return_chain')
        c.require(all(work['attempts']==1 and work['provider_calls']==0 for work in (producer,witness['work'])),'game_read_native_work_count')
        policy=m.policies(anchors['pizzeria'])['recipient']
        c.check_bundle(evidence['bundle'],evidence['descriptor'],evidence['request'],evidence['status'],policy,
            order['confirmed_at'],{}, {},profile=m.profile())
        c.require(evidence['request']['use_class']=='GAME_ORDER','game_read_source_use')
        if state=='POSTED':
            c.require(proof is not None and proof['executor_starts']==1 and proof['root']['result']['decision']=='ACCEPT'
                and proof['packet_id']==body['packet_ref'] and c.sha(proof)==body['native_proof_sha256']
                and c.sha(proof['effect_core'])==proof['body_sha256']==body['effect_core_sha256']
                and proof['receipt']['artifact_id']==body['native_receipt_ref'],'game_read_native_effect_join')
            payload=proof['receipt']['payload']
            c.require(payload['mock_execution_status']=='PASS' and payload['real_world_effects_count']==0,'game_read_simulated_native_effect')
            pin=json.loads(build.manifest_bytes)['pins']['app/game_bank_action.py']
            c.require({x['public_symbol'] for x in proof['admission']['code_sources']}==
                {'app.game_bank_action.inputs','app.game_bank_action.outputs','app.game_bank_action.execute'}
                and all(x['source_sha256']==pin==hashlib.sha256(x['source_utf8'].encode()).hexdigest()
                    for x in proof['admission']['code_sources']),'game_read_observed_callback_pin')
        else:c.require(state=='REFUSED' and proof is None and body['reason']=='INSUFFICIENT_GAME_FUNDS','game_read_refusal_zero_effect')
        summaries.append(dict(order_id=order['order_id'],receipt_id=body['receipt_id'],state=state,
            amount_minor=order['amount_minor'],currency=order['currency']))
    duplicates=data('customer/duplicate_controls.json')
    c.require(duplicates['original_receipt_sha256']==duplicates['duplicate_receipt_sha256']
        and len(duplicates['controls'])==2 and all(x['state']=='REFUSED_ORDER_ID_CONFLICT' for x in duplicates['controls']),
        'game_read_duplicate_and_conflicts')
    before=data('bank/epoch_1_result.json')['snapshot'];after=data('bank/epoch_2_result.json')['snapshot']
    c.require(before['account']==after['account'] and before['orders'][0]==after['orders'][0],'game_read_restart_exact_outcome')
    cut=data('bank/ack_cut.json');c.require(cut['after_durable_commit'] and not cut['response_sent'],'game_read_actual_ack_cut')
    merchant=data('pizzeria/game_result.json')
    c.require(len(merchant['notices'])==2,'game_read_merchant_count')
    for notice in merchant['notices']:
        accepted=next(row for row in customer['receipts'] if row['order']==notice['order'])
        c.require(notice['receipt']==accepted['receipt'] and notice['fulfillment'] is False
            and notice['review']['result']['decision']=='ACCEPT','game_read_merchant_consumption')
        roles.verify_receipt(notice['receipt'],notice['order'],(anchors['bank1'],anchors['bank2']))
        ack=data('customer/merchant_readback/'+c.sha(notice['receipt'])+'.json')
        c.require(ack['kind']=='NOTICE_ACK','game_read_merchant_ack_kind')
        value=c.verify(ack['value'],anchors['pizzeria'],'GAME_NOTICE_ACK',p.POLICY_SHA)
        c.require(value==dict(order_id=notice['order']['order_id'],receipt_sha256=c.sha(notice['receipt']),
            observed_state=notice['observed_state']),'game_read_merchant_exact_ack')
    c.require(dbsha==hashlib.sha256(raw('bank/game_ledger.sqlite')).hexdigest() and a._OWNER is None
        and a.CURRENT.get() is None,'game_passive_state_or_authority_changed')
    from app import kitchen_action as ka,kitchen_protocol as k
    kitchen_sha=hashlib.sha256(raw('kitchen/kitchen_ledger.sqlite')).hexdigest()
    for name in ('kitchen1','kitchen2'):
        events=[json.loads(line) for line in raw(name+'.stdout.jsonl').splitlines()]
        hello=next(x for x in events if x['kind']=='PUBLIC_KEYS')
        process=next(x for x in result['processes'] if x['name']==name)
        c.require(process['exit_code']==0 and process['reaped'] and process['group_closed']
            and hello['process_id']==process['pid'],'kitchen_read_actual_process')
        anchors[name]=hello['public_keys']
    c.require(anchors['kitchen1']['key_ids']!=anchors['kitchen2']['key_ids'],'kitchen_read_fresh_key')
    with sqlite3.connect(kitchenuri,uri=True) as db:
        genesis=json.loads(db.execute('SELECT body FROM genesis WHERE id=1').fetchone()[0])
        c.require(genesis['run_id']==result['run_id'] and genesis['initial_kitchen_keys']==anchors['kitchen1']
            and genesis['policy']==k.POLICY,'kitchen_read_genesis')
        rows=db.execute('SELECT body,bank_receipt,state,receipt,native_proof FROM orders').fetchall()
        tickets=db.execute('SELECT id,order_id,body FROM tickets').fetchall()
        c.require(len(rows)==len(tickets)==1,'kitchen_read_exact_counts')
        encoded,encoded_bank,state,encoded_receipt,encoded_proof=rows[0]
        order=json.loads(encoded);bank=json.loads(encoded_bank);merchant_receipt=json.loads(encoded_receipt);proof=json.loads(encoded_proof)
        body=k.verify_receipt(merchant_receipt,order,bank,(anchors['kitchen1'],anchors['kitchen2']))
        c.require(state=='TICKET_ISSUED' and (tickets[0][0],tickets[0][1])==(body['ticket_id'],order['order_id'])
            and json.loads(tickets[0][2])==proof['effect_core'],'kitchen_read_ticket_core')
        k.paid_order(order,bank,(anchors['bank1'],anchors['bank2']))
        source=data('customer/orders/'+c.sha(order)+'.json')['source']
        k.checked_source(order,source,anchors['pizzeria'])
        c.require(order==customer['orders'][0] and bank==customer['receipts'][0]['receipt'],'kitchen_read_original_paid_order')
        full_customer=data('customer/fulfillment_result.json')
        consumed=full_customer['kitchen_receipts']
        c.require(consumed==result['kitchen_receipts'],'world_history_original_merchant_outcomes')
        c.require(len(consumed)==1 and consumed[0]['receipt']==merchant_receipt and consumed[0]['bank_receipt']==bank
            and consumed[0]['order']==order and consumed[0]['review']['result']['decision']=='ACCEPT','kitchen_read_customer_consumption')
        c.require(proof['root']['result']['decision']=='ACCEPT' and proof['executor_starts']==1
            and proof['packet_id']==body['packet_ref'] and c.sha(proof)==body['native_proof_sha256']
            and c.sha(proof['effect_core'])==proof['body_sha256']==body['effect_core_sha256']
            and proof['receipt']['artifact_id']==body['native_receipt_ref'],'kitchen_read_native_proof')
        pin=json.loads(build.manifest_bytes)['pins']['app/kitchen_action.py']
        c.require({x['public_symbol'] for x in proof['admission']['code_sources']}==
            {'app.kitchen_action.inputs','app.kitchen_action.outputs','app.kitchen_action.execute'}
            and all(x['source_sha256']==pin==hashlib.sha256(x['source_utf8'].encode()).hexdigest()
                for x in proof['admission']['code_sources']),'kitchen_read_callback_pins')
        c.require(proof['receipt']['payload']['mock_execution_status']=='PASS'
            and proof['receipt']['payload']['real_world_effects_count']==0,'kitchen_read_simulated_only')
    before=data('kitchen/epoch_1_result.json')['snapshot'];after=data('kitchen/epoch_2_result.json')['snapshot']
    c.require(before['counts']==after['counts']==dict(tickets=1,reservations=1)
        and before['orders']==after['orders'] and before['tickets']==after['tickets'],'kitchen_read_restart_exact')
    cut=data('kitchen/ack_cut.json')
    c.require(cut['after_durable_commit'] and not cut['response_sent'] and cut['ticket_id']==body['ticket_id'],
        'kitchen_read_actual_ack_cut')
    duplicates=data('customer/kitchen_duplicate_controls.json')
    c.require(duplicates['original_receipt_sha256']==duplicates['duplicate_receipt_sha256']==c.sha(merchant_receipt)
        and len(duplicates['controls'])==2 and all(x['state']=='REFUSED_ORDER_ID_CONFLICT' for x in duplicates['controls']),
        'kitchen_read_no_duplicate_ticket')
    refused=data('customer/kitchen_refusals.json')
    c.require(refused['order_id']==customer['orders'][1]['order_id'] and refused['ticket_created'] is False
        and refused['wrong_paid_receipt']['state']==refused['bank_refusal']['state']=='REFUSED_PAYMENT',
        'kitchen_read_second_order_no_ticket')
    c.require(kitchen_sha==hashlib.sha256(raw('kitchen/kitchen_ledger.sqlite')).hexdigest()
        and ka._OWNER is None and ka.CURRENT.get() is None,'kitchen_passive_state_or_authority_changed')
    wire=raw('bank/wire_epoch_1/received_001.json');message=c.decode(wire)
    c.require(message['version']=='green.game_wire.v01' and message['kind']=='REQUEST','world_history_original_request')
    original=c.verify(message['value'],anchors['customer'],'GAME_REQUEST',p.POLICY_SHA)
    p.validate_request(original,bank_key_id=anchors['bank1']['key_ids'][0],now=original['issued_at'])
    c.require(original['op']=='POST' and original['order']==customer['orders'][0]
        and c.canonical(message)==wire,'world_history_exact_original_post')
    probe=dict(version='green.closed_game_request_probe.v01',from_world=result['run_id'],
        original_request_utf8=wire.decode(),sha256=hashlib.sha256(wire).hexdigest(),size_bytes=len(wire))
    return dict(status='PASS_FRESH_FULFILLMENT_READBACK',profile='green.closed_game_history.v01',world_id=result['run_id'],
        build_id=build.identity,result_acquisition=dict(sha256=hashlib.sha256(result_raw).hexdigest(),size_bytes=len(result_raw)),
        closure_acquisition=dict(sha256=hashlib.sha256(closure_raw).hexdigest(),size_bytes=len(closure_raw)),orders=summaries,game_balance_minor=balance,game_debits=1,native_work=4,
        native_bank_effects=1,kitchen_tickets=1,kitchen_native_effects=1,merchant_receipt_id=body['receipt_id'],
        ticket_id=body['ticket_id'],bank_receipts=[dict(order_id=x['order']['order_id'],receipt=x['receipt']) for x in customer['receipts']],
        merchant_receipts=[dict(order_id=x['order']['order_id'],receipt=x['receipt']) for x in consumed],
        bank_ledger_sha256=dbsha,kitchen_ledger_sha256=kitchen_sha,processes=result['processes'],
        new_orders=0,new_debits=0,new_kitchen_tickets=0,new_work=0,provider_calls=0,authority_restored=False,
        database_exact=True,historical_request_probe=probe,
        scope='RECORDED_CLOSED_WORLD_SIGNATURES_AND_RECEIPTS_NOT_CURRENT_AUTHORITY')
