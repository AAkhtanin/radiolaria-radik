"""Local training Home. No service owner, role or browser selects the next job state."""
import base64
import hashlib
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from config import pilot_genesis as g, stage07_io as io
from . import home_design as design, home_routing, home_session as session, home_owner_work as authority
from . import estimate_review as check, estimate_roles as roles, home_supplier_authoring as author
from . import estimate_contract as c, home_estimate as est
from . import home_terms_wire as wire, home_terms, public_documents as p, pilot_growth_worker
from .public_documents import digest, require, raw

sha=lambda b:hashlib.sha256(b).hexdigest()
DIRECTIONS={'provides':'printer','requires':'carrier'}
READ='signed estimate terms, stock notices and one price per approved revision, initial and one paper change only'
SHARE='estimate.reusable_source'



def emit(root,kind,**body):
    row=dict(kind=kind,pid=os.getpid(),ns=time.time_ns(),**body)
    with (root/'trace.jsonl').open('ab') as stream:
        stream.write(raw(row)+b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def route(build,root,task):
    folder=root/uuid.uuid4().hex
    folder.mkdir()
    def record(stage,body):
        return io.save(folder/(stage+'_'+uuid.uuid4().hex+'.json'),body)
    return pilot_growth_worker.build_worker_route(build,folder,task,'training:'+folder.name,record,bank_workers=1)


def worker_record(r):
    row,=r.results
    refs={}
    for key in ('started_ref','closed_ref','actual_result_ref','intent_ref'):
        obj=json.loads(io.read_ref(row[key]))
        refs[key]=dict(sha256=row[key]['sha256'],fields={k:v for k,v in obj.items()
            if k in ('pid','parent_pid','job_id','request_sha256','terminal_status','stdout_sha256',
                     'status','process_reaped','measured_fuel','profile_version','engine_version','trials',
                     'configuration_sha256','wasm_sha256','elapsed_seconds','return_code')})
    return refs


def profile():
    from . import estimate_work as work
    return dict(profile=digest(c.SPEC),oracle=c.REFERENCE,operation=work.pure.BOUNDED_CONTRACT,
                engine=work.pure.worker.ENGINE_VERSION,format='wat')


def eligible(entry,trust,now):
    p.shape(entry,'card grant')
    require(trust and digest(entry['card'])==trust,'source_issuer')
    grant=p.verify(entry['card'],SHARE,entry['grant'])
    require(grant['issuer']==entry['card']['signer'] and grant['issued']<=now<grant['until'],'source_expired')
    require(c.same(grant['scope'],profile()) and grant['exam_passed'] is True,'source_profile')
    require(sha(grant['source'].encode('ascii'))==grant['source_sha256'] and
            0<len(grant['source'])<=4096,'source_changed')
    for k in ('module','source_sha256','receipt','install','exam'):
        p.digest_format(grant[k])
    return grant


def catalogue(records,trust):
    # A failed read never commissions an author. A signed source is only an exam candidate.
    if type(records) is not list:
        return dict(status='UNAVAILABLE')
    require(len(records)<=1 and bool(trust),'catalogue_incomplete')
    if records:
        chosen=eligible(records[0],trust,est.now())
        return dict(status='HIT',entry=records[0],source=chosen['source_sha256'],query=profile())
    return dict(status='MISS',entries=[],query=profile())


def wants_login(issue):
    return bool(issue and not issue['login'] and issue['code'] in ('AUTHORIZATION_REQUIRED',
        'OWNER_REAUTHORIZATION_REQUIRED','EXPLICIT_OWNER_RECOVERY_REQUIRED'))


def schedule(date):
    zone=timezone(timedelta(hours=1))
    day=datetime.fromisoformat(date+'T18:00:00+01:00')
    require(day.date().isoformat()==date and day.isoweekday()==5 and day.tzinfo==zone,'calendar')
    deadline=int(day.timestamp())
    return dict(address='Exhibition Hall, 12 Gallery Lane, Zone A',local=day.isoformat(),
        deadline=deadline,receiving=[deadline-10800,deadline+1],layout_kind='training_metadata_only',
        layout=dict(declared_dpi=320,inside_pages=120,trim_mm=[210,297],sides=2))


class Desk:
    def __init__(self,home,build,project,root,settings,exchange,cold):
        self.home,self.build,self.project,self.root=home,build,project,root
        self.exchange=exchange
        self.directory=settings['directory']
        self.trust=settings['trust']
        self.cold=cold
        self.training=settings
        require(settings['observation_only'] is True,'observation_only')
        self.checkout=None
        self.engine=None
        self.terminal=None
        self.native_ready=False
        self.open=settings['owner_window'] and not cold
        self.cockpit=settings['cockpit']
        self.store=home.folder/'domain-visitor'
        self.session=uuid.uuid4().hex
        self.slot=schedule(settings['requested_date'])
        self.session_closed=False
        view=home.snapshot()
        if not cold:
            require(not view['turns'] and not view['jobs'] and not project.exists(),'buyer_not_blank')
        else:
            require(not self.open and len(view['turns'])==1 and
                    any(j.get('current') or j.get('checkout') or j['state'] in ('UNAVAILABLE','UNSUPPORTED') for j in view['jobs'] if j['actor']=='personal'),'no_history')
        self.log('baseline',build=build.identity,owner=view['owner'],conversation=view['conversation'],
                 turns=len(view['turns']),jobs=len(view['jobs']),attempts=self.ledger(),cold=cold)
        self.log('opened',cold=cold,directory=self.directory,held=False,ledger=self.ledger())

    def log(self,event_name,**kw):
        emit(self.root,event_name,session=self.session,**kw)

    def seal(self,name,fields):
        return p.sign(self.store,'estimate.'+name,dict(fields,issuer=self.card['signer'],at=est.now()))

    def act(self,step,**params):
        j=self.engine.job
        v=dict(step=step,case=j['id'],turn=j['turn'],state=j['state'],**params)
        result=self.home.command(dict(action='estimate',value=v),None)
        record=dict(step=step,case=j['id'],state=j['state'],result=result)
        if 'route' in params:
            record['worker']=worker_record(params['route'])
        self.log('transition',**record)
        return result

    def ledger(self):
        return len(json.loads(g.read(self.project,g.LEDGER))['attempts']) if (self.project/g.GENESIS).exists() else 0

    def status(self):
        return session.status(self.cockpit.conversation)

    def authorized(self):
        return self.cockpit.conversation.owner.public()

    def bind_setup(self):
        from . import field_owner_advice as policy
        j,=self.home.snapshot()['jobs']
        turn=self.home.turn(j['turn'])
        require(self.open and self.ledger()==0 and j['draft'] and not j.get('child')
                and j['actor']=='personal' and j['state']=='WAITING_FOR_PERMISSION'
                and not turn['predecessor'] and turn['owner']==self.home.setting('owner')
                and turn['conversation']==self.home.setting('conversation'),'fresh_draft_required')
        scope=policy.installation(self.build,self.project,turn['owner'],j['turn'],j['id'],self.cockpit.until)
        g.exclusive(self.project,policy.INSTANCE,g.canonical(scope))
        self.log('first_setup',scope=scope,request=turn,policy=g.digest(g.read(self.project,g.POLICY)))

    def session_and_share(self,j,status):
        cp=self.cockpit
        require(j['state']=='WAITING_FOR_PERMISSION' and j['draft'] and not self.session_closed
                and not getattr(self,'declined',False) and status['code']=='ALLOW' and status['available']>=6 and not cp.conversation.owner.public()
                and self.open and not self.cold and self.ledger()==0 and not status.get('slot')
                and status['session_limit']==9 and status['maximum']==90
                and self.home.prior_job(j['turn'],'personal')==j and not j.get('stop'),
                'current_session_required')
        cp.command('home_work',dict(action='enable',value=dict(minutes=status['minutes'],
            attempts=min(90,status['available']),purpose='PERSONAL_INFORMATION',
            previous=None,owner=status['owner']['owner'])))
        d=cp.conversation.owner.public()
        self.log('session_opened',case=j['id'],maximum=d['limit'],until=d['until'],
                 per_operation=status['session_limit'],start=self.ledger(),purpose=d['purpose'])
        self.begin(j)

    def stop_target(self,j):
        return digest(dict(identity=session.key(self.home,j),job=digest(j)))

    def finish_review(self):
        # Resume an existing commission on receipt of the detached decision only.
        if not self.open or self.terminal or self.session_closed or not self.engine or self.cockpit.conversation.job:
            return
        j=self.engine.job
        if j['state']!='REVIEW_PENDING' or self.session_closed or not c.same(self.home.prior_job(j['turn'],'personal'),j):
            return
        grant=self.cockpit.conversation.owner.public()
        if not grant or not grant['active'] or grant['id']!=j['attempt_grant']:
            return
        if not self.exchange('review_ready',j['claim']):
            return
        self.perform('review',j,self.evaluate)

    def eligible_round(self):
        cv=self.cockpit.conversation
        state=self.status()
        grant=cv.owner.public()
        require(self.open and not self.cold and state['code']=='READY' and not state.get('slot')
            and cv.job is None and grant and grant['active'] and grant['remaining']>=3
            and grant['purpose']=='PERSONAL_INFORMATION' and state['available']>=3
            and (cv.account and cv.account['connection']==cv.owner.held[0]['connection']),'current_owner_work_required')
        return cv.owner.held[0]

    def submit_role(self,j,spec,grant,permission):
        cv=self.cockpit.conversation
        req=roles.request(j,self.identity,spec,grant)
        until=min(permission['until'],grant['value']['until'])
        consent=dict(revision=digest(j),state=j['state'],decision=permission['id'],
            installation=self.identity,grant=digest(grant),until=until,work=req['work'])
        child=dict(parent=j['id'],id=req['work'],actor='estimate_role',turn=j['turn'],request=req,
            decision=permission['id'],consent=consent,state='PREPARING')
        with authority.locked(self.project,permission['id']), self.home.db() as db:
            db.execute('BEGIN IMMEDIATE')
            design.intact(db,j)
            authority.check(self.project,dict(decision=permission),reserved=False)
            require(permission['installation']==self.identity['installation'] and
                permission['build']==self.build.identity and est.now()<until and
                json.loads(g.read(self.project,g.LEDGER))['active_attempt_id'] is None,'owner_scope')
            j.update(state='ROLE_ACTIVE',child=child['id'],consent=consent)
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
            and time.time()<consent['until'],'wrong_estimate_work')
        before=dict(parent,state=consent['state'])
        del before['consent'],before['child']
        grant=before['read_grant'] if req['schema']==roles.INTAKE else before['active']['commission']
        require(digest(before)==consent['revision'] and digest(grant)==consent['grant']
            and req==roles.request(before,self.identity,req['specification'],grant),'estimate_revision_changed')
        if req['schema']==roles.INTAKE:
            require(req['specification']==roles.question(self.home.turn(child['turn'])['text']),'message_changed')
        else:
            self.check(parent)
            require(parent==self.engine.job and req['specification']['revision']==parent['ordinal'],'source_changed')
        return parent

    def guard(self,child,review):
        parent=self.joined(child)
        with self.home.db() as db:
            design.intact(db,parent)
            design.intact(db,child)
        turn=self.home.turn(child['turn'])
        submitted=dict(child,state='SUBMITTED',operation=review['operation'],review=review['review_id'])
        return dict(parent=parent['id'],parent_sha256=digest(parent),work=child['id'],submitted=digest(submitted),
            directory=digest(self.home.setting('directory')),owner=turn['owner'],conversation=turn['conversation'],
            until=child['consent']['until'],location=self.home.path.parents[1].name)

    def begin(self,j):
        permission=self.eligible_round()
        require(self.cockpit.conversation.owner.public()['remaining']>=6,'two_rounds_required')
        require(time.time()<self.slot['deadline']-39600,'terms_expired')
        require(not self.engine and j['draft'] and not j.get('child'),'already_sent')
        self.identity=self.home.domains.owner()
        self.card=self.home.domains.card()
        self.home.command(dict(action='trust',value=dict(card=self.directory,minutes=60)),None)
        question=roles.question(self.home.turn(j['turn'])['text'])
        grant=self.seal('read',dict(identity=self.identity,case=j['id'],directory=digest(self.directory),
            scope=READ,profile=roles.INTAKE,message=digest(question),details=digest(self.slot),
            until=min(permission['until'],est.now()+3600)))
        home_terms.commit(self.home,j,read_grant=grant,draft=False)
        self.log('signed_read_scope',case=j['id'],grant=grant,slot=self.slot,card=self.card,request=self.home.turn(j['turn']))
        self.submit_role(j,question,grant,permission)

    def check(self,j):
        grant=p.verify(self.card,'estimate.read',j['read_grant'])
        require(grant['identity']==self.identity and grant['case']==j['id'] and grant['scope']==READ
            and grant['directory']==digest(self.directory) and grant['until']>est.now()
            and grant['message']==digest(roles.question(self.home.turn(j['turn'])['text']))
            and grant['details']==digest(self.slot) and j['clarification']==self.slot
            and not self.session_closed and self.home.lookup_policy and self.home.lookup_policy['until']>est.now()
            and self.home.setting('directory')==self.directory,'read_expired')
        for role,ad in self.ads.items():
            require(wire.listing(ad,role)['endpoint']==self.engine.peers[DIRECTIONS[role]],'wrong_issuer')

    def ask(self,role,op,query):
        e=self.engine
        self.check(e.job)
        direction=next(k for k,v in DIRECTIONS.items() if v==role)
        ad=self.ads[direction]
        req=wire.query(self.store,self.card,ad,direction,digest(query))
        req['query']=query
        if op=='PRICE':
            req['price_scope']=e.job['active']['price_scope']
        result,span=p.request(e.peers[role],op,req)
        self.log('signed_exchange',party=role,span=span)
        return result['document']

    def read(self,j):
        message=self.home.turn(j['turn'])
        require(roles.interpret(j['role_results'][0]['submission'],message)==j['accepted_intent']==j['proposal']
                and j['proposal']['date']==self.training['requested_date']
                and j['proposal']['address']==self.slot['address'],'interpretation_changed')
        queries=self.act('clarify',details=dict(j['clarification'],confirmed=digest(j['request'])))
        e=self.engine
        printer=self.ask('printer','ESTIMATE_READ',queries['printer'])
        carrier=self.ask('carrier','ESTIMATE_READ',queries['carrier'])
        e.read('printer','terms',printer,role='printer',case=j['id'],query=digest(queries['printer']))
        parts=e.read('carrier','partial',carrier,role='carrier',case=j['id'],query=digest(queries['carrier']))
        box=parts['record']['box']
        require(set(c.BOX)-set(box)=={'tare_g'} and all(c.same(c.BOX[k],v) for k,v in box.items()),'box_unconfirmed')
        e.save('NEEDS_TARE',printer=printer,incomplete=carrier)

    def complete(self,j):
        e=self.engine
        prior=e.read('carrier','partial',j['incomplete'],case=j['id'],query=digest(j['carrier_query']))
        follow=e.issue('fact',dict(case=j['id'],query=digest(j['carrier_query']),
            previous=digest(j['incomplete']),field='box.tare_g'),prior['until'])
        full=self.ask('carrier','COMPLETE_TERMS',follow)
        answer=e.read('carrier','terms',full,case=j['id'],query=digest(j['carrier_query']))
        record=answer['record']
        reduced=dict(record,box={k:v for k,v in record['box'].items() if k!='tare_g'})
        require(c.same(reduced,prior['record']),'carrier_revision_changed')
        e.save('AWAITING_DOCUMENTS',follow_up=follow)
        self.act('documents',printer=j['printer'],carrier=full)
        gap=j['active']['gap']
        require(gap['design']['status']=='ASSESS_DESIGN' and
            set(gap['design']['goals'])=={'places','max_gross'},'wrong_design')
        records=self.exchange('catalogue',profile())
        found=catalogue(records,self.trust)
        self.log('catalogue',case=j['id'],response=records,selection=found)
        e.save('SOURCE_AVAILABLE' if found['status']=='HIT' else
               'NEEDS_TRANSFORM' if found['status']=='MISS' else 'UNAVAILABLE',
               catalogue=found,follow_up=follow)

    def discover(self,j,msg,proposal):
        if proposal['choice']=='clarify':
            home_terms.commit(self.home,j,state='UNSUPPORTED')
            return
        goal=proposal['request']
        if not (goal['inside_pages']==c.PAPER['inside_pages'] and goal['minimum_gsm']==c.SPEC['density_g_m2'][0]
                and c.integer(goal['copies'],*c.SPEC['copies']) and c.integer(goal['budget_minor'],100,self.training['ceiling'])
                and proposal.get('date')==self.training['requested_date']
                and proposal.get('address')==self.slot['address']):
            home_terms.commit(self.home,j,state='UNSUPPORTED')
            return

        try:
            result,span=self.home.directory('DOMAIN_SEARCH',dict(terms=[wire.TAG]))
            ads=wire.select(result,msg['text'])
        except (OSError,ValueError,EOFError):
            home_terms.commit(self.home,j,state='UNAVAILABLE')
            self.log('directory_unavailable',case=j['id'])
            return
        cards={DIRECTIONS[k]:ad['value']['endpoint'] for k,ad in ads.items()}
        self.ads=ads
        self.log('discovery',span=span,ads=ads)
        home_terms.commit(self.home,j,discovery=span,ads=ads)
        self.engine=est.Estimate(self.home,self.build,dict(cards,buyer=self.card))
        self.home.training_estimate=self.engine
        self.engine.job=j
        self.act('interpret',proposal=proposal)
        self.engine.save('NEEDS_DETAILS',clarification=self.slot)
        self.log('interpreted',case=j['id'],proposal=proposal,details=self.slot)

    @staticmethod
    def check_route(child,req,route,accepted,outcome,current):
        # A source choice never conveys read, model or execution permission.
        require(req['schema'] in roles.PROFILES and req==child['request']
                and child['id']==req['work'] and req['turn']==child['turn']
                and route['task']==child['task']==accepted['task_id']==outcome['task_id']
                and current and current['active'] and current['purpose']=='PERSONAL_INFORMATION'
                and current['id']==child['decision']==child['consent']['decision']
                and child['consent']['until']>time.time(),'estimate_intake_binding')
        require(accepted['root']['result']['decision']==outcome['root_decision']=='ACCEPT'
                and not outcome['historical'] and accepted['work']==outcome['work']
                and all(accepted['semantic_pipeline']['provenance']['orchestrator'][key]==route[field]
                        for key,field in [('reservation_id','reservation'),('product_sha256','product')]),
                'estimate_accepted_work')
        choices=('personal','public_document') if req['schema']==roles.INTAKE else ('personal',)
        require(route['choice'] in choices,'estimate_route_not_applicable')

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
        if req['schema']==roles.INTAKE:
            roles.verify_shape(value)
        else:
            p.shape(value,'work source format')
            require(req['schema']==roles.SOURCE and value['format']=='wat' and type(value['source']) is str,
                    'source_required')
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
            ctx=json.loads(body['input'][0]['content'][0]['text'])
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
            job.update(state=job['consent']['state'],role_results=job.get('role_results',[])+[record])
            del job['consent'],job['child']
            design.save(db,job)
        if req['schema']==roles.INTAKE:
            msg=home.turn(child['turn'])
            proposal=roles.interpret(use,msg)
            home_terms.commit(home,job,accepted_intent=proposal)
            self.discover(job,msg,proposal)
        else:
            j=self.engine.job=job
            require(req['schema']==roles.SOURCE and use['format']=='wat','source_required')
            claim=self.claim(j)
            self.engine.save('REVIEW_PENDING',claim=claim)
            self.log('source_frozen',claim=claim)
            self.exchange('freeze',claim)

    def stock_scope(self,j):
        grant=self.authorized()
        if not (self.open and not self.cold and not self.session_closed and not self.terminal
                and grant and grant['active'] and grant['id']==j['attempt_grant']
                and self.status()['code']=='READY' and not j.get('stop')
                and est.now()<j['read_grant']['value']['until']
                and c.same(self.home.prior_job(j['turn'],'personal'),j)):
            return False
        self.check(j)
        return True

    def observe_stock(self):
        # Only the printer can create a stock event. The relay carries the signed bytes.
        if not self.open or self.terminal or self.session_closed or not self.engine or self.cockpit.conversation.job:
            return
        j=self.engine.job
        if (j['state'] not in ('ANSWER_SAVED','OVER_BUDGET') or j.get('stock')
                or not j.get('history') or j.get('checkout') or not c.same(self.home.prior_job(j['turn'],'personal'),j)):
            return
        if not self.stock_scope(j):
            return
        doc=self.exchange('mailbox',dict(case=j['id']))
        if doc is None:
            return
        if not self.stock_scope(j):
            self.log('notice_not_applied',reason='read_scope_ended',notice=digest(doc))
            self.session_closed=True
            return
        self.home.training_estimate=self.engine
        invalid=self.act('notice',notice=doc)
        self.checkout=None
        self.home.training_estimate=self.engine
        self.log('withdrawn',document=doc,invalid=invalid,current=j['current'],case=j['id'])

    @staticmethod
    def replacement(old,record,goal,layout):
        c.encode(goal['copies'],record['paper_gsm'],record['paper'],c.BOX)
        est.verdict(record,layout,goal['copies'])
        require(all(c.same(old[k],record[k]) for k in ('paper','per_copy_minor','dpi_minimum'))
            and record['paper_gsm']>=goal['minimum_gsm'] and record['paper_gsm']!=old['paper_gsm']
            and record['stock_revision']==old['stock_revision']+1,'changed_print_offer')

    def remember_source(self,j,entry):
        # A private source certificate in this Home case conveys no install or execution right.
        exam=j['exams'][-1]
        claim=j['claim']
        anchor=dict(receipt=entry['receipt'],install=digest(entry['work']['install']),
            exam=exam['exam'],source=claim['source'],source_sha256=claim['source_sha256'],
            role_work=claim['role_work'],role_receipt=claim['role_receipt'],original_claim=digest(claim),
            issuer=self.card['signer'],case=j['id'],turn=j['turn'],build=self.build.identity,
            module=exam['module'],scope=profile(),exam_passed=True,issued=est.now(),until=entry['result']['until'])
        cert=dict(card=self.card,grant=p.sign(self.store,SHARE,anchor))
        self.engine.save(j['state'],retained=cert)
        self.log('retained',entry=cert)

    def retained(self,j):
        cert=j['retained']
        selection=catalogue([cert],digest(self.card))
        a=eligible(cert,digest(self.card),est.now())
        original=j['history'][0]
        install=original['work']['install']
        receipt=self.provenance(j)
        require(a['build']==self.build.identity and a['turn']==j['turn'] and a['case']==j['id']
            and a['source']==receipt['submission']['source'] and a['role_work']==receipt['work']
            and a['role_receipt']==receipt['receipt'] and a['receipt']==original['receipt']==digest(original['result'])
            and a['install']==digest(install) and install['value']['source']==a['source_sha256']
            and a['exam']==install['value']['exam'] and a['module']==install['value']['module']
            and a['until']==original['result']['until'],'foreign_retained_source')
        self.engine.read('buyer','install',install,case=j['id'],module=a['module'],source=a['source_sha256'])
        return selection

    def update(self,j,choice):
        from . import estimate_work as work
        e=self.engine
        held=self.authorized()
        require(held and held['active'] and held['id']==j['attempt_grant'],'stale_session')
        prior=j['history'][-1]
        require(prior['receipt']==choice['previous']==digest(prior['result']) and
                est.now()<prior['result']['until'],'stale_selection')
        if choice['kind']=='paper':
            self.replacement(prior['work']['documents'][0]['value']['record'],j['stock']['value']['record'],
                             j['request'],j['details']['layout'])
        self.log('revision_selection',case=j['id'],selection=choice)
        ticket=self.act('select',selection=choice)
        require(set(ticket)=={'printer'} and j['current'] is None,'prior_price_not_cleared')
        paper=self.ask('printer','ESTIMATE_READ',ticket['printer'])
        self.act('documents',printer=paper)
        chosen=self.retained(j)
        e.save('NEEDS_REVALIDATION',catalogue=chosen,exams=[],ordinal=1,claim=None,technical=None,review=None)
        self.log('private_lookup',selection=chosen,previous=choice['previous'],case=j['id'])
        scope=e.issue('revalidate',dict(task=j['active']['task'],binding=digest(e.binding()),scope=est.SCOPE,
            mode='reuse',limit=0),e.until)
        self.act('revalidate',decision=scope)
        self.log('bounded_scope',decision=scope,need=work.plain(e.stack.need))
        self.freeze(j)

    @staticmethod
    def past(job,entry,index):
        work=entry['work']
        a,b=work['documents']
        pc=job['ads']['provides']['value']['endpoint']
        cc=job['ads']['requires']['value']['endpoint']
        pp=p.verify(pc,'estimate.terms',a)
        ct=p.verify(cc,'estimate.terms',b)
        quote=p.verify(cc,'estimate.quote',entry['quote'])
        answer=entry['result']
        native=work['native']
        before=job['history'][index-1]['receipt'] if index else None
        require(entry['receipt']==digest(answer) and answer['case']==pp['case']==ct['case']==job['id']
            and answer['previous']==before and answer['sequence']==index+1
            and answer['use']==quote['use']==digest(native)
            and native['binding']['sources']==[digest(a),digest(b)]
            and answer['plan']==native['projection'] and pp['total_minor']==answer['print_minor']
            and quote['request']==digest(work['shipping']) and quote['total_minor']==answer['delivery_minor']
            and answer['signed_quote']==digest(entry['quote']),'history_changed')
        return dict(receipt=entry['receipt'],result=answer)

    def provenance(self,j):
        if 'origin_entry' in j:
            entry=j['origin_entry']
            grant=eligible(entry,self.trust,est.now())
            return dict(submission=dict(source=grant['source']),work=digest(entry),
                        receipt=grant['receipt'],transport='catalogue')
        result=j['role_results'][-1]
        require(result['turn']==j['turn'] and result['parent']==j['id']
                and result['work']==result['submission']['work'] and result['submission']['format']=='wat'
                and result['root'] and result['roles'],'missing_author')
        return dict(result,transport='live-author')

    def claim(self,j):
        e=self.engine
        result=self.provenance(j)
        source=result['submission']['source']
        active=j['active']
        action='commission' if 'commission' in active else 'revalidate'
        details={}
        if action=='revalidate':
            if j['history']:
                require(self.retained(j)==j['catalogue'],'source_provenance_changed')
                details=dict(anchor=digest(j['retained']),previous=j['history'][-1]['receipt'],
                    retained_module=j['retained']['grant']['value']['module'])
            else:
                cert=j['origin_entry']
                require(j['catalogue']==catalogue([cert],self.trust),'catalogue_drift')
                details=dict(anchor=digest(cert),retained_module=cert['grant']['value']['module'])
        return dict(mode='open-home',source=source,purpose=action,revision=len(j['history'])+1,
            origin=result['transport'],**details,source_sha256=sha(source.encode('utf8')),
            build=self.build.identity,case=j['id'],turn=j['turn'],task=e.stack.task,need=e.stack.need.need_id,
            terms=e.stack.terms,profile=profile(),role_receipt=result['receipt'],role_work=result['work'],
            ordinal=j['ordinal'],commission=digest(active[action]),binding=digest(e.binding()),until=e.until)

    def freeze(self,j):
        claim=self.claim(j)
        self.engine.save('REVIEW_PENDING',claim=claim)
        self.log('source_frozen',claim=claim)
        self.exchange('freeze',claim)

    def propose(self,j):
        permission=self.eligible_round()
        e=self.engine
        if j['state']=='AUTHOR_REVISION_REQUIRED':
            require(j['attempt_grant']==permission['id'],'original_author_grant_required')
        prompt=self.act('generate')
        spec=dict(what=prompt['contract'],how=roles.HOW,revision=prompt['revision'],
                  correction=prompt['correction'])
        if j['ordinal']>1:
            spec['previous_source']=j['exams'][-1]['source']
        self.submit_role(j,spec,j['active']['commission'],permission)

    def existing(self,j):
        from . import estimate_work as work
        e=self.engine
        chosen=catalogue(self.exchange('catalogue',profile()),self.trust)
        require(chosen['status']=='HIT' and chosen==j['catalogue'] and not j['history'],'catalogue_changed')
        scope=e.issue('revalidate',dict(task=j['active']['task'],binding=digest(e.binding()),
                     scope=est.SCOPE,mode='reuse',limit=0),e.until)
        e.save('NEEDS_REVALIDATION',attempt_grant=self.eligible_round()['id'],
               origin_entry=chosen['entry'],exams=[],ordinal=1)
        self.act('revalidate',decision=scope)
        self.log('bounded_scope',decision=scope,need=work.plain(e.stack.need))
        self.freeze(j)

    def evaluate(self,j):
        require(not self.session_closed and self.authorized()['active']
                and self.authorized()['id']==j['attempt_grant'],'expired_review')
        claim=self.claim(j)
        require(claim==j['claim'],'changed_proposal')
        trusted=self.exchange('review',claim)
        if trusted is None:
            return
        proof=trusted['proof']
        check.authorize(claim,proof,self.build.identity,mode='open-home')
        require(trusted['reference']==c.REFERENCE and digest(trusted['oracle'])==c.REFERENCE,'reference_changed')
        reuse=claim['purpose']=='revalidate'
        if reuse:
            require(trusted['module']==claim['retained_module'],'different_translation')
        self.engine.save('NEEDS_CAPABILITY' if reuse else 'AWAITING_SOURCE',technical=proof)
        outcome=self.act('examine',source=claim['source'],source_sha256=claim['source_sha256'],
            route=route(self.build,self.root,self.engine.stack.task),reference=trusted['oracle'])
        require(outcome['module_sha256']==trusted['module'],'independent_compile_mismatch')
        self.engine.save(j['state'],review=dict(module=trusted['module'],proof=proof,source=claim['source_sha256'],
            reference=c.REFERENCE,claim=digest(claim)))
        self.log('exam_review',review=j['review'])

    def commission(self,j):
        from . import estimate_work as work
        decision=self.eligible_round()
        e=self.engine
        a=j['active']
        require(j['catalogue']['status']=='MISS' and self.exchange('catalogue',profile())==[],'recheck_catalogue')
        scope=e.issue('commission',dict(task=a['task'],binding=digest(e.binding()),scope=est.SCOPE,
            mode='create',limit=2),e.until)
        e.save('NEEDS_REVALIDATION',attempt_grant=decision['id'])
        self.act('commission',decision=scope)
        self.log('bounded_scope',decision=scope,need=work.plain(e.stack.need))
        self.propose(j)

    def admit(self,j):
        e=self.engine
        st=e.stack
        exam=j['exams'][-1]
        require(j['claim']==self.claim(j) and exam['exam']==j['active']['exam'],'changed_claim')
        from . import teaching_review
        teaching_review.verifier(self).for_install(j['claim'],j['review']['proof'],self.build.identity,exam,st.package.wasm_sha256)
        require(j['review']['module']==exam['module'] and st.package.wasm_sha256==exam['module'],'package_changed')
        decision=e.issue('install',dict(case=j['id'],need=st.need.need_id,terms=st.terms,
                package=st.package.package_id,module=st.package.wasm_sha256,source=exam['source_sha256'],
                exam=j['active']['exam'],binding=digest(e.binding()),review=digest(j['review'])),e.until)
        self.log('exact_install',decision=decision)
        self.act('admit',decision=decision)
        self.act('continue',route=route(self.build,self.root,st.task))
        inquiry=self.act('shipping')
        quote=self.ask('carrier','PRICE',inquiry)
        entry=self.act('finish',quote=quote)
        self.log('receipt',entry=entry,decision=decision,ledger=self.ledger())
        if len(j['history'])==1:
            self.remember_source(j,entry)
        if j['state']=='ANSWER_SAVED':
            self.attach(j)

    def attach(self,job):
        require(not self.checkout,'duplicate_checkout')
        api=recovery_api(self.cockpit.verify_callbacks)
        self.checkout=Checkout(self,job,api,self.training)

    def snapshot(self):
        view=self.home.snapshot()
        job=next((j for j in view['jobs'] if j['actor']=='personal'),None)
        attempts=self.ledger()
        status=self.status()
        permit=self.authorized()
        remaining=permit['remaining'] if permit else 0
        case=None
        if job:
            case={k:job[k] for k in ('turn','id','state','current','request','clarification','exams','reason','claim') if k in job}
            case['version']=self.version(job)
            if self.open and job['state'] in session.OPEN+session.ESTIMATE_OPEN:
                case['stop_target']=self.stop_target(job)
            if job.get('active') and job['active'].get('gap'):
                case['design']=job['active']['gap']['design']
                case['selection']=job.get('catalogue',{}).get('status')
            case['archive']=[self.past(job,item,num) for num,item in enumerate(job.get('history',[]))]
            case['can_reduce']=False
            case['watch']=bool(self.open and not self.session_closed and job.get('current')
                    and not job.get('stock') and not job.get('checkout') and len(case['archive'])<3
                    and self.stock_scope(job))
            if job['state']=='PAPER_APPROVAL_REQUIRED':
                rec=job['stock']['value']['record']
                prev=job['history'][-1]['work']['documents'][0]['value']['record']
                case['offer']=dict(record=rec,old=prev['paper_gsm'],price=prev['per_copy_minor'],
                    notice=digest(job['stock']),until=job['stock']['value']['until'])
            require(not job.get('checkout'),'observation_only')
            if job.get('current'):
                entry=job['history'][-1]
                result=entry['result']
                require(digest(result)==entry['receipt']==job['current']==job['receipt_sha256']
                    and result['use']==digest(entry['work']['native'])
                    and result['signed_quote']==digest(entry['quote']),'history_changed')
                a,b=entry['work']['documents']
                p.verify(job['ads']['provides']['value']['endpoint'],'estimate.terms',a)
                card=job['ads']['requires']['value']['endpoint']
                p.verify(card,'estimate.terms',b)
                value=p.verify(card,'estimate.quote',entry['quote'])
                require(value['request']==digest(entry['work']['shipping']) and
                        value['use']==result['use'] and value['total_minor']==result['delivery_minor'],
                        'wrong_receipt')
                case.update(result=result,guest=entry['work']['native']['guest_results'][0],
                            source_mode=job['catalogue']['status'],fresh=est.now()<result['until'])
            if self.checkout and not self.training['observation_only'] and not self.session_closed and not job.get('stop'):
                item=self.checkout.grant(job)
                if item:
                    case['grant']=dict(item,shown=digest(item))
        return dict(profile='open_estimate',home=dict(code=status['code'],model=status['model'],
            assumptions=self.slot,issue=self.cockpit.conversation.connection_issue,session_closed=self.session_closed,
            draining=bool(self.cockpit.conversation.job),
            available=status.get('available',0),per_operation=status.get('session_limit'),
            revoke=permit['id'] if permit and permit['active'] else None,
            session_until=permit['until'] if permit else None,
            until=status.get('until',self.cockpit.until),maximum=status['maximum'],remaining=remaining,
            owner_window=self.open,declined=getattr(self,'declined',False),phase=self.cockpit.phase,setup_error=self.cockpit.setup_error,
            owner=view['owner'],conversation=view['conversation'],
            directory=self.directory['signer'],turns=view['turns'],case=case,cold=self.cold,attempts=attempts,
            closing=self.terminal and self.terminal['action']))


    def version(self,job):
        return digest(dict(job=job,phase=self.cockpit.phase,session=self.session,spent=self.ledger(),
                           details=self.slot,directory=self.directory,declined=getattr(self,'declined',False),
                           build=self.build.identity,issue=self.cockpit.conversation.connection_issue,
                           code=self.status()['code'],grant=self.authorized()))

    def command(self,value):
        with self.cockpit.lock:
            if value.get('choice') not in ('stop','stop_case','revoke'):
                self.observe_stock()
            self.choose(value)

    def choose(self,value):
        extra={'reduce':' copies','address':' address','approve_lines':' shown','approve_route':' shown'}
        p.shape(value,'choice version'+extra.get(value.get('choice'),''))
        choice=value['choice']
        cp=self.cockpit
        require(not self.terminal,'inactive_home')
        if isinstance(choice,str) and choice in ('stop_case','revoke'):
            require(self.open and not self.cold,'inactive_home')
            j,=[j for j in self.home.snapshot()['jobs'] if j['actor']=='personal']
            if choice=='stop_case':
                require(value['version']==self.stop_target(j),'wrong_case')
                cp.command('home_work',dict(action='stop_case',value=session.key(self.home,j)))
                self.session_closed=True
            else:
                held=cp.conversation.owner.public()
                require(held and held['active'] and value['version']==held['id'],'stale_revoke')
                cp.command('home_work',dict(action='stop',value=held['id']))
                self.session_closed=True
            self.log(choice,case=j['id'],ledger=self.ledger())
            return
        require(not cp.conversation.job and cp.phase in ('idle','closed','unconfigured'),
                'finish_current_work')
        if choice=='stop':
            self.terminal=dict(action='stop')
            return
        j,=[j for j in self.home.snapshot()['jobs'] if j['actor']=='personal']
        require(self.version(j)==value['version'],'decision_changed')
        state=j['state']
        status=self.status()
        if choice=='restart' and not self.cold and (j.get('current') or state in ('UNAVAILABLE','UNSUPPORTED')):
            self.terminal=dict(action='restart')
            return
        if choice=='decline' and state=='WAITING_FOR_PERMISSION' and not getattr(self,'declined',False):
            self.log('permission_declined',turn=j['turn'],ledger=self.ledger())
            self.declined=True
            return
        require(choice not in ('approve_lines','approve_route','address','original','route_price',
                               'original_route','reduce'),'observation_only')
        require(self.open and not self.cold,'offline_or_history')
        self.log('visible_choice',choice=choice,state=state,version=value['version'],case=j['id'],
                 interpretation=digest(j['accepted_intent']) if 'accepted_intent' in j else None,
                 terms=digest(j.get('active')),scope=digest(j.get('claim')))
        if choice=='setup_signin' and state=='WAITING_FOR_PERMISSION' and status['code']=='SETUP':
            require(j['draft'] and not cp.setup_error and not self.session_closed,'new_installation_required')
            cp.command('setup',dict(approval='APPROVE '+str(cp.maximum)))
            return
        require(not self.session_closed and not j.get('stop'),'owner_stopped')
        if state in ('SOURCE_AVAILABLE','NEEDS_DETAILS','NEEDS_TRANSFORM','AUTHOR_REVISION_REQUIRED','ADMISSION_REQUIRED'):
            held=cp.conversation.owner.public()
            require(held and held['active'] and status['code']=='READY','current_session_required')
        if choice=='allow_share':
            require(status['code']=='ALLOW' and state=='WAITING_FOR_PERMISSION','no_session')
            self.perform(choice,j,lambda job:self.session_and_share(job,status))
            return
        if choice=='paper':
            held=self.authorized()
            require(held and held['active'] and held['id']==j['attempt_grant'] and status['code']=='READY'
                    and self.engine and c.same(self.engine.job,j),'revision_not_authorized')
            require(state=='PAPER_APPROVAL_REQUIRED' and not j['current'] and j['stock']
                    and len(j['history'])==1,'no_material_choice')
            selection=dict(kind=choice,previous=j['history'][-1]['receipt'],stock=digest(j['stock']))
            self.perform(choice,j,lambda job:self.update(job,selection))
            return
        allowed={'NEEDS_DETAILS':('confirm',self.read),'SOURCE_AVAILABLE':('existing',self.existing),'NEEDS_TRANSFORM':('commission',self.commission),
            'AUTHOR_REVISION_REQUIRED':('revise',self.propose),'ADMISSION_REQUIRED':('admit',self.admit)}
        require(state in allowed and allowed[state][0]==choice,'unexpected_action')
        if choice in ('commission','revise'):
            self.eligible_round()
        self.perform(choice,j,allowed[state][1])

    def perform(self,choice,j,action):
        from contextlib import nullcontext
        from config import pilot_layout,native_profile_loader
        try:
            if self.engine:
                self.engine.live()
                self.check(j)
                j=self.engine.job
            native=choice in ('existing','commission','review','admit','confirm','paper','reduce')
            with pilot_layout.entered(self.build,self.project) if native else nullcontext():
                if native and not self.native_ready:
                    native_profile_loader.install(self.project)
                    from . import estimate_work
                    self.cockpit.verify_callbacks([estimate_work.Stack.examine,estimate_work.Stack.install,
                        estimate_work.Stack.dispatch,estimate_work.parent,estimate_work.intake,
                        estimate_work.checked_inputs,estimate_work.checked_outputs])
                    self.native_ready=True
                action(j)
                if choice=='confirm':
                    require(j['state']=='NEEDS_TARE','fact_not_requested')
                    self.log('missing_fact',case=j['id'],field='box.tare_g',issuer='carrier',
                             incomplete=digest(j['incomplete']))
                    self.complete(j)
        except Exception as exc:
            saved=self.home.prior_job(j['turn'],'personal')
            tb=exc.__traceback__
            while tb.tb_next:
                tb=tb.tb_next
            self.log('stopped',state=saved['state'],reason=type(exc).__name__,error=type(exc).__name__,
                     method=tb.tb_frame.f_code.co_name,line=tb.tb_lineno)
            home_terms.commit(self.home,saved,state='STOPPED',prior_state=saved['state'],reason=type(exc).__name__)
        self.log('view',snapshot=self.snapshot())


class Provider:
    """A read-only training owner. Listings describe a template, each inquiry binds fresh facts."""
    def __init__(self,home,root,settings,role,build):
        self.role=role
        self.root=root
        self.build=build
        self.home=home
        self.store=home.folder/'domain-visitor'
        self.direction=next(k for k,v in DIRECTIONS.items() if v==role)
        self.directory=settings['directory']
        self.terms=settings['record']
        self.sessions={}
        self.prices={}
        self.successor=settings.get('successor')
        self.listener=p.Listener(self.store,'customer',self.respond,home.code)
        self.card=self.listener.card
        from types import SimpleNamespace
        home.domains=SimpleNamespace(card=lambda:self.card)
        require(self.card==self.listener.card,'local_card')
        descriptor=dict(package_sha256=digest(self.terms),input=wire.INPUT,result=wire.RESULT[self.direction],
                        reserve=None,label='Read-only estimate terms',minimum=1,maximum=1,default=1)
        now=est.now()
        body=dict(capability=p.DOMAIN_CAPABILITY,policy=digest(dict(role=role,reads=True,until=now+3600)),
            owner=settings['owner'],endpoint=self.card,terms=[wire.TAG,*settings['aliases']],revision=settings['revision'],
            issued=now,until=now+3600,descriptor=descriptor)
        self.ad=p.sign(self.store,'owner.public_listing',body)
        wire.listing(self.ad,self.direction)

    def start(self,peers):
        self.peers=peers
        self.listener.start()
        result,span=p.request(self.directory,'PUBLISH',dict(ad=self.ad))
        require(result['advertisement']==digest(self.ad) and result['decision'],'publication')
        emit(self.root,'publication',role=self.role,card=self.card,span=span,ad=self.ad,record=self.terms)

    def withdraw(self,record):
        require(self.role=='printer' and record and len(self.sessions)==1,'no_print_revision')
        party,_,_=next(iter(self.sessions.values()))
        require(party.version<3 and not party.notice,'stock_already_changed')
        notice=party.change(record)
        emit(self.root,'stock_changed',document=notice)
        return notice

    def respond(self,op,data):
        p.shape(data,'query card request price_scope' if op=='PRICE' else 'query card request')
        query=data['query']
        req=wire.checked_request({k:data[k] for k in ('request','card')},self.ad,self.direction,digest(query))
        require(self.ad['value']['descriptor']['package_sha256']==digest(self.terms),'issuer_facts_changed')
        key=(req['visitor'],query['value']['case'])
        if op=='ESTIMATE_READ' and key in self.sessions:
            party,original,_=self.sessions[key]
            require(self.role=='printer' and party.version<3
                    and party.peers['buyer']==data['card'],'repeated_terms')
            q=party.read('buyer','enquiry',query,recipient='printer',case=key[1])
            first=original['value']
            require(all(c.same(q[k],first[k]) for k in ('currency','deadline','destination','layout'))
                and all(c.same(val,first['request'][k]) for k,val in q['request'].items() if k!='copies')
                and q['prior']==digest(party.answer),'changed_terms')
            old=party.answer['value']
            stock=digest(party.notice) if party.notice else None
            previous=old['layout_check']['quantity']
            require(q['stock']==stock and (q['request']['copies']==previous if stock!=old['stock']
                    else c.integer(q['request']['copies'],1,previous-1)),'quantity_or_stock')
            doc=party.serve(query)
        elif op=='ESTIMATE_READ':
            party=est.Party(self.home,self.role,dict(self.peers,buyer=data['card']))
            q=party.read('buyer','enquiry',query,recipient=self.role)
            if self.role=='printer':
                doc=party.serve(query,self.terms)
            else:
                partial=dict(self.terms,box={k:v for k,v in self.terms['box'].items() if k!='tare_g'})
                doc=party.issue('partial',dict(role=self.role,case=q['case'],query=digest(query),
                    record=partial,requires=c.document('requires')),min(q['until'],partial['valid_to']))
            self.sessions[key]=(party,query,doc)
        else:
            party,original,partial=self.sessions[key]
            if op=='COMPLETE_TERMS' and self.role=='carrier':
                party.read('buyer','fact',query,case=key[1],previous=digest(partial),
                           query=digest(original),field='box.tare_g')
                require(not party.answer,'already_answered')
                doc=party.serve(original,self.terms)
            else:
                require(op=='PRICE' and self.role=='carrier' and party.answer,'wrong_method')
                previous=self.prices.get(key,[])
                ticket=party.read('buyer','price_scope',data['price_scope'],case=key[1],
                    recipient=self.card['signer'],sequence=len(previous)+1,shipment=digest(query),
                    previous=previous[-1][1] if previous else None)
                require(len(previous)<3 and ticket['intent'] not in [x[0] for x in previous]
                    and query['value']['deadline']==original['value']['deadline'],'duplicate_intent')
                doc=party.quote(query)
                self.prices[key]=previous+[(ticket['intent'],digest(doc))]
        emit(self.root,'direct_read',role=self.role,operation=op,request=data,document=doc,
             events=[row['event'] for row in party.audit])
        return dict(document=doc)


def recovery_api(observe):
    # Load only inside an independently admitted installation.
    from . import print_journal as j, print_order as po, print_action as action, freight as f, route_change as r
    from . import operation_record as ops, freight_refund as remedy
    from . import funds
    observe([funds.owner,funds.begin,funds.statement,funds.allocate,funds.check,funds.reconcile,
             remedy.Recovery.command,remedy.Receiver.decline,remedy.Receiver.credit,
             remedy.Receiver.original_credit,remedy.clearance,remedy.settled,remedy.quote_only,
             j.Receiver.apply,j.Receiver.validate,j.Receiver.lookup,j.Receiver.original,j.Receiver.snapshot,
             j.Identity.read,j.request,j.check_receipt,f.Identity.sign,f.Identity.now,f.Identity.advance,
             f.Receiver.activate,f.Receiver.apply,f.Receiver.account,f.Receiver.lookup,f.signed_basis,f.check,
             po.Recovery.command,po.applicable,po.line,po.summary,po.account_check,po.status,
             ops.stage,ops.release,ops.answer,r.transition,r.clearance,r.guard,r.allowed,r.lineage,r.price,
             r.evaluate,r.timing,r.carrier,r.signed_command,r.line,r.matches,home_terms.commit,
             action.inputs,action.outputs,action.execute,action.dispatch,action.admit,action.freight_write,
             action.a.prepare_packet,action.a.Source.current,Checkout.handle,Checkout.effect,
             Checkout.reconcile,Checkout.grant,Checkout.view,Counter.serve])
    return j,po,f,r


def local_parties(cards):
    require(set(cards)=={'printer','buyer','carrier','bank'} and
        len({v['signer'] for v in cards.values()})==4,'isolated_parties')
    for card in cards.values():
        p.endpoint(card)


class Counter:
    """Single local receiver. No gateway to any external business system."""
    def __init__(self,api,home,role,cards,pin,party,settings):
        j,po,f,self.route=api
        local_parties(cards)
        self.a=f.Identity(home,role,cards,0,pin)
        from .freight_refund import Receiver
        self.receiver=x=Receiver(home,self.a)
        if role=='bank':
            x.initialize(settings['opening'],settings['valid_to'])
            x.activate()
        else:
            require(party.peers['buyer']==cards['buyer'] and party.role==role,'different_customer')
            facts=party.production
            end=facts['valid_to']
            require(party.answer['value']['record']==facts,'changed_stock')
            if role=='printer':
                x.initialize(facts['available'],end,party.answer)
            else:
                require(role=='carrier' and party.audit[-1]['event']=='priced','no_signed_tariff')
                x.initialize(settings['places'],end,party.answer)
                x.activate(party.audit[-1]['response'])
                self.service=dict(facts,**settings['zone'])
        self.a.read(role,'receiver_policy',x.snapshot()['config']['policy'])

    def serve(self,method,q):
        x=self.receiver
        if method=='account_read':
            from . import funds
            return funds.statement(x,q)
        if method=='refund_status':
            return x.original_credit(q)
        if method=='post':
            return x.apply(q)
        if method=='lookup':
            return x.lookup(q)
        if method=='funds':
            return self.route.clearance(x,q['prior']['grant'],q['prior'],q['query'])
        if method=='terms':
            return self.route.carrier(x,**q,record=self.service)
        require(method=='quote','unknown_request')
        return self.route.carrier(x,**q)


class Checkout:
    """One Home job. Only a new on-screen decision authorizes a sequence of local mock actions."""
    def __init__(self,desk,job,api,settings):
        self.j,self.po,self.f,self.r=api
        self.d=desk
        self.turn=job['turn']
        self.home=desk.home
        self.tick=settings['tick']
        self.round=settings['round']
        self.scope=None
        cards=dict(settings['cards'],buyer=self.home.domains.card())
        local_parties(cards)
        require(all(job['ads'][k]['value']['endpoint']==cards[v] for k,v in DIRECTIONS.items()),'not_local')
        self.a=self.f.Identity(self.home,'buyer',cards,0,settings['action_pin'])
        if self.tick:
            self.a.advance(self.tick)
        from .freight_refund import Recovery
        self.recovery=Recovery(self.home,self.a,None if desk.cold else desk.engine)
        self.home.training_estimate=self.recovery
        desk.log('local_parties',cards=cards,round=self.round,tick=self.tick,
                 authority=self.recovery.route_authority,training=True)
        if not desk.cold:
            require(job['history'] and job['state']=='ANSWER_SAVED' and job==desk.engine.job
                    and not job.get('checkout') and not job.get('reroute'),'current_estimate')
            self.lineage(job)
            self.scope=self.po.applicable(job,self.a)
            require(self.scope['print_minor']+self.scope['delivery_minor']<=job['request']['budget_minor']
                    <=settings['ceiling'],'training_limit')
            if not desk.open:
                require(desk.exchange('participants',cards)==digest(cards),'local_setup')

    @staticmethod
    def selected(job,entry):
        # Even a genuine signed historical offer needs the current dependency chain.
        Desk.past(job,entry,entry['result']['sequence']-1)
        require(entry['receipt']==job['current']==job['receipt_sha256']==job['history'][-1]['receipt']
                and entry['work']['intent']['value']['request']==job['request']
                and entry['work']['documents'][0]['value']['stock']==(digest(job['stock']) if job['stock'] else None),
                'obsolete_selection')

    def lineage(self,job):
        history=job['history']
        last=history[-1]
        for i,t in enumerate(history):
            self.d.past(job,t,i)
            q=t['work']['intent']['value']
            earlier=history[i-1] if i else None
            require(q['previous']==(earlier['receipt'] if earlier else None)
                and q['prior_print']==(digest(earlier['work']['documents'][0]) if earlier else None)
                and q['selection']==digest(t['work']['selection']),'intent_lineage')
        self.selected(job,last)
        top=last['work']['documents'][0]['value']
        require(top['stock']==(digest(job['stock']) if job['stock'] else None)
                and top['version']==len(history) and top['training'] and top['all_in'],'current_print_facts')
        if job['stock']:
            note=job['stock']['value']
            require(any(digest(r['work']['documents'][0])==note['supersedes'] for r in history[:-1])
                and top['record']==note['record'],'unlinked_withdrawal')

    def current(self):
        return self.home.prior_job(self.turn,'personal')

    def command(self,operation,**kw):
        jb=self.current()
        body=dict(step='commerce',operation=operation,turn=self.turn,case=jb['id'],**kw)
        result=self.home.command(dict(action='estimate',value=body),None)
        after=self.current()
        self.d.log('commerce',operation=operation,request=body,response=result,state=after['state'],
                   before=digest(jb),after=digest(after),at=self.a.now(),summary=after.get('summary'))
        return result

    def effect(self,kind,successor=False):
        require(not self.d.training['observation_only'],'observation_only')
        prefix='route_' if successor else ''
        prepared=self.command(prefix+'prepare',kind=kind)
        args={}
        if kind in (self.j.DEBIT,self.j.PAY):
            from . import funds
            query=funds.begin(self.a,prepared['body'])
            args['account']=self.call('bank','account_read',query)
        wire=self.command(prefix+'release',kind=kind,**args)
        book=self.current()['reroute' if successor else 'checkout']
        row=book['journal'][kind]
        require(row['state']=='UNKNOWN' and row['sha256']==digest(wire) and
                kind in book['sends'] and not book['queue'],'journal_before_send')
        self.d.log('handoff',journal=row,successor=successor,sends=book['sends'],queue=book['queue'])
        receipt=self.call(self.j.TARGET[kind],'post',wire)
        if receipt is None:
            self.d.log('missing_reply',operation=row['operation'],wire=row['sha256'],state='UNKNOWN')
            return False
        self.command(prefix+'ack',kind=kind,receipt=receipt)
        return True

    def call(self,who,method,packet):
        require(who in ('carrier','bank','printer'),'local_receiver')
        return self.d.exchange('local',dict(who=who,method=method,packet=packet))

    def reconcile(self,book,successor=False):
        prefix='route_' if successor else ''
        for kind in book['sends']:
            if kind in book.get('verified',{}):
                continue
            qry=self.command(prefix+'lookup',kind=kind)
            answer=self.call(self.j.TARGET[kind],'lookup',qry)
            self.command(prefix+'answer',status=answer,**({'kind':kind} if successor else {}))

    def grant(self,job):
        if self.scope and not job.get('checkout') and not self.d.cold:
            scope=self.scope
            until=min(scope['until'],job['history'][-1]['result']['valid_from']+3600)
            if (not self.d.authorized() and self.d.open) or job.get('stop') or job['state']!='ANSWER_SAVED' or (
                    job['current']!=scope['estimate'] or self.a.now()>=until):
                return None
            return dict(estimate=scope['estimate'],scope=digest(scope),expires=until,
                        bank=scope['bank'],printer=scope['printer'],carrier=scope['carrier'])
        if job['state']=='ROUTE_REVIEW':
            rt=job['reroute']
            end=min(rt['result']['until'],rt['docs']['quote']['value']['at']+3600)
            return dict(estimate=rt['estimate'],scope=digest(rt['scope']),expires=end,
                        bank=rt['scope']['bank'],carrier=rt['scope']['carrier'])

    def view(self,job):
        book=job['checkout']
        rt=job.get('reroute',{})
        rows=book['journal']
        originals={}
        for k,row in [*rows.items(),*rt.get('journal',{}).items()]:
            if 'receipt' in row:
                receipt=row['receipt']
                if k in (self.j.ORDER,self.j.DEBIT):
                    self.j.check_receipt(self.a,row['body'],receipt)
                else:
                    self.f.check(self.a,row['body'],receipt)
                originals[row['operation']]=dict(kind=k,id=receipt['value']['id'],sha256=digest(receipt),
                    effect=receipt['value']['effect'])
        if rt.get('result'):
            require(job['current']==job['receipt_sha256']==rt['estimate']==digest(rt['result'])
                    and rt['result']['documents']==digest(rt['docs']) and
                    rt['result']['predecessor']==job['history'][-1]['receipt'],'route_history')
            quote=self.a.read('carrier','route_quote',rt['docs']['quote'])
            require(quote['total_minor']==rt['result']['authorize_only'] and
                    quote['request']==digest(rt['docs']['shipment']),'wrong_route_receipt')
        return dict(state=job['state'],summary=job.get('summary'),round=self.round,
                    interim=any(row['state']=='NOT_FOUND' for row in book['requests']),
                    current=rt.get('estimate'),route=rt.get('result'),originals=originals,
                    prior=book['scope']['address'],requested=book.get('requested'),
                    expires=book['approvals']['delivery']['value']['expires'],logical=self.a.now(),
                    grant=self.grant(job))

    def attest(self,event,decisions):
        record=self.a.sign('screen',source='offline test buyer visible control',event=event,
                           actor='simulated_owner',decisions=list(map(digest,decisions)))
        self.d.log('operator_binding',record=record)

    def handle(self,job,value):
        require(not self.d.training['observation_only'],'observation_only')
        key=value['choice']
        j=self.j
        event=dict(control=value,case=job['id'],state=job['state'],grant=self.grant(job))
        self.d.log('training_control',event=event)
        require(not self.d.session_closed and not job.get('stop') and job==self.current(),'inactive_order')
        if key in ('approve_lines','approve_route'):
            grant=event['grant']
            require(grant and value['shown']==digest(grant) and self.a.now()<grant['expires']
                    and grant['estimate']==job['current'],'scope_changed')
        if key=='approve_lines':
            require(not self.d.cold and self.scope and self.scope==self.po.applicable(job,self.a),'not_first_purchase')
            self.lineage(job)
            if self.d.open:
                self.d.check(job)
                require(self.d.authorized() and self.d.exchange('participants',self.a.cards)==digest(self.a.cards),
                        'local_setup')
            scope=self.command('review',estimate=job['current'])
            require(scope==self.scope,'different_estimate')
            decisions=[]
            for k in ('print','delivery'):
                decisions.append(self.command('approve',choice=dict(line=k,confirm=True,estimate=job['current'],
                    scope=digest(self.po.line(scope,k)),expires=grant['expires'])))
            self.attest(event,decisions)
            if self.effect(j.DEBIT):
                self.effect(j.ORDER)
            return
        require(self.d.cold,'restart_required')
        if key=='address':
            require(self.round==1 and job['state']=='UNRESOLVED','not_first_return')
            self.command('address',address=value['address'])
            return
        if key=='original':
            require(job['state']=='RECONCILE_ONLY','not_pending')
            self.reconcile(job['checkout'])
            return
        if key=='route_price':
            self.command('consider')
            first=self.command('route_start',receiving=job['details']['receiving'])
            funds=self.call('bank','funds',first)
            basis=dict(first,balance=funds)
            terms=self.call('carrier','terms',basis)
            shipment=self.command('route_ship',terms=terms,balance=funds)
            quote=self.call('carrier','quote',dict(basis,terms=terms,shipment=shipment))
            self.command('route_offer',quote=quote)
            return
        if key=='approve_route':
            require(self.round==1 and job['state']=='ROUTE_REVIEW','not_current_offer')
            decision=self.command('route_decide',choice=dict(estimate=grant['estimate'],scope=grant['scope'],
                        expires=grant['expires'],confirm=True))
            self.attest(event,[decision])
            if self.effect(j.PAY,True):
                self.effect(j.BOOK,True)
            return
        require(key=='original_route' and self.round==2 and job['state']=='ROUTE_UNKNOWN','status_only')
        self.reconcile(job['reroute'],True)
