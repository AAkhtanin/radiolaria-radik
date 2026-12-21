"""One delivery-only successor to a confirmed local print commitment."""
import json
from . import operation_record as ops
from . import freight as f, print_journal as j, home_terms, home_estimate as est
from .print_journal import PAY, BOOK, DEBIT, ORDER, TARGET, READ, require, same, digest, raw, fresh, p

GRANT='new freight debit then instruction on that payment only'


def guard(receiver,db,grant,continuing=None):
    """One objective even across different intents. Inspect the ledger under its own lock."""
    a=receiver.actor
    old=a.read('buyer','decision',grant)
    s=old['scope']
    require(s['permission']==j.DELIVERY and s['buyer']==old['issuer'] and old['approved'] is True,
            'no_predecessor')
    rows=db.execute('SELECT operation,state FROM freight_objectives WHERE buyer=? AND subject=?',
                    (s['buyer'],s['case'])).fetchall()
    prior=s['refs'][PAY if receiver.role=='bank' else BOOK]
    for op,state in rows:
        if continuing and continuing['value']['operation']==op:
            stored=db.execute('SELECT wire FROM freight_events WHERE operation=?',(op,)).fetchone()
            require(stored and stored[0]==raw(continuing),'other_continuation')
            continue
        require(op==prior,'existing_obligation')
        ops.settled(state,'CLOSED_UNUSED')
    return [op for op,state in rows if op==prior]


def allowed(receiver,db,prior,quote,continuing=None):
    original=guard(receiver,db,prior['grant'],continuing)
    role=receiver.role
    s=prior['grant']['value']['scope']
    if role=='bank':
        if prior['payment']:
            require(original==[s['refs'][PAY]],'closure_missing')
            wire,doc=db.execute('SELECT wire,receipt FROM freight_events WHERE operation=? AND phase=?',
                              (original[0],'close')).fetchone()
            require(wire==raw(prior['payment']['body']) and doc==raw(prior['payment']['receipt']),
                    'wrong_closure')
        else:
            require(not original,'payment_not_absent')
    else:
        require(not original,'instruction_not_absent')
        row=db.execute('SELECT response FROM route_quotes WHERE case_id=? AND terms=?',
                       (s['case'],quote['value']['terms'])).fetchone()
        require(row and row[0]==raw(quote),'not_current_quote')


def lineage(a,prior):
    old=a.read('buyer','decision',prior['grant'])
    s=old['scope']
    purchase=prior['order']
    command=a.read('buyer','command',purchase)
    printed=a.read('buyer','decision',command['decision'])
    common={k:v for k,v in s.items() if k not in ('permission','beneficiary','amount','dependency')}
    refs=s['refs']
    require(refs==j.references(s['case'],s['intent'],s['estimate']) and
            all(s[k]==card['signer'] for k,card in a.cards.items()) and s['currency']=='EUR' and
            old['approved'] is True and old['expires']<=a.now() and s['permission']==j.DELIVERY and
            s['beneficiary']==s['carrier'] and s['dependency']=={PAY:refs[ORDER],BOOK:refs[PAY]} and
            command['kind']==ORDER and command['operation']==refs[ORDER] and
            command['receiver']==s['printer'] and printed['approved'] is True and
            same(printed['scope'],dict(common,permission=j.PRINT,amount=s['print_minor'],
                 beneficiary=s['printer'],dependency={ORDER:refs[DEBIT]})),'unrelated_print')
    production=j.check_receipt(a,purchase,prior['production'])['effect']
    paid=command['payment']
    debit=a.read('buyer','command',paid['request'])
    require(debit['kind']==DEBIT and debit['operation']==refs[DEBIT] and debit['receiver']==s['bank']
            and same(debit['decision'],command['decision']) and
            j.check_receipt(a,paid['request'],paid['receipt'])['effect']['debit']==s['print_minor'] and
            production['route_independent'] is True and production['slot']==refs['slot'],'wrong_production')
    intent=a.read('buyer','address',prior['intent'])
    require(intent['authority']=='request_only' and intent['case']==s['case'] and
            intent['estimate']==s['estimate'] and intent['previous']==s['intent'] and
            old['expires']<=intent['at'] and intent['address']!=s['address'],'wrong_revision')
    if prior['payment']:
        row=prior['payment']
        original=a.read('buyer','command',row['body'])
        require(original['kind']==PAY and original['operation']==refs[PAY] and
                same(original['decision'],prior['grant']) and
                f.check(a,row['body'],row['receipt'])=='CLOSED_UNUSED','nonfinal_payment')
    else:
        unsent=a.read('buyer','unsent',prior['unsent'])
        require(unsent['grant']==digest(prior['grant']) and unsent['operations']==[refs[PAY],refs[BOOK]]
                and unsent['at']>=intent['at'],'no_unsent_proof')
    old_ship=p.verify(a.cards['buyer'],'estimate.shipping',prior['shipment'])
    terms=p.verify(a.cards['carrier'],'estimate.terms',prior['tariff'])
    priced=p.verify(a.cards['carrier'],'estimate.quote',prior['quote'])
    require(digest(prior['shipment'])==s['shipping'] and digest(prior['tariff'])==s['carrier_terms']
            and digest(prior['quote'])==s['quote'] and priced['request']==s['shipping']
            and priced['manifest']==old_ship['manifest'] and old_ship['use']==s['use']
            and old_ship['terms']==s['carrier_terms'] and old_ship['destination']==s['address']
            and old_ship['case']==s['case'] and terms['destination']==s['address']
            and old_ship['deadline']==s['deadline'] and old_ship['handoff']==s['production']['handoff'],
            'old_manifest')
    return s,old_ship,terms['record'],intent


def timing(q,tariff,now):
    require(tariff['available'] is True and tariff['destination']==q['address'],'service_unavailable')
    t=est.interval(q['handoff'],q['receiving'],tariff,q['deadline'])
    require(now<t['pickup'] and q['ready']<=t['pickup'] and t['delivered']<=q['deadline'],'pickup_unavailable')
    return t


def price(q,tariff,now):
    when=timing(q,tariff,now)
    require(same(q['box'],tariff['box']) and same(q['box'],est.c.BOX),'packing_not_applicable')
    est.c.check_manifest(q['manifest'],tariff['box'])
    charge=tariff['route_minor']
    require(type(charge) is int and charge>=0,'route_price')
    return when,est.c.cents(tariff['rates'],q['manifest'])+charge


def enquiry(a,prior,query):
    s,m,tariff,intent=lineage(a,prior)
    q=a.read('buyer','route_request',query)
    require(q['prior']==digest(prior) and q['intent']==digest(prior['intent']) and q['case']==s['case']
            and q['address']==intent['address'] and q['use']==s['use'] and q['currency']==s['currency']
            and q['deadline']==s['deadline'] and q['production']==digest(prior['production']) and
            q['ready']==s['production']['ready'] and q['handoff']==m['handoff'] and
            q['manifest']==m['manifest'] and q['box']==tariff['box'] and q['packed_at']==m['issued']
            and q['at']>=intent['at'] and q['carrier']==s['carrier'],'changed_consumption')
    return q


def clearance(receiver,grant,prior=None,query=None):
    """A status read at the bank cannot lift a pending or posted liability."""
    with receiver.db() as db:
        db.execute('BEGIN IMMEDIATE')
        a=receiver.actor
        guard(receiver,db,grant)
        require(receiver.role=='bank' and prior and prior['grant']==grant,'proof_required')
        q=enquiry(a,prior,query)
        allowed(receiver,db,prior,None)
        payment=prior['order']['value']['payment']
        require(same(receiver.original(db,payment['request']),payment['receipt']),'missing_print_payment')
        return a.sign('route_balance',query=digest(query),prior=q['prior'],account=receiver.account(db),
                      permission='read_only')


def carrier(receiver,prior,query,balance,record=None,terms=None,shipment=None):
    a=receiver.actor
    require(receiver.role=='carrier','carrier_only')
    q=enquiry(a,prior,query)
    funds=a.read('bank','route_balance',balance)
    require(funds['query']==digest(query) and funds['prior']==q['prior'],'other_balance')
    with receiver.db() as db:
        db.execute('BEGIN IMMEDIATE')
        cfg,left=receiver.state(db)
        guard(receiver,db,prior['grant'])
        require(left>0 and same(cfg['terms'],prior['tariff']),'no_service')
        if record is not None:
            timing(q,record,a.now())
            require(same(record['box'],q['box']),'different_packaging')
            end=min(record['valid_to'],cfg['policy']['value']['until'],q['deadline'])
            require(a.now()<end,'terms_expired')
            return a.sign('route_terms',query=digest(query),record=record,id=fresh(),until=end,
                          currency=q['currency'],production=q['production'],balance=digest(balance))
        t=a.read('carrier','route_terms',terms)
        require(t['query']==digest(query) and t['balance']==digest(balance) and a.now()<t['until'],'old_terms')
        request=a.read('buyer','route_shipping',shipment)
        require(matches(request,q,terms,query),'other_shipping')
        when,total=price(request,t['record'],a.now())
        response=a.sign('route_quote',id=fresh(),case=q['case'],address=q['address'],request=digest(shipment),
            terms=digest(terms),currency=q['currency'],total_minor=total,timing=when,all_in=True,firm=True,until=t['until'])
        db.execute('INSERT INTO route_quotes VALUES(?,?,?)',(q['case'],digest(terms),raw(response)))
        return response


def matches(request,q,terms,query):
    return all(same(request[k],v) for k,v in q.items() if k not in ('issuer','wall','at')) and (
        request['terms']==digest(terms) and request['query']==digest(query) and request['at']>=terms['value']['at'])


def evaluate(a,docs):
    prior=docs['prior']
    s=prior['grant']['value']['scope']
    q=enquiry(a,prior,docs['query'])
    funds=a.read('bank','route_balance',docs['balance'])
    terms=a.read('carrier','route_terms',docs['terms'])
    req=a.read('buyer','route_shipping',docs['shipment'])
    quote=a.read('carrier','route_quote',docs['quote'])
    require(q['at']<=funds['at']<=terms['at']<=req['at']<=quote['at']<=a.now()<quote['until']==terms['until']
            and terms['until']<=terms['record']['valid_to'] and quote['terms']==digest(docs['terms'])
            and terms['query']==funds['query']==digest(docs['query']) and funds['prior']==digest(prior)
            and terms['balance']==digest(docs['balance']) and terms['production']==q['production']
            and matches(req,q,docs['terms'],docs['query']) and quote['request']==digest(docs['shipment'])
            and quote['case']==s['case'] and quote['address']==q['address'] and quote['all_in'] is True and quote['firm'] is True
            and terms['currency']==quote['currency']==s['currency'],'mismatched_route_quote')
    when,total=price(req,terms['record'],a.now())
    require(total==quote['total_minor'] and same(when,quote['timing']),'changed_carriage')
    balance=funds['account']
    require(balance['print_debits'].get(s['refs'][DEBIT])==s['print_minor'] and
            all(t['state']=='CLOSED_UNUSED' for t in balance['freight'].values()),'outstanding_balance')
    available=min(balance['available'],q['budget']-s['print_minor'])
    require(0<total<=available,'route_funds')
    return dict(case=q['case'],version=s['version']+1,revision=q['revision'],intent=q['intent'],
                predecessor=s['estimate'],order=s['refs'][ORDER],slot=s['refs']['slot'],
                print_operation=s['refs'][DEBIT],production=q['production'],outcome='CLOSED_UNUSED' if
                prior['payment'] else 'NEVER_RELEASED',address=q['address'],carrier=q['carrier'],
                quote=digest(docs['quote']),shipping=digest(docs['shipment']),timing=when,
                deadline=q['deadline'],currency=q['currency'],until=min(terms['until'],when['pickup']),
                manifest=q['manifest'],packed_at=q['packed_at'],use=q['use'],print_paid=s['print_minor'],
                available=available,authorize_only=total,projected_spent=s['print_minor']+total,
                projected_balance=available-total,documents=digest(docs))


def line(a,docs):
    result=evaluate(a,docs)
    old=docs['prior']['grant']['value']['scope']
    refs=j.references(old['case'],result['intent'],digest(result))
    refs.update({k:old['refs'][k] for k in (DEBIT,ORDER,'slot')})
    return dict(result,estimate=digest(result),amount=result['authorize_only'],refs=refs,
            beneficiary=old['carrier'],offer=old['offer'],dependency={PAY:refs[ORDER],BOOK:refs[PAY]},
            permission=GRANT,bank=old['bank'],printer=old['printer'],buyer=old['buyer'])


def signed_command(a,wire):
    v=a.read('buyer','command',wire)
    d=a.read('buyer','decision',v['decision'])
    s=line(a,v['terms'])
    k=v['kind']
    require(d['approved'] is True and d['actor']=='simulated_owner' and same(d['scope'],s) and
            k in (PAY,BOOK) and v['operation']==s['refs'][k] and v['receiver']==s[TARGET[k]]
            and v['terms']['production_request']==v['terms']['prior']['order'] and
            d['at']>=v['terms']['quote']['value']['at'],'not_authorized_for_route')
    j.valid(d,v['at'])
    if k==BOOK:
        paid=v['payment']
        debit=a.read('buyer','command',paid['request'])
        require(debit['operation']==s['refs'][PAY] and debit['receiver']==s['bank']
                and debit['kind']==PAY and same(debit['terms'],v['terms']) and same(debit['decision'],v['decision'])
                and f.check(a,paid['request'],paid['receipt'])=='POSTED' and
                paid['receipt']['value']['at']<=v['at'],'not_paid_for_route')
    else:
        require(v['payment'] is None,'unexpected_payment')
    return v,d,s

def describe(result):
    t=result['timing']
    return (f"V{result['version']} · Print already paid {est.amount(result['print_paid'])}, slot confirmed. "
            f"Original delivery {result['outcome']}. {result['address']} via {result['carrier']}. "
            f"Pickup {est.stamp(t['pickup'])}, arrival {est.stamp(t['delivered'])}, "
            f"deadline {est.stamp(result['deadline'])}. Valid before {est.stamp(result['until'])}. "
            f"Available {est.amount(result['available'])}. Delivery only {est.amount(result['authorize_only'])}. "
            f"Projected total {est.amount(result['projected_spent'])}, balance {est.amount(result['projected_balance'])}. "
            "Payment may succeed without carrier acceptance. No physical dispatch confirmed.")


def transition(session,job,b,v):
    from . import print_order as po
    a=session.a
    op=v['operation']
    summary=po.summary(b)
    require(not session.live and summary['new_delivery']=='QUOTE_ONLY','original_delivery_unresolved')
    r=json.loads(raw(job.get('reroute',{})))
    scope=b['scope']
    stage=job['state']
    sending=('route_prepare','route_release','route_ack')
    if op=='route_start':
        require(stage in ('ADDRESS_PENDING','ROUTE_REVIEW') and b['requested'] and
                not r.get('decision') and not b['queue'] and BOOK not in b['sends'],'route_already_bound')
        saved=job['history'][-1]
        require(saved['receipt']==scope['estimate']==digest(saved['result']) and
                digest(saved['work']['native'])==scope['use'] and
                same(est.c.fields(saved['work']['native']['projection']),saved['work']['shipping']['value']['manifest']),
                'not_original_pack')
        old=f.basis(job,b)
        prior=dict(grant=b['approvals']['delivery'],intent=b['intent'],order=old['production_request'],
                   production=old['production'],tariff=old['terms'],shipment=old['shipment'],quote=old['quote'])
        if PAY in b['sends']:
            row=b['journal'][PAY]
            require(row['state']=='CLOSED_UNUSED' and PAY in b['verified'],'not_final')
            prior.update(payment=dict(body=row['body'],receipt=row['receipt']))
        else:
            prior.update(payment=None,unsent=a.sign('unsent',grant=digest(prior['grant']),
                         operations=[scope['refs'][PAY],scope['refs'][BOOK]]))
        _,manifest,tariff,intent=lineage(a,prior)
        q=a.sign('route_request',case=job['id'],revision=fresh(),prior=digest(prior),intent=digest(b['intent']),
                 address=intent['address'],receiving=v['receiving'],currency=scope['currency'],
                 production=digest(prior['production']),handoff=manifest['handoff'],deadline=scope['deadline'],
                 budget=job['request']['budget_minor'],carrier=scope['carrier'],ready=scope['production']['ready'],
                 use=scope['use'],manifest=manifest['manifest'],box=tariff['box'],packed_at=manifest['issued'])
        archive=job.get('prior_routes',[])+([r] if r else [])
        r=dict(docs=dict(prior=prior,query=q,production_request=prior['order']),sends=[],queue=[],journal={},reads=[])
        home_terms.commit(session.home,job,reroute=r,prior_routes=archive,state='ROUTE_REQUEST',
               summary=dict(summary,new_delivery='PRICING'),current=None,receipt_sha256=None,
               statement='Checking delivery terms only. Production is unchanged.')
        return dict(prior=prior,query=q)
    require(r,'route_request_required')
    docs=r['docs']
    if op=='route_ship':
        require(stage=='ROUTE_REQUEST','route_already_bound')
        val=a.read('carrier','route_terms',v['terms'])
        account=a.read('bank','route_balance',v['balance'])
        query=docs['query']
        require(val['query']==account['query']==digest(query) and val['balance']==digest(v['balance']) and
                a.now()<val['until'],'other_terms')
        po.account_check(b,account['account'])
        q=enquiry(a,docs['prior'],query)
        timing(q,val['record'],a.now())
        require(q['box']==val['record']['box'],'packing_not_applicable')
        data={k:x for k,x in q.items() if k not in ('at','issuer','wall')}
        shipment=a.sign('route_shipping',terms=digest(v['terms']),query=digest(query),**data)
        docs.update(terms=v['terms'],balance=v['balance'],shipment=shipment)
        home_terms.commit(session.home,job,reroute=r,state='ROUTE_PRICING')
        return shipment
    if op=='route_offer':
        require(stage=='ROUTE_PRICING','route_already_bound')
        docs['quote']=v['quote']
        result=evaluate(a,docs)
        r.update(result=result,estimate=digest(result),scope=line(a,docs))
        home_terms.commit(session.home,job,reroute=r,state='ROUTE_REVIEW',current=r['estimate'],
                          receipt_sha256=r['estimate'],statement=describe(result)+' Awaiting a separate decision.',
                          summary=dict(summary,new_delivery='NOT_APPROVED'))
        return dict(result=result,estimate=r['estimate'],scope=digest(r['scope']))
    require('result' in r and digest(r['result'])==r['estimate']==job['current']==job['receipt_sha256']
            and r['result']['documents']==digest(docs),'no_current_route')
    target=r['scope']
    def save(state,notice):
        require(len(r['sends'])==len(set(r['sends'])) and
                set(r['queue'])=={x['operation'] for x in r['journal'].values() if x['state']=='PREPARED'},
                'route_journal')
        pay=r['journal'].get(PAY,{})
        done=pay.get('state')=='POSTED'
        risk=target['amount'] if pay.get('state')=='UNKNOWN' else 0
        left=pay['receipt']['value']['effect']['balance'] if done else summary['posted_balance']
        details=dict(summary,new_delivery=state,posted_balance=left,available_minor=left-risk,
                unresolved_additional_minor=risk,route_payment=pay.get('state','NOT_SENT'),
                route_instruction=r['journal'].get(BOOK,{}).get('state','NOT_SENT'),
                spent=target['print_paid']+(target['amount'] if done else 0))
        text=describe(r['result']) if not r['sends'] else (
                f"Print paid, slot confirmed. Original delivery {target['outcome']}. "
                f"{target['address']}. Freight payment {details['route_payment']}. "
                f"Spent {est.amount(details['spent'])}. Safely available {est.amount(left-risk)}. "
                "Physical printing, dispatch and delivery unobserved.")
        home_terms.commit(session.home,job,reroute=r,state=state,summary=details,statement=text+' '+notice)
    if op=='route_decide':
        choice=v['choice']
        require(stage=='ROUTE_REVIEW' and not r.get('decision') and same(line(a,docs),target)
                and choice['estimate']==r['estimate'] and choice['scope']==digest(target) and
                type(choice['confirm']) is bool and type(choice['expires']) is int and
                a.now()<choice['expires']<=target['until'],'explicit_current_route_required')
        decision=a.sign('decision',id=fresh(),scope=target,expires=choice['expires'],
                        approved=choice['confirm'],actor='simulated_owner')
        r.update(decision=decision)
        if choice['confirm']:
            save('ROUTE_APPROVED','Only this freight payment and its dependent instruction approved.')
            session.route_authority=digest(decision)
        else:
            save('ROUTE_DECLINED','Declined. Production stands. No replacement ordered.')
        return decision
    kind=v['kind']
    require(kind in (PAY,BOOK),'freight_only')
    if op in sending:
        require(r.get('decision') and session.route_authority==digest(r['decision'])
                and a.read('buyer','decision',r['decision'])['approved'] is True,'no_current_authority')
        j.valid(r['decision']['value'],a.now())
        require(same(line(a,docs),target),'changed_terms')
    if op=='route_prepare':
        require(stage==('ROUTE_APPROVED' if kind==PAY else 'ROUTE_PAID') and kind not in r['journal'],
                'route_already_bound')
        payment=None
        if kind==BOOK:
            debit=r['journal'][PAY]
            require(f.check(a,debit['body'],debit['receipt'])=='POSTED','not_settled')
            payment=dict(request=debit['body'],receipt=debit['receipt'])
        wire=j.request(a,r['decision'],kind,docs,payment)
        signed_command(a,wire)
        require(wire['value']['operation']==target['refs'][kind],'changed_original')
        row=ops.stage(r,kind,wire,recipient=target[TARGET[kind]],
                 approval=digest(r['decision']),dependency=target['dependency'][kind],amount=target['amount'],
                 estimate=r['estimate'],revision=target['revision'],expires=r['decision']['value']['expires'],
                 currency=target['currency'],case=job['id'],intent=target['intent'])
        save('ROUTE_PREPARED','Original recorded before release.')
        return row
    original=v.get('original') is True
    require(not original or (op in ('route_lookup','route_answer') and kind in b['sends']),'no_original')
    row=(b if original else r)['journal'][kind]
    wire=row['body']
    require(digest(wire)==row['sha256'] and row['operation']==(scope if original else target)['refs'][kind],'changed_original')
    if op=='route_release':
        require(stage=='ROUTE_PREPARED' and r['queue']==[row['operation']] and kind not in r['sends']
                and row['state']=='PREPARED','route_already_bound')
        signed_command(a,wire)
        ops.release(r,kind,a.now(),actor=a,account=v.get('account'))
        save('ROUTE_UNKNOWN','Outcome pending. Check the original only.')
        return wire
    if op=='route_ack':
        require(stage=='ROUTE_UNKNOWN' and row['state']=='UNKNOWN','already_seen')
        receipt=v['receipt']
        state=f.check(a,wire,receipt)
    elif op in ('route_lookup','route_answer'):
        require(kind in (b if original else r)['sends'] and a.now()<target['deadline'],'read_scope')
        if op=='route_lookup':
            require(not any(t['state']=='WAITING' for t in r['reads']),'in_progress')
            query=a.sign('lookup',id=fresh(),kind=kind,operation=row['operation'],case=job['id'],receiver=row['recipient'],
                         body_sha256=row['sha256'],until=target['deadline'],scope=READ)
            r['reads'].append(dict(query=query,state='WAITING'))
            home_terms.commit(session.home,job,reroute=r)
            return query
        last=r['reads'][-1]
        response=a.read(TARGET[kind],'status',v['status'])
        ops.answer(last,response,kind,row)
        state=response['state']
        receipt=response['receipt']
        last.update(response=v['status'],state=state)
        if state=='NOT_FOUND':
            require(receipt is None and row['state']=='UNKNOWN','different_original')
            home_terms.commit(session.home,job,reroute=r)
            return state
        require(f.check(a,wire,receipt)==state and
                ('receipt' not in row or same(receipt,row['receipt'])),'other_answer')
        if original:
            require(state=='CLOSED_UNUSED' and same(row['receipt'],receipt),'different_closure')
            po.account_check(b,response['account'])
            require(response['account']['freight'][row['operation']]['state']==state,'missing_closure')
            home_terms.commit(session.home,job,reroute=r)
            return receipt
        if kind==PAY:
            po.account_check(b,response['account'])
            require(response['account']['freight'][row['operation']]==dict(amount=target['amount'],state=state)
                    and response['account']['posted']==receipt['value']['effect']['balance'],'bank_state')
        if 'receipt' in row:
            home_terms.commit(session.home,job,reroute=r)
            return receipt
    else:
        raise ValueError('unknown_route_command')
    require(state==('POSTED' if kind==PAY else 'BOOKED'),'missing_confirmation')
    row.update(receipt=receipt,state=state)
    save('ROUTE_PAID' if kind==PAY else 'ROUTE_ACCEPTED',
         'Delivery paid, no acceptance confirmed.' if kind==PAY else 'Carrier accepted the instruction.')
    return receipt
