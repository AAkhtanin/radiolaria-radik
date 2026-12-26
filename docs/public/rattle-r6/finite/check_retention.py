"""Check the one-bit retention formula using the published finite observer.

Run with Python 3.11+ and optionally pass the path to the study's finite/ directory.
No external packages, network, compiler, or file writes.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

if not __debug__ or len(sys.argv) > 2:
    raise SystemExit("python3 -ISB check_retention.py [path/to/finite]")
root = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).resolve().parent
data = (root / "automata.json").read_bytes()
assert sha256(data).hexdigest() == "3ca196aef33dc85cda30b8d2892b23edda1d00becbbb4a78bc1b05774b7822b9"
profiles = json.loads(data)
expected = json.loads((root / "projections.json").read_bytes())
codes = [f"{i:04b}" for i in range(16)]
totals = defaultdict(Counter)
losses = defaultdict(set)
groups, splits, parallel = defaultdict(list), Counter(), Counter()


def reach(edges, targets):
    """All vertices admitting a finite path, including a path of length zero."""
    rev = defaultdict(set)
    for u, row in edges.items():
        for v in row.values():
            rev[v].add(u)
    seen = set(targets)
    todo = list(seen)
    for v in todo:
        todo.extend(rev[v] - seen)
        seen.update(rev[v])
    return seen


def project(code):
    """Each node is the exact set of original nodes after a projected prefix."""
    start = frozenset([g["init"]])
    queue, seen, graph = [start], {start}, {}
    for ids in queue:
        dest = defaultdict(set)
        for u in ids:
            for e, v in edges[u].items():
                key = (side[e], code[col[e]]) if e in col else e
                dest[key].add(v)
        graph[ids] = {label: frozenset(row) for label, row in dest.items()}
        for child in graph[ids].values():
            if child not in seen:
                seen.add(child)
                queue.append(child)
    return graph


for name, g in profiles.items():
    nodes = {v["id"]: v for v in g["states"]}
    worlds = {u: frozenset(v["worlds"]) for u, v in nodes.items()}
    n = {u: set(v["N"]) for u, v in nodes.items()}
    alphabet = dict(g["symbols"])
    side, col, edges, closed = {}, {}, {u: {} for u in nodes}, set()
    for e, (act, fx, local) in alphabet.items():
        if act[0] == "present" and not fx[3]:
            # Only pre-checked document classes in this fixed experiment.
            doc = act[1]
            col[e] = 2 * (20, 60).index(doc[2][6]) + int(doc[1][0] == local[8][0][0])
            side[e] = json.dumps([fx, local], separators=(",", ":"))
    for u, e, v in g["edges"]:
        assert e not in edges[u]
        edges[u][e] = v
        if alphabet[e][2][0] == "S":
            closed.add(v)

    # Every pair of labels that can merge with side information held fixed.
    for row in edges.values():
        for e, f in combinations(col.keys() & row.keys(), 2):
            if side[e] == side[f]:
                pair = "".join(sorted("abcd"[col[k]] for k in (e, f)))
                (parallel if row[e] == row[f] else splits)[pair] += 1

    known = reach(edges, {u for u in nodes if n[u] == {1}})
    closable = reach(edges, closed)
    eligible = {u for u in known - closable if n[u] == {0, 1}}
    coarse = project("0000")
    rules = {}
    for u in sorted(eligible):
        row = edges[u]
        v, = set(row.values()) - {u}
        assert n[v] == {1} and v not in closable
        # The entire future of v uses only labels of self-loops at u.
        assert set(edges[v].values()) == {v}
        assert all(row[e] == u for e in edges[v])
        # Every binary projection refines the constant projection.
        assert all(ids <= {u, v} for ids in coarse if u in ids)
        assert worlds[u] | worlds[v] not in worlds.values()
        rejected = set(row) & col.keys()
        assert len({side[e] for e in rejected}) == 1
        assert all(e in rejected or t == u for e, t in row.items())
        other, = [col[e] for e in rejected if row[e] == u]
        own = tuple(sorted(col[e] for e in rejected if row[e] == v))
        rules[u] = (other, own)
        groups[other, own].append(f"{name}/{u}")
    if name == "single":
        assert all(edges[67][e] == v for e, v in [(126, 67), (145, 78), (137, 78)])
        assert 165 in worlds[67] and 411 in worlds[78]
        assert all(not {165, 411} <= w for w in worlds.values())

    for code in codes:
        graph = project(code)
        sets = {frozenset().union(*(worlds[u] for u in ids)) for ids in graph}
        assert len(sets) == len(graph)
        counts = {ids: set().union(*(n[u] for u in ids)) for ids in graph}
        unknown = {ids for ids in graph if counts[ids] == {0, 1}}
        info = reach(graph, {ids for ids in graph if counts[ids] == {1}})
        assert all(not ids & closed or ids <= closed for ids in graph)
        end = reach(graph, {ids for ids in graph if ids <= closed})
        learn = (unknown & info) - end
        for u, (other, own) in rules.items():
            predicted = any(code[other] != code[i] for i in own)
            # Quantify over all projected prefixes ending at original u.
            assert {ids in learn for ids in graph if u in ids} == {predicted}
            if not predicted:
                losses[code].add(f"{name}:{u}")
        totals[code].update(states=len(graph), unknown=len(unknown), learn=len(learn),
                            arcs=sum(map(len, graph.values())), close=len(end & unknown),
                            locked=len(unknown - info),
                            different_world_sets=len(sets ^ set(worlds.values())))

assert {k: len(v) for k, v in groups.items()} == {(2, (3,)): 2, (0, (3,)): 3, (0, (1, 3)): 3}
assert splits == {"ab": 5, "ad": 10, "cd": 4} and parallel == {"bd": 5}
assert sum(len(g["edges"]) for g in profiles.values()) == 1614
for (other, own), members in sorted(groups.items()):
    print("abcd"[other], "vs", "".join("abcd"[i] for i in own), *members)
print("code  K  learn  ambiguous  states  delta  edges")
for code in codes:
    a, b, c, d = code
    k = 2 * (c != d) + 3 * (a != d) + 3 * (a != b or a != d)
    t = totals[code]
    t["kept"] = 8 - len(losses[code])
    assert t["kept"] == k and (k == 8) == (a == c != d)
    assert (t["different_world_sets"] == 0) == (a == c != d == b)
    assert losses[code] == set(expected["lost"][code])
    assert t == Counter(expected["observation"][code])
    print(f"{code}  {k}  {t['learn']:5}  {t['unknown']:9}  {t['states']:6}  "
          f"{t['different_world_sets']:5}  {t['arcs']:5}")
