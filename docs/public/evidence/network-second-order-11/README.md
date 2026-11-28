# Two purchases and a missing kitchen reply

One customer placed two orders during the same local training game. The bank posted **34.75 GAME_EUR** across two debits. The kitchen issued two tickets. The customer recovered the second ticket after its acknowledgement was withheld and the kitchen process restarted.

| Customer decision | Signed menu | Price in GAME_EUR | Recorded outcome |
| --- | ---: | ---: | --- |
| Buy one pepperoni | 1 | 13.50 | The first purchase kept its original price, menu revision and ticket. |
| Decline two mushroom pizzas and three lemonades | 3 | 2 × 14.75 + 3 × 3.25 = 39.25 | The draft remained declined. Both ledgers still contained one transaction each. |
| Confirm one mushroom pizza and two lemonades | 3 | 1 × 14.75 + 2 × 3.25 = 21.25 | A fresh confirmation bound the new order to the selected cart. The bank posted one additional debit and the kitchen issued one additional ticket. |

The game enforced a 30.00 per-order limit. A separate attempt to confirm the 39.25 cart was refused. The system also refused an attempt to reuse the declined draft, a stale confirmation and altered quantities. The customer could inspect a draft without obtaining authority to spend.

## What the customer knew

Immediately after the second kitchen ticket was committed, the customer had received **two payment confirmations and one kitchen ticket**. Green displayed `KITCHEN_DELIVERY_UNKNOWN` for the second order. This status describes the missing kitchen acknowledgement. The kitchen already held the second ticket.

After the kitchen restarted, the customer requested reconciliation. It returned the original signed receipt for that order. The bank recorded two order submissions over the entire game. The kitchen recorded two acceptance requests and one reconciliation. Debit and ticket counts remained at two throughout reconciliation.

## What the run establishes

The two purchases, kitchen recovery and fresh-process history read used the same build. History showed both original tickets and the declined draft. All 200 public customer records retained their original bytes. Reading added zero business requests and zero native Work. A separate compatibility check reopened the earlier menu-change game and preserved its 158 customer records. [Earlier menu-change evidence](../network-pizzeria-menu-10/)

Five participants ran on one Mac with separate stores and identities. The run recorded 28 authenticated loopback TLS connections and used an isolated headless Chrome browser for the Green forms. Seven native PURE Work operations covered menu publication, consumption and cart calculation. Bank and kitchen each started two effect executors, counted separately. External model calls and real payments were both zero. A ticket establishes kitchen acceptance. Cooking, delivery and play across physical hosts remain outside this result. The earlier live customer-model exercise has a separate report. [NETWORK-09 live answers](../network-customer-live-09/)

The XML records each cart in integer minor units, both sides of the acknowledgement gap, operation counts and build provenance. [Download the XML evidence summary](network-second-order.xml)
