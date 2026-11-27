# Reading a closed game and placing an order in a new one

After Green restarted, a customer could open game A and see the original bank receipt, kitchen ticket and balance. A new game B started with its own funds and customer signing key. The two games ran on one Mac.

| Observation | Outcome |
| --- | --- |
| Confirm two pizzas for 24 GAME_EUR in A, then try a separate order for 30 | One debit, one ticket, closing balance 6. The second order was refused. |
| Close A, quit and relaunch Green, then choose **Open selected history** | The saved outcomes reopened. History produced zero orders, debits, tickets or native Work invocations. |
| Start B, before confirming its first draft | B's bank received the exact signed request previously accepted in A. Signature verification under B's current customer key returned `signature_invalid`. B retained its opening balance of 30, with zero orders, debits and tickets. |
| Confirm B's own 24 GAME_EUR order | One debit and one kitchen ticket appeared in B. A separate order for 30 was refused. B closed with 6. |
| Compare A's saved files after B | All 271 files matched their original lengths and SHA-256 digests. Both of A's ledgers retained their original bytes. |

The old-request check exercised the running B bank's receiver as a component during the browser run. The customer used Green for B's fresh confirmation. In a separate controlled run, the old request was still within its original time window when B rejected it. Each game used simulated funds. A kitchen ticket records receipt of an order.

The [XML record](game-worlds.xml) includes the digest of A's exact request bytes, separate browser outcomes for A and B, and aggregate counts for four worlds (two browser worlds and two controlled worlds). All owned processes closed. Model calls, real payments and real orders were zero.

The history reader handled completed games on the tested build. Recovery of an interrupted open game, history migration between builds and operation across hosts were outside this run.

Earlier reports trace the [menu offer and customer draft](../external-drs-loopback-01/), the [bank debit and receipt recovery](../drs-game-bank-02/), and the [kitchen ticket and merchant receipt](../drs-pizzeria-fulfillment-03/).
