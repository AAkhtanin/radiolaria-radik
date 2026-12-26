# What each result establishes

[Overview](README.md) · [Milestones](MILESTONES.md) · [Reproduction guide](example/README_EN.md)

| Question | Evidence | What you can do here |
| --- | --- | --- |
| [Which case?](#which-case) | Two recorded compiler runs of one small library | Recompile the example with your own prepared tools, or check the arithmetic in Python. |
| [Which attempt?](#which-attempt) | One separate recorded compiler series | Follow the four-step trace and test an independent Python illustration. |
| [What did the reader see?](#reader-order) | Six controlled event orders on Green and a laboratory reader | Recalculate the six orders and inspect the released code. |
| [What is available now?](#shared-account) | Two application histories with the same local record | Check the argument from indistinguishable observations. |

## Which case

Each input report holds an acceptance bit and a write count. At entry Alpha has `(true, 0)` and Beta has `(true, 1)`. Both start in mode 2, pending. A write advances a pending case to mode 3, closed, and clears its remaining copies.

| Assignment | Alpha result | Beta result | Sum of mode codes |
| --- | --- | --- | ---: |
| Original | Pending, keeps Alpha’s copies | Closed, zero copies | 5 |
| Swapped | Closed, zero copies | Pending, keeps Beta’s copies | 5 |

The sum counts mode codes. It has no monetary meaning. The contract also checks the sum of remaining copies **when the two initial counts agree**. That condition survives the swap too. [The Python projection](check.py) enumerates all 65,536 pairs of byte-sized copy counts. Every swapped pair closes the wrong case. Exactly 256 pairs start with equal counts.

The [caller](example/minimal/src/lib.rt) promises the exact pair of results. In both recorded runs the [deliberate swap](example/intentional-error.patch) left seven of eight goals sealed. The [only refusal](example/B.stderr) was `assign-returns-clause-attribution`. Restoring the line restored all eight. These runs used one compiler on one physical host through two local execution routes. The example assumes that valid reports arrive in the intended positions at entry.

**Inspect the proof inputs.** [Helper specification](example/minimal/specs/Lib.antt) · [Proof settings](example/minimal/proofs/Lib.antt) · [Pinned Rattle checkout](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) · [Read sealed answers](example/read_answers.py)

## Which attempt

One operation has already posted at its owner. The sequential model assumes the same reply remains available through two local rollbacks. In the separate component experiment, the test harness kept the copy outside the buyer’s store. A successful check supplies a witness, a value that identifies the verification just performed. The example labels below illustrate the four attempts.

| Presentation | Label | Local outcome | Witness on exit |
| --- | ---: | --- | ---: |
| First | 2 | Update matched, transaction rolled back | None |
| Second | 3 | Update matched, transaction rolled back | None |
| Third | 4 | Local commit | 4 |
| Fourth | 5 | Case already closed, no update | None |

In the separate Rattle model, the third attempt made the only local commit. We deliberately made it cite the second attempt’s discarded witness. The final record still looked closed. One owner posting and one local commit still appeared in the model. For the counterexample in the diagnostic, the third check produced **4** and the write cited **3**. Only `replay-returns-clause-origin` failed. The recorded sequence was **9/9 → 8/9 → 9/9**.

This result relies on four strictly increasing positive byte labels. The replay fixes the case, request, body, issuer and deadline checks to true. It fixes the current-row input to true and supplies the transaction outcomes. The model computes whether the update matches. Generating fresh labels and establishing those inputs in a real application are separate obligations. The labels are model values. We did not observe numerical verification labels in Green.

[The Python illustration](check.py) also tries labels `1, 2, 2, 3`, deliberately outside the assumptions. When two attempts share a label the substitution becomes invisible to a value comparison. This directory includes the full compiler example for **case attribution**. For **attempt origin** it supplies the [original model, specification, patch, diagnostic excerpt and a Python illustration](attempt/README.md). The study ZIP contains the driver for scene 01. Research Lab publishes drivers for both scenes.

## Reader order

Let **R** mean signing the original receipt, **B** the owner committing it, **Q** the caller saving a status request, and **S** the owner reading the first snapshot. R precedes B and Q precedes S. That leaves six orders. In rows where S was empty, a later copy of the request obtained the receipt.

| Order | Visible at first S? | Released history reader on the eventual receipt | Laboratory reader |
| --- | --- | --- | --- |
| RBQS | Yes | Accepted | Accepted |
| RQBS | Yes | Accepted | Accepted |
| RQSB | No | Accepted | Accepted |
| QRBS | Yes | Rejected | Accepted |
| QRSB | No | Rejected | Accepted |
| QSRB | No | Rejected | Accepted |

**QRBS** isolates the disagreement in one delivery. The caller asks, the owner signs and commits, then the owner reads the committed receipt. Home can close the case. The [released history reader](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/receipt_history.py#L63-L64) also requires the original signature to predate or coincide with the request.

The candidate bounds the original receipt and the request separately between preparation and the signed answer. It needs an independently retained expected reply destination and evidence that clocks are comparable. Reinstating the original reader brought the acceptance count back from six to three. The candidate remains a laboratory change. The Python check recomputes only the event orders and snapshot visibility.

## Shared account

At the time of a receipt the owner held 410 test units. In one history the account stayed there. In another a separate authorized debit of 100 left 310. The local case and its saved history were identical. A function reading only that case must return the same value in both histories, so it cannot always give the current balance. A new decision needs a fresh owner view and a check of unresolved local obligations.

### A fresh read has a boundary too

In two series of seven synthetic cases, the caller requested a fresh account view for an order of 350 GAME EUR. If another order had already spent 100, the caller saw 310 and stopped. If a separate spend outside the caller’s journal intervened after the read, the caller could release the command. The owner checked again at posting and refused 350. Its balance stayed at 310.

In a follow-up, the caller still counted 350 as unresolved. Three new views gave a local coverage figure of 310 − 350 = −40. A request for 10 stopped. The negative figure describes coverage of local commitments. The owner still held 310.

A [first-debit status check](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/print_order.py#L332-L348) currently requires the debit to appear in the statement before reading an absence response. A separate laboratory reader recorded a valid empty lookup while keeping the debit unresolved. In a controlled delayed-delivery test, the original command was still eligible, arrived once and posted once. A fresh lookup confirmed it. A final refusal needs its own rule for retiring the pending amount.

These are component observations and a laboratory proposal. The bundled Python check covers the small examples above. It does not execute the application.

### One logical tick, two observations

In a controlled first-debit test, the owner signed the receipt inside an uncommitted transaction. A different connection saw the earlier snapshot and answered NOT_FOUND. The transaction committed. Another read of the same request returned CONFIRMED at the same logical tick. The receipt signature itself was older than the empty lookup. Ordering by signature would discard useful evidence.

We presented the absence first. The released component refused it because it required a prior debit. That left the request open. Two laboratory variants recorded the absence and then rejected the confirmation because they had already closed the lookup. This regression belongs to the variants. A further proposal keeps the first observation and binds the timely confirmation to its original operation separately. In a separate laboratory test, reopening the component recovered a confirmation already saved locally, even after a failed exchange. Recovery before that first local save remains unresolved. We have yet to demonstrate a second delivery or automatic recovery through the ordinary Green M2.24 interface. A status read by itself grants no new action.

### Three views, one calculation

After a top-up and two controlled commitments, three retained owner views gave 444 − 360 = 434 − 350 = 84 − 0 = 84 in test units. Each view subtracts the issued obligations that have yet to appear in that view. An earlier 410-unit receipt and a later 310-unit balance are consistent. The inspected Mac card did not display 410. The controlled 350-unit attempt stopped at either the caller or the owner when only 310 remained.

A [separate finite check](finite/coverage.py) considers 30 possible orders with two postings, two later local acknowledgements and one statement. Ignoring both obligations after local acknowledgement overstates coverage in 14. Subtracting both forever understates it in 24. These intentionally faulty alternatives are teaching controls. Local coverage never authorizes spending by itself.

## Application boundary

These application observations come from selected Green M2.24 Mac client components with controlled data and clocks. In overlapping calls, a previously validated writer could still commit after the other writer rolled back. If the other writer committed first, the stale write failed. The deadline check runs during verification. It gives no guarantee about the instant a transaction commits.

The original comparison classified 100 matches, 7 mismatches, 21 scope boundaries, 2 unrun checks and 3 unobserved outcomes. The later experiments explain specific differences. The original comparison stands. A general proof connecting the whole application to the model remains open.

**Source anchors.** [Reply binding](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/operation_record.py#L31-L36) · [Deadline check](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/freight_refund.py#L350-L360) · [Conditional update](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/home_terms.py#L29-L34) · [Release source on GitLab](https://gitlab.com/radiolaria/radik/-/tree/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app)

**Related reading.** [Status recovery](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/docs/public/green-m2.24/history/10.md#L5-L20) · [Mathematical Appendix](https://github.com/AAkhtanin/radiolaria-radik/blob/2890ead042e97af9721eca3e30d863d78d2aa462/specs/mathematics-2.0/MATH_APPENDIX_2_0_EXTENDED.xml#L1716-L1724) · [Machine Manifest](https://github.com/AAkhtanin/radiolaria-radik/blob/2890ead042e97af9721eca3e30d863d78d2aa462/specs/mathematics-2.0/MACHINE_MANIFEST_2_0_EXTENDED.json#L4076-L4090)

## Which check remained live?

The test harness kept one reply outside the buyer’s store. The owner had posted once. Two local updates matched a row and rolled back before commit. The third call rechecked the reply and committed. The fourth found the case closed. The final task digest also matched a separate branch that succeeded on its first try. That digest alone cannot tell us how much work preceded the write.

In a separate controlled test, two calls validated the same reply against the same initial row. We paused the earlier call just before its update.

| Later call | Earlier call on resumption | Owner postings | Local commits |
| --- | --- | ---: | ---: |
| Matched one row and rolled back | Matched one row and committed | 1 | 1 |
| Matched one row and committed | Matched zero rows, returned `terms_superseded` | 1 | 1 |

A rule that always discards the earlier check when a later one starts would lose the first successful path. The second path also shows why validity at check time alone cannot guarantee a successful write.

These are two recorded component schedules. The [four-attempt model](attempt/README.md) checks witness selection in a sequential setting. Its proof does not cover concurrent schedules. The [conditional update](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/home_terms.py#L27-L34) checks the expected row. Agreement at that instant alone cannot rule out every intermediate change.

**Open question.** Across separately verified libraries, what should a producer expose so the caller can prove at commit time that a check still belongs to this case and this attempt, while the producer keeps its internal state private?

### From the schedules to the model

The [attempt driver](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/attempt/reproduce.py) and [recorded refusal](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/attempt/evidence/B-theorem.stderr) reproduce the sequential witness question. The [case example](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/case/reproduce.py) isolates attribution. Follow the [eight experiment records](MILESTONES.md#follow-the-eight-experiments) or the [Lab guide](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/REPRODUCE.md) for the exact compiler requirements. The overlapping component calls in the table above are a separate observation.
