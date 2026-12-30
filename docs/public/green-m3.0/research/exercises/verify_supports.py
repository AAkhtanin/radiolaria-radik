"""Finite Radik questions. Reads no project state. Standard Python 3.11+."""
import json
from collections import Counter
from itertools import combinations, product
from functools import reduce
from operator import and_

def equal_pairs(worlds, fields):
    return {(i,j) for i,j in combinations(worlds,2) if (i & fields)==(j & fields)}

def support(f, s):
    out={}
    for x, label in f.items():
        if out.setdefault(x&s, label)!=label:
            return False
    return True

def connected_test(domain,s,t):
    """Join of two equality relations on a domain, compared to equality on common fields."""
    graph={x:{x} for x in domain}
    for x,y in equal_pairs(domain,s)|equal_pairs(domain,t):
        graph[x].add(y)
        graph[y].add(x)
    for z in domain:
        for x in domain:
            if z in graph[x]:
                graph[x].update(graph[z])
    return all(y in graph[x] for x,y in equal_pairs(domain,s&t))

def run():
    histogram=Counter()
    failure=full=cases=pairs=unsafe=0
    unsafe_domains=set()
    for mask in range(1,256):
        domain=[x for x in range(8) if mask>>x&1]
        # For every pair, try all possible yes/no functions, including constants.
        table={(s,t):True for s,t in combinations(range(8),2)}
        for labels in product((0,1),repeat=len(domain)):
            f=dict(zip(domain,labels))
            sufficient=[s for s in range(8) if support(f,s)]
            differences={x^y for x,y in combinations(domain,2) if f[x]!=f[y]}
            assert sufficient==[s for s in range(8) if all(d&s for d in differences)]
            for s,t in combinations(sufficient,2):
                if s&t not in sufficient:
                    table[s,t]=False
            if len(set(labels))==1: continue
            cases+=1
            mins=[s for s in sufficient if all(z&s!=z or z==s for z in sufficient)]
            histogram[len(mins)]+=1
            common=reduce(and_, mins)
            bad=not support(f,common)
            assert bad==(len(mins)>1)
            failure+=int(bad)
            if mask==255:
                full+=1
                assert not bad
        for (s,t),closed in table.items():
            assert connected_test(domain,s,t)==closed
            pairs+=1
            unsafe+=int(not closed)
            if not closed: unsafe_domains.add(mask)
    assert cases==6050 and full==254 and histogram=={1:5422,2:588,3:40} and failure==628
    assert pairs==255*28
    return dict(nonempty_domains=255,all_ternary_labellings_including_empty=3**8,
                nonconstant_questions=cases,full_cube_nonconstant=full,
                minimal_support_histogram=dict(histogram),intersection_insufficient=failure,
                domain_and_distinct_unordered_mask_pairs=pairs,
                pairs_failing_for_some_boolean_function=unsafe,
                domains_with_some_failing_pair=len(unsafe_domains),
                domains_closed_for_every_pair=255-len(unsafe_domains))
if __name__=='__main__':
    if not __debug__: raise SystemExit('Assertions required')
    print(json.dumps(run(),sort_keys=True,indent=2))
