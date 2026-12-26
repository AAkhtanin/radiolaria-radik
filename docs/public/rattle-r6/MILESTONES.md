# From a missing reply to a misplaced report

[Overview](README.md) · [Evidence and scope](EVIDENCE.md) · [Run the example](example/README_EN.md)

The original problem was a lost reply. The owner of an operation may have committed it before the caller lost contact. On reopening, what can the caller safely display, and what may it do next?

| Stage | Question | What we learned | Method |
| --- | --- | --- | --- |
| R0 | Which system are we studying? | We pinned the [Green M2.24 Mac client](https://github.com/AAkhtanin/radiolaria-radik/tree/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app) and traced the operation through its participants. | Source review |
| R1 | Can the owner’s reply tell us what the caller saved? | The same signed reply can coexist with different local records. Two readers also disagreed about valid event orders. | Finite models and component experiments |
| R2 | Does the tool distinguish a valid contract from a false promise? | The program returned 42. Changing its promise to 43 led to rejection before execution. Restoring it returned 42 again. | Compiler control |
| R3 | What must each step preserve? | Four local obligations separate reopening, posting, accepting a reply and asking for status. | Small Rattle libraries and finite cross-checks |
| R4 | Does safe closure survive a longer history? | In the one-operation model, every admissible finite history preserves the evidence required for closure. | Induction in the specification, plus a separate comparison over 12,036 transitions |
| R5 | What if two cases progress together? | With independent resources, a joint history projects to two valid histories. A caller can still misroute the reports at the point of use. | Composition proof and a deliberate swap |
| R6 | Which model predictions occur in the application? | Selected recovery, reply and competing-write paths matched the predictions. Testing revealed a reader disagreement and a way to verify a retained reply again. | Controlled Green component runs and the [eight-goal reduction](example/README_EN.md) |
| R6 refinement | Which attempt actually saved the result? | After two rollbacks, the third attempt saved the result. A fourth attempt could no longer update the case. The owner had posted once. | Application experiments, finite exploration and a separate [nine-goal model](EVIDENCE.md#which-attempt) |

## From observation to a proposed client change

The same status request produced two valid replies with one timestamp. A transaction committed between snapshots. Two proposed changes would discard the later confirmation. [Read the component comparison](EVIDENCE.md#one-logical-tick-two-observations). Whether both replies reach a supported user path is under review.

A separate [observer experiment](finite/README.md) checks how compact feedback changes the ability to diagnose an outcome. Its binary encodings change what the observer can distinguish while leaving the underlying transition rules fixed.

## Four steps inside R3

| Step | Decision | What the controlled error exposed |
| --- | --- | --- |
| P2 · Reopen | Recover the local record | An extra command can be wrong even before it changes the balance. |
| P1 · Post | Keep a completed posting from being authorized again | The unwanted second permission is already observable before a second posting. |
| P3 · Accept | Match the reply to the intended request | Participants, amount and balance can agree while the request differs. |
| P4 · Ask | Read status without issuing another action | An empty read can leave different outcomes possible. |

## What changed in the model

In the original recovery model, losing a verification could leave the caller waiting for another reply. Green can retain the original document outside that attempt. Presenting it again allows a **new** verification.

| Additional presentations of a retained document | States | Transitions |
| --- | ---: | ---: |
| None | 1,611 | 12,036 |
| One | 2,751 | 20,595 |
| Two | 3,321 | 24,909 |
| Unlimited, modeled as a repeatable loop | 2,181 | 16,428 |

These are graph sizes for separate sequential models. The loop reuses states, so the unlimited model can have fewer states than a bounded model that tracks remaining presentations. Repeated rollbacks can consume more work while the number of owner postings stays fixed. This says nothing about the price of a computation or how soon recovery will succeed.

The R4 induction applies to its original transition rules. Extending that argument to the richer recovery model and proving the application implements it remain open. R5 likewise assumes independent resources. [Sharing an account changes what a single receipt can establish](EVIDENCE.md#shared-account).
