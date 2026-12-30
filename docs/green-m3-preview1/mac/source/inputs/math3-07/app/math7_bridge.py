"""M7 only. Connect an advisory Work bid to Green's one-release journal and status path."""
import json
from copy import copy
from types import SimpleNamespace
from . import home_m6 as plan, home_risk as hr, operation_record as ops, public_documents as p
from .public_documents import require, digest, raw

FACT = 'green.lab.7.fact'


def install(node):
    # Research installs its own tables. Run once per role before joining any transaction.
    node.research7 = hr.Research(SimpleNamespace(db=node.h.db))
    with node.h.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS m7_rules(need TEXT PRIMARY KEY, post BLOB, rule BLOB)')


def _scope(node, case, side, post=None, db=None):
    """A short-lived planning view. Only the X transaction can publish a peer rule."""
    grant = node.valid(case)
    other = 'printer' if side == 'buyer' else 'buyer'
    card = node.h.domains.card()
    require(grant['case'] == case and node.me == card['signer'] == grant[side]
            and node.peer['signer'] == grant[other], 'research_roles')
    hr.applicable(grant['issued'], grant['until'], hr.now())

    def append(text, status, *, rule):
        require(side == 'printer' and status == 'LOCAL_RESEARCH' and post is not None, 'rule_history')
        db.execute('INSERT INTO m7_rules VALUES(?,?,?)', (case, raw(post), raw(rule)))

    scope = SimpleNamespace(session=dict(until=grant['until']), posts=[post],
                            check=lambda: (card, node.keys))
    research = copy(node.research7)
    research.d = SimpleNamespace(db=node.h.db, planning=scope, home=SimpleNamespace(append=append))
    return research, grant, card


def _projection(card, post, intent, fee):
    # Only applicability travels between quote revisions. Both sides supply their own live fee.
    fact = p.verify(card, FACT, post)
    r = intent['value']
    require(fact['case'] == r['case'] and r['until'] <= fact['until'], 'research_source')
    return dict(value=dict(name='X', facts=dict(fact['facts'], fee=fee), source=digest(post),
                           request=digest(intent), until=r['until']))


def _portfolio(node, packet, head, post):
    c, until, model = packet['case'], packet['until'], packet['model']
    research, g, buyer = _scope(node, c, 'buyer')
    require(hr.now() < until <= g['until'] and type(head) is str and head, 'research_plan')
    roster = {'Buyer': buyer, 'X': node.peer, 'Oak': {'signer': 'local-offer-Oak'}}
    request = p.sign(node.keys, plan.PROFILE+'.request', dict(case=c, terms=plan.TERMS,
        scope=plan.SCOPE, issued=g['issued'], until=until, actor=node.me,
        policy=dict(actors=model['actors'], banks=['X', 'Y'], roster=roster)))
    x = _projection(node.peer, post, request, model['banks']['X']['fee'])
    require(x['value']['facts'] == model['banks']['X'], 'research_post')
    oak = dict(value=dict(facts=dict(listing=digest(model['mills']['Oak']))))
    view = dict(case=c, model=model, docs=dict(X=x, Oak=oak), until=until,
                revision=packet['revision'])
    menu = hr.portfolio(dict(packet=view, request=request, current=head), packet['profile'])
    return research, request, menu


def bind(node, packet, head, post):
    """Before risk_work.run, bind the exact bids consumed by the native parent."""
    packet['menu'] = _portfolio(node, packet, head, post)[2]


def issue(node, packet, summary, head, ticket, root_digest, post):
    """Caller persists this transition atomically with the M5 attempt before transport."""
    service, request, menu = _portfolio(node, packet, head, post)
    c, until = packet['case'], packet['until']
    item = menu['processor']
    require(ticket and root_digest and packet['menu'] == menu and summary['basis'] == digest(packet)
            and summary['request'] == item['work'] and summary['question'] == 'processor'
            and summary['fee'] == item['question']['cost'] == 2 and summary['paid'] == 0
            and summary['signal'] == 'UNOBSERVED' and summary['policy'], 'research_parent')
    # Only the selected item is disclosed. No private profile or competing forecast.
    grant = service.sign('grant', c, until, intent=digest(request), menu={'processor': item})
    permit = service.sign('permit', c, until, action='ASK_ONCE', head=head, item=item,
                          grant=digest(grant), ticket=ticket, authority=root_digest, parent=digest(summary))
    operation = digest([c, item['work'], digest(permit)])
    wire = service.sign('request', c, until, operation=operation, item=item, head=head,
                        grant=grant, permit=permit, ticket=ticket, intent=request)
    book = dict(case=c, ticket=ticket, head=head, journal={}, queue=[], sends=[], queries=[])
    row = ops.stage(book, 'research', wire, cost=2)
    ops.release(book, 'research', hr.now())
    book.update(state=row['state'], paid=row['cost'])
    return book


def respond(node, db, wire, post, minimum, allow, fee=5):
    """Inside X's transaction. Rule, answer and X ledger commit together."""
    require(allow is True, 'research_denied')
    c = wire['value']['case']
    w = hr.check(node.peer, 'request', wire, c)
    intent = w['intent']
    v = plan.verify(node.peer, 'request', intent)
    card = node.h.domains.card()
    roster = v['policy']['roster']
    receipt = _projection(card, post, intent, fee)
    service, g, _ = _scope(node, c, 'printer', receipt, db)
    require(v['case'] == c and v['until'] == w['until'] <= g['until']
            and v['issued'] == g['issued'] and v['policy']['actors'][0] == 'Buyer'
            and roster['X'] == card and roster['Buyer'] == node.peer
            and w['permit']['value']['ticket'] == w['ticket'] and w['permit']['value']['authority']
            and w['item']['head'] == w['head'] and w['item']['question']['cost'] == 2
            and w['item']['sources']['X'] == digest(receipt), 'research_terms')
    service.peer_policy(dict(request=intent, name='X', permit='INFORMATION_ONLY',
                             rule=dict(type='processor', minimum=minimum)))
    answer = service.respond(db, wire)
    hr.applicable(w['at'], w['until'], hr.now())
    return answer


def _pending(node, book, allow):
    require(allow is True, 'research_denied')
    c = book['case']
    service, g, card = _scope(node, c, 'buyer')
    row = book['journal']['research']
    wire = row['body']
    w = hr.check(card, 'request', wire, c)
    require(book['state'] == row['state'] == 'UNKNOWN' and not book['queue']
            and book['sends'] == ['research'] and book['paid'] == row['cost'] == 2
            and book['ticket'] == w['ticket'] == w['permit']['value']['ticket']
            and book['head'] == w['head'] and w['operation'] == row['operation']
            and digest(wire) == row['sha256'] and w['item']['target'] == node.peer['signer']
            and w['until'] <= g['until'], 'research_pending')
    hr.applicable(w['at'], w['until'], hr.now())
    return service, row, w


def query(node, book, allow):
    """Persist book before issuing the only status read. A timeout consumes this read."""
    service, row, w = _pending(node, book, allow)
    require(not book['queries'], 'status_exhausted')
    q = service.sign('query', book['case'], w['until'], mode='STATUS_ONLY',
                     receiver=node.peer['signer'], operation=row['operation'], wire=row['sha256'])
    book['queries'].append(dict(query=q, state='WAITING'))
    return q


def lookup(node, db, query, allow):
    """No rule is minted on restart. Missing or inaccessible results do not free a slot."""
    require(allow is True, 'research_denied')
    c = query['value']['case']
    q = hr.check(node.peer, 'query', query, c)
    hr.applicable(q['at'], q['until'], hr.now())
    require(q['receiver'] == node.me and q['mode'] == 'STATUS_ONLY', 'wrong_read')
    record = db.execute('SELECT post,rule FROM m7_rules WHERE need=?', (c,)).fetchone()
    require(record is not None, 'wrong_read')
    post, rule = map(json.loads, record)
    service, g, card = _scope(node, c, 'printer', post)
    r = hr.check(card, 'rule', rule, c)
    require(r['request']['value']['policy']['roster']['Buyer'] == node.peer
            and q['until'] <= r['until'] <= g['until'], 'research_context')
    service.peer = rule
    return service.lookup(db, query)


def accept(node, book, reply, head, allow):
    """Check against a specified head. Caller controls permission to use a historical result."""
    _, row, w = _pending(node, book, allow)
    if book['queries']:
        require(len(book['queries']) == 1, 'status_exhausted')
        status = hr.check(node.peer, 'status', reply, book['case'])
        last = book['queries'][0]
        q = hr.check(node.h.domains.card(), 'query', last['query'], book['case'])
        require(q['receiver'] == node.peer['signer'] and q['mode'] == 'STATUS_ONLY'
                and q['operation'] == row['operation'] and q['wire'] == row['sha256']
                and q['until'] == w['until'] == status['until'], 'research_query')
        ops.answer(last, status, 'research', row)
        answer = status['original']
    else:
        answer = reply
    hr.current_answer(head, row['body'], answer, node.peer, hr.now())
    if book['queries']:
        last.update(state='ANSWERED', response=reply)
    row.update(state='ANSWERED', receipt=answer)
    book['state'] = 'RESOLVED'
    return answer
