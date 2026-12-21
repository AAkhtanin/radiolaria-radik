"""Purpose-specific, local insurance evidence on Water's existing Home journal."""
from config import pilot_genesis
from . import water_home as wh, home_continuation as hc, public_documents as p
from . import cover_terms as c, cover_work as w
from .public_documents import digest, shape, require

class CoverHome(wh.WaterHome):
    def open_series(self,v):
        shape(v,'peer series choice')
        require(self.head is None,'existing_series')
        _,gate=pilot_genesis.build_facts(self.domains.build)
        require(gate.get('coverage')==c.SCOPE and v['choice']=='REVIEW_CARGO_ONLY','coverage_review')
        p.endpoint(v['peer'])
        require(v['peer']['signer']!=self.card['signer'],'one_person')
        self.peer=v['peer']
        self.series=self.fixtures[v['series']]
        self.contract=dict(scope=c.SCOPE,role=self.role,owner=self.actor,peer=self.peer,series=v['series'],
            source=digest(self.fixtures),created=hc.now(),until=min(self.domains.lease(),hc.now()+900))
        n=self.series['limit']
        self.balance=dict(limit=n,free=n,spent=0,pending=0,released=0,questions_left=self.series['slots'],questions_used=0)
        self.log('OPEN','Local cargo determination. Readiness only.',dict(contract=self.contract))
        self.scope_id=digest(self.contract)
        return self.head

    def reply(self,v):
        shape(v,'query consent')
        rows=self.records()
        require(v['consent']=='REPLY_ONLY','no_release')
        q=p.verify(self.peer,c.SCOPE+'.question',v['query'])
        shape(q,c.QUERY)
        require(not any(row.get('nonce')==q['nonce'] for row in rows),'already_answered')
        record=self.series['evidence'][q['shipment']]
        require(record['request']=={k:x for k,x in q.items() if k!='nonce'},'other_request')
        body=dict(record['document'],query=digest(v['query']))
        root=hc.check_root(self.actor,body,dict(bound=body['query']==digest(v['query']),disclosed=True))
        answer=p.sign(self.folder/'domain-visitor',c.SCOPE+'.determination',body)
        self.log('ANSWER','Furnished existing determination only.',dict(nonce=q['nonce'],question=v['query'],
                receipt=answer,root=root),questions=1)
        return answer

    def ask(self,v):
        shape(v,'consent index')
        rows=self.records()
        require(self.phase in ('OPEN','CLOSED') and v['index']==sum('choice' in r for r in rows),'unexpected_step')
        s=self.series['cases'][v['index']]
        self.target=s['target']
        if s.get('reuse'):
            require(v['consent']=='RECHECK_ONLY','no_review')
            prior=[r for r in rows if 'receipt' in r and 'task' in r]
            require(prior and prior[0]['case']['target']['policy']==self.target['policy'],'no_receipt')
            self.query=prior[0]['question']
            self.previous=prior[0]['receipt']
        else:
            require(v['consent']=='ASK_ONLY','no_review')
            q={k:self.target[k] for k in c.QUERY.split() if k!='nonce'}
            q['nonce']=wh.secrets.token_hex(16)
            self.query=p.sign(self.folder/'domain-visitor',c.SCOPE+'.question',q)
            self.previous=None
        self.case=dict(target=self.target,tick=s['tick'],bound_query=digest(self.query))
        self.log('WAITING','Check the current decision, purpose and issuer.',dict(case=self.case,
            source='retained' if self.previous else 'fresh',question=self.query,consent=v),hold=2,questions=int(not self.previous))
        return None if self.previous else self.query

    def assess(self,v):
        shape(v,'receipt')
        rows=self.records()
        require(self.phase=='WAITING' and rows[-1]['case']==self.case,'not_waiting')
        if self.previous:require(v['receipt'] is None,'replacement')
        doc=self.previous or v['receipt']
        statement=p.verify(self.peer,c.SCOPE+'.determination',doc)
        require(statement['query']==digest(self.query),'other_answer')
        self.log('CHECKING','Reserved verification starts consumed.',dict(document=doc),settle=2)
        proof=w.run(self.domains.build,self.current,self.actor,self.case,'coverage',statement,self.contract['until'])
        self.current()
        checked=proof['result']['check']
        report=proof['result']['result']
        t=self.case['target']
        allowed=(statement['decision']=='APPROVED' and statement['start']<=self.case['tick']<statement['until']
                 and digest({k:statement[k] for k in t})==digest(t))
        ready=report['comparison']['selection']=='READY'
        material=dict(eligible=ready,report=report,checked=checked,source=digest(doc),native=digest(proof))
        root=hc.check_root(self.actor,material,dict(consistent=ready==allowed,source=checked['source']==digest(statement),
                   advisory=not report['issues_policy'],case=checked['basis']==digest(self.case)))
        self.log('REVIEWED','Ready for review.' if ready else 'Held. '+', '.join(checked['failed']),
            dict(task=proof,question=self.query,case=self.case,receipt=doc,root=root))
        return dict(head=self.head,ready=ready)

    def choose(self,v):
        shape(v,'head choice')
        rows=self.records()
        require(self.phase=='REVIEWED' and self.head==v['head'] and v['choice'] in ('ACK','DECLINE'),'old_review')
        eligible=rows[-1]['task']['result']['result']['comparison']['selection']=='READY'
        result='READY_FOR_REVIEW' if eligible and v['choice']=='ACK' else 'HELD'
        self.log('CLOSED',result+'. No issue or payment.',dict(choice=v,outcome=result,effect=False))
        return result

    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'local_only')
        with self.commands:
            op=data['action']
            if op=='open':return self.open_series(data['value'])
            require(self.scope_id,'no_restored_authority')
            ops={'reply':self.reply} if self.role=='records' else dict(ask=self.ask,assess=self.assess,choose=self.choose)
            require(op in ops,'wrong_role')
            return ops[op](data['value'])
