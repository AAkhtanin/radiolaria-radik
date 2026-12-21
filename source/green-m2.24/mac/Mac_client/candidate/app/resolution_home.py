"""One isolated ordinary Home. Signed supplier documents travel over private pipes."""
from .local_quote import LocalQuote
from . import teaching_review
from .home_open import g,raw,sha
from . import home_open as api, home_terms, public_documents as p, common_home
from .home_open import (DIRECTIONS, est, roles, wire, c, route, profile, catalogue,
                        digest, require, check, time, uuid, READ)



def admitted(build):
    review=g.build_facts(build)[1]
    require(common_home.profile(build)=='ordinary' and review.get('h11_resolution') and
            review.get('h11_advisory')=='green.h11.readiness.1' and not review['model_or_effect_execution_allowed'],
            'resolution_profile')
    return review['h11_resolution']


class Terms(api.Provider):
    def __init__(self,home,root,settings,role,build):
        self.role=role
        self.root=root
        self.build=build
        self.home=home
        self.store=home.folder/'domain-visitor'
        self.direction=next(k for k,v in DIRECTIONS.items() if v==role)
        admitted(build)
        self.terms=settings['record']
        self.sessions={}
        self.prices={}
        self.successor=settings.get('successor')
        self.card=home.domains.card()
        descriptor=dict(package_sha256=digest(self.terms),input=wire.INPUT,result=wire.RESULT[self.direction],
                        reserve=None,label='Read-only estimate terms',minimum=1,maximum=1,default=1)
        now=est.now()
        body=dict(capability=p.DOMAIN_CAPABILITY,policy=digest(dict(role=role,reads=True,until=now+3600)),
            owner=settings['owner'],endpoint=self.card,terms=[wire.TAG,*settings['aliases']],revision=settings['revision'],
            issued=now,until=now+3600,descriptor=descriptor)
        self.ad=p.sign(self.store,'owner.public_listing',body)
        wire.listing(self.ad,self.direction)


class Order(api.Desk):
    def __init__(self,home,build,project,root,settings,exchange,callbacks,cold):
        admitted(build)
        require(home.domains.build is build and not hasattr(home,'estimate_desk')
                and not home.setting('directory') and not home.lookup_policy,'local_only')
        self.home,self.build,self.project,self.root=home,build,project,root
        self.exchange,self.training,self.callbacks=exchange,settings,callbacks
        self.slot=api.schedule(settings['requested_date'])
        self.session=uuid.uuid4().hex
        self.session_closed=self.open=False
        self.cold=cold
        self.engine=self.checkout=None
        self.identity,self.card=home.domains.owner(),home.domains.card()
        self.store=home.folder/'domain-visitor'
        self.trust=settings['trust']
        self.ads=settings['ads']
        self.directory=dict(ads=digest(self.ads),source=self.trust)
        require(self.ledger()==0 and len(home.snapshot()['jobs'])==int(cold),'one_case')
        home.estimate_desk=self

    def attach(self,job):
        require(not self.checkout,'duplicate_checkout')
        self.checkout=api.Checkout(self,job,api.recovery_api(self.callbacks),self.training)

    def check(self,j):
        grant=p.verify(self.card,'estimate.read',j['read_grant'])
        require(not self.cold and grant['identity']==self.identity and grant['case']==j['id']
            and grant['directory']==digest(dict(ads=digest(self.ads),source=self.trust))
            and grant['scope']==READ and grant['until']>est.now() and not self.session_closed
            and grant['message']==digest(roles.question(self.home.turn(j['turn'])['text']))
            and grant['details']==digest(self.slot) and j['clarification']==self.slot,'expired_terms')
        for k,ad in self.ads.items():
            require(wire.listing(ad,k)['endpoint']==self.engine.peers[DIRECTIONS[k]],'wrong_issuer')

    def ask(self,role,op,query):
        e=self.engine
        self.check(e.job)
        direction=next(k for k,v in DIRECTIONS.items() if v==role)
        ad=self.ads[direction]
        req=wire.query(self.store,self.card,ad,direction,digest(query))
        req['query']=query
        if op=='PRICE':
            req['price_scope']=e.job['active']['price_scope']
        result=self.exchange('terms',dict(role=role,op=op,request=req))
        span=dict(request=digest(req),answer=digest(result))
        self.log('signed_exchange',party=role,span=span)
        return result['document']


    read=LocalQuote.read
    existing=LocalQuote.existing
    evaluate=LocalQuote.evaluate

    def open_request(self,value):
        require(not self.cold and self.engine is None and not self.home.snapshot()['turns'],'fresh_only')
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
        question=roles.question(msg['text'])
        grant=self.seal('read',dict(identity=self.identity,case=key,directory=digest(self.directory),
            scope=READ,profile='structured.local.1',message=digest(question),details=digest(self.slot),
            until=min(self.home.domains.lease(),est.now()+3600)))
        home_terms.commit(self.home,j,read_grant=grant)
        self.log('signed_read_scope',case=key,grant=grant,slot=self.slot,card=self.card,request=msg)
        self.discover(j,msg,proposal)
        require(self.engine,'unsupported_request')
        self.read(j)
        self.complete(j)
        self.existing(j)
        return self.finish_request(j)

    def finish_request(self,j):
        self.evaluate(j)
        require(j.get('review'),'missing_decision')
        self.admit(j)
        return j

    def endpoint(self):
        return self.engine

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

        ads=self.ads
        require(set(ads)==set(DIRECTIONS),'missing_terms')
        span=dict(kind='signed_local_inputs',offers=digest(ads))
        for direction,ad in ads.items():
            require(wire.listing(ad,direction)['endpoint']==self.training['cards'][DIRECTIONS[direction]],'wrong_owner')
        cards={DIRECTIONS[k]:ad['value']['endpoint'] for k,ad in ads.items()}
        self.ads=ads
        self.log('discovery',span=span,ads=ads)
        home_terms.commit(self.home,j,discovery=span,ads=ads)
        self.engine=est.Estimate(self.home,self.build,dict(cards,buyer=self.card))
        self.home.training_estimate=self.endpoint()
        self.engine.job=j

        self.engine.save('NEEDS_DETAILS',clarification=self.slot,proposal=proposal,request=goal)
        self.log('interpreted',case=j['id'],proposal=proposal,details=self.slot)


class Inquiry(Order,LocalQuote):
    """One ordinary, source-admitted catalogue request without commerce."""

    attach=LocalQuote.attach

    def __init__(self,home,build,project,root,settings,exchange):
        require(g.build_facts(build)[1].get('catalogue_review')=='green.ordinary.catalogue.1'
                and home.domains.profile=='ordinary' and not hasattr(home,'training_estimate'),
                'catalogue_admission')
        super().__init__(home,build,project,root,settings,exchange,None,False)
        self.internal=False
        home.training_estimate=self

    def endpoint(self):
        return self

    def freeze(self,j):
        self.check(j)
        claim=self.claim(j)
        require(claim['origin']=='catalogue' and claim['purpose']=='revalidate'
                and claim['revision']==1 and est.now()<claim['until'],'catalogue_only')
        policy=teaching_review.verifier(self)
        notice=self.seal('review_request',dict(case=j['id'],turn=j['turn'],build=self.build.identity,
            fingerprint=check.fingerprint(claim),scope=policy.PURPOSE,reviewer=policy.REVIEWER,
            entry=digest(j['origin_entry']),read=digest(j['read_grant']),message=digest(self.home.turn(j['turn'])),
            **({} if policy is check else dict(session=check.fingerprint(self.window.session_proof)))))
        self.engine.save('REVIEW_PENDING',claim=claim,review_request=notice,
            statement='Waiting for independent review of this catalogue source for this case. '
                      'No estimate, order or payment. Expired evidence requires a fresh review.')
        self.log('source_frozen',claim=claim,notice=notice)
        self.exchange('freeze',dict(claim,profile=dict(claim['profile'])))

    @staticmethod
    def pending_history(home,turn):
        """Verify provenance only. Cold history never attaches an active desk."""
        j=home.prior_job(turn,'personal')
        require(j and j['turn']==turn and j['state']=='REVIEW_PENDING' and not j.get('review')
                and not j.get('technical') and not j.get('current') and not j['history']
                and not j.get('checkout') and not j.get('stop'),'not_pending')
        card=home.domains.card()
        row=p.verify(card,'estimate.review_request',j['review_request'])
        claim=j['claim']
        policy=teaching_review.policy(home.domains.build)
        require(row['issuer']==card['signer'] and row['scope']==policy.PURPOSE and row['reviewer']==policy.REVIEWER
                and row['case']==claim['case']==j['id']==digest(dict(turn=turn,actor='personal'))
                and row['turn']==claim['turn']==turn and row['build']==claim['build']==home.domains.build.identity
                and row['entry']==claim['anchor']==digest(j['origin_entry'])
                and row['read']==digest(j['read_grant']) and row['message']==digest(home.turn(turn))
                and row['fingerprint']==check.fingerprint(claim),'changed_review_request')
        return dict(case=j['id'],turn=turn,fingerprint=row['fingerprint'])

    def current_request(self,j):
        self.engine.live()
        self.check(j)
        require(check.canonical(self.claim(j))==check.canonical(j['claim'])
                and est.now()<j['claim']['until'],'changed_proposal')
        if j.get('technical'):
            teaching_review.verifier(self).authorize(j['claim'],j['technical'],self.build.identity,mode='open-home')

    def act(self,step,**params):
        if step in ('examine','admit','continue','shipping','finish'):
            self.current_request(self.engine.job)
        return super().act(step,**params)

    def finish_request(self,j):
        self.current_request(j)
        ticket=self.pending_history(self.home,j['turn'])
        self.evaluate(j)
        if j['state']=='REVIEW_PENDING':
            self.current_request(j)
            return dict(state=j['state'],ticket=ticket,statement=j['statement'])
        require(j['state']=='ADMISSION_REQUIRED' and j.get('review'),'no_exam')
        return dict(state=j['state'],admission=dict(case=j['id'],claim=digest(j['claim']),
                    exam=j['active']['exam'],module=j['review']['module']))

    def command(self,value):
        with self.home.commands:
            if self.internal:
                return self.engine.command(value)
            p.shape(value,'step details')
            step,data=value['step'],value['details']
            require(not self.session_closed and self.ledger()==0,'closed')
            if step=='catalogue_request':
                require(not self.engine and time.time()<self.slot['deadline']-39600,'unavailable')
                return self.open_request(data)
            require(self.engine and step in ('catalogue_review','catalogue_admit'),'estimate_read_only')
            j=self.engine.job
            if step=='catalogue_review':
                require(data==self.pending_history(self.home,j['turn']),'claim_choice')
                return self.finish_request(j)
            self.current_request(j)
            require(j['state']=='ADMISSION_REQUIRED' and data==dict(case=j['id'],claim=digest(j['claim']),
                    exam=j['active']['exam'],module=j['review']['module']),'exact_exam_only')
            self.admit(j)
            return j['history'][-1]
