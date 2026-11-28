# Is the first order ready?

The kitchen operator and the customer looked at the same pepperoni order in separate Green views. The operator had recorded **READY** while the customer's last verified observation still showed **PREPARING**. The customer learned that the order was ready when an explicit refresh returned the kitchen's signed record.

| Point in the game | Kitchen record for the first order | Last observation available to the customer |
| --- | --- | --- |
| Customer reads the first preparation update | PREPARING, event 1 | PREPARING, event 1 |
| Kitchen marks the pizza ready | READY, event 2 | PREPARING, event 1. Current readiness is unknown to the customer. |
| Customer refreshes | READY, event 2 | READY, event 2, verified for the same order and ticket |

Both events fell in the same wall-clock second. Event 2 cites event 1, and the first network read finished before the two views were captured. The next read started afterward. These observations establish the order of events. The private archive contains two English input documents captured at the middle row. Each describes only what its participant could know at that point. No model answered the question in this run.

## Who could change the status?

The active kitchen service had its own identity and store. It recorded simulated preparation under authority granted by the pizzeria's local Root. Each signed application record identifies the order, ticket, sequence and predecessor. Duplicate operator submissions returned the existing events. The customer's status exchange contained no payment evidence. A restarted kitchen service could read the outcome, and the closed history reader could display the observations. Neither had permission to advance preparation.

## What the game recorded

The first purchase was 13.50 GAME_EUR. A 39.25 draft was declined, and a separately confirmed second order cost 21.25. The second ticket was recovered after its acknowledgement was lost. Its preparation state remained **ACCEPTED** when the first order was **READY**. The bank posted two training debits totaling **34.75 GAME_EUR**, and the kitchen issued two tickets. This game retained the checkout and ticket recovery exercised in the previous run. [NETWORK-11 evidence](../network-second-order-11/)

There were seven native PURE menu Work operations, two bank executor commits and two ticket executor commits. Preparation added exactly two Root-approved application records and invoked zero new native progress executors. Four authenticated status reads returned four responses. Physical cooking, handover, delivery, real payments and external model calls each counted zero.

Five role stores shared a code kit on one Mac. The run established 32 mutually authenticated TLS 1.3 loopback connections. Isolated headless Chrome exercised the participant views. A fresh process reopened both orders on the same build, with 224 customer records unchanged, zero new business requests and zero new native Work. A separate read of the previous game's history preserved 200 records.

The XML identifies the evidence records, build, message scope and exact input documents for a subsequent live-model experiment. [Download the XML evidence summary](network-kitchen-progress.xml)
