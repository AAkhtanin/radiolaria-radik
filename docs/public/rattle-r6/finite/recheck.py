"""Re-label and re-determinize the R4 full history observer. Purely finite.
Second implementation, using backward reachability over possible-world sets.
"""
import sys,json
from collections import defaultdict,deque,Counter
from hashlib import sha256
from pathlib import Path
if not __debug__:raise SystemExit('Assertions needed')
root=Path(__file__).resolve().parent
b=(root/'automata.json').read_bytes()
assert sha256(b).hexdigest()=='3ca196aef33dc85cda30b8d2892b23edda1d00becbbb4a78bc1b05774b7822b9'
modes=tuple(format(i,'04b') for i in range(16))
def key(sym,mode):
    action,effect,post=sym
    if action[0]=='present' and not effect[3] and mode!='full':
        # A closed authenticated fixture with exactly two kinds of refusal.
        # A request id alone would be inadequate in an open domain.
        d=action[1]
        q=post[8]
        assert d[1][0] in (9001,9002,9003) and q[0][0] in (9001,9003) and q[1][0] in (20,60)
        own=d[1][0]==q[0][0]
        assert d[0][1]==q[0][3] and d[0][3]==q[0][4] and d[1][1]==q[1][1]
        tag=int(mode[2*int(d[2][6]==60)+int(own)])
        action=['rejection',tag]
    return json.dumps([action,effect,post],separators=(',',':'))
def check(p,mode):
    worlds={s['id']:frozenset(s['worlds']) for s in p['states']}
    docs={k:key(sym,mode) for k,sym in p['symbols']}
    n={s['id']:set(s['N']) for s in p['states']}
    goal=set();adj=defaultdict(list)
    for u,i,v in p['edges']:
        adj[u].append((docs[i],v))
        if json.loads(docs[i])[2][0]=='S':goal.add(v)
    def union(ids):return frozenset().union(*(worlds[x] for x in ids))
    init=frozenset({p['init']})
    # A subset of full observer states stands for a union of possible worlds.
    work=deque([init]);visited={init};graph={};counts={};closed=set()
    while work:
        ids=work.popleft(); w=union(ids)
        ns=frozenset().union(*(n[x] for x in ids))
        assert w not in counts or counts[w]==ns
        counts[w]=ns
        if ids & goal:
            assert ids <=goal
            closed.add(w)
        dest=defaultdict(set)
        for s in ids:
            for a,t in adj[s]:dest[a].add(t)
        row={a:union(t) for a,t in dest.items()}
        assert w not in graph or graph[w]==row
        graph[w]=row
        for t in map(frozenset,dest.values()):
            if t not in visited:
                visited.add(t);work.append(t)
    def pre(a):
        while True:
            nxt=a | {s for s,row in graph.items() if a.intersection(row.values())}
            if a==nxt:return a
            a=nxt
    know=pre({w for w,x in counts.items() if x=={1}})
    may=pre(closed)
    unknown={w for w,x in counts.items() if x=={0,1}}
    info=(unknown&know)-may
    if mode in ('0101','1010'):
        assert set(graph)==set(worlds.values())
        for s in p['states']:
            w=worlds[s['id']]
            assert (w in know,w in may)==(s['can_later_know'],s['can_later_close'])
        assert all(graph[worlds[u]][docs[i]]==worlds[v] for u,i,v in p['edges'])
    # Match every ORIGINAL opportunity by its observed word. Simple counts of
    # subsets after coarsening are not comparable: partitions can split too.
    eligible={s['id'] for s in p['states'] if len(s['N'])==2 and s['can_later_know'] and not s['can_later_close']}
    combined={(p['init'],union(init))};todo=deque(combined)
    compare=defaultdict(set)
    while todo:
        s,w=todo.popleft()
        assert worlds[s]<=w
        if s in eligible:compare[s].add(w in info)
        for a,t in adj[s]:
            nxt=t,graph[w][a]
            if nxt not in combined:
                combined.add(nxt);todo.append(nxt)
    assert set(compare)==eligible
    transfer=dict(always=sum(v=={True} for v in compare.values()),
                  sometimes=sum(len(v)==2 for v in compare.values()),
                  lost=sum(v=={False} for v in compare.values()))
    return dict(**transfer,different_world_sets=len(set(graph)^set(worlds.values())),states=len(graph),arcs=sum(map(len,graph.values())),unknown=len(unknown),
                info=len(info),can_close=len(unknown&may),locked=len(unknown-know))
data=json.loads(b);per={k:{m:check(p,m) for m in modes} for k,p in data.items()}
tot={m:dict(sum([Counter(r[m]) for r in per.values()],Counter())) for m in modes}
for r in tot.values():
    for k in ('info','always','sometimes','lost','different_world_sets'):r.setdefault(k,0)
    assert r['always']+r['sometimes']+r['lost']==8

target=json.load((root/'projections.json').open())['observation']
for k,r in tot.items():
    assert [r[x] for x in ('always','states','unknown','info','can_close','locked','arcs','different_world_sets')]==[target[k].get(x,0) for x in ('kept','states','unknown','learn','close','locked','arcs','different_world_sets')], (k,r,target[k])
print('Agreement across 16 functions and eight counts')
