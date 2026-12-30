# Research companion · Green M3.0 Preview 1

**What can one answer establish?** For two orders of 119 books, a printer can report the very same billable weight of 96 kg. One order costs €1,333 and the other €1,571. At a €1,530 limit a box question can settle the choice. Start with the [worked example](gutenberg/NOTE-EN.md), [numerical tables](gutenberg/README.md) or [Lean argument](gutenberg/lean/README.md).

[Preview guide](../../../green-m3-preview1/README.md) · [19 milestones](../../../green-m3-preview1/MILESTONES.md) · [64 records](../../../green-m3-preview1/EVIDENCE.md) · [Machine manifest](../../../green-m3-preview1/MACHINE_MANIFEST.json)

## Run the local checks

From this folder in a full repository checkout, use Python 3.11 or later with the standard library. The checks use a temporary directory for fixtures. They need no network, account, compiler or running application.

    python3 -ISB verify.py

The [verifier](verify.py) compares stored observations, checks source excerpts, recomputes numerical examples and runs the historical selector on synthetic inputs. It reads the recorded Lean reports and checks the identities of two earlier Rattle sources. It does not run a formal compiler, execute the WebAssembly module, repeat a live session or certify the desktop application. For the release guide and its separate XML and JSON checks, use [the Preview verifier](../../../green-m3-preview1/verify.py).

## What to inspect

| Stage | Material | Question or boundary |
|---|---|---|
| M0 | [Binding](reference/code/M0.BIND.txt) · [exercise](exercises/run.py) | Which earlier result belongs to this case? |
| M1 | [Tariff](reference/code/M1.TARIFF.txt) · [8,000 rows](gutenberg/tables/dell.tsv) | Which facts determine price? |
| M2 | [Join](reference/code/M2.JOIN.txt) · [computed examples](exercises/results.json) | Do pairwise matches imply a joint solution? |
| M3 | [Choice](reference/code/M3.CHOICE.txt) · [cost and depth](exercises/verify_cost_depth.py) | Which question should come first? |
| M4 | [Eligibility](reference/code/M4.ELIGIBLE.txt) · [reuse trials](selector/retention.json) | What still follows when a fact is withdrawn? |
| M5 | [Attempt](reference/code/M5.ATTEMPT.txt) · [stock](reference/code/M5.STOCK.txt) | Does a pending charge leave room for a new request? |
| M6 | [Pareto](reference/code/M6.PARETO.txt) · [risk](reference/code/M6.RISK.txt) | Are the surviving offers tied? |
| M7 | [Boundary](reference/code/M7.BOUNDARY.txt) · [worked inputs](exercises/README.md) | When can coverage change the recommendation? |
| M8 | [Selector](exercises/selector.py) · [support checks](exercises/verify_supports.py) | Does a single recommendation work in every row? |
| M9 | [Expiry](reference/code/M9.EXPIRY.txt) · [retained outcome](reference/code/M9.RETAIN.txt) | Can locally saved work still be applied? |
| ZH1 | [Eight Mac rows](tables/questions.tsv) · [claim](../../../green-m3-preview1/EVIDENCE.md#zh1-01) | P01 used three model calls. P02–P08 were local. Columns give row, A1 in cents, goal, two winner sets, decision, answer, requested field, mode and model calls. |
| ZH2 | [Packing source](gutenberg/Gutenberg.wat) · [four tables and checks](gutenberg/README.md) | The 505-byte text source is a historical output. Compare the independent numerical results and the intentional control. |
| ZH3 | [Three worlds](tables/minutes.json) · [claim](../../../green-m3-preview1/EVIDENCE.md#zh3-01) | The same total of 41 minutes can accompany different pending sets. This sample contains three observations only. |
| ZH4 | [Eight subsets](selector/retention.json) · [checker](selector/retention.py) | On the revised museum branch, keeping PM or PLM leaves just enough budget for moisture. Reacquisition is assumed permissible here. |
| D1 | [Named cases](selector/D1.json) · [grid check](selector/verify.py) · [separate connectivity lemma](gutenberg/lean/Connectivity.lean) | The selector uses one coordinate, 40 named cases and 10,530 grid checks with overlap. This differs from the [65,535-table study](../../../green-m3-preview1/EVIDENCE.md#d1-01). |
| D2 | [Reduced buyer observations](tables/receipt.tsv) · [claim](../../../green-m3-preview1/EVIDENCE.md#d2-01) | Compare first reopening in C0, C1 and C3. The same issuer receipt accompanied three local states. The table omits identities, receipt bytes and signatures. It checks the projection only. |
| D3 | [5,151 score pairs](tables/scores.tsv) · [penalty units](../../../green-m3-preview1/EVIDENCE.md#d3-01) · [risk price](../../../green-m3-preview1/EVIDENCE.md#d3-02) | A has base i/100 and penalty j/100. B has base (i−j)/100 and zero penalty. Equal rational differences can produce unequal machine scores. The fractional rule is hypothetical. |
| D4 | [Water case labels](tables/deadlines.tsv) · [claim](../../../green-m3-preview1/EVIDENCE.md#d4-01) | The 42 labels are a separate component comparison. They cannot reconstruct the four histories in the joint study. Water stays closed in ordinary Home. |
| P1 | [Home walkthrough](../../../green-m3-preview1/README.md) · [price check](../../../green-m3-preview1/example.py) | A fee of 51 can settle a choice that needs a question at 52. Real payments and orders are outside this lesson. |

## Reference boundaries

The [excerpt index](reference/README.md) connects 48 earlier M0–M9 records to numbered source lines. The release register adds 16 later records. The earlier definition revision is `9accd8836f8a123869fb264a102d27665a470ffd`. The 102-file staging collection was checked at `0ae6c7148df80a1cabd5dd8b9a44968fba4177b9`. The [ten exercises](exercises/README.md) include the corrected alignment of projection columns. These identifiers describe historical snapshots. The Preview tag supplies the published material.

For each earlier record, the companion checks the title, statement, formula, counterexample, preconditions, limit, scope and stage against the current register in that order. The digest covers a compact ASCII-escaped JSON array. Module hashes are historical identifiers. Excerpts carry separate hashes for the actual bytes here. The [chapter counts](tables/chapters.csv) cover 96 changesets and 369 path changes in the rc2 study. They do not describe the public Git history.

## Formal examples and limits

- **Lean.** The [packing and price checks](gutenberg/lean/README.md) include two compiler transcripts. [Connectivity](gutenberg/lean/Connectivity.lean) gives a separate criterion for transferring a Boolean answer between observations. It does not prove the entire selector or the D1 enumeration. [Source digests](gutenberg/lean/SOURCES.sha256) cover three modules and five deliberately false controls. The latter are expected to fail.
- **Rattle and AnTT.** Follow the existing [two reports](../../rattle-r6/example/minimal/src/lib.rt) and [four attempts and one write](../../rattle-r6/attempt/src/lib.rt) examples. Inspect the [report proof](../../rattle-r6/example/minimal/proofs/Lib.antt), [attempt proof](../../rattle-r6/attempt/proofs/Lib.antt) and [historical replay guide](../../rattle-r6/README.md). These models belong to the earlier Green M2.24 investigation. Their recorded proofs illustrate ownership of evidence and cannot establish M3 application correctness.

Return to [Preview 1](../../../green-m3-preview1/README.md).
