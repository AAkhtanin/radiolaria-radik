# ZH2-02 · How little information can decide affordability?

For a known run size n and unknown integer paper density g in 130–179 g/m² under tariff A.1, consider the decision “does the price fit?”. Unless specified otherwise, the order domain is 1–160 books. The rule chooses yes for n ≤ 115, no for n ≥ 140, and the answer to “at most eight boxes?” in between.

| Statement | Declaration in Gutenberg.lean |
|---|---|
| Monotonicity in both variables | orderMono, rectangle |
| Every positive order lies on one side of the price gap | gap |
| The €1,530 rule on the finite order domain | zh2_02 |
| Exact interval of valid limits on the grid, in integer cents | exactLimits |
| Two adjacent densities differ in outcome for each n from 116 to 139 | splitWitness |
| Characterization of sufficient observations at €1,530 | enoughIff |
| A sufficient observation separates the witness pair | mustDistinguish |
| The binary comparison suffices and both outcomes occur | oneBit |

The [packing model](Packing.lean) and [budget proof](Gutenberg.lean) use Lean core. The proof reasons about the tariff and the admitted domain. It assumes no additional information has already ruled out either outcome. It establishes the minimum number of distinct answer classes under those assumptions. It does not imply that the eight-box question is the unique wording, or that an answer is private.

## Recorded and fresh checks

1. Run `python3 -ISB check_records.py` to compare the five Lean sources to both saved logs, check all 34 dependency reports per version, and verify the three expected rejection diagnostics. This step does not run a compiler.
2. For a fresh replay, use an existing installation of Lean 4.33.1 or 4.37.1 in its standard elan directory. Run `python3 -ISB verify_zh2_02.py 4.33.1` or `python3 -ISB verify_zh2_02.py 4.37.1` from this directory. Without an argument the script checks both. It creates temporary build files in this folder. No packages are fetched.
3. The recorded [4.33.1](ZH2-02-4.33.1.txt) and [4.37.1](ZH2-02-4.37.1.txt) runs check 14 declarations in Packing plus 20 in Gutenberg per version. Ten dependency reports are empty and 24 list only propext. The original files are byte-for-byte copies from the Dell result.

The three negative targets drop the run bounds, replace “at most” by “fewer than”, and include 153400 cents as a valid ceiling. All three must fail by the false proposition diagnostic. An import failure is a failed test.

The origin and integrity of a saved transcript cannot be established by hashes alone. The replay command is provided so reviewers can check the proof independently. For full numerical context see [the English note](../NOTE-EN.md).
