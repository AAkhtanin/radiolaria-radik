# Two correct reports, one wrong recipient

This directory is self-contained apart from a prepared Rattle checkout, your compiler and the runtime below. The only deliberate change swaps the reports at line 23 of [lib.rt](minimal/src/lib.rt). Both functions, the two call sites, the helper specification and the default tactic are included. See [the research question](NOTE_EN.md) and [the one-line patch](intentional-error.patch).

## Prerequisites

* A trusted local Git checkout of the Rattle source tree at commit **3237c1496bb7566637d2bacf51c67d8c984d4e56** with tree **9493ee9075eac51400db09d3dbdb5c37357a0a0f**. Set `CHECKOUT` to the root with the `rattle/`, `antt/` and `x86-model/` directories. Preserve exact source bytes and Linux line endings.
* Your trusted Linux x86-64 Rattle compiler ELF from that revision, indicated by `COMPILER`. No compiler is bundled. Run as an ordinary user in a prepared environment able to execute that ELF with its runtime. Use Git and Python 3.11+ with the standard library. Allow a few GiB of free space for each run on an executable filesystem.
* Start from this directory. Use a new output path outside both the checkout and the example. The driver checks the revision, the source inventory, the target inventory and patch bytes. It stages a local copy of the executable. It prepares the logic modules and core from source for each run. No project data, prebuilt core, server, network access, credentials or Bazel invocation is needed.

## Direct Linux run

~~~sh
CHECKOUT=/path/to/pinned-checkout
COMPILER=/path/to/trusted-rattle-elf
FRESH="$(mktemp -d)/run"
python3 -ISB reproduce.py "$CHECKOUT" "$COMPILER" "$FRESH"
python3 -ISB read_answers.py "$FRESH"
~~~

## Optional local Docker route

Use a separate fresh output path. Choose an already installed Linux image able to run the ELF. Provide its full local image ID, including the sha256 prefix. Use a Docker host with a numeric user and group ID. The driver turns off the network and image pulls, drops capabilities and mounts only a new output directory writable under the stage. Each compiler invocation starts its own container.

~~~sh
FRESH="$(mktemp -d)/run"
python3 -ISB reproduce.py "$CHECKOUT" "$COMPILER" "$FRESH" --docker "$IMAGE_ID"
python3 -ISB read_answers.py "$FRESH"
~~~

## What to check

The driver should finish with `PASS_R5_MINIMAL_A_B_A2`. It checks the process results, the single named failure in the diagnostic and equality of all restored outputs. Run the second command too. It reads the answer, function and link markers recorded in the compiler's AnTT format 98 headers and checks all eight goal names. It is a convenience reader. The proof checking happens during compilation.

| Phase | Sealed goals | Functions | Library | Target files in our run |
| --- | --- | --- | --- | --- |
| A | 8/8 | both sealed | sealed | 34 |
| B | 7/8 | receive sealed, assign skipped | skipped | 30 |
| A2 | 8/8 | both sealed | sealed | 34 |

In B the theorem process exits with code 1. The only refused answer is **assign-returns-clause-attribution**. The remaining seven include four call preconditions, receive's postcondition and both coarser checks. No theorem or typing product is exported for B. A build failure or a different refusal does not count. Inspect [our B output](B.stderr), your logs in `$FRESH/logs/` and the raw headers under each phase's `radik_r5.theorem.cache/`. The recorded argument arrays and stream digests are in `logs/report.json`.

The report contains an acceptance bit and a write count. Mode 2 is pending, mode 3 closed. With both copy counts zero, the correct result is ((2,0),(3,0)). Swapping the reports gives ((3,0),(2,0)). Both mode sums are five and both remaining-copy sums are zero. The conditional copy-count check only constrains equal initial copy counts.

We ran both routes on one Arm Mac with Docker, first with the host driving individual containers, then with Python, Git and all eleven invocations inside a fresh Linux container. Our compiler SHA-256 was `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. We have yet to test a separately built compiler or a second host. This single-library reduction assumes valid input reports and checks caller attribution. Storage, freshness across rollback and origin across libraries remain outside its scope.
