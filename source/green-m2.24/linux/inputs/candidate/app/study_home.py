"""Continuation Home, one local study per conversation. No automatic restoration."""
from . import home_continuation as hc, public_documents as p
from .public_documents import digest, require

class StudyHome(hc.LocalHome):
    def attach(self,facts,role):
        self.actor=self.domains.owner()
        self.card=self.domains.card()
        self.conversation=self.setting('conversation')
        self.scope_id=self.import_end=self.phase=None
        self.facts=facts
        self.role=role
        require(self.domains.profile=='ordinary' and role in self.roles,'seat')
        if self.history():
            self.phase=self.turn(self.head)['status']
            require(self.contract['role']==role and self.contract['facts']==digest(facts),'study_context')

    def begin(self,peer):
        p.endpoint(peer)
        require(not self.head and peer['signer']!=self.card['signer'],'independent_owner')
        self.contract=dict(owner=self.actor,role=self.role,card=self.card,peer=peer,created=hc.now(),
            until=min(hc.now()+1800,self.domains.lease()),facts=digest(self.facts),unit=self.unit)
        self.scope_id=digest(self.contract)
        self.current()
        amount=self.capacity()
        self.balance=dict(limit=amount,free=amount,spent=0,pending=0,released=0,questions_left=0,questions_used=0)
        self.log('OPEN','Private training only',dict(contract=self.contract))

    def resume(self,choice):
        require(not self.scope_id and self.head and choice=='REVIEW_THIS_CASE','new_scope_required')
        self.scope_id=digest(self.contract)
        self.current()
        self.log(self.phase,'Reopened for bounded review only',dict(reopened=self.head))

    def review(self,inputs):
        self.current()
        return hc.check_root(self.actor,dict(subject=self.scope_id,head=self.head,material=digest(inputs)),
            dict(fresh=hc.now()<self.contract['until'],local=self.contract['owner']==self.actor,
                 applicable=self.contract['facts']==digest(self.facts)))
    def payload(self,field):
        return next(row['payload'][field] for row in reversed(self.history()) if field in row['payload'])
    def command(self,action,value):
        if action=='open':
            return self.begin(value)
        if action=='restore':
            return self.resume(value)
        self.current()
        return self.step(action,value)
