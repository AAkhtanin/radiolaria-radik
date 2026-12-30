"""Independent teaching calculation. Python 3.10+, standard library only."""
from collections import Counter


def minimum(covered):
    prices = {"Rye+Y": 365 + 75 + 3, "Oak+Y": 425 + 75 + 3, "Oak+X": 425 + 75 + 3}
    if covered:
        prices["Rye+X"] = 365 + 75 + 3
    return {pair for pair in prices if prices[pair] == min(prices.values())}


def pack(n, density):
    mass = 60 * 210 * 297 * density + 110_000_000
    capacity = min(20, 11_600_000_000 // mass)
    boxes = (n + capacity - 1) // capacity
    last = 1 + (n - 1) % capacity
    kg = (n * mass + boxes * 400_000_000 + 999_999_999) // 1_000_000_000
    price = 10 * n + 7 + 5 * boxes + kg + 233 * (boxes > 8)
    return (capacity, boxes, last, kg, price)


def print_examples():
    left, right = minimum(False), minimum(True)
    assert left & right == {"Rye+Y"} and left != right
    print("75 | one minimum | Rye+Y in either world | 443")
    print("75 | every minimum | ask whether X covers Rye")
    print("Without coverage", sorted(left))
    print("With coverage   ", sorted(right))
    mismatch = 0
    cuts = Counter()
    limits = {}
    hidden = Counter()
    for n in range(1, 161):
        densities = range(130, 180)
        rows = [pack(n, g) for g in densities]
        for g, row in zip(densities, rows):
            if row[-1] <= 1530:
                limits[g] = n
        for a, b in zip(rows, rows[1:]):
            if a[-1] < b[-1]:
                cuts[(a[1] != b[1], a[3] != b[3])] += 1
        for c, b, t, kg, price in rows:
            mismatch += t != n % c
            assert (price <= 1530) == (n <= 115 or (n <= 139 and b <= 8))
        if 116 <= n <= 139:
            counts = Counter(r[1] for r in rows)
            answers = Counter(r[1] <= 8 for r in rows)
            for _, b, _, kg, price in rows:
                hidden[(answers[b <= 8] > counts[b]) - (answers[b <= 8] < counts[b])] += 1
        if n in (119, 120):
            mixed = {}
            for _, _, _, kg, price in rows:
                mixed.setdefault(kg, set()).add(price)
            conflicts = {k: sorted(v) for k, v in mixed.items() if min(v) <= 1530 < max(v)}
            assert conflicts == ({96: [1333, 1571]} if n == 119 else {})
            print(n, "books | conflicting quotes by billable kg", conflicts)
    assert cuts == {(True, False): 45, (False, True): 2264, (True, True): 195}
    assert limits == {g: next(v for top, v in (
        (142, 139), (152, 136), (164, 128), (177, 120), (179, 115)
    ) if g <= top) for g in densities}
    assert (pack(120, 178)[-1], pack(120, 179)[-1]) == (1582, 1583)
    print("2504 price cuts | 45 boxes, 2264 weight, 195 both | five density groups")
    assert mismatch == 466 and hidden == {1: 992, 0: 208}
    print("Gutenberg | 8000 combinations | 466 last-box control differences")
    print("Possible densities after a box threshold vs exact box count | 992 more, 208 equal")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    print_examples()
