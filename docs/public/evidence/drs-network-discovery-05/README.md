# DRS menu discovery over local TCP

On 27 November 2026, a Green customer discovered a pizzeria, connected directly to its published endpoint, and calculated two drafts for the same two pizzas. When the pizzeria owner changed the unit price from 12 to 15 GAME_EUR, the next draft changed from 24 to 30 GAME_EUR. The experiment ran on one Mac.

## What happened in Chrome

| Step | Customer action in Green | Publisher action | Recorded result |
| --- | --- | --- | --- |
| First offer | Discover the current menu and calculate a draft | Serve revision 1 | 2 x 12 = 24 GAME_EUR |
| Price change | Keep the first draft | Publish revision 2 through the owner's separate control | Publication acknowledged |
| Second offer | Discover again and calculate a draft | Serve revision 2 | 2 x 15 = 30 GAME_EUR |
| Close | Quit the cockpit | End the run | All three owned processes reaped |

Discovery, the pizzeria, and the Green customer ran as three independent processes with separate stores. Discovery supplied a route. The customer retrieved the offer from the pizzeria over a direct loopback TCP connection. Each revision produced one publisher and one customer native Work result, for four in this browser run. Both drafts appeared in Chrome. The accessibility view took longer to show the second draft than the store took to record it. Reading the resulting state required no extra fetch.

## What the controls establish

An independent controlled run on the same final build also recorded four native Work results. Passive reads of both final runs produced no new Work or effects and restored no live authority. A separate final-build reader check accepted an intact copy and rejected five altered copies covering the draft, witness, native return, discovery record, and endpoint.

An earlier build exercised eleven boundary cases. It allowed a process to read and write its own file. It rejected ten disallowed operations, including access to another owner's store, unprovisioned network destinations, and peer attempts to change or stop the publisher. These are separate controls from the browser run.

The private record retains the initial ordering failure, a failed Green asset lookup at the file boundary, and a prior reader failure. Across five execution runs, including failed and earlier runs, the record contains fourteen native Work results. A separate reviewer accepted the final evidence.

## Scope

Both amounts were drafts in game currency. The measured run had zero provider calls, model calls, orders, payments, bank effects, and kitchen effects. The peers were provisioned by the owner. Cross-computer transfer, TLS confidentiality and the isolation of synthetic cardholder data from downstream recipients were outside this experiment.

The XML contains the recorded draft and Work identifiers, the build identity, and SHA-256 anchors. A reviewer with the private archive can hash its compressed bytes, then look up the XML's logical evidence paths in the archive's manifest and hash the corresponding uncompressed member bytes. These checks establish identity of the referenced records. [Machine-readable evidence](network-discovery.xml)

For the previous menu transport, kitchen ticket, and separate-world checks, see the earlier exhibits. [Menu exchange](../external-drs-loopback-01/README.md) | [Kitchen fulfillment](../drs-pizzeria-fulfillment-03/README.md) | [World lifecycle](../drs-world-lifecycle-04/README.md)
