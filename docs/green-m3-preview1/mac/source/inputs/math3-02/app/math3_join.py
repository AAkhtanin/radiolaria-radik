"""Finite, local relations over typed integer codes. No row leaves this module."""
from collections import Counter
from itertools import combinations
from math import prod


class Unknown(Exception):
    """The submitted finite problem cannot be decided in the declared scope."""


class Meter:
    def __init__(self, limit):
        self.used = 0
        if type(limit) is not int or limit < 0:
            raise Unknown('budget')
        self.limit = limit

    def spend(self, n=1):
        if self.used + n > self.limit:
            raise Unknown('budget')
        self.used += n


def _inputs(schemas, tables, m, bags):
    if not 1 <= len(schemas) == len(tables) <= 16:
        raise Unknown('arity')
    out = []
    for s, t in zip(schemas, tables):
        if not 1 <= len(s) <= 16 or any(type(x) is not str or not x for x in s) or len(set(s)) != len(s):
            raise Unknown('schema')
        if type(t) not in ((dict,) if bags else (set, frozenset)):
            raise Unknown('semantics')
        m.spend(len(t))
        d = {}
        for r in t:
            if type(r) is not tuple or len(r) != len(s) or any(type(x) is not int for x in r):
                raise Unknown('field')
            k = t[r] if bags else 1
            if type(k) is not int or k < 0:
                raise Unknown('multiplicity')
            if k:
                d[r] = k
        out.append(d)
    return out


def _key(row, idx):
    return tuple(row[k] for k in idx)


def _common(s, a, b):
    return tuple(s[a].index(x) for x in sorted(set(s[a]) & set(s[b])))


def _agree(s, d, m, bags):
    def margin(i, j):
        ix = _common(s, i, j)
        m.spend(len(d[i]))
        sums = Counter()
        for r, n in d[i].items():
            sums[_key(r, ix)] += n
        return sums if bags else set(sums)
    for i, j in combinations(range(len(s)), 2):
        if not bags and not set(s[i]).intersection(s[j]):
            # The projection onto no columns is {()} exactly for a nonempty set.
            if bool(d[i]) != bool(d[j]):
                return False
            continue
        if margin(i, j) != margin(j, i):
            return False
    return True


def _extensions(s, d, m):
    """One path per global tuple. A path stores only its local row keys."""
    def seek(i, assignment, path):
        if i == len(s):
            yield path
            return
        for row in d[i]:
            m.spend()
            new = dict(zip(s[i], row))
            if all(assignment.get(k, v) == v for k, v in new.items()):
                yield from seek(i+1, assignment | new, path+(row,))
    yield from seek(0, {}, ())


def _tree(s, d, edges, m):
    """Two directed counts per edge. Also test for a removable joint row."""
    n = len(s)
    adj = [set() for _ in s]
    if len(edges) != n-1:
        raise Unknown('tree')
    for a, b in edges:
        if any(type(i) is not int or not 0 <= i < n for i in (a, b)) or a == b:
            raise Unknown('tree')
        adj[a].add(b)
        adj[b].add(a)
    order, parent = [0], {0: None}
    for i in order:
        for j in adj[i]:
            if j not in parent:
                order.append(j)
                parent[j] = i
    if len(order) != n:
        raise Unknown('tree')
    for x in set().union(*s):
        nodes = {i for i in order if x in s[i]}
        if sum(parent[i] in nodes for i in nodes) != len(nodes)-1:
            raise Unknown('running_intersection')
    idx = {(i, j): _common(s, i, j) for i in order for j in adj[i]}
    msg = {}

    def count(i, r, omit):
        return prod(msg[j, i][_key(r, idx[i, j])] for j in adj[i] if j != omit)

    def send(i, j, rows):
        c = Counter()
        for r in rows:
            m.spend()
            c[_key(r, idx[i, j])] += count(i, r, j)
        msg[i, j] = c

    for i in reversed(order[1:]):
        send(i, parent[i], d[i])
    for i in order[1:]:
        send(parent[i], i, d[parent[i]])
    support = [{r: count(i, r, None) for r in rows} for i, rows in enumerate(d)]
    size = sum(support[0].values())
    assert all(sum(t.values()) == size for t in support)
    # A second upward pass using only rows with at least two extensions.
    for i in reversed(order[1:]):
        send(i, parent[i], (r for r, k in support[i].items() if k > 1))
    removable = any(k > 1 and count(0, r, None) for r, k in support[0].items())
    return size, support, removable


def set_report(schemas, tables, *, tree=None, budget=10000):
    try:
        m = Meter(budget)
        d = _inputs(schemas, tables, m, False)
        agree = _agree(schemas, d, m, False)
        if tree is not None:
            size, support, removable = _tree(schemas, d, tree, m)
        else:
            paths = list(_extensions(schemas, d, m))
            size = len(paths)
            support = [Counter(path[i] for path in paths) for i in range(len(d))]
            removable = any(all(t[r] > 1 for t, r in zip(support, path)) for path in paths)
        lost = [sum(not t.get(r, 0) for r in rows) for rows, t in zip(d, support)]
        coverage = not any(lost)
        return dict(status='checked', pairwise=agree, exists=size > 0, size=size,
                    coverage=coverage, unique=coverage and not removable, lost=lost, work=m.used)
    except Unknown as exc:
        return dict(status='unknown', reason=str(exc))


def bag_report(schemas, tables, *, budget=10000):
    """Count distinct nonnegative integer lifts up to two, independent of row order."""
    try:
        m = Meter(budget)
        # Canonical cell order for bounded search on identical counted inputs.
        validated = _inputs(schemas, tables, m, True)
        d = [dict(sorted(t.items())) for t in validated]
        agree = _agree(schemas, d, m, True)
        # Unsupported cells must be zero. Each path is a distinct supported cell.
        paths = list(_extensions(schemas, d, m)) if agree else []
        if len(paths) > 128:
            raise Unknown('cell_limit')

        def solve(i, remaining):
            m.spend()
            if remaining == 0:
                return 1
            if i == len(paths):
                return 0
            count = 0
            refs = tuple(zip(d, paths[i]))
            cap = min(t[r] for t, r in refs)
            for multiplicity in range(cap+1):
                for t, r in refs:
                    t[r] -= multiplicity
                count += solve(i+1, remaining-multiplicity)
                for t, r in refs:
                    t[r] += multiplicity
                if count >= 2:
                    return 2
            return count

        n = solve(0, sum(d[0].values())) if agree else 0
        return dict(status='checked', solutions=n, pairwise=agree, realizable=n > 0,
                    unique=n == 1, work=m.used)
    except Unknown as exc:
        return dict(status='unknown', reason=str(exc))
