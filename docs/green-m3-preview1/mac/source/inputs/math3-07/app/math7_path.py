"""Local M7 buyer. Only admitted facts enter the solver. Forecasting is advisory."""
import json
from copy import deepcopy
from fractions import Fraction
from . import math6_market as market, math7_choice as choice, m6_work, risk_work
from .math7_store import (Party, ASK, FACT, PAPER, ROOT, COVER, tick, doc, digest,
                          m5, bridge, raw, require, release_cost)


def provenance(work, kind):
    rows=work['rows']
    child,parent=rows['compare'],rows['present']
    src=child['result']['result_id']
    dst=parent['invocation']['work_instance_id']
    values={x['parameter_name']:x['value'] for x in child['result']['output']}
    refs=[x for x in parent['consumed_fields'] if x['disposition']=='USED']
    require({x['output_field'] for x in refs}=={'/'+k for k in values}
            and all(x['source_artifact_id']==src and x['downstream_artifact_id']==dst for x in refs)
            and {x['parameter_name']:x['value'] for x in parent['invocation']['inputs']
                 if x['parameter_name']!='revision'}==values,'work_chain')
    # The engine already checks registrations and native continuation validation.
    brief=market.compact(work)
    brief.pop('registration')
    return dict(brief,kind=kind,child=src,parent=dst,consumed=values,
                result=parent['result']['result_id'],effect=False)


def dependency(local):
    return digest({k:v for k,v in local.items() if k not in ('caption','at','limit','access','read')})


def current(local):
    if not local['access']:
        return 'REVOKED'
    if not 0<=local['at']<local['expires']:
        return 'EXPIRED'
    return None


class Buyer(Party):
    def step(self,x):
        s=self.s
        op=x['op']
        if op=='plan':
            require(not s['book'] or s['book']['state']=='RESOLVED','pending_work')
            self.source(x['terms'])
            return self.plan()
        require('paper' in s,'no_plan')
        self.local=doc.verify(self.card,PAPER,s['paper'])['terms']
        require(s['paper']['value']['case']==self.c,'paper')
        if x.get('update'):
            self.source(dict(self.local,**x['update']))
        self.event.update(source=digest(s['paper']),head=s['head'])
        if op=='root':
            return self.root(x['approve'])
        if op=='release':
            return self.release()
        if op=='status':
            return self.recover()
        if op=='view':
            return self.view()
        raise ValueError('command')

    def source(self,local):
        s=self.s
        old=s.get('paper')
        if old:
            prev=doc.verify(self.card,PAPER,old)['terms']
            require(local['at']>=prev['at'] and local['expires']==prev['expires'],'clock')
        value=dict(case=self.c,parent=digest(old),terms=local,grant=s['grant'])
        s['paper']=doc.sign(self.keys,PAPER,value)
        require(doc.verify(self.card,PAPER,s['paper'])==value,'source')
        self.local=local
        self.event.update(source=digest(s['paper']),replaces=digest(old),semantic=dependency(local),
                          fields=['signed.local.terms'])

    def fact(self,allow_wire):
        t=tick()
        c,s,e=self.c,self.s,self.event
        g=self.check(c)
        require(not current(self.local) and g['reuse'] and g['version']==self.local['service'],'access')
        if not s['post']:
            require(allow_wire and not self.ledger(c),'one_free')
            q=dict(case=c,grant=digest(g),ticket=m5.uid(),field=COVER,version=g['version'],
                   fee=self.local['market']['banks']['X']['fee'])
            signed=doc.sign(self.keys,ASK,q)
            with self.h.db() as db:
                db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,?,?)',
                           (q['ticket'],c,COVER,0,raw(signed),None,'pending'))
            s['post']=self.exchange(signed)
            f=doc.verify(self.peer,FACT,s['post'])
            require(f['request']==digest(signed) and f['ticket']==q['ticket'],'evidence')
            with self.h.db() as db:
                require(db.execute("UPDATE attempts SET state='observed',evidence=? WHERE ticket=? AND state='pending'",
                                   (raw(s['post']),q['ticket'])).rowcount==1,'free_commit')
                self.save(db)
            e['observation']='requested'
        else:
            e['observation']='reused'
        f=doc.verify(self.peer,FACT,s['post'])
        with self.h.db() as db:
            ticket,query,reply=db.execute("SELECT ticket,raw,evidence FROM attempts WHERE case_id=? AND field=? AND state='observed'",(c,COVER)).fetchone()
        q=doc.verify(self.card,ASK,json.loads(query))
        require(f['case']==q['case']==c and f['version']==q['version']==g['version']
                and f['grant']==q['grant']==digest(g) and f['ticket']==ticket==q['ticket']
                and reply==raw(s['post']) and f['request']==digest(json.loads(query))
                and f['until']==g['until'] and q['field']==COVER,'memory')
        bit=f['facts']['serves']['Rye']
        require(type(bit) is bool,'boolean_fact')
        e.update(post=digest(s['post']),value=bit)
        e['fields'].append('X.serves.Rye')
        e['check_ns']+=tick()-t
        return bit

    def work(self,packet,kind):
        run=m6_work.run if kind=='plan' else risk_work.run
        t=tick()
        w=run(self.h.domains.build,lambda:self.check(self.c),packet)
        brief=provenance(w,kind)
        brief['ns']=tick()-t
        self.event['work'].append(brief)
        return w['result'],w['summary']

    def select(self,goal,bit=None):
        t=tick()
        decision=choice.choose(self.local['market'],goal,bit)
        self.event['map_ns']+=tick()-t
        return decision

    def plan(self):
        s,e,l=self.s,self.event,self.local
        c=self.c
        g=self.check(c)
        require(l['market']['banks']['X']['serves']['Rye'] is None,'private')
        s.update(rev=s['rev']+1,permit=None,proposal=None,advice=None)
        s['head']=digest([c,s['rev'],s['grant'],dependency(l),s['previous']])
        s['basis']=dependency(l)
        e.update(head=s['head'],goal=l['goal'])
        blocked=current(l)
        if blocked:
            return blocked
        goal='price_all' if l['goal']=='risk' else l['goal']
        e['fields'].append('public.market')
        bit=None
        if self.active:
            e['test']=self.select(goal)
            need=e['test']['need'] or l['goal']=='risk'
        else:
            need=True
            if self.observer:
                try:
                    e['shadow']=self.observer(deepcopy(l['market']),goal)
                except RuntimeError:
                    e['shadow']='UNAVAILABLE'
        if need and not self.active and s['post'] is None:
            # Preserve M6's initial incomplete Work when no admissible evidence exists.
            model=l['market']
            partial=dict(case=c,owner=self.h.domains.owner(),intent=s['head'],until=g['until'],
                         revision=s['rev'],model=model)
            unknown,initial=self.work(partial,'plan')
            require(unknown['status']=='INCOMPLETE' and not initial['selected'],'initial')
            if l['goal']=='risk':
                e['incomplete']=market.allowed(model,l['profile'],digest(partial))['status']
        if need:
            bit=self.fact(True)
        pk=dict(case=c,owner=self.h.domains.owner(),intent=s['head'],until=g['until'],
                revision=s['rev'],model=market.replace(l['market'],bit))
        game,summary=self.work(pk,'plan')
        decision=self.select(goal,bit) if need else e['test']
        e.update(decision=decision)
        require(decision['status']=='KNOWN' and summary['reason']==digest(game),'compare')
        if bit is not None:
            strong=market.gt.transfer(pk['model'])
            require(strong['baseline']==game,'same_menu')
            e['strong']=digest(strong['shared'])
            winners=strong['shared']['comparison']['tied_leaders'] if goal=='g4' else summary['selected']
            require(set(decision['winners'])<=set(winners) and
                    (goal=='price_one' or sorted(winners)==decision['winners']),'goal_scope')
        if l['goal']!='risk':
            s['advice']=e['recommend']=decision['winners']
            return 'KNOWN'
        e['fields'].append('buyer.risk_profile')
        pred,packet=market.assess(pk,l['profile'])
        require(pred['status'] in ('TIE','DECIDED'),'profile')
        rank=pred['assessments'][l['profile']['objective']]
        winners=sorted(k for group in rank['top'] for k in rank['best'][group])
        e.update(policies=winners,rank=digest(rank['rank']),objective=pred['objective'])
        if pred['status']!='DECIDED' or len(winners)!=1:
            return 'TIE'
        bridge.bind(self,packet,s['head'],s['post'])
        out,action=self.work(packet,'advice')
        require(pred==out and action['policy']==winners[0],'selection')
        if action['question']=='skip':
            s['advice']=e['recommend']=action['recommend']
            return 'SKIP'
        require(action['question']=='processor' and action['fee']==2,'market')
        field=pred['objective']
        cost=lambda key:Fraction(*pred['rows'][key][field])
        delta=min(map(cost,pred['before']))-cost(action['policy'])
        require(delta>0,'benefit')
        e['net']=[delta.numerator,delta.denominator]
        if s['book']:
            return 'SPENT'
        s['proposal']=dict(packet=packet,action=action,forecast=digest(out),origin=digest(s['paper']),
                           parent=e['work'][-1]['result'],post=e['post'])
        e['proposal']=digest(s['proposal'])
        return 'READY'

    def valid_proposal(self):
        s=self.s
        if current(self.local):
            return current(self.local)
        if dependency(self.local)!=s['basis']:
            return 'SUPERSEDED'
        if not s['proposal']:
            return 'NO_PROPOSAL'
        if self.local['limit']<2:
            return 'LIMIT'
        return None

    def root(self,approve):
        s=self.s
        blocked=self.valid_proposal()
        if s['book'] or blocked:
            return 'ALREADY_ISSUED' if s['book'] else blocked
        require(type(approve) is bool,'decision_type')
        permit=dict(case=self.c,signer=self.me,grant=s['grant'],proposal=digest(s['proposal']),
                    head=s['head'],fee=2,field='processor',approved=approve,once=m5.uid())
        s['permit']=doc.sign(self.keys,ROOT,permit)
        self.event.update(permit=digest(s['permit']),approved=approve,proposal=permit['proposal'])
        return 'ALLOWED' if approve else 'DECLINED'

    def release(self):
        s,e=self.s,self.event
        if s['book']:
            return 'ALREADY_ISSUED'
        if not s.get('permit'):
            return 'NO_GRANT'
        permit=doc.verify(self.card,ROOT,s['permit'])
        e['permit']=digest(s['permit'])
        if not permit['approved']:
            return 'DENIED'
        blocked=self.valid_proposal()
        if blocked:
            s.update(permit=None,proposal=None,advice=None)
            return blocked
        self.fact(False)
        r=s['proposal']
        require(permit['head']==s['head'] and permit['case']==self.c and permit['signer']==self.me
                and permit['grant']==s['grant'] and permit['fee']==2 and permit['field']=='processor'
                and permit['proposal']==digest(r) and r['post']==e['post'],'authority_binding')
        ticket=m5.uid()
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            require(not self.valid_proposal() and self.valid(self.c)['cap']>=2 and
                    db.execute('SELECT count(*) FROM attempts WHERE case_id=? AND field=?',
                    (self.c,'processor')).fetchone()[0]==0,'single_issue')
            book=s['book']=bridge.issue(self,r['packet'],r['action'],s['head'],ticket,e['permit'],s['post'])
            wire=book['journal']['research']['body']
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                       (ticket,self.c,'processor',2,raw(wire),None,'pending'))
            s['permit']=None
            self.save(db)
        e.update(request=digest(wire),operation=wire['value']['operation'],ticket=ticket,
                 selected=wire['value']['item']['work'],proposal=digest(r),proof=r['parent'])
        reply=self.exchange(wire)
        return self.consume(reply) if reply else 'UNKNOWN'

    def recover(self):
        s,e=self.s,self.event
        book=s['book']
        if not book or book['state']!='UNKNOWN':
            return self.view()
        if not self.local['read']:
            return 'READ_DENIED'
        if book['queries']:
            return 'EXHAUSTED'
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            query=bridge.query(self,book,self.local['read'])
            self.save(db)
        q=query['value']
        e.update(query=digest(query),operation=q['operation'],request=q['wire'],ticket=book['ticket'])
        reply=self.exchange(query)
        return self.consume(reply) if reply else 'UNKNOWN'

    def consume(self,reply):
        s,e=self.s,self.event
        book=deepcopy(s['book'])
        # A receipt may still document the original operation after a local change.
        original=bridge.accept(self,book,reply,book['head'],self.valid(self.c)['retain'])
        row=book['journal']['research']
        r=s['proposal']
        val=original['value']
        require(r['action']['request']==val['work'] and r['post']==digest(s['post']) and
                row['body']['value']['permit']['value']['parent']==digest(r['action']),'work_return')
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            change=db.execute("UPDATE attempts SET evidence=?,state='observed' WHERE case_id=? AND ticket=? AND field='processor' AND raw=? AND state='pending' AND evidence IS NULL",
                              (raw(original),self.c,book['ticket'],raw(row['body'])))
            require(change.rowcount==1,'single_acceptance')
            if self.interrupted():
                db.rollback()
                return 'UNKNOWN'
            s['book']=book
            self.save(db)
        e.update(receipt=digest(original),issuer_work=val['work'],ticket=book['ticket'],
                 operation=row['operation'],reply=digest(reply),proof=r['parent'])
        return self.finish()

    def finish(self):
        s,e=self.s,self.event
        book=s['book']
        r=s['proposal']
        # No current advice if the assessment lost applicability, even if winners would match.
        reason=current(self.local)
        if reason or dependency(self.local)!=s['basis']:
            s.update(advice=None,proposal=None)
            e['removed']=reason or 'SUPERSEDED'
            return 'HISTORICAL'
        self.fact(False)
        row=book['journal']['research']
        v=bridge.hr.current_answer(s['head'],row['body'],row['receipt'],self.peer,bridge.hr.now())
        require(r['action']['request']==v['work'] and book['head']==s['head'],'current_bid')
        packet=deepcopy(r['packet'])
        packet.update(answer=dict(value=dict(signal=v['signal'],work=v['work']),receipt=digest(row['receipt'])),
                      paid=2,policy=r['action']['policy'],revision=packet['revision']+1,previous=r['parent'])
        forecast,after=self.work(packet,'consumption')
        require(digest(forecast)==r['forecast'] and after['policy']==r['action']['policy'] and
                after['signal']==v['signal'] and after['paid']==2,'parent_policy')
        e['fields'].append('X.processor')
        s['advice']=e['recommend']=after['recommend']
        s['proposal']=None
        return 'CONFIRMED'

    def view(self):
        s,e=self.s,self.event
        if s['book'] and s['book']['state']=='UNKNOWN':
            return 'UNKNOWN'
        if s.get('proposal') and s['book'] and s['book']['state']=='RESOLVED':
            return self.finish()
        if s.get('advice') and (current(self.local) or dependency(self.local)!=s['basis']):
            e['removed']=current(self.local) or 'SUPERSEDED'
            s['advice']=None
            return 'WITHDRAWN'
        if s.get('advice'):
            e['recommend']=s['advice']
            return 'CACHED'
        return 'SUSPENDED'
