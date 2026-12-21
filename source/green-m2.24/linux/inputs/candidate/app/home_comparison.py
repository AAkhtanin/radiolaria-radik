"""One explicit local conversation linked to a separately admitted research Home."""
import hashlib
from config import pilot_genesis
from . import public_documents as p, home_risk as risk
from .public_documents import digest, require, shape

CHANNEL = 'green.advice.window.1'
COMPARE = 'COMPARE_MEAN'
KEEP = 'KEEP_IMMEDIATE'
ASK = 'ASK_ONCE'


def binding(home, mode, market, profile):
    d = home.domains
    pins, review = pilot_genesis.build_facts(d.build)
    def pin(o):
        return hashlib.sha256(p.raw(o) + b'\n').hexdigest()
    expected = dict(contract=CHANNEL, market=pin(market), profile=pin(profile))
    require(d.profile == mode and review.get('comparison') == expected and
            review['execution_scope'] == ('R10_OFFLINE_RESEARCH' if mode == 'research'
                                          else 'R10_PRIVATE_LOOPBACK_ORDINARY') and
            profile['objective'] == 'E' and profile['slots'] == 1, 'comparison_not_installed')
    return expected


def issue(home, purpose, material):
    return p.sign(home.folder/'domain-visitor', CHANNEL+'.'+purpose, material)


def identity(home):
    return dict(card=home.domains.card(), owner=home.setting('owner'),
                conversation=home.setting('conversation'))


def anchor(link, current):
    return digest([CHANNEL, link, current])


def results(home, book, origin):
    # Read only accepted Home records. The packet and native child are checked
    # again by Research.history, including the parent field and receipt chain.
    view = home.command(dict(action='domain_risk_view', value=None), None)
    first, last = view['history'][0], view['history'][-1]
    original = home.turn(first['id'])['record']['work']
    result = original['result']
    summary = first['summary']
    require(result['objective'] == 'E' and digest(result) == summary['reason'] and
            book['head'] == last['id'] and book['case'] == view['case'], 'comparison_return')
    options = {}
    for group, ids in result['assessments']['E']['best'].items():
        options[group] = [dict(name=k, loss=result['rows'][k]['E'], fee=result['rows'][k]['fee'],
                               acts=result['rows'][k]['acts']) for k in ids]
    q = summary['question']
    grant = book['grant']
    item = grant['value']['menu'].get(q) if summary['request'] else None
    require(not item or summary['request'] == item['work'], 'comparison_question')
    return dict(origin=origin, case=view['case'], basis=book['basis']['current'], head=view['head'],
                grant=digest(grant), until=grant['value']['until'], status=book['state'],
                request=item, options=options, selected=summary['policy'], forecast=first,
                latest=last, remaining=view['left'], cost=view['modeled_cost'],
                cap_remaining=view['cap_remaining'], financial=view['financial'],
                sends=len(view['sends']), operation=book['journal'].get('research', {}).get('operation'))


class ResearchLink:
    """Receiver on a private duplex pipe. No generic command forwarding."""
    def __init__(self, home, peer, market, profile, posts, answer):
        self.home, self.market, self.profile = home, market, profile
        self.posts, self.answer = posts, answer
        self.link = dict(policy=binding(home,'research',market,profile), sender=peer, receiver=identity(home))
        self.origin = self.offered = None

    def call(self, op, v):
        return self.home.command(dict(action='domain_risk_'+op, value=v), None)

    def book(self):
        with self.home.db() as db:
            return risk.load(db)

    def accept(self, doc):
        v = p.verify(self.link['sender']['card'], CHANNEL+'.choice', doc)
        shape(v, 'link scope choice reference')
        require(v['link'] == self.link and v['scope'] == CHANNEL, 'comparison_scope')
        op = v['choice']
        if op == COMPARE:
            require(not self.book() and self.origin is None and
                    v['reference'] == anchor(self.link, None), 'comparison_started')
            self.origin = digest(doc)
            roster, publish = self.posts()
            request = self.call('scenario', dict(choice='MODEL_ONLY', model=self.market,
                                profile=self.profile, roster=roster, until=risk.now()+900))
            grant = self.call('start', dict(choice='COMPARE_AND_SCHEDULE', request=request, docs=publish(request)))
            self.call('forecast', digest(grant))
        else:
            require(op in (KEEP, ASK) and self.offered is not None, 'no_current_alternative')
            b = self.book()
            offered = results(self.home, b, self.origin)
            require(self.offered == offered and v['reference'] == anchor(self.link, offered),
                    'obsolete_comparison')
            require(b['state'] == 'OFFERED' and offered['request'] and
                    risk.now() < offered['until'], 'comparison_closed')
            self.home.domains.research.demand(b)
            self.offered = None
            if op == KEEP:
                self.home.domains.research.active = None
            else:
                item = self.call('claim', offered['request'])
                operation = self.call('prepare', dict(action=ASK, head=b['head'],
                                      grant=offered['grant'], item=item))
                wire = self.call('send', operation)
                response = self.answer(item['issuer'], wire)
                self.call('accept_answer', response)
        result = results(self.home, self.book(), self.origin)
        if op == COMPARE and result['status'] == 'OFFERED':
            self.offered = result
        return issue(self.home, 'return', dict(link=self.link, decision=digest(doc), result=result))


class Comparison:
    """Ordinary Home persists the exact choice before IPC. Reopening is passive."""
    def __init__(self, home, other, market, profile, exchange):
        self.home, self.profile, self.market, self.exchange = home, profile, market, exchange
        self.link = dict(policy=binding(home,'ordinary',market,profile), sender=identity(home), receiver=other)
        require(self.link['sender']['owner'] != other['owner'], 'separate_installations')
        self.current = None

    def journal(self):
        with self.home.db() as db:
            keys = [k for k, in db.execute('SELECT id FROM turns ORDER BY n')]
        return [(k,self.home.turn(k)) for k in keys]

    def view(self):
        origin = previous = result = op = pending = None
        for key, turn in self.journal():
            require(turn['predecessor'] == previous and turn['owner'] == self.link['sender']['owner']
                    and turn['conversation'] == self.link['sender']['conversation'], 'comparison_lineage')
            previous = key
            if turn['status'] == 'HOME_DRAFT':
                require(not origin and not turn['files'], 'local_draft_only')
                continue
            if turn['status'] == 'LOCAL_CHOICE':
                doc = turn['choice']
                v = p.verify(self.link['sender']['card'], CHANNEL+'.choice', doc)
                op = v['choice']
                require(not pending and v['link'] == self.link and v['scope'] == CHANNEL and
                        v['reference'] == anchor(self.link, result) and
                        (op == COMPARE if origin is None else op in (KEEP, ASK) and result['status']=='OFFERED'),
                        'comparison_origin')
                pending = digest(doc)
                origin = origin or pending
            else:
                require(pending and turn['status'] == 'LOCAL_RETURN', 'comparison_history')
                ret = p.verify(self.link['receiver']['card'], CHANNEL+'.return', turn['receipt'])
                require(ret['link'] == self.link and ret['decision'] == pending and
                        ret['result']['origin'] == origin, 'comparison_receipt')
                if result:
                    require(all(result[k] == ret['result'][k] for k in
                                ('case','origin','basis','grant','forecast','options','selected','until')),
                            'other_comparison')
                result, pending = ret['result'], None
        ref = anchor(self.link, result)
        closed = bool(result and (self.current != ref or risk.now() >= result['until']))
        enabled = bool(result and not closed and op == COMPARE and result['request']
                       and result['status'] == 'OFFERED' and not pending)
        return dict(reference=ref, action=op, result=result, history=closed, pending=bool(pending),
                    preference=self.profile['objective'], adverse=self.profile['adverse'],
                    questions=self.profile['questions'], slots=self.profile['slots'], budget=self.market['budget'],
                    available=enabled, latest=previous)

    def command(self, data):
        shape(data, 'scope choice reference')
        require(data['scope'] == CHANNEL, 'comparison_scope')
        view = self.view()
        op = data['choice']
        require(data['reference'] == view['reference'] and not view['pending'], 'obsolete_comparison')
        if isinstance(op, dict):
            shape(op, 'draft submission_id')
            require(not view['result'], 'local_draft_only')
            self.home.submit(dict(text=op['draft'], files=[], submission_id=op['submission_id']), kind='HOME_DRAFT')
            return
        require((op == COMPARE and view['result'] is None) or
                (op in (ASK,KEEP) and view['available']), 'comparison_closed')
        doc = issue(self.home, 'choice', dict(data, link=self.link))
        self.home.append({COMPARE:'Compare one bag by expected loss', ASK:'Ask the selected source once',
                          KEEP:'Keep the immediate plan without asking'}[op], 'LOCAL_CHOICE', choice=doc)
        self.current = None
        receipt = self.exchange(doc)
        ret = p.verify(self.link['receiver']['card'], CHANNEL+'.return', receipt)
        result = ret['result']
        require(ret['link'] == self.link and ret['decision'] == digest(doc) and
                result['origin'] == (digest(doc) if op == COMPARE else view['result']['origin']),
                'other_return')
        self.home.append(result['latest']['text'], 'LOCAL_RETURN', receipt=receipt)
        self.current = anchor(self.link, result)
        self.view()
