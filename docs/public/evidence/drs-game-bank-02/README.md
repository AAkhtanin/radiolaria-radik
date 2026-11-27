# Green game bank | Lost acknowledgement after a debit

On November 27, 2026, a customer confirmed a simulated pizzeria order for 24.00 GAME_EUR in Chrome. The bank committed the debit, then deliberately withheld the acknowledgement. The customer saw `UNKNOWN_DELIVERY`. After the bank restarted, the customer chose **Reconcile**. The bank returned the original signed receipt and the balance stayed at 6.00 GAME_EUR.

| Customer action | Bank evidence | Balance in GAME_EUR |
| --- | --- | ---: |
| Open a draft | Zero orders and zero debits before confirmation | 30.00 |
| Confirm 24.00 | Bank committed one debit and withheld the acknowledgement | 6.00 |
| Reconcile the original order | Original `POSTED` receipt recovered | 6.00 |
| Confirm a separate order for 30.00 | Signed `REFUSED` receipt for insufficient funds | 6.00 |

The customer and pizzeria both observed the two bank outcomes. The pizzeria recorded receipt observation only. Preparing or delivering an order remains a separate step. All roles used local processes on one Mac. GAME_EUR is game currency, with 100 minor units per unit.

### What was checked

- Fresh read-only inspection recovered the signed decisions. The ledger stayed byte-identical, with zero new orders, debits, or Work.
- Stopping a separate browser run at the draft left its opening balance intact. Reusing an order identifier with a changed amount or payee was refused in separate controls.
- The completed browser run recorded four pure Work invocations, one native bank effect and one game debit. A control run repeated the debit on its own fresh ledger. Across all runs there were zero model calls and zero real banking operations.
- The completed browser run took 103.77 seconds on the supervisor clock, including human and automation waits. The controlled run took 5.82 seconds. These timings describe the demonstration.

The tested recovery boundary was a bank process restart after commit on one host. Power loss, operation across separate machines, live banking, and merchant fulfillment remain outside this result.

The [machine-readable record](game-bank.xml) gives the two signed receipt hashes, their exact ledger values, and separate counters for each run. An evidence holder can hash the original receipt bytes and compare them with the values in the XML. The public record summarizes the private candidate.
