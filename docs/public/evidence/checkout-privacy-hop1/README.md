# One payment statement, two equally priced orders

Two separate orders, O1 and O2, requested the same two pizzas for 24 GAME_EUR. Only O1 was paid. The kitchen checked the bank's genuine signed merchant statement P1 against O2 before it had accepted O1. The signature verified, but the order binding failed. The kitchen issued zero tickets for O2. It then accepted the original P1 for O1 and issued one ticket.

| Observation | Where it was checked | Outcome |
| --- | --- | --- |
| Confirm O1 in Green | Browser checkout and local bank ledger | The bank recorded one game debit. Its reply was lost after the commit. |
| Retrieve the bank outcome after restart | Green reconciliation and independent record comparison | The original merchant statement was recovered with identical bytes. The detailed statement followed the private bank/customer path. |
| Present O1's P1 for O2 | Kitchen's ordinary receiver with an independently admitted O2 | Order mismatch, zero executor starts, zero tickets and zero bank orders for O2. This receiver control took place before the valid handoff. |
| Deliver O1 with that same P1, then lose the kitchen reply | Kitchen executor, Green reconciliation and independent record comparison | One executor start and one durable ticket. After the kitchen restarted, the customer recovered its original receipt. |
| Confirm a separate O3 for 30 GAME_EUR | Green checkout | The merchant saw a generic decline. No O3 ticket was issued. |
| Enter an incorrect synthetic challenge | Separate input check against an empty ledger | Zero debits. This check exercised the input component. |

In Green the customer saw an unknown bank outcome, then confirmed payment with kitchen acceptance still unknown, and finally the recovered ticket. Reopening the saved history added zero Work, authority, debits or tickets. Across the ordinary Green run there were four native Work results, one game debit and one kitchen ticket. A separate successful controlled run produced the same counts. An earlier controlled run committed its effects and then failed during reporting. Its failure is retained. Model calls, real payments and real orders were zero.

The merchant and kitchen received the dedicated merchant statement. The browser captions omitted the balance and detailed refusal reason. The passive trace reader checked the recorded statements and ticket and detected a modified copy. The signatures are for this conformance test. Establishing the issuer's identity requires a separately trusted key. Debit and executor counts come from independent local ledger observations.

This closes the first four checkout controls. The next four cover the model-facing messages at successive points in the exchange, comparison across different private inputs, closed history and portable evidence. The earlier cross-world regression remains evidence for WORLD-04. A new-profile cross-world result and cross-computer checkout remain open. [Machine-readable results](checkout-hop1.xml)
