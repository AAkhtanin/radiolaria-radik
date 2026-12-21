"""A single installation, fresh parent obligations and no automatic consent."""
import json
import time
import uuid
from config import pilot_genesis as g
from . import home_preference as language, home_questions as q, home_owner_work as auth
from . import preference_roles as pref, public_documents as p, route_pair_account as account
from . import pilot_state, home_routing, route_pair_result
from .public_documents import digest,require

REQUEST='Compare the two training loss rules. Ask which preference applies. No inquiry or purchase.'
emit=language.emit
design=language.design


class Desk(language.Desk):
    def bind_profile(self,d,facts):
        account.registry(self.build)
        return super().bind_profile(d,facts)

    def start(self,turn):
        require(not self.cold and self.open and not self.session_closed and
                self.home.turn(turn)['text']==REQUEST and self.ledger()==0,'pair_initial')
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            j=q.job_at(db,self.pairs[turn]['case'])
            request=self.sign('request',dict(action=q.MANDATE,case=j['id'],turn=turn,rule='?'))
            screen=self.adopt(db,j,request,'?',local_request=True)
            require(screen['state']==q.WAIT and screen['question']['meaning']['menu']=='comparison'
                    and self.ledger()==0,'pair_initial_question')
        self.log('local_question',screen=screen,attempts=self.ledger())
        return screen


    def prepare(self,turn,schedule):
        agenda=account.itinerary(schedule)
        require(not self.cold and len(self.pairs)==1,'pair_blank')
        entries=[]
        for index,(route,phrase) in enumerate(agenda):
            if index:
                self.cockpit.conversation.submit(dict(text=REQUEST,files=[],submission_id=str(uuid.uuid4()),share=None),draft=True)
                with self.home.db() as db:
                    turn,=db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()
                j=self.home.prior_job(turn,'personal')
                require(turn not in self.pairs and j['draft'],'pair_distinct_turns')
                self.pairs[turn]=dict(target=uuid.uuid4().hex,case=j['id'],message=g.digest(REQUEST.encode()))
            shown=self.start(turn)
            head=shown['head']
            key=super().reply_input(turn,head,phrase)
            with self.d.db() as db:
                j,_,seal=self.load(db,self.pairs[turn]['case'])
                question=j['pending']['present>owner']
                require(pref.specification(self.home,j,key)==pref.question(phrase,'comparison')
                        and shown['question']==question and question['text']==account.wire.PROMPT,'pair_present')
                entries.append(dict(route=route,text=phrase,key=key,turn=turn,case=j['id'],head=head,
                    question=question['id'],checkpoint=digest(seal),until=j['until']))
        self.entries=entries
        account.write(self.project,'schedule',schedule)
        account.write(self.project,'cases',entries)
        self.bind_setup()
        self.position=0
        require(self.ledger()==0,'pair_initial_spend')
        return shown

    def allow(self):
        cp=self.cockpit
        cv=cp.conversation
        s=self.status()
        account.runtime(self.project,self.build)
        require(not self.cold and not self.session_closed and s['code']=='ALLOW' and self.position==0
            and s['available']==s['maximum']==90 and s['session_limit']==9
            and not cv.owner.public() and self.ledger()==0 and self.entries==account.plan(self.project),'pair_not_available')
        end=min(s['until'],cv.account['until'],account.read(self.project,'technical')['until'],
                *(item['until'] for item in self.entries))
        require(end>time.time(),'pair_expired')
        account.write(self.project,'scope',dict(until=end,cases=digest(self.entries),connection=cv.account['connection']))
        cp.command('home_work',dict(action='enable',value=dict(minutes=s['minutes'],attempts=56,
            purpose='PERSONAL_INFORMATION',previous=None,owner=s['owner']['owner'])))
        d=cv.owner.held[0]
        require(d['until']<=end and d['limit']==56 and d['connection']==cv.account['connection'],'pair_limit')
        account.write(self.project,'owner',dict(owner=self.identity,card=self.card,decision=d,cases=digest(self.entries)))
        self.log('session_limit',until=d['until'],limit=d['limit'],external=56)

    def item(self):
        require(0<=self.position<len(self.entries),'pair_finished')
        return self.entries[self.position]

    def required_slots(self):
        return account.LIMITS[self.item()['route']]

    def language_request(self,j,spec,grant):
        route=account.bound_route(self.entries,j,spec)
        return pref.request(j,self.identity,spec,grant,schema=account.SCHEMA[route])

    def reply_input(self,turn,head,text):
        e=self.item()
        require((turn,head,text)==(e['turn'],e['head'],e['text']),'pair_other_reply')
        return e['key']

    def begin_next(self):
        account.runtime(self.project,self.build)
        e=self.item()
        with self.d.db() as db:
            j,_,seal=self.load(db,e['case'])
            self.check_local(db,j)
            q.check_scope(j,j['pending']['present>owner'],j['terms'])
            require(digest(seal)==e['checkpoint'] and j['head']==e['head'] and time.time()<e['until']
                and account.plan(self.project)==self.entries,'pair_checkpoint')
        account.interval(self.ledger(),time.time(),e['until'],self.session_closed,returning=False)
        return super().begin(e['turn'],e['text'],e['head'])

    def guard(self,child,review):
        guard=super().guard(child,review)
        parent=self.joined(child)
        before,_=self.original(parent,child)
        guard['utterance'].update(head=before['head'],question=before['pending']['present>owner']['id'])
        return guard


    def accept(self,*args):
        raise ValueError('comparison_no_automatic_consent')

    def consume(self,child,live,reviewed):
        e=self.item()
        d=account.read(self.project,'owner')
        auth.check(self.project,d,reserved=True)
        account.interval(self.ledger(),time.time(),min(e['until'],d['decision']['until']),self.session_closed,returning=True)
        cv=self.cockpit.conversation
        require(self.open and not self.cold and not self.session_closed and cv.owner.held
                and cv.owner.held[0]==d['decision'] and cv.account['connection']==d['decision']['connection']
                and d['owner']==self.identity==self.d.owner() and child['turn']==e['turn']
                and child['request']['schema']==account.SCHEMA[e['route']] and e['until']>time.time(),'pair_receipt_scope')
        _,view,_=pilot_state.snapshot(self.project,require_current=True)
        rows=[r for r in view['attempts'] if r['owner_operation_id']==child['operation']]
        require(rows and len(rows)==self.required_slots() and not view['active_attempt_id']
                and rows==view['attempts'][-len(rows):],'pair_incomplete')
        original=design.accepted(self.project,child)
        use=route_pair_result.verify(original,rows[0]['round_binding'],rows)
        if e['route']=='D':
            self.direct(child,live,reviewed,original,use)
        else:
            super().consume(child,live,reviewed)
        job=self.home.prior_job(e['turn'],'personal')
        require(job['state'] in ('CHECK_MEANING','DISAGREEMENT'),'pair_parent_state')
        with self.home.db() as db:
            saved=q.job_at(db,child['id'])
        record=saved['result']
        require(saved['state']=='ACCEPTED' and job['accepted']==digest(record) and record['submission']==use
                and record['receipt']==child['receipt_sha256'],'pair_parent_use')
        projection=route_pair_result.conditional(job,use['objective']) if job['state']=='CHECK_MEANING' else None
        self.log('conditional_only',parent=job['accepted'],position=self.position,projection=projection)
        account.write(self.project,'accepted-'+str(self.position),dict(turn=e['turn'],operation=child['operation'],
            receipt=child['receipt_sha256'],parent=job['accepted'],prefix=digest(view['attempts'])))
        self.position+=1

    def direct(self,child,live,reviewed,result,use):
        from .pilot_terminal_view import trace_material
        job=self.joined(child)
        req=child['request']
        closure=language.author.journal(self.project,child)
        require(child['state']=='CLOSING' and reviewed==pref.draft(req) and closure['closure']['state']=='EXITED'
                and not closure['active'] and len(closure['rows'])==1,'pair_direct_close')
        route=home_routing.consumed_choice(live,child['task'],reviewed,child['turn'])
        self.check_route(child,req,route,result,live.outcome,self.cockpit.conversation.owner.public())
        row,=[r for r in live.role_traces.values() if r['task_id']==child['task']]
        body,literal,_=trace_material(row,live.reader)
        require(json.loads(literal)['preference_return']==use and closure['rows'][0]['attempt']==route['reservation']
                and closure['rows'][0]['outcome']=='COMPLETED','pair_direct_delivery')
        pref.validate(req,use)
        record=dict(turn=child['turn'],work=req['work'],parent=job['id'],task=child['task'],receipt=child['receipt_sha256'],
            operation=child['operation'],review=child['review'],journal=closure,orchestrator=route,
            root=result['root']['result'],native=result['work'],submission=use)
        self.log('role_wire',role='orchestrator',task=child['task'],input=body,output=json.loads(literal))
        with self.home.db() as db:
            db.execute('BEGIN IMMEDIATE')
            design.intact(db,child)
            design.intact(db,job)
            child.update(state='ACCEPTED',result=record)
            design.save(db,child)
            consistent=route['choice']!='clarify' or use['objective'] not in ('E','J')
            job.update(state='CHECK_MEANING' if consistent else 'DISAGREEMENT',accepted=digest(record))
            design.save(db,job)
        self.log('meaning',turn=job['turn'],state=job['state'],answer=use)
