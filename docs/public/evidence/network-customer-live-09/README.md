# When can the customer say the kitchen received the order?

In NETWORK-09, the customer asked Green **“Has the kitchen received my order?”** twice about the same training checkout. The first answer was accepted before the later observation was imported. Each task received only its own customer-visible observation from the recorded NETWORK-08 exchange.

| Observation available to the customer | Accepted answer, paraphrased | Green submit to finish |
| --- | --- | ---: |
| Cutoff 2. Payment confirmed. Kitchen receipt unknown. | Payment is confirmed. There is too little evidence to say whether the kitchen received the order. | 52 s |
| Cutoff 3. The customer has received a kitchen acceptance status. | Yes. The acceptance confirms that the kitchen received the order. | 72 s |

Cooking and delivery remained unconfirmed in both answers. The durations are rounded displays for two individual tasks. They include processing in Green and do not measure payment or network latency.

### What ran

The customer was the domain participant using a live model. Each task completed three internal roles (Orchestrator, Architect and Critic) and one local native Work. Both proposals selected the short path. Across both tasks there were six real role attempts, six completions, two native Work executions, zero provider calls from native Work, and zero admitted child branches. The product ledger leaves the served model identity unknown.

NETWORK-09 consumed saved observations and created zero new payments or tickets. All six live model calls belonged to the customer. The earlier run records how the bank posted the training debit and how the kitchen issued the ticket. [NETWORK-08 checkout evidence](../drs-network-kitchen-08/)

### What was checked

Both answers reopened through **Task history → Read saved answer** in the same running process. The role-attempt count stayed at six, and the saved results and native Work records matched. No new dispatch or Work occurred. The session then closed with `EXITED`. Fresh-process answer recovery was outside this run.

The [XML evidence summary](network-customer-live.xml) contains the results, counting rules, provenance and scope for independent interpretation. Its source archive fingerprint identifies the reviewed private delivery. The archive itself and its private records are not part of this public summary.
