"""Compare complete adaptive strategies to locally cheapest children, with binary queries."""
from functools import lru_cache
from itertools import product
import json
# Pure decision examples. Full 16 allowed inputs. The derived predicate b is a separately priced view.
X=tuple((a,int(c!=d),c,d,e) for a,c,d,e in product((0,1),repeat=4))
price=(1,3,1,1,3)
def target(row): return row[4] if row[0] else row[1]
@lru_cache(None)
def choices(ids,compress):
    if len({target(X[k]) for k in ids})==1: return ((0,0),)
    options=set()
    for j,p in enumerate(price):
        lo=tuple(k for k in ids if not X[k][j])
        hi=tuple(k for k in ids if X[k][j])
        if lo and hi:
            for l,r in product(choices(lo,compress),choices(hi,compress)):
                options.add((p+max(l[0],r[0]),1+max(l[1],r[1])))
    return (min(options),) if compress else tuple(sorted(options))
def run():
    all_ids=tuple(range(16))
    greedy=choices(all_ids,True)[0]
    exact=min(choices(all_ids,False))
    assert exact==(4,2) and greedy==(4,3)
    for row in X:
        assert (row[4] if row[0] else int(row[2]!=row[3]))==target(row)
    return dict(rows=len(X),fields=list('abcde'),price=price,
                target='if a then e else b', constraint='b = indicator(c differs from d)',
                local_lexicographic_cost_depth=greedy, exhaustive_cost_depth=exact,
                exact_policy='read a, then read e if a else b')
if __name__=='__main__':
    if not __debug__: raise SystemExit('Assertions required')
    print(json.dumps(run(),indent=2,sort_keys=True))
