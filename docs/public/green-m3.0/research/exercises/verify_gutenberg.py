"""Tariff A.1. Two reported fields, no raw paper density. Fixed print run."""
import json
from collections import Counter
def rows(n):
    out=[]
    for g in range(130,180):
        mass=37422*g+1100000
        cap=min(20,116000000//mass)
        b=(n+cap-1)//cap
        k=(n*mass+b*4000000+9999999)//10000000
        eur=10*n+7+5*b+k+233*int(b>8)
        out.append((n,g,b,k,eur))
    return out
def enough(labels,idx):
    d={}
    for row,w in labels:
        if d.setdefault(row[idx],w)!=w: return False
    return True
def run():
    counts=Counter()
    examples=[]
    for n in range(1,161):
        grid=rows(n)
        # Each attained price except the largest induces one distinct nonconstant cutoff.
        for t in sorted({r[-1] for r in grid})[:-1]:
            lab=[(r,r[-1]<=t) for r in grid]
            key=('boxes' if enough(lab,2) else '')+('weight' if enough(lab,3) else '')
            counts[key or 'joint']+=1
            assert not enough(lab,0)
            if key=='boxesweight':
                examples.append((n,t))
    pair=[r for r in rows(119) if r[3]==96]
    assert sorted({r[4] for r in pair})==[1333,1571]
    return {'nonconstant_threshold_partitions':sum(counts.values()),'by_support':dict(counts),
            'both_singly_sufficient_examples':examples[:6],
            'witness_119':pair, 'n120':[r for r in rows(120) if r[1]>=177]}
if __name__=='__main__':
    if not __debug__: raise SystemExit('Assertions required')
    print(json.dumps(run(),sort_keys=True,indent=2))
