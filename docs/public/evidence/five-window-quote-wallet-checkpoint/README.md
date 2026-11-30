# From a recipe to one signed kitchen ticket

**[Download the interactive cockpit](https://gitlab.com/radiolaria/radik/-/raw/evidence/external-drs-loopback-01/docs/public/evidence/five-window-quote-wallet-checkpoint/Radik_Green_Checkout.html?inline=false)** and open the saved HTML in a browser. Everything is in that one file. Choose a participant to read the question, the saved Green answer and selected fields from the three actual model responses. Follow the order through 14 recorded events or compare the three games below. The [companion XML](Radik_Green_Checkout.xml) contains the same answers and timeline for machine reading.

On 30 November 2026 a customer bought four mushroom pizzas and four lemonades in one training game on one Mac. The bank recorded one debit of **67.00 GAME_EUR** against an opening balance of **80.00**, and the kitchen issued one signed ticket for that order. The four model participants used **12 of 30** allowed calls. The fifth window showed DRS discovery. [Live result XML](live/FIVE_WINDOW_GAME.xml) · [Recorded trace](live/TRACE.html)

## Three games and the question each answers

| Game | What happened at review | External model calls | Debit / closing balance | Kitchen tickets |
| --- | --- | ---: | ---: | ---: |
| [Earlier live game](earlier-live/FIVE_WINDOW_GAME.xml) | The arithmetic was correct. The Architect cited the old price deadline. The Critic requested a correction and the game stopped. | 6 | 0.00 / 80.00 | 0 |
| [Controlled game on the successor build](controlled/FIVE_WINDOW_GAME.xml) | The first Critic returned the quote. A second round of the same customer task addressed the price evidence. The Critic accepted and checkout followed. | 0 | 67.00 / 13.00 | 1 |
| [Live game on the successor build](live/FIVE_WINDOW_GAME.xml) | The Critic accepted on the first round. The wallet, bank and kitchen completed checkout in the same game. | 12 | 67.00 / 13.00 | 1 |

Each row represents a separate world with its own balance. The controlled game used 15 scripted role responses, including six for the customer's two rounds. Its XML preserves both verdicts and the failed checks from the first round. The public record for the earlier game preserves the original reason for stopping. [Controlled game view](controlled/GAME.html) · [Controlled trace](controlled/TRACE.html)

## Follow the live result

1. **From ingredients to pizzas.** The kitchen reported eight mushroom portions. The native child cell `Recipe` returned two portions per whole pizza. At event 11 the parent consumed that exact return and calculated capacity for four pizzas. The quote ran two native cells and three native Work invocations. The runtime selected the Recipe branch. The recorded number of model-created child tasks was zero. [Live tree and exact return](live/GAME.html)
2. **From quote to payment.** Four pizzas at 14.25 plus four lemonades at 2.50 total 67.00. The informational quote established the calculation at the observed time. A separate one-use wallet mandate authorized payment. The live XML links the order, bank statement and kitchen ticket. The ticket records acceptance by the simulated kitchen. [Checkout evidence](live/FIVE_WINDOW_GAME.xml)
3. **From payment to review.** Customer, pizzeria, bank and kitchen each completed three model calls. DRS used zero. The local privacy check found zero matches for the tested training-credential markers across 12 complete outbound model requests and 14 received OpenTelemetry records. The four Green sessions closed. The trace identifiers let a reader follow events. The original private verification also checked signed receipts. [Fourteen recorded events](live/TRACE.html)

The two successor runs used the same source build, SHA-256 `5e2c31bcce2b742714883aafcfb4803d6acc082051b15e5e060bea09fd4b54bd`. The XML and HTML in the three run subdirectories are byte-for-byte extracts from their evidence packages. The standalone cockpit and its companion XML add the four saved answers, labeled selections from each model response and a reader's guide to the recorded events. The customer's saved quote was rendered from the native calculation. Its Architect's own wording is available under the customer role responses. The earlier [NETWORK-16 two-order experiment](../network-16-integrated-live-game/) has its own participants' answers and evidence.

## Reading the exhibit offline

In Chrome with networking disabled, the standalone HTML was checked at viewport widths of 320, 390 and 1320 CSS pixels. The checks opened each participant's role answers, followed all 14 events and their recorded parents, and saved a byte-identical copy of the companion XML. Arrow keys switch participant tabs. Enter or Space opens a role response. Focus outlines and headings support keyboard navigation. The design follows the W3C guidance on [page structure](https://www.w3.org/WAI/tutorials/page-structure/), [keyboard access](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) and [reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).
