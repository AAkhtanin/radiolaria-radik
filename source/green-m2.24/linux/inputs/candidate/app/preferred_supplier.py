"""One prospective SH-2041 decision within an isolated Water series."""
from .resolution_supplier import ResolutionSupplier
from .h11_supplier import p, digest, raw, shape, require, KIND, QUERY, target
from . import buyer_step as bs


class PreferredSupplier(ResolutionSupplier):
    pending=None
    chosen=False

    def second(self,i):
        return i==1 and self.series.get('next_step')=='same_revision_v1'

    def fallback(self,rows,i):
        return (self.second(i) and self.pending and self.phase=='CHECKED' and
                rows[-1].get('index')==i and rows[-1].get('eligible') is False and
                rows[-1]['facts']['origin'] is not None)

    def additional(self,earlier,i):
        return int(self.second(i) and self.chosen=='MINIMAL' and len(earlier)==1 and
                   earlier[0]['facts']['origin'] is not None and earlier[0]['eligible'] is False)

    def consume(self,i,path):
        if not self.second(i):
            return
        if path=='REUSE' and not self.pending and not self.chosen:
            # Diagnostic read under READ_ONCE only, never an alternative action.
            rows=self.records()
            prior,=[r['entry'] for r in rows if 'entry' in r and r['entry']['accepted']]
            old=p.verify(self.peer,KIND+'.record',prior['receipt'])
            require(old['revision']!=target(self.series['cases'][i])['revision'],'missing_step')
            return
        require(self.pending,'missing_step')
        step,ticket=self.pending
        step.use(ticket,path)
        self.pending=None
        self.chosen=path

    def choose_source(self,v):
        shape(v,'inspect fields consent')
        rows=self.records()
        i,case=self.pending_case(rows)
        require(self.second(i) and self.phase in ('CLOSED','CHECKED') and not self.pending
                and not self.chosen and type(v['inspect']) is bool,'not_source_step')
        subject=dict(task=digest(case),head=self.head,issuer=self.peer['signer'],scope=self.scope_id)
        def inspect(rights):
            history=self.records()
            n,current=self.pending_case(history)
            require(n==i and subject==dict(task=digest(current),head=self.head,issuer=self.peer['signer'],
                                           scope=self.scope_id),'source_changed')
            goal=target(current)
            tick=current['tick']
            inspect=rights['inspect']
            valid=equal=False
            entry=None
            rejected=None
            if self.phase=='CHECKED':
                last=history[-1]
                require(not inspect and last.get('eligible') is False and last['index']==n and
                        last['facts']['origin'] is not None,'unexpected_inspection')
                rejected=digest(last['inspection'])
            elif inspect:
                entry,=[r['entry'] for r in history if 'entry' in r and r['entry']['accepted']]
                statement=p.verify(self.peer,KIND+'.record',entry['receipt'])
                old=p.verify(self.card,KIND+'.check',entry['query'])
                valid=(statement['query']==digest(entry['query']) and
                       all(raw(statement[k])==raw(x)==raw(old[k]) for k,x in goal.items()) and
                       statement['standing']=='APPROVED' and statement['at']<=tick<statement['until'])
                # The admitted directory has exactly one statement per issuer and revision.
                equal=valid and not any(r.get('index')==n and 'inspection' in r for r in history)
            fields=rights['fields']==QUERY.split()
            facts=dict(inspect=inspect,valid=valid,equal=equal,minimal=fields,
                       consent=rights['consent']=='MINIMAL_IF_NEEDED',
                       room=self.balance['questions_left']>=2 and goal['revision'] in self.series['requests'][n])
            return facts,dict(target=goal,tick=tick,balance=self.balance,entry=entry,rejected=rejected)
        step=bs.Step(self,'supplier',subject,self.contract['until'],v,inspect,self.ordinal)
        step.advise(False)
        ticket=step.advise(True)
        choice=ticket['value']['selection']
        if choice in ('MINIMAL','REUSE'):
            self.pending=(step,ticket)
        else:
            if choice=='WAIT':
                step.use(ticket,choice)
            else:
                step.revoke()
            self.chosen='STOP'
        return choice

    def command(self,data,world):
        if data['action']!='choose_source':
            return super().command(data,world)
        with self.commands:
            shape(data,'action value')
            require(self.scope_id and self.role=='buyer' and world is None,'no_local_choice')
            return self.choose_source(data['value'])
