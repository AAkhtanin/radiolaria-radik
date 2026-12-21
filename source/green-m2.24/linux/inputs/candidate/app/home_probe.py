"""Independent synthetic learner. No purchase, effect, provider or remote connection."""
from . import home_continuation as hc, home_airline as home, use_memory as mem, airline_risk as risk, airline_work as aw
from .public_documents import require, digest, shape


class Learner(home.AirlineHome):
    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'local_only')
        with self.commands:
            op,v=data['action'],data['value']
            if op=='measure':
                return self.measure(v)
            require(op=='read','read_or_measure')
            return self.read(v)

    def measure(self,v):
        require(not self.head,'existing_measurement')
        s=v['scenario']
        require(s in self.fixtures and s['client']['risk']['history'] and v['choice']=='PROBE_ONCE','prospective_scope')
        t=hc.now()
        self.contract=dict(owner=self.actor,scope=risk.PURPOSE,created=t,until=t+900,conversation=self.conversation,
                           choice=dict(kind='probe',**v))
        law=s['client']['risk']['rule']
        src={k:risk.source(law,k) for k in law['trials']}
        require(len(src)==len({tuple(x['pieces']) for x in src.values()})==2,'distinct_trials')
        self.balance=dict(limit=2,free=2,pending=0,spent=0,released=0,questions_used=0,questions_left=0)
        prediction=dict(contract=self.contract,src=src)
        if 'investigate' in s['client']['risk']:
            prediction['forecast']=dict(good=[19,20],expected_trials=sorted(src),goal='geometric_use',
                                        prior=law['prior'],rule=digest(law),observed=None)
        self.log('TRIALS','Two synthetic clearance probes. No travel decision.',prediction)
        self.scope_id=digest(self.contract)
        self.log('RESERVED','Two PURE observations.',dict(inputs=digest(src)),hold=2)
        self.native=aw.Task(self.domains.build,self.contract,src,self.current)
        n=self.native.run(src,aw.plan('probe',False))
        self.current()
        items={}
        require(n['account']['usage']['compute_units']==len(n['attempts'])==2,'usage')
        for k,row in n['rows'].items():
            raw=home.decoded(row['invocation']['inputs'])
            observation=home.decoded(row['result']['output'])['value']
            length=sum(src[k]['pieces'])
            require(raw['data']==src[k] and raw['op']==k and observation['required']==length
                and observation['source']==digest(src[k]) and observation['good']==(length in range(law['standard']+1,law['extra']+1)),
                'measurement')
            items[k]=dict(trial=k,occurrence=digest([law['subject'],law['profile'],src[k]]),measurement=observation,
                result=row['result']['result_id'],receipt=digest(row))
        require(set(items)==set(src),'complete')
        ctx=dict(sequence=digest(self.contract),law=risk.context(s,self.card['signer']))
        material=dict(context=ctx,records=items,proof=digest(n),source=src)
        valid=hc.check_root(self.actor,material,dict(actual_outputs=True,complete=True))
        value=dict(context=ctx,key=ctx['sequence'],records=items,observed=t,at=hc.now(),receipt=digest(n),
            observation=digest(material),accepted=valid['result']['decision_id'])
        write=mem.write(self.domains,ctx['sequence'],value)
        self.log('MEASURED','Two observations recorded. A new read decision is required.',
            dict(native=n,material=material,post=valid,write=write),settle=2)
        self.scope_id=None
        return dict(record=write['payload'])

    def read(self,v):
        shape(v,'choice case mask')
        require(v['choice']=='READ_CONTEXT_ONCE' and self.head and self.native is None,'restart_and_current_read')
        events=self.history()
        require(len(events)>=3 and not self.balance['pending'] and self.balance['spent']==2,'incomplete_history')
        require(all(e['payload']['case']!=v['case'] for e in events[3:]),'already_read')
        s=self.contract['choice']['scenario']
        require(s in self.fixtures,'scope')
        ctx=dict(sequence=digest(self.contract),law=risk.context(s,self.card['signer']))
        require(v['mask'] in ([],['left'],['left','left'],['left','right']),'mask')
        t=hc.now()
        permission=home.p.sign(self.folder/'domain-visitor','use.context.v01',
            dict(case=v['case'],context=ctx,purpose='READ_OWN_COMPLETE_SEQUENCE',at=t,until=t+60,request=digest(v)))
        receipt=mem.select(self.domains,ctx,v['case'],permission)
        bundle,=receipt['observations']
        require(receipt['stored']==events[2]['payload']['write']['saved'] and
            digest(events[2]['payload']['material'])==bundle['observation'] and
            events[2]['payload']['material']['records']==bundle['records'] and
            bundle['receipt']==digest(events[2]['payload']['native']),'chain')
        records=[bundle['records'][k] for k in v['mask']]
        law=s['client']['risk']['rule']
        body=dict(case=v['case'],context=ctx['law'],writer=self.card['signer'],scope=risk.PURPOSE,
            at=s['tick'],until=law['until'],mask=v['mask'],standing='CURRENT',records=records,
            sequence=ctx['sequence'],descent=digest(receipt),valid_to=min(t+60,bundle['at']+900))
        require(hc.now()<body['valid_to'],'read_clock')
        risk.validate_reading(s,4,self.card,v['case'],body,s['tick'])
        signed=self.issue('history',body)
        self.log('READ','Local calibration evidence only. No decision inherited.',
            dict(case=v['case'],history=signed,receipt=receipt,request=v))
        return dict(card=self.card,document=signed)
