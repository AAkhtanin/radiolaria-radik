"""One bounded local teaching case on the ordinary signed Home journal."""
from copy import deepcopy
import json
from config import pilot_genesis
from . import home_continuation as hc
from .public_documents import require, shape, digest
from .slope import contracts_v01 as c, incident_policy_v01 as policy, events_v01 as events, local

PROFILE='green.sentinel.local.1'


def command(home, value):
    require(type(value) is dict and type(value.get('op')) is str,'local_request')
    hc.authorized(home.domains.build)
    review=pilot_genesis.build_facts(home.domains.build)[1]
    require(review.get('measured_local')==PROFILE,'local_review')
    if not hasattr(home,'_monitor'):
        home._monitor=Monitor(home)
    desk=home._monitor
    require(home.domains.owner()==desk.actor,'case_owner')
    return deepcopy(desk.route(deepcopy(value)))


def ingest(book, tick, rows):
    require(type(tick) is int and type(rows) is list and len(rows)==2 and
            all(type(v) is dict for v in rows) and
            [v.get('channel') for v in rows]==policy.POLICY['required_channels'],'pair')
    for row in rows:
        events.validate(row)
        require(row['observation_id'] not in book.seen,'already_recorded')
        require(len(row['lineage'])<=128 and row['lineage'].isprintable(),'source_label')
        require(type(row['value']) is int,'integer_reading')
    staged=deepcopy(book)
    staged.ingest(rows,tick)
    policy.features(staged)
    return staged


def signal(state, assessment):
    kind='critical_witnesses' if state=='ON' else 'clearance'
    return dict(op='SET_LOCAL_SIGNAL_STATE',state=state,basis_ref=c.identity(kind,assessment))


def report(incident, book, receipt):
    return dict(op='QUEUE_INCIDENT_REPORT',basis_ref=receipt,report=dict(
        incident_id=incident.incident_id,previous_report_ref=None,classification='TEST',
        generated_at=book.tick,historical_interval=[book.tick,book.tick],
        source_hashes=[c.digest(row) for row in book.latest.values()],
        signal_receipt=receipt,observations=book.latest))


def consume(work,book,assessment):
    result=work['result']
    require(work['material']==dict(records=list(book.latest.values()),tick=book.tick,
            site=events.SITE,policy=c.POLICY,purpose='local')
            and work['root']['decision']=='ACCEPT'
            and work['root']['selected_candidate_id']==c.identity('observation_work',result)
            and work['used']['accepted']==work['root']['decision_id']
            and work['used']['result']==c.digest(result)
            and result['input_sha256']==c.digest(work['material'])
            and result['observability']==assessment['observability']=='ADEQUATE'
            and result['hard_critical'] is assessment['hard_critical']
            and result['source_ids']==assessment['source_ids'],'work_binding')
    return work['used']


def verify(events_log, directory):
    """Recheck signed material semantically. No live task, capability or dispatcher."""
    contract=events_log[0]['payload']['contract']
    require(contract['scope']==PROFILE and contract['limit']==3,'other_scope')
    task=c.identity('monitor',contract)
    book=events.EventBook()
    incident=policy.Incident()
    ids=[]
    latest=None
    queued=None
    lineage=None
    for event in events_log:
        row=event['payload']
        if 'lineage' in row:
            require(lineage is None and incident.state!='CLOSED','unexpected_lineage')
            lineage=row['lineage']
            book=ingest(book,lineage['tick'],lineage['rows'])
        if 'assessment' in row:
            require(lineage is not None,'missing_lineage')
            actual=incident.evaluate(book)
            require(actual==row['assessment'],'measured_assessment')
            used=consume(row['work'],book,actual)
            lineage=None
            commands=['ON','QUEUE'] if actual['new_incident'] else ['OFF'] if actual['clearance'] else []
            require(len(row['effects'])==len(commands),'effect_count')
            for kind,effect in zip(commands,row['effects']):
                expected=report(incident,book,ids[0]) if kind=='QUEUE' else signal(kind,actual)
                result=local.receipt(effect,task,expected,used)
                ref=effect['receipt']['artifact_id']
                require(ref not in ids,'repeated_effect')
                ids.append(ref)
                if kind=='QUEUE':
                    queued=(result['message_id'],expected['report'])
                else:
                    latest=dict(signal=result['signal'],receipt_ref=result['invocation_id'])
                if kind=='OFF':
                    incident.close(book.tick,ref)
            require(row['receipts']==ids and row['state']==incident.state and
                    row['transitions']==incident.transitions and row['root']['result']['decision']=='ACCEPT',
                    'incident_outcome')
        balance=event['balance']
        require(balance['spent']==len(ids) and balance['released']==0 and
                balance['free']+balance['pending']+len(ids)==balance['limit']==3,'action_account')
    if queued:
        msg,body=queued
        require((directory/'reports'/(c.digest(msg.encode())+'.json')).read_bytes()==c.canonical(body),'report_history')
    if latest and lineage is None:
        require(json.loads((directory/'signal.json').read_bytes())==latest,'signal_history')
    return dict(task=task,receipts=ids,state=incident.state if lineage is None else 'UNRESOLVED',
                balance=events_log[-1]['balance'],question_open=events_log[-1]['payload'].get('unanswered',False))


class Monitor:
    history=hc.LocalHome.history
    log=hc.LocalHome.log
    sign=hc.LocalHome.sign
    current=hc.LocalHome.current

    def __init__(self,home):
        self.folder,self.db,self.turn=home.folder,home.db,home.turn
        self.actor=home.domains.owner()
        self.card=home.domains.card()
        self.conversation=home.setting('conversation')
        self.directory=self.folder/'local-incident'
        self.scope_id=self.import_end=None
        self.history()

    def begin(self,v):
        shape(v,'op limit')
        require(self.head is None,'case_exists')
        require(type(v['limit']) is int and v['limit']==3,'local_limit')
        t=hc.now()
        self.contract=dict(scope=PROFILE,owner=self.actor,conversation=self.conversation,
                           signer=self.card['signer'],limit=v['limit'],created=t,until=t+900)
        self.balance=dict(limit=3,spent=0,pending=0,released=0,free=3,questions_used=0,questions_left=1)
        self.log('OPEN','Synthetic observations only.',dict(contract=self.contract))
        self.log('RESERVED','Hold three local operations.',{},hold=3)
        task=c.identity('monitor',self.contract)
        self.runtime=local.Local(self.directory,task,self.contract['until'],self.current)
        self.book=events.EventBook()
        self.incident=policy.Incident()
        self.ledger=events.AllocationLedger()
        self.ledger.allocate('pure_work',32,task)
        self.ledger.allocate('optional_context',2,task)
        self.request=None
        self.unanswered=False
        self.receipts=[]
        self.scope_id=digest(self.contract)
        return task

    def snapshot(self):
        return dict(tasks=self.ledger.tasks,entries=self.ledger.entries,
                    total=self.ledger.total,unanswered=self.unanswered)

    def measure(self,v):
        shape(v,'op rows tick')
        book=ingest(self.book,v['tick'],v['rows'])
        require(self.balance['pending']>0,'no_slot')
        try:
            self.ledger.consume('pure_work','OBSERVABILITY_ENTER')
            self.log('LINEAGE','Current independent observations.',dict(
                lineage=dict(tick=book.tick,rows=v['rows']),**self.snapshot()))
            self.book=book
            s=self.runtime
            work=s.evaluate(v['rows'],book.tick)
            a=self.incident.evaluate(book)
            used=consume(work,book,a)
            effects=[]
            if a['new_incident']:
                require(not self.receipts and self.balance['pending']==3,'signal_sequence')
                task='critical:'+self.incident.incident_id
                self.ledger.allocate(task,6,c.digest(book.latest))
                self.ledger.consume(task,'LOCAL_WORK_REVIEW')
                self.ledger.consume(task,'ROOT_NATIVE_SIGNAL_ENTER')
                on=s.apply(signal('ON',a),dict(hard_floor=a['hard_critical'],
                    current_work=work['result']['hard_critical'],single_incident=not s.signal))
                effects.append(on)
                self.ledger.consume(task,'ROOT_NATIVE_QUEUE_ENTER')
                effects.append(s.apply(report(self.incident,book,on['receipt']['artifact_id']),
                    dict(actual_on=s.read_signal()['signal'],incident_active=self.incident.state=='ACTIVE')))
            elif a['clearance']:
                require(len(self.receipts)==2 and self.balance['pending']==1,'signal_sequence')
                off=s.apply(signal('OFF',a),self.off_checks(a))
                self.incident.close(book.tick,off['receipt']['artifact_id'])
                effects.append(off)
            self.current()
            self.receipts.extend(e['receipt']['artifact_id'] for e in effects)
            state=self.incident.state
            material=dict(task=s.id,used=used,assessment=a,receipts=self.receipts,state=state)
            root=hc.check_root(self.actor,material,dict(bound=a['source_ids']==work['result']['source_ids'],
                unique=len(set(self.receipts))==len(self.receipts),state_and_receipts=len(self.receipts)==
                dict(QUIET=0,ACTIVE=2,CLOSED=3)[state],signal_matches=s.signal==(state=='ACTIVE')))
            self.log(state,'Consumed local work and original evidence.',dict(material,work=work,root=root,
                effects=effects,transitions=self.incident.transitions,revoked=self.incident.revoked_coverage,
                **self.snapshot()),settle=len(effects))
            self.last=a
            self.used=used
            if state=='CLOSED':
                self.scope_id=None
            return material
        except BaseException:
            self.scope_id=None
            raise

    def off_checks(self,a):
        return dict(measured_clearance=a['clearance'],incident_active=self.incident.state=='ACTIVE',
                    actual_signal=self.runtime.read_signal()['signal'])

    def route(self,v):
        op=v['op']
        if op=='open':
            return self.begin(v)
        if op=='history':
            shape(v,'op')
            previous=self.head
            rows=self.history()
            require(rows and self.head==previous,'history_changed')
            return dict(verify(rows,self.directory),head=self.head,active=self.scope_id is not None)
        require(self.scope_id is not None,'no_restored_authority')
        self.current()
        if op=='measure':
            return self.measure(v)
        if op=='ask':
            shape(v,'op')
            require(self.balance['questions_left']==1,'one_question')
            require(self.phase=='QUIET','quiet_context')
            self.ledger.consume('optional_context','QUESTION')
            self.request=dict(task=self.runtime.id,context=self.head,plan=self.used['artifact'])
            self.unanswered=True
            self.log('PENDING','One optional local question.',dict(request=self.request,**self.snapshot()),questions=1)
            return self.request
        if op=='answer':
            shape(v,'op request advice')
            require(self.unanswered and self.request==v['request'],'no_pending_context')
            require(self.phase=='ACTIVE' and v['advice'] in ('RETAIN','REVIEW'),'historical_context')
            self.ledger.consume('optional_context','RETURN')
            self.unanswered=False
            self.log('LATE','Historical context only.',dict(response=v,**self.snapshot()))
            return self.head
        require(op=='review','local_observation_only')
        shape(v,'op proposal plan')
        require(self.request and self.request['plan']==v['plan'] and v['proposal']=='OFF'
                and self.incident.state=='ACTIVE','proposal_binding')
        s=self.runtime
        # Advisory review cannot dispatch. Only the measurement path can close.
        checks=self.off_checks(self.last)
        local.k.root_review(s.root,'transaction:'+s.id,c.identity('proposal',v),s.id,checks,
            self.used['artifact'],s.program.candidate.bsep_ref,s.program.topology_artifact.artifact_id,
            s.source.sample().evaluation_time,predicate='measured_clearance')
        raise ValueError('observation_path_only')
