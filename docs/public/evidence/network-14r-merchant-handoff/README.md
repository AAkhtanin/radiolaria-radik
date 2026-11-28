# A merchant publishes a live Green proposal

In one local training game, the pizzeria used a live Green task to revise its menu. The merchant confirmed the exact preview. An independent customer discovered the pizzeria through DRS and verified signed menu revision 2. Pepperoni became unavailable and mushroom pizza was available at 14.25 GAME_EUR.

| Evidence | Recorded outcome |
| --- | --- |
| Green task | One submission. Orchestrator, Architect and Critic each returned one completed response. Zero HTTP retries. |
| Merchant decision | One signed proposal transfer. The original five-minute grant had 68 seconds left at preview readiness and 16 seconds left when the decision was recorded. |
| Publication | One new signed revision. The customer made two signed menu reads, first revision 1 and then revision 2. |
| Independent read | One second after the decision, the customer's receipt identified the same revision and body digest as the publisher's record. |
| Execution | Green ran one native Work operation. The menu flow ran two. Orders, debits and kitchen tickets each remained at zero. |

The menu body SHA-256 was `428ed27cbbfaaee8a76a10a838cb932a86bac362010eaff406ea5313bbb03219` on both sides. The [XML report](network-merchant-handoff.xml) records both receipt identifiers, the shared body digest, role counts, timings and the private archive fingerprint.

This closes live merchant publication for this case. The earlier live game expired at preview and its customer saw revision 1. A separate controlled game reached revision 2 with zero external model calls. The independent reviewer checked the retained records of the successful live game. All game processes closed and passive readback replayed zero operations.
