"""Two overlapping D1 series. Use python3 -ISB verify.py INPUT_DIR APP_MATH8_PY."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import combinations, product
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory


PINS = {
    "D1.json": "6026943452f1763620f0d0c546ec674a045342197778c8d0b5e0d3431ef9bac1",
    "d1_cases.py": "ae28df2572a0d03e3f526e046d82244c184d1d4a641b8b3eb3ab8b29b3abbfa9",
    "math8.py": "6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98",
}
HERE = Path(__file__).resolve().parent


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def pinned(path):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == PINS[path.name], "input_pin")
    return raw


def original_series(folder, selector):
    """Run the unchanged generator with an exact byte copy of the supplied selector."""
    with TemporaryDirectory(prefix="d1-", dir=HERE) as directory:
        base = Path(directory)
        for key in ("d1_cases.py", "D1.json"):
            (base/key).write_bytes(pinned(folder/key))
        app = base/"joint"/"review_m3"/"reference"/"app"
        app.mkdir(parents=True)
        (app/"math8.py").write_bytes(pinned(selector))
        with redirect_stdout(StringIO()):
            program = runpy.run_path(str(base/"d1_cases.py"))
        for key in ("d1_cases.py", "D1.json"):
            pinned(base/key)
        pinned(app/"math8.py")
        return program["payload"], program["instance"]


def universal_output(rows, mode):
    """Count admissible output tuples. Only a tuple valid in every row can close."""
    counts = Counter()
    for _, leaders in rows:
        if mode == "ALL" or not leaders:
            counts[tuple(leaders)] += 1  # The empty tuple represents refusal.
        else:
            for leader in leaders:
                counts[(leader,)] += 1
    return min((out for out, n in counts.items() if n == len(rows)), default=None)


def expected(k):
    rows, mode, credit = k["rows"], k["mode"], k["left"]
    price, = k["prices"]
    need(mode in ("ONE", "ALL") and all(len(v) == 1 for v, _ in rows), "outside_profile")

    def result(status, winners=(), worst=None):
        return {"status":status, "winners":list(winners), "index":0 if status=="ASK" else None,
                "cost":price if status=="ASK" else 0, "worst":worst}

    if not k["complete"]:
        return result("INCOMPLETE")
    if not rows:
        return result("CONFLICT")
    if k["states"] == 0:
        return result("INCOMPLETE")
    root = universal_output(rows, mode)
    if root is not None:
        return result("KNOWN" if root else "NO_ACTION", root, 0)
    # One coordinate. Testing it is useful only if every answer class can close.
    classes = defaultdict(list)
    for row in rows:
        classes[row[0][0]].append(row)
    need(k["states"] >= len(classes)+1, "outside_positive_state_profile")
    if price is None or any(universal_output(c, mode) is None for c in classes.values()):
        return result("UNRESOLVED")
    return result("ASK" if credit >= price else "LIMIT", worst=price)


def grid():
    # Ascending cardinality, then lexical order within each cardinality.
    options = [list(group) for n in range(4) for group in combinations("abc", n)]
    for n in range(4):
        for family in product(options, repeat=n):
            for mode, price, credit in product(("ONE", "ALL"), (None, 0, 2), (0, 1, 2)):
                yield {"mode":mode, "rows":[[[i], list(y)] for i,y in enumerate(family)],
                       "prices":[price], "left":credit, "states":8192, "complete":True}


class Tally:
    def __init__(self):
        self.histogram = Counter()
        self.modes = {"ONE":Counter(), "ALL":Counter()}
        self.states = Counter()
        self.sequence = sha256()

    def observe(self, decide, request):
        oracle = expected(request)
        frozen = canon(request)
        answer = decide(**request)
        need(frozen == canon(request), "request_changed")
        need(answer["permits_action"] is False, "authority")
        need(type(answer["states"]) is int and 0 <= answer["states"] <= request["states"],
             "state_bound")
        response = {k:v for k,v in answer.items() if k not in ("permits_action", "states")}
        need(canon(response) == canon(oracle), "independent_mismatch")
        status = response["status"]
        self.histogram[status] += 1
        self.modes[request["mode"]][status] += 1
        self.states[answer["states"]] += 1
        self.sequence.update(canon([request,answer]) + b"\n")
        return response, answer

    def result(self):
        return dict(matched=sum(self.histogram.values()), permits_action_true=0,
                    statuses=self.histogram, by_mode=self.modes,
                    visited_states_observed=self.states, sequence_sha256=self.sequence.hexdigest())


def closed_counts():
    """Independent count for every nonempty family and the empty relation."""
    counts = {}
    for mode in ("ONE", "ALL"):
        # ONE uses inclusion-exclusion on the three common-label events.
        # ALL requires one of seven identical nonempty sets in every row.
        known = sum(3*4**n - 3*2**n + 1 if mode == "ONE" else 7 for n in (1, 2, 3))
        empty = 3
        open_count = sum(8**n for n in (1, 2, 3)) - known - empty
        counts[mode] = dict(CONFLICT=9, NO_ACTION=9*empty, KNOWN=9*known,
                            UNRESOLVED=3*open_count, LIMIT=2*open_count, ASK=4*open_count)
    return counts


def main(folder, selector):
    need(selector.name == "math8.py", "supply_app_math8")
    pinned(selector)
    decide = runpy.run_path(str(selector))["decide"]
    supplied = json.loads(pinned(folder/"D1.json"))
    need(supplied["format"] == "D1-01" and supplied["expected_omits"] == "states", "fixture")
    regenerated, instance = original_series(folder, selector)
    need(canon(regenerated) == canon(supplied), "generator_mismatch")
    named, finite = Tally(), Tally()
    named_rows, index = {}, {}
    for c in supplied["cases"]:
        key = canon(c["request"])
        need(c["name"] not in named_rows and key not in index, "duplicate_named")
        result, full = named.observe(decide, c["request"])
        need(c["permits_action"] is False and canon(result)==canon(c["expected"]), "fixture_mismatch")
        index[key] = c["name"]
        named_rows[c["name"]] = full
    seen, overlap = set(), []
    for request in grid():
        generator_input = instance([y for _, y in request["rows"]], request["mode"],
                                   price=request["prices"][0], budget=request["left"])
        key = canon(request)
        need(canon(generator_input) == key and key not in seen, "grid_identity")
        seen.add(key)
        _, full = finite.observe(decide, request)
        if key in index:
            name = index[key]
            need(canon(named_rows[name]) == canon(full), "overlap_mismatch")
            overlap.append(name)
    need(canon(finite.histogram)==canon(supplied["exhaustive_distinct_coordinates"]), "grid_totals")
    need(canon(finite.modes) == canon(closed_counts()), "closed_form_mismatch")
    need((len(index), len(seen), len(overlap)) == (40, 10530, 24), "coverage")
    for key in ("D1.json", "d1_cases.py"):
        pinned(folder/key)
    pinned(selector)
    return dict(status="PASS", input_sha256=PINS, original_generator_payload_match=True,
                frozen_selector="The supplied app/math8.py was run directly in both independent checks.",
                comparison="All five expected fields and permits_action. State counts are recorded diagnostics.",
                named=dict(**named.result(), outputs=named_rows),
                grid=dict(**finite.result(), closed_form_by_mode_match=True, ordered_families=585, rows=[0,1,2,3], distinct_coordinates=True,
                          alphabet=["a","b","c"], prices=[None,0,2], budgets=[0,1,2]),
                intersection=dict(exact_requests=len(overlap), same_outputs=True,
                                  shared_names=sorted(overlap),
                                  named_only=sorted(set(named_rows)-set(overlap))),
                scope="Single coordinate. No actual observations, model calls, authority, or claims about Home.")


if __name__ == "__main__":
    need(len(sys.argv)==3 and __debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode
         and sys.flags.no_site, "usage_python3_-ISB_verify.py_INPUT_DIR_APP_MATH8_PY")
    print(json.dumps(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()),
                     sort_keys=True, indent=2, allow_nan=False, ensure_ascii=True))
