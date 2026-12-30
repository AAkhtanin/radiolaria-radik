"""Finite advice on an approved relation. No hidden world, profile dispatch or action API."""
from functools import lru_cache

MAX_ROWS, MAX_FIELDS, MAX_ACTIONS = 128, 8, 32
MAX_STATES = 8192
MODES = ('ONE','ALL')


def check(test, reason):
    if not test:
        raise ValueError(reason)


def natural(v):
    return type(v) is int and 0 <= v <= 10**9


def cell(family, mode):
    """An empty tuple of leaders in a feasible world denotes refusal."""
    if not any(family):
        return 'NO_ACTION', ()
    common = set.intersection(*(set(v) for v in family))
    if mode == 'ONE' and common:
        return 'KNOWN', (min(common),)
    if mode == 'ALL' and all(v == family[0] for v in family):
        return 'KNOWN', family[0]
    return 'OPEN', ()


def groups(rows, indices, fields):
    out = {}
    for i in indices:
        key = tuple(rows[i][0][j] for j in fields)
        out.setdefault(key, []).append(i)
    return tuple(tuple(v) for v in out.values())


def minimal(rows, mode, allowed):
    """Separate static projection, only for a checked, complete relation."""
    check(bool(rows) and mode in MODES and len(allowed) <= MAX_FIELDS, 'static')
    valid = []
    for mask in range(1 << len(allowed)):
        if any(k & mask == k for k in valid):
            continue
        indices = [i for i, permit in enumerate(allowed) if mask & (1 << i) and permit]
        if len(indices) != mask.bit_count():
            continue
        if all(cell([rows[i][1] for i in part], mode)[0] != 'OPEN'
               for part in groups(rows,range(len(rows)),indices)):
            valid.append(mask)
    return valid


class Exhausted(Exception):
    pass


def decide(rows, mode, prices, left, *, complete, states=MAX_STATES):
    """Cost guarantee over all answers. A missing price means unavailable or denied."""
    check(mode in MODES and natural(left) and len(prices)<=MAX_FIELDS,'request')
    check(type(complete) is bool and natural(states) and states<=MAX_STATES,'bounds')
    check(all(p is None or natural(p) for p in prices),'price')
    visited=0

    def result(status, answer=(), field=None, worst=None):
        return dict(status=status,winners=list(answer),index=field,
                    cost=0 if field is None else prices[field],worst=worst,
                    states=visited,permits_action=False)

    if not complete or len(rows)>MAX_ROWS:
        return result('INCOMPLETE')
    if not rows:
        return result('CONFLICT')
    for values, leaders in rows:
        check(len(values)==len(prices) and all(type(x) in (int,str) for x in values),'coordinates')
        check(len(leaders)<=MAX_ACTIONS and all(type(x) is str and x for x in leaders),'actions')
        check(tuple(sorted(set(leaders)))==tuple(leaders),'order')
    rows=tuple((tuple(x),tuple(v)) for x,v in rows)
    all_ids=tuple(range(len(rows)))

    @lru_cache(None)
    def solve(ids):
        nonlocal visited
        if visited>=states:
            raise Exhausted
        visited+=1
        status,winners=cell([rows[i][1] for i in ids],mode)
        if status!='OPEN':
            return 0,None,status,winners
        options=[]
        for j,price in enumerate(prices):
            if price is None:
                continue
            children=groups(rows,ids,(j,))
            if len(children)==1:
                continue
            tails=[solve(g)[0] for g in children]
            if None not in tails:
                options.append((price+max(tails),price,j))
        if not options:
            return None,None,'UNRESOLVED',()
        cost,_,field=min(options)
        return cost,field,'ASK',()

    try:
        worst,field,status,winners=solve(all_ids)
    except Exhausted:
        return result('INCOMPLETE')
    if worst is not None and worst>left:
        return result('LIMIT',worst=worst)
    return result(status,winners,field,worst)
