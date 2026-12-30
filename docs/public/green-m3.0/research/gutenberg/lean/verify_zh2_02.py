"""Isolated local Lean builds and three exact expected rejection diagnostics."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
VERSIONS = ("4.33.1", "4.37.1")
PACKING = "04ccab51a2efc0cdcc6b7eace543e8ab8b4dbff02cf861d179dbdee72610d0c0"
ORIGINAL = ("capacitySpec capacityAnti ceilSpec boxesSpec filling billedSpec tariffMonotone "
            "plateau roundingDiffers surchargeStep").split()
SUPPLEMENT = "bookPos bookMono capacityPos penaltyMono".split()
CURRENT = ("orderMono rectangle descend ascend strips narrow adjacent partition densityBoundary "
           "gap zh2_02 centConversion extremal exactLimits splitWitness middleAnswer enoughIff "
           "mustDistinguish oneBit counterexamples").split()
WITHOUT = {"plateau", "roundingDiffers", "surchargeStep", "bookPos", "bookMono", "penaltyMono",
           "strips", "centConversion", "extremal", "counterexamples"}
NEGATIVE = {
    "RejectGlobal": "price 115 179 ≤ 1530 ↔ boxes 115 179 ≤ 8",
    "RejectStrict": "price 139 142 ≤ 1530 ↔ 139 ≤ 115 ∨ 139 ≤ 139 ∧ boxes 139 142 < 8",
    "RejectUpper": "price 140 130 * 100 ≤ 153400 ↔ Rule 140 130",
}


def need(condition, reason):
    if not condition:
        raise SystemExit(reason)


def reports(namespace, names):
    return [f"'{namespace}.{name}' " + ("does not depend on any axioms" if name in WITHOUT
                                      else "depends on axioms: [propext]") for name in names]


def build(v, work):
    tool = Path.home() / ".elan" / "toolchains" / ("leanprover--lean4---v" + v)
    binary = tool / "bin" / "lean"
    init = tool / "lib" / "lean" / "Init.olean"
    need(binary.is_file() and os.access(binary, os.X_OK) and init.is_file() and init.stat().st_size,
         "Missing local Lean or library " + v)

    def call(*args, status=0):
        print("$ bin/lean", *args)
        result = subprocess.run([binary, *args], cwd=work, stdin=subprocess.DEVNULL,
                                env={"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                                     "PATH": os.defpath, "LEAN_PATH": str(work)},
                                encoding="utf8", stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=90)
        print(result.stdout, end="")
        print("exit", result.returncode)
        need(result.returncode == status, "Unexpected compiler status")
        return result.stdout.splitlines()

    version = call("--version")
    need(len(version) == 1 and version[0].startswith(f"Lean (version {v},"), "Wrong version")
    print("SHA256", hashlib.sha256(binary.read_bytes()).hexdigest(), "bin/lean")
    print("SHA256", hashlib.sha256(init.read_bytes()).hexdigest(), "lib/lean/Init.olean")
    for name in ("Packing", "Gutenberg", *NEGATIVE):
        src = name + ".lean"
        contents = (ROOT / src).read_bytes()
        digest = hashlib.sha256(contents).hexdigest()
        print("SHA256", digest, src)
        if name == "Packing":
            need(digest == PACKING, "Unexpected Packing.lean")
        if name in ("Packing", "Gutenberg"):
            declared = re.findall(r"^theorem (\w+)", contents.decode(), re.M)
            expected = ORIGINAL + SUPPLEMENT if name == "Packing" else CURRENT
            need(sorted(declared) == sorted(expected), "Missing theorem report")
        (work / src).write_bytes(contents)
    for name, expected in [
        ("Packing", reports("Packing", ORIGINAL)),
        ("Gutenberg", reports("Packing", SUPPLEMENT) + reports("Gutenberg", CURRENT)),
    ]:
        artifact = name + ".olean"
        out = call("-o", artifact, name + ".lean")
        need(out == expected and (work / artifact).is_file() and (work / artifact).stat().st_size,
             "Unexpected axioms, output or artifact " + name)
    for name, formula in NEGATIVE.items():
        src = name + ".lean"
        rejection = [f"{src}:6:2: error: Tactic `decide` proved that the proposition",
                     "  " + formula, "is false"]
        need(call(src, status=1) == rejection, "Wrong reason for rejection " + name)
    print("ZH2_02_OK", v, "Packing", len(ORIGINAL) + len(SUPPLEMENT),
          "Gutenberg", len(CURRENT), "false_claims_rejected", len(NEGATIVE))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", nargs="?", choices=VERSIONS)
    version = parser.parse_args().version
    for chosen in (version,) if version else VERSIONS:
        with tempfile.TemporaryDirectory(prefix="zh2-02-", dir=ROOT) as directory:
            build(chosen, Path(directory))
