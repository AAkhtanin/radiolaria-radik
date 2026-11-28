# Has the kitchen received my order?

A customer pays for two pizzas. The bank commits the payment, the kitchen later commits a ticket, and each service loses its reply. Green can tell the customer that payment is confirmed while kitchen acceptance is still unknown. Only after the customer receives the kitchen's original ticket does Green report acceptance. The two checkout experiments used synthetic funds on one Mac. A local recorder observed the complete requests Green prepared for its model roles.

## Five-minute reading guide

| Time | What to follow | What the evidence shows |
| --- | --- | --- |
| 0-1 min | Follow the signed offer into the bank. | Two pizzas cost 24 GAME_EUR. The bank retained its detailed outcome on the private bank/customer path and issued a separate signed statement for the merchant. |
| 1-2 min | Compare two orders with identical terms. | The kitchen verified the genuine statement for paid order O1 and refused it for independent order O2 because the order identity differed. The same statement then produced one ticket for O1. |
| 2-3 min | Follow the customer's three observations below. | A commit visible in a private ledger can precede a confirmation visible to the customer. Recovery returned the original signed outcomes after restart. |
| 3-4 min | Inspect the recorder results. | Three roles at two observation points under two private configurations produced 12 full offline requests. The captured inputs carried the appropriate public alias and status. Three deliberately altered inputs were detected. |
| 4-5 min | Read controls 7 and 8 and the XML. | The same public outcomes survived the private fixture change. Each closed history could be read again without issuing a debit or ticket. The signed traces could be read after unpacking. |

| Customer observation | Payment | Kitchen | Green status task |
| --- | --- | --- | --- |
| Bank reply lost, before bank reconciliation | Unconfirmed | Request not sent | Customer observation recorded |
| Bank confirmation recovered, kitchen reply lost | Confirmed | Unknown | Unknown in the accepted result |
| Original kitchen ticket recovered | Confirmed | Accepted | Acceptance supported in the accepted result |

The archived AVF/Gate4 appendix illustrates route preferences using hypothetical scores. The kitchen's authority to act in this checkout came from its local admission decision and the bank statement bound to the order.

## Eight controls

| # | Check | Result and evidence scope |
| --- | --- | --- |
| 1 | Bank-only input | The bank validated the synthetic input on the purchase path. The isolated incorrect-challenge check produced zero debits in Hop 1 and is credited against the unchanged input component. |
| 2 | Receipt visibility | The merchant and kitchen used a signed statement bound to the public order. The detailed financial statement stayed on the private path. Independent local reads checked the ledger and the records received by each party. |
| 3 | Order applicability | The kitchen's ordinary receiver rejected O1's genuine statement for O2 before execution. O2 had zero dispatches, tickets and additional debits. |
| 4 | Recovery | In each final world, one O1 game debit and one kitchen ticket survived the two lost replies and service restarts. The separate O3 purchase for 30 GAME_EUR received a generic decline and zero tickets. |
| 5 | Customer knowledge | Each final world recorded all three observations above. Green accepted four status results across both worlds at the last two observation points. All four saved results reopened. |
| 6 | Model request boundary | Orchestrator, Architect and Critic each produced a full serialized request at each of the last two points in each world. The recorder checked all fields, including instructions, schemas and supplied history. It detected a forbidden nested field, a forbidden value inside an allowed string and a test marker in a key. External sends were zero. |
| 7 | Private variation | The pair used identical source and public policy, with different bank-only identity and funds. Checks covered discovery, grants, the resolver, merchant and kitchen messages and stores, customer views, model requests and public history. The normalized field structures and declared public business outcomes matched. Purchase success or decline remained visible. |
| 8 | History, world isolation and portable traces | Passive reading introduced zero new permissions, Work, debits or tickets. On the new profile, bank B rejected authority from world A. Readers for both signed traces passed on clean unpack and detected a changed copy. Earlier WORLD-04 history retained its original reader. |

The accepted Hop 2 pair recorded eight checkout native Work results, two simulated debits and two kitchen tickets across two independent worlds. The whole Hop 2 checkout record includes the earlier pair: four worlds, 14 checkout Work results, four simulated debits and three tickets. In the earlier B world, duplicate reporting during bank restart failed after the debit and before a kitchen ticket. The failure was preserved. The repair was checked with a fresh pair. The 12 offline role attempts are counted separately from checkout Work. External model calls, external authentication calls and real payments were zero.

This is a bounded comparison of specific fields, private markers and the routes exercised. Live model answer quality, TLS and cross-host checkout remain untested. The public signed statements let a reader check order bindings and ticket references using independently trusted test issuer keys. Financial counts were checked against private local ledgers. The figures here summarize those checks. [Machine-readable control matrix](checkout-privacy.xml) | [First checkout experiment](../checkout-privacy-hop1/) | [Separate TCP discovery experiment](../drs-network-discovery-05/)
