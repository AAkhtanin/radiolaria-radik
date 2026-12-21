"""Offline buyer and registry seats. Each uses the established signed Home journal."""
import json
import secrets
import time
from config import pilot_genesis
from . import home_continuation as hc, public_documents as p, water_avf as avf, water_work as work
from .public_documents import digest, raw, shape, require


RIGHTS='green.water.history.1'
PURPOSES={'NO_REUSE':[], 'COMPARE_GT':['strategic'], 'CHECK_COUNT':['outcome'],
          'REVIEW_CHOICES':['alignment'], 'FULL_REVIEW':list(avf.USES)}


def reference(owner,event):
    return dict(owner=owner,origin=event['origin'],digest=digest(event))


def project(turns,permission):
    """Derive fresh features from signed source events only. Never ingest a prior forecast as an event."""
    revoked={row['withdrawal']['source']['origin'] for row in turns if 'withdrawal' in row}
    uses=PURPOSES[permission['purpose']] if permission else None
    selected=[]
    cache=[]
    for row in turns:
        event=row.get('event')
        if not event or event['origin'] in revoked:
            continue
        if row.get('verified_vendor'):
            cache.append(row['verified_vendor'])
        if uses:
            keep=['context','route','origin','standing','at','until']+[avf.USES[k] for k in uses]
            selected.append({k:event[k] for k in keep})
    return selected,cache,uses,sorted(revoked)


def authorized(build,role):
    meta,review=pilot_genesis.build_facts(build)
    require(role in ('buyer','records') and review.get('water')==avf.SCOPE and review['r10_profile']=='ordinary'
            and review['execution_scope']=='R10_PRIVATE_LOOPBACK_ORDINARY'
            and review['reviewer']!=review['author'] and review['review_decision_sha256']
            and not review['model_or_effect_execution_allowed'] and review['source_inputs']==meta['pins'],'review')
    return review['water_sources'][role]


def seal(owner,body,checks):
    require(checks and all(checks.values()),'water_preconditions')
    key=digest(body)
    root=hc.native_authority.root_plain(hc.native_authority.root_review('water:'+key,body,checks,hc.now(),
        transaction_id='transaction:'+key,predicate='receipt_reconciliation',subject='radik:water',
        owning_root_id='root:green:installation:'+owner['installation']))
    require(root['result']['decision']=='ACCEPT' and not root['result']['permission_created'],'water_root')
    return root


def summary(plan):
    c=plan['partial']
    return dict(invoice=c['invoice'],matched=c['matched'],approved=c['approved'],received=c['received'],
        action=c['comparison']['selection'],status=plan['status'],choice=plan['selected'],masked=plan['masked'])


def observation(case,plan,reply,outcome,choice):
    check=outcome['check']
    if check['reasons']:
        return None
    selected=outcome['result']['comparison']['selection']
    if selected is None:
        return None
    comparison=outcome['result']['comparison']
    partial=plan['partial']['comparison']
    before=int(partial['products'][partial['selection']])
    return dict(context=plan['context'],route=plan['selected'],origin=case['shipment'],
            standing='CURRENT',at=reply['at'],until=reply['at']+15,
            product_gain=int(comparison['products'][selected])-before,decision=choice,
            resolved=check['received']==case['order']['units'],observed=digest(reply),forecast=digest(plan))


class WaterHome(hc.LocalHome):
    def attach(self,fixtures,role):
        require(self.domains.profile=='ordinary' and digest(fixtures)==authorized(self.domains.build,role),'facts')
        self.fixtures=json.loads(raw(fixtures))
        self.actor=self.domains.owner()
        self.card=self.domains.card()
        self.role=role
        self.conversation=self.setting('conversation')
        self.scope_id=self.import_end=None
        self.phase=None
        self.history()

    def open_series(self,value):
        shape(value,'peer choice series')
        require(self.head is None,'existing_series')
        p.endpoint(value['peer'])
        require(value['peer']['signer']!=self.card['signer'] and value['choice']=='OFFLINE_REVIEW_ONLY','peer')
        series=self.fixtures[value['series']]
        self.peer=value['peer']
        self.series=series
        self.contract=dict(scope=avf.SCOPE,role=self.role,owner=self.actor,peer=self.peer,choice=value['choice'],
            series=value['series'],source=digest(self.fixtures),created=hc.now(),until=min(self.domains.lease(),hc.now()+900))
        self.balance=dict(limit=series['limit'],free=series['limit'],spent=0,pending=0,released=0,
                          questions_left=series['slots'],questions_used=0)
        self.log('OPEN','Water filter reconciliation. No release or transfer.',dict(contract=self.contract))
        self.scope_id=digest(self.contract)
        return self.scope_id

    def records(self):
        prior=self.head
        require(digest(self.fixtures)==authorized(self.domains.build,self.role),'changed_fixture')
        entries=self.history()
        require(self.head==prior and self.contract['source']==digest(self.fixtures)
                and self.contract['role']==self.role,'changed_history')
        self.current()
        return [r['payload'] for r in entries]

    def access(self,value):
        """Issue one non-transferable use decision for the next historical comparison."""
        shape(value,'version head shipment purpose sources')
        turns=self.records()
        require(self.series.get('history_rule')==RIGHTS and value['version']==RIGHTS
                and self.phase=='CLOSED' and self.head==value['head'],'stale_access')
        index=len({r['shipment'] for r in turns if r.get('forecast')})
        require(index<len(self.series['cases']),'no_target')
        case=self.series['cases'][index]
        require(case['history'] and case['shipment']==value['shipment'] and value['purpose'] in PURPOSES,'use_scope')
        originals={r['event']['origin']:reference(self.actor,r['event']) for r in turns if r.get('event')}
        refs=value['sources']
        require(type(refs) is list and len(refs)<=2*len(originals),'history_size')
        unique={}
        for ref in refs:
            shape(ref,'owner origin digest')
            require(ref['owner']==self.actor,'foreign_history')
            key=ref['origin']
            require(key not in unique or ref==unique[key],'ambiguous_origin')
            unique[key]=ref
        require(unique==originals,'damaged_history')
        decision=dict(value,target=digest(case),owner=self.actor,profile=avf.PROFILE)
        self.log('SCOPED','Historical use for the next comparison only.',dict(access=decision))
        return dict(head=self.head)

    def withdraw(self,value):
        shape(value,'version head source choice')
        turns=self.records()
        require(self.series.get('history_rule')==RIGHTS and value['version']==RIGHTS and
                value['head']==self.head and self.phase in ('FORECAST','HELD','SENT')
                and value['choice']=='WITHDRAW_OBSERVATION','stale_withdrawal')
        permission=self.permission(turns,self.case)
        require(permission and value['source'] in permission['sources'],'other_observation')
        key=value['source']['origin']
        require(not any(r.get('withdrawal',{}).get('source',{}).get('origin')==key for r in turns),'withdrawn')
        # An issued question still owns its original obligation. Only unsent advice is invalidated.
        waiting=self.phase=='SENT'
        self.log('PENDING_WITHDRAWAL' if waiting else 'WITHDRAWN','Observation withdrawn. Prior charges retained.',
                 dict(withdrawal=value,prior=digest(self.plan),outstanding=waiting))
        return dict(head=self.head,balance=self.balance)

    def permission(self,turns,case):
        if not case['history']:
            return None
        grants=[r['access'] for r in turns if r.get('access') and r['access']['target']==digest(case)]
        require(len(grants)==1 and grants[0]['owner']==self.actor and grants[0]['version']==RIGHTS
                and grants[0]['profile']==avf.PROFILE,'history_permission')
        return grants[0]

    def forecast(self,value):
        shape(value,'shipment')
        turns=self.records()
        require(self.phase in ('OPEN','CLOSED','HELD','SCOPED','WITHDRAWN'),'unfinished_case')
        completed={row['shipment'] for row in turns if row.get('forecast')}
        if self.phase=='WITHDRAWN':
            completed.remove(self.case['shipment'])
        require(len(completed)<len(self.series['cases']),'no_target')
        case=self.series['cases'][len(completed)]
        require(case['shipment']==value['shipment'] and value['shipment'] not in completed,'unexpected_shipment')
        uses=None
        audit={}
        if 'history_rule' in self.series:
            require(self.series['history_rule']==RIGHTS,'history_rule')
            grant=self.permission(turns,case)
            events,cache,uses,revoked=project(turns,grant)
            if grant:
                audit=dict(decision=digest(grant),origins=[e['origin'] for e in events],uses=uses,
                           withdrawn=revoked,projection=digest(events))
        else:
            events=[r['event'] for r in turns if r.get('event')] if case['history'] else []
            cache=[r['verified_vendor'] for r in turns if r.get('verified_vendor')]
        authority=digest([self.card['signer'],self.peer['signer'],self.actor])
        reserve=self.series['reserve']-sum(int(r.get('explored',False)) for r in turns)
        require(reserve in (0,1),'reserve')
        # Only sealed study series select a contrast. No user action selects a policy.
        variant=self.series.get('variant','11')
        if variant!='11':
            review=pilot_genesis.build_facts(self.domains.build)[1]
            require(review.get('water_study')=='green.water.study.1' and
                    'tree' not in self.series and 'history_rule' not in self.series,'study_scope')
        plan=avf.forecast(case,authority,events,cache,self.balance['free'],reserve,uses,variant=variant)
        brief=summary(plan)
        material=dict(case=digest(case),forecast=digest(plan),current=brief,gt=plan['partial']['comparison'])
        if audit:
            material.update(history=audit)
        root=seal(self.actor,material,dict(agreement=avf.agreement(case)==brief['matched'],
                    eligibility=brief['approved']==avf.vendor(case),hold=not plan['partial']['release']))
        state='FORECAST' if plan['status']=='OFFER' else 'HELD'
        self.case,self.plan=case,plan
        self.log(state,'Invoice '+brief['invoice']+'. '+raw(brief).decode(),dict(shipment=case['shipment'],
            case=case,forecast=plan,material=material,review=root))
        return dict(brief,proposal=self.head)

    def issue(self,purpose,body):
        return p.sign(self.folder/'domain-visitor',avf.SCOPE+'.'+purpose,body)

    def dispatch(self,value):
        shape(value,'proposal choice')
        turns=self.records()
        require(self.phase=='FORECAST' and value['proposal']==self.head,'not_dispatchable')
        require(value['choice']=='ASK_COUNT_ONLY','no_read_consent')
        case,plan=self.case,self.plan
        route=plan['selected']
        quote=case['quotes'][route]
        bid=plan['rows'][route]
        require(turns[-1]['forecast']==plan and turns[-1]['case']==case and not self.balance['pending']
                and self.balance['questions_left']>=1 and self.balance['free']>=bid['charge']
                and route in avf.ROUTES and not avf.screen(case,route,quote,self.balance['free']),'changed_plan')
        request=dict(shipment=case['shipment'],revision=quote['revision'],field=quote['field'],route=route,
                     nonce=secrets.token_hex(16))
        require(sorted(request)==sorted(quote['fields']),'disclosure')
        self.sent=self.issue('count',request)
        self.start=time.monotonic_ns()
        self.log('SENT','Reserved '+str(bid['charge'])+' review credits. Count request only.',
             dict(request=self.sent,choice=value,explored=plan['explore'],forecast_ref=digest(plan),
                  price=bid['fee'],check=bid['check']),hold=bid['charge'],questions=1)
        return self.sent

    def reply(self,value):
        shape(value,'request choice')
        turns=self.records()
        require(value['choice']=='RELEASE_COUNT_ONLY','registry_consent')
        query=value['request']
        q=p.verify(self.peer,avf.SCOPE+'.count',query)
        shape(q,'shipment revision field route nonce')
        key=q['shipment']
        require(not any(row.get('delivered')==key for row in turns),'already_answered')
        require(q['field']=='received_units' and q['route'] in avf.ROUTES and key in self.series['records'],
                'wrong_request')
        source=self.series['records'][key][q['route']]
        require(q['revision']==source['revision']-1 and key==source['shipment'],'stale_request')
        answer=dict(source,query=digest(query),route=q['route'])
        root=seal(self.actor,answer,dict(minimum=set(q)=={'shipment','revision','field','route','nonce'},
                                        current=source['issuer']==self.series['registry']))
        signed=self.issue('count_reply',answer)
        self.log('ANSWERED','One inventory count disclosed.',dict(delivered=key,question=query,
                 choice=value['choice'],receipt=signed,review=root),questions=1)
        return signed

    def accept(self,value):
        shape(value,'receipt')
        turns=self.records()
        require(self.phase in ('SENT','PENDING_WITHDRAWAL'),'not_waiting')
        if self.phase=='PENDING_WITHDRAWAL':
            require(turns[-1]['outstanding'] and turns[-1]['prior']==digest(self.plan),'outstanding_scope')
            turns=turns[:-1]
        case,plan=self.case,self.plan
        require(turns[-1]['request']==self.sent and turns[-1]['forecast_ref']==digest(plan)
                and turns[-2]['forecast']==plan and turns[-2]['case']==case,'receipt_context')
        receipt=value['receipt']
        reply=p.verify(self.peer,avf.SCOPE+'.count_reply',receipt)
        require(reply['query']==digest(self.sent),'wrong_receipt')
        route=plan['selected']
        bid=plan['rows'][route]
        require(bid['charge']==self.balance['pending'],'unreserved')
        self.log('CHECKING','Receipt recorded. Verification charged once.',dict(receipt=receipt,price=bid['fee'],
                 check=bid['check'],elapsed_ns=time.monotonic_ns()-self.start),settle=bid['charge'])
        return self.assessment(case,plan,reply,self.current,self.contract['until'],'REVIEWED')

    def assessment(self,case,plan,reply,current,until,status):
        started=time.monotonic_ns()
        proof=work.run(self.domains.build,current,self.actor,case,plan['selected'],reply,until)
        current()
        outcome=proof['result']
        report=outcome['result']
        selected=report['comparison']['selection']
        body=dict(selection=selected,invoice=report['invoice'],basis=plan['basis'],proof=digest(proof),
                  gt=report['comparison'],check=outcome['check'])
        root=seal(self.actor,body,dict(current_source=outcome['check']['source']==digest(reply),
            no_effect=not report['release'],consumed=selected==avf.compare(case,outcome['check']['received'])['comparison']['selection'],
            accepted_count=report['invoice']=='HELD' or
                (not outcome['check']['reasons'] and outcome['check']['received']==case['order']['units'])))
        self.log(status,'Invoice '+report['invoice']+'. Shipment HELD. Preparation only.',
            dict(native=proof,material=body,review=root,check_ns=time.monotonic_ns()-started))
        return dict(selection=selected,invoice=report['invoice'],proposal=self.head)

    def decide(self,value):
        shape(value,'proposal choice')
        turns=self.records()
        require(self.phase=='REVIEWED' and value['proposal']==self.head and value['choice'] in ('ACCEPT','DECLINE'),
                'decision_scope')
        reply=p.verify(self.peer,avf.SCOPE+'.count_reply',turns[-2]['receipt'])
        outcome=turns[-1]['native']['result']
        event=observation(self.case,self.plan,reply,outcome,value['choice'])
        certificate=self.plan['rows'][self.plan['selected']]['recheck']['key'] if event else None
        self.log('CLOSED','Owner '+value['choice']+'. No payment, onboarding or shipment.',
                 dict(event=event,verified_vendor=certificate,decision=value,permission=False))
        answer=dict(balance=self.balance,effect=False)
        if self.series.get('history_rule')==RIGHTS:
            answer.update(head=self.head,source=reference(self.actor,event) if event else None)
        return answer

    def archived(self):
        """Reauthenticate the original parties. Never set scope_id on a reopened Home."""
        require(self.scope_id is None,'cold_only')
        entries=self.history()
        require(entries and self.contract['source']==digest(self.fixtures)==authorized(self.domains.build,self.role)
            and self.contract['role']==self.role,'archive_binding')
        self.peer=self.contract['peer']
        self.series=self.fixtures[self.contract['series']]
        return [e['payload'] for e in entries]

    def read_original(self,v):
        shape(v,'head operation choice')
        turns=self.archived()
        require(self.role=='buyer' and self.head==v['head'] and v['choice']=='STATUS_ONLY','read_only')
        last=turns[-1]
        if last.get('outstanding'):
            last=turns[-2]
        require('request' in last and self.balance['pending']==last['check']+last['price'],'no_pending_request')
        op=digest(last['request'])
        require(v['operation']==op,'other_operation')
        body=dict(v,budget=digest(self.contract),receiver=self.peer['signer'],nonce=secrets.token_hex(16),
                  at=hc.now(),until=self.domains.lease())
        require(body['at']<body['until'],'read_expired')
        query=self.issue('read',body)
        self.log('STATUS_REQUESTED','One historical lookup. No new count.',dict(lookup=query))
        return query

    def lookup_original(self,v):
        shape(v,'query choice')
        turns=self.archived()
        require(self.role=='records' and v['choice']=='RELEASE_STATUS_ONLY','release_status_only')
        query=v['query']
        q=p.verify(self.peer,avf.SCOPE+'.read',query)
        require(q['choice']=='STATUS_ONLY' and q['receiver']==self.card['signer']
                and q['at']<=hc.now()<min(q['until'],self.domains.lease()),'read_binding')
        require(not any(t.get('lookup')==query for t in turns),'already_read')
        answers=[t for t in turns if 'question' in t and digest(t['question'])==q['operation']]
        require(len(answers)<=1,'ambiguous_operation')
        original=None
        current=None
        if answers:
            item=answers[0]
            request=p.verify(self.peer,avf.SCOPE+'.count',item['question'])
            original=item['receipt']
            reply=p.verify(self.card,avf.SCOPE+'.count_reply',original)
            require(reply['query']==q['operation'] and request['shipment']==reply['shipment']==item['delivered']
                    and reply['route']==request['route'],'status_evidence')
            # This is the registry's separately issued present assertion.
            current=self.series['current']
        report=self.issue('status',dict(query=digest(query),operation=q['operation'],budget=q['budget'],
            at=hc.now(),until=q['until'],scope='STATUS_ONLY',original=original,current=current))
        self.log('STATUS_RETURNED','Historical lookup only.',dict(lookup=query,report=report))
        return report

    def recover(self,v):
        shape(v,'report')
        turns=self.archived()
        require(self.role=='buyer' and 'lookup' in turns[-1],'not_waiting_status')
        query=turns[-1]['lookup']
        q=p.verify(self.card,avf.SCOPE+'.read',query)
        r=p.verify(self.peer,avf.SCOPE+'.status',v['report'])
        require(q['choice']=='STATUS_ONLY' and q['receiver']==self.peer['signer']
                and r['scope']=='STATUS_ONLY' and r['query']==digest(query)
                and r['budget']==q['budget']==digest(self.contract) and r['until']==q['until']
                and q['at']<=r['at']<=hc.now()<min(q['until'],self.domains.lease()),'status_scope')
        blocked=turns[-2].get('outstanding',False)
        i=-3 if blocked else -2
        sent,prior=turns[i],turns[i-1]
        op=digest(sent['request'])
        require(op==q['operation']==r['operation'] and prior['forecast']['selected'] in avf.ROUTES
                and sent['forecast_ref']==digest(prior['forecast']),'archive_operation')
        if r['original'] is None:
            self.log('UNRESOLVED','No original found. Reservation remains.',dict(report=v['report']))
            return dict(state=self.phase,head=self.head)
        reply=p.verify(self.peer,avf.SCOPE+'.count_reply',r['original'])
        require(reply['query']==op,'wrong_receipt')
        case,plan=prior['case'],prior['forecast']
        route=plan['selected']
        expected=plan['rows'][route]
        require(sent['price']==expected['fee'] and sent['check']==expected['check'] and
                self.balance['pending']==expected['charge'],'status_cost')
        source=r['current']
        reason=[]
        if blocked:reason.append('WITHDRAWN')
        if source['issuer']!=case['registry']:reason.append('ISSUER')
        if source['revision']!=reply['revision']:reason.append('REVISION')
        if not reply['at']<=source['tick']<min(reply['until'],case['receipt']['until'],case['quotes'][route]['until']):
            reason.append('LATE')
        if hc.now()>=self.contract['until']:reason.append('EXPIRED')
        self.log('ARCHIVED','Original count reconciled. No present use granted.',dict(report=v['report'],
            operation=op,receipt=r['original'],price=sent['price'],check=sent['check'],reasons=reason),
            settle=expected['charge'])
        return dict(state=self.phase,head=self.head,receipt=digest(r['original']),reasons=reason)

    def assess_original(self,v):
        shape(v,'choice head receipt')
        rows=self.archived()
        last=rows[-1]
        require(self.role=='buyer' and 'report' in last and 'receipt' in last
                and self.head==v['head'] and v['choice']=='CHECK_CURRENT_ONCE'
                and v['receipt']==digest(last['receipt']),'use_scope')
        require(not last['reasons'],'history_only')
        original=last['receipt']
        reply=p.verify(self.peer,avf.SCOPE+'.count_reply',original)
        case,plan=rows[-4]['case'],rows[-4]['forecast']
        until=min(self.contract['until'],self.domains.lease(),rows[-2]['lookup']['value']['until'])
        def applicable():
            require(hc.now()<until and not self.scope_id,'use_expired')
        applicable()
        self.log('VERIFYING_ORIGINAL','Current check only. Already charged.',dict(check_original=v))
        return self.assessment(case,plan,reply,applicable,until,'RECOVERED')

    def split(self,v):
        """Plan two independent child questions against one signed owner purse."""
        shape(v,'choice')
        self.records()
        require(self.phase=='OPEN' and self.series.get('tree') and self.role=='buyer'
                and v['choice']=='PLAN_COUNTS_ONLY','no_tree')
        plans=[]
        authority=digest([self.card['signer'],self.peer['signer'],self.actor])
        for case in self.series['cases']:
            require(not case['history'] and not self.series['reserve'],'simple_children')
            plan=avf.forecast(case,authority,[],[],self.balance['free'],0)
            require(plan['status']=='OFFER','unavailable_child')
            child=digest([self.scope_id,case,plan])
            plans.append(dict(child=child,case=case,forecast=plan,depth=1))
        require(len(plans)==2 and len({x['case']['shipment'] for x in plans})==2,'tree_width')
        self.log('PLANNED','Two distinct count proposals.',dict(children=plans))
        return dict(parent=self.head,children=[x['child'] for x in plans])

    def claim(self,v):
        shape(v,'parent child depth tick choice')
        with self.commands:
            return self.allocate(v)

    def allocate(self,v):
        rows=self.records()
        policy=self.series['tree']
        require(self.phase in ('PLANNED','CHILD_SENT') and self.role=='buyer' and v['choice']=='ASK_COUNT_ONLY' and
                self.turn(v['parent'])['event']['payload']==rows[1],'child_scope')
        items=[x for x in rows[1]['children'] if x['child']==v['child']]
        require(len(items)==1,'other_child')
        entry=items[0]
        require(type(v['depth']) is int and v['depth']==entry['depth']<=policy['depth'],'depth')
        require(type(v['tick']) is int and policy['at']<=v['tick']<policy['until'],'deadline')
        require(not any(t.get('child')==v['child'] for t in rows),'duplicate_child')
        case,plan=entry['case'],entry['forecast']
        route=plan['selected']
        quote=case['quotes'][route]
        bid=plan['rows'][route]
        require(v['tick']==case['tick'] and not avf.screen(case,route,quote,self.balance['free']),'child_ineligible')
        require(self.balance['questions_left']>0 and self.balance['free']>=bid['charge'],'child_exhausted')
        request=dict(shipment=case['shipment'],revision=quote['revision'],field=quote['field'],route=route,
                     nonce=secrets.token_hex(16))
        require(sorted(request)==sorted(quote['fields']),'disclosure')
        signed=self.issue('count',request)
        self.log('CHILD_SENT','Child bound to common limit.',dict(child=entry['child'],claim=v,
            forecast_ref=digest(plan),request=signed,price=bid['fee'],check=bid['check']),
            hold=bid['charge'],questions=1)
        return signed

    def consume_child(self,v):
        shape(v,'child receipt')
        rows=self.records()
        require(self.role=='buyer' and self.phase in ('CHILD_SENT','CHILD_REVIEWED'),'child_state')
        matches=[x for x in rows if x.get('child')==v['child']]
        require(len(matches)==1,'duplicate_return')
        sent=matches[0]
        entry,=[x for x in rows[1]['children'] if x['child']==v['child']]
        reply=p.verify(self.peer,avf.SCOPE+'.count_reply',v['receipt'])
        require(reply['query']==digest(sent['request']),'wrong_receipt')
        self.log('CHILD_CHECKING','Original child receipt charged.',dict(v,price=sent['price'],check=sent['check']),
                 settle=sent['price']+sent['check'])
        return self.assessment(entry['case'],entry['forecast'],reply,self.current,self.contract['until'],'CHILD_REVIEWED')

    def command(self,data,world):
        shape(data,'action value')
        op=data['action']
        extra=pilot_genesis.build_facts(self.domains.build)[1].get('water_execution')=='green.count.status.1'
        if extra and op=='claim':
            require(self.scope_id and self.role=='buyer' and self.series.get('tree') and
                    self.phase in ('PLANNED','CHILD_SENT'),'no_child_scope')
            return self.claim(data['value'])
        with self.commands:
            status=dict(read_original=self.read_original,lookup_original=self.lookup_original,
                        recover=self.recover,assess_original=self.assess_original)
            if extra and op in status:
                return status[op](data['value'])
            if op=='open':
                return self.open_series(data['value'])
            require(self.scope_id,'no_restored_authority')
            if self.role=='buyer' and self.series.get('tree'):
                require(extra and op in ('split','consume_child'),'tree_only')
                return (self.split if op=='split' else self.consume_child)(data['value'])
            methods=({'reply':self.reply} if self.role=='records' else
                     dict(forecast=self.forecast,dispatch=self.dispatch,accept=self.accept,decide=self.decide,
                          access=self.access,withdraw=self.withdraw))
            require(op in methods,'wrong_role')
            return methods[op](data['value'])
