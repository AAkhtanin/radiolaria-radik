"""One explicit local seating profile. No external calls or downstream action."""
import json
from config import pilot_genesis
from . import home_continuation as hc, wedding_work as solver
from .public_documents import digest, raw, shape, require

def authorized(build):
    manifest,r=pilot_genesis.build_facts(build)
    require(r.get('wedding')==solver.SCOPE and r['r10_profile']=='ordinary'
            and r['execution_scope']=='R10_PRIVATE_LOOPBACK_ORDINARY'
            and r['reviewer']!=r['author'] and r['review_decision_sha256']
            and not r['model_or_effect_execution_allowed'] and r['source_inputs']==manifest['pins'],'wedding_review')
    return r['wedding_source']

def task(fixtures,label):
    require(label in fixtures['requests'],'wedding_request')
    entry=fixtures['requests'][label]
    p=fixtures['problem'] if 'revision' not in entry else fixtures['revisions'][entry['revision']]
    return dict(request_ref=entry['request_ref'],profile=entry['profile'],problem=p,problem_ref=digest(p),
                source_refs=sorted({r['source_ref'] for r in p['hard_conditions']}),bundle=p['source_bundle_hash'])

class WeddingHome(hc.LocalHome):
    def attach(self,fixtures):
        require(self.domains.profile=='ordinary' and digest(fixtures)==authorized(self.domains.build),'wedding_fixture')
        self.fixtures=json.loads(raw(fixtures))
        self.actor=self.domains.owner()
        self.card=self.domains.card()
        self.conversation=self.setting('conversation')
        self.scope_id=self.import_end=None
        self.phase=None
        self.history()

    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'wedding_local_only')
        with self.commands:
            action,value=data['action'],data['value']
            if action=='open':
                require(self.head is None and value=='ADVISE_ONLY','wedding_existing')
                self.contract=dict(scope=solver.SCOPE,owner=self.actor,conversation=self.conversation,
                    choice=value,source=digest(self.fixtures),created=hc.now(),until=min(self.domains.lease(),hc.now()+900))
                self.balance=dict(limit=6,free=6,spent=0,pending=0,released=0,questions_left=0,questions_used=0)
                self.log('OPEN','Seating advice for disclosed local examples.',dict(contract=self.contract))
                self.scope_id=digest(self.contract)
                return self.scope_id
            require(action=='solve' and self.scope_id is not None,'wedding_no_active_case')
            self.current()
            require(digest(self.fixtures)==self.contract['source']==authorized(self.domains.build),'wedding_source_changed')
            last=self.head
            rows=self.history()
            require(self.head==last and not self.balance['pending'],'wedding_unsettled')
            case=task(self.fixtures,value)
            require(not any(r['payload'].get('request')==case['request_ref'] for r in rows),'wedding_already_submitted')
            if self.balance['free']<2:
                self.log('UNKNOWN','Insufficient remaining work for search and validation.',
                         dict(request=case['request_ref'],basis=digest(case),reason='LIMIT'))
                self.scope_id=None
                return dict(status='UNKNOWN',reason='LIMIT')
            self.log('RESERVED','Reserved search and independent verification.',
                     dict(request=case['request_ref'],case=case),hold=2)
            proof=solver.run(self.domains.build,self.current,self.actor,case,self.contract['until'])
            result=proof['result']
            checked=solver.verify_solution(case,result['check'])
            require(raw(result)==raw(checked),'wedding_home_result')
            material=dict(case=digest(case),proof=digest(proof),result=result,scope=self.scope_id)
            review=hc.check_root(self.actor,material,dict(complete=checked['check']['examined']==solver.COUNT,
                bound=checked['check']['binding']==digest(case),current=hc.now()<self.contract['until']))
            self.current()
            self.log(result['status'],'Seating '+case['profile']+' '+result['status']+'. '+raw(checked['check']).decode(),
                     dict(material=material,native=proof,review=review),settle=2)
            return result
