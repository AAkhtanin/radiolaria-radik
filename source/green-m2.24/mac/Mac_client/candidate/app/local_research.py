"""Signed, nonbinding training markets for the offline research seat only."""
import hashlib
import json
import secrets

from . import home_m6 as plan, home_risk as r, operation_record as ops, public_documents as p
from .public_documents import digest, raw, require, shape

MODE = 'R10_OFFLINE_RESEARCH'


def policy(d, request):
    v = request['value']
    conf = r.bindings(d)
    cfg = v['policy']
    require(conf['execution_scope'] == MODE and
            hashlib.sha256(raw(v['profile']) + b'\n').hexdigest() == conf['inquiry_profile'],
            'not_reviewed')
    model = v['model']
    roster = cfg['roster']
    actor = model['actors'][0]
    issuers = {q['issuer'] for q in v['profile']['questions']}
    require(cfg['actors'] == model['actors'] and len(set(cfg['actors'])) == 5 and
            set(roster) == issuers | {actor} and len({x['signer'] for x in roster.values()}) == 3
            and v['actor'] == roster[actor]['signer'] and v['profile']['slots'] == 1 and v['choice'] == 'MODEL_ONLY' and
            plan.game.evaluate(model)['status'] == 'EVALUATED', 'inquiry_market')
    for card in roster.values():
        p.endpoint(card)
    return r.check(roster[actor], 'scenario', request, v['case'])


def verify_return(b, original, peer):
    row = b['journal']['research']
    wire = row['body']
    w = wire['value']
    item = b['selected']
    a = r.check(peer, 'answer', original, b['case'])
    require(row['operation'] == w['operation'] == a['operation'] and
            row['sha256'] == digest(wire) == a['body_sha256'] and
            item == w['item'] and item['target'] == peer['signer'] and
            a['work'] == item['work'] and a['post'] == item['sources'][item['issuer']] and
            a['signal'] in r.risk_engine.SIGNALS and a['binding'] is False and
            w['at'] <= a['at'] < a['until'] <= w['until'] and
            a['head'] == w['head'] == b['head'], 'wrong_historical_answer')


class Inquiry(r.Research):
    """A separate explicit input contract. It cannot open an M6 purchase or restore its authority."""
    def issue(self, kind, case, until, **data):
        card = self.d.card()
        at = r.now()
        require(at < until <= self.d.lease(), 'local_window')
        return p.sign(self.d.home.folder/'domain-visitor', r.P+kind,
                      dict(case=case, at=at, scope=r.SCOPE, until=until, signer=card['signer'], **data))

    def scenario(self, v):
        self.unstarted()
        shape(v, 'choice profile model roster until')
        d = self.d
        entry = dict(role='kitchen', card=d.card(), owner=d.owner(), scope=plan.SCOPE, until=v['until'])
        require(v['roster'][v['model']['actors'][0]] == entry['card'] and not d.procurement.managed()
                and not d.deal.view(), 'wrong_buyer')
        request = self.issue('scenario', secrets.token_hex(32), v['until'], owner=entry['owner'], actor=entry['card']['signer'],
                             policy=dict(roster=v['roster'], actors=v['model']['actors']),
                             profile=v['profile'], model=v['model'], choice=v['choice'])
        policy(d, request)
        d.planning.enroll(entry)
        self.d.home.append('Compare current advisory inquiries. No transaction.',
                           'RESEARCH_SCENARIO', case=request['value']['case'], request=request)
        self.assignment = digest(request)
        return request

    def post(self, v):
        self.unstarted()
        shape(v, 'request name rule decision')
        req = policy(self.d, v['request'])
        name, rule = v['name'], v['rule']
        q, = [q for q in req['profile']['questions'] if q['issuer'] == name]
        require(self.assignment is None and req['policy']['roster'][name] == self.d.card()
                and v['decision'] == 'INFORMATION_ONLY' and q['name'] == rule['type'], 'respondent')
        if q['name'] == 'processor':
            shape(rule, 'type minimum')
            plan.game.number(rule['minimum'])
            facts = req['model']['banks'][name]
        else:
            shape(rule, 'type clear')
            require(type(rule['clear']) is bool and rule['type'] == 'lane', 'lane')
            facts = dict(req['model']['mills'][name], listing=digest([name, v['request']]))
        post = self.issue('terms', req['case'], req['until'], request=digest(v['request']),
                          name=name, facts=facts)
        self.peer = self.issue('rule', req['case'], req['until'], post=digest(post),
                               document=post, request=v['request'], name=name, rule=rule)
        self.d.home.append('Local advisory reply only.', 'LOCAL_RESEARCH', rule=self.peer)
        return post

    def sign(self, purpose, case, until, **data):
        if purpose == 'answer':
            return self.issue(purpose, case, until, **data)
        return super().sign(purpose, case, until, **data)

    def peer_context(self):
        require(self.peer, 'peer_offline')
        rule = r.check(self.d.card(), 'rule', self.peer, self.peer['value']['case'])
        r.applicable(rule['at'], rule['until'], r.now())
        req = policy(self.d, rule['request'])
        facts = r.check(self.d.card(), 'terms', rule['document'], req['case'])
        require(rule['post'] == digest(rule['document']) and facts['request'] == digest(rule['request']),
                'mismatched_post')
        return rule, facts['facts'], req['policy']['roster'][req['policy']['actors'][0]]

    def verify_lane(self, subject, name, facts):
        require(subject['mill'] == name and subject['listing'] == facts['listing']
                and subject['price'] == facts['price'], 'other_lane')

    def assemble(self, request, docs):
        req = policy(self.d, request)
        profile, model = req['profile'], req['model']
        require(set(docs) == {q['issuer'] for q in profile['questions']}, 'two_bids')
        for name, doc in docs.items():
            v = r.check(req['policy']['roster'][name], 'terms', doc, req['case'])
            expected = (model['banks'][name] if name in model['banks'] else
                        dict(model['mills'][name], listing=digest([name, request])))
            require(v['name'] == name and v['request'] == digest(request) and v['facts'] == expected
                    and req['at'] <= v['at'] < v['until'] == req['until'], 'other_post')
        packet = dict(model=model, docs=docs, case=req['case'], revision=1, until=req['until'])
        return dict(request=request, packet=packet, current=digest([request, packet]))

    def start(self, v):
        self.unstarted()
        shape(v, 'request docs choice')
        rec = self.assemble(v['request'], v['docs'])
        req = v['request']['value']
        require(v['choice'] == 'COMPARE_AND_SCHEDULE' and self.assignment == digest(v['request'])
                and req['owner'] == self.d.owner(), 'different_decision')
        profile = req['profile']
        grant = self.sign('grant', req['case'], req['until'], intent=self.assignment, plan=rec['current'],
                          choice=v['choice'], menu=r.portfolio(rec, profile), profile=profile)
        state = dict(case=req['case'], basis=rec, grant=grant, head=None, history=[], events=[], state='OPEN',
                     left=profile['slots'], paid=0, queue=[], journal={}, sends=[], queries=[], late=[])
        with self.d.db() as db:
            db.execute('INSERT INTO research_need VALUES(1,?)', (raw(state),))
        self.active = digest(grant)
        return grant

    def basis(self):
        with self.d.db() as db:
            return r.load(db)['basis']

    def matched(self, b, at):
        rec = b['basis']
        req = rec['request']['value']
        g = r.check(self.d.card(), 'grant', b['grant'], b['case'])
        require(req['case'] == b['case'] and req['owner'] == self.d.owner()
                and g['intent'] == digest(rec['request']) and g['plan'] == rec['current']
                and g['profile'] == req['profile'] and g['choice'] == 'COMPARE_AND_SCHEDULE'
                and req['at'] <= g['at'] <= at < g['until'] == req['until']
                and rec == self.assemble(rec['request'], rec['packet']['docs'])
                and g['menu'] == r.portfolio(rec, g['profile']), 'changed_terms')
        return g

    def demand(self, b):
        require(self.active == digest(b['grant']) and not self.d.procurement.managed()
                and not self.d.deal.view() and self.assignment == b['grant']['value']['intent'],
                'no_research_authority')
        self.d.planning.check()
        return b['basis'], self.matched(b, r.now())

    def history(self):
        out = super().history()
        if not out:
            return out
        with self.d.db() as db:
            b = r.load(db)
        out['cap_remaining'] = b['grant']['value']['profile']['research_cap'] - b['paid']
        out['pending_cost_included'] = b['paid'] if b['state'] == 'UNKNOWN' else 0
        if b.get('clock'):
            out.update(expired=True, scope=False, contract_floor=b['clock'])
        if b['state'] == 'ARCHIVED':
            self.validate_status(b, b['queries'][0]['response'])
            out['historical_answer'] = digest(b['journal']['research']['receipt'])
        return out

    def validate_status(self, b, report):
        last, = b['queries']
        row = b['journal']['research']
        peer = b['basis']['request']['value']['policy']['roster'][b['selected']['issuer']]
        q = p.verify(self.d.card(), r.P+'read', last['query'])
        require(q['choice'] == 'STATUS_ONLY' and q['operation'] == row['operation']
                and q['at'] == b['clock'] >= b['grant']['value']['until']
                and q['receiver'] == peer['signer'] and q['case'] == b['case']
                and q['body'] == row['sha256'], 'other_archive_read')
        value = p.verify(peer, r.P+'archive', report)
        ops.answer(dict(last, state='WAITING'), value, 'research', row)
        require(value['case'] == b['case'] and value['scope'] == 'STATUS_ONLY'
                and value['until'] == last['query']['value']['until']
                and value['at'] >= b['clock'], 'other_status')
        verify_return(b, value['original'], peer)
        if row['state'] == 'ANSWERED':
            require(row['receipt'] == value['original'], 'archive_conflict')
        return value

    def archive(self, op, v):
        """A fresh read capability, separate from either expired dispatch or answer applicability."""
        require(self.active is None and self.d.planning.session is None, 'cold_only')
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            b = r.load(db)
            require(b and b['state'] == 'UNKNOWN' and b['sends'] == ['research'] and not b['queue'], 'not_open')
            self.matched(b, b['grant']['value']['at'])
            row = b['journal']['research']
            if op == 'read_original':
                shape(v, 'choice operation body at until')
                require(not b['queries'] and v['choice'] == 'STATUS_ONLY' and
                        v['operation'] == row['operation'] and v['body'] == row['sha256'] and
                        type(v['at']) is type(v['until']) is int and
                        max(r.now(), b['grant']['value']['until']) <= v['at'] < v['until'] <= self.d.lease(),
                        'fresh_read_only')
                b['clock'] = v['at']
                data = dict(v, case=b['case'], receiver=b['selected']['target'], nonce=secrets.token_hex(16))
                query = p.sign(self.d.home.folder/'domain-visitor', r.P+'read', data)
                b['queries'].append(dict(state='WAITING', query=query))
                result = query
            else:
                shape(v, 'at report')
                require(len(b['queries']) == 1 and b['queries'][0]['state'] == 'WAITING', 'no_status_read')
                value = self.validate_status(b, v['report'])
                require(type(v['at']) is int and max(r.now(), value['at']) <= v['at'] < value['until'],
                        'read_expired')
                row.update(state='ANSWERED', receipt=value['original'])
                b['queries'][0].update(state='ANSWERED', response=v['report'], received=v['at'])
                b['state'] = 'ARCHIVED'
                result = dict(original=digest(value['original']), applicable=False)
            db.execute('UPDATE research_need SET state=? WHERE id=1', (raw(b),))
        return result

    def lookup_original(self, v):
        shape(v, 'choice query at')
        require(self.peer is None and v['choice'] == 'RELEASE_STATUS_ONLY', 'local_read_only')
        q = v['query']['value']
        with self.d.db() as db:
            row = db.execute('SELECT body,answer FROM research_answers WHERE op=?', (q['operation'],)).fetchone()
        require(row, 'no_original')
        wire, answer = map(json.loads, row)
        item = wire['value']['item']
        records = []
        with self.d.db() as db:
            for body, in db.execute('SELECT body FROM turns'):
                turn = json.loads(body)
                if turn['status'] == 'LOCAL_RESEARCH':
                    records.append(turn['rule'])
        proof, = records
        rule = r.check(self.d.card(), 'rule', proof, q['case'])
        req = policy(self.d, rule['request'])
        buyer = req['policy']['roster'][req['policy']['actors'][0]]
        r.check(buyer, 'request', wire, req['case'])
        r.check(self.d.card(), 'answer', answer, req['case'])
        p.verify(buyer, r.P+'read', v['query'])
        require(q['receiver'] == item['target'] == self.d.card()['signer'] and q['choice'] == 'STATUS_ONLY'
                and q['body'] == digest(wire) and item['sources'][rule['name']] == rule['post']
                and type(v['at']) is int and wire['value']['until'] <= q['at'] <= v['at'] < q['until']
                and r.now() <= v['at'] < self.d.lease() and q['until'] <= self.d.lease(), 'read_binding')
        return p.sign(self.d.home.folder/'domain-visitor', r.P+'archive',
                      dict(query=digest(v['query']), case=q['case'], body_sha256=q['body'], kind='research',
                           operation=q['operation'], at=v['at'], until=q['until'], scope='STATUS_ONLY', original=answer))

    def command(self, op, value):
        r.bindings(self.d)
        if op == 'scenario':
            return self.scenario(value)
        if op == 'post':
            return self.post(value)
        if op == 'view':
            return self.history()
        if op in ('read_original', 'record_original'):
            return self.archive(op, value)
        if op == 'lookup_original':
            return self.lookup_original(value)
        require(op in ('start', 'forecast', 'control', 'sensitivity', 'claim', 'prepare',
                       'send', 'accept_answer', 'respond'), 'advisory_only')
        return super().command(op, value)
