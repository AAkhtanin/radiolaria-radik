"""A.1 conditional budget. Only public alternatives and released fields enter choose."""
from time import perf_counter_ns as tick
from . import math3_tariff as mt, estimate_contract as c
from .public_documents import digest, raw, require

VERSION = 'A1.ask.1'
UNITS = ('copy', 'training_EUR_cent', 'place', 'started_kg')
PROFILE = (VERSION, UNITS, mt.PROFILE, 'conditional_budget_only')
VERSION_ID = digest(PROFILE)


def intact():
    return (digest(PROFILE) == VERSION_ID and digest(c.SPEC) == mt.PROFILE[11]
            and digest(mt.RATES) == mt.PROFILE[10] and c.REFERENCE == mt.PROFILE[12]
            and c.same(c.SPEC['paper'], c.PAPER) and c.same(c.SPEC['box'], c.BOX))


def code(n, density):
    capacity = min(20, 116000000 // (37422*density + 1100000))
    full, tail = divmod(n-1, capacity)
    return 320*capacity + 16*(tail+1) + full+1


def price(n, b, k):
    r = mt.RATES
    return (n*mt.PROFILE[9] + r['base'] + r['per_box']*b + r['per_started_kg']*k
            + r['supplement']*(b > r['above']))


class _Grid(tuple):
    def __new__(cls, *args):
        raise TypeError('use compile_map')


def compile_map(stats, trials=None):
    """One fixed domain per process. Retain duplicates, remove paper and ordering."""
    start = tick()
    require(intact(), 'changed contract')
    if trials is None:
        trials = [(160*(g-130)+n, code(n, g), None)
                  for g in range(130, 180) for n in range(1, 161)]
    rows = mt.enumerate_contract(trials)
    if rows is None:
        return None
    classes = [[] for _ in range(160)]
    for n, b, k, t in rows:
        classes[n-1].append((b, k, t))
    grouped = tick()
    groups = tuple(tuple(sorted(s)) for s in classes)
    ordered = tick()
    for n, group in enumerate(groups, 1):
        require(len(group)==50 and all(price(n,b,k)==t for b,k,t in group), 'grid')
    verified = tick()
    data = (PROFILE, groups)
    result = tuple.__new__(_Grid, (VERSION_ID, digest(data), groups))
    stats.update(rows=len(rows), classes=len(groups), encoded_bytes=len(raw(data)),
                 grid=result[1], build_ns=grouped-start, sort_ns=ordered-grouped,
                 check_ns=verified-ordered, seal_ns=tick()-verified)
    return result


def minimal(task, allowed=7):
    """Grow minimal hitting sets of all opposite-label differences."""
    if (len(task)!=8 or not c.integer(allowed,0,7) or any(
            not c.integer(v,-1,1) for v in task) or max(task)==-1):
        return ()
    options = {0}
    for i, a in enumerate(task):
        if a != 0:
            continue
        for j, b in enumerate(task):
            if b != 1:
                continue
            edge = (i ^ j) & allowed
            expanded = {m | f for m in options for f in (1,2,4) if edge & f}
            options = {m for m in expanded if not any(s != m and s & m == s for s in expanded)}
    return tuple(sorted(options))


def choose(maps, n, ceiling, known, allowed, costs, limit, criterion):
    """Evaluate both legal trees, revealing only the next action."""
    if type(maps) is not _Grid:
        return 'unknown:incomplete'
    if maps[0]!=VERSION_ID or not intact():
        return 'unknown:profile'
    if not (c.integer(n,1,160) and c.integer(ceiling,1,10**9) and type(known) is dict
            and type(allowed) is tuple and all(type(k) is str and k in ('b','k')
            for k in (*allowed,*known)) and len(set(allowed))==len(allowed)
            and all(c.integer(v,1,1920) for v in known.values())
            and type(costs) is tuple and len(costs)==2 and all(c.integer(x,0,10**9) for x in costs)
            and c.integer(limit,0,2*10**9) and criterion in ('mean','minimax')):
        return 'unknown:invalid'
    rows = [(b,k,t<=ceiling) for b,k,t in maps[2][n-1]
            if known.get('b',b)==b and known.get('k',k)==k]
    if not rows:
        return 'unknown:incompatible'
    if all(y==rows[0][2] for _,_,y in rows):
        return 'yes' if rows[0][2] else 'no'
    legal = set(allowed)-known.keys()
    if not legal:
        return 'unknown:denied'
    choices = []
    over = False
    for i, field in enumerate(('b','k')):
        if field not in legal:
            continue
        cells = {}
        for row in rows:
            cells.setdefault(row[i], []).append(row[2])
        if len(cells)==1:
            continue
        extra = sum(len(group) for group in cells.values() if min(group)!=max(group))
        if extra and ('k','b')[i] not in legal:
            continue
        total = costs[i]*len(rows) + costs[1-i]*extra
        worst = costs[i] + costs[1-i]*bool(extra)
        if worst > limit:
            over = True
            continue
        score = (total,worst) if criterion=='mean' else (worst,total)
        choices.append((score,i,field))
    if not choices:
        return 'unknown:budget' if over else 'unknown:no_useful_query'
    return min(choices)[2]
