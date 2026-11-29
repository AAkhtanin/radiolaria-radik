# Two orders across four live Green sessions

In one attended training game on one Mac, the customer bought one pepperoni pizza. The pizzeria then changed its menu while the first kitchen ticket was still open. The customer later bought one mushroom pizza and two lemonades. Each order kept its own accepted menu revision, price, signed payment statement and kitchen ticket.

| Order | Accepted terms | What the customer could verify |
| --- | --- | --- |
| First | Revision 1. One pepperoni at 13.50 GAME_EUR. | The bank had posted the debit when its reply went missing. A read recovered the original signed statement. Later, a signed kitchen refresh moved the customer's last verified state from PREPARING to simulated READY. |
| Second | Revision 3. One mushroom at 14.75 and two lemonades at 3.25 each, totaling 21.25 GAME_EUR. | When the kitchen reply went missing, the customer agent reported that acceptance remained unknown. After a read returned the original ticket, the agent confirmed that the kitchen had acknowledged the order. |

The live game recorded two debits totaling **34.75 GAME_EUR**, two tickets, one bank reconciliation read and one kitchen reconciliation read. Reopening game history in a new process added zero debits and zero tickets. Five windows showed the four participants and a read-only DRS view. The participant services communicated over authenticated local connections.

**Who used the model.** The customer asked three questions. The bank, pizzeria and kitchen each asked one. Six tasks ran sequentially across four separate Green sessions, using 18 of 21 permitted role attempts. Each task completed one native Green Work operation. The game also recorded five menu Work operations, two bank executions and two kitchen executions. The tasks created zero native children. The two prior-task references in customer history identify earlier tasks. This run supplies no evidence of recursive execution or reuse of a prior native Work contribution (U4).

**What the customer missed.** The signed revision 2 listed mushroom at 14.25 and omitted lemonade. Revision 3 raised the mushroom price to 14.75 and listed lemonade at 3.25. The customer calculated the second order correctly and recognized that serving-size evidence was missing. It also said that whether lemonade was new remained uncertain. The two supplied revisions establish that it was newly listed. The XML preserves the original answer and the reviewer's finding.

The reviewer examined the 18 serialized role requests on the host. The public report supplies per-role audit status and evidence digests. Raw provider inputs and private financial evidence remain local. The XML distinguishes the controlled rehearsal from the attended live game. For the live answers and their original uncertainty statements, read the six `question` elements under `run mode="LIVE"`. [Download the original English XML.](network-integrated-live-game.xml)

Public XML SHA-256 `0153801fae5bc199b13b520107bf36ad02f532600cc252d08e6df8002b690005`. Private source archive SHA-256 `8f112d3c2288b3ae4f72191052f867e76ef73af493ec81a8c8de04c43d5d9fa4`.
