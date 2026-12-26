"""Independent observation and pair counts for a closed synthetic fixture.
Derive posting/closure from event prefixes in the history certificate.
An authenticated rejection with a matching request is one of only two
cases in this fixture. This is a projection, never an authentication rule.
"""
import json, itertools
from collections import defaultdict, Counter
from pathlib import Path
root = Path(__file__).resolve().parent
if not __debug__:
    raise SystemExit("Run without optimization")
hist = json.loads((root/"r6/baseline/certificate.json").read_bytes())["profiles"]
ob = json.loads((root/"automata.json").read_bytes())
witness = []
losses = defaultdict(list)
tot = defaultdict(Counter)
examples = []
for p, g in hist.items():
    a = ob[p]
    t = {(i, e): j for i, e, j, k in g['edges']}
    for i, e, j, k in g['edges']:
        w = g['states'][i][0][0]
        if e in ('validate_reply', 'save_commit'):
            assert g['outputs'][k][9:11] == [True, int(e == 'save_commit')]
            assert w[8] == 1
            examples.append((p, w[3], w[11], e))

    def state(seq):
        i = 0
        for e in seq:
            i = t[i, e]
        return g['states'][i][0][0]
    world = {int(i): state(seq) for i, seq in a['world_index'].items()}
    states = {s['id']: set(s['worlds']) for s in a['states']}

    def U(z):
        return frozenset().union(*(states[i] for i in z))
    if p == 'single':
        for i, j, k in a['edges']:
            act, fx, local = dict(a['symbols'])[j]
            if i == 61 and act[0] == 'present':
                assert not fx[3] and local[8][0][0] == 9003 and (not a['states'][k]['can_later_close'])
                witness.append([act[1][1][0], act[1][2][6], k, sorted({world[x][8] for x in states[k]})])
        assert sorted(witness) == [[9002, 60, 61, [0, 1]], [9003, 60, 73, [1]]]
    for m in ('full', 'verified', 'sigtime', 'generic', *(format(i, '04b') for i in range(16))):
        lbl = {}
        for j, (action, fx, local) in a['symbols']:
            if action[0] == 'present' and (not fx[3]) and (m != 'full'):
                d = action[1]
                # Binary functions of (signature tick, matching class).
                own, tick = d[1][0] == local[8][0][0], d[2][6]
                column = 2 * (20,60).index(tick) + int(own)
                tag = m[column] if len(m)==4 else {'verified':own, 'sigtime':tick, 'generic':None}[m]
                action = ['decline', tag]
            lbl[j] = str((action, fx, local))
        # Rebuild possible worlds for each projected history prefix.
        graph = defaultdict(set)
        src = defaultdict(list)
        for i, j, k in a['edges']:
            src[i].append((lbl[j], k))
        q = [frozenset((a['init'],))]
        seen = set(q)
        for z in q:
            arcs = defaultdict(set)
            for i in z:
                for l, k in src[i]:
                    arcs[l].add(k)
            for l, k in arcs.items():
                k = frozenset(k)
                graph[U(z)].add((l, U(k)))
                if k not in seen:
                    q.append(k)
                    seen.add(k)

        def N(w):
            return set((world[i][8] for i in w))

        def closure(w):
            run = [w]
            reached = {w}
            for x in run:
                for l, v in graph[x]:
                    if v not in reached:
                        run.append(v)
                        reached.add(v)
            return reached
        # Closure is observable in every projected alphabet.
        assert all(len({world[i][0]=="S" for i in w})==1 for w in graph)
        classes = {}
        for w in list(graph):
            if N(w) != {0, 1}:
                continue
            d = closure(w)
            assert all((N(v) != {0} for v in d))
            k = any((N(v) == {1} for v in d))
            c = any((any((world[i][0] == 'S' for i in v)) for v in d))
            assert not c or k
            classes[w] = 'close' if c else 'learn' if k else 'locked'
        if m == 'full':
            base = {i: v for i, w in states.items() if (v := classes.get(frozenset(w))) == 'learn'}
        # Score the original opportunities along the very same histories.
        retained = {i: {classes.get(U(z)) for z in q if i in z} for i in base}
        tot[m]['different_world_sets'] += len(set(graph).symmetric_difference({frozenset(x) for x in states.values()}))
        losses[m].extend((p + ':' + str(i) for i, x in retained.items() if x == {'locked'}))
        assert all((len(s) == 1 for s in retained.values()))
        tot[m].update(classes.values())
        tot[m].update(states=len(graph), unknown=len(classes), arcs=sum(map(len, graph.values())), kept=sum((v == {'learn'} for v in retained.values())))
pairs = Counter()
v = [x for x in examples if x[3] == 'validate_reply']
s = [x for x in examples if x[3] == 'save_commit']
assert (len(v), len(s)) == (45, 102)
for (p, t, c, _), (pp, tt, cc, _) in itertools.product(v, s):
    pairs['all'] += 1
    before = [(2, c), (3, 0)]
    after = [(3, 0), (2, cc)]
    assert all((x != y for x, y in zip(before, after)))
    assert (sorted(before) == sorted(after)) == (c == cc)
    if c == cc:
        pairs['same_multiset'] += 1
    if t == tt:
        pairs['phase'] += 1
        if c == cc:
            pairs['phase_copies'] += 1
            if c:
                pairs['phase_copies_spare'] += 1
            if p == pp:
                pairs['matched'] += 1
                pairs[p] += 1
                if c:
                    pairs['misassigned_spare'] += 1
print(json.dumps(dict(pairs=pairs, observation=tot, lost=losses, single_61=sorted(witness)), sort_keys=True, indent=2))
