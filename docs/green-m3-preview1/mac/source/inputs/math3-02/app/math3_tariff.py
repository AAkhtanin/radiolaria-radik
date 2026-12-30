"""Local, opt-in estimate diagnostics. The query boundary has no order or receipt."""
from time import perf_counter_ns
from types import MappingProxyType
from . import estimate_contract as c
from .public_documents import digest, raw, require

VIEWS = ('n', 'nb', 'nk', 'nbk')
RATES = dict(base=700, per_box=500, per_started_kg=100, above=8, supplement=23300)
ADDRESS = 'Exhibition Hall, 12 Gallery Lane, Zone A'
PROFILE = ('Gutenberg.A.1', 'estimate-only', 'training_EUR_cent', 'started_kg', '<=',
           1, 160, 130, 179, 1000, digest(RATES), digest(c.SPEC), c.REFERENCE, 'bounds.1')


def started_kg(dmg):
    """The buyer explicitly allows this projection of verified gross mass for k."""
    return -(-dmg // 10000000)


def enumerate_contract(trials):
    """Read the complete public exam, never the target order. Require every admitted code once."""
    if len(trials) < 8000:
        return None
    require(len(trials) == 8000, 'domain_size')
    plans = [None] * 8000
    for x, y, _ in trials:
        require(c.integer(x, 1, 8000) and c.integer(y, 1, 8000) and plans[x-1] is None, 'domain_code')
        plans[x-1] = y
    require(digest(plans) == c.REFERENCE and digest(c.SPEC) == PROFILE[11]
            and digest(RATES) == PROFILE[10], 'domain_origin')
    rows = []
    for x, y in enumerate(plans, 1):
        offset, count = divmod(x-1, 160)
        n = count+1
        facts = c.encode(n, 130+offset, c.PAPER, c.BOX)
        manifest = c.fields(c.project(facts, y))
        total = n * PROFILE[9] + c.cents(RATES, manifest)
        rows.append((n, manifest['places'], started_kg(manifest['total_gross_dmg']), total))
    return rows


def project(row, view):
    return tuple(row['nbk'.index(k)] for k in view)


def verify(rows, view, groups):
    """Check coverage and attained endpoints by scanning every legal row."""
    counts = {}
    low, high = set(), set()
    for row in rows:
        key = project(row, view)
        _, lo, hi = groups[key]
        require(lo <= row[-1] <= hi, 'failed_bound')
        counts[key] = counts.get(key, 0)+1
        if lo == row[-1]:
            low.add(key)
        if hi == row[-1]:
            high.add(key)
    require(len(rows) == 8000 and groups.keys() == low == high
            and all(counts[k] == cell[0] for k, cell in groups.items()), 'failed_coverage')


class _CheckedTable(tuple):
    """Only the local complete enumeration can construct the query input."""
    def __new__(cls, *args):
        raise TypeError('use build_map')


def build_map(trials, views, stats):
    """Fresh immutable tables per selected projection. No persisted cache or permission."""
    start = perf_counter_ns()
    require(views and all(v in VIEWS for v in views), 'projection')
    rows = enumerate_contract(trials)
    if rows is None:
        return None
    tables = {}
    for view in views:
        cells = {}
        for row in rows:
            key, t = project(row, view), row[-1]
            count, lo, hi = cells.get(key, (0, t, t))
            cells[key] = count+1, min(t, lo), max(t, hi)
        tables[view] = cells
    check = perf_counter_ns()
    for view, cells in tables.items():
        verify(rows, view, cells)
    end = perf_counter_ns()
    result = {}
    size = 0
    for view, cells in tables.items():
        data = [PROFILE, view, sorted(cells.items())]
        size += len(raw(data))
        result[view] = tuple.__new__(_CheckedTable, (PROFILE, view, digest(data), MappingProxyType(cells)))
    stats.update(domain=8000, classes=sum(map(len,tables.values())), encoded_bytes=size,
                 build_ns=check-start, verify_ns=end-check, seal_ns=perf_counter_ns()-end)
    return result


def answer(table, profile, view, visible, limit_minor, *, allowed):
    """Only a local verified table and the allowed values enter this pure comparison."""
    if allowed is not True:
        return 'restricted'
    if type(profile) is not tuple or profile != PROFILE or any(
            type(x) is not type(y) for x,y in zip(profile,PROFILE)):
        return 'profile_mismatch'
    if view not in VIEWS or type(visible) is not tuple or len(visible) != len(view):
        return 'invalid'
    if not c.integer(limit_minor, 1, 10**9) or any(type(x) is not int for x in visible):
        return 'invalid'
    if not all(c.integer(x, 1, dict(n=160,b=160,k=1920)[field])
               for field,x in zip(view,visible)):
        return 'outside'
    if table is None:
        return 'incomplete'
    if type(table) is not _CheckedTable:
        return 'invalid'
    scope, fields, _, groups = table
    if scope != profile or fields != view:
        return 'profile_mismatch'
    cell = groups.get(visible)
    if cell is None:
        return 'incompatible'
    _, lo, hi = cell
    if hi <= limit_minor:
        return 'yes'
    return 'no' if lo > limit_minor else 'ambiguous'


class Observer:
    """Bound by the screened local buyer harness. No Home command can enable it."""
    def __init__(self, view, *, owner, case, revision):
        require(view in VIEWS and owner and case and revision == 1, 'local_observation')
        self.view, self.context = view, (owner, case, revision)
        self.stats, self.records = {}, []

    def observe(self, table, visible, limit_minor):
        # The answer is derived before any reconciliation with the official quote.
        start = perf_counter_ns()
        status = answer(table, PROFILE, self.view, visible, limit_minor, allowed=True)
        self.stats['query_ns'] = perf_counter_ns()-start
        if status not in ('yes', 'no', 'ambiguous'):
            self.records.append(dict(status=status))
            return
        key = dict(profile=PROFILE[0], map_id=table[2], view=self.view, fields=visible,
                   limit_minor=limit_minor, operator=PROFILE[4], unit=PROFILE[2], purpose=PROFILE[1],
                   recipient='local_buyer', revision=self.context[2], mode='observe_only')
        self.records.append(dict(key, status=status, question_id=digest(key)))
