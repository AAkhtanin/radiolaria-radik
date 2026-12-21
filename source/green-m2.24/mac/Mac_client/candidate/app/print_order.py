"""Print commitment and original-only reconciliation for a reviewed training Home."""
import json
from . import funds, operation_record, freight, home_terms, home_estimate as est
from .print_journal import (p, DEBIT, ORDER, PAY, BOOK, PRINT, DELIVERY, READ, require,
                            same, digest, fresh, request, references, check_receipt, valid)


def applicable(job,actor):
    require(job['state'] in ('ANSWER_SAVED','REVIEW_LINES','APPROVING','AUTHORIZED','PREPARED','PAID','PRINT_CONFIRMED','FREIGHT_PAID')
            and job['active'] is None and not job.get('stop'),'estimate_not_current')
    entry=job['history'][-1]
    r,work=entry['result'],entry['work']
    require(job['current']==entry['receipt']==digest(r)==job['receipt_sha256']
            and r['case']==job['id'] and r['decision']=='PENDING_EXACT_APPROVAL'
            and r['valid_from']<=actor.now()<r['until'] and not r['payment_authorized'],'estimate_not_current')
    cards=actor.cards
    docs=work['documents']
    intent=est.checked(cards['buyer'],'query',work['intent'],dict(case=job['id'],request=job['request'],
                  turn=job['turn'],sequence=r['sequence'],details=job['details']))
    offer=est.checked(cards['printer'],'terms',docs[0],dict(case=job['id'],version=r['sequence'],
                 total_minor=r['print_minor'],destination=r['address'],currency=r['currency']))
    terms=est.checked(cards['carrier'],'terms',docs[1],dict(case=job['id'],destination=r['address']))
    shipping=est.checked(cards['buyer'],'shipping',work['shipping'],dict(case=job['id'],use=r['use']))
    est.checked(cards['carrier'],'quote',entry['quote'],dict(case=job['id'],request=digest(work['shipping']),
            terms=digest(docs[1]),use=r['use'],manifest=shipping['manifest'],total_minor=r['delivery_minor'],
            currency=r['currency'],timing=r['timing'],service=r['service']))
    if job['stock']:
        est.checked(cards['printer'],'stock',job['stock'],dict(case=job['id'],record=offer['record']))
    record=offer['record']
    require(digest(work['intent'])==r['intent'] and intent['request']['payment']=='prior_approval'
            and digest(entry['quote'])==r['signed_quote'] and digest(work['native'])==r['use']
            and same(work['native']['projection'],r['plan']) and same(est.c.fields(r['plan']),shipping['manifest'])
            and r['total_minor']==r['print_minor']+r['delivery_minor']<=intent['request']['budget_minor']
            and r['copies']==intent['request']['copies']<=record['available'] and r['paper_gsm']==record['paper_gsm']
            and same(r['timing'],est.interval(record['handoff'],job['details']['receiving'],terms['record'],
                                              job['details']['deadline'])),'changed_estimate')
    product=dict(copies=r['copies'],gsm=r['paper_gsm'],paper=record['paper'],layout=offer['layout_check']['layout'],
                 ready=record['ready'],handoff=record['handoff'])
    return dict(case=job['id'],intent=r['intent'],estimate=entry['receipt'],revision=r['revision'],
                refs=references(job['id'],r['intent'],entry['receipt']),production=product,
                offer=digest(docs[0]),version=offer['version'],carrier_terms=digest(docs[1]),
                quote=r['signed_quote'],use=r['use'],shipping=digest(work['shipping']),
                currency=r['currency'],address=r['address'],timing=r['timing'],deadline=job['details']['deadline'],
                until=r['until'],print_minor=r['print_minor'],delivery_minor=r['delivery_minor'],
                **{role:card['signer'] for role,card in cards.items()})


def line(scope, name):
    require(name in ('print','delivery'),'unknown_line')
    if name=='print':
        return dict(scope,amount=scope['print_minor'],permission=PRINT,beneficiary=scope['printer'],
                    dependency={ORDER:scope['refs'][DEBIT]})
    return dict(scope,amount=scope['delivery_minor'],permission=DELIVERY,beneficiary=scope['carrier'],
                dependency={PAY:scope['refs'][ORDER],BOOK:scope['refs'][PAY]})


def statement(s):
    product=s['production']
    paper=product['paper']
    return (f"Training only. {product['copies']} copies, {paper['inside_pages']} pages, "
            f"{paper['binding']}, {paper['surface']} {product['gsm']} gsm. "
            f"Print {est.amount(s['print_minor'])} to printer {s['printer'][:12]}. "
            f"Delivery {est.amount(s['delivery_minor'])} to carrier {s['carrier'][:12]} for {s['address']}. "
            f"Total {est.amount(s['print_minor']+s['delivery_minor'])}. "
            f"Pickup {est.stamp(s['timing']['pickup'])}, arrival {est.stamp(s['timing']['delivered'])}, "
            f"deadline {est.stamp(s['deadline'])}. Valid before {est.stamp(s['until'])}. "
            "Partial completion is possible. A debit does not confirm an order or a slot. "
            "Review the two lines separately. Delivery requires a production slot. The bank may hold then settle the delivery price once.")


def status(book,kind):
    row=book['journal'][kind]
    sent=kind in book['sends']
    queued=row['operation'] in book['queue']
    if sent:
        require('body' in row and digest(row['body'])==row['sha256'] and not queued
                and 'released_at' in row,'missing_handoff')
        return row['state']
    require(queued==('body' in row) and 'released_at' not in row and
            row['state'] in ('PREPARED','BLOCKED','NOT_SENT'),'ambiguous_handoff')
    return 'QUEUED' if queued else 'NEVER_RELEASED'


def account_check(book,balance):
    scope=book['scope']
    debits=balance['print_debits']
    flows=balance['freight']
    require(debits.get(scope['refs'][DEBIT])==scope['print_minor']
            and all(type(v) is int and v>0 for v in debits.values()),'prior_debit')
    funds.check(balance)
    movement=flows.get(scope['refs'][PAY])
    if movement:
        require(PAY in book['sends'] and movement['amount']==scope['delivery_minor'],'other_account_movement')


def summary(book):
    ops=book['journal']
    paid=ops[DEBIT].get('receipt')
    debit=paid['value']['effect'] if paid else None
    balance=debit['posted'] if debit else None
    holds=debit['holds'] if debit else None
    cost=book['scope']['delivery_minor']
    pay,booking=status(book,PAY),status(book,BOOK)
    proof=ops[PAY].get('receipt')
    covered=False
    if proof:
        value=proof['value']['effect']
        if pay in ('POSTED','HELD'):
            balance,holds=value['balance'],value['held']
            covered=True
    if 'account' in book:
        current=book['account']
        account_check(book,current)
        balance,holds=current['posted'],current['holds']
        movement=current['freight'].get(ops[PAY]['operation'])
        covered=bool(movement and movement['state'] in ('POSTED','HELD'))
        if pay in ('POSTED','HELD','CLOSED_UNUSED'):
            require(movement and movement['state']==pay,'different_account_outcome')
    maybe=any(k in ('UNKNOWN','QUEUED') for k in (pay,booking))
    risk=cost if pay in ('UNKNOWN','QUEUED') and not covered else 0
    if ops[DEBIT]['state']=='UNKNOWN' and ops[DEBIT]['operation'] not in book.get('account',{}).get('print_debits',{}):
        risk+=book['scope']['print_minor']
    allocation=ops[PAY].get('allocation') or ops[DEBIT].get('allocation')
    if allocation:
        view=book.get('account',allocation['reply']['value']['balance'])
        risk+=sum(amount for op,amount in allocation['pending'].items()
                  if op not in view['print_debits'] and op not in view['freight'])
    clear=all(v in ('CLOSED_UNUSED','NEVER_RELEASED') for v in (pay,booking))
    complete=all(k in book['verified'] for k in book['sends'])
    eligible=bool(book.get('requested') and complete and clear and not book['queue']
                  and ops[ORDER].get('receipt') and paid)
    return dict(posted_balance=balance,posted_debit=debit['debit'] if paid else None,
                holds=holds,unresolved_additional_minor=risk,
                available_minor=max(0,balance-holds-risk) if paid else None,
                slot=ops[ORDER]['state'],production=ops[ORDER]['state'],printing='NOT_OBSERVED',
                delivery_payment=pay,carrier_instruction=booking,late_send_possible=maybe,
                delivery='NEVER_RELEASED' if pay==booking=='NEVER_RELEASED' else
                    'RECONCILING' if maybe else 'CLOSED_UNUSED' if clear else
                    'CARRIAGE_ACCEPTED' if booking=='BOOKED' else 'PAID_WITHOUT_BOOKING' if pay=='POSTED' else pay,
                new_destination=book.get('requested'),new_delivery='QUOTE_ONLY' if eligible else
                    'BLOCKED' if book.get('requested') else None,delivery_authorized=False)


def display(book):
    s=summary(book)
    words=['Print paid '+est.amount(s['posted_debit'])+'.' if s['posted_debit'] else 'Print payment not confirmed.',
           'Production slot '+s['slot']+'. No physical printing observed.',
           'Original delivery payment '+s['delivery_payment']+'. Carrier instruction '+s['carrier_instruction']+'.']
    if s['posted_balance'] is not None:
        words.append('Last posted balance '+est.amount(s['posted_balance'])+', holds '+est.amount(s['holds'])+
                     ', additional unresolved exposure '+est.amount(s['unresolved_additional_minor'])+
                     ', safely available '+est.amount(s['available_minor'])+'.')
    if book.get('requested'):
        words.append('Requested '+book['requested']+'. '+('May seek a new quote.' if s['new_delivery']=='QUOTE_ONLY'
                     else 'Independent replacement blocked.')+' No new price, approval or dispatch.')
    return ' '.join(words)


def sealed(home,estimate):
    prior=getattr(estimate,'job',None)
    return bool(prior and home.prior_job(prior['turn'],'personal').get('checkout'))


class Recovery:
    """Attached at the existing training estimate command. A reopened instance is read-only for business."""
    def __init__(self, home, actor, estimate=None):
        self.home,self.a,self.estimate=home,actor,estimate
        self.live=estimate is not None
        self.route_authority=None

    def command(self,v):
        if v['step']!='commerce':
            require(self.live and not sealed(self.home,self.estimate),'estimate_sealed')
            return self.estimate.command(v)
        j=self.home.prior_job(v['turn'],'personal')
        require(j and j['id']==v['case'] and not j.get('stop') and j['actor']=='personal'
                and self.home.turn(j['turn'])['owner']==self.home.setting('owner'),'buyer_case')
        a=self.a
        op=v['operation']
        if op=='reconsider':
            # Only before a command exists. A prior consent never serves as a new decision.
            prior=j['checkout']
            require(self.live and j['state']=='AUTHORIZED' and v['review']==digest(prior)
                and v['estimate']==j['current'] and not prior['sends'] and not prior['queue']
                and all(item['state'] in ('NOT_SENT','BLOCKED') and 'body' not in item
                        for item in prior['journal'].values()) and same(prior['scope'],applicable(j,a)),
                'not_an_unsent_review')
            home_terms.commit(self.home,j,checkout=None,state='ANSWER_SAVED',
                earlier_reviews=j.get('earlier_reviews',[])+[prior],statement=j['history'][-1]['statement'])
            return j['current']
        if op=='review':
            require(self.live and not j.get('checkout') and j['current']==v['estimate'],'superseded_or_closed')
            scope=applicable(j,a)
            journal={k:dict(operation=scope['refs'][k],state='BLOCKED' if k in (PAY,BOOK) else 'NOT_SENT',
                        recipient=scope['printer'] if k==ORDER else scope[TARGET_ROLE[k]])
                     for k in (DEBIT,ORDER,PAY,BOOK)}
            book=dict(scope=scope,approvals={},journal=journal,requests=[],verified={},sends=[],queue=[])
            home_terms.commit(self.home,j,checkout=book,state='REVIEW_LINES',statement=statement(scope))
            return scope
        require('checkout' in j,'review_required')
        b=j['checkout']
        # CAS must compare the untouched previous body.
        b=json.loads(p.raw(b))
        scope=b['scope']
        journal=b['journal']
        require(scope['buyer']==a.cards['buyer']['signer'] and
                all(scope[r]==card['signer'] for r,card in a.cards.items()),'changed_identity')

        def save(state):
            require(len(set(b['sends']))==len(b['sends']) and
                    set(b['queue'])=={r['operation'] for r in journal.values() if r['state']=='PREPARED'},
                    'dispatch_journal')
            home_terms.commit(self.home,j,state=state,checkout=b,summary=summary(b),statement=display(b))

        if op.startswith('route_'):
            from . import route_change
            return route_change.transition(self,j,b,v)
        require('reroute' not in j,'original_history_sealed')
        if op=='approve':
            require(self.live and j['state'] in ('REVIEW_LINES','APPROVING') and same(scope,applicable(j,a)),
                    'not_decidable')
            choice=v['choice']
            p.shape(choice,'line estimate scope expires confirm')
            name=choice['line']
            require(choice['confirm'] is True and name not in b['approvals'] and choice['estimate']==scope['estimate']
                    and choice['scope']==digest(line(scope,name)) and type(choice['expires']) is int
                    and a.now()<choice['expires']<=scope['until'],'explicit_line_required')
            decision=a.sign('decision',id=fresh(),scope=line(scope,name),expires=choice['expires'],
                            approved=True,actor='simulated_owner')
            b['approvals'][name]=decision
            state='AUTHORIZED' if len(b['approvals'])==2 else 'APPROVING'
            home_terms.commit(self.home,j,state=state,checkout=b,statement=statement(scope))
            return decision
        if op=='consider':
            require(summary(b)['new_delivery']=='QUOTE_ONLY','original_delivery_unresolved')
            return dict(case=j['id'],destination=b['requested'],next='QUOTE_ONLY',execution=False)
        if op in ('prepare','release'):
            kind=v['kind']
            if not self.live:
                if kind in (PAY,BOOK) and b.get('requested'):
                    require(summary(b)['new_delivery']=='QUOTE_ONLY','original_delivery_unresolved')
                raise ValueError('status_only_after_restart')
            require(kind in (DEBIT,ORDER,PAY,BOOK) and not b.get('requested'),'operation_not_enabled')
            expected={DEBIT:'AUTHORIZED',ORDER:'PAID',PAY:'PRINT_CONFIRMED',BOOK:'FREIGHT_PAID'}[kind]
            require(j['state']==(expected if op=='prepare' else 'PREPARED'),'not_approved_or_pending')
            require(same(scope,applicable(j,a)),'changed_basis')
            for name,decision in b['approvals'].items():
                grant=a.read('buyer','decision',decision)
                require(same(grant['scope'],line(scope,name)) and grant['approved'] is True,'wrong_scope')
                if name=='delivery' or kind in (DEBIT,ORDER):
                    valid(grant,a.now())
            require(set(b['approvals'])=={'print','delivery'},'missing_line')
            row=journal[kind]
            permit=b['approvals']['print' if kind in (DEBIT,ORDER) else 'delivery']
            parent={DEBIT:None,ORDER:DEBIT,PAY:ORDER,BOOK:PAY}[kind]
            if parent:
                prior=journal[parent]
                require(prior['state']==('POSTED' if parent==PAY else 'CONFIRMED'),'prior_required')
                if parent==PAY:
                    require(freight.check(a,prior['body'],prior['receipt'])=='POSTED','prior_payment')
                else:
                    check_receipt(a,prior['body'],prior['receipt'])
            if op=='prepare':
                require(row['state'] in ('NOT_SENT','BLOCKED') and 'body' not in row,'already_sent')
                payment=dict(request=prior['body'],receipt=prior['receipt']) if kind in (ORDER,BOOK) else None
                terms=freight.basis(j,b) if kind in (PAY,BOOK) else j['history'][-1]['work']['documents'][0]
                wire=request(a,permit,kind,terms,payment)
                row.update(state='PREPARED',body=wire,sha256=digest(wire),owner=scope['buyer'],case=j['id'],
                    intent=scope['intent'],revision=scope['revision'],estimate=scope['estimate'],
                    amount=permit['value']['scope']['amount'],currency=scope['currency'],approval=digest(permit),
                    dependency=scope['refs'][parent] if parent else None,expires=permit['value']['expires'])
                b['queue'].append(row['operation'])
                save('PREPARED')
                return row
            require(row['state']=='PREPARED' and row['sha256']==digest(row['body'])
                    and b['queue']==[row['operation']] and kind not in b['sends'],'not_prepared')
            if kind in (PAY,BOOK):
                freight.signed_basis(a,row['body'])
            operation_record.release(b,kind,a.now(),actor=a,account=v.get('account'))
            save('UNRESOLVED')
            return row['body']
        if op=='ack':
            require(self.live and j['state'] in ('UNRESOLVED','FREIGHT_HELD'),'not_outstanding')
            kind=v['kind']
            row=journal[kind]
            require(row['state'] in ('UNKNOWN','HELD'),'not_outstanding')
            if kind in (PAY,BOOK):
                result=freight.check(a,row['body'],v['receipt'])
                if row['state']=='HELD':
                    require(result=='POSTED','still_held')
                    row['hold_receipt']=row['receipt']
                require(result in ('HELD','POSTED','BOOKED'),'status_required')
            else:
                check_receipt(a,row['body'],v['receipt'])
                result='CONFIRMED'
            row.update(state=result,receipt=v['receipt'])
            save({DEBIT:'PAID',ORDER:'PRINT_CONFIRMED',PAY:'FREIGHT_HELD' if result=='HELD' else
                'FREIGHT_PAID',BOOK:'ACCEPTED'}[kind])
            return v['receipt']
        if op=='address':
            require(not self.live and j['state'] in ('UNRESOLVED','PRINT_CONFIRMED','FREIGHT_PAID',
                    'FREIGHT_HELD','ACCEPTED','PREPARED') and not b.get('requested'),'address_state')
            address=p.label(v['address'],120)
            old=a.read('buyer','decision',b['approvals']['delivery'])
            require(address!=scope['address'] and a.now()>=old['expires'],'prior_scope_still_live')
            b.update(requested=address,prior_expired=old['expires'],intent=a.sign('address',
                case=j['id'],previous=scope['intent'],estimate=scope['estimate'],address=address,authority='request_only'))
            home_terms.commit(self.home,j,state='RECONCILE_ONLY',checkout=b,current=None,receipt_sha256=None,
                              summary=summary(b),statement=display(b))
            return b['intent']
        if op=='lookup':
            require(not self.live and j['state']=='RECONCILE_ONLY','status_only')
            kind=v['kind']
            require(kind in b['sends'] and kind not in b['verified'] and
                    not any(l['state']=='WAITING' for l in b['requests']),'lookup_not_due')
            row=journal[kind]
            require(a.now()<scope['deadline'] and row['sha256']==digest(row['body']),'lookup_scope')
            query=a.sign('lookup',id=fresh(),kind=kind,operation=row['operation'],case=j['id'],receiver=row['recipient'],
                         body_sha256=row['sha256'],until=scope['deadline'],scope=READ)
            b['requests'].append(dict(kind=kind,query=query,state='WAITING'))
            save('RECONCILE_ONLY')
            return query
        if op in ('unavailable','answer'):
            require(not self.live and j['state']=='RECONCILE_ONLY','no_pending_read')
            look=b['requests'][-1]
            require(look['state']=='WAITING','read_already_closed')
            kind=look['kind']
            row=journal[kind]
            if op=='unavailable':
                look['state']='UNAVAILABLE'
                save('RECONCILE_ONLY')
                return summary(b)
            signed=v['status']
            received=a.read(TARGET_ROLE[kind],'status',signed)
            require(received['query']==digest(look['query']) and received['operation']==row['operation']
                    and received['kind']==kind and received['body_sha256']==row['sha256']
                    and look['query']['value']['at']<=received['at']<look['query']['value']['until'],'other_lookup')
            receipt=received['receipt']
            state=received['state']
            if TARGET_ROLE[kind]=='bank':
                account_check(b,received['account'])
                b['account']=received['account']
            look.update(state=state,response=signed)
            if state=='NOT_FOUND':
                require(receipt is None and row['state']=='UNKNOWN','contradicts_prior')
                save('RECONCILE_ONLY')
                return summary(b)
            if kind in (PAY,BOOK):
                require(state==freight.check(a,row['body'],receipt),'unbound_result')
            else:
                check_receipt(a,row['body'],receipt)
                require(state=='CONFIRMED','not_confirmed')
            require('receipt' not in row or same(row['receipt'],receipt) or
                    (row['state']=='HELD' and state=='POSTED'),'changed_original')
            row.update(state=state,receipt=receipt)
            if state!='HELD':
                b['verified'][kind]=signed
            save('ADDRESS_PENDING' if all(k in b['verified'] for k in b['sends']) else 'RECONCILE_ONLY')
            return summary(b)
        raise ValueError('unknown_step')


TARGET_ROLE={DEBIT:'bank',ORDER:'printer',PAY:'bank',BOOK:'carrier'}
