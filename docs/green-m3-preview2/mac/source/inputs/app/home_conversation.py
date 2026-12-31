"""Drive a user-selected informational turn through the ordinary Green child."""
import base64
import http.client
import json
import time
from . import home_session as session, home_routing, home_supplier_authoring as authoring

from config import pilot_genesis as g
from .home_owner_work import Owner, selected_model, valid_window
from . import public_documents as p


class Conversation:
    def __init__(self,cockpit):
        self.cockpit=cockpit
        self.owner=Owner(cockpit.project,cockpit.approved_build)
        self.job=None
        self.draft=None
        self.readers=[]

        self.account=None
        self.provider_checked=None
        self.connection_issue=None
        self.stopping=False

    def check_account(self,login=False):
        from .plan_auth import PlanAuthError
        public_codes=set("""
            AUTHORIZATION_REQUIRED OWNER_REAUTHORIZATION_REQUIRED EXPLICIT_OWNER_RECOVERY_REQUIRED
            AUTH_NETWORK_FAILURE AUTH_TOTAL_DEADLINE JWKS_UNAVAILABLE DISCOVERY_PROFILE_MISMATCH
            CONNECTION_BUSY AUTH_REDIRECT_REFUSED PRIVATE_STORE_FAILURE AUTH_CLEANUP_UNCERTAIN
            OWNER_AUTHORIZATION_DENIED OWNER_AUTHORIZATION_FAILED OWN_PLAN_GRANT_VERIFIED
            OWNER_AUTHORIZATION_TIMED_OUT CALLBACK_TRANSPORT_FAILURE CALLBACK_ISSUER_MISMATCH
            CALLBACK_CLEANUP_UNCERTAIN CALLBACK_INVALID CALLBACK_STATE_MISMATCH CALLBACK_CLIENT_MISMATCH
            JWT_VERIFICATION_FAILED IDENTITY_SCOPES_MISSING GRANTED_SCOPES_INVALID TOKEN_EXPIRY_INVALID
            TOKEN_RESPONSE_TIME_INVALID AUTH_JSON_INVALID AUTH_RESPONSE_BOUND REFRESH_UNCERTAIN
            REGISTRATION_BINDING_UNCERTAIN HOST_BINDING_MISMATCH SYSTEM_BROWSER_OPEN_FAILED
        """.split())
        phase=None
        http=None
        try:
            self.account=session.probe(self.cockpit,login)
        except PlanAuthError as exc:
            # Only finite public codes. Never propagate the exception or provider content.
            self.account=dict(verified=False,status=exc.code if exc.code in public_codes else 'PLAN_CHECK_FAILED',until=None)
            if exc.operation in ('authorize','callback','exchange','discovery','jwks','grant','jwt','store'):
                phase=exc.operation
            if type(exc.http_status) is int and 100<=exc.http_status<=599:
                http=exc.http_status
        except Exception as exc:
            code='CHECK_UNAVAILABLE'
            if type(exc) is ValueError and exc.args==('pilot_current_grant_not_eligible',):
                code='PLAN_NOT_ELIGIBLE'
            elif isinstance(exc,ImportError):
                code='DEPENDENCY_UNAVAILABLE'
            elif isinstance(exc,PermissionError):
                code='LOCAL_ACCESS_REFUSED'
            self.account=dict(verified=False,status=code,until=None)
        ok=self.account['verified']
        status=self.account['status']
        code=status if status in public_codes or status in (
            'CHECK_UNAVAILABLE','PLAN_NOT_ELIGIBLE','DEPENDENCY_UNAVAILABLE','LOCAL_ACCESS_REFUSED') else 'PLAN_CHECK_FAILED'
        if not ok and code=='OWN_PLAN_GRANT_VERIFIED':
            code='PLAN_NOT_ELIGIBLE'
        observation=dict(code=code,phase=phase,http=http,login=login,verified=ok)
        if ok:
            self.connection_issue=None
        elif login or self.connection_issue is None or not self.connection_issue['login']:
            self.connection_issue=observation
        if hasattr(self.cockpit,'open_desk'):
            self.cockpit.open_desk.log('connection_check',**observation)
        return ok

    def enable(self,value):
        p.shape(value,'minutes attempts purpose previous owner model window')
        p.require(valid_window(value['window']) and value['model']==selected_model()[0],'home_work_scope')
        app=self.cockpit
        old=self.owner.public()
        p.require(value['previous']==(old and old['id']) and not (old and old['active']),
                  'home_changed_permission')
        p.require(self.check_account(),'home_account_required')
        info=session.status(self)
        p.require(info['code']=='ALLOW' and info['owner']['owner']==value['owner'],
                  'home_work_not_available')
        from config import pilot_installation
        with pilot_installation.administrative_lock(app.project):
            genesis=json.loads(g.read(app.project,g.GENESIS))
            selected=pilot_installation.current(app.project,genesis)
            self.owner.enable(value['minutes'],value['attempts'],value['purpose'],
                identity=info['owner'],model=value['model'],window=value['window'],connection=self.account['connection'],policy_ref=selected['policy_ref'])

    def ready(self):
        held=self.owner.public()
        if not (held and held['active'] and self.check_account()):
            return False
        decision=self.owner.held[0]
        return ((decision['model'],decision['settings_sha256'])==selected_model() and
                decision['owner']==self.cockpit.home.setting('owner') and
                self.account['connection']==decision['connection'])

    def submit(self,value,*,draft):
        thread=None
        if type(value) is dict and 'thread' in value:
            value=dict(value)
            thread=value.pop('thread')
            p.require(type(thread) is str,'personal_thread_required')
        value=dict(value)
        scope=value.pop('scope',None)
        p.shape(value,'text files submission_id share')
        home=self.cockpit.home
        held=self.owner.public()
        if scope is not None:
            p.shape(scope,'owner conversation thread previous permission model window')
            p.require(valid_window(scope['window']) and scope['model']==selected_model()[0]
                      and scope['thread']==thread,'home_work_scope')
            p.require(draft or (self.job is None and held and held['active']
                      and session.status(self)['code']=='READY'),'home_send_requires_active_permission')
            p.require(scope['permission']==(held['id'] if held and held['active'] and not draft else None),
                      'public_work_permission_changed')
        files=value['files']
        share=p.digest(files) if files and not draft else None
        # In the browser consent covers one installation, question, parent,
        # work permission, submission and exact attachment list. Old unthreaded
        # callers (including service authoring) retain their existing wire format.
        expected=share
        if share is not None:
            p.require(thread is None or scope is not None,'home_attachment_permission')
            if scope is not None:
                expected=p.digest([scope,value['submission_id'],value['text'],files])
        p.require(value['share']==expected,'home_attachment_permission')
        job=dict(state='WAITING_FOR_PERMISSION',opened_ns=time.time_ns(),draft=draft,share=share)
        if scope is not None:
            job['home_context']=dict(scope)
        p.require(draft or self.job is None,'public_finish_current_work')
        turn,fresh=home.submit({k:v for k,v in value.items() if k!='share'},thread=thread,
                               scope=scope,personal_job=job)
        if not fresh:
            return
        if not draft and not self.job:
            self.ask(dict(turn=turn,actor='personal'))

    def resume(self,value):
        value=dict(value)
        scope=value.pop('scope',None)
        p.shape(value,'turn actor share')
        home=self.cockpit.home
        turn=home.turn(value['turn'])
        job=home.prior_job(value['turn'],value['actor'])
        p.require(job and job['state'] in session.WAIT and self.job is None,'home_resume_state')
        files=turn.get('files')
        expected=p.digest(files) if files else None
        if scope is not None:
            held=self.owner.public()
            p.require(type(scope) is dict and valid_window(scope.get('window'))
                      and held and held['active'] and session.status(self)['code']=='READY'
                      and scope==dict(window=scope['window'],model=selected_model()[0],owner=turn['owner'],conversation=turn['conversation'],
                                  thread=turn.get('thread'),turn=value['turn'],actor=value['actor'],
                                  permission=held['id'] if held and held['active'] else None),
                      'home_resume_scope_changed')
            if files:
                expected=p.digest([scope,expected])
        elif turn.get('thread') and files:
            raise ValueError('home_attachment_permission')
        p.require(value['share']==expected,'home_attachment_permission')
        if scope is not None:
            job['home_context']=dict(scope)
        job.update(draft=False,share=p.digest(files) if files else None)
        home.save_job(job)
        self.ask(dict(turn=value['turn'],actor=value['actor']))

    def resolve(self,value):
        p.shape(value,'turn choice statement')
        home=self.cockpit.home
        job=home.prior_job(value['turn'],'personal')
        p.require(job and job['state']=='INTENT_REQUIRED' and self.job is None,'home_intent_not_open')
        text=value['statement']
        if value['choice']=='verify':
            p.require(type(text) is str and text.strip()==text and text and len(text.encode())<=4096
                      and '\x00' not in text and '\r' not in text,'home_verify_statement_required')
        else:
            p.require(value['choice']=='information' and job['intent']=='clarify' and text is None,
                      'home_intent_requires_claim')
        from . import home_terms
        home_terms.commit(home,job,state='WAITING_FOR_PERMISSION',resolution=value)
        self.ask(dict(turn=value['turn'],actor='personal'))

    def ask(self,value):
        p.shape(value,'turn actor')
        app=self.cockpit
        turn=app.home.turn(value['turn'])
        actor=value['actor']
        p.require(actor=='personal' or actor==app.shared_world.role and actor in ('customer','pizzeria','bank'),
                  'public_current_actor_required')
        p.require(self.job is None and app.shift_grant is None,'public_finish_current_work')
        prior=app.home.prior_job(value['turn'],actor)
        if prior and (prior['state'] not in session.WAIT or prior.get('draft')):
            return
        job=prior or dict(id=p.digest(dict(turn=value['turn'],actor=actor)),turn=value['turn'],actor=actor,
                          state='WAITING_FOR_PERMISSION',opened_ns=time.time_ns())
        if not prior:app.home.save_job(job,new=True)
        state=self.owner.public()
        if turn.get('files'):
            p.require(job.get('share')==p.digest(turn['files']),'home_attachment_permission')
        if not (app.project/g.GENESIS).exists():
            return
        ledger=json.loads(g.read(app.project,g.LEDGER))
        if ledger['active_attempt_id'] is not None:
            attempt=next(row for row in ledger['attempts'] if row['attempt_id']==ledger['active_attempt_id'])
            if attempt['outcome'] in ('PENDING','UNKNOWN'):
                job.update(state='WAITING_FOR_RECONCILIATION',reason='prior_delivery_unresolved',prior_attempt=attempt['attempt_id'])
                app.home.save_job(job)
                return
        if not state or not state['active'] or not self.ready():
            job.update(state='WAITING_FOR_PERMISSION')
            app.home.save_job(job)
            return
        job.pop('reason',None)
        if actor!='personal':
            p.require(state['purpose']=='CURRENT_ROLE_AND_PERSONAL_INFORMATION','public_role_permission_required')
        p.require(app.phase in ('idle','closed') or (app.phase=='starting' and app.live.prompt and
                  app.live.prompt['field']=='command'),'public_finish_current_work')
        if actor=='personal':
            draft=app.home.material(job['turn'])
            message=turn['status']=='HOME_MESSAGE'
            intent=home_routing.intent(turn['text']) if message else 'ordinary'
            resolution=job.get('resolution')
            if intent in ('verify','clarify') and not resolution:
                job.update(state='INTENT_REQUIRED',intent=intent)
                app.home.save_job(job)
                return
            if resolution:
                source=draft['files'][0]
                scope=json.loads(base64.b64decode(source['content'],validate=True))
                scope['intent_resolution']=resolution['choice']
                source['content']=base64.b64encode(p.raw(scope)).decode()
            if resolution and resolution['choice']=='verify':
                draft.update(profile='verify',criterion='Evaluate the supplied claim against the reviewed evidence.',
                             candidate=resolution['statement'])
            else:
                digest=g.digest(base64.b64decode(draft['files'][0]['content'],validate=True))
                draft.update(profile='explain',criterion=home_routing.CRITERION+' Source '+digest if message
                             else 'Answer the owner using the reviewed question and evidence.',candidate=None)
        else:
            p.require(not turn.get('files'),'public_role_uses_current_domain_evidence')
            app.shared_world.command(dict(action='prepare_advice',value=turn['text']))
            case=app.shared_world.advice
            job['case']=case['case_id']
            draft=dict(goal=case['goal'],profile='explain',criterion=case['criterion'],candidate=None,
                       files=[dict(name='online-role-'+case['case_id']+'.txt',
                                   content=base64.b64encode(case['document'].encode()).decode())])
        subject=dict(owner=turn['owner'],installation=app.home.supplier.installation(),
                     conversation=turn['conversation'],turn=job['turn'],actor=actor,
                     domain='personal_home' if actor=='personal' else 'shared_world',
                     role_case=job.get('case'),decision=state['id'])
        job.update(state='PREPARING',decision=state['id'],subject=subject)
        app.home.save_job(job)
        self.launch(job,draft)

    def launch(self,job,draft):
        app=self.cockpit
        self.stopping=False
        self.job,self.draft=job,draft
        if app.phase=='closed':
            from .pilot_browser import BrowserBridge
            app.live=BrowserBridge(app.project)
            app.phase='idle'
        if app.phase=='idle':
            app.live.home_owned=True
            app.command('start',{})

    def store(self,state,**fields):
        self.job.update(state=state,**fields)
        self.cockpit.home.save_job(self.job)

    def stop_job(self,reason,invalid=None):
        if self.job.get('actor')=='design_author':
            from . import home_design
            home_design.stop(self.cockpit.home,self.job,reason)
            return
        if self.job.get('actor')=='domain_author':
            authoring.stop(self,self.job,reason,invalid)
            return
        if self.job.get('actor') in ('estimate_role','preference_role'):
            home=self.cockpit.home
            parent=home.prior_job(self.job['turn'],'personal')
            if parent.get('child')==self.job['id'] and not parent.get('stop') and parent['state']=='ROLE_ACTIVE':
                from . import home_terms
                home_terms.commit(home,parent,state='STOPPED',reason='Check original role record. No automatic retry.')
                self.cockpit.open_desk.log('role_stopped',parent=parent['id'],work=self.job['id'])
        self.store('STOPPED_CHECK_ORIGINAL',reason=reason)
        if self.job.get('actor') in ('estimate_role','preference_role'):
            return
        if self.job.get('parent'):
            home=self.cockpit.home
            parent=home.prior_job(self.job['turn'],'personal')
            if parent and parent['id']==self.job['parent']:
                parent.update(state='AUTHOR_STOPPED',reason=reason,child=self.job['id'])
                home.save_job(parent)

    def pump(self):
        if not self.job:
            # Only a fresh user action may start work, including after restart.
            return
        app=self.cockpit
        if self.stopping:
            self.drain_stop(app)
            return
        try:
            self.advance(app)
        except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError,RuntimeError) as error:
            reason=str(error)
            self.stop_job(reason[:140] if reason.isprintable() else type(error).__name__,
                          error if isinstance(error,authoring.UnusableCandidate) else None)
            self.job=self.draft=None

    def drain_stop(self,app):
        live=app.live
        live.drain()
        if app.phase=='closed':
            self.job=self.draft=None
            self.stopping=False
            return
        prompt=live.prompt or {}
        if prompt.get('field')=='confirmation':
            live.confirm(prompt['ordinal'],prompt['review_id'],'back')
        elif prompt.get('field')=='command':
            live.end(prompt['ordinal'])

    def advance(self,app):
        from . import field_owner_advice as advice
        intent=self.job
        live=app.live
        live.drain()
        if live.home_refusals and live.home_refusals != intent.get('refusals'):
            p.require(all(r['feedback']['turn']==intent['turn'] and r['task_id']==r['feedback']['task']
                          for r in live.home_refusals),'home_refusal_turn')
            self.store(intent['state'],refusals=list(live.home_refusals))
        state=intent['state']
        prompt=live.prompt or {}
        d=self.owner.public()
        if state=='REVIEWING' and intent.get('actor')=='domain_author' and prompt.get('field')=='confirmation':
            review=live.review
            if (review and not live.changed_review and review['review_id']==prompt['review_id']
                    and review['goal']==self.draft['goal'] and review['criterion']==self.draft['criterion']
                    and [row['sha256'] for row in review['sources']]==
                    [g.digest(base64.b64decode(row['content'],validate=True)) for row in self.draft['files']]):
                if not intent.get('operation'):
                    self.store(state,operation=review['operation'],review=review['review_id'])
        if state in ('PREPARING','REVIEWING'):
            if not intent.get('parent'):
                original=app.home.turn(intent['turn'])
                subject=intent['subject']
                p.require(subject['owner']==original['owner']==app.home.setting('owner')
                          and subject['conversation']==original['conversation']
                          and subject['installation']==app.home.supplier.installation()
                          and (subject['turn'],subject['actor'],subject['role_case'],subject['decision'])==
                              (intent['turn'],intent['actor'],intent.get('case'),intent['decision']),
                          'public_home_actor_or_case_changed')
                if intent.get('case'):
                    current=app.shared_world.advice
                    p.require(app.shared_world.role==subject['actor'] and current and
                              current['case_id']==subject['role_case'],'public_home_actor_or_case_changed')
            if not d or d['id']!=intent['decision'] or not d['active']:
                self.stop_job('public_owner_permission_required')
                self.stopping=True
                return
        if state=='PREPARING' and prompt.get('field')=='command':
            live.prepare(prompt['ordinal'],self.draft)
            self.store('REVIEWING',ordinal=prompt['ordinal'])
        elif state=='REVIEWING' and prompt.get('field')=='confirmation':
            review=live.review
            p.require(review and not live.changed_review and review['review_id']==prompt['review_id']
                      and review['goal']==self.draft['goal'] and review['criterion']==self.draft['criterion']
                      and review['profile']==self.draft['profile'] and review['candidate']==self.draft['candidate']
                      and [row['sha256'] for row in review['sources']]==
                      [g.digest(base64.b64decode(row['content'],validate=True)) for row in self.draft['files']],
                      'public_home_task_review_changed')
            role_case=intent.get('case')
            inner=advice.approve(app.shared_world,review,app.local_port) if role_case else 'send'
            design=None
            if intent.get('actor') in ('estimate_role','preference_role'):
                design=app.open_desk.guard(intent,review)
            elif intent.get('actor')=='design_author':
                from . import home_design
                design=home_design.guard(app.home,intent,review)
            from .home_owner_work import branch_for
            permit=self.owner.approval(review,intent['turn'],role_case,branch=branch_for(app,intent),design=design)
            self.store('SUBMITTED',operation=review['operation'],review=review['review_id'])
            live.confirm(prompt['ordinal'],review['review_id'],'send',dict(home=permit,inner=inner))
        elif state=='SUBMITTED' and live.outcome and prompt.get('field')=='command':
            accepted=live.outcome
            p.digest_format(accepted['accepted_sha256'])
            p.require(not accepted['historical'] and accepted['goal']==self.draft['goal'] and accepted['task_id'] and
                      accepted['source_digests']==[g.digest(base64.b64decode(f['content'])) for f in self.draft['files']],
                      'public_home_result_source_join')
            self.store('CLOSING',task=accepted['task_id'],statement=accepted['statement'],
                       receipt_sha256=accepted['accepted_sha256'],uncertainty=accepted.get('uncertainty'))
            live.end(prompt['ordinal'])
        elif state=='CLOSING' and app.phase=='closed':
            closure=live.closure or {}
            p.require(closure.get('verified') and closure.get('disposition')=='EXITED','public_home_closure_unconfirmed')
            if intent.get('parent'):
                from . import home_design
                kind=intent['request']['schema']
                if intent['actor'] in ('estimate_role','preference_role'):
                    app.open_desk.consume(intent,live,self.draft)
                elif kind==home_design.spec.PROFILE and intent['actor']==home_design.ACTOR:
                    home_design.consume(app.home,intent,live,self.draft)
                else:
                    p.require((intent['actor']=='domain_author' and kind==authoring.DOMAIN_CASE) or
                              (intent['actor']=='supplier_author' and kind in (authoring.PROFILE,authoring.TYPED_CASE)),
                              'home_unknown_child_obligation')
                    authoring.consume(app.home,intent,live,self.draft)
                self.job=self.draft=None
                return
            if intent.get('case'):
                app.shared_world.verify_advice(intent['case'])
                result=app.shared_world.advice['verified']
                p.require(result['task_id']==intent['task'] and result['statement']==intent['statement'],
                          'public_home_role_return_join')
                intent['role_result']=result['result_sha256']
            if self.draft['criterion'].startswith(home_routing.CRITERION+' Source '):
                route=home_routing.consumed_choice(live,intent['task'],self.draft,intent['turn'])
                intent['source_decision']=route
                if route['choice'] in ('supplier_authoring','domain_authoring'):
                    case=authoring.open_case(app,intent,domain=route['choice']=='domain_authoring')
                    case['next_work']=authoring.obligation(case)['work']
                    self.store('AUTHOR_PERMISSION_REQUIRED',authorship=case,ended_ns=time.time_ns())
                    self.job=self.draft=None
                    return
                if route['choice']=='service_terms':
                    from . import home_terms
                    home_terms.start(self,app,intent,accepted_sources=[
                        g.digest(base64.b64decode(f['content'],validate=True)) for f in self.draft['files']])
                    self.job=self.draft=None
                    return
                if route['choice']=='supplier_lookup':
                    authoring.check_build(app)
                    self.store('SUPPLIER_LOOKUP_COMPLETE',reuse=authoring.reuse(app.home),ended_ns=time.time_ns())
                    self.job=self.draft=None
                    return
                if route['choice']=='supplier_document':
                    self.request_supplier(app,intent)
                    return
                if route['choice']=='public_document':
                    lookup=app.home.lookup_policy
                    self.store('READING_PUBLIC_DOCUMENT',lookup_decision=lookup,ended_ns=time.time_ns())
                    text=self.draft['goal']
                    def gate():
                        authority=self.owner.public()
                        p.require(not app.home.prior_job(intent['turn'],'personal').get('stop') and lookup and lookup==app.home.lookup_policy and lookup['directory']==(app.home.setting('directory') or {}).get('signer')
                                  and lookup['until']>time.time() and authority and authority['id']==intent['decision']
                                  and (authority['until'] is None or authority['until']>time.time()),'public_lookup_permission_required')
                    def read_document():
                        try:
                            child=app.home.discover(text,[],origin=intent['turn'],gate=gate)
                            intent.update(state='DOCUMENT_LOOKUP_COMPLETE',document_turn=child)
                        except Exception as error:
                            intent.update(state='STOPPED_CHECK_ORIGINAL',reason=type(error).__name__)
                        app.home.save_job(intent)
                    import threading
                    self.readers=[r for r in self.readers if r.is_alive()]
                    reader=threading.Thread(target=read_document,name='home-document-read')
                    self.readers.append(reader)
                    reader.start()
                    self.job=self.draft=None
                    return
                if route['choice']=='clarify':
                    self.store('CLARIFICATION_REQUIRED',ended_ns=time.time_ns())
                    self.job=self.draft=None
                    return
            self.store('ANSWER_SAVED',ended_ns=time.time_ns())
            self.job=self.draft=None
        elif state in ('REVIEWING','SUBMITTED') and prompt.get('field')=='command' and prompt.get('ordinal',-1)>intent['ordinal']:
            self.stop_job(str(live.home_correction_stop or live.view.notice or 'child_returned_without_answer')[:160])
            live.end(prompt['ordinal'])
            self.job=self.draft=None
        elif live.failure or app.phase=='closed':
            self.stop_job(str(live.failure or 'session_closed_before_answer')[:140])
            self.job=self.draft=None

    def resume_supplier(self,app,turn):
        p.digest_format(turn)
        job=app.home.prior_job(turn,'personal')
        authority=self.owner.public()
        p.require(not self.job and not self.draft and job and not job.get('stop')
                  and job['state']=='SUPPLIER_DOCUMENT_UNAVAILABLE'
                  and job['source_decision']['choice']=='supplier_document'
                  and job.get('reason')=='public_peer_pair_status_only'
                  and authority and authority['id']==job['decision'] and (authority['until'] is None or authority['until']>time.time()),
                  'supplier_home_lookup_permission_required')
        peer=app.home.supplier
        with peer.lock:
            roster=peer._ready('station')
            q=peer.home_question(turn)
            import json
            status=json.loads((peer.folder/('case-'+turn)/(q['id']+'.status')).read_bytes())
            p.require(status['request']['commitment']['manifest_hash']==p.digest(roster)
                      and all(status['request']['value'][k]==v for k,v in q.items()),
                      'supplier_home_request_binding')
        job.update(status_sha256=p.digest(status),prior_reason=job.pop('reason'),prior_end=job.pop('ended_ns'))
        self.job=job
        self.request_supplier(app,job)

    def request_supplier(self,app,job):
        from .home_delivery import error_code
        import threading

        self.store('READING_SUPPLIER_DOCUMENT')

        def gate():
            authority=self.owner.public()
            p.require(not app.home.prior_job(job['turn'],'personal').get('stop') and authority and authority['id']==job['decision'] and (authority['until'] is None or authority['until']>time.time()),
                      'supplier_home_lookup_permission_required')

        def receive():
            try:
                with app.home.lookup_lock:
                    summary,publisher=app.home.supplier.receive_home(job['turn'],gate)
                job.update(state='SUPPLIER_DOCUMENT_VERIFIED',delivery=summary,publisher=publisher,
                           request=app.home.supplier.home_question(job['turn'])['id'])
            except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError,RuntimeError) as error:
                job.update(state='SUPPLIER_DOCUMENT_UNAVAILABLE',reason=error_code(error))
            job['ended_ns']=time.time_ns()
            app.home.save_job(job)

        self.readers=[reader for reader in self.readers if reader.is_alive()]
        reader=threading.Thread(target=receive,name='home-supplier-document-read')
        self.readers.append(reader)
        reader.start()
        self.job=self.draft=None

    def close(self):
        with self.cockpit.home.lookup_lock:
            self.owner.stop()
            self.cockpit.home.lookup_policy=None
        for reader in self.readers:reader.join()
