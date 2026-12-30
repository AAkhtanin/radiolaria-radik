"""Check selected published records. Use Python 3.11+ from a full repository checkout."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from tempfile import TemporaryDirectory
import csv
import hashlib
import json
import subprocess
import sys

if not (__debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    raise SystemExit("Use python3 -ISB verify.py")

root = Path(__file__).resolve().parent
docs = root.parents[2]
primary = docs / "green-m3-preview1"
rattle = docs / "public/rattle-r6"


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def read(path):
    return json.loads((root / path).read_bytes())


def table(name, sep="\t"):
    with (root / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))


def run(program, *args):
    p = root / program
    return subprocess.check_output([sys.executable, "-ISB", p, *args], cwd=p.parent, timeout=120)


def reference():
    rows = read(primary / "MACHINE_MANIFEST.json")["claims"]
    assert len(rows) == len({r["id"] for r in rows}) == 64
    old = {r["id"]: r for r in rows if r["stage"].startswith("M")}
    fields = "title statement formula counterexample preconditions limit scope stage".split()
    locations = table("reference/locations.tsv")
    assert len(old) == len(locations) == 48 and set(old) == {x["claim"] for x in locations}
    for x in locations:
        k = x["claim"]
        assert old[k]["revision"] == "9accd8836f8a123869fb264a102d27665a470ffd"
        a = json.dumps([old[k][f] for f in fields], ensure_ascii=True, separators=(",", ":"))
        assert hashlib.sha256(a.encode()).hexdigest() == x["claim_fields_sha256"], k
        sample = root / "reference/code" / (k + ".txt")
        assert sha(sample) == x["excerpt_sha256"], k
        first, line, last = (int(x[t]) for t in ("first", "line", "last"))
        assert first <= line <= last
        assert [int(v.split()[0]) for v in sample.read_text().splitlines()] == list(range(first, last + 1))
    counts = table("tables/chapters.csv", ",")
    assert len(counts) == 10 and sum(int(r["changesets"]) for r in counts) == 96
    assert sum(int(r["path_changes"]) for r in counts) == 369
    for row in counts:
        assert int(row["path_changes"]) == sum(int(row[k]) for k in "source excerpt summary experiment internal".split())
    results = json.loads(run("exercises/run.py"))
    assert results == read("exercises/results.json") and len(results) == 10
    assert all(s["claim"] in old and s["negative_rejected"] for s in results.values())
    assert json.loads(run("exercises/compare.py")) == read("exercises/comparison.json")
    print("M0–M9: 48 excerpt and claim matches, 10 finite exercises, selector comparison")


def packing():
    g = root / "gutenberg"
    assert sha(g / "Gutenberg.wat") == "47aa837c0a7f063b8dea1d72d3f318a4ba4fa6bac05c1aa9a579c4acbfb46a34"
    assert run("gutenberg/verify.py").startswith(b"PASS 8000 rows 2504 cuts")
    lean = g / "lean"
    pins = {name: h for h, name in (x.split("  ") for x in (lean / "SOURCES.sha256").read_text().splitlines())}
    assert len(pins) == 8 and all(sha(lean / k) == v for k, v in pins.items())
    print("ZH2: 8,000 rows, 2,504 cuts, 8 Lean source bindings and two saved Gutenberg transcripts")


def selector():
    with TemporaryDirectory() as tmp:
        place = Path(tmp)
        source = place / "joint/review_m3/reference/app/math8.py"
        source.parent.mkdir(parents=True)
        source.write_bytes((root / "exercises/selector.py").read_bytes())
        assert sha(source) == "6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98"
        assert json.loads(run("gutenberg/probe_green.py", source.parents[1])) == read("gutenberg/selector-probe.json")
        for name in ("retention.py", "retention.json", "verify.py", "D1.json", "d1_cases.py"):
            (place / name).write_bytes((root / "selector" / name).read_bytes())
        assert len(run(place / "retention.py").splitlines()) == 8
        a = json.loads(run(place / "verify.py", place, source))
        assert a["status"] == "PASS" and len(a["named"]["outputs"]) == 40
        assert a["grid"]["ordered_families"] == 585 and a["grid"]["closed_form_by_mode_match"]
        assert sum(read("selector/D1.json")["exhaustive_distinct_coordinates"].values()) == 10530
    print("ZH2, ZH4, D1: 5,718 selector decisions, 8 retained subsets, 40 named and 10,530 grid checks")


def observations():
    questions = [l.split("\t") for l in (root / "tables/questions.tsv").read_text().splitlines()]
    assert len(questions) == 8 and [r[0] for r in questions] == [f"P{i:02}" for i in range(1, 9)]
    for i, (_, price, goal, low, high, result, answer, question, mode, calls) in enumerate(questions):
        expected = "B" if int(price) > 146600 else "AB" if int(price) == 146600 else "A"
        assert low == expected and high == "B"
        known = low == high or goal == "ONE" and "B" in low
        assert (result, answer, question) == (("KNOWN", "B", "-") if known else ("ASK", "-", "A3"))
        assert (mode, calls) == (("LIVE", "3") if i == 0 else ("LOCAL", "0"))
    m = read("tables/minutes.json")
    assert [(m[k]["report"]["known_minutes"], m[k]["report"]["pending"], m[k]["recovery_B"])
            for k in ("base", "confirmed", "later")] == [
                (41, ["B", "D"], "UNCONFIRMED"), (41, ["D"], "CONFIRMED"), (46, ["D"], "CONFIRMED")]
    receipts = table("tables/receipt.tsv")
    assert len(receipts) == 16
    for i, status in enumerate(("UNKNOWN", "PENDING_USE", "PENDING_USE", "CONFIRMED")):
        rows = [x for x in receipts if x["branch"] == f"C{i}"]
        assert [x["phase"] for x in rows] == ["pre_exit", "first_reopen", "after_recovery", "second_reopen"]
        assert rows[1]["local_status"] == status
        for x in rows:
            assert int(x["held"]) + int(x["paid"]) == 2
        for x in rows[2:]:
            assert x["local_status"] == "CONFIRMED" and x["paid"] == "2"
            assert x["parent_commits"] == x["local_receipt_commits"] == "1"
            assert int(x["status_reads"]) == int(i == 0)
    water = table("tables/deadlines.tsv")
    cases = {x["id"]: x["result"] for x in water}
    assert len(cases) == len(water) == 42
    assert [cases["L" + str(i)] for i in (5, 6, 7, 8)] == ["READY_FOR_REVIEW"] * 3 + ["EXPIRED_OR_WRONG_REVISION"]
    assert cases["A104"] == "SNAPSHOT_ELIGIBLE" and cases["A105"] == "USE_EXPIRED"
    print("ZH1, ZH3, D2, D4: 8 decision rows, 3 minute outcomes, 16 receipt projections and 42 labels")


def scores():
    rows = table("tables/scores.tsv")
    grid = [(i, j) for i in range(101) for j in range(i + 1)]
    assert len(rows) == len(grid) == 5151
    comparison = Counter()
    for row, (i, j) in zip(rows, grid, strict=True):
        assert (int(row["i"]), int(row["j"])) == (i, j)
        b, p = Fraction(i, 100), Fraction(j, 100)
        assert Fraction(row["D_A"]) == Fraction(row["D_B"]) == Fraction(row["M_B"]) == b - p
        assert Fraction(row["M_A"]) == b * (1 - p)
        a, c = float(b) - float(p), float(b - p)
        assert float(row["actual_A"]) == a and float(row["actual_B"]) == c
        assert (a.hex(), c.hex()) == (row["A_hex"], row["B_hex"])
        assert row["AB"] == ("A" if a >= c else "B") and row["BA"] == ("B" if c >= a else "A")
        comparison[(a > c) - (a < c)] += 1
    assert comparison == {-1: 1380, 0: 2533, 1: 1238}
    print("D3: 5,151 exact ties, 2,533 retained in recorded machine scores")


def historical():
    assert sha(rattle / "example/minimal/src/lib.rt") == "86a29923a591141b010e235f4a7c17bcf4735034365f8ad34868c77d1b8f130c"
    assert sha(rattle / "attempt/src/lib.rt") == "3a3889d870ee6180425fb236921c45314fb4621a8b925881c6dbd279db020c87"
    print("Rattle: two archived caller sources matched. No formal compiler or application was run.")


if __name__ == "__main__":
    reference()
    packing()
    selector()
    observations()
    scores()
    historical()
