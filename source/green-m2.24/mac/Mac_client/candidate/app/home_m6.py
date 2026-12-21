"""Local, informational Home comparison. Durable facts never reopen a signing scope."""
import json
import re
import time

from config import pilot_genesis as genesis
from . import home_choices, m6_game as game, m6_work, native_authority, public_documents as p
from .public_documents import raw, digest, require, shape

PROFILE = 'green.mill.planning.v01'
TERMS = dict(currency='GAME_EUR', unit='1 kg bag', product='Wheat flour', quantity=1,
             delivery='local_pickup', basis='ALL_IN_AT_PICKUP', payer='BUYER', transport=0)
SCOPE = 'LOCAL_COMPARISON_ONLY'


def now():
    return int(time.time())


def available(view, prior):
    require(not prior and view is None, 'm6_prior_obligation')


def consent(value):
    require(value is None or type(value) is bool, 'm6_posting')


def amount(value):
    if value is not None:
        game.number(value)


def verify(card, kind, signed):
    v = p.verify(card, PROFILE+'.'+kind, signed)
    require(v['actor'] == card['signer'] and v['scope'] == SCOPE and v['terms'] == TERMS
            and type(v['issued']) is type(v['until']) is int and v['issued'] < v['until'], 'm6_document')
    return v


def label(name):
    require(type(name) is str and re.fullmatch('[a-zA-Z][a-zA-Z0-9]{0,11}',name)
            and name != game.OUT,'m6_name')


def change(rows, earlier):
    if earlier is None:
        return 'Initial comparison. Refusal retains any information cost already incurred.'
    old = earlier['model']
    edits = []
    for k, v in rows['banks'].items():
        prior = old['banks'][k]
        if v['visible'] and not prior['visible']:
            edits.append(k+' now visible')
        elif prior != v:
            for field in sorted(v):
                if prior.get(field) != v[field]:
                    edits.append(f'{k} {field} {prior.get(field)} to {v[field]}')
    if rows['search'] != old['search']:
        edits.append(f"information cost {old['search']} to {rows['search']}")
    if rows['value'] != old['value']:
        edits.append('different stated value')
    return ', '.join(edits) or 'Rechecked postings'


def explain(proof, previous, cause):
    answer, result = proof['summary'], proof['result']
    join = lambda names: ', '.join(names or []) or 'undetermined'
    lines = [f"Revision {answer['revision']} · {cause}. GAME_EUR cents. Planning only.",
             f"Buyer proposal {join(answer['selected'])}. {answer['status']}.",
             f"Equal weights {join(result['agreement'])}. Pareto frontier {join(result['front'])}.",
             "Utility order " + ', '.join(result['actors']) + "."]
    for key, row in result['options'].items():
        cost = ('unknown' if row['paid'] is None else
                f"{row['price']} price + {row['fee']} fee + {result['cost']} search = {row['paid']}")
        why = ', '.join(row['reasons']) or ('veto incentive' if row['ir'] is False else row['state'])
        lines.append(f"{key} · {cost} · {why} · utilities {row['u']}")
    delta = game.comparison(previous, result)
    for row in delta or []:
        lines.append(f"{row['old']} to {row['new']} · changes {row['utility_change']}, sum {row['sum_change']:+d}.")
    lines.append("Search is modeled once even on refusal. No posting implies consent. No ledger action.")
    return dict(text='\n'.join(lines), differences=delta, finding=answer)


class Desk:
    def __init__(self, domains):
        self.d = domains
        self.home = domains.home
        self.session = None
        self.posts = []
        self.pending = {}
        with self.d.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS mill_plans(id TEXT PRIMARY KEY, body BLOB NOT NULL)')

    def identity(self):
        if self.d.active:
            service, = self.d.active.values()
            with self.d.db() as db:
                self.d.current(db, service)
            return service['server'].card, service['server'].store
        return self.d.card(), self.home.folder/'domain-visitor'

    def check(self):
        require(self.session and self.session['until'] > time.time() and self.d.lease() > time.time()
                and self.session['owner'] == self.d.owner(), 'm6_inactive')
        card, store = self.identity()
        require(card == self.session['card'], 'm6_changed_identity')
        return card, store

    def issue(self, kind, case, until, **fields):
        card, store = self.check()
        at = now()
        stop = min(self.session['until'], until)
        require(at < stop, 'm6_expired')
        return p.sign(store, PROFILE+'.'+kind, dict(case=case, actor=card['signer'], scope=SCOPE,
            owner=self.session['owner'], terms=TERMS, issued=at, until=stop, **fields))

    def enroll(self, v):
        shape(v, 'role card owner scope until')
        require(self.session is None and v['role'] in ('kitchen','mill','bank','index')
                and v['card'] == self.identity()[0] and v['scope']==SCOPE and v['owner']==self.d.owner()
                and type(v['until']) is int and now()<v['until']<=self.d.lease()
                and (v['role']=='mill') == bool(self.d.active), 'm6_local_decision')
        genesis.recheck_build(self.d.build)
        self.session = v
        return digest(v)

    def start(self, v):
        shape(v, 'decision roster actors mills banks channels comparison comparison_rule budget value prior extra')
        require(v['decision']=='COMPARE_A_ONLY' and self.session['role']=='kitchen', 'm6_read_scope')
        available(self.d.procurement.view(), v['prior'])
        roster, actors, channels = v['roster'], v['actors'], v['channels']
        require(len(actors)==len(set(actors))==5 and len(v['mills'])==len(v['banks'])==2
                and set(actors[1:])==set(v['mills']+v['banks'])
                and len(channels)==2 and set(roster)==set(actors)|set(channels) and len(roster)==7
                and sorted(channels.values())==sorted(v['banks']) and v['extra']['source'] in channels
                and roster[actors[0]]==self.check()[0], 'm6_roles')
        for name, card in roster.items():
            label(name)
            p.endpoint(card)
        require(len({r['signer'] for r in roster.values()})==7, 'm6_independent_roles')
        amount(v['value'])
        game.number(v['budget'])
        game.number(v['extra']['cost'])
        report = home_choices.reopen(self.d.discovery, v['comparison'])
        rule = self.d.discovery.get(report['rule'],'KITCHEN')['policy']
        require(report['rule']==v['comparison_rule'] and rule['ceiling_minor']==v['budget'] and rule['supplier']['attribute']=='Retail'
                and all(TERMS[k]==rule[k] for k in ('unit','quantity','product','currency','basis','delivery'))
                and {r['seller'] for r in report['candidates']}=={roster[s]['signer'] for s in v['mills']}
                and report['directory'] not in {r['signer'] for r in roster.values()}, 'm6_current_sellers')
        with self.d.db() as db:
            require(not db.execute('SELECT 1 FROM mill_plans').fetchone(), 'm6_existing_plan')
        case = self.home.append('Compare one qualified pickup with buyer-paid bank fees. Read the first source only.',
                                'MILL_PLAN', policy=v, comparison=digest(report))
        self.case = case
        stop = min(self.d.lease(),self.d.discovery.source(report['scope'],'SEARCH')['until'],
                   *(c['until'] for c in report['candidates']),
                   *(c['supplier']['until'] for c in report['candidates'] if c['supplier']))
        request = self.issue('request', case, stop, policy=v, comparison=digest(report), rule=rule)
        self.write(dict(request=request, access=None, revision=0, current=None, previous=None, history=[], packet=None))
        return request

    def read(self):
        with self.d.db() as db:
            found = db.execute('SELECT body FROM mill_plans').fetchone()
        return json.loads(found[0]) if found else None

    def write(self, record, prior=None):
        case = record['request']['value']['case']
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if prior is None:
                db.execute('INSERT INTO mill_plans VALUES(?,?)',(case,raw(record)))
            else:
                require(db.execute('UPDATE mill_plans SET body=? WHERE id=? AND body=?',
                    (raw(record),case,prior)).rowcount==1, 'm6_generation_conflict')

    def require_current(self, rec):
        card, _ = self.check()
        req = verify(card,'request',rec['request'])
        require(self.session['role']=='kitchen' and req['case']==getattr(self,'case',None)
                and req['owner']==self.d.owner() and now()<req['until'], 'm6_live_request')
        available(self.d.procurement.view(),req['policy']['prior'])
        return req

    def access(self, v):
        rec = self.read()
        old = raw(rec)
        req = self.require_current(rec)
        exact = dict(case=req['case'], current=rec['current'], decision='INCUR_ONCE_FOR_INFORMATION',
                     **req['policy']['extra'])
        require((rec['current'] or (not rec['revision'] and not rec['packet'])) and not rec['access'] and raw(v)==raw(exact)
                and v['cost']<=req['policy']['budget'], 'm6_extra_consent')
        proof = self.issue('access', req['case'],req['until'],request=digest(rec['request']),decision=v)
        rec.update(access=proof,current=None)
        self.write(rec,old)
        self.home.append(f"Read {v['source']} once at a modeled cost of {v['cost']} including on refusal.",
                         'MILL_SEARCH', case=req['case'], evidence=digest(proof))
        return proof

    def post(self, v):
        shape(v,'request name facts access')
        policy = v['request']['value']['policy']
        me = v['name']
        roster = policy['roster']
        role = self.session['role']
        req = verify(roster[policy['actors'][0]],'request',v['request'])
        require(roster[me]==self.check()[0] and now()<req['until'] and
                (not self.posts or self.posts[0]['value']['request']==digest(v['request'])), 'm6_recipient')
        facts = v['facts']
        if role=='mill':
            require(me in policy['mills'] and not self.posts,'m6_mill')
            shape(facts,'expense ready')
            service, = self.d.active.values()
            document = service['document']
            body = p.verify(roster[me],document['value']['schema'],document)
            require(body['listing']==digest(service['listing']) and body['issuer']==roster[me]['signer'],
                    'm6_listing')
            facts = dict(facts,document=digest(document),listing=body['listing'])
        elif role=='bank':
            require(me in policy['banks'],'m6_bank')
            shape(facts,'fee expense ready serves')
            amount(facts['fee'])
            require(set(facts['serves'])==set(policy['mills']), 'm6_coverage')
            for valid in facts['serves'].values():
                consent(valid)
            if self.posts:
                was = self.posts[-1]['value']['facts']
                require(raw(dict(was,fee=facts['fee']))==raw(facts) and was['fee']!=facts['fee'],'m6_fee_only')
        else:
            require(role=='index' and me in policy['channels'] and not self.posts,'m6_index')
            expected = dict(bank=policy['channels'][me], signer=roster[policy['channels'][me]]['signer'],
                            comparison=None if me==policy['extra']['source'] else req['comparison'])
            require(raw(facts)==raw(expected), 'm6_index_coverage')
        if role!='index':
            amount(facts['expense'])
            consent(facts['ready'])
        extra = policy['extra']['source']
        if me in (extra,policy['channels'][extra]):
            require(v['access'], 'm6_extra_required')
            access = verify(roster[policy['actors'][0]],'access',v['access'])
            require(access['case']==req['case'] and access['request']==digest(v['request'])
                    and access['decision']['source']==extra and now()<access['until'], 'm6_access_binding')
        else:
            require(v['access'] is None,'m6_wrong_source')
        doc = self.issue(role,req['case'],req['until'],name=me,request=digest(v['request']),facts=facts,
                         access=digest(v['access']),revision=len(self.posts)+1,
                         previous=digest(self.posts[-1]) if self.posts else None)
        self.posts.append(doc)
        self.home.append('Posted planning information only.','MILL_POST',statement=doc)
        return doc

    def resolve(self, rec, docs):
        req = self.require_current(rec)
        policy = req['policy']
        roster = policy['roster']
        report = home_choices.reopen(self.d.discovery,policy['comparison'])
        at = now()
        self.d.discovery.source(report['scope'],'SEARCH')
        with self.d.db() as db:
            require(home_choices.head(db)==report['rule'], 'm6_rule_superseded')
        require(req['comparison']==digest(report) and report['owner']==req['owner'], 'm6_comparison')
        extra = policy['extra']['source']
        search = 0
        if rec['access']:
            token = verify(roster[policy['actors'][0]],'access',rec['access'])
            require(token['request']==digest(rec['request']) and token['case']==req['case']
                    and token['issued']<=at<token['until'], 'm6_access_binding')
            search = token['decision']['cost']
        expected = set(policy['mills'])
        channels = {}
        for key, bank in policy['channels'].items():
            if key!=extra or rec['access']:
                expected.update((key,bank))
                channels[bank]=key
        require(set(docs)<=expected, 'm6_unapproved_source')
        prior = rec['packet']
        old = prior['docs'] if prior else {}
        require(set(old)<=set(docs),'m6_dropped_evidence')
        stops = [req['until']]
        for name, doc in docs.items():
            kind = 'index' if name in policy['channels'] else 'mill' if name in policy['mills'] else 'bank'
            v = verify(roster[name],kind,doc)
            link = rec['access'] if name in (extra,policy['channels'][extra]) else None
            require(v['request']==digest(rec['request']) and v['name']==name and v['case']==req['case']
                    and v['access']==digest(link) and req['issued']<=v['issued']<=at<v['until']<=req['until'],
                    'm6_binding')
            if name not in old:
                require(v['revision']==1 and v['previous'] is None, 'm6_first_post')
            elif raw(doc)!=raw(old[name]):
                last = old[name]['value']
                require(kind=='bank' and v['revision']==last['revision']+1 and v['previous']==digest(old[name])
                        and v['owner']==last['owner'] and v['issued']>=last['issued']
                        and raw(v['facts'])==raw(dict(last['facts'],fee=v['facts']['fee'])), 'm6_stale_post')
            stops.append(v['until'])
        mills = {}
        for name in policy['mills']:
            c, = (x for x in report['candidates'] if x['seller']==roster[name]['signer'])
            failures = list(c['reasons'])
            if 'SUPPLIER_UNCONFIRMED' in failures:
                failures.remove('SUPPLIER_UNCONFIRMED')
            facts = docs.get(name,{}).get('value',{}).get('facts',{})
            if facts:
                require(c['document']==facts['document'] and c['listing']==facts['listing'],'m6_mill_terms')
            safety = req['rule']['min_seconds']
            if c['supplier']:
                stops.append(c['supplier']['until']-safety)
            stops.extend((c['until']-safety,
                          self.d.discovery.get(c['read'],'READ')['proof']['reply']['value']['result']['offer']['value']['until']))
            mills[name] = dict(price=c['price_minor'], excluded=failures, expense=facts.get('expense'),
                               ready=facts.get('ready') if c['supplier'] else None)
        banks = {}
        for bank in policy['banks']:
            banks[bank] = dict(visible=bank in channels)
            if bank in channels and channels[bank] in docs and bank in docs:
                index = docs[channels[bank]]['value']['facts']
                require(index['bank']==bank and index['signer']==roster[bank]['signer']
                        and index['comparison']==(None if channels[bank]==extra else digest(report)), 'm6_source_link')
                banks[bank].update(docs[bank]['value']['facts'])
        require(at<min(stops), 'm6_stale_evidence')
        model = dict(mills=mills,banks=banks,actors=policy['actors'],budget=policy['budget'],
                     value=policy['value'],search=search,obligation=policy['prior'])
        return model, min(stops)

    def stage(self, documents):
        rec = self.read()
        old = raw(rec)
        model, stop = self.resolve(rec,documents)
        last = rec['packet']
        if last:
            require(rec['current'] or last['access']!=rec['access'], 'm6_unfinished')
            require(last['docs'] != documents or last['access']!=rec['access'], 'm6_unchanged')
        rev = rec['revision'] + 1
        request = rec['request']
        packet = dict(case=self.case,owner=self.d.owner(),intent=digest(request),revision=rev,
                      prior=rec['previous'], model=model, access=rec['access'], docs=documents,
                      comparison=request['value']['comparison'], until=stop, variant=None)
        rec.update(revision=rev,current=None,packet=packet)
        self.write(rec,old)
        return dict(revision=rev, basis=digest(packet), current=None)

    def calculate(self, variant=None):
        rec = self.read()
        self.require_current(rec)
        base = rec['packet']
        require(base and (rec['current'] is None)==(variant is None), 'm6_basis_required')
        require(variant is not None or digest(base) not in self.pending,'m6_already_computed')
        packet = json.loads(raw(base))
        if variant is not None:
            shape(variant,'value')
            amount(variant['value'])
            require(variant['value']!=base['model']['value'],'m6_unchanged')
            packet['variant'] = self.issue('sensitivity',self.case,base['until'],
                input=digest(base),decision=variant,mode='NOT_CURRENT')
            packet['model'].update(variant)
        def current():
            live = self.read()
            self.require_current(live)
            require(live==rec and now()<base['until'], 'm6_revision_changed')
        require(self.resolve(rec,base['docs'])==(base['model'],base['until']),'m6_changed_source')
        proof = m6_work.run(self.d.build,current,packet)
        current()
        previous = self.home.turn(rec['previous'])['record'] if rec['previous'] else None
        reason = change(packet['model'],previous and previous['packet'])
        display = explain(proof,previous and previous['work']['result'],reason)
        accepted = proof['rows']['present']['result']['result_id']
        material = dict(**self.d.owner(),issued=now(),until=packet['until'],case=self.case,
            scope=SCOPE,revision=packet['revision'],basis=digest(packet),previous=packet['prior'],
            finding=display['finding'],presentation=digest(display),work=digest(proof),parent=accepted,
            current_candidate=variant is None)
        ref = digest(material)
        review = native_authority.root_plain(native_authority.root_review(
            'candidate:'+ref,material,dict(current_sources=True,actual_consumption=True,
            presentation_bound=True),material['issued'],transaction_id='transaction:'+ref,
            predicate=SUBJECT,subject=SUBJECT,owning_root_id='root:green:installation:'+material['installation']))
        require(review['result']['decision']=='ACCEPT' and not review['result']['permission_created'],'m6_root')
        current()
        statement = p.sign(self.check()[1],RECEIPT,dict(material=material,
                           decision=review['result']['decision_id'],root_sha256=digest(review)))
        record = dict(packet=packet,work=proof,display=display,receipt=dict(statement=statement,review=review))
        self.verify_record(record,rec['request'])
        if variant is not None:
            return record
        self.pending[digest(packet)] = record
        return dict(id=digest(packet), parent=accepted)

    def verify_record(self, record, request):
        from .home_handoff_window import kitchen
        card = request['value']['policy']['roster'][request['value']['policy']['actors'][0]]
        req = verify(card,'request',request)
        pack, work = record['packet'],record['work']
        material = kitchen(card,record['receipt'],RECEIPT,SUBJECT,
                           'current_sources actual_consumption presentation_bound',None)
        parent = work['rows']['present']['result']
        require(req['owner']==self.d.owner()==pack['owner'] and req['case']==material['case']==pack['case']
                and digest(request)==pack['intent'] and material['scope']==SCOPE
                and material['previous']==pack['prior'] and material['revision']==pack['revision']
                and material['basis']==digest(pack)==work['summary']['basis']
                and material['work']==digest(work) and parent['result_id']==material['parent']
                and parent['output'][0]['value']==digest(material['finding'])
                and material['finding']==work['summary']==record['display']['finding']
                and material['presentation']==digest(record['display'])
                and work['summary']['reason']==digest(work['result']),'m6_receipt_binding')
        return material

    def publish(self, key):
        rec = self.read()
        prior = raw(rec)
        self.require_current(rec)
        require(key in self.pending, 'm6_no_local_result')
        record = self.pending[key]
        signed = self.verify_record(record,rec['request'])
        require(signed['current_candidate'] and rec['revision']==signed['revision']
                and digest(rec['packet'])==key and rec['access']==record['packet']['access']
                and rec['previous']==signed['previous'] and rec['current'] is None, 'm6_obsolete_result')
        model, until = self.resolve(rec,record['packet']['docs'])
        require(model==rec['packet']['model'] and until==signed['until'], 'm6_changed_source')
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            before, = db.execute('SELECT id FROM turns ORDER BY n DESC LIMIT 1').fetchone()
            turn = dict(conversation=self.home.setting('conversation'),owner=self.home.setting('owner'),
                        predecessor=before,text=record['display']['text'],status='MILL_RECOMMENDATION',
                        observed_ns=time.time_ns(),case=self.case,record=record)
            key = digest(turn)
            rec['history'].append(key)
            rec.update(current=key,previous=key)
            require(now()<until and not db.execute("SELECT 1 FROM sqlite_master WHERE name='mill_home'").fetchone()
                    and home_choices.head(db)==rec['request']['value']['policy']['comparison_rule']
                    and db.execute('UPDATE mill_plans SET body=? WHERE id=? AND body=?',
                                   (raw(rec),self.case,prior)).rowcount==1, 'm6_generation_conflict')
            db.execute('INSERT INTO turns(id,body) VALUES(?,?)',(key,raw(turn)))
        return dict(id=key,receipt=digest(record['receipt']),finding=signed['finding'])

    def history(self):
        rec = self.read()
        if not rec:
            return None
        request = rec['request']
        case = request['value']['case']
        start = self.home.turn(case)
        require(start['policy']==request['value']['policy'] and start['comparison']==request['value']['comparison'],
                'm6_original_request')
        prior = None
        rows = []
        current = rec['current']
        for number, key in enumerate(rec['history'],1):
            saved = self.home.turn(key)
            entry = saved['record']
            m = self.verify_record(entry,request)
            require(saved['case']==case and m['revision']==number and m['previous']==prior
                    and m['current_candidate'] and saved['text']==entry['display']['text'], 'm6_history')
            prior = key
            rows.append(dict(id=key,receipt=digest(entry['receipt']),revision=number,
                        state='HISTORICAL' if key!=current else 'LAST_OBSERVATION' if now()<m['until'] else 'EXPIRED',
                        finding=m['finding'],text=saved['text']))
        require(rec['previous']==prior and current in (None,prior),'m6_head')
        if current:
            require(rec['packet']==self.home.turn(current)['record']['packet'],'m6_current_packet')
        return dict(case=case,current=current,rows=rows,action=False,planning_scope=bool(self.session),
                    information_events=int(rec['access'] is not None))

    def command(self, action, value):
        if action=='history':
            return self.history()
        if action=='enroll':
            return self.enroll(value)
        self.check()
        if action=='post':
            return self.post(value)
        require(self.session['role']=='kitchen','m6_scope')
        if action=='start':
            return self.start(value)
        if action=='access':
            return self.access(value)
        if action=='stage':
            return self.stage(value)
        if action=='calculate':
            return self.calculate()
        if action=='sensitivity':
            return self.calculate(value)
        if action=='publish':
            return self.publish(value)
        raise ValueError('m6_information_only')


SUBJECT = 'compare_mill_terms'
RECEIPT = PROFILE+'.finding'
