# The menu game stayed open while Green finished

The waiting controller read a real `QUEUED` task from Green's durable store. It kept the pizzeria game open through `RUNNING` and `COMPLETED`. The merchant confirmed the edit from that task's saved result. The independent customer discovered the new revision through DRS and fetched the signed menu directly from the pizzeria over mutually authenticated TLS 1.3. Pepperoni was unavailable and mushroom cost **14.25 GAME_EUR**.

| Observed in two separate local games | Completed task | Refused task |
| --- | --- | --- |
| States sampled after the initially empty store | QUEUED → RUNNING → COMPLETED | QUEUED → RUNNING → FAILED |
| Controlled role outcomes | Three completed responses | One HTTP 422 response to the Orchestrator |
| Proposal outcome | Merchant preview and confirmation produced one new signed revision | Controller stopped before transfer signing or preview |
| Signed menu revisions read by the customer | 1 and 2 | 1 only |

## How the result reached the customer

The Green child created and executed the task through its usual store, budget and native Work. Its role transport supplied local test responses. The bridge took the statement from the accepted Green result and signed a transfer explicitly marked `CONTROLLED`. The review linked the input, task, result and statement to that transfer, the approved preview and the body retrieved by the customer. Repeating the confirmation returned the existing receipt. Both cases together recorded four local role attempts, zero external model calls, one Green native Work operation and three menu native Work operations. Neither case created an order, debit or kitchen ticket.

To make the race observable, the test paused the Green child after its ordinary queue write until the controller read those exact bytes. The controller observed `QUEUED` in both games. `CLARIFICATION_REQUIRED` was outside the sampled states. The old live run's failing poll remains unidentified. [Earlier live wait failure](../network-pizzeria-live-publication-14r/)

## Why the original driver exited with an error

The positive case had already delivered revision 2 when a reporting helper used `zip(strict=True)` under system Python 3.9 and raised a TypeError. A corrected reporting invocation reconstructed the result from existing receipts and then ran the separate refusal case. The positive purchase-free scene and its publication were each executed once.

The connected offline control passed. It exercises the shared waiting logic using the local role transport, controlled transfer and simulated merchant. The archived live controller was unchanged. A provider-backed publication requires a reviewed live adapter bound to this control logic, current consent and an observed independent customer fetch from that live game. [XML evidence report](network-connected-wait.xml)
