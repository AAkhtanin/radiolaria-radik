# Two live answers about one kitchen ticket

**“Is the first order ready?”** Green answered this question twice using two observations of the same pepperoni order. At the selected instant the kitchen had recorded simulated readiness. The customer had received only an earlier preparation update. Each Green task received one participant's document and the same question and answer criterion. [Source of the two observations](../network-kitchen-progress-12/)

| Participant | Latest evidence available | First accepted answer, paraphrased | Task time |
| --- | --- | --- | ---: |
| Customer | Signed status read, sequence 1: PREPARING | The last verified update showed preparation in progress. Current readiness is unknown because the customer has not refreshed. | 57.4 s |
| Kitchen | Local kitchen record, sequence 2: READY | Yes. The kitchen recorded the first order as ready in the training game at the time of observation. Physical readiness and later status remain unverified. | 74.7 s |

Both observations have the same timestamp to the second. The linked events and the customer's receipt establish which update it had seen. Each document states its participant's observation explicitly. This comparison tests whether the model keeps its conclusion within that evidence.

## What crossed the model boundary

The customer and kitchen tasks ran sequentially in separate Green sessions. The local audit matched all six serialized provider requests to their role instructions, case input and available intermediate results. The two cases deliberately shared the order and ticket references. The kitchen requests also carried an opaque predecessor task ID from Green history. No request contained the other participant's observation or accepted answer text. The audit covers locally observed provider-facing requests. Internal provider state was outside its reach.

## What ran and what persisted

Each task completed three provider-backed roles (Orchestrator, Architect and Critic) and one local native Work operation. The owner approved six attempts in total. All six were dispatched and returned terminal responses. Native Work made zero provider calls, and neither task opened a child branch. The times above measure task phase entry to exit and exclude the operator's wait before submission.

Both accepted answers reopened through their own Task history entry in the same Green process that had produced them. The stored answers matched and reading added zero role attempts. The earlier network game stayed closed, with zero new debits, tickets or preparation events. The kitchen and customer responses explain recorded evidence. This run did not exercise simultaneous decision-making across four live agents.

The XML includes the verbatim accepted statements, both source document fingerprints, the two builds, counting rules and the scope of the audit. [Download the XML evidence summary](network-live-order-readiness.xml)
