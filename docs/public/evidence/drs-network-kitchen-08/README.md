# The kitchen has a ticket. Does the customer know?

In Chrome, a Green customer confirmed two margherita pizzas for 24 GAME_EUR. The game bank committed one debit. The kitchen committed one ticket. Each service lost its reply immediately after its own commit. At one point the kitchen could read the ticket locally while the customer could confirm only payment. After recovery, the customer received the original signed kitchen receipt.

## Trace one order

| Step | Customer or receiver observation | Recorded effect |
| --- | --- | --- |
| Discover and confirm | Green obtained the menu via DRS and the pizzeria, showed the draft, and accepted one purchase confirmation. | Two native menu Work results. |
| Lose the bank reply | The bank committed the purchase before the reply was withheld. The customer saw an unknown bank outcome. | One business POST, one bank executor start and one game debit. |
| Recover payment | The owner enrolled the restarted bank as a read-only peer. Green received two authenticated read responses containing the same original merchant statement, P1. | Two reads, zero additional debits. |
| Check an independent order | Before accepting paid order O1, the kitchen's ordinary receiver checked genuine P1 against O2. O2 had independent intent, the same terms and current eligibility. Verification of the signature succeeded. Verification of the order binding failed. | Zero O2 reservations, executor starts or tickets. This receiver check created no second purchase. |
| Lose the kitchen reply | The kitchen accepted O1 with the same P1 and committed the ticket. Its reply was withheld. The customer had P1 and no ticket in its evidence. Chrome showed confirmed payment and unknown kitchen acceptance. | The kitchen owner's local view showed one ticket. |
| Recover the ticket | The restarted kitchen received read authority. Green authenticated the new peer, read the original receipt and checked the original issuer. A second read confirmed the same ticket. | One kitchen executor start and one ticket in total. Kitchen acceptance became known to the customer. |

The kitchen received two ACCEPT requests. One produced the O2 refusal. The response to the successful O1 acceptance was lost. Two later READ requests produced two ticket confirmations. The three received responses therefore comprise one refusal and two confirmations of a single ticket.

## What the evidence covers

Five distinct installations ran on one physical Mac. DRS, Green, the pizzeria, the bank and the kitchen used 13 mutually authenticated TLS 1.3 connections over loopback, with 26 endpoint observations. The kitchen and pizzeria had separate service identities and stores within the same logical Root. Bank and kitchen each restarted once under owner control. The original signing identities remained available for checking receipts. The restarted peers received read-only recovery authority.

Chrome observations cover discovery, confirmation, both reconciliation actions, the public event display and closure. The regular command-line reader reopened closed history. It accepted the intact trace and rejected seven altered or incomplete copies, including a false customer observation and an incorrectly bound lost kitchen request. Reading history created zero new authority, Work, debits or tickets. A clean unpack and the passive reader were checked after the archive was sealed. An independent local review checked the ledger and executor accounting. Private bank records, keys and current grants were excluded from the archive. Screenshots are not embedded.

Two earlier metadata or count-report preparation errors were retained, and neither required repeating a business effect. The ticket represents kitchen acceptance. Cooking, handover, delivery, a second customer, live model calls, real payments and operation across physical computers were outside this run. Customer-process crash recovery remains untested.

[Machine-readable record](network-kitchen.xml) | [Previous network bank experiment](../drs-network-bank-07/) | [Earlier checkout privacy controls](../checkout-privacy/)
