"""One need, fresh local choices and a reversible training stock action. No settlement."""
import json

from config import pilot_genesis
from . import home_m6 as plan, home_domain_package as pkg, public_documents as p
from . import hold_action, operation_record as ops
from .home_handoff_window import kitchen
from .public_documents import digest, raw, require, shape

PREFIX = 'green.training.mill_agreement.v01.'
SCOPE = 'ONE_LOCAL_BAG_NO_SETTLEMENT'
now = plan.now


def read(db):
    row = db.execute('SELECT body FROM agreement_book').fetchone()
    return json.loads(row[0]) if row else None


def scope(d):
    manifest, review = pilot_genesis.build_facts(d.build)
    modules = {name:manifest['pins']['app/'+name+'.py'] for name in
               ('mill_agreement','hold_action','home_domains','operation_record','game_bank_action')}
    require(review['agreement_scope']==SCOPE and review['agreement']==modules and
            review['reviewer']!=review['author'] and review['review_decision_sha256'],'agreement_review')
    return modules['hold_action']


def checked(card, kind, signed, case):
    data = p.verify(card,PREFIX+kind,signed)
    require(data['case']==case and data['scope']==SCOPE and data['signer']==card['signer']
            and type(data['at']) is int and data['at']<=now(),'wrong_subject')
    return data


def current(start, until):
    require(start<=now()<until,'expired_terms')


def parent(d, rec):
    """Use only the accepted current projection, including all actual use links."""
    d.planning.require_current(rec)
    require(rec['current'] and rec['current']==rec['previous'],'missing_head')
    record = d.home.turn(rec['current'])['record']
    packet = rec['packet']
    m = d.planning.verify_record(record,rec['request'])
    require(m['current_candidate'] and packet==record['packet'] and packet['variant'] is None
            and m['revision']==rec['revision'] and d.planning.resolve(rec,packet['docs'])==
            (packet['model'],packet['until']),'stale_plan')
    work = record['work']
    child, join = (work['rows'][k] for k in ('compare','present'))
    producer = child['result']['result_id']
    consumer = join['invocation']['work_instance_id']
    used = join['consumed_fields']
    require(len(used)==3 and {r['output_field'] for r in used}=={'/basis','/reason','/choice'}
            and all(r['producer_actor_id']=='compare' and r['disposition']=='USED'
                    and r['source_artifact_id']==producer and r['downstream_artifact_id']==consumer for r in used),
            'unconsumed_plan')
    finding = m['finding']
    require(finding['status']=='EVALUATED' and finding['selected']==work['result']['choice']
            and len(finding['selected'])==1 and finding['selected'][0]!=plan.game.OUT,'open_choice_or_stop')
    pair, = finding['selected']
    row = work['result']['options'][pair]
    require(row['ir'] and row['state']=='AVAILABLE' and finding['outlay']==[row['paid']],'not_rational')
    proof = dict(producer=producer,consumer=consumer,used=digest(used),parent=m['parent'],
                 head=rec['current'],finding=finding,receipt=digest(record['receipt']))
    return proof, record['receipt'], row


def terms(req, docs, access, document, seller, bank):
    policy = req['policy']
    cards = policy['roster']
    require(seller in policy['mills'] and bank in policy['banks'],'wrong_roles')
    m, b = (docs[n]['value']['facts'] for n in (seller,bank))
    doc = p.verify(cards[seller],'domain.public_terms.v02',document)
    price = plan.game.number(doc['terms']['price_minor'])
    fee = plan.game.number(b['fee'])
    require(doc['issuer']==cards[seller]['signer'] and doc['product']==plan.TERMS['product']
            and digest(document)==m['document'] and doc['listing']==m['listing'] and doc['available']>=1
            and doc['terms']==dict(price_minor=price,**{k:plan.TERMS[k] for k in
                ('basis','delivery','unit','quantity','currency')})
            and m['ready'] is b['ready'] is True and b['serves'][seller] is True,'offer_binding')
    cost = access['value']['decision']['cost']
    require(cost==policy['extra']['cost'] and price+fee+cost<=policy['budget'] and
            price+fee<=policy['value'] and price>=m['expense'] and fee>=b['expense'],'ineligible')
    return dict(**plan.TERMS,mill=seller,bank=bank,pickup=doc['issuer'],processor=cards[bank]['signer'],
                item=doc['item'],listing=doc['listing'],inventory=doc['inventory'],price=price,fee=fee,
                search=cost,outlay=price+fee+cost,cap=policy['budget'],value=policy['value'])


def proposal(request, signed):
    req = request['value']
    policy = req['policy']
    cards = policy['roster']
    buyer = cards[policy['actors'][0]]
    plan.verify(buyer,'request',request)
    v = checked(buyer,'proposal',signed,req['case'])
    t, source = v['terms'],v['source']
    seller, bank = t['mill'],t['bank']
    link = digest(request)
    access = plan.verify(buyer,'access',v['access'])
    require(access['case']==req['case'] and access['request']==v['request']==link and
            access['decision']['source']==policy['extra']['source'] and v['until']<=min(
            req['until'],access['until'],v['document']['value']['until']),'wrong_scope')
    for name, kind in ((seller,'mill'),(bank,'bank')):
        doc = plan.verify(cards[name],kind,v['docs'][name])
        expected = v['access'] if name==policy['channels'][policy['extra']['source']] else None
        require(doc['case']==req['case'] and doc['request']==link and doc['name']==name
                and doc['access']==digest(expected) and doc['issued']<=v['at']<v['until']<=doc['until'],
                'wrong_post')
    m = kitchen(buyer,v['record'],plan.RECEIPT,plan.SUBJECT,
                'current_sources actual_consumption presentation_bound',None)
    require(m['case']==req['case'] and m['owner']==req['owner']['owner'] and m['current_candidate']
            and m['scope']==plan.SCOPE and m['revision']==v['revision'] and m['until']==v['until']
            and m['parent']==source['parent'] and m['finding']==source['finding']
            and m['finding']['selected']==[seller+'+'+bank] and m['finding']['outlay']==[t['outlay']]
            and m['finding']['basis']==m['basis'] and digest(v['record'])==source['receipt']
            and raw(t)==raw(terms(req,v['docs'],v['access'],v['document'],seller,bank)),
            'unrelated_plan')
    return v


def reply(request, offer, signed):
    v = proposal(request,offer)
    who = signed['value']['role']
    name = v['terms'][who]
    require(who in ('mill','bank'),'wrong_responder')
    card = request['value']['policy']['roster'][name]
    r = checked(card,'answer',signed,v['case'])
    post = v['docs'][name]
    margin = v['terms']['price' if who=='mill' else 'fee']-post['value']['facts']['expense']
    require(r['proposal']==digest(offer) and r['revision']==v['revision'] and r['terms']==v['terms']
            and r['post']==digest(post) and r['name']==name and r['margin']==margin and
            r['verdict']==('CONDITIONAL' if margin>=r['minimum'] else 'DECLINED') and
            v['at']<=r['at']<r['until']<=v['until'],'unrelated_answer')
    return r


def agreed(req, entry):
    require(set(entry['answers'])=={'mill','bank'},'answer_outstanding')
    offer = entry['proposal']
    v = proposal(req,offer)
    for who, answer in entry['answers'].items():
        r = reply(req,offer,answer)
        require(who==r['role'] and r['verdict']=='CONDITIONAL','not_agreed')
        current(r['at'],r['until'])
    return v


def check_receipt(request, wire, receipt, kind, original=None):
    body = wire['value']
    deal = body['agreement']['proposal']['value']
    t = deal['terms']
    seller = request['value']['policy']['roster'][t['mill']]
    r = checked(seller,'receipt',receipt,deal['case'])
    e = r['effect']
    require(r['wire']==digest(wire) and body['kind']==kind==e['kind']
            and e['operation']==body['operation'] and e['need']==deal['case']
            and e['agreement']==digest(body['agreement']) and e['seller']==t['pickup']
            and e['item']==t['item'] and e['delta']==(-1 if kind=='hold' else 1)
            and e['original']==digest(original) and r['after']==r['before']+e['delta']
            and body['at']<=r['at']<body['until'],'other_receipt')
    return r


class Agreement:
    def __init__(self,d):
        self.d = d
        self.rule = None
        with d.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agreement_book(id INTEGER PRIMARY KEY CHECK(id=1),body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS agreement_answers(proposal TEXT PRIMARY KEY,body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS agreement_effects(operation TEXT PRIMARY KEY,need TEXT,kind TEXT,
                    domain TEXT,item TEXT,delta INTEGER,wire BLOB,effect BLOB,receipt BLOB,native BLOB,
                    UNIQUE(need,kind));
            """)

    def held(self,db,domain,item):
        amount = 0
        for delta, wire, effect in db.execute(
                'SELECT delta,wire,effect FROM agreement_effects WHERE domain=? AND item=?',(domain,item)):
            e = json.loads(effect)
            require(e['item']==item and e['domain']==domain and e['delta']==delta and
                    e['operation']==json.loads(wire)['value']['operation'],'stock_evidence')
            amount -= delta
        require(amount in (0,1),'training_capacity')
        return amount

    def exclusive(self):
        with self.d.db() as db:
            require(not self.rule and not read(db) and not db.execute(
                'SELECT 1 FROM agreement_effects').fetchone(),'separate_need_required')

    def repost(self):
        with self.d.db() as db:
            for row, in db.execute('SELECT body FROM agreement_answers'):
                answer = json.loads(row)['value']
                require(answer['verdict']!='CONDITIONAL' or now()>=answer['until'],'firm_conditional_terms')

    def replaceable(self):
        with self.d.db() as db:
            book = read(db)
            require(not book or book['state'] in ('DECLINED','STOPPED'),'outstanding_need')

    def view(self):
        with self.d.db() as db:
            b = read(db)
        if not b:
            return None
        state = b['state']
        entry = b['rounds'][-1]
        return dict(case=b['case'],state=state,history=b['events'],head=entry['proposal']['value']['source']['head'],
                    exact=digest(entry),terms=entry['proposal']['value']['terms'],sends=b['sends'],
                    pending=1 if state=='UNKNOWN' else 0,held=1 if state=='HELD' else 0,
                    debit=0,authority=state=='PREPARED' and bool(self.d.planning.session),reads=len(b['queries']),queue=b['queue'])

    def sign(self,purpose,case,**data):
        card,store = self.d.planning.identity()
        return p.sign(store,PREFIX+purpose,dict(signer=card['signer'],scope=SCOPE,case=case,at=now(),**data))

    def enroll(self,v):
        shape(v,'decision request name minimum post')
        if self.rule:
            last = self.rule['value']
            with self.d.db() as db:
                require(not db.execute('SELECT 1 FROM agreement_answers').fetchone() and not read(db)
                        and v['request']==last['request'] and v['name']==last['name']
                        and v['post']!=last['post'] and self.d.planning.posts[-1]['value']['previous']==last['post'],
                        'unavailable_successor')
        else:
            self.exclusive()
        d = self.d
        req = v['request']['value']
        cards = req['policy']['roster']
        plan.verify(cards[req['policy']['actors'][0]],'request',v['request'])
        role = d.planning.session['role']
        post = d.planning.posts[-1]
        require(v['decision']=='LOCAL_CONDITIONAL_RESPONSE' and role in ('mill','bank')
                and d.planning.check()[0]==cards[v['name']] and post['value']['name']==v['name']
                and post['value']['request']==digest(v['request']) and v['post']==digest(post),
                'local_rule_required')
        plan.game.number(v['minimum'])
        current(req['issued'],req['until'])
        self.rule = self.sign('rule',req['case'],role=role,owner=d.owner(),until=min(
            req['until'],d.planning.session['until']),allow='CONDITIONAL_ONLY_AND_PAIRED_STOCK_RETURN',
            previous=digest(self.rule),callback=scope(d),**v)
        d.home.append('Independent minimum margin for a specific offer. No payment.', 'MILL_RULE',
                      evidence=self.rule)
        return self.rule

    def own(self):
        require(self.rule,'local_policy_missing')
        r = checked(self.d.planning.check()[0],'rule',self.rule,self.rule['value']['case'])
        require(r['owner']==self.d.owner() and r['callback']==scope(self.d),'policy_changed')
        require(r['post']==digest(self.d.planning.posts[-1]),'local_rule_obsolete')
        current(r['at'],r['until'])
        return r

    def inventory(self,db,v):
        domain, = self.d.active
        service = self.d.active[domain]
        _,package,data,_ = self.d.current(db,service)
        src = pkg.load(package,data)[1]['source']
        require(service['document']==v['document'] and digest(service['listing'])==v['terms']['listing']
                and src['item']==v['terms']['item'] and pkg.sha(data)==v['terms']['inventory'],'obsolete_inventory')
        return domain, lambda:self.d.count(db,domain,src['item'],src['total'])

    def respond(self,db,offer):
        rule = self.own()
        v = proposal(rule['request'],offer)
        current(v['at'],v['until'])
        name, role = rule['name'],rule['role']
        existing = db.execute('SELECT body FROM agreement_answers WHERE proposal=?',(digest(offer),)).fetchone()
        if existing:
            return json.loads(existing[0])
        post = self.d.planning.posts[-1]
        require(v['terms'][role]==name and v['docs'][name]==post,'not_selected_or_stale')
        if role=='mill':
            require(self.inventory(db,v)[1]()>=1,'insufficient_stock')
        margin = v['terms']['price' if role=='mill' else 'fee']-post['value']['facts']['expense']
        minimum = rule['minimum']
        accept = margin>=minimum
        response = self.sign('answer',v['case'],name=name,role=role,post=digest(post),rule=digest(self.rule),
            margin=margin,minimum=minimum,verdict='CONDITIONAL' if accept else 'DECLINED',
            reason='MEETS_LOCAL_FLOOR' if accept else 'BELOW_LOCAL_FLOOR',
            proposal=digest(offer),terms=v['terms'],revision=v['revision'],until=min(rule['until'],v['until']))
        reply(rule['request'],offer,response)
        db.execute('INSERT INTO agreement_answers VALUES(?,?)',(digest(offer),raw(response)))
        return response

    def choose(self,b,v):
        require(not b or b['state'] in ('DECLINED','STOPPED'),'outstanding_need')
        rec = self.d.planning.read()
        req = rec['request']
        case = req['value']['case']
        src, record, row = parent(self.d,rec)
        require(v==dict(decision='ASK_BOTH_ONLY',case=case,current=src['head'],finding=digest(src['finding'])),
                'fresh_pair_choice')
        if b:
            prior = b['rounds'][-1]['proposal']['value']
            require(req==b['request'] and prior['revision']<rec['revision'],'new_terms_required')
        else:
            b = dict(case=case,request=req,rounds=[],journal={},queue=[],sends=[],queries=[],events=[])
        seller, bank = row['parties']
        packet = rec['packet']
        docs = {k:packet['docs'][k] for k in row['parties']}
        report = plan.home_choices.reopen(self.d.discovery,req['value']['policy']['comparison'])
        candidate, = (c for c in report['candidates'] if c['document']==docs[seller]['value']['facts']['document'])
        doc = self.d.discovery.get(candidate['read'],'READ')['proof']['reply']['value']['result']['document']
        t = terms(req['value'],docs,rec['access'],doc,seller,bank)
        require((row['price'],row['fee'],row['paid'])==(t['price'],t['fee'],t['outlay']),'different_price')
        signed = self.sign('proposal',case,decision=v,terms=t,source=src,record=record,request=digest(req),
            revision=rec['revision'],docs=docs,access=rec['access'],document=doc,until=packet['until'],
            previous=digest(b['rounds'][-1]) if b['rounds'] else None)
        proposal(req,signed)
        b['rounds'].append(dict(proposal=signed,answers={}))
        b['state'] = 'WAITING'
        return b, signed, f"Asked {seller} and {bank} about {t['outlay']} including search. Answers outstanding."

    def buyer(self,b,action,v):
        if action=='choose':
            return self.choose(b,v)
        require(b,'no_proposal')
        case, req = b['case'],b['request']
        entry = b['rounds'][-1]
        state = b['state']
        if action=='stop':
            require(state in ('WAITING','AGREED') and v==digest(entry),'exact_stop_required')
            b['state'] = 'STOPPED'
            return b, state, 'Kitchen declined to proceed. No action issued.'
        if action=='answer':
            require(state=='WAITING','not_waiting')
            r = reply(req,entry['proposal'],v)
            current(r['at'],r['until'])
            require(r['role'] not in entry['answers'],'already_answered')
            entry['answers'][r['role']] = v
            text = f"{r['name']} · margin {r['margin']}, minimum {r['minimum']}. "
            if r['verdict']=='DECLINED':
                b['state'] = 'DECLINED'
                text += 'Declined this pair. Any conditional assent lapses. Request new terms or stop.'
            elif len(entry['answers'])==2:
                agreed(req,entry)
                b['state'] = 'AGREED'
                text += 'Both agree conditionally. A separate stock decision is required.'
            else:
                text += 'Conditional assent. Another answer is outstanding.'
            return b, digest(entry), text
        if action in ('prepare','send'):
            require(state==('AGREED' if action=='prepare' else 'PREPARED'),'no_exact_authority')
            deal = agreed(req,entry)
            rec = self.d.planning.read()
            require(parent(self.d,rec)[0]==deal['source'] and rec['request']==req,'obsolete_selection')
            if action=='prepare':
                require(v==dict(decision='SIMULATE_ONE_HOLD_AND_RETURN',case=case,
                        agreement=digest(entry),terms=deal['terms']),'exact_stock_choice')
                until = min(r['value']['until'] for r in entry['answers'].values())
                choice = self.sign('choice',case,until=until,**{k:v[k] for k in ('decision','agreement','terms')})
                op = digest([case,'hold',digest(choice)])
                wire = self.sign('wire',case,kind='hold',operation=op,receiver=deal['terms']['pickup'],
                                 choice=choice,agreement=entry,until=until)
                ops.stage(b,'hold',wire,units=1)
                b['state'] = 'PREPARED'
                return b, op, 'Authorized one training bag and paired return only. Not sent.'
            require(v==b['journal']['hold']['operation'],'wrong_operation')
            body = ops.release(b,'hold',now())
            current(body['value']['at'],body['value']['until'])
            b['state'] = 'UNKNOWN'
            b['dispatch'] = self.sign('dispatch',case,operation=v,wire=digest(body),state=b['state'])
            return b, dict(body=body,dispatch=b['dispatch']), 'Hold outcome unknown. One bag exposed. No repeat or substitute.'
        row = b['journal']['hold']
        op = row['operation']
        wire = row['body']
        t = entry['proposal']['value']['terms']
        cards = req['value']['policy']['roster']
        require(self.d.card()==cards[req['value']['policy']['actors'][0]] and
                self.d.owner()==req['value']['owner'],'other_kitchen')
        if action=='query':
            require(state=='UNKNOWN' and not b['queries'] and v==dict(case=case,decision='STATUS_ONLY',
                    operation=op,wire=row['sha256'],receiver=t['pickup']),'read_only_choice_required')
            until = self.d.lease()
            current(now(),until)
            query = self.sign('query',case,decision=v,until=until,operation=op,wire=row['sha256'])
            b['queries'].append(dict(state='WAITING',query=query))
            return b, query, 'New read decision. Original status only.'
        if action=='recover':
            require(state=='UNKNOWN' and b['queries'],'no_query')
            ans = checked(cards[t['mill']],'status',v,case)
            last = b['queries'][-1]
            current(last['query']['value']['at'],last['query']['value']['until'])
            ops.answer(last,ans,'hold',row)
            check_receipt(req,wire,ans['receipt'],'hold')
            row.update(state='HELD',receipt=ans['receipt'])
            last.update(state='ANSWERED',response=v)
            b.update(state='HELD',ack=self.sign('seen',case,operation=op,receipt=digest(row['receipt']),
                                                 status=digest(v)))
            return b, dict(status=v,ack=b['ack']), 'Original receipt recovered. One bag held. No debit.'
        require(action=='finish' and state=='HELD','unexpected_transition')
        ret = checked(cards[t['mill']],'wire',v['wire'],case)
        require(ret['agreement']==entry and ret['original']==op and ret['operation']==digest([op,'release']),
                'wrong_release')
        r = check_receipt(req,v['wire'],v['receipt'],'release',row['receipt'])
        require(r['after']==row['receipt']['value']['before'],'not_restored')
        b.update(state='RELEASED',release=v)
        return b, digest(v['receipt']), 'Mill returned the same bag to available stock. No outstanding hold or payment.'

    def perform(self,db,body,dispatch=None):
        rule = self.own()
        require(rule['role']=='mill','mill_only')
        req = rule['request']
        buyer = req['value']['policy']['roster'][req['value']['policy']['actors'][0]]
        card = self.d.planning.check()[0]
        case = rule['case']
        kind = body['value']['kind']
        require(kind in ('hold','release'),'stock_only')
        hold = kind=='hold'
        x = checked(buyer if hold else card,'wire',body,case)
        op = x['operation']
        exists = db.execute('SELECT wire,receipt FROM agreement_effects WHERE operation=?',(op,)).fetchone()
        if exists:
            return ops.replay(exists,body)
        choice = x['choice']
        entry = x['agreement']
        offer = entry['proposal']
        v = agreed(req,entry)
        t = v['terms']
        require(rule['name']==t['mill'] and card['signer']==x['receiver']==t['pickup'],'wrong_mill')
        stored = db.execute('SELECT body FROM agreement_answers WHERE proposal=?',(digest(offer),)).fetchone()
        require(stored and stored[0]==raw(entry['answers']['mill']) and
                entry['answers']['mill']['value']['rule']==digest(self.rule),'missing_mill_assent')
        original = None
        if hold:
            gate = checked(buyer,'dispatch',dispatch,case)
            decision = checked(buyer,'choice',choice,case)
            require(gate['operation']==op==digest([case,kind,digest(choice)]) and gate['wire']==digest(body)
                    and gate['state']=='UNKNOWN' and x['at']<=gate['at']<x['until']==decision['until']
                    and x['until']==min(r['value']['until'] for r in entry['answers'].values())
                    and decision['agreement']==digest(entry) and decision['terms']==t
                    and decision['decision']=='SIMULATE_ONE_HOLD_AND_RETURN','hold_permission')
        else:
            old, original = self.original(db,x['original'])
            decision = checked(card,'return',choice,case)
            require(old['value']['agreement']==entry and op==digest([x['original'],'release'])
                    and decision['receipt']==digest(original) and decision['rule']==digest(self.rule)
                    and x['until']==decision['until']==rule['until'],'return_permission')
        domain, available = self.inventory(db,v)
        before = available()
        effect = dict(kind=kind,operation=op,need=case,agreement=digest(entry),seller=x['receiver'],
                      domain=domain,item=t['item'],delta=-1 if hold else 1,original=digest(original))
        require(not db.execute('SELECT 1 FROM agreement_effects WHERE need=? AND kind=?',
                               (case,kind)).fetchone() and before+effect['delta']>=0,'already_or_unavailable')
        permit = self.sign('permit',case,wire=digest(body),rule=digest(self.rule),effect=digest(effect),
                           proof=digest(dispatch),until=x['until'])
        def authorize():
            require(db.in_transaction and self.rule['value']==rule and self.d.owner()==rule['owner']
                    and self.d.planning.posts[-1]==v['docs'][t['mill']] and not self.d.procurement.managed()
                    and self.inventory(db,v)[0]==domain,'stock_authority_changed')
            end = min(x['until'],rule['until'],self.d.lease())
            current(x['at'],end)
            return end
        proof = hold_action.dispatch(db,body,dict(rule=self.rule,permit=permit),effect,before,
                                     authorize,rule['callback'],available)
        receipt = self.sign('receipt',case,effect=effect,wire=digest(body),native=digest(proof),
                            permit=permit,before=before,after=available())
        check_receipt(req,body,receipt,kind,original)
        require(db.execute('UPDATE agreement_effects SET receipt=?,native=? WHERE operation=? AND receipt IS NULL',
                           (raw(receipt),raw(proof),op)).rowcount==1,'incomplete_action')
        authorize()
        return receipt

    def original(self,db,op):
        row = db.execute("SELECT wire,receipt FROM agreement_effects WHERE operation=? AND kind='hold'",(op,)).fetchone()
        require(row,'unresolved_original')
        body, receipt = map(json.loads,row)
        check_receipt(self.rule['value']['request'],body,receipt,'hold')
        return body,receipt

    def lookup(self,db,v):
        rule = self.own()
        req = rule['request']['value']
        buyer = req['policy']['roster'][req['policy']['actors'][0]]
        q = checked(buyer,'query',v,rule['case'])
        current(q['at'],q['until'])
        body,receipt = self.original(db,q['operation'])
        require(q['decision']['decision']=='STATUS_ONLY' and q['wire']==digest(body)
                and q['decision']['receiver']==body['value']['receiver'],'other_requested_operation')
        return self.sign('status',q['case'],operation=q['operation'],kind='hold',query=digest(v),
                         body_sha256=digest(body),receipt=receipt)

    def release(self,db,v):
        rule = self.own()
        req = rule['request']['value']
        buyer = req['policy']['roster'][req['policy']['actors'][0]]
        seen = checked(buyer,'seen',v['ack'],rule['case'])
        card = self.d.planning.check()[0]
        ans = checked(card,'status',v['status'],rule['case'])
        op = seen['operation']
        body,receipt = self.original(db,op)
        require(ans['operation']==op and ans['receipt']==receipt and seen['receipt']==digest(receipt)
                and seen['status']==digest(v['status']),'recovery_required')
        wire = self.sign('wire',rule['case'],kind='release',receiver=card['signer'],original=op,
            operation=digest([op,'release']),agreement=body['value']['agreement'],until=rule['until'],
            choice=self.sign('return',rule['case'],receipt=digest(receipt),rule=digest(self.rule),
                             ack=digest(v['ack']),until=rule['until']))
        return dict(wire=wire,receipt=self.perform(db,wire))

    def command(self,action,v):
        scope(self.d)
        require(not self.d.procurement.managed(),'m6_prior_obligation')
        if action=='enroll':
            return self.enroll(v)
        with self.d.lock,self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if action=='respond':
                return self.respond(db,v)
            if action=='receive':
                return self.perform(db,v['body'],v['dispatch'])
            if action=='lookup':
                return self.lookup(db,v)
            if action=='release':
                return self.release(db,v)
            b = read(db)
            b, result, text = self.buyer(b,action,v)
            b['events'].append(dict(state=b['state'],action=action,at=now(),input=digest(v),
                                    output=digest(result),text=text))
            db.execute('INSERT OR REPLACE INTO agreement_book VALUES(1,?)',(raw(b),))
            return result
