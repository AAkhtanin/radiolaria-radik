"""Versioned information-only Home continuation, bound to three disposable identities. No effect surface."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import time
import uuid
from . import home_terms, home_routing, estimate_contract as c
from .public_documents import digest,raw,require,sign,verify,endpoint,shape

def now():
    return int(time.time())

def stamp(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat()

def checked(card,purpose,signed,expected):
    value=verify(card,'estimate.'+purpose,signed)
    require(all(k in value and c.same(value[k],v) for k,v in expected.items()),'other_'+purpose)
    require(value['issued']<=now()<value['until'],'stale_'+purpose)
    return value



SCOPE='One bounded local examination path. No business effects.'
def interval(handoff,receiving,terms,deadline):
    result = intersection(handoff, receiving, terms, deadline)
    require(now() < result['pickup'], 'no_common_pickup')
    return result


def intersection(handoff,receiving,terms,deadline):
    # Half-open UTC seconds. Completing exactly at the buyer deadline is valid.
    pickup=terms['pickup_window']
    transit=terms['transit_s']
    delivery=terms['delivery_window']
    for window in (handoff,receiving,pickup,delivery):
        require(type(window) is list and len(window)==2 and all(type(x) is int for x in window)
                and window[0]<window[1],'missing_window')
    require(c.integer(transit,1,604800) and type(deadline) is int,'delivery_units')
    left=max(handoff[0],pickup[0],receiving[0]-transit,delivery[0]-transit)
    right=min(handoff[1],pickup[1],receiving[1]-transit,delivery[1]-transit,deadline+1-transit)
    require(left<right,'no_common_pickup')
    return dict(common_pickup=[left,right],pickup=left,delivered=left+transit)


def amount(n):
    return ('-' if n<0 else '')+f'EUR {abs(n)//100}.{abs(n)%100:02d}'


def enquiry(q,role):
    intent=q['value']
    g,x=intent['request'],intent['details']
    base=dict(case=intent['case'],basis=digest(q),recipient=role,currency=g['currency'],
              deadline=x['deadline'],destination=x['address'])
    if role=='printer':
        base.update(layout=x['layout'],stock=intent['stock'],prior=intent['prior_print'],
                    request={k:g[k] for k in ('copies','trim_mm','inside_pages','binding','surface','minimum_gsm')})
    return base


def verdict(record,layout,quantity):
    paper=record['paper']
    require(c.same({k:layout[k] for k in ('trim_mm','inside_pages','sides')},
                   {k:paper[k] for k in ('trim_mm','inside_pages','sides')})
            and record['caliper_um']*paper['leaves']==record['certified_block_um']
            and 0<record['certified_block_um']<=record['allowed_block_um']<=paper['item_mm'][2]*1000,
            'block_not_certified')
    require(c.integer(quantity,1,record['available']) and record['ready']==record['handoff'][0]
            and now()<record['ready']<record['handoff'][1],'production_unavailable')
    return dict(layout=digest(layout),material=digest(record),quantity=quantity,scope='training metadata only',
                block_um=record['certified_block_um'],compatible=True)


class Party:
    def __init__(self,home,role,peers):
        self.home,self.role,self.peers=home,role,peers
        self.audit=[]
        self.answer=None
        self.store=home.folder/'domain-visitor'
        require(set(peers)=={'printer','carrier','buyer'} and len({p['signer'] for p in peers.values()})==3
            and home.domains.card()==peers[role],'three_issuers')
        for card in peers.values():
            endpoint(card)

    def issue(self,purpose,payload,until):
        require(now()<until,'expired')
        return sign(self.store,'estimate.'+purpose,dict(payload,issuer=self.peers[self.role]['signer'],
                    issued=now(),until=until,id=uuid.uuid4().hex))

    def read(self,signer_role,purpose,signed,**expected):
        card=self.peers[signer_role]
        return checked(card,purpose,signed,dict(expected,issuer=card['signer']))

    def change(self,record):
        require(self.role=='printer' and self.answer,'printer_only')
        old=self.read('printer','terms',self.answer)
        require(record['paper_gsm']!=old['record']['paper_gsm'] and record['stock_revision']==old['record']['stock_revision']+1,
                'not_successor')
        self.notice=self.issue('stock',dict(case=old['case'],supersedes=digest(self.answer),
            unavailable_gsm=old['record']['paper_gsm'],record=record),record['valid_to'])
        self.production=record
        self.audit.append(dict(event='stock_changed',document=self.notice))
        return self.notice

    def serve(self,query,record=None):
        q=self.read('buyer','enquiry',query,recipient=self.role)
        shape(q,'issued until id issuer case basis recipient currency deadline destination'
                +(' layout request stock prior' if self.role=='printer' else ''))
        base=dict(query=digest(query),role=self.role,currency=q['currency'],case=q['case'],training=True,
                  all_in=True,destination=q['destination'])
        if not self.answer:
            require(record is not None,'initial_schedule')
            self.production=record
            self.notice=None
            self.version=0
        else:
            require(self.role=='printer' and record is None and q['prior']==digest(self.answer)
                    and q['case']==self.answer['value']['case'],'schedule_lineage')
        self.version+=1
        rec=self.production
        if self.role=='printer':
            goal=q['request']
            require(q['stock']==(digest(self.notice) if self.notice else None),'stale_stock_read')
            require(rec['paper_gsm']>=goal['minimum_gsm'] and
                all(c.same(goal[k],rec['paper'][k]) for k in ('trim_mm','inside_pages','surface','binding')),'print_spec')
            layout=q['layout']
            if self.version==1:
                require(layout['declared_dpi']>=rec['dpi_minimum'],'layout_resolution')
                self.resolution=self.issue('resolution',dict(case=q['case'],layout=digest(layout),
                    dpi=layout['declared_dpi'],minimum=rec['dpi_minimum'],independent_of=['quantity','paper'],
                    scope='declared metadata only'),rec['valid_to'])
                self.audit.append(dict(event='resolution_run',id=digest(self.resolution)))
            self.read('printer','resolution',self.resolution,case=q['case'],layout=digest(layout),
                      minimum=rec['dpi_minimum'],dpi=layout['declared_dpi'],independent_of=['quantity','paper'])
            check=verdict(rec,layout,goal['copies'])
            facts=c.encode(goal['copies'],rec['paper_gsm'],rec['paper'],c.BOX)
            base.update(terms=c.document('provides',facts),total_minor=goal['copies']*rec['per_copy_minor'],
                    resolution=self.resolution,layout_check=check,prior=q['prior'],stock=q['stock'])
            self.audit.append(dict(event='layout_and_availability_run',query=digest(query),checked=check,
                                   resolution_checked=digest(self.resolution)))
        else:
            require(self.role=='carrier','unknown_owner')
            base.update(terms=c.document('requires'),also_requires=['gross_dmg','total_gross_dmg'],
                        coverage='whole manifest within box contract at this destination until expiry')
        base['terms']['revision']=self.version
        self.answer=self.issue('terms',dict(base,record=rec,version=self.version),min(rec['valid_to'],q['until']))
        self.audit.append(dict(event='terms_return',request=query,response=self.answer))
        return self.answer

    def quote(self,request):
        require(self.role=='carrier','carrier_only')
        terms=self.read('carrier','terms',self.answer)
        rec=terms['record']
        q=self.read('buyer','shipping',request,terms=digest(self.answer),destination=terms['destination'],
                    case=terms['case'],currency=terms['currency'])
        shape(q,'issued until id issuer case terms destination currency manifest use handoff receiving deadline')
        require(not any(e.get('use')==q['use'] for e in self.audit),'already_priced')
        when=interval(q['handoff'],q['receiving'],rec,q['deadline'])
        m=q['manifest']
        c.check_manifest(m,rec['box'])
        rates=rec['rates']
        kg,rem=divmod(m['total_gross_dmg'],10**7)
        price=rates['base']+rates['per_box']*m['places']+(kg+bool(rem))*rates['per_started_kg']
        pallet=m['places']>rates['above']
        if pallet:
            price+=rates['supplement']
        reply=self.issue('quote',dict(request=digest(request),case=terms['case'],terms=q['terms'],use=q['use'],
            currency=q['currency'],manifest=m,total_minor=price,timing=when,
            service='pallet' if pallet else 'parcel',all_in=True),min(q['until'],terms['until']))
        self.audit.append(dict(event='priced',use=q['use'],request=request,response=reply))
        return reply


class Estimate(Party):
    def __init__(self,home,build,peers):
        super().__init__(home,'buyer',peers)
        self.build=build
        self.module=None

    def save(self,state,**facts):
        home_terms.commit(self.home,self.job,state=state,**facts)

    def live(self):
        j=self.job
        require(c.same(self.home.prior_job(j['turn'],'personal'),j) and not j.get('stop'),'case_superseded')

    def current(self):
        self.live()
        j=self.job
        d=j['active']
        q=self.read('buyer','query',d['intent'],case=j['id'],turn=j['turn'],request=j['request'],
            details=j['details'],roster=digest(self.peers),sequence=len(j['history'])+1,
            previous=j['history'][-1]['receipt'] if j['history'] else None,
            selection=digest(d['selection']),stock=digest(j['stock']) if j['stock'] else None)
        a,b=d['documents']
        self.read('buyer','enquiry',d['enquiry'],**enquiry(d['intent'],'printer'))
        first=j['history'][0]['work']['intent'] if j['history'] else d['intent']
        self.read('buyer','enquiry',j['carrier_query'],**enquiry(first,'carrier'))
        x,g=q['details'],q['request']
        common=dict(case=j['id'],training=True,all_in=True,currency=g['currency'],destination=x['address'])
        printer=self.read('printer','terms',a,**common,query=digest(d['enquiry']),role='printer',
                        prior=q['prior_print'],stock=q['stock'],version=q['sequence'])
        carrier=self.read('carrier','terms',b,**common,query=digest(j['carrier_query']),role='carrier',
                     coverage='whole manifest within box contract at this destination until expiry',
                     also_requires=['gross_dmg','total_gross_dmg'])
        p,r=printer['record'],carrier['record']
        if j['stock']:
            self.read('printer','stock',j['stock'],case=j['id'],record=p)
        if j['history']:
            prev=j['history'][-1]['work']
            require(digest(a)!=digest(prev['documents'][0]) and q['prior_print']==digest(prev['documents'][0])
                    and c.same(b,prev['documents'][1]) and c.same(printer['resolution'],
                    prev['documents'][0]['value']['resolution']),'unverified_reuse')
        self.read('printer','resolution',printer['resolution'],case=j['id'],layout=digest(x['layout']),
                  dpi=x['layout']['declared_dpi'],minimum=p['dpi_minimum'],independent_of=['quantity','paper'],
                  scope='declared metadata only')
        require(printer['layout_check']==verdict(p,x['layout'],g['copies']) and p['paper_gsm']>=g['minimum_gsm']
            and c.integer(p['per_copy_minor'],1,10**7) and g['copies']*p['per_copy_minor']==printer['total_minor']
            and all(c.same(g[k],p['paper'][k]) for k in ('trim_mm','inside_pages','surface','binding'))
            and g['currency']=='EUR' and g['payment']=='prior_approval' and g['delivery']=='whole'
            and x['layout']['declared_dpi']>=p['dpi_minimum'],'source_mismatch')
        if j['history'] and d['selection']['kind']=='reduce':
            require(p==prev['documents'][0]['value']['record'],'unapproved_production_change')
        facts=c.encode(g['copies'],p['paper_gsm'],p['paper'],r['box'])
        require(c.same(printer['terms'],dict(c.document('provides',facts),revision=printer['version']))
            and c.same(carrier['terms'],dict(c.document('requires'),revision=carrier['version'])),'basis')
        timing=interval(p['handoff'],x['receiving'],r,x['deadline'])
        return facts,timing

    def binding(self):
        j=self.job
        d=j['active']
        facts,timing=self.current()
        return dict(case=j['id'],turn=j['turn'],intent=digest(d['intent']),selection=digest(d['selection']),
            sources=list(map(digest,d['documents'])),timing=timing,verified_input=facts,
            lookup=digest(j['catalogue']),profile=digest(c.SPEC),reference=c.REFERENCE,gap=digest(d['gap']))

    def begin(self,goal,selection,details):
        j=self.job
        prev=j.get('history',[])
        stock=j.get('stock')
        body=dict(case=j['id'],turn=j['turn'],sequence=len(prev)+1,request=goal,details=details,
            roster=digest(self.peers),selection=digest(selection),stock=digest(stock) if stock else None,
            prior_print=digest(prev[-1]['work']['documents'][0]) if prev else None,
            previous=prev[-1]['receipt'] if prev else None)
        intent=self.issue('query',body,details['deadline'])
        enquiries={r:self.issue('enquiry',enquiry(intent,r),details['deadline'])
                   for r in (['printer'] if prev else ['printer','carrier'])}
        d=dict(intent=intent,selection=selection,enquiry=enquiries['printer'])
        records=j.get('invalidations',[])
        if selection['kind']=='reduce':
            records=records+[dict(previous=j['current'],reason='quantity changed by buyer',cause=digest(selection))]
        self.save('AWAITING_DOCUMENTS',details=details,request=goal,active=d,current=None,stock=stock,
            history=prev,invalidations=records,carrier_query=enquiries.get('carrier') or j['carrier_query'],
            statement='Checking the current specifications. No applicable estimate yet. No payment permission.',
            receipt_sha256=None)
        return enquiries

    def command(self,v):
        action=v['step']
        if action=='interpret':
            j=self.job=self.home.prior_job(v['turn'],'personal')
            msg=self.home.turn(j['turn'])
            proposal=v['proposal']
            require(j['state']=='WAITING_FOR_PERMISSION' and not j.get('draft') and not j.get('stop')
                and proposal['message']==digest(msg) and proposal['choice']=='service_terms'
                and proposal==j['accepted_intent'] and j['role_results'][-1]['turn']==j['turn'],'intake')
            self.save('NEEDS_DETAILS',proposal=proposal,request=proposal['request'],task='case:'+j['id'],
                statement='Please confirm the interpreted order, training layout, address and Friday handover window.')
            return proposal
        self.live()
        j=self.job
        state=j['state']
        require(j['id']==v['case'] and state==v['state'],'wrong_case_or_state')
        if action=='clarify' and state=='NEEDS_DETAILS':
            g,x=j['request'],v['details']
            dt=datetime.fromisoformat(x['local'])
            require(x['confirmed']==digest(g) and x['address']==j['proposal']['address']
                and dt.date().isoformat()==j['proposal']['date'] and dt.utcoffset().total_seconds()==3600
                and x==dict(j['clarification'],confirmed=digest(g)) and j['proposal']==j['accepted_intent']
                and dt.timestamp()==x['deadline'] and now()<x['deadline'] and dt.isoweekday()==g['weekday']
                and dt.strftime('%H:%M:%S')==g['time'] and c.integer(g['budget_minor'],1,10**9)
                and x['layout_kind']=='training_metadata_only'
                and all(c.same(x['layout'][k],g[k]) for k in ('trim_mm','inside_pages')),'clarification')
            return self.begin(g,dict(kind='confirm',details=x),x)
        if action=='notice' and state in ('ANSWER_SAVED','OVER_BUDGET'):
            old=j['history'][-1]['work']['documents'][0]
            held=old['value']['record']
            note=self.read('printer','stock',v['notice'],case=j['id'],supersedes=digest(old),
                           unavailable_gsm=held['paper_gsm'])
            require(not j.get('stock') and 0<len(j['history'])<3 and not j.get('checkout') and j['current']==j['history'][-1]['receipt']
                    and note['record']['stock_revision']==held['stock_revision']+1,'stock_sequence')
            invalid=dict(previous=j['current'],reason='signed paper withdrawal',cause=digest(v['notice']))
            self.save('PAPER_APPROVAL_REQUIRED',current=None,receipt_sha256=None,stock=v['notice'],
                invalidations=j['invalidations']+[invalid],statement=(
                f"{held['paper_gsm']} gsm withdrawn. No current estimate. "
                f"{note['record']['paper_gsm']} gsm offered. Confirm material only."))
            return invalid
        if action=='select':
            choice=v['selection']
            require(choice['previous']==j['history'][-1]['receipt'],'selection_basis')
            if state=='PAPER_APPROVAL_REQUIRED':
                shape(choice,'kind previous stock')
                require(choice['kind']=='paper' and choice['stock']==digest(j['stock']),'paper_only')
                self.read('printer','stock',j['stock'],case=j['id'])
                return self.begin(j['request'],choice,j['details'])
            shape(choice,'kind previous copies pay_requested')
            require(state=='OVER_BUDGET' and 0<len(j['history'])<3 and not j.get('checkout') and j['current']==choice['previous']
                and choice['kind']=='reduce' and not choice['pay_requested']
                and type(choice['pay_requested']) is bool and c.integer(choice['copies'],1,j['request']['copies']-1),
                'buyer_selection')
            return self.begin(dict(j['request'],copies=choice['copies']),choice,j['details'])
        if action=='finish' and state!='AWAITING_QUOTE':
            self.read('carrier','quote',v['quote'],case=j['id'])
            raise ValueError('historical_quote_only')
        d=j['active']
        if action=='documents' and state=='AWAITING_DOCUMENTS':
            offer=v['printer']
            prior=j['history']
            carrier=prior[0]['work']['documents'][1] if prior else v['carrier']
            require(not prior or 'carrier' not in v,'unexpected_replacement')
            docs=[offer,carrier]
            for r,doc in zip(('printer','carrier'),docs):
                self.read(r,'terms',doc,case=j['id'],role=r)
            gap=c.inspect_terms(docs)
            require(gap['design']['status']=='ASSESS_DESIGN','no_stack_need')
            signed=[d['intent'],offer,carrier,offer['value']['resolution']]
            if j['stock']:
                signed.append(j['stock'])
            self.until=min(x['value']['until'] for x in signed)
            task='task:'+digest(dict(intent=digest(d['intent']),sources=list(map(digest,docs))))[:32]
            self.save('CHECK_SOURCES',active=dict(d,documents=docs,gap=gap,task=task))
            self.current()
            return gap
        if action in ('commission','revalidate') and state=='NEEDS_REVALIDATION':
            hit=j['catalogue']['status']=='HIT'
            require((action=='revalidate')==hit and (hit or j['catalogue']['status']=='MISS'),'catalogue_unavailable')
            b=self.binding()
            self.read('buyer',action,v['decision'],binding=digest(b),scope=SCOPE,task=d['task'],
                      mode='reuse' if hit else 'create',limit=0 if hit else 2,until=self.until)
            self.save('REVALIDATING' if hit else 'COMMISSIONED',active=dict(d,**{action:v['decision']}))
            from . import estimate_work
            self.stack=estimate_work.Stack(self.build,d['task'],b,self.current,self.until,b['verified_input'],
                 'root:buyer:'+self.home.setting('owner'),raw(j['request']).decode())
            self.save('NEEDS_CAPABILITY')
            return dict(need=estimate_work.plain(self.stack.need),lookup=self.stack.before,contract=c.SPEC)
        if action=='generate' and state in ('NEEDS_CAPABILITY','AUTHOR_REVISION_REQUIRED'):
            require(j['catalogue']['status']=='MISS','source_available')
            self.stack.reserve_author()
            ordinal=len(j.get('exams',[]))+1
            self.save('AWAITING_SOURCE',ordinal=ordinal)
            return dict(role='architect',contract=c.SPEC,revision=ordinal,
                        correction=j['exams'][-1]['failure'] if ordinal>1 else None)
        if action=='examine' and state in ('AWAITING_SOURCE','NEEDS_CAPABILITY'):
            from . import teaching_review
            estimate_review=teaching_review.verifier(self.home.estimate_desk)
            claim=self.home.estimate_desk.claim(j)
            require(j['claim']==claim and v['source']==claim['source'],'claim_changed')
            estimate_review.authorize(claim,j['technical'],self.build.identity,mode='open-home')
            source=v['source'].encode('ascii')
            require(state=='AWAITING_SOURCE' or j['catalogue']['status']=='HIT','missing_commission')
            require(0<len(source)<=4096 and hashlib.sha256(source).hexdigest()==v['source_sha256'],'proposal_drift')
            outcome=self.stack.examine(source,v['route'],v['reference'])
            require(outcome['reaped'] and outcome['ordinal']==len(j.get('exams',[]))+1 and
                    outcome['source_sha256']==v['source_sha256'],'trial_record')
            passed=self.stack.package is not None
            next_state='AUTHOR_REVISION_REQUIRED' if state=='AWAITING_SOURCE' and outcome['ordinal']==1 else 'REFUSED'
            if j['catalogue']['status']=='HIT':
                require(state=='NEEDS_CAPABILITY' and claim['purpose']=='revalidate'
                    and (not passed or outcome['module_sha256']==claim['retained_module']),'reuse_module_drift')
            self.save('ADMISSION_REQUIRED' if passed else next_state,
                      active=dict(d,exam=digest(outcome)),exams=j.get('exams',[])+[
                        dict(source=v['source'],source_sha256=outcome['source_sha256'],module=outcome['module_sha256'],
                        failure=dict(status=outcome['status'],reason=outcome['reason'],
                            input=(outcome['first_mismatch'] or [None])[0]),
                        status=outcome['status'],example=outcome['first_mismatch'],exam=digest(outcome))])
            return outcome
        if action=='admit' and state=='ADMISSION_REQUIRED':
            st=self.stack
            e=j['exams'][-1]
            require(st.package and st.package.wasm_sha256==e['module'] and
                    hashlib.sha256(st.package.attempt.source).hexdigest()==e['source_sha256']
                    and st.package.attempt.source.decode()==e['source'] and e['exam']==d['exam']
                    and e['status']=='EXAM_PASSED','guest_review')
            self.read('buyer','install',v['decision'],case=j['id'],need=st.need.need_id,terms=st.terms,
                package=st.package.package_id,module=e['module'],source=e['source_sha256'],exam=d['exam'],
                binding=digest(self.binding()),until=self.until,review=digest(j['review']))
            from . import teaching_review
            estimate_review=teaching_review.verifier(self.home.estimate_desk)
            require(j['claim']==self.home.estimate_desk.claim(j) and j['technical']==j['review']['proof'],
                    'changed_review')
            estimate_review.for_install(j['claim'],j['technical'],self.build.identity,e,st.package.wasm_sha256)
            resolution=st.install()
            self.save('INSTALLED',active=dict(d,install=v['decision']))
            return resolution
        if action=='continue' and state=='INSTALLED':
            n=self.stack.dispatch(v['route'])
            require(n['module_sha256']==j['exams'][-1]['module'] and c.same(n['binding'],self.binding()),'native_current')
            self.save('MANIFEST_CHECKED',active=dict(d,native=n))
            return n
        if action=='shipping' and state=='MANIFEST_CHECKED':
            facts,timing=self.current()
            a,b=[doc['value'] for doc in d['documents']]
            n=d['native']
            require(n['binding']==self.binding() and n['projection']['x']==facts['x'],'stale_native_projection')
            manifest=c.fields(n['projection'])
            payload=dict(case=j['id'],terms=digest(d['documents'][1]),use=digest(n),manifest=manifest,
                destination=b['destination'],currency=b['currency'],handoff=a['record']['handoff'],
                receiving=j['details']['receiving'],deadline=j['details']['deadline'])
            ship=self.issue('shipping',payload,self.until)
            route=self.issue('price_scope',dict(case=j['id'],shipment=digest(ship),intent=digest(d['intent']),
                sequence=len(j['history'])+1,previous=digest(j['history'][-1]['quote']) if j['history'] else None,
                recipient=self.peers['carrier']['signer']),self.until)
            self.save('AWAITING_QUOTE',active=dict(d,shipping=ship,price_scope=route))
            return ship
        if action=='finish' and state=='AWAITING_QUOTE':
            return self.finish(d,v['quote'])
        raise ValueError('unsupported_estimate_transition')

    def finish(self,d,reply):
        j=self.job
        facts,timing=self.current()
        n=d['native']
        require(n['binding']==self.binding() and n['module_sha256']==j['exams'][-1]['module'] and
                n['projection']==c.project(facts,n['projection']['y']),'stale_work')
        a,b=[doc['value'] for doc in d['documents']]
        req=self.read('buyer','shipping',d['shipping'],use=digest(n),terms=digest(d['documents'][1]),
            manifest=c.fields(n['projection']),case=j['id'],destination=b['destination'],currency=b['currency'])
        self.read('buyer','price_scope',d['price_scope'],case=j['id'],shipment=digest(d['shipping']),
            intent=digest(d['intent']),sequence=len(j['history'])+1,
            previous=digest(j['history'][-1]['quote']) if j['history'] else None,
            recipient=self.peers['carrier']['signer'])
        rates=b['record']['rates']
        kind='pallet' if req['manifest']['places']>rates['above'] else 'parcel'
        quote=self.read('carrier','quote',reply,request=digest(d['shipping']),case=j['id'],terms=req['terms'],
            use=req['use'],manifest=req['manifest'],timing=timing,all_in=True,currency=req['currency'],service=kind)
        require(c.same(quote['total_minor'],c.cents(rates,req['manifest'])),'carrier_amount')
        valid=min(quote['until'],self.until)
        start=max(x['issued'] for x in (a,b,a['resolution']['value'],req,quote,d['intent']['value']))
        require(start<=now()<valid<=a['record']['ready'],'expiry')
        total=a['total_minor']+quote['total_minor']
        left=j['request']['budget_minor']-total
        delta=total-j['history'][-1]['result']['total_minor'] if j['history'] else None
        result=dict(case=j['id'],sequence=len(j['history'])+1,task=n['task'],revision=n['revision'],use=digest(n),
            previous=d['intent']['value']['previous'],intent=digest(d['intent']),signed_quote=digest(reply),
            print_minor=a['total_minor'],delivery_minor=quote['total_minor'],total_minor=total,remaining_minor=left,
            delta_minor=delta,overrun_minor=max(0,-left),currency=req['currency'],service=kind,plan=n['projection'],
            copies=facts['n'],paper_gsm=facts['density_g_m2'],address=req['destination'],timing=timing,
            deadline=j['details']['local'],valid_from=start,until=valid,scope='training metadata only',
            pay_requested=d['selection'].get('pay_requested',False),payment_authorized=False,effects=[],
            decision='OVER_BUDGET' if left<0 else 'PENDING_EXACT_APPROVAL')
        line=(f"{facts['n']} copies on {facts['density_g_m2']} gsm. Print {amount(a['total_minor'])}. "
              f"Delivery {amount(quote['total_minor'])} ({kind}, {req['manifest']['places']} boxes). "
              f"Total {amount(total)}. ")
        if delta is not None:
            line+=f"Change {'+' if delta>0 else ''}{amount(delta)}. "
        if left<0:
            line+=f"Over budget by {amount(-left)}. Choose a revision. "
        else:
            line+=f"{amount(left)} remaining. Exact estimate approval pending. "
        line+=(f"{req['destination']}, delivery {stamp(timing['delivered'])}, deadline {result['deadline']}. "
               f"Valid until {stamp(valid)} exclusive. Training layout only. No payment or order.")
        receipt=digest(result)
        entry=dict(work=d,quote=reply,result=result,receipt=receipt,statement=line)
        extra={}
        from . import teaching_review
        if teaching_review.policy(self.build) is teaching_review.Training:
            desk=self.home.estimate_desk
            desk.current_request(j)
            extra['training_result']=desk.seal('training_result',dict(entry=digest(entry),
                request=digest(j['review_request']),technical=digest(j['technical'])))
        self.save('OVER_BUDGET' if left<0 else 'ANSWER_SAVED',statement=line,history=j['history']+[entry],
                  receipt_sha256=receipt,current=receipt,active=None,**extra)
        return entry
