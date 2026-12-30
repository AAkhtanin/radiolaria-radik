"""M8 adapter for M7 answer certificates. There is no I/O or authority in this module."""
from . import math8, math6_market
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
    rows=[((int(bit),), tuple(sorted(v))) for bit,v in worlds.items()]
    result=math8.decide(rows, 'ONE' if goal=='price_one' else 'ALL', [0], 0, complete=True)
    require(result['status'] in ('ASK','KNOWN') and not result['permits_action'], 'decision')
    need=result['status']=='ASK'
    common=sorted(set.intersection(*(set(x) for x in worlds.values())))
    possible=sorted(set.union(*(set(x) for x in worlds.values())))
    return dict(status=result['status'],goal=goal,winners=result['winners'],
                worlds=worlds,common=common,possible=possible,need=need,
                fields=[FIELD] if need else [],profile=PROFILE,mask=int(need),
                projection=digest([PROFILE,model,goal,fact]),permits_action=False)
