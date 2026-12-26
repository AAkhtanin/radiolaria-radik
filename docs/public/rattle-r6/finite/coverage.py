"""Finite accounting projections. Independent of Green code, single owner, exact operation matching.
This illustrates when a matched posting can stop reducing coverage in *this statement*.
The policies called global_skip and global_keep are proposed alternatives, not Green M2.24.
"""
from itertools import permutations
from collections import Counter
import json
assert __debug__
original=444
amount={'A':350,'B':10}
counts=Counter()
example={}
for order in permutations(('write.A','write.B','home.A','home.B','statement')):
    if any(order.index('home.'+i)<order.index('write.'+i) for i in amount):continue
    counts['histories']+=1
    posted=set()
    observed=set()
    for event in order:
        if event.startswith('write.'):posted.add(event[-1])
        if event.startswith('home.'):observed.add(event[-1])
        if event=='statement':visible=set(posted)
    assert observed==posted==set(amount)
    amount_on_view=original-sum(amount[i] for i in visible)
    pending=sum(amount[i] for i in amount if i not in visible)
    ground_truth=original-sum(amount.values())
    policies={
        'by_statement':amount_on_view-pending,
        'global_skip':amount_on_view-sum(amount[i] for i in amount if i not in observed and i not in visible),
        'global_keep':amount_on_view-sum(amount.values())
    }
    for policy,n in policies.items():
        k=policy+('_exact' if n==ground_truth else '_over' if n>ground_truth else '_under')
        counts[k]+=1
        if n!=ground_truth:example.setdefault(k,dict(trace=order,estimate=n,actual=ground_truth))
    assert policies['by_statement']==ground_truth==84
assert counts['histories']==30 and counts['global_skip_over']==14 and counts['global_keep_under']==24
print(json.dumps(dict(denomination='GAME EUR',counts=counts,counterexamples=example),indent=2))
