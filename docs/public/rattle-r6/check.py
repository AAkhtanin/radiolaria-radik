"""Offline consistency checks and small, independent Python projections.

Run with python3 -ISB check.py. No compiler, external program or network needed.
This script never runs code from the example and never writes files.
"""
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path

HERE = Path(__file__).resolve().parent / "example"
EXPECTED = {
    "B.stderr": "bd48bfb6d0f752cb0cfe8fe47c5658c363ac425ca70dc9e97c121a42ed23b58a",
    "NOTE_EN.md": "e30fc5319242fe8257aefaaa03526d2d98362880ab1376792047c6c1f9696358",
    "README_EN.md": "1d4477f1481cd6f21f095d3c13d6cf434288fa88674b1064fa0eae23382a618b",
    "intentional-error.patch": "1fb91f44c14f060a20ced8aa5b24c101fdc813e0d337b92b6ba3d4d9b95f0030",
    "minimal/BUILD.bazel": "eb1d5a6539ffc51575563676bf7a3a72749a3b78eb760e5db5e8a548bd70446a",
    "minimal/proofs/Lib.antt": "2424b0c1ff7beb7598c10cd1ad5c12ba502e3e56764f34bdae0fcb9377bf81a4",
    "minimal/specs/Lib.antt": "a1bd3e900404ff9eee8803862fb9b8343e796f2191cd8cf81aa684c14d22d6e5",
    "minimal/src/lib.rt": "86a29923a591141b010e235f4a7c17bcf4735034365f8ad34868c77d1b8f130c",
    "read_answers.py": "bfa49145e4fe04ec057042a2e91e1fdbb78829f38e0b781e9f5efd7bb7891416",
    "reproduce.py": "6a26dda5d1a92eede6955d36a18633b83d41a7ae5fb4b703b5fa582a6b48ea8b",
}


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL — {message}")


def check_example():
    inventory = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*") if p.is_file()}
    require(inventory == EXPECTED.keys(), "example file list changed")
    for name, digest in EXPECTED.items():
        path = HERE / name
        require(not path.is_symlink() and sha256(path.read_bytes()).hexdigest() == digest,
                f"example/{name} differs from the reference")
    source = (HERE / "minimal/src/lib.rt").read_bytes()
    patch = (HERE / "intentional-error.patch").read_bytes().splitlines()[3:]
    old, = [line[1:] for line in patch if line.startswith(b"-")]
    new, = [line[1:] for line in patch if line.startswith(b"+")]
    require(source.count(old) == 1 and new not in source, "patch context")
    mutant = source.replace(old, new)
    require(old.strip() == b"let chosen = (alpha, beta);" and
            new.strip() == b"let chosen = (beta, alpha);" and
            mutant.replace(new, old) == source, "swap and restore")
    diagnostic = (HERE / "B.stderr").read_text(encoding="utf-8")
    require("goal returns-clause-attribution," in diagnostic and
            "assign-ensures-attribution" in diagnostic, "recorded diagnostic")
    print("Example  | 10/10 file digests, reversible swap, recorded attribution refusal")


def route(copies, report):
    accepted, writes = report
    require(writes in (0, 1) and (not writes or accepted), "invalid report")
    return (3, 0) if writes else (2, copies)


def check_cases():
    validated, saved = (True, 0), (True, 1)
    wrong, equal_sums = 0, 0
    for ca, cb in product(range(256), repeat=2):
        expected = ((2, ca), (3, 0))
        require((route(ca, validated), route(cb, saved)) == expected, "correct route")
        left, right = route(ca, saved), route(cb, validated)
        wrong += (left, right) != expected
        require(left[0] + right[0] == 5, "mode sum")
        same = left[1] + right[1] == ca
        require(same == (ca == cb), "conditional remaining-copy sum")
        equal_sums += same
    require((wrong, equal_sums) == (65536, 256), "case projection totals")
    print("Cases    | 65,536 swaps close the wrong case, all keep mode sum 5")
    print("         | 256 equal initial counts also preserve the remaining-copy sum")


def replay(tags, stale):
    """One retained document, one prior posting, valid inputs, a current row."""
    closed = False
    previous = 0
    exits = []
    for attempt, tag in enumerate(tags, 1):
        live = tag if not closed else 0
        witness = previous if stale and attempt == 3 else live
        matched = not closed and witness != 0
        stored = matched and attempt >= 3
        closed = closed or stored
        exits.append((closed, matched, witness if stored else 0))
        previous = live  # Only the mutant is allowed to use this discarded label.
    return exits


def check_attempts():
    labels = (2, 3, 4, 5)  # Illustrative completion of the reported 4 versus 3.
    good = replay(labels, False)
    bad = replay(labels, True)
    require(good == [(False, True, 0)] * 2 + [(True, True, 4), (True, False, 0)],
            "live witness")
    require(bad == good[:2] + [(True, True, 3)] + good[3:], "stale witness")
    reused = (1, 2, 2, 3)  # Deliberately outside the ordered-label assumption.
    require(replay(reused, False) == replay(reused, True), "label reuse control")
    print("Attempts | Same local commit, witness 4 versus 3. Reused labels hide the swap.")


def check_orders():
    # A later copy of the query can succeed if the first snapshot was empty.
    orders = []
    for order in permutations("RBQS"):
        r, b, q, s = map(order.index, "RBQS")
        if r < b and q < s:
            orders.append(("".join(order), r < q, b < s))
    old = sorted(name for name, accepts, _ in orders if accepts)
    visible = sorted(name for name, _, seen in orders if seen)
    require(len(orders) == 6 and old == ["RBQS", "RQBS", "RQSB"], "old time order")
    require(visible == ["QRBS", "RBQS", "RQBS"], "visible at first snapshot")
    print("Orders   | 6 interleavings. QRBS has a visible receipt yet fails the old order test.")


if __name__ == "__main__":
    check_example()
    check_cases()
    check_attempts()
    check_orders()
    print("PASS — local checks only. No Rattle compilation or Green execution.")
