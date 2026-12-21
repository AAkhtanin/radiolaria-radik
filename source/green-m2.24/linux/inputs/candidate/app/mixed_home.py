"""A personal clarification followed only by local tokens in one case."""
import json
import time
import uuid
from config import pilot_genesis as g
from . import home_preference as language, home_questions as q, home_owner_work as auth
from . import preference_roles as pref, public_documents as p, mixed_account as account
from . import mixed_wire, pilot_state, operation_bridge as bridge, round_adapters as adapters
from .public_documents import digest,require

REQUEST='Compare the two training loss rules. Ask which preference applies. No inquiry or purchase.'
emit=language.emit
design=language.design


class Desk(language.Desk):
    def bind_profile(self,d,facts):
        self.local=account.registry(self.build)
        return super().bind_profile(d,facts)

    def start(self,turn):
        require(not self.cold and self.open and not self.session_closed and
                self.home.turn(turn)['text']==REQUEST and self.ledger()==0,'mixed_initial')
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            j=q.job_at(db,self.pairs[turn]['case'])
            request=self.sign('request',dict(action=q.MANDATE,case=j['id'],turn=turn,rule='?'))
            screen=self.adopt(db,j,request,'?',local_request=True)
            require(screen['state']==q.WAIT and screen['question']['meaning']['menu']=='comparison'
                    and self.ledger()==0,'mixed_initial_question')
        self.log('local_question',screen=screen,attempts=self.ledger())
        return screen

    def allow(self,turn,head):
        cp=self.cockpit
        cv=cp.conversation
        s=self.status()
        require(not self.cold and not self.session_closed and s['code']=='ALLOW'
            and s['available']==s['maximum']==90 and s['session_limit']==9
            and not cv.owner.public() and self.ledger()==0,'mixed_not_available')
        with self.d.db() as db:
            j,_,seal=self.load(db,self.pairs[turn]['case'])
            self.check_local(db,j)
            question=j['pending']['present>owner']
            q.check_scope(j,question,j['terms'])
            require(j['head']==head and j['turn']==turn and j['counts']['owner']==1
                    and j['state']==q.WAIT and question['meaning']['menu']=='comparison','mixed_current_prompt')
        end=min(j['until'],s['until'],cv.account['until'],account.read(self.project,'technical')['until'])
        account.write(self.project,'scope',dict(until=end,turn=turn,head=head,connection=cv.account['connection']))
        cp.command('home_work',dict(action='enable',value=dict(minutes=s['minutes'],attempts=6,
            purpose='PERSONAL_INFORMATION',previous=None,owner=s['owner']['owner'])))
        d=cv.owner.held[0]
        require(d['until']<=end and d['limit']==6 and d['connection']==cv.account['connection'],'mixed_owner_limit')
        account.write(self.project,'owner',dict(owner=self.identity,card=self.card,decision=d,
            case=j['id'],question=question['id'],revision=j['revision'],head=head,checkpoint=seal,until=d['until']))
        self.log('session_limit',case=j['id'],until=d['until'],limit=d['limit'],external=3,local=3)

    def current(self,turn,*,receipt):
        cv=self.cockpit.conversation
        require(not self.cold and self.open and not self.session_closed and cv.owner.held
                and cv.account and cv.account['verified'] and cv.job is None,'mixed_closed')
        d=cv.owner.held[0]
        original=account.read(self.project,'owner')
        require(d==original['decision'] and self.identity==self.d.owner()==original['owner']
            and self.card==original['card'] and cv.account['connection']==d['connection'],'mixed_other_subject')
        auth.check(self.project,original,reserved=receipt)
        account.right(d,self.identity,self.pairs[turn]['case'],original['case'],self.ledger(),
            min(original['until'],cv.account['until'],self.d.lease()),now=int(time.time()),revoked=False,receipt=receipt)
        return original

    def language_request(self,j,spec,grant):
        return pref.request(j,self.identity,spec,grant,schema=pref.MIXED)

    def begin(self,turn,text=None,head=None):
        require(text==mixed_wire.FIRST and self.ledger()==0,'mixed_only_first_reply')
        original=self.current(turn,receipt=False)
        with self.d.db() as db:
            j,_,seal=self.load(db,original['case'])
            require(j['head']==original['head']==head and seal==original['checkpoint'] and
                j['pending']['present>owner']['id']==original['question'],'mixed_other_question')
        return super().begin(turn,text,head)

    def guard(self,child,review):
        guard=super().guard(child,review)
        parent=self.joined(child)
        before,_=self.original(parent,child)
        guard['utterance'].update(head=before['head'],question=before['pending']['present>owner']['id'])
        return guard

    def accept(self,turn,decision):
        record=self.current(turn,receipt=True)
        with self.d.db() as db:
            _,child,before,_=self.proposal(db,turn)
        _,view,tasks=pilot_state.snapshot(self.project,require_current=True)
        result=account.closed(self.project,view,child)
        choice=pref.confirm(child['request'],result['submission'],decision)
        require(before['head']==record['head'] and choice=='EQUAL','mixed_different_meaning_stop')
        screen=super().accept(turn,decision)
        with self.d.db() as db:
            j,events,seal=self.load(db,record['case'])
            self.check_local(db,j)
            next_q=j['pending']['present>owner']
            require(screen['state']==q.WAIT and next_q['meaning']['menu']=='definition' and
                    screen['head']==j['head'] and j['counts']['owner']==2,'mixed_no_next_question')
            confirmed,=[e['data'] for e in events if e['kind']=='INTERPRET']
        boundary=dict(ledger=g.digest(view),tasks=g.digest(tasks),operation=child['operation'],
            case=j['id'],revision=j['revision'],previous=record['head'],head=j['head'],question=next_q['id'],
            last_input=j['last_input'],confirmation=confirmed,checkpoint=seal,child=child)
        account.write(self.project,'boundary',p.sign(self.store,account.VERSION+'.boundary',boundary))
        account.predecessor(self.project,view,tasks)
        return screen

    def local_reply(self,turn,head,text):
        from . import budget, task_budget
        require(text==account.SECOND,'mixed_only_second_reply')
        _,view,tasks=pilot_state.snapshot(self.project,require_current=True)
        account.complete(view['attempts'],view['active_attempt_id'])
        record,prior,anchor=account.predecessor(self.project,view,tasks)
        require(self.current(turn,receipt=False)==record and head==prior['head'],'mixed_stale_B')
        key=self.reply_input(turn,head,text)
        d=record['decision']
        with self.d.db() as db:
            j,events,seal=self.load(db,record['case'])
            self.check_local(db,j)
            require(seal==prior['checkpoint'] and j['last_input']==prior['last_input']
                and any(e['kind']=='INTERPRET' and e['data']==prior['confirmation'] for e in events),
                'mixed_confirmation_changed')
        spec=pref.specification(self.home,j,key)
        op=str(uuid.uuid4())
        intention=self.sign('local',dict(case=j['id'],operation=op,input=key,prior=anchor,decision=d['id']))
        req=pref.request(j,self.identity,spec,intention)
        binding=dict(task_id='radik-task:'+q.new_id(),round_id='task-round:'+q.new_id(),profile='explain',
            max_attempts=3,task_spec_sha256=digest(req),dependencies_sha256=digest([anchor,head,key]))
        task_budget.validate_round_binding(binding)
        declaration=dict(case=j['id'],revision=j['revision'],number=2,settings=digest(self.local),head=head,
            question=prior['question'],decision=d['id'],input=key,owner=self.identity,operation=op,
            prior=g.digest(view['attempts'][-1]),anchor=anchor,until=record['until'],binding=dict(binding),
            request=req,intention=intention)
        binding['normal_round_scope']=dict(mode=account.LOCAL,
            declaration=p.sign(self.store,account.VERSION+'.operation',declaration))
        account.write(self.project,'local',binding['normal_round_scope'])
        previous=None
        book=budget.TurnBudget.for_scope(self.project,'console')
        for role in adapters.ROLES:
            packet=bridge.material(declaration,role,'radik-call:'+q.new_id(),previous)
            with auth.locked(self.project,d['id']),self.d.db() as db:
                db.execute('BEGIN IMMEDIATE')
                self.current(turn,receipt=False)
                self.local_head(db,j,key,seal)
                local=dict(executor='B',account=view,packet=packet,binding=binding)
                attempt=book.reserve(role=role,context_sha256=digest(packet),purpose=bridge.SCOPE,local=local)
                pending=book.snapshot()
                require(pending['active_attempt_id']==attempt==packet['attempt'],'mixed_reservation')
                self.current(turn,receipt=True)
                self.log('local_start',attempt=attempt,role=role,context=digest(packet))
                previous=adapters.dispatch(packet,self.local)
                adapters.verify(packet,self.local,previous)
                signed=p.sign(self.store,account.VERSION+'.result',previous)
                book.finish(attempt,outcome='COMPLETED',usage=None,
                    telemetry=dict(terminal_observed=True,receipt=digest(signed),delivery=signed))
                view=book.snapshot()
                self.log('local_result',delivery=signed,head=view['ledger_sha256'])
        terminal=self.sign('terminal',dict(case=j['id'],input=key,head=head,ledger=g.digest(view),
            request=req,decision=d['id'],until=record['until'],seal=digest(seal),reply=previous['reply']))
        account.write(self.project,'terminal',terminal)
        return previous['reply']

    def local_head(self,db,j,key,seal):
        self.check_local(db,j)
        now,_,current=self.load(db,j['id'])
        require(j==now and seal==current and not j.get('stop') and
            db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()==(key,),
            'mixed_home_changed')

    def confirm_local(self,turn,decision):
        record=self.current(turn,receipt=True)
        d=record['decision']
        with auth.locked(self.project,d['id']),self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.current(turn,receipt=True)
            _,view,_=pilot_state.snapshot(self.project,require_current=True)
            value=p.verify(self.card,q.PREFIX+'terminal',account.read(self.project,'terminal'))
            j,_,seal=self.load(db,record['case'])
            self.local_head(db,j,value['input'],seal)
            last=view['attempts'][-1]
            scope=last['round_binding']['normal_round_scope']['declaration']['value']
            require(len(view['attempts'])==6 and not view['active_attempt_id'] and last['outcome']=='COMPLETED'
                and value['ledger']==g.digest(view) and value['decision']==d['id']
                and value['request']==scope['request'] and value['reply']==last['telemetry']['delivery']['value']['reply']
                and value['seal']==digest(seal) and value['head']==j['head'] and value['case']==j['id']
                and pref.confirm(value['request'],value['reply'],decision)=='E','mixed_final_receipt')
            confirmed=self.sign('language',dict(input=value['input'],case=j['id'],prior=digest(j),
                request=value['request'],result=digest(value),reply=value['reply'],confirmation=decision,
                at_ns=time.time_ns(),decision=d['id'],until=d['until']))
            screen=self.apply(db,j,confirmed)
            self.current(turn,receipt=True)
        self.log('local_confirmed',evidence=confirmed,screen=screen)
        return screen
