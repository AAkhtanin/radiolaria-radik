# From a pizzeria proposal to a signed menu

**Green produced a usable menu edit; the live game ended at revision 1.** The merchant asked Green to replace sold-out pepperoni with an available vegetarian pizza at its listed price. The model-backed task returned an edit marking pepperoni unavailable and adding mushroom at **14.25 GAME_EUR**. The transfer reader stopped before that proposal reached the merchant's preview.

| Run | Proposal source | Mushroom unit price | Last signed menu the customer fetched |
| --- | --- | ---: | --- |
| Local control, original stock | Controlled input | 14.25 GAME_EUR | Revision 2, after one confirmed publication |
| Local control, updated price | Controlled input refreshed after a stock change | 14.60 GAME_EUR | Revision 2, after one confirmed publication |
| Live Green task | Accepted model-backed result | 14.25 GAME_EUR | Revision 1, baseline pepperoni at 13.50 GAME_EUR |

In each local game the customer discovered the pizzeria through DRS and fetched the signed menu from the publisher before and after the merchant confirmed the edit. Each game ran two local menu Work operations and made zero provider calls. Rejecting a proposal and altering a preview left the menu unchanged. When the stock price changed, the old preview could no longer authorize publication. Repeating an accepted confirmation returned its receipt and left the revision count unchanged.

## Where the live run stopped

Green used all three approved role attempts. Orchestrator, Architect and Critic each returned a completed response. One local Green Work operation completed. The task phase took 63.8 seconds. The game also ran one local menu Work to publish its baseline. The customer fetched that baseline once. No live preview was accepted, no revision 2 was signed and the customer received no revised menu. There were zero new orders, debits, kitchen tickets or preparation events.

The original transfer reader raised `pilot_state_canonical_bytes`. The writer terminated its public role receipts with a line feed; the reader expected a different byte representation. A prospective repair verified the exact writer-produced bytes against the saved live task. The passive check generated zero provider calls, transfer signatures and menu publications. The original game was already closed. Its delivered executable is the original build; the repair is supplied as a separate patch. Demonstrating a live proposal through confirmed publication and customer receipt still requires a run with reviewed code, current source data and current owner authority.

The English XML includes the exact public menu edits, observed counts by run and both build and repair fingerprints. [Download the XML evidence summary](network-pizzeria-live-proposal.xml)
