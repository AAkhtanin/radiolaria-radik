"""One bounded private catalog admission in Water. No seller registration on any network."""
import json
from config import pilot_genesis
from . import home_continuation as hc, public_documents as p, water_home as wh
from . import h11_work as w, h11_terms as terms
from .public_documents import require, shape, digest, raw

QUERY=terms.FIELDS+' nonce'
PURPOSE='INVOICE_COUNT_REVIEW'
KIND=terms.SCOPE+'.supplier'


def target(case):
    return dict(vendor=case['vendor'],sku=case['sku'],registry=case['registry'],
                revision=case['declaration']['revision'],purpose=PURPOSE)


def validate_request(q):
    require(type(q) is dict and set(q)==set(QUERY.split()),'minimum_fields')
    require(q['purpose']==PURPOSE and type(q['revision']) is int and q['revision']>0,'purpose')
    require(type(q['nonce']) is str and len(q['nonce'])==32,'nonce')


class SupplierHome(wh.WaterHome):
    def open_series(self,value):
        gate=pilot_genesis.build_facts(self.domains.build)[1]
        require(gate.get('h11_advisory')==terms.SCOPE and gate.get('supplier')==KIND,'supplier_scope')
        ref=super().open_series(value)
        self.series=json.loads(raw(self.series))
        return ref

    def pending_case(self,rows):
        i=sum('forecast' in x for x in rows)
        require(i<len(self.series['cases']),'no_target')
        case=self.series['cases'][i]
        return i,case

    def fallback(self,rows,i):
        return False

    def additional(self,earlier,i):
        return 0

    def consume(self,i,path):
        pass

    def request_vendor(self,v):
        shape(v,'revision fields consent')
        rows=self.records()
        require((self.phase in ('OPEN','CLOSED','REQUESTED') or self.fallback(rows,sum('forecast' in x for x in rows))) and v['consent']=='ASK_DIRECTORY_ONLY','no_inquiry')
        i,case=self.pending_case(rows)
        wanted=target(case)
        require(type(v['revision']) is int and v['revision'] in self.series['requests'][i],'unlisted_revision')
        require(v['fields']==QUERY.split(),'minimum_fields')
        sent=[x['question'] for x in rows if x.get('index')==i and 'question' in x]
        require(not any(t['value']['revision']==v['revision'] for t in sent),'already_sent')
        q=dict(wanted,revision=v['revision'],nonce=wh.secrets.token_hex(16))
        validate_request(q)
        self.consume(i,'MINIMAL')
        question=p.sign(self.folder/'domain-visitor',KIND+'.check',q)
        self.log('REQUESTED','Request only vendor evidence for invoice checking.',
                 dict(index=i,question=question,consent=v),questions=1)
        return question

    def statement(self,v):
        shape(v,'question choice')
        rows=self.records()
        require(v['choice']=='DISCLOSE_CURRENT_RECORD','registry_consent')
        query=v['question']
        validate_request(query['value'])
        q=p.verify(self.peer,KIND+'.check',query)
        validate_request(q)
        require(not any(x.get('nonce')==q['nonce'] for x in rows),'already_answered')
        record=self.series['directory'][str(q['revision'])]
        require(record['query']=={k:t for k,t in q.items() if k!='nonce'},'not_listed')
        material=dict(record['statement'],query=digest(query))
        root=hc.check_root(self.actor,material,dict(purpose=q['purpose']==PURPOSE,scope=set(q)==set(QUERY.split())))
        receipt=p.sign(self.folder/'domain-visitor',KIND+'.record',material)
        self.log('DISCLOSED','Signed vendor record only.',dict(nonce=q['nonce'],incoming=query,
                 receipt=receipt,root=root,choice=v['choice']),questions=1)
        return receipt

    def examine(self,v):
        shape(v,'receipt consent')
        rows=self.records()
        i,case=self.pending_case(rows)
        prior=[x for x in rows if 'entry' in x and x['entry']['accepted']]
        if v['receipt'] is None:
            require(self.phase=='CLOSED' and prior and v['consent']=='READ_ONCE','no_applicable_read')
            self.consume(i,'REUSE')
            receipt=prior[-1]['entry']['receipt']
            query=prior[-1]['entry']['query']
            origin=digest(prior[-1]['entry'])
        else:
            require(self.phase in ('REQUESTED','CHECKED') and v['consent']=='VERIFY_ONLY','not_waiting')
            receipt=v['receipt']
            query=None
            origin=None
        doc=p.verify(self.peer,KIND+'.record',receipt)
        if query is None:
            matches=[x['question'] for x in rows if 'question' in x and x['index']==i and digest(x['question'])==doc['query']]
            require(len(matches)==1,'other_query')
            query=matches[0]
        require(doc['query']==digest(query),'changed_source')
        require(not any(x.get('checked')==[i,doc['query']] for x in rows),'duplicate_result')
        facts=dict(route='vendor',target=target(case),query=doc['query'],tick=case['tick'],origin=origin)
        earlier=[x for x in rows if x.get('index')==i and 'inspection' in x]
        require(len(earlier)<max(1,len(self.series['requests'][i]))+self.additional(earlier,i),'check_limit')
        self.log('VALIDATING','Two bounded PURE steps for this document.',dict(index=i,consent=v['consent'],
                 document=receipt,facts=facts))
        proof=w.run(self.domains.build,self.current,self.actor,facts,'vendor',doc,self.contract['until'])
        result=proof['result']
        ok=result['result']['selection']=='ELIGIBLE_FOR_REVIEW'
        exact=all(raw(doc[k])==raw(z) for k,z in target(case).items())
        valid=exact and doc['standing']=='APPROVED' and doc['at']<=case['tick']<doc['until']
        root=hc.check_root(self.actor,result,dict(current=ok==valid,source=result['check']['source']==digest(doc),
                                                no_right=not result['result']['creates_permission']))
        self.current()
        self.log('CHECKED','Vendor evidence checked. Separate admission required.',
                 dict(index=i,checked=[i,doc['query']],inspection=proof,query=query,document=receipt,
                      eligible=ok,root=root,facts=facts))
        return dict(eligible=ok,head=self.head,reason=result['check']['failed'])

    def decide_vendor(self,v):
        shape(v,'head choice')
        rows=self.records()
        require(self.phase=='CHECKED' and v['head']==self.head,'old_review')
        i,case=self.pending_case(rows)
        legal=[x for x in rows if x.get('index')==i and x.get('eligible')]
        require(v['choice'] in ('DECLINE','ADMIT_THIS_REVIEW'),'owner_choice')
        yes=v['choice']=='ADMIT_THIS_REVIEW'
        require(not yes or len(legal)==1,'no_verified_vendor')
        chosen=legal[0] if legal else rows[-1]
        doc=p.verify(self.peer,KIND+'.record',chosen['document'])
        entry=dict(accepted=yes,choice=v,query=chosen['query'],receipt=chosen['document'],
                   work=digest(chosen['inspection']),index=i,invoice=digest(case))
        root=hc.check_root(self.actor,entry,dict(bound=entry['invoice']==digest(case),
            eligible=not yes or (target(case)==chosen['facts']['target'] and doc['at']<=case['tick']<doc['until']
            and doc['standing']=='APPROVED' and chosen['inspection']['result']['result']['selection']=='ELIGIBLE_FOR_REVIEW')))
        self.log('ENROLLED' if yes else 'REFUSED','Local invoice review only.' if yes else 'No supplier admission.',
                 dict(entry=entry,root=root))
        return self.head

    def forecast(self,v):
        rows=self.records()
        require(self.phase=='ENROLLED','not_enrolled')
        i,case=self.pending_case(rows)
        entry=rows[-1]['entry']
        require(entry['index']==i and entry['invoice']==digest(case) and entry['accepted'],'other_invoice')
        record=p.verify(self.peer,KIND+'.record',entry['receipt'])
        require(all(raw(record[k])==raw(t) for k,t in target(case).items()) and record['standing']=='APPROVED'
                and record['at']<=case['tick']<record['until'],'stale_supplier')
        shape(v,'shipment')
        require(v['shipment']==case['shipment'],'unexpected_shipment')
        case['declaration']={k:record[k] for k in ('vendor','sku','registry','at','until','revision','standing')}
        self.log('SCOPED','Review the admitted invoice.',dict(from_entry=digest(entry)))
        return super().forecast(v)

    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'local_only')
        if data['action'] in ('open','forecast','dispatch','accept','decide','reply'):
            return super().command(data,world)
        with self.commands:
            require(self.scope_id,'no_restored_authority')
            ops={'statement':self.statement} if self.role=='records' else dict(request_vendor=self.request_vendor,
                examine=self.examine,decide_vendor=self.decide_vendor)
            require(data['action'] in ops,'wrong_role')
            return ops[data['action']](data['value'])
