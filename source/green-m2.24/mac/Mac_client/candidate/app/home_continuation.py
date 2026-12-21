"""Single-case, local-only Home for controlled observation and a bounded continuation."""
import json
import time
from config import pilot_genesis
from hedgehog.external_drs import gate5_contracts_v01 as g5
from . import home_services, public_documents as p, native_authority, continuation_work as cw
from .public_documents import require, digest, raw, shape

SCOPE='green.continuation.1'


def now():
    return int(time.time())


def authorized(build):
    pins,r=pilot_genesis.build_facts(build)
    require(r.get('continuation')==SCOPE and r['r10_profile']=='ordinary'
        and r['execution_scope']=='R10_PRIVATE_LOOPBACK_ORDINARY' and r['review_decision_sha256']
        and not r['model_or_effect_execution_allowed'] and r['reviewer']!=r['author']
        and r['source_inputs']==pins['pins'],'isolated_review')
    return r['fixture_sha256']


def check_root(owner,material,checks):
    ref=digest(material)
    review=native_authority.root_plain(native_authority.root_review('candidate:'+ref,material,checks,now(),
        transaction_id='transaction:'+ref,predicate='bounded_local_continuation',subject='radik:continuation',
        owning_root_id='root:green:installation:'+owner['installation']))
    require(review['result']['decision']=='ACCEPT' and not review['result']['permission_created'],'local_root')
    return review


def pcm(index,width):
    return bytes((index*29+i*17)%256 for i in range(width))


class LocalHome(home_services.Home):
    """Use the Home store and turn registry. There is no generic command fallback in this seat."""
    def attach(self, fixtures, sink=None):
        require(self.domains.profile=='ordinary' and authorized(self.domains.build)==digest(fixtures),'training_only')
        self.fixtures=fixtures
        self.actor=self.domains.owner()
        self.card=self.domains.card()
        self.conversation=self.setting('conversation')
        self.scope_id=None
        self.sink=sink
        self.native=None
        self.record=None
        self.peer=None
        self.open_read=None
        self.import_end=None
        self.prior=None
        self.redelivered=False
        self.history()

    def sign(self,kind,value):
        return p.sign(self.folder/'domain-visitor',SCOPE+'.'+kind,value)

    def history(self):
        with self.db() as db:
            keys=[k for k, in db.execute('SELECT id FROM turns ORDER BY n')]
        last=None
        rows=[]
        for key in keys:
            v=self.turn(key)
            require(v['predecessor']==last and v['owner']==self.actor['owner'] and v['conversation']==self.conversation,
                    'case_history')
            claim=p.verify(self.card,SCOPE+'.event',v['attestation'])
            require(claim==dict(previous=last,digest=digest(v['event']),text=v['text'],actor=self.actor,
                                  conversation=self.conversation,status=v['status']),'receipt')
            rows.append(v['event'])
            last=key
        self.head=last
        if rows:
            self.contract=rows[0]['payload']['contract']
            require(self.contract['owner']==self.actor and all(r['budget']==digest(self.contract) for r in rows),
                    'owner_scope')
            self.balance=rows[-1]['balance']
        return rows

    def log(self,kind,text,body,hold=0,settle=0,release=0,questions=0):
        before=self.balance
        bal=dict(limit=before['limit'],spent=before['spent']+settle,pending=before['pending']+hold-settle-release,
                 released=before['released']+release,free=before['free']-hold+release,
                 questions_left=before['questions_left']-questions,questions_used=before['questions_used']+questions)
        require(min(bal.values())>=0 and bal['spent']+bal['free']+bal['pending']==bal['limit'],'continuation_budget')
        event=dict(budget=digest(self.contract),balance=bal,payload=body,at=now())
        last=self.head
        turn=dict(owner=self.actor['owner'],conversation=self.conversation,predecessor=last,event=event,
            text=text,status=kind,observed_ns=time.time_ns(),attestation=self.sign('event',
                dict(previous=last,digest=digest(event),text=text,actor=self.actor,conversation=self.conversation,status=kind)))
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()
            require((row and row[0])==last,'competing_turn')
            db.execute('INSERT INTO turns(id,body) VALUES(?,?)',(digest(turn),raw(turn)))
        self.balance=bal
        self.head=digest(turn)
        self.phase=kind

    def current(self):
        require(self.scope_id==digest(self.contract) and self.contract['created']<=now()<self.contract['until'],'inactive')
        if self.import_end is not None:
            require(now()<self.import_end,'read_expired')

    def open_case(self,v):
        shape(v,'choice kind limit facts peer')
        require(self.head is None and v['choice']=='LOCAL_INFORMATION_ONLY','case_exists')
        kind=v['kind']
        require(kind in ('media','reference','site','sensor') and type(v['limit']) is int and 1<=v['limit']<=5,'scope')
        facts=v['facts']
        require(facts in self.fixtures[kind],'not_disclosed')
        if kind in ('site','reference'):
            p.endpoint(v['peer'])
            require(v['peer']['signer']!=self.card['signer'],'peer')
        else:
            require(v['peer'] is None,'no_peer')
        self.peer=v['peer']
        t=now()
        self.contract=dict(scope=SCOPE,owner=self.actor,conversation=self.conversation,created=t,until=t+900,
                           choice=v,signer=self.card['signer'])
        self.balance=dict(limit=v['limit'],free=v['limit'],spent=0,pending=0,released=0,
                          questions_left=int(kind=='sensor'),questions_used=0)
        self.log('OPEN','Local information only. No commercial or external action.',dict(contract=self.contract))
        self.scope_id=digest(self.contract)
        self.kind=kind
        self.facts=facts
        self.version=0

    def calculate(self,data,reason):
        self.current()
        changed=self.version==1
        require(self.version in (0,1) and not self.balance['pending'],'unresolved')
        graph=cw.plan(self.kind,changed)
        planned=len(graph)
        original=self.head
        operation=digest([self.scope_id,self.version,original,data])
        pre=dict(operation=operation,version=self.version+1,graph=graph,inputs=data,basis=original,reason=reason)
        if planned>self.balance['free']:
            self.log('LIMIT',f"Stopped before dispatch. Need {planned} units, {self.balance['free']} free. Prior output retained.",pre)
            self.scope_id=None
            return None
        require(self.phase not in ('RESERVED','RETURN'),'phase_pending')
        self.log('RESERVED','Reserved the complete admissible phase.',pre,hold=planned)
        if not changed:
            self.native=cw.Task(self.domains.build,self.contract,data,self.current)
        else:
            snap=self.native.context().snapshot
            require(snap.usage.compute_units==self.balance['spent'] and
                snap.policy.max_compute_units-snap.usage.compute_units>=planned and
                snap.current_revision_id==self.record['account']['current_revision_id'],'native_remaining')
        # A failure after reservation leaves the whole unconfirmed phase unavailable.
        self.current()
        proof=self.native.run(data,graph)
        used=proof['account']['usage']
        require(used['compute_units']==self.balance['spent']+planned and used['revisions']==self.version
                and not any(used[k] for k in ('model_calls','children','reserved_children')),'common_balance')
        material=dict(operation=operation,proof=digest(proof),result=proof['result'],prior=original,
            task=proof['task'],version=self.version+1,budget=self.scope_id)
        review=check_root(self.actor,material,dict(complete=len(proof['attempts'])==planned,
                         bound=self.scope_id==digest(self.contract),same_task=proof['task']==self.native.task))
        self.current()
        self.record=proof
        self.version+=1
        self.log('RETURN','Accepted local result. '+raw(proof['result']).decode(),
                 dict(material=material,native=proof,review=review),settle=planned)
        self.review=review
        return proof['result']

    def media(self):
        f=self.facts
        state=self.phase
        require(self.sink is not None,'sink')
        if state=='OPEN':
            count=f['split']
            result=self.calculate(dict(photo=f['photo'],frames=dict(frames=f['frames'],cursor=0,end=count,
                audio=True),preview=dict(required=f['required'])),'open generated preview')
            if result is None:
                return
            receipt=self.sink.feed([pcm(i,f['width']) for i in range(result['count'])])
            require(receipt['samples']==count*f['width'],'audio_account')
            self.first=self.media_view(receipt,0)
            self.log('PLAYING','Photo ready. Audio and video observed.',self.first)
            return
        require(state=='PLAYING','media_state')
        loss=self.sink.loss()
        require(loss['eof'] and loss['pid']==self.first['sink']['pid'],'still_live')
        fault=self.media_view(self.first['sink'],0)
        require(fault==self.first,'lost_photo')
        self.log('LOSS','AudioSink disconnected. Media paused. Photo retained.',dict(observed=loss,view=fault))
        if f['required']:
            self.log('REQUIRED','Cannot finish without required audio. Photo retained.',fault)
            self.scope_id=None
            return
        self.old=self.record
        end=len(f['frames'])
        result=self.calculate(dict(frames=dict(frames=f['frames'],cursor=fault['frames'],end=end,audio=False),
            preview=dict(required=f['required'])),'observed audio loss')
        if result is not None:
            last=self.media_view(self.first['sink'],1)
            require(last['photo']==fault['photo'] and result['count']==end and last['samples']==fault['samples'],
                    'continuation')
            self.log('SILENT','Finished the remaining frames silently. Original photo retained.',last)
            self.scope_id=None

    def media_view(self,sink,revised):
        current=self.record
        base=self.old if revised else current
        photo=base['rows']['photo']
        output=json.loads(photo['result']['output'][0]['value'])
        require(digest(output)==current['result']['photo'],'photo_return')
        tasks=([base,current] if revised else [base])
        return dict(photo=dict(content=digest(output),result=photo['result']['result_id'],
                    invocation=photo['invocation']['invocation_id'],
                    count=sum('photo' in run['rows'] for run in tasks)),sink=sink,
                    frames=current['result']['count'],samples=sink['samples'],
                    frame_hashes=[digest(tile) for run in tasks for tile in
                        json.loads(run['rows']['frames']['result']['output'][0]['value'])['tiles']])

    def measure(self,observations):
        require(self.version<2 and self.phase in ('OPEN','SHARED') and observations in self.fixtures['batches'],'observations')
        require(self.version==0 or observations!=self.record['result']['observations'],'duplicate')
        data=dict(batch=observations,correction=None)
        if not self.version:
            data['datum']=self.facts['reference']
        self.calculate(data,'independent reference sample')

    def read_request(self,v):
        require(self.phase in ('OPEN','ASSESSED') and self.version<2 and v=='READ_CURRENT_ONCE','read_scope')
        q=self.sign('request',dict(case=self.scope_id,prior=self.prior,version=self.version+1,
                    source=self.peer['signer'],choice=v,issued=now(),until=self.contract['until']))
        self.open_read=q
        self.log('READ','Read one signed calibration for this revision.',dict(request=q))
        return q

    def share(self,v):
        require(self.phase=='RETURN','no_current_source')
        shape(v,'request choice')
        req=v['request']
        q=p.verify(self.peer,SCOPE+'.request',req)
        t=now()
        require(q['source']==self.card['signer'] and q['version']==self.version and q['prior']==self.prior and
                q['issued']<=t<q['until'] and q['choice']=='READ_CURRENT_ONCE' and
                v['choice']=='SHARE_THIS_REVISION','other_read')
        r=self.record
        ident=r['artifact']['artifact_id']
        tm=g5.drs.drs_time_envelope_to_plain_data_v01(g5.drs.build_drs_time_envelope_v01(
            pt_created_at=t,kt_as_of=t,et_observed_at=t,ct_context_anchor=t,ttl_seconds=300,valid_from=t,valid_to=t+300,
            source_observed_at=t,source_reported_at=t,system_ingested_at=t,system_verified_at=t,
            freshness_policy_id='freshness:gate5:source'))
        body=dict(version='g51.body.v01',source_record_ref='record:'+self.scope_id,source_revision=self.version,
                  unit_id=g5.UNIT,quantity_id=g5.QUANTITY,source_work_ref=ident,
                  source_review_ref=self.review['result']['decision_id'],time_envelope=tm,ttl_base='pt_created_at',
                  source_lineage_refs=self.lineage()+[ident],
                  **{k:r['result'][k] for k in ('reference','observations','n','total','correction')})
        g5.validate('body',body)
        answer=self.sign('body',dict(request=digest(req),body=body,until=min(q['until'],t+300,self.contract['until'])))
        self.prior=digest(answer)
        self.shared=ident
        self.log('SHARED','Returned the requested local calibration.',dict(input=v,answer=answer))
        return answer

    def lineage(self):
        return [self.shared] if self.prior else []

    def accept_body(self,answer):
        require(self.phase=='READ' and self.open_read is not None,'read_first')
        q=self.open_read
        response=p.verify(self.peer,SCOPE+'.body',answer)
        b=response['body']
        g5.validate('body',b)
        require(response['request']==digest(q) and b['source_revision']==self.version+1
                and b['source_lineage_refs']==self.lineage()+[b['source_work_ref']]
                and b['unit_id']==g5.UNIT and b['quantity_id']==g5.QUANTITY,'read_binding')
        require(not self.version or (self.record_ref==b['source_record_ref'] and self.reference==b['reference']),
                'wrong_series')
        calc=g5.calibration(b['reference'],b['observations'])
        require(all(b[k]==v for k,v in calc.items()),'calibration')
        self.import_end=response['until']
        require(b['time_envelope']['valid_from']<=now()<self.import_end<=min(q['value']['until'],
                b['time_envelope']['valid_to']),'expired_body')
        local=check_root(self.actor,dict(inquiry=digest(q),response=digest(answer),subject=self.scope_id),
                         dict(fresh=now()<self.import_end,current=self.open_read==q))
        self.log('IMPORTED','Current source accepted for local calculation only.',dict(answer=answer,review=local))
        self.shared=b['source_work_ref']
        self.record_ref,self.reference=b['source_record_ref'],b['reference']
        self.prior=digest(answer)
        self.open_read=None
        data=dict(imported=dict(offset=b['correction'],read=self.prior),assessment=None)
        if not self.version:
            data['samples']=self.facts
        result=self.calculate(data,'current calibration')
        if result:
            require(result['adjusted']==g5.corrected(self.facts['values'],b['correction'])['corrected'],'mean')
            self.log('ASSESSED',result['verdict'],dict(read=self.prior,result=result))
            self.import_end=None

    def sensor(self,v):
        f=self.facts
        if self.phase=='OPEN':
            require(v=='ASK_FOR_CONTEXT_ONCE' and self.balance['questions_left']==1,'optional')
            self.calculate(dict(rule=f['rule'],observations=f['first'],reading=None),'first pair')
            if self.scope_id is None:
                return
            request=self.sign('clarification',dict(case=self.scope_id,context=digest(self.record['result']),
                question='Is there context for this pair?',choice=v))
            self.request=request
            self.log('PENDING','Optional context requested. Answer unknown.',dict(request=request),questions=1)
            return request
        require(self.phase=='PENDING' and v in self.fixtures['arrivals'],'arrival')
        key=digest(v['rows'])
        require(v['tick']>=f['first']['tick'] and all(r['observed']<=v['tick'] for r in v['rows']),'time')
        duplicate=key==digest(f['first']['rows'])
        expired=any(v['tick']-r['observed']>f['rule']['age'] for r in v['rows'])
        if duplicate or expired:
            require(not self.redelivered,'already_recorded')
            self.redelivered=True
            if duplicate and expired:
                reason='Repeated pair. At least one observation has expired.'
            elif duplicate:
                reason='Repeated pair. Both observations are still within the age limit.'
            else:
                reason='New pair. At least one observation has expired.'
            self.log('STALE',reason,dict(delivery=v))
            self.phase='PENDING'
            return
        require(all(r['observed']>f['first']['tick'] for r in v['rows']),'overlap')
        result=self.calculate(dict(observations=v,reading=None),'fresh pair during pending question')
        if result:
            self.log('LOCAL','Local assessment before the optional reply.',dict(result=result))

    def late(self,v):
        require(self.phase=='LOCAL' and v['request']==digest(self.request) and
                v['context']==self.request['value']['context']!=digest(self.record['result']),'late_context')
        self.log('HISTORICAL','Late context archived. Local assessment unchanged.',dict(reply=v,current=self.record['result']))
        self.scope_id=None

    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'no_effects')
        with self.commands:
            op,v=data['action'],data['value']
            if op=='open':
                return self.open_case(v)
            require(self.scope_id is not None,'no_restored_authority')
            self.current()
            actions={'media':{'play':self.media},'sensor':{'observe':self.sensor,'late':self.late},
                     'site':{'request':self.read_request,'import':self.accept_body},
                     'reference':{'measure':self.measure,'share':self.share}}
            require(op in actions[self.kind],'wrong_scope')
            fn=actions[self.kind][op]
            if op=='play':
                require(v is None,'no_media_override')
                return fn()
            return fn(v)
