"""One bounded, nonbinding investigation under a fresh kitchen decision."""
import secrets
import time

from . import bag_engine, bag_memory, bag_work, home_choices, home_pickup_wire as pickup
from . import native_authority, operation_record as ops, public_documents as p
from .home_risk import (Research, SCOPE, P, PREDICATE, VALIDATORS, applicable, bindings, check,
                        load, now, verify_entry)
from .public_documents import digest, raw, require, shape

LOT='bag.lot.v01'
ACCESS='READ_OWN_COMPLETE_SEQUENCE'


def offers(d,report_id,document,profile):
    report=home_choices.reopen(d.discovery,report_id)
    rule=d.discovery.get(report['rule'],'KITCHEN')['policy']
    d.discovery.source(report['scope'],'SEARCH')
    rows=report['candidates']
    require(report['status']=='LOWEST_COST' and 'supplier' in rule and len(rows)==2
            and all(not r['reasons'] and not home_choices.reasons(rule,r,time.time_ns())
                    and now()<r['supplier']['until'] for r in rows),'need_two_current_offers')
    first,second=sorted(rows,key=lambda r:r['price_minor'])
    target=first['seller']
    sender=d.discovery.history(first['read'])['opened']['listing']['value']['endpoint']
    value=p.verify(sender,LOT,document)
    require(report['lowest']==[target] and value['seller']==sender['signer']==target
            and value['listing']==first['listing'] and value['document']==first['document']
            and value['item']==first['item'] and value['unit']==rule['unit']
            and value['packing']==profile['packing'] and value['product']==rule['product'],'other_lot')
    applicable(value['issued'],value['until'],now())
    bound=min([d.lease(),value['until']]+[min(r['until'],r['supplier']['until']) for r in rows])
    model=dict(offers={r['seller']:dict(price=r['price_minor'],terms=r['terms'],qualified=True,
            available=r['available'],document=r['document'],listing=r['listing']) for r in rows},
            target=target,fallback=second['seller'],packing=value['packing'],lot=pickup.batch(value['lot']),
            budget=rule['ceiling_minor'])
    return dict(report=digest(report),model=model,peer=sender,until=bound)


def menu(case,buyer,document,profile,until):
    q,=profile['questions']
    target=document['value']['seller']
    base=dict(case=case,purpose=SCOPE,question=q,issuer=target,target=target,owner=buyer['signer'],
              buyer=buyer,subject=document,until=until)
    return dict(packaging=dict(base,work='research:'+digest(base)))


def answer_for(peer,wire,answer,head):
    w=wire['value']
    a=check(peer,'answer',answer,w['case'])
    require(a['operation']==w['operation'] and a['body_sha256']==digest(wire)
            and a['work']==w['item']['work'] and a['post']==digest(w['item']['subject'])
            and a['head']==w['head']==head and a['signal'] in bag_engine.SIGNALS and a['binding'] is False
            and w['at']<=a['at']<a['until']<=w['until'],'other_packaging_response')
    applicable(a['at'],a['until'],now())


class Packaging(Research):
    def sign(self,purpose,case,until,**fields):
        at=now()
        require(at<until<=self.d.lease(),'expired_study')
        return p.sign(self.d.home.folder/'domain-visitor',P+purpose,dict(signer=self.d.card()['signer'],
            scope=SCOPE,at=at,until=until,case=case,**fields))

    def lot(self,v):
        self.unstarted()
        shape(v,'lot packing status')
        service,=self.d.active.values()
        with self.d.db() as db:
            self.d.current(db,service)
        card=service['server'].card
        doc=service['document']
        x=doc['value']
        require(x['issuer']==card['signer'] and x['available']>0 and v['status'] in bag_engine.SIGNALS,
                'no_current_lot')
        assertion=dict(seller=x['issuer'],item=x['item'],product=x['product'],unit=x['terms']['unit'],
            packing=v['packing'],lot=pickup.batch(v['lot']),listing=digest(service['listing']),
            document=digest(doc),issued=now(),until=x['until'])
        result=p.sign(service['server'].store,LOT,assertion)
        self.peer=dict(public=result,status=v['status'])
        return result

    def respond(self,db,wire):
        service,=self.d.active.values()
        self.d.current(db,service)
        card=service['server'].card
        item=wire['value']['item']
        case=item['case']
        buyer=item['buyer']
        v=check(buyer,'request',wire,case)
        row=db.execute('SELECT body,answer FROM research_answers WHERE op=?',(v['operation'],)).fetchone()
        if row:
            return ops.replay(row,wire)
        applicable(v['at'],v['until'],now())
        g=check(buyer,'grant',v['grant'],case)
        permit=check(buyer,'permit',v['permit'],case)
        doc=self.peer['public']
        lot=p.verify(card,LOT,doc)
        applicable(lot['issued'],lot['until'],now())
        require(lot['document']==digest(service['document']) and lot['listing']==digest(service['listing'])
                and digest(g['profile'])==bindings(self.d)['bag_profile']
                and g['choice']=='COMPARE_AND_SCHEDULE' and buyer['signer']!=card['signer']
                and g['menu']==menu(case,buyer,doc,g['profile'],g['until'])
                and g['menu']['packaging']==item==permit['item']
                and permit['grant']==digest(v['grant']) and v['head']==permit['head']
                and g['at']<=permit['at']<=v['at']<v['until']==permit['until']==g['until']<=lot['until']
                and permit['action']=='ASK_ONCE' and v['operation']==digest([case,item['work'],digest(v['permit'])]),
                'packaging_scope')
        answer=p.sign(service['server'].store,P+'answer',dict(signer=card['signer'],case=case,
            at=now(),until=v['until'],scope=SCOPE,operation=v['operation'],work=item['work'],
            head=v['head'],post=digest(doc),body_sha256=digest(wire),binding=False,signal=self.peer['status']))
        answer_for(card,wire,answer,v['head'])
        db.execute('INSERT INTO research_answers VALUES(?,?,?,?)',(v['operation'],case,raw(wire),raw(answer)))
        return answer

    def start(self,v):
        self.unstarted()
        shape(v,'choice report profile lot memory')
        profile=v['profile']
        require(v['choice']=='COMPARE_AND_SCHEDULE' and v['memory']==ACCESS and profile['slots']==1
                and digest(profile)==bindings(self.d)['bag_profile'],'study_scope')
        buyer=self.d.card()
        record=offers(self.d,v['report'],v['lot'],profile)
        case=secrets.token_hex(16)
        ctx=bag_memory.context(self.d,record['model']['target'],v['lot']['value']['item'],profile['packing'])
        permit=p.sign(self.d.home.folder/'domain-visitor','bag.context.v01',
            dict(case=case,context=ctx,at=now(),until=record['until'],purpose=ACCESS))
        proof=bag_memory.select(self.d,ctx,case,permit)
        until=record['until']
        if proof['observations']:
            until=min(until,proof['stored']['content']['record']['time_envelope']['valid_to'])
        grant=self.sign('grant',case,until,profile=profile,choice=v['choice'],intent=digest(v),
            plan=digest(record),memory=digest(proof),menu=menu(case,buyer,v['lot'],profile,until))
        b=dict(case=case,request=v,plan=record,memory=proof,grant=grant,head=None,history=[],events=[],
               state='OPEN',left=profile['slots'],paid=0,queue=[],journal={},sends=[],queries=[],late=[])
        self.d.home.append('Compare one pickup and at most one packaging inquiry. No purchase.',
                           'BAG_NEED',case=case,grant_sha256=digest(grant))
        with self.d.db() as db:
            db.execute('INSERT INTO research_need VALUES(1,?)',(raw(b),))
        self.active=digest(grant)
        return grant

    def demand(self,b):
        buyer=self.d.card()
        g=check(buyer,'grant',b['grant'],b['case'])
        applicable(g['at'],g['until'],now())
        v=b['request']
        require(self.active==digest(b['grant']) and digest(v)==g['intent'] and not self.d.procurement.managed()
                and g['memory']==digest(b['memory']) and g['plan']==digest(b['plan'])
                and g['menu']==menu(b['case'],buyer,v['lot'],g['profile'],g['until'])
                and offers(self.d,v['report'],v['lot'],v['profile'])==b['plan'],'research_no_authority')
        return b['plan'],g

    def calculation(self,b,mode,answer=None):
        rec,g=self.demand(b)
        mem=b['memory']
        ctx=mem['permission']['value']['context']
        pk=dict(case=b['case'],owner=self.d.owner(),previous=b['head'],revision=len(b['history'])+1,
            until=g['until'],intent=g['intent'],conditions=dict(current=True,allowed=True,context=ctx,
                observations=mem['observations'],opened=mem.get('descent',{}).get('opened_payload_fingerprints',[])),
            mode=mode,anchor=digest(b['grant']),profile=g['profile'],model=rec['model'],menu=g['menu'],
            answer=answer,paid=b['paid'],policy=b.get('policy'))
        def current():
            with self.d.db() as db:
                require(load(db)==b and self.active==digest(b['grant']) and not self.d.procurement.managed(),
                        'changed_head')
            applicable(g['at'],g['until'],now())
        work=bag_work.run(self.d.build,current,pk)
        self.demand(b)
        result = work['summary']
        text = 'Research only. '
        if mode=='UPDATED':
            text += f"Observed {result['signal']}. Review {result['recommend']}. Research cost {b['paid']}. No consent."
        else:
            text += f"Policy {result['policy']}. Modeled inquiry cost {result['fee']}. No financial authority."
        m = dict(**self.d.owner(),scope=SCOPE,case=b['case'],issued=now(),until=g['until'],
                 basis=digest(pk),mode=mode,before=b['head'],text=text,result=result,proof=digest(work),
                 producer=work['rows']['compare']['result']['result_id'],
                 parent=work['rows']['present']['result']['result_id'])
        ref = digest(m)
        review = native_authority.root_plain(native_authority.root_review(
            'candidate:'+ref,m,{k:True for k in VALIDATORS.split()},m['issued'],transaction_id='transaction:'+ref,
            predicate=PREDICATE,subject=PREDICATE,owning_root_id='root:green:installation:'+m['installation']))
        require(review['result']['decision']=='ACCEPT' and not review['result']['permission_created'],'research_root')
        statement = p.sign(self.d.home.folder/'domain-visitor',P+'finding',dict(material=m,
                           decision=review['result']['decision_id'],root_sha256=digest(review)))
        record = dict(packet=pk,work=work,text=text,receipt=dict(statement=statement,review=review))
        verify_entry(self.d.card(),record,b['case'])
        return record

    def publish(self,db,b,record):
        pk = record['packet']
        m = verify_entry(self.d.card(),record,b['case'])
        require(pk['mode'] in ('FORECAST','UPDATED') and pk['previous']==b['head']
                and pk['revision']==len(b['history'])+1,'superseded')
        self.demand(b)
        prior, = db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()
        turn = dict(conversation=self.d.home.setting('conversation'),owner=m['owner'],predecessor=prior,
                    observed_ns=time.time_ns(),status='RESEARCH_'+m['mode'],case=b['case'],
                    text=m['text'],record=record)
        key = digest(turn)
        applicable(m['issued'],m['until'],now())
        db.execute('INSERT INTO turns(id,body) VALUES(?,?)',(key,raw(turn)))
        b['history'].append(key)
        b['head'] = key
        return dict(id=key,receipt=digest(record['receipt']),finding=m['result'])

    def history(self):
        with self.d.db() as db:
            b = load(db)
        if not b:
            return None

        buyer=self.d.card()
        g=check(buyer,'grant',b['grant'],b['case'])
        require(g['memory']==digest(b['memory']) and g['plan']==digest(b['plan'])
                and g['intent']==digest(b['request']),'other_history')
        previous = None
        rows = []
        for key in b['history']:
            turn = self.d.home.turn(key)
            record = turn['record']
            m = verify_entry(buyer,record,b['case'])
            require(m['before']==previous and m['text']==turn['text'],'broken_history')
            rows.append(dict(id=key,receipt=digest(record['receipt']),summary=m['result'],mode=m['mode'],
                             text=turn['text'],until=m['until']))
            previous = key
        require(previous==b['head'],'history_head')
        return dict(case=b['case'],head=b['head'],history=rows,state=b['state'],left=b['left'],
                    modeled_cost=b['paid'],financial=0,queue=b['queue'],sends=b['sends'],late=len(b['late']),
                    reads=len(b['queries']),events=b['events'],advisory=True,
                    scope=bool(self.active and now()<g['until'] and b['state'] not in ('RESOLVED','STOPPED')),
                    expired=now()>=g['until'])


    def transition(self,db,b,op,v,record):
        if op in ('forecast','prepare','send'):
            return super().transition(db,b,op,v,record)
        rec,g=self.demand(b)
        state=b['state']
        if op=='claim':
            require(state=='OFFERED' and b['left']==1,'slot_spent')
            self.demand(b)
            require(v in g['menu'].values(),'unknown_request')
            offer = self.d.home.turn(b['head'])['record']
            finding = verify_entry(self.d.card(),offer,b['case'])['result']
            require(finding['request']==v['work'] and v==g['menu'][finding['question']],'lower_value')
            b.update(state='ALLOCATED',selected=v,left=0)
            return v

        require(op=='accept_answer' and state=='UNKNOWN','not_awaiting')
        row=b['journal']['research']
        answer_for(rec['peer'],row['body'],v,b['head'])
        out=self.publish(db,b,record)
        row.update(state='ANSWERED',receipt=v)
        b.update(state='RESOLVED')
        return out

    def command(self,op,v):
        review=bindings(self.d)
        require(not self.d.procurement.managed(),'outside_research')
        if op=='remember':
            self.unstarted()
            shape(v,'id profile purpose')
            require(digest(v['profile'])==review['bag_profile'] and v['purpose']=='STORE_INSPECTION',
                    'store_permission')
            return bag_memory.write(self.d,v['id'],v['profile']['packing'])
        if op=='lot':
            return self.lot(v)
        if op=='start':
            return self.start(v)
        if op=='respond':
            with self.d.db() as db:
                db.execute('BEGIN IMMEDIATE')
                return self.respond(db,v)
        require(op in ('forecast','claim','prepare','send','accept_answer'),'study_command')
        with self.d.db() as db:
            b=load(db)
        require(b,'no_study')
        rec,g=self.demand(b)
        prior=raw(b)
        record=None
        if op=='forecast':
            require(b['state']=='OPEN','already_compared')
            record=self.calculation(b,'FORECAST')
        if op=='accept_answer':
            require(b['state']=='UNKNOWN','not_awaiting')
            answer_for(rec['peer'],b['journal']['research']['body'],v,b['head'])
            record=self.calculation(b,'UPDATED',answer=v)
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            require(raw(load(db))==prior,'generation_conflict')
            result = self.transition(db,b,op,v,record)
            b['events'].append(dict(op=op,at=now(),state=b['state'],input=digest(v),result=digest(result),
                                    head=b['head'],left=b['left'],paid=b['paid']))
            require(db.execute('UPDATE research_need SET state=? WHERE id=1 AND state=?',
                               (raw(b),prior)).rowcount==1,'generation_conflict')
        if b['state'] in ('RESOLVED','STOPPED'):
            self.active=None
        return result
