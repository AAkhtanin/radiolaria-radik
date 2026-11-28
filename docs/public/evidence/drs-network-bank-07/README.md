# One confirmed network order, one game debit

The customer confirmed two pizzas for 24 GAME_EUR in Chrome. The game bank recorded the debit and its signed merchant statement in one transaction. A deliberate connection cut immediately after the commit prevented the reply from reaching Green. The customer's screen showed `UNKNOWN_DELIVERY`. After the bank restarted, Green recovered the original statement.

## Follow the order

| Chrome action | What the customer observed | What the engineering record shows |
| --- | --- | --- |
| Discover | A draft for two pizzas at 12 GAME_EUR each | Green obtained a signed reference from DRS and fetched the offer directly from the pizzeria. Two native menu Work results linked the offer to the customer draft. The bank had zero orders and debits before confirmation. |
| Confirm | Delivery unknown | One confirmed bank POST reached the executor. The bank recorded one game debit and signed one statement for the order. Its reply was lost after commit. |
| Reconcile | The original signed merchant statement | The owner restarted the bank on its retained ledger and explicitly enrolled its fresh connection identity with read-only authority. Two read requests returned two authenticated confirmations, each carrying the same original statement bytes. |
| Quit | The cockpit closed | The four participants occupied four independent installations on one Mac. All five service process instances, including the two successive bank instances, closed. |

The bank that signed the statement and the bank process authenticating the later replies had different keys. Green displayed both roles. Across the run, nine mutually authenticated TLS 1.3 connections produced eighteen endpoint observations over loopback. The payment counts refer to one confirmed business POST, one executor start and one committed game debit. The two later read requests added zero debits.

## What was verified

- **Authority.** A changed order intent was refused before debit. In a separate bank receiver control, an informational menu grant and a read-only grant each failed to authorize a debit. That control recorded zero executor starts.
- **Privacy.** The network responses carried the order-bound merchant statement and public disposition. The private financial receipt stayed at the bank. An independent local reviewer checked the private bank ledger and executor evidence. The shared evidence omits that ledger, financial proof, private keys and their private digests. The project source and guide contain public constants for the synthetic input format.
- **Replay.** The regular reader verified the links from the signed offer and native return to the confirmed order and recovered statement. Three edited traces and one trace missing a native return were refused. Offline readback introduced zero new authority, network operations, native Work or debits. A clean unpack was verified separately.
- **Earlier failures.** One bootstrap rejected a build metadata field. An early visual run stopped during local setup before any customer Work or bank POST. Its shutdown also exposed an early-start cleanup issue. Those records were retained. The successful Chrome run used a fresh setup. The archive includes recorded UI observations. Its two observed screen images were shared separately.

The exercised recovery used one explicit bank restart and owner-approved re-enrollment. A customer crash, general reconnection and operation across physical hosts remain untested. Kitchen effects, external model and authentication calls, and real payments were zero. The signed merchant statement and its linkage can be checked from public evidence with the relevant trusted test issuer information. The financial counts come from the independent local ledger inspection.

[Machine-readable report](network-bank.xml) | [Previous menu discovery rehearsal](../drs-portable-peers-06/) | [Earlier checkout privacy controls](../checkout-privacy/)
