# One paid game order, one kitchen ticket

A customer in Green selected two margherita pizzas at 12 GAME_EUR each. During the Chrome run, the game bank posted the debit and the pizzeria issued a kitchen ticket. Each service withheld its first reply after committing its own record. The customer recovered both original receipts after the respective services restarted on their existing ledgers.

| What the customer did or saw in Green | What the ledgers showed |
| --- | --- |
| Opened the 24 GAME_EUR draft | Balance 30. No bank order, debit or ticket. |
| Confirmed the order and saw the bank outcome was unknown | One debit of 24. Balance 6. |
| Reconciled with the bank. Payment was confirmed while the kitchen outcome was still unknown to the customer. | One kitchen reservation, one ticket and three kitchen journal events were already present before kitchen reconciliation. |
| Reconciled with the restarted kitchen | The original signed merchant receipt identified the same ticket and the exact signed bank receipt. |
| Confirmed a separate order for 30 GAME_EUR | The bank refused it for insufficient funds. Balance stayed at 6. The kitchen issued zero tickets for this order. Its journal still held one reservation, one ticket and three events. |

The bank and kitchen commit independently. Seeing the bank receipt allows the customer to report payment. Seeing the merchant receipt allows it to report that the kitchen received the order. The ticket records that last event. Cooking, handover and delivery were outside this run.

## Evidence

The [XML record](kitchen-ticket.xml) identifies the browser run's two bank receipts, the merchant receipt and the recovered ticket. The hash of the paid bank receipt appears inside the signed merchant receipt. A fresh reader traced the orders and receipts through the customer records and inspected both ledgers. The database bytes and counters stayed unchanged during readback.

The browser run and a separate run with controlled customer confirmations used independent bank and kitchen ledgers. Each recorded four pure Work invocations, one native game-bank effect and one native kitchen effect. All seven child processes in each run closed, including the replacement bank and kitchen processes. The menu issuer stayed available during the kitchen restart.

The participants communicated on one Mac. Model calls, real payments and real orders were all zero. The recovery exercised service restarts following a durable commit. Power loss and operation across hosts remain untested here.
