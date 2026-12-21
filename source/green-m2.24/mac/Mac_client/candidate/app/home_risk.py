"""Advisory pickup research in Home. One local resource ledger and read-only peer answers."""
import json
import time

from config import pilot_genesis
from . import home_m6 as plan, native_authority, operation_record as ops, public_documents as p
from . import risk_engine, risk_work, preference_roles
from .home_handoff_window import kitchen
from .public_documents import digest, raw, require, shape

P = 'green.pickup.inquiry.v01.'
SCOPE = 'ONE_NONBINDING_INQUIRY'
PREDICATE = 'compare_investigation_policies'
VALIDATORS = 'applicable_terms actual_parent advisory_only'
now = plan.now


def load(db):
    r = db.execute('SELECT state FROM research_need WHERE id=1').fetchone()
    return json.loads(r[0]) if r else None


def check(card,kind,document,case):
    v = p.verify(card,P+kind,document)
    require(v['case']==case and v['signer']==card['signer'] and v['scope']==SCOPE
            and v['at']<=now() and v['at']<v['until'],'research_identity')
    return v


def applicable(issued,until,at):
    require(issued<=at<until,'expired_research')


def bindings(d):
    build,review = pilot_genesis.build_facts(d.build)
    require(review['research_scope']==SCOPE and review['author']!=review['reviewer']
            and review['risk_research']['home_risk']==build['pins']['app/home_risk.py'],'research_admission')
    return review


def live_plan(d):
    rec = d.planning.read()
    req = d.planning.require_current(rec)
    require(not d.procurement.managed() and not d.deal.view() and rec['current'] and rec['access']
            and rec['previous']==rec['current'],'unresolved_or_missing')
    record = d.home.turn(rec['current'])['record']
    m = d.planning.verify_record(record,rec['request'])
    pack = rec['packet']
    require(record['packet']==pack and pack['variant'] is None and m['current_candidate']
            and d.planning.resolve(rec,pack['docs'])==(pack['model'],pack['until'])
            and m['finding']['status']=='EVALUATED','source_change')
    return rec,req,m


def portfolio(rec,profile):
    packet = rec['packet']
    model = packet['model']
    focus = profile['candidate']
    seller,bank = focus['mill'],focus['bank']
    docs = packet['docs']
    require(model['banks'][bank]['serves'][seller] and model['banks'][bank]['ready']
            and model['mills'][seller]['ready'] and not model['obligation'],'incompatible_or_blocked')
    terms = dict(**plan.TERMS,**focus,listing=docs[seller]['value']['facts']['listing'],
                 price=model['mills'][seller]['price'],fee=model['banks'][bank]['fee'],
                 sunk=model['search'],limit=model['budget'],value=model['value'])
    require(terms['price']+terms['fee']+terms['sunk']<=terms['limit'],'cash_limit')
    roster = rec['request']['value']['policy']['roster']
    menu = {}
    for q in profile['questions']:
        name = q['name']
        issuer = q['issuer']
        require(q['cost']<=profile['research_cap'] and issuer==(bank if name=='processor' else seller),
                'research_terms')
        base = dict(case=packet['case'],purpose=SCOPE,issuer=issuer,target=roster[issuer]['signer'],
                    subject=terms,question=q,owner=rec['request']['value']['actor'],
                    sources={k:digest(v) for k,v in docs.items()},head=rec['current'],
                    basis=digest(packet),revision=packet['revision'],until=packet['until'])
        menu[name] = dict(**base,work='research:'+digest(base))
    require(len(menu)==2 and len({x['target'] for x in menu.values()})==2,'portfolio')
    return menu


def current_answer(head,wire,answer,card,at):
    w = wire['value']
    a = check(card,'answer',answer,w['case'])
    require(a['operation']==w['operation'] and a['body_sha256']==digest(wire)
            and a['work']==w['item']['work'] and a['post']==w['item']['sources'][w['item']['issuer']]
            and a['head']==w['head'] and a['signal'] in risk_engine.SIGNALS and a['binding'] is False
            and w['at']<=a['at']<a['until']<=w['until'],'wrong_answer')
    applicable(a['at'],a['until'],at)
    require(a['head']==head,'obsolete_forecast')
    return a


def verify_entry(card,record,case):
    packet,work = record['packet'],record['work']
    m = kitchen(card,record['receipt'],P+'finding',PREDICATE,VALIDATORS,None)
    parent = work['rows']['present']
    child = work['rows']['compare']
    refs = parent['consumed_fields']
    require(m['case']==packet['case']==case and m['scope']==SCOPE and m['basis']==digest(packet)
            and m['before']==packet['previous'] and m['mode']==packet['mode'] and m['until']==packet['until']
            and m['proof']==digest(work) and m['result']==work['summary']
            and m['parent']==parent['result']['result_id']
            and m['producer']==child['result']['result_id'] and len(refs)==len(risk_work.FIELDS)
            and {r['output_field'] for r in refs}=={'/'+k for k in risk_work.FIELDS}
            and all(r['disposition']=='USED' and r['source_artifact_id']==m['producer'] and
                    r['downstream_artifact_id']==parent['invocation']['work_instance_id'] for r in refs)
            and parent['result']['output'][0]['value']==digest(m['result'])
            and m['result']['reason']==digest(work['result']) and m['result']['basis']==digest(packet)
            and m['text']==record['text'],'research_consumer')
    return m


class Research:
    def __init__(self,d):
        self.assignment = None
        self.d = d
        self.peer = None
        self.active = None
        with d.db() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS research_need(id INTEGER PRIMARY KEY CHECK(id=1),state BLOB NOT NULL);
              CREATE TABLE IF NOT EXISTS research_answers(op TEXT PRIMARY KEY,need TEXT UNIQUE,body BLOB,answer BLOB);
            """)

    def matched(self,b,at):
        g=b['grant']['value']
        proof=b['preference']
        require(g['preference']==digest(proof),'changed_preference')
        selected=preference_roles.resolve(proof['assignment'],proof['confirmed'],proof['profiles'],
            bindings(self.d)['studies'],self.d.build.identity,at)
        require(selected==g['profile'],'changed_objective')
        if self.active:
            require(self.assignment==proof['assignment'],'other_buyer')
        return selected

    def unstarted(self):
        with self.d.db() as db:
            require(not load(db) and self.peer is None,'research_already_scoped')

    def sign(self,purpose,case,until,**fields):
        card,store = self.d.planning.check()
        at = now()
        require(at<until<=self.d.planning.session['until'],'scope_expired')
        return p.sign(store,P+purpose,dict(signer=card['signer'],scope=SCOPE,at=at,until=until,case=case,**fields))

    def peer_policy(self,v):
        self.unstarted()
        shape(v,'request name rule permit')
        r = v['request']['value']
        policy = r['policy']
        card = policy['roster'][v['name']]
        plan.verify(policy['roster'][policy['actors'][0]],'request',v['request'])
        post = self.d.planning.posts[-1]
        rule = v['rule']
        require(v['permit']=='INFORMATION_ONLY' and self.d.planning.check()[0]==card
                and post['value']['name']==v['name'] and post['value']['request']==digest(v['request']),
                'wrong_owner')
        if rule['type']=='processor':
            shape(rule,'type minimum')
            require(v['name'] in policy['banks'],'not_bank')
            plan.game.number(rule['minimum'])
        else:
            shape(rule,'type clear')
            require(rule['type']=='lane' and v['name'] in policy['mills'] and type(rule['clear']) is bool,
                    'not_mill')
        self.peer = self.sign('rule',r['case'],post['value']['until'],post=digest(post),**v)
        self.d.home.append('Authorized one nonbinding response for this posting.','LOCAL_RESEARCH',rule=self.peer)
        return dict(enrolled=True,post=digest(post))

    def peer_context(self):
        require(self.peer,'peer_offline')
        r = check(self.d.planning.check()[0],'rule',self.peer,self.peer['value']['case'])
        applicable(r['at'],r['until'],now())
        req = r['request']['value']
        post = self.d.planning.posts[-1]
        require(r['post']==digest(post),'post_replaced')
        cfg = req['policy']
        return r,post['value']['facts'],cfg['roster'][cfg['actors'][0]]

    def verify_lane(self,subject,name,facts):
        service, = self.d.active.values()
        require(subject['mill']==name and subject['listing']==facts['listing']==digest(service['listing'])
                and subject['price']==service['document']['value']['terms']['price_minor'],'other_lane')

    def respond(self,db,wire):
        rule,facts,buyer = self.peer_context()
        case = rule['case']
        v = check(buyer,'request',wire,case)
        existing = db.execute('SELECT body,answer FROM research_answers WHERE op=?',(v['operation'],)).fetchone()
        if existing:
            return ops.replay(existing,wire)
        applicable(v['at'],v['until'],now())
        grant = check(buyer,'grant',v['grant'],case)
        release = check(buyer,'permit',v['permit'],case)
        item = v['item']
        subject = item['subject']
        kind = rule['rule']['type']
        name = rule['name']
        require(item['issuer']==name and item['target']==rule['signer'] and item['question']['name']==kind
                and item['question']['issuer']==name and item['owner']==buyer['signer'] and item['purpose']==SCOPE
                and item['case']==case and item['sources'][name]==rule['post']
                and item['work']=='research:'+digest({k:x for k,x in item.items() if k!='work'})
                and grant['menu'][kind]==item==release['item'] and grant['intent']==digest(rule['request'])
                and release['grant']==digest(v['grant']) and v['head']==release['head']
                and grant['at']<=release['at']<=v['at']<v['until']==release['until']==grant['until']==item['until']
                and v['until']<=rule['until'] and release['action']=='ASK_ONCE'
                and v['operation']==digest([case,item['work'],digest(v['permit'])])
                and all(subject[k]==x for k,x in plan.TERMS.items()) and facts['ready'] is True,
                'question_scope')
        if kind=='processor':
            require(subject['bank']==name and subject['fee']==facts['fee'] and facts['serves'][subject['mill']],
                    'unavailable_service')
            clear = facts['fee']-facts['expense']>=rule['rule']['minimum']
        else:
            self.verify_lane(subject,name,facts)
            clear = rule['rule']['clear']
        answer = self.sign('answer',case,v['until'],operation=v['operation'],work=item['work'],
            head=v['head'],post=rule['post'],body_sha256=digest(wire),binding=False,
            signal='CLEAR' if clear else 'ALERT')
        db.execute('INSERT INTO research_answers VALUES(?,?,?,?)',(v['operation'],case,raw(wire),raw(answer)))
        return answer

    def lookup(self,db,query):
        r,_,buyer = self.peer_context()
        q = check(buyer,'query',query,r['case'])
        applicable(q['at'],q['until'],now())
        row = db.execute('SELECT body,answer FROM research_answers WHERE op=?',(q['operation'],)).fetchone()
        require(row and q['receiver']==r['signer'] and q['mode']=='STATUS_ONLY'
                and digest(json.loads(row[0]))==q['wire'],'wrong_read')
        return self.sign('status',q['case'],q['until'],operation=q['operation'],kind='research',
                         query=digest(query),body_sha256=q['wire'],original=json.loads(row[1]))

    def demand(self,b):
        rec,req,m = live_plan(self.d)
        require(self.active==digest(b['grant']) and b['case']==req['case'] and self.d.owner()==req['owner']
                and req['policy']['roster'][req['policy']['actors'][0]]==self.d.planning.check()[0],
                'no_research_authority')
        g = check(self.d.planning.check()[0],'grant',b['grant'],b['case'])
        applicable(g['at'],g['until'],now())
        require(g['intent']==digest(rec['request']) and g['plan']==rec['current'] and
                g['receipt']==digest(self.d.home.turn(rec['current'])['record']['receipt']) and
                g['menu']==portfolio(rec,g['profile']) and g['until']==m['until'],'outdated_basis')
        self.matched(b,now())
        return rec,g

    def start(self,v):
        self.unstarted()
        shape(v,'choice current confirmed profiles')
        proof=dict(assignment=self.assignment,confirmed=v['confirmed'],profiles=v['profiles'])
        profile=preference_roles.resolve(self.assignment,v['confirmed'],v['profiles'],
            bindings(self.d)['studies'],self.d.build.identity,now())
        rec,req,m = live_plan(self.d)
        require(v['choice']=='COMPARE_AND_SCHEDULE' and v['current']==rec['current']
                and profile['slots']==1,
                'no_research_grant')
        menu = portfolio(rec,profile)
        grant = self.sign('grant',req['case'],m['until'],profile=profile,preference=digest(proof),menu=menu,plan=rec['current'],
            intent=digest(rec['request']),choice=v['choice'],
            receipt=digest(self.d.home.turn(rec['current'])['record']['receipt']))
        b = dict(case=req['case'],preference=proof,grant=grant,head=None,history=[],events=[],state='OPEN',
                 left=profile['slots'],paid=0,queue=[],journal={},sends=[],queries=[],late=[])
        with self.d.db() as db:
            db.execute('INSERT INTO research_need VALUES(1,?)',(raw(b),))
        self.active = digest(grant)
        return grant

    def basis(self):
        return self.d.planning.read()

    def calculation(self,b,mode,answer=None,patch=None):
        rec,g = self.demand(b)
        profile = json.loads(raw(g['profile']))
        if mode=='CONTROL':
            shape(patch,'direct_cost')
            q = next(x for x in profile['questions'] if x['name']==risk_engine.DIRECT)
            q['cost'] = plan.game.number(patch['direct_cost'])
        anchor = digest([b['grant'],rec['packet']])
        pk = dict(case=b['case'],owner=self.d.owner(),previous=b['head'],revision=len(b['history'])+1,
            until=g['until'],intent=g['intent'],conditions=dict(current=True,allowed=True),
            mode=mode,anchor=anchor,profile=profile,model=rec['packet']['model'],
            menu=portfolio(rec,profile),answer=answer,paid=b['paid'],policy=b.get('policy'))
        def current():
            with self.d.db() as db:
                require(load(db)==b and self.active==digest(b['grant']) and
                        self.basis()==rec and not self.d.procurement.managed(),'changed_head')
            applicable(g['at'],g['until'],now())
        work = risk_work.run(self.d.build,current,pk)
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
        statement = p.sign(self.d.planning.check()[1],P+'finding',dict(material=m,
                           decision=review['result']['decision_id'],root_sha256=digest(review)))
        record = dict(packet=pk,work=work,text=text,receipt=dict(statement=statement,review=review))
        verify_entry(self.d.planning.check()[0],record,b['case'])
        return record

    def publish(self,db,b,record):
        pk = record['packet']
        m = verify_entry(self.d.planning.check()[0],record,b['case'])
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
        rec = self.basis()
        cfg = rec['request']['value']['policy']
        buyer = cfg['roster'][cfg['actors'][0]]
        g = check(buyer,'grant',b['grant'],b['case'])
        require(g['intent']==digest(rec['request']) and g['plan']==rec['current'],'other_case')
        self.matched(b,g['at'])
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
        state = b['state']
        g = b['grant']['value']
        if op=='forecast':
            require(state=='OPEN' and v==digest(b['grant']),'research_once')
            out = self.publish(db,b,record)
            finding = out['finding']
            b.update(policy=finding['policy'],state='OFFERED' if finding['request'] else 'STOPPED')
            return out
        if op=='claim':
            require(state=='OFFERED' and b['left']==1,'slot_spent')
            self.demand(b)
            require(v in g['menu'].values(),'unknown_request')
            offer = self.d.home.turn(b['head'])['record']
            finding = verify_entry(self.d.planning.check()[0],offer,b['case'])['result']
            require(finding['request']==v['work'] and v==g['menu'][finding['question']],'lower_value')
            b.update(state='ALLOCATED',selected=v,left=0)
            return v
        if op=='prepare':
            require(state=='ALLOCATED' and not b['journal'],'no_allocation')
            self.demand(b)
            require(v==dict(action='ASK_ONCE',head=b['head'],grant=digest(b['grant']),item=b['selected']),
                    'exact_question_required')
            permit = self.sign('permit',b['case'],g['until'],**v)
            ident = digest([b['case'],v['item']['work'],digest(permit)])
            wire = self.sign('request',b['case'],g['until'],operation=ident,head=b['head'],
                             grant=b['grant'],permit=permit,item=b['selected'])
            ops.stage(b,'research',wire,cost=b['selected']['question']['cost'])
            b['state']='PREPARED'
            return ident
        if op=='send':
            require(state=='PREPARED' and not b['sends'],'already_consumed')
            self.demand(b)
            row = b['journal']['research']
            require(row['operation']==v and b['paid']==0 and b['left']==0,'wrong_operation')
            result = ops.release(b,'research',now())
            b.update(state='UNKNOWN',paid=row['cost'])
            return result
        row = b['journal']['research']
        wire = row['body']
        item = b['selected']
        rec,g = self.demand(b)
        peer = rec['request']['value']['policy']['roster'][item['issuer']]
        if op=='query':
            require(state=='UNKNOWN' and not b['queries'] and v==dict(mode='STATUS_ONLY',receiver=item['target'],
                    operation=row['operation'],wire=row['sha256']),'status_choice')
            query = self.sign('query',b['case'],g['until'],**v)
            b['queries'].append(dict(query=query,state='WAITING'))
            return query
        if op=='accept_answer':
            require(state=='UNKNOWN' and not b['queries'] and v==record['packet']['answer'],'not_awaiting')
            current_answer(b['head'],wire,v,peer,now())
            out = self.publish(db,b,record)
            row.update(state='ANSWERED',receipt=v)
            b.update(state='RESOLVED')
            return out
        if op=='receive':
            require(state=='UNKNOWN' and len(b['queries'])==1,'not_awaiting')
            r = check(peer,'status',v,b['case'])
            ops.answer(b['queries'][0],r,'research',row)
            require(r['original']==record['packet']['answer'],'foreign_signal')
            current_answer(b['head'],wire,r['original'],peer,now())
            out = self.publish(db,b,record)
            b['queries'][0].update(state='ANSWERED',response=v)
            row.update(state='ANSWERED',receipt=r['original'])
            b.update(state='RESOLVED')
            return out
        require(op=='late' and state=='RESOLVED' and v==row['receipt'],'not_historical')
        try:
            current_answer(b['head'],wire,v,peer,now())
        except ValueError as e:
            require(str(e)=='obsolete_forecast','unexpected_staleness')
            b['late'].append(dict(answer=digest(v),reason=str(e),head=b['head']))
            return b['late'][-1]
        raise ValueError('late_delivery_not_rejected')

    def command(self,op,v):
        bindings(self.d)
        if op=='policy':
            return self.peer_policy(v)
        if op=='start':
            return self.start(v)
        if op in ('respond','lookup'):
            with self.d.db() as db:
                if op=='respond':
                    db.execute('BEGIN IMMEDIATE')
                    return self.respond(db,v)
                return self.lookup(db,v)
        with self.d.db() as db:
            b = load(db)
        require(b is not None,'no_research_case')
        prior = raw(b)
        record = None
        if op=='forecast':
            require(b['state']=='OPEN','research_once')
            record = self.calculation(b,'FORECAST')
        if op=='control':
            require(b['state']=='OFFERED','noncurrent_only')
            return self.calculation(b,'CONTROL',patch=v)
        if op=='sensitivity':
            rec,g = self.demand(b)
            require(b['state']=='OFFERED','noncurrent_only')
            return risk_engine.inspect(rec['packet']['model'],g['profile'],dict(current=True,allowed=True),
                                       digest([b['grant'],rec['packet']]),v)
        if op=='accept_answer':
            rec,g = self.demand(b)
            require(b['state']=='UNKNOWN' and not b['queries'],'not_awaiting')
            peer = rec['request']['value']['policy']['roster'][b['selected']['issuer']]
            current_answer(b['head'],b['journal']['research']['body'],v,peer,now())
            record = self.calculation(b,'UPDATED',answer=v)
        if op=='receive':
            rec,g = self.demand(b)
            require(b['state']=='UNKNOWN' and b['queries'],'not_awaiting')
            peer = rec['request']['value']['policy']['roster'][b['selected']['issuer']]
            r = check(peer,'status',v,b['case'])
            row = b['journal']['research']
            ops.answer(b['queries'][0],r,'research',row)
            current_answer(b['head'],row['body'],r['original'],peer,now())
            record = self.calculation(b,'UPDATED',answer=r['original'])
        if op=='expiry_check':
            rec,g = self.demand(b)
            row = b['journal']['research']
            peer = rec['request']['value']['policy']['roster'][b['selected']['issuer']]
            require(v==row['receipt'],'other_answer')
            # Only tighten the effective time in this read-only boundary check.
            current_answer(row['body']['value']['head'],row['body'],v,peer,v['value']['until'])
            raise RuntimeError('exclusive_expiry')
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            require(raw(load(db))==prior,'generation_conflict')
            result = self.transition(db,b,op,v,record)
            b['events'].append(dict(op=op,at=now(),state=b['state'],input=digest(v),result=digest(result),
                                    head=b['head'],left=b['left'],paid=b['paid']))
            require(db.execute('UPDATE research_need SET state=? WHERE id=1 AND state=?',
                               (raw(b),prior)).rowcount==1,'generation_conflict')
        return result
