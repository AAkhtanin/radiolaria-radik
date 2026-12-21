"""Isolated Home front end to the G54D1 finite peer contract."""
from pathlib import Path
from candidate_domain import run as g
from .study_home import StudyHome, digest, require

class PitchHome(StudyHome):
    roles=('publisher','requester')
    unit='LOCAL_EVENT'
    def capacity(self):
        return 5
    def requests(self):
        a=self.facts['request']
        b=dict(a,revision=a['revision']+1,owner_approval_ref='decision:shift:home12',
            sessions=[dict(t,allow_shift_minutes=30 if t['start'].startswith('2027-01-08') else 0) for t in a['sessions']])
        c=dict(b,operation='CONFIRM_MOCK_BOOKING',owner_approval_ref='decision:book:home12')
        return [a,b,c,c,dict(c,operation='VERIFY_EXISTING')]

    def connect(self,store,output,streams):
        self.current()
        self.store=store
        self.output=output
        self.streams=streams
        store.mkdir(exist_ok=True)
        output.mkdir()
        # Project references need a letter-led namespace. Keep the full
        # certificate fingerprint as eight unambiguous 32-bit groups.
        def who(peer):
            key=peer['signer']
            return 'root:'+'.'.join(key[i:i+8] for i in range(0,64,8))
        local=who(self.card)
        peer=who(self.contract['peer'])
        self.policy=dict(local_root=local,peer_root=peer,publish_enabled=True,release_enabled=True,
            accept_football=True,recipients=[peer],status='ACTIVE',ttl_seconds=300,max_source_age=300,
            shift_approvals=[],book_approvals=[])
        g.validate_policy(self.policy)
        self.keys=g.boot(self.role,self.policy,g.PipeChannel(*streams,output),output)
        self.authorized=False
        if self.role=='publisher':
            contexts={}
            for r in self.requests():
                contexts[g.task_ref(r)]=dict(requester=peer,object_id=g.object_ref(r),
                    purpose='FOOTBALL_'+r['operation'],uses=['LOCAL_CONTEXT'],source_revision=self.facts['inventory']['revision'])
            self.meter=g.x.PublisherBudget(store/'publisher_budget.json',contexts)
            self.sequence=dict(requests=sum(row['payload'].get('wire_in',0) for row in self.history()))
        self.log(self.phase,'Bound inherited peer channel',dict(keys=self.keys[2:],policy=self.policy))

    def step(self,action,v):
        require(action=='event' and self.balance['pending']==0,'unresolved')
        n=self.balance['spent']
        require(n<5 and self.phase==('OPEN','NO_COMPLETE_OFFER','OFFER_READY','MOCK_BOOKED','MOCK_BOOKED')[n],
                'previous_result')
        decisions=('FIND_EXACT','ALLOW_JAN8_PLUS_30','CONFIRM_MOCK_BOOKING','CHECK_REPEAT','VERIFY_EXISTING')
        require(v==decisions[n] or (n==0 and v=='FIND_REVOKED'),'separate_decision')
        a,b,c,_,_=self.requests()
        r=self.requests()[n]
        pol=dict(self.policy,status='REVOKED' if v=='FIND_REVOKED' else 'ACTIVE')
        if n==1:
            pol.update(shift_approvals=[dict(approval_ref=b['owner_approval_ref'],request_sha256=g.c.sha(b),
                previous_request_sha256=g.c.sha(a))])
        if n==2:
            prior=self.payload('report')
            require(prior['receipt_ref'] is None and prior['request_revision']==b['revision']
                and len(prior['slots'])==3 and prior['total_minor']<=b['budget_minor'],'current_offer')
            pol.update(book_approvals=[dict(approval_ref=c['owner_approval_ref'],request_sha256=g.c.sha(c),
                offer_request_sha256=g.c.sha(b))])
        if n>=3:
            require(self.payload('report')['receipt_ref'],'no_original')
        g.validate_policy(pol)
        event=dict(event_id='home'+str(n),request=r)
        if self.role=='publisher':
            event['inventory']=self.facts['inventory']
        signed=self.sign('pitch',dict(role=self.role,choice=v,source=self.head,event=digest(event),policy=digest(pol)))
        self.log('PENDING','Reserved one local event',dict(decision=signed,policy=pol,review=self.review(signed)),hold=1)
        folder=self.output/str(n)
        folder.mkdir()
        g.save(folder/'original_event.json',event)
        channel=g.PipeChannel(*self.streams,folder)
        cap,keys,public,peer=self.keys
        self.current()
        if self.role=='publisher':
            report=g.publisher_event(event,pol,self.store,folder,channel,cap,keys,public,peer,self.meter,self.sequence)
        else:
            report=g.requester_event(event,pol,self.store,folder,channel,cap,keys,peer)
        require(report['request_ref']==r['request_id'] and report['request_revision']==r['revision'],'wrong_result')
        if n>=3:
            last=self.payload('report')
            require(all(report[k]==last[k] for k in ('receipt_ref','slots','total_minor')),'history_changed')
        self.log(report['status'],report['status'],dict(report=report,wire_in=channel.received,
            wire_out=channel.sent,review=self.review(report)),settle=1)
        return report['status']
