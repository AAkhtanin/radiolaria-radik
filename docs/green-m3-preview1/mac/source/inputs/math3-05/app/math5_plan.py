"""Local A.1 decisions. No supplier or scenario state."""
from . import math3_tariff as m1, math3_ask as m3, math4 as m4, public_documents as p
from time import perf_counter_ns as clock

COST=m4.COST
SCOPE='green.lab.joint.conditional.1'
def prepare(folder):
    start=clock()
    a,b={},{}
    grid=m4.grid(folder/'joint-map.json',a)
    entries=[(160*(d-130)+n,m3.code(n,d),None) for d in range(130,180) for n in range(1,161)]
    views=m1.build_map(entries,m1.VIEWS,b)
    p.require(views is not None,'projection')
    return (grid,views),dict(grid=a,views=b,elapsed=clock()-start)


def common(rows,pair,fields,left):
    """The best complete common policy or None. Immediate stop applies at each node."""
    determined=[max(r[2] for r in rows)<=b or min(r[2] for r in rows)>b for b in pair]
    if all(determined):
        return (0,0,'stop')
    if any(determined):
        return None
    best=[]
    for f in fields:
        i='bk'.index(f)
        price=COST[f]
        if price>left:
            continue
        groups={}
        for r in rows:
            groups.setdefault(r[i],[]).append(r)
        if len(groups)<=1:
            continue
        rest=[common(g,pair,fields.replace(f,''),left-price) for g in groups.values()]
        if None not in rest:
            best.append((price*len(rows)+sum(v[0] for v in rest),price+max(v[1] for v in rest),f))
    return min(best,default=None)

def step(tables,n,B,T,mode,allow,known,left):
    grid,views=tables
    p.require(mode in ('common','mean') and B in (T-1,T) and type(B) is int and
              1<=n<=160 and 1<T<=10**9 and allow in ('','b','k','bk') and 0<=left<=6,'scope')
    row={'n':n,**known}
    view='n'+''.join(sorted(known))
    a=m1.answer(views[view],m1.PROFILE,view,tuple(row[k] for k in view),B,allowed=True)
    def lookup(v):
        return m4.projection(grid,n,v,10000)
    spec=dict(grant=dict(n=n,allow=allow),mode='select',B=B,extra=0)
    single,_=m4.decide(grid,spec,known,left,lookup)
    if a=='incompatible':
        p.require(single=='unknown:conflict','incompatible')
        return single
    p.require(a in ('yes','no','ambiguous') and
              ((a=='ambiguous' and single not in ('yes','no')) or a==single),'projection mismatch')
    if mode=='mean':
        return single
    rows=[r for r in grid[2][n-1] if all(r['bk'.index(k)]==v for k,v in known.items())]
    legal=''.join(k for k in allow if k not in known)
    jointly=common(rows,(T-1,T),legal,left)
    if jointly is None:
        return 'unknown:no_common'
    if jointly[2]=='stop':
        p.require(a in ('yes','no'),'early')
        return a
    p.require(a=='ambiguous','padding')
    return jointly[2]
