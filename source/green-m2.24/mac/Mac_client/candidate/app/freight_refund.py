"""One local training action for a paid original that the carrier has finally refused."""
import json
from . import freight as f, print_journal as j, print_order as po, print_action
from . import operation_record as records, home_terms, home_estimate as est
from .print_journal import PAY, BOOK, DEBIT, ORDER, digest, raw, same, require, fresh

CREDIT = 'freight_credit'
RULE = 'training.freight.final_refusal.full_credit.v1'
REASON = 'carrier_declines_production_handoff'
READ = 'read original freight credit and account only'


def entitlement(a, booking):
    return _basis(booking, f.signed_basis(a, booking))


def _basis(booking, verified):
    command, grant, s = verified
    require(command['kind'] == BOOK and 'predecessor' not in s, 'original_paid_instruction_only')
    pay = command['payment']
    return dict(rule=RULE, reason=REASON, case=s['case'], payer=s['buyer'], payee=s['carrier'],
                bank=s['bank'], amount=s['amount'], currency=s['currency'], estimate=s['estimate'],
                address=s['address'], instruction=command['operation'], wire=digest(booking),
                debit=s['refs'][PAY], debit_body=digest(pay['request']), paid=digest(pay['receipt']),
                permission=digest(command['decision']), production=digest(command['terms']['production']))


def refused(a, booking, receipt):
    return _fence(a, booking, receipt, entitlement(a, booking))


def _recorded(a, booking, receipt):
    basis = _basis(booking, f.recorded_basis(a, booking))
    return _fence(a, booking, receipt, basis)


def _fence(a, booking, receipt, basis):
    require(f.check(a, booking, receipt) == 'CLOSED_UNUSED', 'not_final_non_carriage')
    r = receipt['value']
    permit = a.read('carrier', 'local_decision', r['permit'])
    require(same(permit.get('final_refusal'), basis) and permit['actor']=='simulated_receiver_owner'
            and permit['at'] >= booking['value']['at'] and r['phase']=='close'
            and permit['until'] <= booking['value']['decision']['value']['scope']['until'],
            'explicit_carrier_release_required')
    return dict(basis, refusal=digest(receipt), operation=digest([RULE,basis['bank'],basis['debit']]))


def validate(a, wire):
    v = a.read('buyer','refund_request',wire)
    grant = a.read('buyer','refund_authority',v['decision'])
    return _request(v, grant, refused(a,v['booking'],v['refusal']))


def _request(v,grant,s):
    require(same(s,grant['scope']) and grant['actor']=='simulated_owner' and grant['confirm'] is True
            and v['operation']==s['operation'] and v['kind']==CREDIT and v['receiver']==s['bank']
            and v['refusal']['value']['at'] <= grant['at'] <= v['at'] < grant['until']
            <= v['refusal']['value']['permit']['value']['until'], 'refund_scope')
    return s,grant


def check_credit(a, wire, receipt):
    v = a.read('buyer','refund_request',wire)
    grant = a.read('buyer','refund_authority',v['decision'])
    s,g = _request(v, grant, _recorded(a,v['booking'],v['refusal']))
    r = a.read('bank','refund_receipt',receipt)
    effect = r['effect']
    require(effect['operation']==s['operation'], 'other_credit_operation')
    require(same(effect['basis'],s) and r['wire']==digest(wire) and r['decision']==digest(wire['value']['decision'])
            and wire['value']['at'] <= r['at'] < g['until'] and effect['state']=='CREDITED'
            and effect['after']==effect['before']+s['amount'] and effect['amount']==s['amount'],
            'wrong_original_credit')
    permit = a.read('bank','credit_permit',r['permit'])
    require(permit['confirm'] is True and permit['rule']==RULE and permit['wire']==digest(wire)
            and permit['at']<=r['at']<permit['until'] and permit['actor']=='simulated_bank_owner',
            'wrong_bank_authority')
    return effect


class Receiver(f.Receiver):
    def __init__(self, home, actor):
        super().__init__(home, actor)
        if self.role=='bank':
            with self.db() as db:
                db.execute("""CREATE TABLE IF NOT EXISTS freight_credits(
                    operation TEXT PRIMARY KEY, debit TEXT UNIQUE NOT NULL REFERENCES freight_objectives(operation),
                    amount INTEGER NOT NULL CHECK(amount>0), body BLOB NOT NULL,
                    receipt BLOB, proof BLOB)""")

    def decline(self, wire, choice):
        require(self.role=='carrier' and choice==dict(refuse=True,release_full_price=True,
                operation=wire['value']['operation'],body=digest(wire),reason=REASON),'carrier_choice')
        s = entitlement(self.actor,wire)
        with self.db() as db:
            cfg,_=self.state(db)
            until=cfg['policy']['value']['until']
        # The existing close transaction fences every future booking on this instruction.
        decision=self.actor.sign('local_decision',kind='close',confirm=True,wire=digest(wire),
            actor='simulated_receiver_owner',until=until,final_refusal=s)
        result=self.apply(wire,local=decision)
        refused(self.actor,wire,result)
        return result

    def freight_snapshot(self,db):
        out=super().freight_snapshot(db)
        if self.role=='bank':
            items=[]
            for op,pay,amount,body,r,n in db.execute('SELECT * FROM freight_credits'):
                receipt,proof=json.loads(r),json.loads(n)
                require(digest(proof)==receipt['value']['native'] and digest(json.loads(body))==receipt['value']['wire']
                        and receipt['value']['effect']['operation']==op
                        and receipt['value']['effect']['basis']['debit']==pay
                        and receipt['value']['effect']['amount']==amount,'credit_witness')
                items.append(dict(operation=op,debit=pay,amount=amount,receipt=receipt,proof=proof))
            out.update(credits=items,gross_debits=out['debited'],credited=sum(i['amount'] for i in items))
            # Inherited reconciliation uses the net charge. The immutable POSTED row stays intact.
            out['debited']-=out['credited']
        return out

    def account(self,db):
        view=super().account(db)
        view['credits']={k:dict(debit=d,amount=m) for k,d,m in db.execute(
            'SELECT operation,debit,amount FROM freight_credits')}
        return view

    def credit(self,wire,choice):
        a=self.actor
        require(self.role=='bank' and not self.trial,'training_bank')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            cfg,posted=self.state(db)
            s,g=validate(a,wire)
            op=s['operation']
            existing=db.execute('SELECT body,receipt FROM freight_credits WHERE debit=?',(s['debit'],)).fetchone()
            if existing:
                return records.replay(existing,wire)
            pay=wire['value']['booking']['value']['payment']
            row=db.execute("""SELECT wire,receipt FROM freight_events JOIN freight_objectives USING(operation)
                WHERE operation=? AND buyer=? AND subject=? AND phase='debit' AND state='POSTED' AND amount=?""",
                (s['debit'],s['payer'],s['case'],s['amount'])).fetchone()
            require(row==(raw(pay['request']),raw(pay['receipt'])),'not_own_original_debit')
            policy=cfg['policy']
            owner=a.read('bank','receiver_policy',policy)
            require(owner['owner']=='bank' and owner['buyer']==s['payer'] and owner['real_actions']==0
                    and owner['action_pin']==a.action_pin and not owner['trial'],'wrong_account')
            require(same(choice,dict(confirm=True,wire=digest(wire),amount=s['amount'],payer=s['payer'],
                         debit=s['debit'],rule=RULE)),'bank_confirmation')
            cap=min(owner['until'],g['until'])
            permit=a.sign('credit_permit',actor='simulated_bank_owner',account=owner['account'],
                         until=cap,**choice)
            require(self.account(db)['holds']==0,'other_liability')
            def authorize():
                require(db.in_transaction and permit['value']['at']<=a.now()<cap
                        and self.state(db)[0]==cfg and same(s,validate(a,wire)[0]),'credit_not_current')
                return cap
            effect=dict(operation=op,state='CREDITED',basis=s,before=posted,amount=s['amount'],
                        after=posted+s['amount'])
            proof=print_action.dispatch('bank',db,wire,policy,effect,posted,authorize,a.action_pin,('credit',permit))
            receipt=a.sign('refund_receipt',id=fresh(),effect=effect,wire=digest(wire),permit=permit,
                decision=digest(wire['value']['decision']),native=digest(proof))
            check_credit(a,wire,receipt)
            require(db.execute('UPDATE freight_credits SET receipt=?,proof=? WHERE operation=? AND receipt IS NULL',
                    (raw(receipt),raw(proof),op)).rowcount==1,'credit_commit')
            require(self.account(db)['posted']==effect['after'],'credit_readback')
            authorize()
        return receipt

    def original_credit(self,q):
        a=self.actor
        v=a.read('buyer','refund_lookup',q)
        require(self.role=='bank' and v['receiver']==a.cards['bank']['signer'] and v['kind']==CREDIT
                and v['scope']==READ and v['at']<=a.now()<v['until'],'status_only')
        with self.db() as db:
            db.execute('BEGIN')
            row=db.execute('SELECT body,receipt FROM freight_credits WHERE operation=?',(v['operation'],)).fetchone()
            require(row,'no_original_evidence')
            wire,receipt=map(json.loads,row)
            s=check_credit(a,wire,receipt)['basis']
            require(v['case']==s['case'] and v['body_sha256']==digest(wire)
                    and v['issuer']==s['payer'] and s['operation']==v['operation'],'not_original')
            return a.sign('refund_status',kind=CREDIT,query=digest(q),operation=v['operation'],
                          body_sha256=digest(wire),receipt=receipt,account=self.account(db))


def clearance(a,b):
    original=b['journal']
    booking=original[BOOK]
    evidence=refused(a,booking['body'],booking['receipt'])
    return _match(b, evidence)


def _recorded_clearance(a,b):
    booking=b['journal'][BOOK]
    return _match(b,_recorded(a,booking['body'],booking['receipt']))


def _match(b,evidence):
    original=b['journal']
    booking=original[BOOK]
    paid=original[PAY]
    require(same(booking['body']['value']['payment'],dict(request=paid['body'],receipt=paid['receipt']))
            and b['scope']['refs'][PAY]==evidence['debit'] and paid['state']=='POSTED'
            and same(original[ORDER]['receipt'],booking['body']['value']['terms']['production'])
            and same(original[DEBIT]['receipt'],original[ORDER]['body']['value']['payment']['receipt'])
            and not b['queue'] and booking['state']=='REFUSED_FINAL','unrelated_payment')
    return evidence


def settled(a,b,m):
    s=_recorded_clearance(a,b)
    row=m['journal'][CREDIT]
    require(row['state']=='CREDITED' and not m['queue'] and m['sends']==[CREDIT],'refund_unresolved')
    response=a.read('bank','refund_status',m['answer'])
    q=a.read('buyer','refund_lookup',m['query'])
    records.answer(dict(query=m['query'],state='WAITING'),response,CREDIT,row)
    effect=check_credit(a,row['body'],response['receipt'])
    require(q['at']<=response['at']<q['until'] and same(s,effect['basis']) and same(response['receipt'],row['receipt'])
            and q['scope']==READ and q['receiver']==s['bank'] and q['case']==s['case']
            and q['operation']==s['operation'] and q['body_sha256']==digest(row['body']) and q['kind']==CREDIT,
            'unrelated_settlement')
    account=response['account']
    cost=b['journal'][PAY]['receipt']['value']['effect']
    require(account['credits']=={s['operation']:dict(debit=s['debit'],amount=s['amount'])}
            and account['freight']=={s['debit']:dict(state='POSTED',amount=s['amount'])}
            and account['print_debits']=={b['scope']['refs'][DEBIT]:b['scope']['print_minor']}
            and effect['before']==cost['balance'] and account['holds']==0
            and account['available']==account['posted']==effect['after']==account['opening']-b['scope']['print_minor'],
            'refund_conservation')
    return account['available']


def quote_only(a,b,m):
    available=settled(a,b,m)
    scope=b['scope']
    intent=a.read('buyer','address',m['intent'])
    require(intent['case']==scope['case'] and intent['previous']==scope['intent']
            and intent['estimate']==scope['estimate'] and intent['address']!=scope['address']
            and intent['authority']=='request_only','address_mismatch')
    now=a.now()
    require(now<scope['until'],'original_terms_expired')
    require(now<min(scope['production']['handoff'][1],scope['deadline']),'handoff_expired')
    return dict(address=intent['address'],eligible='INQUIRY_ONLY',available_minor=available,
                execution=False,quote=None,needs='new carrier terms, capacity, timing and price')


class Recovery(po.Recovery):
    """Preserve original R7 checkout. A remedy has no route or purchase authority."""
    def command(self,v):
        if v['step']!='commerce':
            return super().command(v)
        job=self.home.prior_job(v['turn'],'personal')
        op=v['operation']
        if not op.startswith('refund_') and not job.get('remedy'):
            return super().command(v)
        require(job['actor']=='personal' and self.home.turn(job['turn'])['owner']==self.home.setting('owner')
                and job['id']==v['case'] and not job.get('stop') and not job.get('reroute'),'buyer_case')
        a=self.a
        b=json.loads(raw(job['checkout']))
        ledger=b['journal']
        scope=b['scope']
        require(all(scope[k]==c['signer'] for k,c in a.cards.items()),'changed_identity')
        m=json.loads(raw(job.get('remedy',{})))

        from config import pilot_genesis
        from . import h11_finance
        scoped = pilot_genesis.build_facts(self.home.domains.build)[1].get('h11_resolution')

        def save(state):
            row=m['journal'].get(CREDIT,{})
            phase=row.get('state','NOT_REQUESTED')
            effect=ledger[PAY]['receipt']['value']['effect']
            clear=phase=='CREDITED'
            safe=settled(a,b,m) if clear else effect['available']
            eligible=clear and a.now()<min(scope['until'],scope['production']['handoff'][1],scope['deadline'])
            view=dict(original_debit=effect['amount'],non_carriage='FINAL_REFUSAL',refund=phase,
                      confirmed_credit=effect['amount'] if clear else 0,available_minor=safe,
                      posted_known=safe+effect['held'],holds=effect['held'],destination=m['intent']['value']['address'],
                      next='INQUIRY_ONLY' if eligible else 'TERMS_EXPIRED' if clear else 'BLOCKED',
                      booking=False,dispatch=False,authority=False)
            text=('Training only. Original freight A debit '+est.amount(effect['amount'])+
                  '. Carrier refused. No booking. Refund '+phase+'. Safely available '+est.amount(safe)+
                  '. Address request '+view['destination']+'. '+view['next']+'. No purchase permission.')
            home_terms.commit(self.home,job,checkout=b,remedy=m,state=state,current=None,receipt_sha256=None,
                              summary=view,statement=text)
            return view

        if op=='refund_notice':
            row=ledger[BOOK]
            require(self.live and not m and job['state']=='UNRESOLVED' and row['state']=='UNKNOWN'
                    and b['sends']==[DEBIT,ORDER,PAY,BOOK],'not_waiting_for_carrier')
            row.update(state='REFUSED_FINAL',receipt=v['receipt'])
            s=clearance(a,b)
            address=j.p.label(v['address'],120)
            require(address!=scope['address'],'unchanged_address')
            m=dict(intent=a.sign('address',case=scope['case'],previous=scope['intent'],
                    estimate=scope['estimate'],address=address,authority='request_only'),
                   basis=s,journal={},queue=[],sends=[])
            if scoped:
                m['cold']=h11_finance.assess(self.home,a,row['body'],row['receipt'],s)
            return save('PAID_REFUSED')
        verify = _recorded_clearance if op in ('refund_lookup','refund_answer') else clearance
        require(m and same(m['basis'],verify(a,b)),'missing_final_refusal')
        s=m['basis']
        if op=='refund_prepare':
            require(self.live and job['state']=='PAID_REFUSED' and v['confirm'] is True
                    and v['basis']==digest(s),'no_refund_authority')
            if scoped:
                row=ledger[BOOK]
                claim=v['claim']
                previous=m['cold']['receipt'] if same(claim,s) else None
                work=h11_finance.assess(self.home,a,row['body'],row['receipt'],claim,previous)
                self.home.estimate_desk.log('assessment',assessment=work)
                require(work['receipt']['value']['selection']=='PREPARE_ONLY' and previous and
                        same(claim,clearance(a,b)), 'disputed_basis')
            cap=ledger[BOOK]['receipt']['value']['permit']['value']['until']
            require(a.now()<cap,'expired_remedy')
            if scoped and pilot_genesis.build_facts(self.home.domains.build)[1].get('h11_ordinal'):
                from . import refund_choice
                refund_choice.consume(self,job,'PREPARE')
            if scoped:
                m['warm']=work
            grant=a.sign('refund_authority',scope=s,actor='simulated_owner',confirm=True,until=cap)
            wire=a.sign('refund_request',operation=s['operation'],kind=CREDIT,receiver=s['bank'],
                        decision=grant,booking=ledger[BOOK]['body'],refusal=ledger[BOOK]['receipt'])
            validate(a,wire)
            records.stage(m,CREDIT,wire)
            save('CREDIT_READY')
            return wire
        if op=='refund_send':
            require(self.live and job['state']=='CREDIT_READY','no_refund_authority')
            wire=records.release(m,CREDIT,a.now())
            require(a.now()<validate(a,wire)[1]['until'],'expired_remedy')
            save('CREDIT_UNKNOWN')
            return wire
        if op=='refund_consider':
            return quote_only(a,b,m)
        if op=='refund_lookup':
            row=m['journal'][CREDIT]
            require(not self.live and job['state']=='CREDIT_UNKNOWN' and row['state']=='UNKNOWN'
                    and v['confirm'] is True and v['operation_id']==row['operation']
                    and a.now()<scope['deadline'],'read_original_only')
            if scoped and pilot_genesis.build_facts(self.home.domains.build)[1].get('h11_ordinal'):
                from . import refund_choice
                refund_choice.consume(self,job,'CHECK_ORIGINAL')
            q=a.sign('refund_lookup',id=fresh(),kind=CREDIT,operation=row['operation'],case=scope['case'],
                     receiver=s['bank'],body_sha256=row['sha256'],until=scope['deadline'],scope=READ)
            m.update(query=q)
            save('STATUS_PENDING')
            return q
        if op=='refund_answer':
            require(not self.live and job['state']=='STATUS_PENDING' and 'answer' not in m,'not_waiting')
            doc=v['response']
            row=m['journal'][CREDIT]
            response=a.read('bank','refund_status',doc)
            records.answer(dict(query=m['query'],state='WAITING'),response,CREDIT,row)
            require(a.now()<m['query']['value']['until'],'read_expired')
            check_credit(a,row['body'],response['receipt'])
            row.update(state='CREDITED',receipt=response['receipt'])
            m.update(answer=doc)
            return save('SETTLED_NO_PURCHASE')
        require(False,'remedy_no_dispatch')
