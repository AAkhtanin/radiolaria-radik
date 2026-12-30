"""M7 local answer certificates. There is no I/O or authority in this module."""
from . import math3_ask, math6_market
from .public_documents import digest, require

PROFILE = 'market.single_coverage.v1'
FIELD = 'serves.Rye'


def choose(model, goal, fact=None):
    """The caller admits a fact separately. Preserve the partial public model."""
    require(goal in ('price_all', 'price_one', 'g4'), 'answer_contract')
    require(fact is None or type(fact) is bool, 'coverage_type')
    banks = model['banks']
    require(set(banks) == {'X', 'Y'} and set(model['mills']) == {'Rye', 'Oak'}
            and all(b['visible'] is True and b['ready'] is True for b in banks.values())
            and all(t['ready'] is True for t in model['mills'].values())
            and all(type(banks[b]['serves'][s]) is bool for b, s in
                    (('X', 'Oak'), ('Y', 'Oak'), ('Y', 'Rye')))
            and banks['X']['serves']['Rye'] is None, 'single_coverage')
    evidence = [] if fact is None else [fact]
    support = math6_market.support(model, evidence, 10000)
    expected = {'0','1'} if fact is None else {str(int(fact))}
    require(support['status'] == 'COMPLETE' and set(support['worlds']) == expected
            and support['check']['size'] == len(expected), 'coverage_incomplete')
    key = 'g4' if goal == 'g4' else 'choice'
    worlds = {k:row[key] for k,row in support['worlds'].items()}
    require(all(worlds.values()), 'no_advice')
    whole = support['classifications'][key]
    common, possible = whole['necessary'], whole['possible']
    # In a two-world problem each label is either the requested set or a
    # witness shared by both worlds. Unreachable vertices are marked -1.
    labels = [-1]*8
    for bit, leaders in worlds.items():
        labels[int(bit)] = int(leaders != next(iter(worlds.values())))
    if goal == 'price_one' and common:
        for bit in worlds:
            labels[int(bit)] = 0
    masks = math3_ask.minimal(labels, allowed=1)
    require(masks in ((0,), (1,)), 'separator')
    need = masks == (1,)
    require(need == (not common if goal == 'price_one' else common != possible), 'answer_scope')
    winners = [] if need else common[:1] if goal == 'price_one' else common
    return dict(status='ASK' if need else 'KNOWN', goal=goal, winners=winners,
                worlds=worlds, common=common, possible=possible, need=need,
                fields=[FIELD] if need else [], profile=PROFILE, mask=masks[0],
                projection=digest([PROFILE, model, goal, fact]), permits_action=False)
