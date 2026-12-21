"""Operation-bound training roles on the signed clarification journal, never a console."""
from copy import deepcopy
import time
import uuid
from config import pilot_genesis as genesis
from . import budget, operation_bridge as bridge
from . import bounded_questions as q, pilot_state, pilot_ledger as ledger, task_budget
from . import preference_roles as pref, public_documents as p, round_adapters as adapters
from .public_documents import digest, require, shape

EVENT='LOCAL_OPERATION'
PURPOSE=q.PREFIX+'training.'
SCOPE='LOCAL_INTERPRET_ONCE'


class Desk(q.Desk):
    def __init__(self,d,facts):
        manifest,review=genesis.build_facts(d.build)
        registry=adapters.settings(manifest['pins'])
        require(review.get('local_rounds')==dict(version=adapters.VERSION,settings=registry,ceilings=[3,6])
                and not review['model_or_effect_execution_allowed'] and review['r10_profile']=='questions'
                and review['execution_scope']==q.policy.PROFILE and review['review_decision_sha256']
                and review['author']!=review['reviewer'],'reviewed_local_profiles')
        super().__init__(d,facts)
        registry=bridge.registry(d.build)
        self.registry=registry
        self.by_digest={digest(v):v for v in registry.values()}

    def policy(self):
        data,base,tasks=pilot_state.snapshot(self.d.project)
        require(pilot_state.validate_material(self.d.project,base)==base
                and not tasks['active_task_id'],'checked_training_origin')
        limit=data['policy']['max_cumulative_attempts']
        require(limit in (3,6) and data['policy']['max_session_attempts']==9
                and data['layout'].installation_id==self.d.owner()['installation']
                and not data['policy']['automatic_retry'],'local_installation')
        return base,dict(maximum=limit,operation=9,genesis=data['genesis_ref'],owner=self.d.owner(),origin=bridge.initial(self.d.project)[genesis.LEDGER]['ledger_sha256'],
                    expires=data['policy']['expires_at'])

    def verify(self,kind,blob):
        return p.verify(self.card,PURPOSE+kind,blob)

    def state(self,events,j):
        actual,policy=self.policy()
        account=bridge.initial(self.d.project)[genesis.LEDGER]
        require(policy['origin']==account['ledger_sha256'],'changed_origin')
        data=dict(phase='IDLE',policy=policy,case=j['id'],account=account,number=0,
                  history=[],last=None)
        for event in events:
            if event['kind']==EVENT:
                previous=data
                data=self.verify('step',event['data'])
                self.validate(data)
                before=previous['account']['attempts']
                after=data['account']['attempts']
                kind=data['event']
                if kind=='RESERVE':
                    require(after[:-1]==before and after and after[-1]['outcome']=='PENDING'
                            and not previous['account']['active_attempt_id'],'reservation_prefix')
                elif kind in ('DELIVER','UNKNOWN'):
                    require(after and before and after[:-1]==before[:-1] and
                            previous['account']['active_attempt_id']==after[-1]['attempt_id']
                            and after[-1]['outcome']==('UNKNOWN' if kind=='UNKNOWN' else 'COMPLETED') and
                            all(after[-1][k]==v for k,v in before[-1].items()
                                if k not in ('usage','outcome')),'terminal_prefix')
                else:
                    require(previous['account']==data['account'],'changed_spending')
                if kind=='OPEN':
                    require(previous['phase']=='IDLE' and not data['account']['active_attempt_id']
                            and data['opened']==len(before) and data['number']==previous['number']+1,
                            'unclosed_predecessor')
                require(data['case']==j['id'] and data['policy']==policy
                        and data['prior']==event['previous'],'local_history')
        require(data['account']==actual,'bridge_home_account_divergence')
        return data

    def disk(self):
        return budget.TurnBudget.for_scope(self.d.project,'console')

    def eligible(self,db,j,s,receipt):
        self.guard(db,j)
        return bridge.window(len(s['account']['attempts']),s['policy']['maximum'],now=int(time.time()),
            ends=[s['policy']['expires'],self.d.lease(),j['until'],self.active[j['id']]['until'],
                  s['grant']['value']['until']],receipt=receipt)

    def validate(self,s):
        # Home stores the entire v06 postimage inside each signed step. No second attempt count.
        policy=s['policy']
        view=s['account']
        require(view['installation_id']==policy['owner']['installation'],'account_owner')
        ledger.validate_rows(view,genesis_ref=policy['genesis'],installation_id=view['installation_id'],
                             maximum=policy['maximum'],settings=self.by_digest,local_direct=digest(self.registry['D']))
        for row in s['account']['attempts']:
            require(row['round_binding']['normal_round_scope']['card']==self.card and row['purpose']==SCOPE and row['settings_sha256']==row['round_binding']
                    ['normal_round_scope']['local_profile'],'operation_setting')
        return view

    def record(self,db,j,s,kind,content):
        before=deepcopy(j)
        s.update(prior=j['head'],event=kind,detail=content)
        post=s['account']
        require(genesis.read(self.d.project,genesis.LEDGER)==genesis.canonical(post),'bridge_disk_required')
        view=self.validate(s)
        s['balance']=dict(limit=s['policy']['maximum'],spent=len(s['account']['attempts']),
            free=s['policy']['maximum']-len(s['account']['attempts']),unknown=int(bool(s['account']['active_attempt_id'])),
            active=s['account']['active_attempt_id'],operation_spent=len(s['account']['attempts'])-s['opened'],head=view['ledger_sha256'])
        s['balance'].update(dispatch_room=s['balance']['free']>0 and not s['balance']['unknown'])
        q.append(db,j,EVENT,self.sign('training.step',s))
        self.checkpoint(db,j,before)
        return dict(phase=s['phase'],head=j['head'],balance=s['balance'],number=s['number'])

    def begin(self,db,j,s,v):
        shape(v,'op case head executor input decision')
        require(s['account']['active_attempt_id'] is None,'budget_active_or_unknown_call')
        require(s['phase']=='IDLE','prior_operation_not_closed')
        self.guard(db,j)
        require(v['head']==j['head'] and j['state']==q.WAIT and v['decision']==('LOCAL_COMPARE_DIRECT' if v['executor']=='D' else SCOPE),'stale_local_context')
        name=v['executor']
        require(type(name) is str and name in self.registry,'unreviewed_local_executor')
        self.validate(s)
        require(s['number'] or name!='B','second_only')
        require(not s['number'] or (name!='D' and s['setting']!=digest(self.registry['D'])),
                'separate_comparison')
        width=1 if name=='D' else 3
        require(len(s['account']['attempts'])+width<=s['policy']['maximum'],'pilot_cumulative_budget_exhausted')
        text=self.home.turn(v['input'])
        question=j['pending']['present>owner']
        q.check_scope(j,question,j['terms'])
        require(text['owner']==self.home.setting('owner') and text['conversation']==self.home.setting('conversation')
                and text['status']=='CLARIFICATION_REPLY' and not text['files'] and digest(text)==v['input']
                and text['predecessor']==(s.get('input') or j['turn']) and text['observed_ns']>=j['last_ns']
                and db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()==(v['input'],)
                and question['meaning']['definitions']==pref.DEFINITIONS,'other_local_utterance')
        spec=pref.question(text['text'],question['meaning']['menu'])
        op=str(uuid.uuid4())
        key=digest(self.registry[name])
        grant=self.sign('training.intent',dict(case=j['id'],before=j['head'],question=question['id'],
            input=v['input'],settings=key,owner=self.d.owner(),operation=op,scope=SCOPE,
            until=min(j['until'],s['policy']['expires'],self.active[j['id']]['until'],self.d.lease()),permit=j['grant']))
        request=pref.request(j,self.d.owner(),spec,grant)
        binding=dict(task_id='radik-task:'+q.new_id(),round_id='task-round:'+q.new_id(),
            profile='explain',max_attempts=3,task_spec_sha256=digest(request),
            dependencies_sha256=digest([j['head'],s['last'],question]))
        if width==3:
            task_budget.validate_round_binding(binding)
        else:
            binding['max_attempts']=1
        rows=s['account']['attempts']
        declaration=dict(schema=bridge.VERSION,case=j['id'],owner=self.d.owner(),signer=self.card['signer'],
            genesis=s['policy']['genesis'],settings=key,intent=digest(grant),until=grant['value']['until'],
            opened=len(rows),operation=op,binding=deepcopy(binding),question=question['id'],
            number=s['number']+1,consumed=s['last'],prior=ledger.digest(rows[-1]) if rows else None,
            input=v['input'],revision=j['revision'],request=request)
        binding['normal_round_scope']=dict(mode=bridge.DIRECT if width==1 else bridge.TRIO,
            card=self.card,local_profile=key,local_intent=digest(grant),
            declaration=self.sign('training.operation',declaration))
        s.update(phase='ROUND',number=s['number']+1,opened=len(s['account']['attempts']),operation=op,setting=key,
                 request=request,grant=grant,binding=binding,input=v['input'],question=question['id'],
                 previous=None,revision=j['revision'],history=[dict(sequence=0,kind='ROUND_STARTED',operation_round=binding)])
        return self.record(db,j,s,'OPEN',dict(question=question,turn=text,revision=digest(j),executor=name))

    def reserve(self,db,j,s,v):
        shape(v,'op case executor')
        require(s['account']['active_attempt_id'] is None,'budget_active_or_unknown_call')
        self.eligible(db,j,s,False)
        require(s['phase']=='ROUND','round_not_active')
        require(v['executor'] in self.registry and digest(self.registry[v['executor']])==s['setting'],
                'operation_setting_locked')
        n=len(s['account']['attempts'])-s['opened']
        require(n<s['binding']['max_attempts'],'task_already_completed')
        role=ledger.ROLES[n]
        view=self.validate(s)
        require(ledger.reservation_limits(view,cumulative_limit=s['policy']['maximum'],
            session_operation_id=s['operation'],session_counted=s['opened'],role=role,binding=s['binding'],
            session_limit=s['policy']['operation'])==n,'ordinal')
        ident='radik-call:'+q.new_id()
        chosen=self.by_digest[s['setting']]
        packet=dict(case=j['id'],revision=s['revision'],version=s['number'],question=s['question'],input=s['input'],
                    operation=s['operation'],round=s['binding']['round_id'],task=s['binding']['task_id'],
                    role=role,attempt=ident,settings=s['setting'],request=s['request'],previous=s['previous'])
        book=self.disk()
        local=dict(account=view,packet=packet,binding=s['binding'],executor=v['executor'])
        require(book.reserve(role=role,context_sha256=digest(packet),purpose=SCOPE,local=local)==ident,
                'bridge_reservation_id')
        s['account']=book.snapshot()
        self.record(db,j,s,'RESERVE',packet)
        return packet,chosen

    def receive(self,db,j,s,v):
        shape(v,'op case signed')
        r=self.verify('result',v['signed'])
        require(s['account']['active_attempt_id'] is not None,'no_outstanding_delivery')
        self.guard(db,j)
        require(s['event']=='RESERVE' and s['phase']=='ROUND','other_round')
        self.eligible(db,j,s,True)
        bridge.verify(s['detail'],self.by_digest[s['setting']],r)
        row=s['account']['attempts'][-1]
        require(r['attempt']==s['account']['active_attempt_id']==row['attempt_id'] and r['context']==row['context_sha256'],
                'not_current_attempt')
        book=self.disk()
        book.finish(row['attempt_id'],outcome='COMPLETED',usage=None,
            telemetry=dict(terminal_observed=True,receipt=digest(v['signed']),delivery=v['signed']))
        s.update(previous=r,account=book.snapshot())
        if r['role']=='critic' or s['binding']['max_attempts']==1:
            s['history'].append(dict(sequence=1,kind='ROUND_ACCEPTED',receipt=digest(v['signed'])))
            s['phase']='ACCEPTED'
        return self.record(db,j,s,'DELIVER',v['signed'])

    def end(self,db,j,s,v):
        shape(v,'op case operation')
        self.guard(db,j)
        require(v['operation']==s['operation'],'other_operation')
        if v['op']=='finish_round':
            tasks=dict(tasks={s['binding']['task_id']:dict(history=s['history'])})
            require(pilot_state.terminal_round(tasks,s['binding']) and s['phase']=='ACCEPTED'
                    and not s['account']['active_attempt_id'] and len(s['account']['attempts'])-s['opened']==s['binding']['max_attempts'],'pilot_close_task_not_terminal')
            s.update(phase='FINISHED')
        else:
            require(s['phase']=='FINISHED','pilot_close_round_still_active')
            s.update(phase='CLOSED')
        return self.record(db,j,s,v['op'].upper(),dict(operation=s['operation'],round=s['binding']['round_id']))

    def consume(self,db,j,s,events,v):
        shape(v,'op case decision')
        self.guard(db,j)
        require(s['phase']=='CLOSED' and s['question']==j['pending']['present>owner']['id']
                and s['revision']==j['revision'],'other_local_revision')
        access=self.eligible(db,j,s,True)
        require(s['binding']['max_attempts']==3,'separate_comparison')
        reply=s['previous']['reply']
        label=pref.confirm(s['request'],reply,v['decision'])
        branch={'EQUAL':'equal','J':'J','E':'E'}[label]
        link=dict(reply=reply,work=s['request']['work'],role=s['previous']['role'],
            return_sha256=s['account']['attempts'][-1]['telemetry']['receipt'],operation=s['operation'],
            confirmation=v['decision'],question=s['question'],choice=branch)
        message=digest(link)[:32]
        s.update(phase='IDLE',last=digest(link))
        self.record(db,j,s,'CONSUME',dict(link=link,message=message,access=access))
        j,events,_=self.load(db,j['id'])
        question=j['pending']['present>owner']
        return self.answer(db,j,events,dict(op='answer',case=j['id'],message=message,revision=j['revision'],
                        question=question['id'],scope=question['scope'],choice=branch))

    def execute(self,v):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if v['op']=='start':
                require(v.get('rule')=='?' and not db.execute('SELECT 1 FROM clarification_head').fetchone(),
                        'single_training_case')
                return self.start(db,v)
            j,events,seal=self.load(db,v['case'])
            s=self.state(events,j)
            self.validate(s)
            if v['op']=='history':
                shape(v,'op case')
                return dict(job=j,events=events,seal=seal,screen=self.show(j),balance=s.get('balance'))
            if v['op']=='revoke':
                shape(v,'op case head mandate')
                require(v['head']==j['head'] and v['mandate']==q.MANDATE and j['state']==q.WAIT,'stale_resume')
                self.guard(db,j)
                before=deepcopy(j)
                j['state']='REVOKED'
                q.append(db,j,'REVOKE',dict(reference=j['grant']))
                self.checkpoint(db,j,before)
                return self.show(j)
            if v['op']=='open_round':
                return self.begin(db,j,s,v)
            if v['op']=='unknown':
                shape(v,'op case attempt')
                self.guard(db,j)
                require(s['event']=='RESERVE' and s['account']['active_attempt_id']==v['attempt'],'bridge_pending')
                book=self.disk()
                book.finish(v['attempt'],outcome='UNKNOWN',usage=None,telemetry=dict(terminal_observed=False))
                s.update(phase='UNKNOWN',account=book.snapshot())
                return self.record(db,j,s,'UNKNOWN',dict(attempt=v['attempt']))
            if v['op']=='deliver':
                return self.receive(db,j,s,v)
            if v['op'] in ('finish_round','close_operation'):
                return self.end(db,j,s,v)
            if v['op']=='confirm':
                return self.consume(db,j,s,events,v)
            require(v['op']=='invoke','local_command_only')
            packet,chosen=self.reserve(db,j,s,v)
        # SQLite commit precedes the sole call. Never retry if the return is lost.
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            j,events,_=self.load(db,j['id'])
            s=self.state(events,j)
            self.eligible(db,j,s,True)
            require(s['event']=='RESERVE' and s['account']['active_attempt_id']==packet['attempt']
                    and s['detail']==packet,'bridge_reserved_dispatch')
            result=bridge.dispatch(packet,chosen)
        return self.sign('training.result',result)
