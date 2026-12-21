"""Current scope precedes the unchanged Water preference relation."""
from .h11_supplier import SupplierHome, hc, digest, p, shape, raw, require, pilot_genesis, KIND
from . import water_avf as a


class ResolutionSupplier(SupplierHome):
    def open_series(self,value):
        require(pilot_genesis.build_facts(self.domains.build)[1].get('strategic_supplier')==
                'green.h11.resolution.1','strategy_scope')
        return super().open_series(value)

    def log(self,kind,text,body,*args,**kwargs):
        if kind in ('ENROLLED','REFUSED','ABSTAINED'):
            i,case=self.pending_case(self.records())
            outside=dict(roles=['accounts','procurement'],values={a.OUT:[0,0]},
                         outside=[0,0],unresolved=[],epsilon=[0,0])
            before=dict(table=outside,comparison=a.gt.compare(outside))
            entry=body.get('entry')
            menu=dict(task=digest(case),index=i,before=before,after=before,
                      used=entry['work'] if entry else None,decision=digest(body))
            if kind=='ENROLLED':
                require(entry['accepted'] and entry['invoice']==digest(case),'other_invoice')
                doc=p.verify(self.peer,KIND+'.record',entry['receipt'])
                facts=dict(case,declaration={k:doc[k] for k in
                    ('vendor','sku','registry','at','until','revision','standing')})
                menu['after']=a.compare(facts,facts['receipt']['units'])
                require(menu['after']['approved'],'supplier_not_current')
            result=menu['after']['comparison']
            gate=hc.check_root(self.actor,menu,dict(current=menu['task']==digest(case),
                    excluded=(result['selection'] in result['feasible'] if kind=='ENROLLED' else
                              result['selection'] is None and result['status']=='NO_DEAL_NO_FEASIBLE'
                              and menu['after']['table']['values']=={a.OUT:[0,0]}),
                    no_release=not menu['after'].get('release')))
            body=dict(body,menu=menu,gate=gate)
        elif kind=='SCOPED' and 'from_entry' in body:
            parent=self.records()[-1]
            require(digest(parent['entry'])==body['from_entry'] and
                    parent['menu']['after']['approved'],'unadmitted_target')
            body=dict(body,menu_used=digest(parent['menu']))
        elif 'forecast' in body:
            enrolled,scope=self.records()[-2:]
            menu=enrolled['menu']
            require(scope['menu_used']==digest(menu) and menu['used']==enrolled['entry']['work']
                    and raw(menu['after'])==raw(body['forecast']['partial']),'strategy_drift')
            body=dict(body,menu_used=digest(menu))
        return super().log(kind,text,body,*args,**kwargs)

    def command(self,data,world):
        if data['action']!='abstain':
            return super().command(data,world)
        with self.commands:
            shape(data,'action value')
            v=data['value']
            shape(v,'fields choice')
            require(self.role=='buyer' and world is None and self.scope_id and self.phase=='OPEN'
                    and v['choice']=='STOP' and v['fields']!=['vendor','sku','registry','revision','purpose','nonce'],
                    'no_abstention')
            self.log('ABSTAINED','No admissible field set. No question.',dict(abstention=v))
            return self.head
