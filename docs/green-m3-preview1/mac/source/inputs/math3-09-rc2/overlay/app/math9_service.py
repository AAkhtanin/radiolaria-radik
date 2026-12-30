"""Opt-in, in-process, two-ledger teaching market for installed Home.

The display receives the buyer's checked summary. It has no interface to the
issuer's private store, extra observations, a delivery replay or a real order.
"""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import time

from . import public_documents as p
from .home_services import Home, owned_folder
from .public_documents import digest, raw, require

CONTROL = 'green.market.9.control'
STOCK = 'green.market.9.stock'
SCHEMA = 'market.single_coverage.v1'
VALID = 6 * 24 * 3600
COMMANDS = dict(enable=(), disable=(), new=('coverage',), plan=('goal', 'fee'),
                root=('approve', 'head'), send=('head', 'delivery'), status=())
REASONS = dict(
    IDLE='Open a local teaching case to start.',
    NEW='No plan yet. The buyer has no compatibility fact.',
    KNOWN='The requested answer is determined.',
    READY='Risk needs a separate processor inquiry. Only Root may allow its two teaching units.',
    SKIP='The risk comparison selected a policy without a paid inquiry.',
    OUTSIDE_PROFILE='Several options on the same bank fall outside this risk model. No inquiry issued.',
    TIE='Risk policies tie. No allocation is authorized.',
    ALLOWED='Root approved one attempt for this exact plan. It has not been sent.',
    DECLINED='Root declined the processor inquiry. No teaching units are held.',
    REVOKED='Switching off invalidated the prior approval. Recalculate before asking Root again.',
    UNKNOWN='No confirmed result. Keep the two-unit hold. A missing reply cannot justify a repeat.',
    CONFIRMED='The parent consumed the original processor receipt. Two teaching units were counted once.',
    HISTORICAL='Original receipt retained. Two units already settled. No current advice or further charge.',
    EXPIRED='The teaching scope expired. Keep the history and any existing hold.',
    PENDING_USE='A receipt is saved. Resume the local parent without another delivery.',
    INTERRUPTED='The previous plan did not finish. Recalculate before relying on it.')


def blank():
    return dict(enabled=False, case=None, status='IDLE', goal=None, fee=None, head=None,
                winners=[], question=None, fact=None, receipt=None, held=0, paid=0, reads=0,
                sends=0, free=0, work=0, attempts=0, revision=0, amount=None, until=None,
                history=[], event=None, allowed=['enable'], reason=REASONS['IDLE'])


def validate(op, data):
    require(type(op) is str and op in COMMANDS, 'teaching_operation')
    keys=set(COMMANDS[op])
    if op == 'plan' and 'caption' in data:
        keys.add('caption')
    require(keys == set(data), 'teaching_input')
    for key in ('approve', 'coverage'):
        if key in data:
            require(type(data[key]) is bool, 'teaching_boolean')
    if op == 'send':
        require(data['delivery'] in ('direct','lost','absent'), 'teaching_delivery')
    if op in ('root','send'):
        p.digest_format(data['head'])


def event_summary(entry, record):
    question = record.get('observation')
    if record['command']=='plan' and not question:
        question='skipped'
    return dict(case=record['case'], event=entry, status=record['status'],
                revision=record['rev'], fee=record['fee'], goal=record['goal'],
                question=question, winners=record.get('recommend') or [],
                receipt=record.get('receipt'), held=record['balance']['pending'],
                paid=record['balance']['confirmed'])


class Market:
    """One local teaching installation, with a separately scoped buyer and issuer."""
    def __init__(self, folder, project, build):
        self.folder=Path(folder)
        self.project=project
        self.build=build

    @contextmanager
    def _locked(self):
        root=owned_folder(self.folder)
        fd=os.open(root/'market.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def _home(self, role, create=False):
        from .home_domains import Domains
        from . import math7_store as journal
        parent=self.folder/role
        if not create:
            require((parent/'Personal Green/home.sqlite').is_file(), 'teaching_history_missing')
        home=Home(owned_folder(parent),self.build.code_root)
        home.domains=Domains(home,self.project,self.build)
        # Card identity only. Neither role opens an endpoint.
        home.domains.port=18110 if role=='buyer' else 18111
        if create:
            journal.install(home)
            with home.db() as db:
                db.execute('CREATE TABLE IF NOT EXISTS market9(seq INTEGER PRIMARY KEY, signed BLOB NOT NULL)')
        return home

    def _control(self, h, write=None):
        card=h.domains.card()
        owner=h.domains.owner()
        current=dict(enabled=False,grant=None,epoch=0,peer=None,previous=None)
        parent=None
        order={}
        retained=[]
        with h.db() as db:
            for row, in db.execute('SELECT signed FROM market9 ORDER BY seq'):
                token=json.loads(row)
                previous=current['grant']
                current=p.verify(card,CONTROL,token)
                active=current['grant']
                if active and active!=previous:
                    require(active['case'] not in order,'teaching_case_reuse')
                    order[active['case']]=len(order)
                if 'retained' in current:
                    item=current['retained']
                    require(previous and active and active!=previous and item['case']==previous['case']
                            and not item['winners'] and item['held']==0
                            and ((item['status']=='HISTORICAL' and item['paid']==2 and item['receipt'])
                                 or (item['status']=='INTERRUPTED' and not item['paid'] and not item['receipt'])),
                            'teaching_retained')
                    retained.append(item)
                require(current['previous']==parent and current['owner']==owner
                        and current['profile']==SCHEMA,'teaching_binding')
                parent=digest(token)
            if write is not None:
                # A retained observation belongs to one transition only.
                current.pop('retained',None)
                current.update(write)
                current.update(owner=owner,previous=parent,profile=SCHEMA)
                signed=p.sign(h.folder/'domain-visitor',CONTROL,current)
                db.execute('INSERT INTO market9(signed) VALUES(?)',(raw(signed),))
        # Derived indices, never signed as inputs to a later decision.
        return dict(current,order=order,observations=retained)

    def _new(self,h,coverage,control,state):
        from . import math9_market as market, math7_store as journal
        x=self._home('processor',create=control['grant'] is None)
        card=x.domains.card()
        c=journal.m5.uid()
        start=int(time.time())
        grant=dict(case=c,buyer=h.domains.card()['signer'],printer=card['signer'],
                   issued=start,until=start+VALID,cap=2,version='X.1',purpose=journal.SCOPE,
                   reuse=True,retain=True,bank=market.BASE['banks']['X'])
        require(grant['buyer']!=grant['printer'],'teaching_owner')
        # The fee and compatibility are separate. The buyer receives only
        # the public grant and, if needed, a scoped compatibility receipt.
        value=dict(grant=digest(grant),case=c,
                   terms=dict(coverage=coverage,minimum=4,share=True,fee=5,cost=1,consent=True,read=True))
        with x.db() as db:
            db.execute('INSERT INTO market9(signed) VALUES(?)',
                       (raw(p.sign(x.folder/'domain-visitor',STOCK,value)),))
        update=dict(grant=grant,peer=card)
        # Keep a checked accounting observation when no final job exists.
        # Persist it atomically with the new active case, never during a read.
        if state['status']=='HISTORICAL' or (state['status']=='INTERRUPTED'
                and state['history'] and state['history'][-1]['case']==state['case']
                and state['history'][-1]['question']=='interrupted'):
            last=state['history'][-1]
            require(last['case']==state['case'] and last['event']==state['event']
                    and last['status']==state['status'] and not state['held']
                    and last['receipt']==state['receipt'] and last['paid']==state['paid'],
                    'teaching_observation')
            update['retained']=last
        self._control(h,update)

    def _issuer(self, control, buyer):
        from . import math7_store as journal
        x=self._home('processor')
        card=x.domains.card()
        grant=control['grant']
        c=grant['case']
        require(card==control['peer'],'teaching_peer')
        with x.db() as db:
            records=[p.verify(card,STOCK,json.loads(token)) for token, in
                     db.execute('SELECT signed FROM market9 ORDER BY seq DESC')]
        matches=[r for r in records if r['grant']==digest(grant) and r['case']==c]
        require(len(matches)==1,'teaching_issuer')
        record=matches[0]
        party=journal.Issuer(x,'printer',buyer,{c:grant})
        party.stock={c:record['terms']}
        return party

    def _route(self,issuer,wire,delivery):
        from . import math7_store as journal
        paid=wire['purpose']==journal.bridge.hr.P+'request'
        if paid and delivery=='absent':
            return None
        issuer.command(dict(case=wire['value']['case'],op='receive',wire=wire))
        if paid and delivery=='lost':
            return None
        return issuer.reply

    def _state(self,h,control):
        from . import math7_store as journal
        from .math9_market import menu
        card=h.domains.card()
        grant=control['grant']
        c=grant['case'] if grant else None
        on=control['enabled']
        choices=['disable'] if on else ['enable']
        result=dict(blank(),enabled=on,case=c,allowed=choices)
        def allow(*ops):
            if on:
                choices.extend(ops)
        if not c:
            allow('new')
            return result
        require(grant['buyer']==card['signer'] and grant['printer']==control['peer']['signer'],
                'teaching_owners')
        heads={}
        local=[]
        history=[]
        with h.db() as db:
            for body, in db.execute('SELECT body FROM jobs ORDER BY rowid'):
                job=json.loads(body)
                v=p.verify(card,journal.EVENT,job['entry'])
                key=v['case']
                require(v['local']==card['signer'] and v['parent']==heads.get(key)
                        and job['id']==digest(dict(turn=v['turn'],actor=journal.SCOPE))
                        and job['turn']==v['turn'] and job['actor']==journal.SCOPE,
                        'teaching_job')
                heads[key]=digest(job)
                history.append(event_summary(heads[key],v))
                if key==c:
                    local.append(v)
            row=db.execute('SELECT body FROM continuity WHERE c=?',(c,)).fetchone()
            tickets=list(db.execute('SELECT ticket,field,charge,state,raw,evidence FROM attempts '
                                    'WHERE case_id=? ORDER BY rowid',(c,)))
        # Cases are serial. A closed case cannot receive another market command.
        # Stable order puts a closing observation after the jobs of its case.
        history.extend(control['observations'])
        history.sort(key=lambda v:control['order'][v['case']])
        result.update(history=history[-120:],until=grant['until'])
        now=time.time()
        live=grant['issued']<=now<grant['until']
        if not row:
            require(not tickets and not local,'teaching_unfinished')
            result.update(status='NEW' if live else 'EXPIRED')
            result['reason']=REASONS[result['status']]
            allow('new')
            if live:
                allow('plan')
            return result
        state=p.verify(card,journal.STATE,json.loads(row[0]))
        require(state['case']==c and state['grant']==digest(grant)
                and state['previous']==heads.get(c),'teaching_history')
        paper=p.verify(card,journal.PAPER,state['paper'])
        require(paper['case']==c and paper['grant']==digest(grant),'teaching_source')
        t=paper['terms']
        fee=t['market']['banks']['X']['fee']
        book=state['book']
        amounts=journal.release_cost(tickets)
        slot={t[1]:t for t in tickets}
        if not state['post'] and journal.COVER in slot:
            ticket,_,cost,stage,query,evidence=slot[journal.COVER]
            q=p.verify(card,journal.ASK,json.loads(query))
            require(len(tickets)==1 and not book and q['grant']==digest(grant) and q['case']==c
                    and q['ticket']==ticket and q['field']==journal.COVER and q['fee']==fee
                    and q['version']==grant['version'] and cost==0 and stage=='pending'
                    and evidence is None,'teaching_partial')
            result.update(status='INTERRUPTED',goal=t['goal'],fee=fee,revision=state['rev'],
                reason='Coverage was interrupted. Keep the record and start a new case. No resend.',
                free=1,event=digest(state))
            result['history']=result['history'][-119:]
            result['history'].append(dict(case=c,event=digest(state),status='INTERRUPTED',
                revision=state['rev'],fee=fee,goal=t['goal'],winners=[],question='interrupted',
                receipt=None,held=0,paid=0))
            allow('new')
            return result
        require(set(slot)<= {journal.COVER,'processor'}
                and bool(book)==('processor' in slot)
                and bool(state['post'])==(journal.COVER in slot),'teaching_tickets')
        event=local[-1] if local else {}
        plan=next((v for v in reversed(local) if v['command']=='plan' and v['head']==state['head']),{})
        work=[w for v in local for w in v['work']]
        result.update(head=digest([state['head'],control['epoch'],state['previous']]),goal=t['goal'],fee=fee,
                      revision=state['rev'],event=state['previous'],held=amounts['pending'],
                      paid=amounts['confirmed'],free=int(journal.COVER in slot),work=len(work),
                      attempts=sum(w['attempts'] for w in work),question=plan.get('observation','skipped'))
        status=event.get('status','INTERRUPTED')
        if state['post']:
            f=p.verify(control['peer'],journal.FACT,state['post'])
            ticket,_,cost,stage,query,evidence=slot[journal.COVER]
            require(f['case']==c and f['version']==grant['version'] and f['grant']==digest(grant)
                    and f['request']==digest(json.loads(query)) and f['ticket']==ticket
                    and raw(state['post'])==evidence and cost==0 and stage=='observed','teaching_coverage')
            if plan.get('observation'):
                result['fact']=f['facts']['serves']['Rye']
        if book:
            row=book['journal']['research']
            ticket,_,cost,stage,request,evidence=slot['processor']
            require(ticket==book['ticket'] and book['case']==c and cost==2
                    and raw(row['body'])==request and digest(row['body'])==row['sha256']
                    and book['sends']==['research'] and len(book['queries'])<=1,'teaching_attempt')
            result.update(reads=len(book['queries']),sends=1)
            if book['state']=='UNKNOWN':
                require(stage=='pending' and not evidence and not row.get('receipt'),'teaching_hold')
                status='UNKNOWN'
                if not book['queries'] and live and t['read']:
                    allow('status')
                if event.get('status')!='UNKNOWN' or event.get('balance',{}).get('pending')!=2:
                    # Process exited before the usual signed job. The committed
                    # signed operation remains the authoritative reservation.
                    result['event']=digest(state)
                    result['history']=result['history'][-119:]
                    result['history'].append(dict(case=c,event=digest(state),status='UNKNOWN',
                        revision=state['rev'],fee=fee,goal=t['goal'],winners=[],question=None,
                        receipt=None,held=2,paid=0))
            else:
                receipt=row['receipt']
                require(book['state']=='RESOLVED' and stage=='observed' and evidence==raw(receipt),
                        'teaching_receipt')
                answer=p.verify(control['peer'],journal.bridge.hr.P+'answer',receipt)
                require(answer['case']==c and answer['operation']==row['operation']
                        and answer['body_sha256']==row['sha256'],'teaching_result')
                result['receipt']=digest(receipt)
                if state.get('proposal'):
                    require(result['paid']==2 and not result['held'] and answer['until']==grant['until']
                            and book['head']==state['head'] and state['proposal']['action']['request']==answer['work'],
                            'teaching_record')
                    status='PENDING_USE'
                    if live:
                        allow('status')
                    elif now>=grant['until']:
                        # Receipt and charge are facts. No finish, read or renewal.
                        marker=digest(state)
                        item=dict(case=c,event=marker,status='HISTORICAL',goal=t['goal'],fee=fee,
                                  revision=state['rev'],question=None,winners=[],held=0,paid=2,
                                  receipt=result['receipt'])
                        allow('new')
                        result.update(status='HISTORICAL',event=marker,reason=REASONS['HISTORICAL'],
                                      fact=None,question=None,history=(history+[item])[-120:])
                        return result
        if status not in ('UNKNOWN','PENDING_USE'):
            allow('new')
            if not live:
                status='EXPIRED'
            else:
                allow('plan')
                if not plan:
                    status='INTERRUPTED'
                elif state.get('permit'):
                    permit=p.verify(card,journal.ROOT,state['permit'])
                    if permit['epoch']!=control['epoch']:
                        status='REVOKED'
                    elif permit['approved'] and status=='ALLOWED' and not book:
                        allow('send')
                elif status=='READY' and not book and state.get('proposal'):
                    allow('root')
        result['status']=status
        result['reason']=REASONS.get(status,'No further action on this revision.')
        if status=='UNKNOWN' and (result['reads'] or not live):
            result['reason']='Reconciliation unavailable. Keep the two-unit hold and the original operation.'
        if status in ('KNOWN','SKIP','CONFIRMED') and state.get('advice'):
            result['winners']=state['advice']
            names=result['winners'][0].split('+')
            if len(names)==2:
                m=menu(fee)
                result['amount']=m['mills'][names[0]]['price']+m['banks'][names[1]]['fee']+m['search']
        if status=='KNOWN':
            result['reason']={
                'requested':'The possible answers differed. The signed compatibility fact settled this plan.',
                'reused':'The earlier compatibility fact still applies. The price and decision were recomputed.',
                'skipped':'Both possible worlds support the requested answer. No compatibility question was needed.'
            }[result['question']]
        return result

    def snapshot(self):
        if not self.folder.exists():
            return blank()
        if not (self.folder/'buyer').exists() and not (self.folder/'processor').exists():
            return blank()
        with self._locked():
            h=self._home('buyer')
            return self._state(h,self._control(h))

    def command(self,op,*,expected=None,**data):
        validate(op,data)
        if not self.folder.exists():
            require(op=='enable','teaching_disabled')
        with self._locked():
            db=self.folder/'buyer/Personal Green/home.sqlite'
            fresh=op=='enable' and not db.exists()
            if fresh:
                require(not (self.folder/'processor').exists() and not (self.folder/'buyer').exists(),
                        'teaching_history_missing')
            h=self._home('buyer',create=fresh)
            control=self._control(h)
            state=self._state(h,control)
            require(expected is None or expected==digest(state),'teaching_changed')
            require(op in state['allowed'],'teaching_unavailable')
            if op in ('enable','disable'):
                self._control(h,dict(enabled=op=='enable',epoch=control['epoch']+1))
            elif op=='new':
                self._new(h,data['coverage'],control,state)
            else:
                from .math9_market import LocalBuyer, terms
                c=state['case']
                grant=control['grant']
                buyer=LocalBuyer(h,'buyer',control['peer'],{c:grant})
                buyer.epoch=control['epoch']
                def exchange(wire):
                    return self._route(self._issuer(control,buyer.card),wire,data.get('delivery','direct'))
                buyer.exchange=exchange
                if op=='plan':
                    args=dict(terms=terms(data['goal'],data['fee'],int(time.time()),grant['until'],
                                          data.get('caption','Offer')))
                elif op in ('root','send'):
                    require(data['head']==state['head'],'teaching_changed_plan')
                    args=dict(approve=data['approve']) if op=='root' else {}
                else:
                    args={}
                buyer.command(dict(case=c,op='release' if op=='send' else op,**args))
            return self._state(h,self._control(h))
