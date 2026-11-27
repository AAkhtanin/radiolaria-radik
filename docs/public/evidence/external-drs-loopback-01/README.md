# A customer used a menu offer found through DRS on one Mac

In the private Green menu cockpit, **Start local menu exchange** launched the pizzeria, the customer and the discovery service (DRS) in three processes. Each had a separate Root, keys and local store. They exchanged messages through inherited local pipes. The discovery service exposed a signed pointer and permitted metadata. The customer obtained the addressed menu offer from the pizzeria, checked it locally and used the received price to save a draft.

| Menu revision | Price per pizza | Quantity | Saved draft |
| --- | ---: | ---: | ---: |
| 1 | EUR 12.00 | 2 | EUR 24.00 |
| 2 | EUR 15.00 | 2 | EUR 30.00 |

Each revision used one native Work invocation at the pizzeria to produce the offer and one at the customer to calculate the draft. Four invocations completed this route. Two earlier unsuccessful attempts used another three. Each saved draft identifies the exact offer body and customer Work result it consumed.

The customer also requested the superseded first offer for audit use. It received a signed refusal and zero offer bodies. The draft count stayed at two. This observation combines the audit-use condition with the superseded revision.

A fresh process read the two stored drafts and checked their material links with zero new dispatches or Work. All three exchange processes closed cleanly. Model calls, submitted orders and payments were all zero. The case used deterministic menu data on one machine. Cross-machine discovery and bank settlement remain separate milestones.

[Inspect the machine-readable trace](menu-exchange.xml) for the price inputs, units, recorded content identities, refusal and readback.
