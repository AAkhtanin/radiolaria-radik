# A menu changed after checkout. What happened to the original ticket?

One customer bought a pepperoni pizza for **13.50 GAME_EUR**. The pizzeria then changed its menu twice. The customer's first ticket kept its original item, price and signed menu revision. The customer used the new prices to prepare a second order and declined the draft. The bank still held one debit and the kitchen still held one ticket.

| Signed menu | What the customer could see | What the customer did |
| --- | --- | --- |
| 1 | Pepperoni at 13.50 | Confirmed one pizza. The kitchen issued a ticket for revision 1. |
| 2 | Pepperoni unavailable, mushroom at 14.25, no drinks | Inspected the replacement and checked for drinks. |
| 3 | Mushroom at 14.75, lemonade at 3.25 | Drafted two pizzas (29.50) and three drinks (9.75), total **39.25**. Declined the draft. |

The draft carried its source revision and itemized quantities. It generated zero payment requests and zero submitted orders. Five further requests were refused, covering an unauthorized edit, a stale publication, a mismatched purchase confirmation, a superseded draft offer and an unavailable item.

## What ran

Five participants on one Mac shared one code kit and kept separate identities and stores. The customer looked up the pizzeria through DRS and fetched its signed menu directly. The run recorded 23 authenticated loopback TCP connections using TLS 1.3. An isolated headless Chrome session exercised the owner and customer forms. Additional checks used the local HTTP interfaces.

The accepted menu-change scene executed seven local native menu Work operations. The bank and kitchen each started one local executor for the confirmed purchase. The game made zero external model calls and zero real payments. The ticket records kitchen acceptance. Cooking and delivery were outside this scene. The earlier live customer explanation has its own evidence. [NETWORK-09 customer answers](../network-customer-live-09/)

## What survived restart

The original history reader rejected a nested receipt with `json_depth` after the live checkout had finished. A corrected reader ran in a fresh process against the same closed game. It reopened the exact original ticket and declined draft. All 158 customer records compared unchanged, and reading them added zero Work, debits or tickets. The original failure is preserved. The recorded checkout and the repaired read therefore have distinct build fingerprints. The independent review accepted that combined evidence.

The counted checkout belongs to the NETWORK-10 game. An earlier single-item margherita checkout used a separate regression game. The public XML identifies the observed builds, the scope of each count and the private evidence records used for the report. [Download the XML evidence summary](network-pizzeria-menu.xml)
