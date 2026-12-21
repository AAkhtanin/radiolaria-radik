"""Single controlled catalogue inquiry. No conversation owner, inference or checkout."""
from . import home_open as api, home_terms, public_documents as p, common_home
from .home_open import (DIRECTIONS, est, roles, wire, c, route, profile, catalogue,
                        digest, require, check, time, uuid, READ)


class LocalQuote(api.Desk):
    def __init__(self,home,build,project,root,settings,exchange):
        require(common_home.profile(build)=='estimate' and home.domains.build is build
                and not hasattr(home,'estimate_desk') and not home.snapshot()['jobs']
                and not home.snapshot()['turns'] and not home.setting('directory'),'local_estimate_only')
        self.home,self.build,self.project,self.root=home,build,project,root
        self.exchange=exchange
        self.directory=settings['directory']
        self.trust=settings['trust']
        self.training=settings
        self.slot=api.schedule(settings['requested_date'])
        self.session=uuid.uuid4().hex
        self.session_closed=False
        self.identity=home.domains.owner()
        self.card=home.domains.card()
        self.engine=None
        self.checkout=None
        self.cold=False
        self.internal=False
        home.estimate_desk=self
        require(self.ledger()==0,'fresh_only')

    def act(self,step,**params):
        require(not self.internal and step in ('clarify','documents','revalidate','examine',
                    'admit','continue','shipping','finish'),'estimate_read_only')
        self.internal=True
        try:
            return super().act(step,**params)
        finally:
            self.internal=False

    def command(self,value):
        p.shape(value,'choice details')
        decision=value['choice']
        details=value['details']
        require(not self.session_closed and self.ledger()==0,'closed')
        if decision=='REQUEST_ESTIMATE':
            require(self.engine is None and time.time()<self.slot['deadline']-39600,'unavailable')
            return self.open_request(details)
        require(self.engine is not None,'no_estimate')
        j=self.engine.job
        self.engine.live()
        self.check(j)
        if decision=='REVIEW_CATALOGUE_SOURCE':
            require(j['state']=='SOURCE_AVAILABLE' and details==digest(j['catalogue']),'source_choice')
            self.existing(j)
            return j['claim']
        if decision=='EXAMINE_REVIEWED_SOURCE':
            require(j['state']=='REVIEW_PENDING' and details==digest(j['claim']),'claim_choice')
            self.evaluate(j)
            return dict(state=j['state'],review=dict(j['review'],exam=j['active']['exam']))
        require(decision=='ADMIT_FOR_THIS_ESTIMATE' and j['state']=='ADMISSION_REQUIRED'
                and details==dict(case=j['id'],claim=digest(j['claim']),exam=j['active']['exam'],
                                  module=j['review']['module']),'exact_exam_only')
        self.admit(j)
        return j['history'][-1]

    def attach(self,job):
        require(job['current']==job['history'][-1]['receipt'] and not job.get('checkout'),'history_only')
        self.session_closed=True

    def open_request(self,value):
        p.shape(value,'message fields slot scope')
        require(value['slot']==self.slot and value['scope']==READ,'exact_terms')
        turn,created=self.home.submit(value['message'])
        require(created,'duplicate')
        msg=self.home.turn(turn)
        proposal=roles.interpret(dict(value['fields'],work=turn),msg)
        require(proposal['choice']=='service_terms','unsupported_terms')
        key=digest(dict(turn=turn,actor='personal'))
        j=dict(id=key,turn=turn,actor='personal',state='STRUCTURED_LOCAL_REQUEST',
               origin='synthetic_structured_buyer',fields=value['fields'],accepted_intent=proposal,
               statement='Training estimate only',task='case:'+key)
        self.home.save_job(j,new=True)
        self.home.command(dict(action='trust',value=dict(card=self.directory,minutes=60)),None)
        question=roles.question(msg['text'])
        grant=self.seal('read',dict(identity=self.identity,case=key,directory=digest(self.directory),
            scope=READ,profile='structured.local.1',message=digest(question),details=digest(self.slot),
            until=min(self.home.domains.lease(),est.now()+3600)))
        home_terms.commit(self.home,j,read_grant=grant)
        self.log('signed_read_scope',case=key,grant=grant,slot=self.slot,card=self.card,request=msg)
        self.discover(j,msg,proposal)
        if not self.engine:
            self.session_closed=True
            return dict(state=j['state'])
        self.read(j)
        self.complete(j)
        return dict(state=j['state'],selection=digest(j['catalogue']))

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

        self.engine.save('NEEDS_DETAILS',clarification=self.slot,proposal=proposal,request=goal)
        self.log('interpreted',case=j['id'],proposal=proposal,details=self.slot)

    def read(self,j):
        message=self.home.turn(j['turn'])
        require(roles.interpret(dict(j['fields'],work=j['turn']),message)==j['accepted_intent']==j['proposal']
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

    def existing(self,j):
        from . import estimate_work as work
        e=self.engine
        chosen=catalogue(self.exchange('catalogue',profile()),self.trust)
        require(chosen['status']=='HIT' and chosen==j['catalogue'] and not j['history'],'catalogue_changed')
        scope=e.issue('revalidate',dict(task=j['active']['task'],binding=digest(e.binding()),
                     scope=est.SCOPE,mode='reuse',limit=0),e.until)
        e.save('NEEDS_REVALIDATION',
               origin_entry=chosen['entry'],exams=[],ordinal=1)
        self.act('revalidate',decision=scope)
        self.log('bounded_scope',decision=scope,need=work.plain(e.stack.need))
        self.freeze(j)

    def evaluate(self,j):
        claim=self.claim(j)
        require(claim==j['claim'],'changed_proposal')
        trusted=self.exchange('review',claim)
        if trusted is None:
            return
        proof=trusted['proof']
        from . import teaching_review
        teaching_review.verifier(self).authorize(claim,proof,self.build.identity,mode='open-home')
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
