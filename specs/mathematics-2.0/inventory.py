#!/usr/bin/env python3
"""Green M2.24 expression inventory · Python 3.11+ · standard library only.

From the specification directory, with REPO pointing to the release checkout,

    python3 inventory.py REPO . --write
    python3 inventory.py REPO .

The first command writes audit/expression_index.tsv. The second compares the
existing bytes without writing. Exit status 0 means an exact match or successful
write, 1 indicates a difference and 2 indicates invalid input. No release code
is imported or executed. The script uses no network or Git operations.

One row per .py file under source/green-m2.24/{mac,linux,owner}, including
helpers, reviews, tests, and byte-identical copies. The source pin hashes all
rows of "path TAB lowercase_sha256 LF" in repository-relative path order.
Hashes cover original file bytes. The links use the full release commit.

Each class records the distinct 1-based *starting* lines of AST nodes as
inclusive intervals. An empty field means no lines. Arithmetic includes binary
and augmented operators, unary +, - and ~, and the numeric call names below.
Comparisons include identity, membership and chained comparisons. Aggregates
include counts, ordering and logical reductions. Calls match by final name.
Classes may overlap. String or path operations, annotations and nonnumeric
comparisons may appear. Aliased calls, generated code, embedded SQL, programs
inside strings, packaged dependencies and non-Python files are outside this
syntactic analysis. The index makes no reachability or runtime claims.

The last range column subtracts the union of inclusive manifest source ranges
on the exact same repository path. Identical files on other paths retain their
own queues. A queued line invites review. Inclusion in a cited span alone
cannot prove a formula covers that operation.
"""

import argparse
import ast
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
from urllib.parse import quote


ROOT = Path("source/green-m2.24")
COMMIT = "00dfe1963f0b43af90467b33aebbb2e01491dbb9"
LINK = f"https://github.com/AAkhtanin/radiolaria-radik/blob/{COMMIT}/"
TREE_SHA256 = "f91726ede8c03b22ed4f249ee36335213a5e5f3645e684567609730df64dffe9"
MANIFEST = "MACHINE_MANIFEST_2_0_EXTENDED.json"
INDEX = "audit/expression_index.tsv"
ARITHMETIC = frozenset("""
    abs ceil comb divmod exp factorial floor gcd isqrt lcm log log2 log10
    perm pow quantize round sin sqrt to_integral_value trunc
""".split())
AGGREGATES = frozenset("""
    all any count fmean fsum len max mean median min prod pstdev pvariance
    quantiles reduce sort sorted stdev sum variance
""".split())


def classify(raw, path):
    arithmetic, comparisons, aggregates = set(), set(), set()
    tree = ast.parse(raw, filename=path, feature_version=(3, 11))
    for node in ast.walk(tree):
        if isinstance(node, (ast.BinOp, ast.AugAssign)) or (
            isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Invert))
        ):
            arithmetic.add(node.lineno)
        elif isinstance(node, ast.Compare):
            comparisons.add(node.lineno)
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
            if name in ARITHMETIC:
                arithmetic.add(node.lineno)
            if name in AGGREGATES:
                aggregates.add(node.lineno)
    return arithmetic, comparisons, aggregates


def compact(lines):
    intervals = []
    for n in sorted(lines):
        if intervals and n == intervals[-1][1] + 1:
            intervals[-1][1] = n
        else:
            intervals.append([n, n])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in intervals)


def citations(spec):
    manifest = json.loads((spec / MANIFEST).read_bytes())
    sources = manifest["sources"]
    if not isinstance(sources, dict):
        raise ValueError("Expected sources keyed by source ID")
    result = defaultdict(list)
    for key, src in sources.items():
        path, first, last = src["path"], src["first"], src["last"]
        if (not isinstance(path, str) or not path or PurePosixPath(path).is_absolute()
                or ".." in PurePosixPath(path).parts or PurePosixPath(path).as_posix() != path
                or type(first) is not int or type(last) is not int or not 1 <= first <= last):
            raise ValueError(f"Invalid source range for {key}")
        if path.endswith(".py"):
            result[path].append((first, last))
    return result


def render(repo, spec):
    refs = citations(spec)
    rows = ["path\tsha256\tarithmetic\tcomparisons\taggregates\tarithmetic_outside_formula_ranges\trelease_url"]
    paths = sorted(p.relative_to(repo).as_posix() for component in ("mac", "linux", "owner")
                   for p in (repo / ROOT / component).rglob("*.py") if p.is_file())
    pin = hashlib.sha256()
    parsed = {}
    for path in paths:
        raw = (repo / path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        pin.update(f"{path}\t{digest}\n".encode("utf-8"))
        if digest not in parsed:
            parsed[digest] = classify(raw, path)
        arithmetic, comparisons, aggregates = parsed[digest]
        pending = arithmetic.copy()
        if path in refs:
            count = len(raw.splitlines())
            for first, last in refs[path]:
                if last > count:
                    raise ValueError(f"Source range exceeds {path} at line {last}")
                pending.difference_update(range(first, last + 1))
        fields = map(compact, (arithmetic, comparisons, aggregates, pending))
        rows.append("\t".join((path, digest, *fields, LINK + quote(path))))
    if pin.hexdigest() != TREE_SHA256:
        raise ValueError("Python source paths or contents differ from the Green M2.24 release")
    return ("\n".join(rows) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description="Check the Green M2.24 expression index.")
    parser.add_argument("repo", type=Path, help="Repository root containing source/green-m2.24")
    parser.add_argument("spec", type=Path, help="Specification directory containing the manifest")
    parser.add_argument("--write", action="store_true", help="Regenerate the TSV")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11 or later is required")
    target = args.spec / INDEX
    try:
        data = render(args.repo, args.spec)
        if args.write:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        elif not target.is_file() or data != target.read_bytes():
            print(f"{INDEX} is missing or differs from the current inventory", file=sys.stderr)
            return 1
    except (OSError, ValueError, TypeError, KeyError, SyntaxError) as exc:
        parser.error(str(exc))
    label = "Wrote" if args.write else "Verified"
    print(f"{label} {INDEX} ({len(data.splitlines()) - 1} files, SHA-256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
