# What survives a smaller reply?

A receiver can decline a document yet learn from it. In the single-delivery profile, the caller expects request 9003. At observer state 61, it receives a rejected document signed at tick 60. Which document was it?

| Incoming request | Edge in the observer | Compatible posting counts | Can the case still close? |
| --- | --- | --- | --- |
| 9002 | 61 to 61 | 0 or 1 | No |
| 9003 | 61 to 73 | 1 | No |

The document classes in this fixture have already been checked. Comparing numbers alone would be inadequate in an open system.

## Follow the same histories

Across three profiles, 68 of 284 observer states have both possible posting counts. From 29 a path can reach closure. From another eight a path can establish posting even though closure is unreachable. From 31 every allowed continuation preserves uncertainty. These are possibilities, with no assumption of eventual message delivery.

We relabel only a rejected presentation. We keep the rest of the caller’s observation. After each change, we follow each visible prefix and collect the worlds still compatible with it. A baseline opportunity counts as preserved only when every corresponding history retains the possibility of learning without closing.

| Rejection observation | Original opportunities retained | Ambiguous states | States in the new observer |
| --- | ---: | ---: | ---: |
| Full observation | 8 | 68 | 284 |
| Verified match | 8 | 68 | 284 |
| Signature tick only | 6 | 73 | 290 |
| Generic refusal | 0 | 76 | 291 |

The time-only observer has **nine** learning-only states of its own. Only six of the original eight survive. The two lost opportunities are state 61 in the single and duplicate profiles. Counting the new states directly would answer a different question.

## All sixteen encodings

The four input classes in order are (20, other), (20, own), (60, other), (60, own). A four-character code is the truth table of one Boolean function. The caller receives one bit for this part of a rejection. Tables 0000 and 1111 are constant. Table 0011 distinguishes the two signature ticks. Table 0101 reports a verified match.

Exactly 0001, 0101, 1010 and 1110 preserve all eight opportunities. The first and last yield 71 ambiguous states. The middle two yield 68 and preserve the original collection of possible-world sets, compared separately per profile. Reversing the names of the two bit values leaves their information unchanged. Preserving that collection does not imply identical edge labels or counts. The full and match-only observers have 1,614 and 1,609 labeled edges respectively.

The enumeration is exhaustive for these four inputs and fixed side information. It establishes no unique coding scheme for general protocols. [Raw counts and lost state IDs](projections.json) · [Recalculation](observe.py).

## Case pairing and recovery budget

The same checker pairs 45 validation edges with 102 save edges. In all 4,590 ordered pairs, permuting the two reports changes which case closes. In 2,799 the unordered collection of result tuples survives. Filtering the full set by phase gives 1,629, then matching remaining copies gives 990, then matching delivery profile gives 414. Of those, 117 retain a spare copy on the wrong case. These are separate counts from the byte-pair check in the reduced example.

Let b be the allowance for additional presentations of a retained reply. The disabled model has 1,611 states and 12,036 edges. For positive integer b, the three sequential graphs together have 2,181 + 570b states and 16,281 + 4,314b edges. Closing the targets of a re-presentation under ordinary steps regenerates the same retained layer. This fixed point makes the increment constant. The first enabled budget adds two copies of the layer. Unlimited delivery merges budget layers and admits cycles.

From 33 of 54 distinct baseline rollback destinations, a retained document and one spare delivery give a path to close without another owner read. Extra slots allow additional work. One successful route does not imply that every route succeeds. [Layer check](layers.py) · [Results](layers.json).

## Reproduce from this directory

```sh
python3 -ISB observe.py
python3 -ISB layers.py .
python3 -ISB coverage.py
```

The fixture contains the R4 [transition certificate](r6/baseline/certificate.json) and [observer](automata.json), also used in R5, and the separate R6 lift records under model/. The scripts recheck the finite calculations using Python 3.11+ and the standard library. The top-level [verification command](../verify.py) compares the results to the shipped JSON. It does not run Green or a theorem prover.

[Read the derivation](RETENTION.md) or run `python3 -ISB check_retention.py` here to check the three groups of states and all sixteen codes directly.
