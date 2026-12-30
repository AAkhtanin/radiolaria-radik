# Can you fit this order into eight boxes?

**Radiolaria · Green M3 · Gutenberg, 29 December 2026 · historical research**

Two orders for 119 books both weigh 96 billable kilograms. The first costs €1,333. The second costs €1,571. An extra box costs €5 and triggers a €233 surcharge. For a buyer with €1,530, asking for the kilogram count can leave the decision unresolved.

What can a buyer ask a printer without requiring the paper specification? We study one decision, whether the quote is within a known spending limit. Exact pricing is a different task.

## ZH2-01 · The computation

One architect response provided a WebAssembly text program for packing. A private Home experiment on a Mac checked the resulting 115-byte module before and after a restart. A separate Python calculation on a Dell under Ubuntu produced the same 8,000 rows. The reviewer assembled the restricted instruction sequence again and used V8 to check the outputs. The Dell calculation used neither the generated module nor a model. All three implement a shared specification.

The local client evaluates pricing and selects observations. The threshold questions studied here are a proposed extension. The original release candidate does not ship this experiment. Observed model calls and prices of printing services are different measurements. The service prices here are synthetic.

Let n be an integer from 1 to 160 and g an integer paper density from 130 to 179 g/m². All masses below use micrograms. The single-stack box has a height limit of 20 books, a 12 kg load limit including 400 g of packaging, and identical copies.

    m = 60 × 210 × 297 × g + 110,000,000
    c = min(20, floor(11,600,000,000 / m))
    b = ceil(n / c)
    t = 1 + ((n - 1) mod c)
    k = ceil((n × m + 400,000,000 × b) / 1,000,000,000)
    P = 10n + 7 + 5b + k + 233 × [b > 8]     (EUR)

Capacity c ranges from 14 to 19 here. The integer kilograms k are rounded once across the whole shipment. Four tables contain x and y separated by a tab, with x = 160(g − 130) + n and y = 16(20c + t) + b. The last box contains t books. A deliberately incorrect control uses n mod c instead, returning zero for a full box. This gives exactly 466 mismatches, the sum of floor(160 / c) over the 50 densities. The error was deliberately introduced in the control.

## ZH2-02 · A decision rule at €1,530

Assume n is known. The following rule is exact over the finite domain.

| Copies | Decision without knowing g |
|---|---|
| 1–115 | Accept the price. The maximum is €1,529. |
| 116–139 | Accept the price if and only if b ≤ 8. |
| 140–160 | Decline the price. The minimum is €1,534. |

“Accept” here means only that the price fits. It grants no permission to place an order.

For each fixed n in the middle band, both outcomes occur, so a constant answer cannot work. The one comparison b ≤ 8 is sufficient and has the fewest possible answer classes. More precisely, any sufficient observation must separate every affordable row from every unaffordable one. The comparison induces exactly this partition. The whole rule allows at most one question. Applying the box threshold without first checking n produces 103 errors.

A short derivation uses monotonicity in n and g. Increasing either cannot reduce b, k or P. At the low and high ends evaluate (115,179) and (140,130). In the middle band b ≤ 8 holds exactly when n ≤ 8c. The corner prices bound each rectangle.

| Copies | Last density with b ≤ 8 | Maximum accepted € | Minimum rejected € |
|---|---:|---:|---:|
| 116–120 | 177 | 1,343 | 1,539 |
| 121–128 | 164 | 1,423 | 1,587 |
| 129–136 | 152 | 1,503 | 1,667 |
| 137–139 | 142 | 1,530 | 1,747 |

Equivalently, the largest affordable run is max(115, min(139, 8c)). The exact interval of budgets yielding the same classification is [€1,530, €1,534). Orders (139,142) and (140,130) witness both endpoints.

## ZH2-03 · A shorter answer can preserve more possibilities

Count densities consistent with a single observed answer at a fixed known n. With no further side information, the threshold leaves strictly more candidates than the exact box count in 992 out of the 1,200 middle-band rows. The other 208 tie. For n = 127 and g = 165 the count “nine” leaves 13 densities, while “more than eight” leaves 15.

There are exactly three ambiguous (copies, billed kilograms) groups at €1,530. Each pair below straddles the tariff change.

| Copies | kg | Two densities | Two prices in EUR |
|---:|---:|---|---|
| 119 | 96 | 177, 178 | 1,333 and 1,571 |
| 127 | 96 | 164, 165 | 1,413 and 1,651 |
| 137 | 92 | 142, 143 | 1,509 and 1,747 |

For the other 21 conditional run sizes either exact observable resolves the decision. Among those 1,050 rows, weight uniquely determines g in 62 rows, box count in zero. These are finite counts with different denominators. They imply no distribution of customers or probability of disclosure.

## ZH2-04 · Generalization to any fixed budget under tariff A.1

For known n and any given budget, take the last affordable density d if there are both affordable and unaffordable orders. Such a cut exists because P is nondecreasing. At least one of b and k strictly increases from d to d + 1. Otherwise P could not increase. Pick any increasing coordinate u. Monotonicity implies u(g) ≤ u(d) exactly on the affordable side. Thus one binary threshold answer is sufficient whenever that question is permitted and the printer can answer truthfully. If all prices fall on one side, no question is required.

Exhaustive evaluation of 2,504 distinct nontrivial price cuts gives 45 box-only cuts, 2,264 kilogram-only cuts and 195 where both work. A cut is one adjacent *distinct price* boundary for one n. Every budget from the lower price inclusive to the next price exclusive produces the same partition. Budgets on constant regions below the minimum or at least the maximum require no observation.

**One bit can still identify the paper.** At 120 copies, “over €1,530” allows densities 178 and 179. Change the budget to €1,582 and “over” now identifies 179, because P(120,178) = €1,582 and P(120,179) = €1,583. At 111 of the 2,504 cuts, one side is a singleton. This disclosure is inherent in the exact decision if n, budget, tariff and domain are known. It cannot be remedied by merely changing the encoding of the answer.

The threshold selected by a buyer can itself convey information about the budget. Count separately the information in the request and in the response. This result says nothing about the cost or authorization of a particular question or the reliability of a supplier.

## ZH2-05 · Repeated observations

For the same paper and fixed budget €1,530, the entire vector of answers across the 160 runs partitions the 50 possible densities into five intervals. Their upper run limits are 139, 136, 128, 120 and 115 for densities 130–142, 143–152, 153–164, 165–177 and 178–179 respectively. The four queries at 116, 121, 129 and 137 already induce this partition. A different budget or additional observations can refine it.

## Reproduction and evidence levels

Run `python3 -ISB verify.py` from this directory with Python 3.10 or later. The checker reads four saved TSV files, recomputes packing and prices, and compares the baseline summary, the 160 runs, all 2,504 cuts, XML and JSON. No accounts or packages are required.

**Lean evidence for ZH2-02.** See [Gutenberg.lean](lean/Gutenberg.lean) and the unchanged [Packing.lean](lean/Packing.lean). The proof uses monotonicity in order size and density and reduces the middle band to four pairs of corner checks. The Dell logs cover Lean 4.33.1 and 4.37.1. The rule at €1,530, the exact cent interval preserving it, and the need for two distinct answer classes in every middle-band run are covered by the proof. It does not require a supplier to provide a particular interface or a buyer to contact anyone who already knows the answer.

The privacy counts, the threshold construction for arbitrary budgets, repeated-observation classes and the 103 errors of the unconditional shortcut are separate analyses. Neither the live client nor the generated WebAssembly was proved equivalent to the Lean definitions. See [formal scope and replay](lean/README.md).

## Additional component check

Run the [research verifier](../verify.py) to check the frozen selector. The test provides a precomputed binary field to the existing selector. There are 160 run sizes at €1,530 and 2,699 eligible threshold options across all cuts (195 cuts allow both coordinates). With permission granted and denied this makes 5,718 decisions. The selector reports KNOWN, ASK or UNRESOLVED as applicable, and never grants action authority. No question-generation feature or live integration is implied by this separate offline probe.
