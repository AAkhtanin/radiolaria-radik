# Radik — interactive application and Mac Pilot

**A live-authored bank tariff settles one training sale, 30 November 2026.** The bank ran its previously authored WebAssembly module on a confirmed 67.00 GAME_EUR order. The merchant received a signed settlement for 66.50 after the 0.50 fee, and the kitchen issued one ticket. [Open the offline exhibits and verify three signatures on this order.](docs/public/evidence/bank-authored-tariff-settlement/README.md)

**A recipe, a wallet and one signed kitchen ticket, 30 November 2026.** Four participants used 12 live model calls across five windows on one Mac. The customer bought four mushroom pizzas and four lemonades for 67.00 GAME_EUR. [Download the single-file cockpit with the saved answers](https://gitlab.com/radiolaria/radik/-/raw/evidence/external-drs-loopback-01/docs/public/evidence/five-window-quote-wallet-checkpoint/Radik_Green_Checkout.html?inline=false) or [compare the three recorded games](docs/public/evidence/five-window-quote-wallet-checkpoint/).

**Two orders across four live Green sessions, 29 November 2026.** A customer recovered a missing bank reply on the first purchase and a missing kitchen reply on the second. The same game ended with two signed orders, two debits totaling 34.75 GAME_EUR and two tickets. [Read the six live answers, the menu comparison caveat and the original XML.](docs/public/evidence/network-16-integrated-live-game/)

**One debit, two views of the payment, 28 November 2026.** The game bank recorded 13.50 GAME_EUR while the customer still saw an unconfirmed payment. Green explained how to look up the original signed statement. One read recovered it, and the bank ledger still showed a single debit. [Inspect the five-window run, the three audited bank requests and the XML.](docs/public/evidence/network-15-bank-five-windows/)

**A customer verified the new menu from a live Green proposal, 28 November 2026.** The merchant approved mushroom pizza at 14.25 GAME_EUR and removed pepperoni from sale. One second after confirmation, the independent customer recorded signed revision 2 with the same menu digest as the pizzeria. [Read both sides of the exchange and download the XML.](docs/public/evidence/network-14r-merchant-handoff/)

**Live merchant preview, 28 November 2026.** Green completed three role calls and the pizzeria received the exact proposed edits. The preview was ready with 228 seconds left on the merchant grant. The grant expired without a recorded confirmation and the customer verified signed revision 1. [Read the evidence and download the XML.](docs/public/evidence/network-14r-live-acceptance/)

**The menu game stayed open through the Green queue, 28 November 2026.** With local role responses, the controller observed a saved queued task, waited for completion and carried its result through merchant confirmation to the customer's signed revision 2. A separate refused task left revision 1 in place. [Inspect both runs and the XML.](docs/public/evidence/network-14r-connected-wait-offline/)

**Green finished after the menu game had closed, 28 November 2026.** The pizzeria task returned the correct menu edit after three live role calls. The controller stopped waiting before it could deliver the proposal for merchant review. The independent customer saw revision 1. [Inspect the wait failure, the separate local publication and the XML.](docs/public/evidence/network-pizzeria-live-publication-14r/)

**A live menu proposal stopped before publication, 28 November 2026.** Green proposed the mushroom replacement at 14.25 GAME_EUR. Two controlled games delivered revised signed menus to the customer. In the live game a receipt-format mismatch stopped the proposal before merchant preview, leaving revision 1 in place. [Inspect the three outcomes, repair evidence and XML.](docs/public/evidence/network-pizzeria-live-proposal-14/)

**Two live answers about one kitchen ticket, 28 November 2026.** From its last update the customer could confirm only that preparation had started. The kitchen could confirm recorded readiness. Each Green task received one observation about the same order. [Read the answers and examine the scope of the six-request audit.](docs/public/evidence/network-live-order-readiness-13/)

**Is the first order ready? 28 November 2026.** The kitchen had marked the order ready while the customer's last verified update still showed preparation in progress. A signed status read brought the two views into agreement. [Follow what each participant knew and download the XML.](docs/public/evidence/network-kitchen-progress-12/)

**Two purchases and a missing kitchen reply, 28 November 2026.** Green showed the second order as unconfirmed by the kitchen even though the ticket already existed. After a kitchen restart, the customer recovered that same ticket. The game ended with two debits totaling 34.75 GAME_EUR and two tickets. [Inspect both sides of the missing reply and the XML.](docs/public/evidence/network-second-order-11/)

**The menu changed after checkout, 28 November 2026.** A pepperoni ticket kept its original price of 13.50 GAME_EUR through two menu updates. The customer declined a new 39.25 draft. The bank and kitchen still recorded one debit and one ticket. [Inspect the three menu revisions, historical readback and XML.](docs/public/evidence/network-pizzeria-menu-10/)

**Two live answers to one customer question, 28 November 2026.** Green explained the same recorded order before and after the customer received the kitchen acknowledgement. Its first answer left kitchen acceptance unknown. Its second confirmed receipt. [Read the two findings, timings and XML.](docs/public/evidence/network-customer-live-09/)

**When the customer learned the kitchen had accepted the order, 28 November 2026.** The kitchen committed one ticket before its reply was lost. Green showed confirmed payment and unknown kitchen acceptance until it recovered the original signed receipt. [Follow the customer observations and inspect the XML.](docs/public/evidence/drs-network-kitchen-08/)

**Recovering a network bank payment, 28 November 2026.** A customer confirmed a 24 GAME_EUR order in Green. The bank committed one debit and lost the reply. After a bank restart, two read requests returned the same original signed statement. [Follow the order, the two bank identities and the recorded effect counts.](docs/public/evidence/drs-network-bank-07/)

**Three independent installations over mutual TLS, 28 November 2026.** Green found a pizzeria through DRS and fetched two menu revisions directly from the publisher. Two pizzas produced drafts for 24 and 30 GAME_EUR on one Mac. [Inspect the TLS observations, draft records and test limits.](docs/public/evidence/drs-portable-peers-06/)

**What Green could tell the customer, 28 November 2026.** A game payment had cleared, but the customer had not received a kitchen ticket. After reconciliation, the customer could confirm kitchen acceptance. An offline receiver recorded all 12 role requests across those two points and two private configurations. [Inspect the checkout privacy results and XML.](docs/public/evidence/checkout-privacy/)

**One receipt for one order, 28 November 2026.** Two game orders had the same price and items. The kitchen verified the bank's signed statement, refused it for the other order, and issued one ticket for the paid order. After the bank and kitchen restarted, the customer recovered the original confirmations. [Read the checkout evidence and XML.](docs/public/evidence/checkout-privacy-hop1/)

**Direct menu lookup over TCP on one Mac, 27 November 2026.** The customer found the pizzeria through DRS and fetched its menu directly. When the owner changed the unit price from 12 to 15 GAME_EUR, two pizzas produced a second draft for 30, alongside the original draft for 24. [Read the recorded exchange and its XML.](docs/public/evidence/drs-network-discovery-05/)

**Two game worlds on one Mac, 27 November 2026.** Green reopened the first game's receipts after restart. The second game's bank refused the old request and posted a debit only after a fresh customer confirmation. [Inspect the two worlds and the XML.](docs/public/evidence/drs-world-lifecycle-04/)

**Pizzeria on one Mac, 27 November 2026.** The customer recovered both the payment receipt and the kitchen ticket after separate service restarts. The bank posted one debit and the kitchen issued one ticket. [Trace the order in Green and inspect its XML.](docs/public/evidence/drs-pizzeria-fulfillment-03/)

**Game bank on one Mac, 27 November 2026.** After the first reply was lost, the bank recovered the original receipt for a 24 GAME_EUR debit. A second order for 30 exceeded the remaining balance of 6. [Read the two order outcomes and the XML.](docs/public/evidence/drs-game-bank-02/)

**External DRS on one Mac, 27 November 2026.** A customer discovered a menu offer and used its price in a local draft. [Inspect the two revisions, signed refusal and readback.](docs/public/evidence/external-drs-loopback-01/)

**Green engineering report, 27 November 2026.** A live inventory revision preserved an earlier contribution and recalculated the other from a packing sheet. [Read the four-page presentation, inspect the XML, or review the tested source patch.](docs/public/evidence/green-revision-live-20261127/)

**Liquid Transfer Station, 27 November 2026.** In a synthetic ten-second observation, falling section inventory accounted for the excess outlet flow. [Inspect case W13, its saved answer and the separate export check.](docs/public/evidence/station-w13/)

**Apple Silicon preview.** [Download Green + Liquid Transfer Station](https://gitlab.com/radiolaria/radik/-/releases/mac-green-station-preview-20261122). The installer includes Python. Read the [visitor guide](pilot/mac/README.md) and the local validation note in the release. The [offline exhibition](https://gitlab.com/radiolaria/radik/-/tree/389d6450995855e472f5913d927601adf2ab3465/exhibitions/liquid-transfer-station) remains available for recorded cases.

**[Download Radik Mac Pilot](https://gitlab.com/radiolaria/radik/-/releases/mac-pilot-20261118) — published 18 November 2026.**
In **Assets**, choose **`Radik_Mac_Pilot_772c61f7.tar.gz`**. Extract it and open **`START_HERE_RU.txt`**.
The package includes 12 dependency wheels that are absent from a Git clone and GitLab's generated source archives. Python is a separate prerequisite. The checked environment is **Apple Silicon, macOS 26.5.2 and the exact Homebrew CPython 3.14.5 build** checked by the package preflight.

Stage08's nine finite functional criteria are accepted on ratified composite
evidence. Original Actual25 failed dispositions and historical UNKNOWN records
remain unchanged. The finite FULL03 optimization is separately accepted.

## Radik: an interactive application on Radiolaria

Type a task, choose the source texts and follow the work behind the answer. Radik combines model-role proposals with native execution, local acceptance, source bindings and task memory. The current local terminal supports comparison, explanation and verification tasks, successive task entry within an admitted session, result inspection and normal exit.

The subject of a task comes from the user. The current capabilities set the boundaries of what Radik can do with it. One recorded free-input run compares two museums; that is an example of the interactive path, not the application's domain.

**Mac Pilot, 18 November 2026.** The versioned package now provides installation, separate owner login and repeated-session entry. A [recorded installation and task on the author's Mac](docs/public/MAC_PILOT_OWNER_RUN_20261118.md) reached a result, checked memory writeback and normal closure. The next independent check is another Mac, its user's own account and their first task.

- [Wiki home](https://gitlab.com/radiolaria/radik/-/wikis/home)
- [Use Radik](https://gitlab.com/radiolaria/radik/-/wikis/use-radik)
- [How it works](https://gitlab.com/radiolaria/radik/-/wikis/how-it-works)
- [Authority, data and permission](https://gitlab.com/radiolaria/radik/-/wikis/authority-and-data)
- [Memory and time](https://gitlab.com/radiolaria/radik/-/wikis/memory-and-time)
- [Roadmap](https://gitlab.com/radiolaria/radik/-/wikis/roadmap)
- [Engineer and LLM reading map](https://gitlab.com/radiolaria/radik/-/wikis/engineer-start)
- [Evidence and full application history](https://gitlab.com/radiolaria/radik/-/wikis/evidence-and-status)
- [Mac Pilot source, 18 November](https://gitlab.com/radiolaria/radik/-/tree/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac)
- [Interactive source baseline, 17 November](https://gitlab.com/radiolaria/radik/-/tree/e8537504264f5ea8fa5d38d5895e6cad533c64cd)

Radik is the application. [Radiolaria](https://radiolaria.dev/) supplies its reference kernel and runtime architecture.


- [Accepted Stage08 source and dossier](https://gitlab.com/radiolaria/radik/-/tree/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage08_full_minimal_stand_passage/v01/actual_acceptance_01)
- [FULL03 measurement and scope](https://gitlab.com/radiolaria/radik/-/blob/5acff8196504ed0b5a6aaa8f4692cd8779696456/review/stage08_full_minimal_stand_passage/v01/perf_carrier_full03_acceptance_01/README.md)
- [17 November local-preview source](https://gitlab.com/radiolaria/radik/-/tree/e8537504264f5ea8fa5d38d5895e6cad533c64cd)
- [Preview guide and limits](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/docs/local_interactive_preview.md)
- [17 November source export map](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/PUBLICATION_UPDATE_LOCAL_PREVIEW_01.json)
- [Agent entry](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/review/stage08_full_minimal_stand_passage/v01/READ_RADIK_STAGE08.xml)

## Recorded local-preview task — 17 November 2026

The owner freely entered a compare task using two selected fictional museum
texts. Three real model roles, native Work, local Root acceptance, exact durable
result/readback, memory writeback and normal EXITED were observed. No E or SAVE
ran. TaskStore persistence is not effect SAVE; this task did not exercise warm
memory reuse. Compare/explain/verify have their separately qualified controlled
and data coverage; only compare used the real provider in this session.

The answer distinguishes B's explicit Thursday evening entry, membership 18
versus 20, separate guest tickets and unknown conditions. Missing evening detail
for A is not treated as a prohibition. This is evidence from supplied texts,
not an external fact check. Raw receipts remain unchanged; acceptance is separate.

The new v03 response contract separates semantic model fields from host-supplied
identity/request bindings. Exact stored model responses and public final text
remain visible; neither model output nor memory grants action permission. Current
Root/Host, consent, source and execution checks remain in force.

That preview update published the full reviewed implementation delta: original UI,
transport/consumers, host binding and visibility, with 271 installed origins
mapped to 242 distinct bodies. Four other installed pins are outside that current
export: three private preserved-state bodies and one already-public historical
reference descriptor. Earlier export maps remain historical.

The 17 November preview used 1–4 approved UTF-8 files, finite nine-role accounting,
E=0/SAVE=0, one-use session admission and manual owner-specific setup. Its consumed
admission is historical evidence, not transferable installation material. The
18 November Mac Pilot adds a package and installation-owned session launcher;
its next checkpoint is an independent Mac, its user's own account and first task.

That 17 November session reached READY in 26.300 s, displayed its answer
314.921 s after confirmation and closed 4.997 s after exit. Total 517.181 s
includes 167.777 s human waiting. These scopes are not a universal latency claim.
FULL03's isolated whole-process 21.88% / native-E 26.30% reduction is a separate
measurement, not a startup or provider-speed claim.

The descendant source branch is `stage08/accepted-actual25-20261116`. The earlier
[WIP snapshot](https://gitlab.com/radiolaria/radik/-/tree/7e24c197cc48901ae95e981eecd35a4df4c7f1a1)
and published history remain preserved. Stage04–07 materials, licenses and frozen
reference `800f38c3407b3f4ec93dc943c977ffeecb614881` remain unchanged.
This main commit is a landing page; source and finite evidence are pinned above.

This authorized source-only lineage is not a full mirror of the original private
repository or the Mac runtime. [Origin and missing history](PUBLICATION_ORIGIN_STAGE08.json)
are preserved; unavailable objects/tags are not invented. Credentials, runtime
state, runnable owner admissions, private payloads and diagnostic archives are
not uploaded. The historical source-only export remains distinct from the
[18 November Mac Pilot release](https://gitlab.com/radiolaria/radik/-/releases/mac-pilot-20261118); the named release asset supplies the installation package.

## Mac Pilot installation and owner-run record — 18 November 2026

The [Mac Pilot source](https://gitlab.com/radiolaria/radik/-/tree/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac) records the reviewed package revision. The complete installable archive is the named release asset above, not the Git tree. Its SHA-256 is `8ab7944b454c0969fc6ef9d1ec98bd744995172475f7a7a076093707215a9ce4`.

The package's [controlled acceptance record](https://gitlab.com/radiolaria/radik/-/blob/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac/PILOT_ACCEPTANCE.json) covers two sessions using synthetic provider responses and genuine native Work and persistence. The separately supplied [owner Terminal record](docs/public/MAC_PILOT_OWNER_RUN_20261118.md) shows a new installation, separate authorization, three model-role attempts, an accepted informational task, result and memory inspection, and `CLOSED`. These are separate observations; neither establishes an installation on a different physical Mac.

Follow `START_HERE_RU.txt` for the environment check, installation, your own login and the supplied museum example. For later sessions, use its installed `RUN --recover-auth` instructions with the same data root; history and remaining budget persist. The pilot remains informational: E0 / effect SAVE0.

See [LICENSE](LICENSE). Existing attribution and evidence authorship are retained.
