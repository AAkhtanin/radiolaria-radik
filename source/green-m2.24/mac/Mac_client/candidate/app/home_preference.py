"""One Home case. A reviewed language round can resolve only its current open input."""
from .home_questions import Journal, job_at, WAIT, check_scope
import base64
import json
import os
import time
import uuid
from config import pilot_genesis as g
from . import home_design as design, home_routing, home_session as session, home_owner_work as authority
from . import preference_roles as roles, home_supplier_authoring as author
from . import home_terms, public_documents as p
from .public_documents import digest, require, raw


def emit(root,kind,**body):
    row=dict(kind=kind,pid=os.getpid(),ns=time.time_ns(),**body)
    with (root/'trace.jsonl').open('ab') as stream:
        stream.write(raw(row)+b'\n')
        stream.flush()
        os.fsync(stream.fileno())


class Desk(Journal):
    def __init__(self,cp,root,cold):
        self.cockpit=cp
        self.build,self.project,self.home=cp.approved_build,cp.project,cp.home
        self.store=self.home.folder/'domain-visitor'
        self.root=root
        self.open=not cold
        self.cold=cold
        self.session_closed=cold
        self.session=uuid.uuid4().hex
        self.pairs={}
        self.active={}
        self.home.clarification=self
        require(cold or not self.home.snapshot()['turns'] and not self.project.exists(),'not_blank')

    def draft(self,text):
        require(self.open and not self.pairs and not self.home.snapshot()['turns'],'draft_exists')
        roles.question(text)
        self.cockpit.conversation.submit(dict(text=text,files=[],submission_id=str(uuid.uuid4()),share=None),draft=True)
        j,=self.home.snapshot()['jobs']
        turn=self.home.turn(j['turn'])
        require(j['draft'] and j['state']=='WAITING_FOR_PERMISSION' and j['actor']=='personal'
                and turn['owner']==self.home.setting('owner') and not turn['previous_personal']
                and turn['text']==text and self.ledger()==0,'fresh_draft')
        self.pairs[j['turn']]=dict(target=uuid.uuid4().hex,case=j['id'],message=g.digest(text.encode()))
        self.log('draft',turn=turn,id=j['turn'],binding=self.pairs[j['turn']])
        return j['turn']

    def log(self,event_name,**kw):
        emit(self.root,event_name,session=self.session,**kw)

    def ledger(self):
        return len(json.loads(g.read(self.project,g.LEDGER))['attempts']) if (self.project/g.GENESIS).exists() else 0

    def status(self):
        return session.status(self.cockpit.conversation)

    def bind_setup(self):
        from . import preference_advice as policy
        require(not self.session_closed and self.ledger()==0,'inactive')
        scope=policy.installation(self.build,self.project,self.home.setting('owner'),self.pairs,self.cockpit.until)
        g.exclusive(self.project,policy.INSTANCE,g.canonical(scope))
        self.log('first_setup',scope=scope)

    def allow(self):
        cp=self.cockpit
        state=self.status()
        require(state['code']=='ALLOW' and not self.session_closed and not cp.conversation.owner.public()
                and state['session_limit']==9 and state['maximum']==90 and self.ledger()==0,'session_unavailable')
        cp.command('home_work',dict(action='enable',value=dict(minutes=state['minutes'],
            attempts=min(90,state['available']),purpose='PERSONAL_INFORMATION',
            previous=None,owner=state['owner']['owner'])))
        self.identity=self.home.domains.owner()
        self.card=self.home.domains.card()
        self.log('session_opened',scope=cp.conversation.owner.public(),identity=self.identity,card=self.card,
                 start=self.ledger(),per_operation=state['session_limit'],model=state['model'])

    def reply_input(self,turn,head,text):
        roles.question(text)
        with self.d.db() as db:
            j,events,_=self.load(db,self.pairs[turn]['case'])
            require(j['turn']==turn and j['state']==WAIT and j['head']==head,'stale_question')
            self.check_local(db,j)
            check_scope(j,j['pending']['present>owner'],j['terms'])
            require(db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()==(j['last_input'],),
                    'pending_reply')
        key,new=self.home.submit(dict(text=text,files=[],submission_id=str(uuid.uuid4())),
                                 kind='CLARIFICATION_REPLY')
        require(new and self.home.turn(key)['text']==text,'changed_reply')
        self.log('reply_input',utterance=self.home.turn(key),id=key,case=j['id'],head=head)
        return key

    def begin(self,turn,text=None,head=None):
        permission=self.eligible_round()
        j=self.home.prior_job(turn,'personal')
        require(j['id']==self.pairs[turn]['case'] and not j.get('stop'),'wrong_case')
        key=turn if text is None else self.reply_input(turn,head,text)
        spec=roles.specification(self.home,j,key)
        until=min(permission['until'],j.get('until',permission['until']))
        grant=p.sign(self.store,'language.read',dict(owner=self.identity,case=j['id'],target=self.pairs[turn]['target'],
            until=until,input=key,prior=digest(j),head=j.get('head'),question=j.get('pending',{}).get('present>owner',{}).get('id'),
            message=digest(spec),decision=permission['id'],action='INTERPRET_ONLY'))
        self.submit_role(j,spec,grant,permission)

    def required_slots(self):
        return 3

    def eligible_round(self):
        cv=self.cockpit.conversation
        state=self.status()
        grant=cv.owner.public()
        require(self.open and not self.cold and state['code']=='READY' and not state.get('slot')
            and cv.job is None and grant and grant['active'] and grant['remaining']>=self.required_slots()
            and grant['purpose']=='PERSONAL_INFORMATION' and state['available']>=self.required_slots()
            and (cv.account and cv.account['connection']==cv.owner.held[0]['connection']),'current_owner_work_required')
        return cv.owner.held[0]

    def language_request(self,j,spec,grant):
        return roles.request(j,self.identity,spec,grant)

    def submit_role(self,j,spec,grant,permission):
        cv=self.cockpit.conversation
        req=self.language_request(j,spec,grant)
        until=min(permission['until'],grant['value']['until'])
        consent=dict(revision=digest(j),state=j['state'],decision=permission['id'],
            installation=self.identity,grant=digest(grant),until=until,work=req['work'])
        child=dict(parent=j['id'],id=req['work'],actor='preference_role',turn=j['turn'],request=req,
            decision=permission['id'],consent=consent,state='PREPARING')
        with authority.locked(self.project,permission['id']), self.home.db() as db:
            db.execute('BEGIN IMMEDIATE')
            design.intact(db,j)
            authority.check(self.project,dict(decision=permission),reserved=False)
            require(permission['installation']==self.identity['installation'] and
                permission['build']==self.build.identity and time.time()<until and
                json.loads(g.read(self.project,g.LEDGER))['active_attempt_id'] is None,'owner_scope')
            j.update(state='ROLE_ACTIVE',prior_child=j.get('child'),child=child['id'],consent=consent,read_grant=grant)
            design.save(db,j)
            db.execute('INSERT INTO jobs VALUES(?,?)',(child['id'],raw(child)))
        self.log('commissioned_role',request=req,consent=consent,grant=grant)
        cv.launch(child,roles.draft(req))

    def joined(self,child):
        parent=self.home.prior_job(child['turn'],'personal')
        req=child['request']
        consent=child['consent']
        require(parent['state']=='ROLE_ACTIVE' and child['id']==parent['child']==req['work']==consent['work']
            and child['decision']==consent['decision'] and consent==parent['consent']
            and child['parent']==parent['id'] and child['turn']==parent['turn']==req['turn']
            and consent['installation']==self.identity==self.home.domains.owner()
            and time.time()<consent['until'],'wrong_preference_work')
        self.original(parent,child)
        return parent

    def original(self,parent,child):
        consent=child['consent']
        req=child['request']
        before=dict(parent,state=consent['state'])
        old=before.pop('prior_child')
        grant=before.pop('read_grant')
        del before['consent'],before['child']
        before.pop('accepted',None)
        if old:
            before['child']=old
        v=p.verify(self.card,'language.read',grant)
        spec=roles.specification(self.home,before,v['input'])
        require(digest(before)==consent['revision']==v['prior'] and digest(grant)==consent['grant']
            and parent['consent']==consent and v['case']==parent['id']==child['parent']
            and v['owner']==self.identity and v['target']==self.pairs[parent['turn']]['target']
            and v['action']=='INTERPRET_ONLY' and v['decision']==child['decision']==consent['decision']
            and v['head']==before.get('head') and v['message']==digest(spec)
            and v['question']==before.get('pending',{}).get('present>owner',{}).get('id')
            and time.time()<consent['until']<=v['until'] and req['work']==child['id']==consent['work']
            and req==self.language_request(before,spec,grant),'preference_revision_changed')
        return before,v['input']

    def guard(self,child,review):
        parent=self.joined(child)
        with self.home.db() as db:
            design.intact(db,parent)
            design.intact(db,child)
        turn=self.home.turn(child['turn'])
        submitted=dict(child,state='SUBMITTED',operation=review['operation'],review=review['review_id'])
        _,key=self.original(parent,child)
        req=child['request']
        utterance=dict(root_text=g.digest(turn['text'].encode()),turn=child['turn'],input=key,
                       text=g.digest(roles.goal(req).encode()),request=digest(req),menu=req['specification']['menu'])
        return dict(utterance=utterance,parent=parent['id'],parent_sha256=digest(parent),work=child['id'],submitted=digest(submitted),
            directory=digest(self.home.setting('directory')),owner=turn['owner'],conversation=turn['conversation'],
            until=child['consent']['until'],location=self.home.path.parents[1].name)

    @staticmethod
    def check_route(child,req,route,accepted,outcome,current):
        # A source choice never conveys read, model or execution permission.
        require(req['schema'] in roles.PROFILES and req==child['request']
                and child['id']==req['work'] and req['turn']==child['turn']
                and route['task']==child['task']==accepted['task_id']==outcome['task_id']
                and current and (current['active'] or (req['schema'] in roles.PAIRED
                    and current['counted']==current['limit']==56 and current['until']>time.time()))
                and current['purpose']=='PERSONAL_INFORMATION'
                and current['id']==child['decision']==child['consent']['decision']
                and child['consent']['until']>time.time(),'preference_intake_binding')
        require(accepted['root']['result']['decision']==outcome['root_decision']=='ACCEPT'
                and not outcome['historical'] and accepted['work']==outcome['work']
                and all(accepted['semantic_pipeline']['provenance']['orchestrator'][key]==route[field]
                        for key,field in [('reservation_id','reservation'),('product_sha256','product')]),
                'preference_accepted_work')
        choices=('personal','public_document','clarify')
        require(route['choice'] in choices,'preference_route_not_applicable')

    def checked_product(self,child,req,wire,ctx,work,product):
        from . import contracts
        candidate=ctx['candidate']
        p.require(req==child['request'] and child['id']==req['work'] and
                  work['task_id']==ctx['task_id']==candidate['task_id']==child['task'],'design_other_task')
        p.require(ctx['work']==work and work['provider_calls']==work['effects']==0 and work['actual_results']
                  and contracts.digest(work)==ctx['subject']['work_sha256'] and
                  contracts.digest(candidate)==ctx['subject']['candidate_sha256']==work['candidate_sha256']==product
                  and wire[roles.field(req)]==candidate[roles.field(req)],'design_unbound_product')
        value=wire[roles.field(req)]
        require(value['work']==child['id'] and req['turn']==child['turn'],'foreign_role_submission')
        if req['schema'] in roles.PROFILES:
            roles.validate(req,value)
        return value


    def consume(self,child,live,reviewed):
        home=self.home
        from .pilot_terminal_view import trace_material
        job=home.prior_job(child['turn'],'personal')
        self.joined(child)
        req=child['request']
        p.require(req==child['request'] and reviewed==roles.draft(req) and child['state']=='CLOSING','design_child_changed')
        closure=author.journal(home.domains.project,child)
        p.require(closure['closure'] and closure['closure']['state']=='EXITED' and not closure['active']
                  and live.outcome['root_decision']=='ACCEPT','design_unconfirmed_close')
        result=design.accepted(home.domains.project,child)
        route=home_routing.consumed_choice(live,child['task'],reviewed,child['turn'])
        selected,=[row for row in live.role_traces.values() if row['reservation_id']==route['reservation']]
        body,literal,_=trace_material(selected,live.reader)
        self.log('role_wire',role='orchestrator',task=child['task'],input=body,output=json.loads(literal))
        self.check_route(child,req,route,result,live.outcome,self.cockpit.conversation.owner.public())
        witnesses={}
        products={}
        for key,row in live.role_traces.items():
            role=row['role']
            if row['task_id']!=child['task'] or role not in ('architect','critic'):
                continue
            if (row['reservation_id'],row['product_sha256'])!=tuple(live.outcome['accepted_roles'][role][k]
                                                                   for k in ('reservation_id','product_sha256')):
                continue
            body,literal,event=trace_material(row,live.reader)
            from .mixed_wire import local_context
            ctx=local_context(body,row,live.reader)
            source,=ctx['sources']
            p.require(source['text'].encode()==base64.b64decode(reviewed['files'][0]['content']) and
                      ctx['task_id']==child['task'] and (event or key in live.consumer_events)
                      and role not in witnesses,'design_role_provenance')
            self.log('role_wire',role=role,task=child['task'],input=body,output=json.loads(literal))
            products[role]=(json.loads(literal),ctx)
            witnesses[role]=dict(reservation=row['reservation_id'],product=row['product_sha256'],response=row['public_output_ref'])
        p.require(set(witnesses)=={'architect','critic'} and products['critic'][0]['verdict']=='ACCEPT' and
                  products['architect'][0]['statement']==child['statement'],'design_role_acceptance')
        for role,selection in dict(witnesses,orchestrator=route).items():
            prov=result['semantic_pipeline']['provenance'][role]
            p.require(prov['reservation_id']==selection['reservation'] and prov['product_sha256']==selection['product']
                      and any(r['attempt']==selection['reservation'] and r['role']==role and r['outcome']=='COMPLETED'
                              for r in closure['rows']),'design_foreign_reservation')
        wire=products['architect'][0]
        # dynamic_native stores business separately from the durable Work
        # projection. The critic was bound to the entire pre-split object.
        complete=dict(result['work'],business=result['business'])
        use=self.checked_product(child,req,wire,products['critic'][1],complete,witnesses['architect']['product'])
        record=dict(turn=child['turn'],work=req['work'],parent=job['id'],task=child['task'],receipt=child['receipt_sha256'],
                    operation=child['operation'],review=child['review'],journal=closure,roles=witnesses,orchestrator=route,
                    root=result['root']['result'],native=result['work'],submission=wire[roles.field(req)])
        require(use['work']==child['id'],'foreign_role_submission')
        self.log('accepted_role',result=record,accepted=result,profile=req['schema'],
                 receipt_file_sha256=child['receipt_sha256'])
        with home.db() as db:
            db.execute('BEGIN IMMEDIATE')
            design.intact(db,child)
            design.intact(db,job)
            child.update(state='ACCEPTED',result=record)
            design.save(db,child)
            consistent=route['choice']!='clarify' or use['objective'] not in ('E','J')
            job.update(state='CHECK_MEANING' if consistent else 'DISAGREEMENT',accepted=digest(record))
            design.save(db,job)
        self.log('meaning',turn=job['turn'],state=job['state'],answer=use)

    def proposal(self,db,turn):
        j=job_at(db,self.pairs[turn]['case'])
        require(j['state']=='CHECK_MEANING' and not j.get('stop'),'not_confirmable')
        child=job_at(db,j['child'])
        rec=child['result']
        req=child['request']
        before,key=self.original(j,child)
        require(j['accepted']==digest(rec) and child['state']=='ACCEPTED' and rec['turn']==turn
                and rec['receipt']==child['receipt_sha256'] and rec['task']==child['task']
                and rec['parent']==j['id'] and rec['work']==req['work']
                and rec['root']['decision']=='ACCEPT' and rec['journal']['closure']['state']=='EXITED'
                and not rec['journal']['active'] and child['turn']==turn,'recheck_role_return')
        roles.validate(req,rec['submission'])
        return j,child,before,key

    def accept(self,turn,decision):
        owner=self.cockpit.conversation.owner.public()
        require(owner and owner['active'] and not self.session_closed and not self.cold
                and self.cockpit.conversation.job is None,'closed')
        with authority.locked(self.project,owner['id']),self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            j,child,before,key=self.proposal(db,turn)
            rec=child['result']
            req=child['request']
            authority.check(self.project,dict(decision=self.cockpit.conversation.owner.held[0]),reserved=True)
            require(owner['id']==child['decision'] and self.identity==self.d.owner(),'other_session')
            roles.confirm(req,rec['submission'],decision)
            confirmed=self.sign('language',dict(input=key,case=j['id'],prior=digest(before),request=req,
                result=digest(rec),reply=rec['submission'],confirmation=decision,
                at_ns=time.time_ns(),decision=owner['id'],until=child['consent']['until']))
            # Atomic restoration of the exact prior checkpoint in the same row.
            design.intact(db,j)
            design.save(db,before)
            value=self.apply(db,before,confirmed)
        self.log('confirmed',evidence=confirmed,screen=value)
        return value

    def apply(self,db,j,confirmed):
        from .home_questions import PREFIX
        v=p.verify(self.card,PREFIX+'language',confirmed)
        req=v['request']
        choice=roles.confirm(req,v['reply'],v['confirmation'])
        require(v['case']==j['id'] and v['prior']==digest(j) and req['turn']==j['turn']
                and v['at_ns']<=time.time_ns()<v['until']*10**9
                and req['specification']==roles.specification(self.home,j,v['input']),'wrong_revision')
        if v['input']==j['turn']:
            terminal={'REFUSE':'DECLINED','UNSURE':'UNCERTAIN','CONSTRAINT':'UNSUPPORTED_REQUIREMENT'}
            if choice in terminal:
                design.intact(db,j)
                require(j['state']=='WAITING_FOR_PERMISSION' and j['draft'],'initial_only')
                j.update(state=terminal[choice],draft=False,interpretation=confirmed)
                design.save(db,j)
                return dict(state=j['state'],question=None,result=None,case=j['id'])
            require(choice in ('E','J','CLARIFY','EQUAL'),'no_rule_requested')
            return self.adopt(db,j,confirmed,choice if choice in ('E','J') else '?')
        prior,events,_=self.load(db,j['id'])
        require(prior==j,'other_checkpoint')
        q=j['pending']['present>owner']
        branch={'CLARIFY':'partial','UNSURE':'unsure','REFUSE':'refuse','EQUAL':'equal',
                'CONSTRAINT':'constraint'}.get(choice,choice)
        answer=dict(op='answer',case=j['id'],message=uuid.uuid4().hex,revision=j['revision'],
                    question=q['id'],scope=q['scope'],choice=branch,interpretation=digest(confirmed))
        return self.answer(db,j,events,answer,confirmed)

    def revoke(self,reason):
        cv=self.cockpit.conversation
        self.session_closed=True
        self.open=False
        self.active.clear()
        if cv.job:
            j=self.home.prior_job(cv.job['turn'],'personal')
            if j['state']=='ROLE_ACTIVE':
                self.cockpit.command('home_work',dict(action='stop_case',value=session.key(self.home,j)))
        if cv.owner.held:
            self.cockpit.command('home_work',dict(action='stop',value=cv.owner.public()['id']))
        self.log('stopped',reason=reason,count=self.ledger(),authority=cv.owner.public())
