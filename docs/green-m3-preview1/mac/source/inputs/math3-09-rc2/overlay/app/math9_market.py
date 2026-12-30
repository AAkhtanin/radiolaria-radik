"""Teaching-only market profile. The display cannot submit expressions or event payloads."""
from copy import deepcopy
from . import math7_path as old, math8_market as selector, math6_market as market
from .math7_store import (ASK, FACT, ROOT, COVER, tick, doc, digest, m5, bridge, raw, require)

# A partial teaching menu. A verified compatibility receipt is the only input
# that can resolve its missing value. The seller's current answer is not here.
BASE = {'actors': ['Buyer', 'Rye', 'Oak', 'Y', 'X'],
 'banks': {'X': {'expense': 2,
                 'fee': 5,
                 'ready': True,
                 'serves': {'Oak': True, 'Rye': None},
                 'visible': True},
           'Y': {'expense': 15,
                 'fee': 75,
                 'ready': True,
                 'serves': {'Oak': True, 'Rye': True},
                 'visible': True}},
 'budget': 550,
 'mills': {'Oak': {'excluded': [], 'expense': 350, 'price': 425, 'ready': True},
           'Rye': {'excluded': [], 'expense': 315, 'price': 365, 'ready': True}},
 'obligation': 0,
 'search': 3,
 'value': 550}
POLICY = {'adverse': [1, 20],
 'alpha': [9, 10],
 'candidate': {'bank': 'X', 'mill': 'Oak'},
 'clock': 'UTC observed seconds, exclusive expiry at earliest signed source or grant end',
 'credibility': None,
 'decline': 'value plus sunk costs',
 'favorable': [19, 20],
 'history': None,
 'horizon': 'single pickup decision, at most one advance signal, one fallback on late '
            'refusal',
 'hypotheses': 'Synthetic refusal probability and conditional likelihoods. No empirical '
               'calibration. Other compatible options remain available.',
 'late_penalty': 25,
 'masks': ['authority', 'applicability', 'budget', 'conflict', 'independence', 'scope'],
 'missing_prior': 'UNRANKED',
 'novelty': None,
 'objective': 'J',
 'observations': None,
 'processing': 'buyer pays one applicable fee only',
 'questions': [{'alert_given_adverse': [2, 3],
                'alert_given_favorable': [1, 3],
                'cost': 1,
                'issuer': 'Oak',
                'name': 'lane',
                'observation': 'current lane flag',
                'prompt': 'Is the current low-fee processing lane clear at this mill?'},
               {'alert_given_adverse': [1, 1],
                'alert_given_favorable': [0, 1],
                'cost': 2,
                'issuer': 'X',
                'name': 'processor',
                'observation': 'nonbinding assessment of current margin',
                'prompt': 'Would you currently consider processing this exact one-bag '
                          'combination at the posted fee?'}],
 'research_cap': 8,
 'response': 'CLEAR or ALERT',
 'revision': 1,
 'rounding': 'none, ratios with positive denominators',
 'schema': 'local.pickup.inquiry.1',
 'seller_role': 'qualified local mill',
 'slots': 1,
 'tail_weight': [1, 4],
 'tie': 'report all and stop allocation',
 'timing': 'advance response before decision, no timing penalty unless a late refusal '
           'forces fallback',
 'unit': 'GAME_EUR cents equivalent, no posting'}

GOALS = ('g4', 'price_one', 'price_all', 'risk')
FEES = (5, 51, 52, 75)
CAPTIONS = ('Offer', 'Reworded offer')


def menu(fee):
    require(type(fee) is int and fee in FEES, 'teaching_fee')
    value = deepcopy(BASE)
    value['banks']['X']['fee'] = fee
    return value


def terms(goal, fee, at, until, caption='Offer'):
    require(goal in GOALS and (goal != 'risk' or fee == 5), 'teaching_goal')
    require(caption in CAPTIONS, 'teaching_caption')
    require(type(at) is type(until) is int and 0 < at < until, 'teaching_expiry')
    return dict(market=menu(fee), profile=deepcopy(POLICY), caption=caption, goal=goal,
                limit=2, at=at, expires=until, access=True, read=True, service='X.1')


def admit(t, grant, now):
    # A closed schema AND exact semantic comparison, including int versus bool.
    require(grant['issued'] <= t['at'] <= now < grant['until']
            and grant['cap'] == 2 and grant['version'] == 'X.1'
            and grant['reuse'] is True and grant['retain'] is True
            and raw(grant['bank']) == raw(BASE['banks']['X']), 'teaching_scope')
    approved = terms(t['goal'], t['market']['banks']['X']['fee'], t['at'], grant['until'], t['caption'])
    require(raw(approved) == raw(t), 'teaching_projection')
    return approved


def usable_grant(permit, scope, amount, now):
    require(amount == 2 and raw(permit) == raw(scope)
            and permit['approved'] is True and permit['fee'] == amount
            and type(permit['at']) is type(permit['until']) is int
            and permit['at'] <= now < permit['until'], 'teaching_root')


class LocalBuyer(old.Buyer):
    """Use a single source, m8 selection and the existing risk and Work path."""
    active = True
    observer = None

    def interrupted(self):
        return False

    def source(self, local):
        admit(local, self.check(self.c), bridge.hr.now())
        super().source(local)

    def select(self, goal, bit=None):
        start = tick()
        local = admit(self.local, self.check(self.c), bridge.hr.now())
        require(goal == ('price_all' if local['goal'] == 'risk' else local['goal']),
                'teaching_objective')
        d = selector.choose(local['market'], goal, bit)
        require(d['profile'] == selector.PROFILE and not d['permits_action']
                and d['fields'] == ([COVER] if d['need'] else []), 'teaching_question')
        self.event['map_ns'] += tick() - start
        return d

    def fact(self, allow_wire):
        grant = self.check(self.c)
        admit(self.local, grant, bridge.hr.now())
        bit = super().fact(allow_wire)
        with self.h.db() as db:
            record, = db.execute('SELECT raw FROM attempts WHERE case_id=? AND field=?',
                                 (self.c, COVER)).fetchone()
        q = doc.verify(self.card, ASK, old.json.loads(record))
        f = doc.verify(self.peer, FACT, self.s['post'])
        # The historic signed quote stays intact. Only its scoped boolean can
        # feed a new market. Never import a stale fee or a signal with it.
        expected = menu(q['fee'])['banks']['X']
        expected['serves']['Rye'] = bit
        require(raw(f['facts']) == raw(expected) and f['until'] == grant['until']
                and f['version'] == self.local['service'], 'teaching_fact')
        return bit

    def step(self, x):
        try:
            outcome = super().step(x)
        except ValueError as error:
            # Positive compatibility can leave two candidates on the focus bank.
            # The original risk objective then has no unique fallback contract.
            if (str(error) != 'profile' or x['op'] != 'plan'
                    or self.local['goal'] != 'risk' or self.event.get('value') is not True):
                raise
            model = market.replace(self.local['market'], True)
            if market.allowed(model, self.local['profile'], self.s['basis'])['status'] != 'OUTSIDE_PROFILE':
                raise
            outcome = 'OUTSIDE_PROFILE'
        self.event.update(goal=self.local['goal'], fee=self.local['market']['banks']['X']['fee'],
                          epoch=self.epoch, caption=self.local['caption'])
        return outcome

    def _approval(self, ticket, at, approved):
        s = self.s
        g = self.check(self.c)
        admit(self.local, g, bridge.hr.now())
        bid = s['proposal']
        require(not self.valid_proposal() and bid['origin'] == digest(s['paper'])
                and bid['post'] == digest(s['post']) and bid['action']['fee'] == 2
                and bid['action']['question'] == 'processor', 'teaching_bid')
        return dict(case=self.c, signer=self.me, grant=s['grant'], head=s['head'],
                    proposal=digest(bid), work=bid['action']['request'], epoch=self.epoch,
                    field='processor', fee=2, approved=approved, ticket=ticket,
                    at=at, until=g['until'])

    def root(self, approve):
        s = self.s
        require(type(approve) is bool and not s['book'], 'teaching_approval')
        v = self._approval(m5.uid(), bridge.hr.now(), approve)
        s['permit'] = doc.sign(self.keys, ROOT, v)
        self.event.update(permit=digest(s['permit']), approved=approve,
                          proposal=v['proposal'], ticket=v['ticket'])
        return 'ALLOWED' if approve else 'DECLINED'

    def finish(self):
        # On resume, consume() ran in a different process. Carry its original
        # receipt reference into the signed parent job, without another use.
        row=self.s['book']['journal']['research']
        outcome=super().finish()
        self.event.update(receipt=digest(row['receipt']),operation=row['operation'],
                          ticket=self.s['book']['ticket'])
        return outcome

    def release(self):
        # Allocate the attempt at approval. Persist the one release and its
        # reserve before handing any bytes to the in-process teaching issuer.
        s, e = self.s, self.event
        require(not s['book'] and s.get('permit'), 'teaching_not_approved')
        permit = doc.verify(self.card, ROOT, s['permit'])
        ticket = permit['ticket']
        e['permit'] = digest(s['permit'])
        self.fact(False)
        bid = s['proposal']
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            usable_grant(permit, self._approval(ticket, permit['at'], True),
                         self.valid(self.c)['cap'], bridge.hr.now())
            require(not db.execute('SELECT 1 FROM attempts WHERE case_id=? AND field=?',
                                   (self.c, 'processor')).fetchone(), 'teaching_once')
            book = bridge.issue(self, bid['packet'], bid['action'], s['head'], ticket, e['permit'], s['post'])
            wire = book['journal']['research']['body']
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                       (ticket, self.c, 'processor', 2, raw(wire), None, 'pending'))
            s.update(book=book, permit=None)
            self.save(db)
        e.update(request=digest(wire), operation=wire['value']['operation'], ticket=ticket,
                 selected=wire['value']['item']['work'], proposal=digest(bid), proof=bid['parent'])
        reply = self.exchange(wire)
        return self.consume(reply) if reply else 'UNKNOWN'
