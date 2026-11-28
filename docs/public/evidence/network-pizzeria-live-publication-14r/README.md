# A completed Green task outlived its menu game

Green saved a proposal to mark pepperoni unavailable and offer mushroom at **14.25 GAME_EUR**. The controller had already closed the game. The merchant never received a preview and the independent customer fetched only signed revision 1. **Publication of a live proposal remains open.**

| Evidence | Role attempts | What the customer received |
| --- | ---: | --- |
| Fresh game with a controlled proposal | 0 | Signed revisions 1 and 2. The merchant confirmed one publication. |
| Fresh game with the live Green task | 3 of 3, all completed | Signed revision 1. Zero proposal transfers were signed, zero merchant previews opened and zero revisions were added. |
| Readback of the saved live task | 0 additional | The repaired bridge verified the accepted proposal and three role receipts. Readback left the original game and customer history unchanged. |

The controlled game exercised transfer signing, preview, confirmation, DRS discovery and direct retrieval from the pizzeria. A changed signature and an incorrect preview hash were rejected. Repeating the accepted confirmation returned the existing receipt. The control took 26.44 seconds and performed two native menu Work operations.

## Why revision 2 was missing

The [previous run](../network-pizzeria-live-proposal-14/) exposed a receipt reader that mishandled the writer's final line feed. NETWORK-14R included the corrected reader. The first observed failure here was an assertion in the controller polling Green immediately after Send. Its allowed states omitted both `CLARIFICATION_REQUIRED` and `QUEUED`. The task history recorded creation, clarification and the start of execution. The failing poll did not record which state it saw.

Cleanup closed the game while Green continued in its own process. Orchestrator, Architect and Critic each completed once, with zero HTTP retries. Green saved one native Work result and exited normally. The game had performed one native menu Work for its baseline. It created zero orders, debits, tickets or preparation events. The Green child session lasted 225.02 seconds including session overhead.

## What remains to verify

A separate patch lets the controller wait through the two omitted states. A logic fixture exercised those states and refusals for cancelled, failed, interrupted and unexpected outcomes. This check used a test double. A connected run of the corrected controller is still pending. The outstanding live criterion is an approved preview of a current Green result followed by an independent customer read of the resulting signed revision 2. The closed game and its exhausted allowance provide historical evidence only.

The XML includes the verbatim accepted edit, separate counts for each run, build and patch fingerprints, and a map to the archived evidence. [Download the XML report](network-pizzeria-live-publication.xml)
