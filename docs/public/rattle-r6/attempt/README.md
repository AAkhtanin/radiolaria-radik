# Which validation did the commit use?

**Recorded Rattle and AnTT experiment · Four attempts, one write**

Three attempts each validate the same saved response. The first two writes roll back. The third commits. A fourth presentation after close has no effect. Both versions of the model end with one local record and one upstream posting. Only one version uses the third validation to commit.

## Inspect the one-line change

In [src/lib.rt](src/lib.rt), `replay` keeps two tags for this experiment. The first comes from the rolled-back second call. The second comes from the current third call. The [patch](intentional-error.patch) changes one byte on line 54.

```diff
-    let used = pool.1;
+    let used = pool.0;
```

The third call still performs a fresh validation. The local contract of `finish` records which tag it received. The caller's postcondition on line 43 checks that the tag belongs to this call.

```text
ensures origin { result.2.2 ≡ three }
```

## Run the illustration

From this folder, use Python 3.11 or newer with its standard library.

```sh
python3 -ISB replay.py
```

```text
A   current=4  used=4  K=N=1  origin matches
B   current=4  used=3  K=N=1  origin mismatch
A'  current=4  used=4  K=N=1  origin matches
PASS  502 compatible tag combinations per variant. Python illustration only.
```

[replay.py](replay.py) checks the source and patch hashes, applies the change in memory, then reverses it. It reads the selector from each version and runs a Python translation of this trace. The expected mismatch in B is part of the test. The script leaves the files unchanged.

Tags are strictly increasing positive eight-bit values. The [diagnostic excerpt](diagnostic.txt) fixes the second and third tags at 3 and 4. The first can be 1 or 2 and the fourth can be 5 through 255. This gives 502 compatible inputs. The numbers 3 and 4 are tags, distinct from the presentation numbers 2 and 3.

## Recorded proof results

| Version | AnTT goals sealed | Functions sealed | Library theorem |
| --- | ---: | ---: | --- |
| A, current tag | 9/9 | 4/4 | sealed |
| B, stale tag | 8/9 | 3/4 | skipped |
| A′, restored | 9/9 | 4/4 | sealed |

The only refused goal was `replay-returns-clause-origin`. The rollback, commit and closed-case conditions still passed. The theorem step exited with code 1 in B and the typing step was skipped. The 34 output files from A and A′ were byte-identical in the recorded run.

These results come from a prior Rattle run. The Python illustration exercises a concrete family of inputs and makes no theorem claims. The original [specification](specs/Lib.antt) and [proof entry point](proofs/Lib.antt) accompany the source for review. We repeated the nine-goal experiment with our laboratory driver and BUILD.bazel. The separate Research Lab includes the [driver](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/attempt/reproduce.py), [BUILD.bazel](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/attempt/target/BUILD.bazel) and [run guide](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/REPRODUCE.md). The driver requires the recorded compiler binary. You can run the Python trace here and inspect the Rattle source, specification and proof entry point. For a complete Direct driver, see the [eight-goal case study](../example/README_EN.md).

## Scope

The state is `(D, H, K, N)`. D indicates an externally retained response. H is the live validation tag, with zero meaning none. K counts durable local records. N counts upstream postings. The initial state is `(true, 0, 0, 1)`. Rollback clears H and leaves D available.

This example assumes a single case, sequential calls, matching case, request, body and issuer, timely validation and a current row. Tags exist only in the model. The error was introduced deliberately. The example makes no claim about a deployed implementation, concurrent calls, unlimited retries or eventual completion.
