"""One signed Home journal per personal turn. No inquiry, model or purchase adapter."""
import json
import secrets
import time
from copy import deepcopy
from config import pilot_genesis as genesis
from . import home_design, home_risk, home_session, public_documents as p
from . import bounded_policy as policy, bounded_work as native
from .public_documents import require, raw, digest, shape

PREFIX=policy.PROFILE+'.'
WAIT='WAITING_FOR_CLARIFICATION'
MANDATE='SYNTHETIC_COMPARE_ONLY'
ROUTE='personal'


def new_id():
    return secrets.token_hex(16)


def initial():
    return dict(owner=0,internal=0,edges={})


def allocate(db,case,limits,edge,owner,qid,previous):
    """One writer transaction shared with the question and checkpoint."""
    require(db.in_transaction,'reservation_outside_transaction')
    row=db.execute('SELECT counters FROM clarification_pool WHERE root=?',(case,)).fetchone()
    require(row==(raw(previous),),'counter_continuity')
    after=policy.debit(previous,limits,edge,owner)
    db.execute('INSERT INTO clarification_spend VALUES(?,?,?,?,?)',
               (case,qid,edge,raw(previous),raw(after)))
    require(db.execute('UPDATE clarification_pool SET counters=? WHERE root=? AND counters=?',
        (raw(after),case,raw(previous))).rowcount==1,'allocation_conflict')
    return after


POOL="""
CREATE TABLE IF NOT EXISTS clarification_pool(root TEXT PRIMARY KEY,counters BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS clarification_spend(root TEXT,question TEXT PRIMARY KEY,edge TEXT,before BLOB,after BLOB);
"""


def job_at(db,key):
    found=db.execute('SELECT body FROM jobs WHERE id=?',(key,)).fetchone()
    require(found,'missing_assignment')
    return json.loads(found[0])


def direct(jobs,child,parent):
    require(child['parent']==parent['id'] and parent['child']==child['id']
            and jobs[child['work']]==child and jobs[parent['work']]==parent
            and parent['case']==child['case'] and parent['revision']==child['revision'],'not_direct_parent')
    return child['work']+'>'+parent['work']


def current(job,permit,now,lease):
    require(permit and digest(permit)==job['grant'] and permit['case']==job['id']
            and permit['source']==digest(job['terms']) and permit['scope']==MANDATE
            and permit['owner']==job['principal'],'no_local_scope')
    require(permit['issued']<=now<min(job['until'],permit['until'],lease),'scope_expired')


def check_scope(job,q,document):
    require(q['case']==job['id'] and q['revision']==job['revision']
            and q['scope']==policy.semantic(job,q,document),'other_scope')


def append(db,job,kind,data):
    event=dict(index=job['size'],previous=job['head'],case=job['id'],revision=job['revision'],
               grants_digest=job['grant'],time_ns=time.time_ns(),kind=kind,data=data,
               counts=job['counts'],until=job['until'])
    require(event['time_ns']>=job['last_ns'],'clock_regressed')
    db.execute('INSERT INTO clarification_events VALUES(?,?,?)',(job['id'],job['size'],raw(event)))
    job.update(head=digest(event),size=job['size']+1,last_ns=event['time_ns'])
    return job['head']


def history(db,job):
    rows=[]
    prev=None
    counts=initial()
    spend=[]
    for body, in db.execute('SELECT body FROM clarification_events WHERE root=? ORDER BY n',(job['id'],)):
        e=json.loads(body)
        require(e['index']==len(rows) and e['previous']==prev and e['case']==job['id']
                and (not rows or e['time_ns']>=rows[-1]['time_ns']),'journal_chain')
        if e['kind']=='ASK':
            q=e['data']
            after=policy.debit(counts,job['limits'],q['edge'],q['owner'])
            require(q['before']==counts and q['after']==after,'journal_debit')
            spend.append((q['id'],q['edge'],raw(counts),raw(after)))
            counts=after
        require(e['counts']==counts,'journal_counts')
        prev=digest(e)
        rows.append(e)
    require(rows and job['size']==len(rows) and job['head']==prev and job['counts']==counts
            and db.execute('SELECT counters FROM clarification_pool WHERE root=?',(job['id'],)).fetchone()==(raw(counts),)
            and db.execute('SELECT question,edge,before,after FROM clarification_spend WHERE root=? ORDER BY rowid',
                (job['id'],)).fetchall()==spend,'journal_missing')
    return rows


class Desk:
    def __init__(self,d,facts):
        self.d=d
        self.home=d.home
        self.card=d.card()
        self.store=d.home.folder/'domain-visitor'
        self.active={}
        self.facts=deepcopy(facts)
        native.registration(d.build)
        review=genesis.build_facts(d.build)[1]
        require(digest(facts)==review['market'] and not d.procurement.managed(),'unmatched_market')
        with d.db() as db:
            require(not home_risk.load(db) and not d.planning.read(),'other_profile')
            db.executescript(POOL+"""
              CREATE TABLE IF NOT EXISTS clarification_events(root TEXT,n INTEGER,body BLOB NOT NULL,PRIMARY KEY(root,n));
              CREATE TABLE IF NOT EXISTS clarification_head(root TEXT PRIMARY KEY,seal BLOB NOT NULL);
            """)

    def sign(self,kind,value):
        return p.sign(self.store,PREFIX+kind,value)

    def terms(self,j):
        v=p.verify(self.card,PREFIX+'facts',j['terms'])
        require(v['owner']==self.d.owner() and v['case']==j['id'] and v['market']==self.facts
                and v['until']==j['until'] and v['issued']<=int(time.time()),'different_market')
        return v

    def guard(self,db,j):
        current(j,self.active.get(j['id']),int(time.time()),self.d.lease())
        require(self.terms(j)['market']==self.facts and not home_risk.load(db)
                and not self.d.research.active and not self.d.planning.session,'cross_profile')

    def checkpoint(self,db,j,original=None):
        if original:
            home_design.intact(db,original)
        if j['state']!=WAIT:
            self.active.pop(j['id'],None)
        j['contracts']=dict(version=j['head'])
        history(db,j)
        home_design.save(db,j)
        seal=self.sign('checkpoint',dict(case=j['id'],owner=self.d.owner(),head=j['head'],job=digest(j)))
        db.execute('INSERT OR REPLACE INTO clarification_head VALUES(?,?)',(j['id'],raw(seal)))

    def load(self,db,key):
        j=job_at(db,key)
        require(j.get('clarification')==policy.PROFILE and j['principal']==self.card['signer']
                and key==digest(dict(turn=j['turn'],actor=ROUTE)) and j['limits']==policy.LIMITS,'other_profile')
        seal=db.execute('SELECT seal FROM clarification_head WHERE root=?',(key,)).fetchone()
        require(seal and p.verify(self.card,PREFIX+'checkpoint',json.loads(seal[0]))==
                dict(case=key,owner=self.d.owner(),head=j['head'],job=digest(j)),'missing_checkpoint')
        self.terms(j)
        require(self.home.turn(j['turn'])['owner']==self.home.setting('owner'),'other_turn')
        events=history(db,j)
        for k,v in j['assignments'].items():
            if k!='present':
                require(job_at(db,v['id'])==v,'assignment_changed')
        return j,events,json.loads(seal[0])

    def bind(self,db,j):
        parent=j['id']
        middle,leaf=new_id(),new_id()
        jobs={}
        for name,key,up,down in [('present',parent,None,middle),('compare',middle,parent,leaf),
                                  ('evaluate',leaf,middle,None)]:
            v=dict(id=key,work=name,actor=ROUTE if not up else 'question_'+name,turn=j['turn'],
                   case=parent,revision=j['revision'],parent=up,child=down,scope=policy.PROFILE)
            if up:
                v['state']='LOCAL_ASSIGNMENT'
                db.execute('INSERT INTO jobs VALUES(?,?)',(key,raw(v)))
                require(job_at(db,key)==v,'missing_child')
            jobs[name]=v
        j.update(child=middle,assignments=jobs)
        append(db,j,'ASSIGN',jobs)
        return jobs

    def authorize(self,db,j):
        require(int(time.time())<min(j['until'],self.d.lease()),'scope_expired')
        grant=dict(scope=MANDATE,owner=j['principal'],case=j['id'],source=digest(j['terms']),
                   issued=int(time.time()),until=j['until'],at_head=j['head'],nonce=new_id())
        j['grant']=digest(grant)
        self.active[j['id']]=grant
        append(db,j,'LOCAL_SCOPE',dict(reference=j['grant'],scope=MANDATE,head=grant['at_head'],
                                     owner=grant['owner'],issued=grant['issued']))

    def ask(self,db,j,sender,target,meaning,text,source):
        self.guard(db,j)
        jobs=j['assignments']
        owner=target==j['principal']
        if owner:
            require(sender==jobs['present'] and sender['id']==j['id'] and sender['parent'] is None,'owner_boundary')
            edge='present>owner'
            recipient=target
        else:
            edge=direct(jobs,sender,target)
            recipient=target['id']
        q=dict(case=j['id'],revision=j['revision'],from_job=sender['id'],target=recipient,
               owner=owner,meaning=meaning,edge=edge,until=j['until'])
        q['scope']=policy.semantic(j,q,j['terms'])
        if edge in j['pending']:
            old=j['pending'][edge]
            require(old['scope']==q['scope'] and old['source']==source,'different_pending')
            return old
        claim=dict(scope=q['scope'],source=source,sender=sender['id'],target=recipient)
        proof=native.gate(self.d.owner(),claim,permitted=j['until']>int(time.time()),
                immediate=owner or recipient==sender['parent'],bound=sender['revision']==j['revision'])
        q.update(id=new_id(),source=source,text=text,before=j['counts'])
        append(db,j,'PROJECT',dict(claim=claim,root=proof))
        q['after']=allocate(db,j['id'],j['limits'],edge,owner,q['id'],q['before'])
        j['counts']=q['after']
        j['pending'][edge]=q
        append(db,j,'ASK',q)
        return q

    def prompt(self,db,j,prior=None):
        view=policy.question(j['preview'],prior)
        self.ask(db,j,j['assignments']['present'],j['principal'],view['meaning'],view['text'],j['request'])
        j['state']=WAIT

    def down(self,db,j,child,parent,origin,value):
        self.guard(db,j)
        edge=direct(j['assignments'],child,parent)
        q=j['pending'][edge]
        check_scope(j,q,j['terms'])
        field=q['meaning']['field']
        if field=='unit':
            require(origin==digest(j['terms']) and value==self.terms(j)['market']['profile']['unit'],'unit_basis')
        elif parent['work']=='present':
            proof=p.verify(self.card,PREFIX+'reply',j['resolved'])
            require(origin==digest(j['resolved']) and proof['choice']==value and value in policy.H
                    and proof['case']==j['id'] and proof['revision']==q['revision'],'unresolved_owner')
        else:
            last=j['return_path'][-1]
            require(last['to_job']==parent['id'] and origin==digest(last)
                    and last['field']==field and last['value']==value,'reply_chain')
        claim=dict(case=j['id'],revision=q['revision'],question=q['id'],from_job=parent['id'],
                   to_job=child['id'],field=field,value=value,evidence=origin,
                   scope=q['scope'],until=q['until'],message=new_id())
        proof=native.gate(self.d.owner(),claim,recipient=q['from_job']==child['id'],
                          responder=q['target']==parent['id'],active=q['until']>int(time.time()),
                          admissible=field=='unit' or value in q['meaning']['alternatives'])
        j['return_path'].append(claim)
        del j['pending'][edge]
        append(db,j,'RETURN',dict(claim=claim,root=proof))
        return digest(claim)

    def continuation(self,db,j,origin,value):
        jobs=j['assignments']
        if 'compare>present' in j['pending']:
            origin=self.down(db,j,jobs['compare'],jobs['present'],origin,value)
        self.down(db,j,jobs['evaluate'],jobs['compare'],origin,value)
        require(not j['pending'],'unanswered_edge')
        j['revision']+=1
        append(db,j,'CONTINUE',dict(answer=digest(j['return_path']),prior=jobs))
        self.calculate(db,j)

    def calculate(self,db,j):
        self.guard(db,j)
        jobs=self.bind(db,j)
        terms=self.terms(j)
        route=j['return_path']
        fields=dict(rule=j['initial']['rule'],unit=j['initial']['unit'])
        if route:
            leaf=route[-1]
            require(leaf['field'] in fields and fields[leaf['field']]=='?'
                    and leaf['revision']+1==j['revision'] and leaf['case']==j['id'],'answer_binding')
            fields[leaf['field']]=leaf['value']
        packet=dict(case=j['id'],owner=self.d.owner(),intent=j['turn'],revision=j['revision'],
                    until=j['until'],terms=digest(j['terms']),jobs=jobs,return_path=route,
                    market=terms['market'],previous=j['head'],**fields)
        def guard():
            self.guard(db,j)
            require(all(job_at(db,v['id'])==v for k,v in jobs.items() if k!='present'),'stale_assignment')
        trace=native.run(self.d.build,guard,packet)
        result=trace['summary']
        finding=dict(revision=j['revision'],case=j['id'],proof=digest(trace),
                     original=j['turn'],consumer=trace['rows']['present']['result']['result_id'],
                     summary=result,previous=j['head'])
        decision=native.gate(self.d.owner(),finding,advisory=result['dispatch'] is False,
                             matched=result['answer']==digest(route),
                             complete=trace['case']==j['id'] and len(trace['handoffs'])==2)
        j['request']=append(db,j,'WORK',dict(trace=trace,finding=finding,root=decision))
        if result['status']=='ASSESSED':
            require(result['rule']==fields['rule'] and result['selected']==
                    j['preview']['projections'][result['rule']]['selected'],'other_choice')
            j.update(state='ANSWER_SAVED',result=result)
            return
        require(not route,'unresolved_after_return')
        first,second=(x['claim'] for x in trace['handoffs'])
        for i,(child,parent,claim) in enumerate([('evaluate','compare',first),('compare','present',second)]):
            v=claim['projection']
            if i and v['status']=='LOCAL_FACT':
                self.continuation(db,j,digest(j['terms']),terms['market']['profile']['unit'])
                return
            require(v['status']=='NEED' and v['evidence']==packet['terms']
                    and claim['sender']==jobs[child]['id'] and claim['recipient']==jobs[parent]['id'],'return_gap')
            self.ask(db,j,jobs[child],jobs[parent],v,'Missing '+v['field'],digest(claim))
        self.prompt(db,j)

    def start(self,db,v):
        shape(v,'op turn mandate rule unit_from_parent')
        require(v['mandate']==MANDATE and v['rule'] in ['?']+policy.H
                and type(v['unit_from_parent']) is bool and not (v['unit_from_parent'] and v['rule']=='?'),
                'initial_selection')
        msg=self.home.turn(v['turn'])
        require(msg['status']=='HOME_MESSAGE' and msg['owner']==self.home.setting('owner')
                and msg['conversation']==self.home.setting('conversation') and not msg['files'],'scope')
        key=digest(dict(turn=v['turn'],actor=ROUTE))
        for table,col in [('jobs','id'),('clarification_head','root'),('clarification_pool','root'),
                          ('clarification_events','root'),('clarification_spend','root')]:
            require(not db.execute('SELECT 1 FROM '+table+' WHERE '+col+'=?',(key,)).fetchone(),'already_started')
        now=int(time.time())
        until=self.d.lease()
        require(now<until,'terms_expired')
        facts=self.sign('facts',dict(owner=self.d.owner(),case=key,issued=now,until=until,market=self.facts))
        j=dict(clarification=policy.PROFILE,id=key,actor=ROUTE,turn=v['turn'],until=until,
               limits=policy.LIMITS,principal=self.card['signer'],terms=facts,head=None,size=0,last_ns=msg['observed_ns'],
               state='PREPARING',revision=1,counts=initial(),pending={},return_path=[],assignments={},
               initial=dict(rule=v['rule'],unit='?' if v['unit_from_parent'] else self.facts['profile']['unit']))
        db.execute('INSERT INTO jobs VALUES(?,?)',(key,raw(j)))
        db.execute('INSERT INTO clarification_pool VALUES(?,?)',(key,raw(j['counts'])))
        self.authorize(db,j)
        self.guard(db,j)
        append(db,j,'INTAKE',dict(turn=msg,selection=v,terms=digest(facts),origin='local typed operator'))
        j['preview']=policy.compare(self.facts,digest(facts))
        append(db,j,'PREVIEW',dict(proof=digest(j['preview']),eligible=j['preview']['state']))
        if j['preview']['state']!='DISTINCT' and (v['rule']=='?' or j['preview']['state']!='COMMON_PRELIMINARY_ONLY'):
            j['state']=j['preview']['state']
        else:
            self.calculate(db,j)
        self.guard(db,j)
        self.checkpoint(db,j)
        return self.show(j)

    def show(self,j):
        return dict(case=j['id'],turn=j['turn'],head=j['head'],revision=j['revision'],state=j['state'],
            current=j['id'] in self.active and int(time.time())<j['until'],
            question=j['pending'].get('present>owner') if j['state']==WAIT else None,
            counts=j['counts'],remaining=j['limits']['owner']-j['counts']['owner'],
            result=j.get('result'),stop=home_session.key(self.home,j) if j['state']==WAIT else None)

    def stop(self,parent,value):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            j,_,_=self.load(db,parent['id'])
            require(j==parent and j['state']==WAIT and value==home_session.key(self.home,j),'stale_stop')
            j.update(state='OWNER_STOPPED',stop=value)
            append(db,j,'STOP',value)
            self.checkpoint(db,j,parent)
        return self.show(j)

    def answer(self,db,j,events,v):
        shape(v,'op case message revision question scope choice')
        for event in events:
            if event['kind']=='REPLY' and event['data']['value']['message']==v['message']:
                require(p.verify(self.card,PREFIX+'reply',event['data'])==v,'contradictory_replay')
                return dict(self.show(j),duplicate=digest(event['data']))
        require(type(v['message']) is str and len(v['message'])==32 and
                all(c in '0123456789abcdef' for c in v['message']),'message_identity')
        require(j['state']==WAIT,'no_open_question')
        self.guard(db,j)
        q=j['pending']['present>owner']
        check_scope(j,q,j['terms'])
        require(v['question']==q['id'] and v['scope']==q['scope'] and v['revision']==q['revision']
                and q['target']==self.card['signer'],'not_current_question')
        choice=v['choice']
        meaning=q['meaning']
        require(choice in meaning['branches'] or choice in meaning['exceptions'],'unoffered_choice')
        prior=deepcopy(j)
        if choice=='silence':
            j['state']='UNANSWERED'
            append(db,j,'UNRESOLVED',dict(reason=j['state'],question=q['id'],observation=v['message']))
            self.checkpoint(db,j,prior)
            return self.show(j)
        signed=self.sign('reply',v)
        append(db,j,'REPLY',signed)
        del j['pending']['present>owner']
        if choice in policy.H:
            require(meaning['definitions']==policy.RULES and meaning['branches'][choice]==[choice],'missing_rule')
            j['resolved']=signed
            self.continuation(db,j,digest(signed),choice)
        elif choice in policy.CONTEXT and j['counts']['owner']<j['limits']['owner']:
            self.prompt(db,j,digest(signed))
        else:
            j['state']=dict(refuse='DECLINED',unsure='UNCERTAIN',silence='UNANSWERED',
                constraint='UNSUPPORTED_REQUIREMENT').get(choice,'QUESTION_BUDGET_EXHAUSTED')
            append(db,j,'UNRESOLVED',dict(reason=j['state'],reply=digest(signed)))
        self.guard(db,j)
        self.checkpoint(db,j,prior)
        return self.show(j)

    def command(self,v):
        with self.home.commands:
            active=self.active.copy()
            try:
                return self.execute(v)
            except BaseException:
                self.active=active
                raise

    def execute(self,v):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if v['op']=='start':
                return self.start(db,v)
            j,events,seal=self.load(db,v['case'])
            if v['op']=='answer':
                return self.answer(db,j,events,v)
            if v['op']=='history':
                shape(v,'op case')
                return dict(job=j,events=events,seal=seal,screen=self.show(j))
            shape(v,'op case head mandate')
            require(j['head']==v['head'] and j['state']==WAIT and v['mandate']==MANDATE,'stale_resume')
            prior=deepcopy(j)
            if v['op']=='resume':
                require(j['id'] not in self.active,'already_active')
                self.authorize(db,j)
            elif v['op']=='revoke':
                j['state']='REVOKED'
                append(db,j,'REVOKE',dict(reference=j['grant']))
            else:
                require(v['op']=='attach','command')
                self.guard(db,j)
                q=j['pending']['present>owner']
                self.prompt(db,j,q['meaning']['refines'])
                require(prior==j,'pending_changed')
                return self.show(j)
            self.guard(db,j)
            self.checkpoint(db,j,prior)
            return self.show(j)
