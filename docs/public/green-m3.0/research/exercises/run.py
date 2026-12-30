"""Ten finite, synthetic illustrations. No application calls or external data."""
from collections import Counter, defaultdict
from itertools import combinations, product
from math import prod
import json

if not __debug__:
    raise SystemExit("Run without optimization to keep every comparison active.")


def report(claim, actual, expected, wrong, result, negative):
    """Reject a specified wrong alternative through the same equality check."""
    def check(value):
        if value != expected:
            raise ValueError(claim)
    check(actual)
    try:
        check(wrong)
    except ValueError:
        return dict(claim=claim, result=result, negative=negative,
                    negative_rejected=True, values=actual)
    raise AssertionError("Control accepted for " + claim)


def projection():
    scope = ("settled", 1)

    def evaluate(compare_revision):
        calls = 0
        for allowed, target in [(False, scope), (True, ("settled", 2)),
                                (True, scope), (True, scope)]:
            if allowed and calls == 0 and (target == scope or not compare_revision):
                calls += 1
                first = target[1]
        return dict(calls=calls, revision=first)

    return report("M0.PROJECTION", evaluate(True), dict(calls=1, revision=1), evaluate(False),
                  "Only the first approved request for the bound revision is evaluated.",
                  "Ignoring revision admits revision 2 before the valid request.")


def pack(n, g):
    # All masses are in 1 / 10,000,000 kg units. Round up once per shipment.
    mass = 37422 * g + 1100000
    capacity = min(20, 116000000 // mass)
    full, tail = divmod(n - 1, capacity)
    boxes = full + 1
    kilos = (mass * n + 4000000 * boxes + 9999999) // 10000000
    code = 320 * capacity + 16 * (tail + 1) + boxes
    return boxes, kilos, code


def tariff(n, boxes, kilos, threshold=8):
    return 1000 * n + 700 + 500 * boxes + 100 * kilos + 23300 * (boxes > threshold)


def packing():
    for n, g in product(range(1, 161), range(130, 180)):
        b, k, encoded = pack(n, g)
        m = 37422 * g + 1100000
        size = max(x for x in range(1, 21) if x * m <= 116000000)
        assert (b - 1) * size < n <= b * size
        assert (k - 1) * 10000000 < m * n + 4000000 * b <= k * 10000000
        assert encoded == size * 320 + (n - (b - 1) * size) * 16 + b
        assert tariff(n, b, k) == 100 * (10 * n + 7 + 5 * b + k + (233 if b >= 9 else 0))

    def invoice(threshold):
        b, k, code = pack(139, 130)
        total = tariff(139, b, k, threshold)
        return [b, k, code, total, 153000 - total]
    return report("M1.TARIFF", invoice(8), [8, 87, 6184, 152400, 600], invoice(7),
                  "8,000 packing rows checked. For 139 copies at 130 g/m2, 8 boxes and 87 started kg cost 152400 cents.",
                  "A surcharge at eight boxes incorrectly exceeds the 153000-cent limit.")


def compatibility():
    equal = {(0, 0), (1, 1)}
    different = {(0, 1), (1, 0)}
    def agree(ab, bc, ac):
        return ({a for a, _ in ab} == {a for a, _ in ac}
                and {b for _, b in ab} == {b for b, _ in bc}
                and {c for _, c in bc} == {c for _, c in ac})

    assert agree({(0, 1)}, {(1, 0)}, {(0, 0)})
    assert not agree({(0, 0), (1, 0)}, {(0, 0)}, {(0, 0)})
    pairwise = agree(equal, equal, different)
    triples = [(a, b, c) for a, b, c in product((0, 1), repeat=3)
               if (a, b) in equal and (b, c) in equal and (a, c) in different]
    assert pairwise
    return report("M2.JOIN", [pairwise, bool(triples)], [True, False], [pairwise, pairwise],
                  "All three column comparisons agree, but no triple satisfies all relations.",
                  "Approving the full join on agreement of shared columns alone fails.")


def table():
    # Keep duplicate box/mass rows. Each density receives equal weight.
    for g in range(130, 180):
        b, k, _ = pack(30, g)
        yield b, k, tariff(30, b, k)


def choose(rows, ceiling, include_followups=True):
    rows = list(rows)
    labels = {row[2] <= ceiling for row in rows}
    assert labels == {True, False}
    options = []
    for i, fee in enumerate((1, 5)):
        groups = defaultdict(list)
        for row in rows:
            groups[row[i]].append(row[2] <= ceiling)
        mixed = sum(len(v) for v in groups.values() if len(set(v)) > 1)
        other = (5, 1)[i]
        worst = fee + other * bool(mixed)
        if worst <= 6:
            total = fee * len(rows) + (other * mixed if include_followups else 0)
            options.append((total, worst, i))
    return ("boxes", "started_kg")[min(options)[2]]


def question():
    def decisions(include):
        return [choose(table(), b, include) for b in (34099, 34100)]
    return report("M3.CHOICE", decisions(True), ["started_kg", "boxes"], decisions(False),
                  "30 copies, equal density weights. Ask started kg at 34099 cents and boxes at 34100.",
                  "Ignoring second questions incorrectly favors boxes at 34099 cents.")


def memory():
    def decide(bounds, ceiling):
        low, high = bounds
        return "yes" if high <= ceiling else "no" if low > ceiling else "open"
    def project(b):
        values = [t for boxes, _, t in table() if b is None or b == boxes]
        return [min(values), max(values)]
    saved = project(2)
    a = decide(saved, 34099)
    b = decide(saved, 34100)
    c = decide(project(None), 34100)
    return report("M4.CELL", [saved, a, b, c], [[33600, 34100], "open", "yes", "open"],
                  [saved, a, b, b],
                  "With two boxes, 34100 cents suffices. Withdrawing that fact reopens the question.",
                  "Reusing a cache entry after withdrawal incorrectly gives a definite answer.")


def ledger():
    def next_allowed(past, cap, check_pending):
        pending = sum(receipt is None for _, receipt in past)
        return (not check_pending or pending == 0) and sum(cost for cost, _ in past) + 5 <= cap
    def scenarios(check):
        return [next_allowed([(1, receipt)], cap, check)
                for receipt, cap in [(None, 6), (True, 6), (True, 5)]]
    return report("M5.ATTEMPT", scenarios(True), [False, True, False], scenarios(False),
                  "One pending unit blocks a second request costing five even under a six-unit cap.",
                  "Checking cost alone would admit another request before prior evidence arrives.")


def score(gains):
    return prod(max(1, g) for g in gains)


def winners(scores):
    return sorted(k for k, v in scores.items() if v == max(scores.values()))


def negotiation():
    actual = [score([110, 50, 60, 0, 0]),
              winners({"A": score([2, 6]), "B": score([3, 4])})]
    return report("M6.G4", actual, [330000, ["A", "B"]], [actual[0], actual[1][:1]],
                  "Rye+Y scores 330000. Equal products of 12 retain both leaders in a tie.",
                  "Choosing the first displayed optimum loses an equally valid leader.")


def offers(f, covers):
    # Gains ordered by buyer, Rye, Oak, Y, X. Purchase price plus search must fit.
    gains = {}
    for mill, price, margin in [("Rye", 365, 50), ("Oak", 425, 75)]:
        for bank, fee, expense in [("X", f, 2), ("Y", 75, 15)]:
            if (mill, bank) == ("Rye", "X") and not covers:
                continue
            if price + fee + 3 > 550:
                continue
            row = (550 - price - fee, margin if mill == "Rye" else 0,
                   margin if mill == "Oak" else 0, fee - expense if bank == "Y" else 0,
                   fee - expense if bank == "X" else 0)
            if min(row) >= 0:
                gains[mill + "+" + bank] = row
    front = {k: row for k, row in gains.items()
             if not any(row != other and all(x >= y for x, y in zip(other, row))
                        for other in gains.values())}
    return {k: score(v) for k, v in front.items()}


def sweep():
    ask = []
    edges = {}
    for f in range(2, 181):
        no, yes = offers(f, False), offers(f, True)
        ref = {"Rye+Y": 330000, "Oak+Y": 225000}
        if f <= 122:
            ref["Oak+X"] = (125 - f) * 75 * max(1, f - 2)
        assert no == ref
        assert yes == {**ref, "Rye+X": (185 - f) * 50 * max(1, f - 2)}
        if winners(yes) != winners(no):
            ask.append(f)
        if f in (51, 52, 135, 136):
            edges[str(f)] = yes["Rye+X"]
    actual = [ask, edges]
    expected = [list(range(52, 136)), {"51": 328300, "52": 332500, "135": 332500, "136": 328300}]
    entry = report("M7.BOUNDARY", actual, expected, [list(range(52, 181)), edges],
                   "Coverage changes G4 at 84 of 179 fees, exactly 52 through 135.",
                   "An ask-above-51 rule fails at 136. Only 5, 51, 52 and 75 are Home fees.")
    entry["values"] = dict(fees=179, completions=358, asks=len(ask), inclusive=[min(ask), max(ask)],
                           rye_x=edges, home_inputs=[5, 51, 52, 75])
    return entry


def intersection():
    cells = [set("AB"), set("BC"), set("AC")]
    pairwise = all(a & b for a, b in combinations(cells, 2))
    common = sorted(set.intersection(*cells))
    return report("M8.CELL", [pairwise, common], [True, []], [pairwise, ["B"]],
                  "All pairs overlap, yet there is no winner common to all three worlds.",
                  "B survives the first intersection but is absent in the third world.")


def expiry():
    deadline = 518400
    def trace(inclusive):
        rows = []
        for now in [deadline - 1, deadline, deadline + 1]:
            live = now <= deadline if inclusive else now < deadline
            rows.append(["CONFIRMED" if live else "HISTORICAL", 2, 0, 0])
        return rows
    expected = [["CONFIRMED", 2, 0, 0], ["HISTORICAL", 2, 0, 0], ["HISTORICAL", 2, 0, 0]]
    return report("M9.EXPIRY", trace(False), expected, trace(True),
                  "Local completion is possible one second before expiry. At and after expiry the receipt is historical.",
                  "An inclusive deadline would permit current use at the exact expiry instant.")


if __name__ == "__main__":
    checks = [projection, packing, compatibility, question, memory, ledger, negotiation,
              sweep, intersection, expiry]
    print(json.dumps({"M" + str(i): fn() for i, fn in enumerate(checks)}, sort_keys=True, indent=2))
