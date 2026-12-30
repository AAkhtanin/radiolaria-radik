"""A.1 continuation. No external effect is represented by a budget decision."""
from time import perf_counter_ns as tick
import json
from . import math3_ask as ask, math3_join as join, public_documents as p

GRID = 'cbdc63e4447ed145bab5f1f46a4fa90f0485e84f2ee2116f4ce544f8ab4e4a1d'
SCOPE = 'green.lab.conditional.budget.memory.1'
FIELDS = ('b','k')
COST = dict(b=1,k=5)
UNITS = dict(b='place',k='started_kg')


def grid(path, report):
    """Reuse only the public complete pinned grid. No receipt can enable a load."""
    start = tick()
    p.require(ask.intact(),'profile')
    if path.exists():
        data = path.read_bytes()
        p.require(len(data)<=150000,'grid_size')
        profile, rows = json.loads(data)
        p.require(p.digest([profile,rows])==GRID and p.digest(profile)==ask.VERSION_ID,'grid_origin')
        groups = tuple(tuple(map(tuple,group)) for group in rows)
        table = tuple.__new__(ask._Grid,(ask.VERSION_ID,GRID,groups))
        report.update(action='verified_reload',bytes=len(data))
    else:
        table = ask.compile_map(report)
        p.require(table[1]==GRID,'grid_origin')
        data = p.raw([ask.PROFILE,table[2]])
        with path.open('xb') as f:
            f.write(data)
        report.update(action='build',bytes=len(data))
    report['elapsed_ns'] = tick()-start
    return table


def physical(g):
    return {k:g[k] for k in ('case','buyer','printer','readers','source','stock','n','profile',
                                'purpose','unit','life')}


def legal(g):
    return (g['purpose']==SCOPE and g['life']=='conditional' and g['profile']=='A1'
            and g['unit']=='standard' and g['readers']==[g['buyer']]
            and g['epoch']<g['lease'] and ask.intact()
            and all(type(g[x]) is int for x in ('epoch','stock','lease','n','search','cap'))
            and 1<=g['n']<=160 and 0<=g['cap']<=100 and g['stock']>=1
            and all(set(g[x])<=set(FIELDS) for x in ('allow','reuse')))


def projection(table, n, facts, budget):
    """The known row needs an extension, not coverage of every possible world."""
    block = table[2][n-1]
    fields = tuple(sorted(facts))
    if fields:
        check = join.set_report([('b','k'),fields],
               [{(b,k) for b,k,_ in block},{tuple(facts[x] for x in fields)}],budget=budget)
        if check['status']!='checked':
            return 'search'
        if not check['exists']:
            return 'conflict'
    elif budget<len(block):
        return 'search'
    amounts = [price for b,k,price in block if facts.get('b',b)==b and facts.get('k',k)==k]
    p.require(bool(amounts),'nonempty')
    return [min(amounts),max(amounts)]


def price_inputs(spec):
    # A.1 teaching profile: positive original ceiling and a fixed surcharge.
    return (type(spec.get('B')) is int and 1 <= spec['B'] <= 10**9
            and type(spec.get('extra')) is int and spec['extra'] >= 0)


def decide(table, spec, visible, left, lookup):
    """A fixed surcharge independent of physics translates the threshold by its amount."""
    g = spec['grant']
    p.require(price_inputs(spec),'price')
    bound = lookup(visible)
    if type(bound) is str:
        return 'unknown:'+bound, []
    B = spec['B']-spec['extra']
    # Keep access, compatibility and incomplete search checks ahead of this shortcut.
    if B <= 0 and bound[0] > B:
        return 'no', []
    if spec['mode'] in ('fixed','observe'):
        holes = [x for x in FIELDS if x not in visible]
        if holes:
            if not set(holes)<=set(g['allow']):
                return 'unknown:denied',[]
            if sum(COST[k] for k in holes)>left:
                return 'unknown:budget',[]
            return holes[0], []
    if bound[1]<=B or bound[0]>B:
        label = 'yes' if bound[1]<=B else 'no'
        # Distinguish consistency inputs from one sufficient answer support.
        for subset in [(),('b',),('k',)]:
            if not set(subset)<visible.keys():
                continue
            pair = lookup({x:visible[x] for x in subset})
            if type(pair) is list and (pair[1]<=B if label=='yes' else pair[0]>B):
                return label,list(subset)
        return label,sorted(visible)
    step = ask.choose(table,g['n'],B,visible,tuple(g['allow']),(1,5),left,'mean')
    p.require(step not in ('yes','no'),'bounds_disagreement')
    return step, []
