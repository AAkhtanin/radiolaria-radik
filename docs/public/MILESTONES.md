# Radik experiments and milestones

[Radik home](../../README.md) · [Release history](RELEASES.md) · [What remains open](ROADMAP.md) · [Evidence by question](evidence/README.md)

**Did the order go through?** At the pizzeria, a bank statement showed that the customer had paid. Only the kitchen could confirm it had accepted the order. At the print shop, the seller had booked the job and the buyer had paid nothing. Both customers had missed a reply.

| Find a story | Follow the evidence |
| --- | --- |
| [The pizzeria](#the-pizzeria) | Compare a purchase on three Macs with a rehearsal on one. Follow the money and the kitchen ticket. |
| [24 books and a missing reply](#personal-green) | Recover the original receipt after a restart. |
| [The ninth box, a wet bag of flour and two withdrawn prices](#print-shop-and-flour-mill) | Find out which decisions a quote, a payment and a delivery can support. |
| [The pump and the workshop](#the-station-and-the-workshop) | See who could authorize a new calculation and who could offer a slot. |
| [Three practices and a refund](#mathematics-20) | Change an input, then reopen the record. |
| [Two correct reports and the wrong case](#radik-and-rattle) | Check which guarantees survive a swap. |
| [Two orders with the same weight](#mathematics-30) | Find the one question that changes the decision. |
| [The museums, the stock count and the first Mac Pilot](#first-tasks-and-saved-work) | Trace early tasks and their saved results. |
| [Earlier Radiolaria experiments](#earlier-radiolaria-experiments) | Explore the reference work behind Radik. |

The amounts in these experiments are simulated. Live model calls, local replays and formal checks answer different questions. Each entry links to the record for that setting.

## The pizzeria

**Three people, three MacBook Pros, one order.** On 3 December 2026 the customer found the second menu revision and ordered a mushroom pizza and three lemonades. For a moment the bank reply was missing from the screen. How could the customer tell whether the kitchen had accepted the order?

In [Green 21.2](evidence/green-21-2-field-drs/README.md), the bank recorded a single debit of 21.75 GAME EUR, split between the seller (21.31) and the fee (0.44). The kitchen signed a separate ticket tied to the same order and bank statement. Compare [what each participant saw](https://radiolaria.dev/milestones/green-21-2-three-macs/) or [check the 11 signatures offline](evidence/green-21-2-field-drs/verify.mjs). Then [take one participant’s export away](https://radiolaria.dev/milestones/multiroot-evidence/) and see which claims still hold.

**One Mac, three installations, a different order.** In [Green 21.3](evidence/green-field-and-live/README.md) the owners asked about pricing, fees and a lunch budget. Nine live model calls informed their decisions. The customer ordered two lemonades with the pizza for 19.25 GAME EUR. The customer recovered the bank result after a lost reply. After restart, the order and saved answers reopened with one debit and one ticket. The [18 recorded spans](https://radiolaria.dev/milestones/green-21-3-live-questions/trace/) belong to this rehearsal.

[Follow the nine calls](https://radiolaria.dev/milestones/green-21-3-live-questions/) · [Compare the two purchases](evidence/green-field-and-live/README.md)

### Earlier checkout experiments

All amounts below use training funds. A kitchen ticket records acceptance. Cooking and delivery lie outside these trials.

| Question | Recorded result |
| --- | --- |
| [What if the bank and kitchen both lose replies?](https://radiolaria.dev/milestones/radik-checkout-recovery-and-private-views/) | The buyer recovered each original outcome in turn. The kitchen rejected another order’s genuine bank statement even though the terms matched. |
| [How many pizzas can eight mushroom portions make?](https://radiolaria.dev/milestones/radik-recipe-to-kitchen-ticket/) | The recipe returned two portions per pizza. Four pizzas and four drinks cost 67. Twelve live calls and separate approval led to one ticket. |
| [Who set the bank fee?](https://radiolaria.dev/milestones/radik-bank-authored-tariff/) | A bank author supplied a 95-byte program. In a later sale the bank used it to split 6,700 minor units into 6,650 for the seller and 50 for the fee. |
| [NETWORK-19 · Can the model place its own order?](evidence/network-19-typed-cart/README.md) | [Three live calls](https://radiolaria.dev/milestones/network19-typed-cart/) produced and checked the 22.10 basket. The customer separately authorized that exact purchase. A 31.70 alternative could not inherit approval. |
| [Green 20.1 · What happens when a guest loses access?](evidence/network-20-1-guest-rehearsal/README.md) | Three installations on one Mac reopened the same order. [Revocation](https://radiolaria.dev/milestones/green-guest-rehearsal/) stopped the next lookup. No model calls were made. |
| [21.0 · What if the menu and tariff change?](online-pizzeria/README.md) | The same basket cost 21.75 and then 22.10. The first order kept its original terms. |
| [21.1 · Can the players switch seats?](green-field-guide/checkpoints.md) | A second room rotated the roles on one Mac. A separate interruption left one debit and no kitchen ticket. |
| [21.2 · Can a single Mac rehearse the purchase?](online-pizzeria-21-2/README.md) | Three installations bought the 21.75 basket and reopened the order. The three-Mac field session above has its own records. |

## Print shop and flour mill

- **[Gutenberg · The ninth box](https://radiolaria.dev/milestones/gutenberg-ninth-box/).** Heavier paper left the printing price unchanged and raised freight by €250. The buyer cut the run from 150 albums to 130, then changed destination. Two lost replies and three restarts left one print order and one freight booking. The final simulated spend was €1,488. [Try the calculator](https://radiolaria.dev/demonstrations/gutenberg/).
- **[The mill moved](https://radiolaria.dev/milestones/mill-discovery-choice/).** The kitchen found the flour through a second directory. In separate trials two identical inspection notes led to different shelf counts because the cook could refuse the bag. A later refusal left the debit in place. Refund and replacement were separate outcomes.
- **[The same mill, three searches?](https://radiolaria.dev/milestones/mill-directory-identity/)** Only one of three restored kitchens had enough evidence to proceed. The other two sent no query. An empty result would have meant something else.
- **[Two Macs · Two withdrawn listings](https://radiolaria.dev/milestones/green-r8-rc3-two-macs/).** After restart, the buyer could read both signed quotes for a 500 g bag offline. The first price was 7.77 GAME EUR and the second was 6.66. No order or payment was requested. The [Linux seller trial](https://radiolaria.dev/milestones/green-linux-seller/) separately showed that a listing remained visible after the owner closed the Mac window.

[All 31 R8 checkpoints](https://github.com/AAkhtanin/radiolaria-radik/blob/green-r8-rc3-en.1/docs/public/green-r8-rc3/CHECKPOINTS.md) include interrupted attempts, partial checks and open questions.

## The station and the workshop

The [November Mac preview](https://radiolaria.dev/milestones/radik-green-station-preview/) kept a draft intact across Green and Liquid Transfer Station. The [recorded station cases](https://github.com/AAkhtanin/radiolaria-radik/wiki/liquid-transfer-station) follow four investigations across 182 selected windows of synthetic readings. One pump signal recovered before the investigation answer was saved.

[Workshop U3](evidence/green-u3-workshop/README.md) acquired a missing operation during a live task. A 35-minute slot started at minute 95. After a calendar revision only 30 minutes overlapped. The same program returned a different answer. [Follow the live task](https://radiolaria.dev/milestones/green-live-missing-operation/).

In [Station → Workshop](evidence/station-workshop-live-u3/README.md), the station could ask for a slot. Only the workshop owner could authorize writing code. Two installations on one Mac independently checked the same module. On input `843`, both returned `4`. Each parent recorded its own child’s result. The signed offer made no booking. [Trace the owner’s decision](https://radiolaria.dev/milestones/station-workshop-owner-decision/).

## First tasks and saved work

[Stage 1 through Stage 8](ENGINEER_HANDOFF.md#application-history-at-a-glance) · [Terminal and early Mac kits](RELEASES.md#early-mac-kits-and-stage-4)

- [Stage08](https://radiolaria.dev/milestones/radik-finite-stand/) retained the failed replay alongside the correction. One file save used the available permission. A repeat was refused.
- [Two museums](https://radiolaria.dev/milestones/radik-live-terminal-task/) · On 17 November three live calls distinguished an explicit evening opening from missing information. The next day’s [Mac Pilot installation](MAC_PILOT_OWNER_RUN_20261118.md) recorded the owner’s own session. [Inspect the installation](https://radiolaria.dev/milestones/radik-mac-pilot/).
- [Inventory · 28 to 36](https://radiolaria.dev/milestones/radik-saved-stock-contribution/) · East changed from 22 pieces to six boxes of five. West’s six pieces moved to another branch and kept the same result ID. Reopening the saved answers took zero additional calls.

[Earlier trials and corrections](https://radiolaria.dev/milestones/supporting-records/) cover the first local peers, menu discovery, expired decisions, private views and readiness checks.

## Mathematics 2.0

**Green M2.24 · 17–21 December 2026.** A team needs three 90-minute practices. Every schedule falls short. Move one meeting by half an hour and all three sessions fit. The venue issues one reservation for the whole set. After a restart, the team can still retrieve the original booking. [Move the meeting](https://radiolaria.dev/understand/radik-math/#map-schedule) · [Read the recorded trial](https://radiolaria.dev/understand/radik-math/#stage-12)

| Find the experiment | What changed |
| --- | --- |
| [Two missing water filters](https://radiolaria.dev/understand/radik-math/#stage-02) | The buyer ordered twelve and the receipt listed ten. With only one inquiry available, the evidence changed whether the buyer asked the ledger or the auditor. |
| [The missing refund](https://radiolaria.dev/understand/radik-math/#stage-10) | The bank credited 134 training euros. After a restart the buyer still saw 276. One inquiry recovered the receipt and raised the displayed balance to 410. A second read left it at 410. |
| [A colleague revises a correction](https://radiolaria.dev/understand/radik-math/#stage-13) | The recipient reused the original measurements. The result moved from 96 to 102, crossing the review threshold. |
| [Sentinel at 29 seconds](https://radiolaria.dev/understand/radik-math/#stage-19) | The simulated alert remained on. Readings spanning 30 seconds allowed it to clear. Reopening the record triggered no new alert. |
| [One sentence, two readings](https://radiolaria.dev/understand/radik-math/#stage-AUTO1) | A direct reading and a three-role review both passed all 13 complete pairs in the live model pilot. An access check interrupted the fourteenth pair. |
| [Gutenberg and the eighth box](https://radiolaria.dev/understand/radik-math/#stage-22b) | Seven boxes of 19 albums and six more in the eighth gave a signed estimate of 1,524 training euros for 139 albums. Three processes read the same estimate. |

[All 24 chapters](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/README.md) · [Explore the six decisions](https://radiolaria.dev/milestones/radik-m224/) · [Formula guide](https://radiolaria.dev/understand/radik-math/#formulas) · [Archived release and citation](https://radiolaria.dev/archives/#m224) · [M2.24 FAQ](../../M224-FAQ.md)

## Radik and Rattle

**26 December 2026.** Two cases are open. Alpha’s reply passed validation. Beta’s result was saved. Swap their reports and exactly one case still closes. **Alpha closes on Beta’s evidence.** The [CASE example](rattle-r6/README.md) shows which guarantee detects the swap.

- [Reopening a case](rattle-r6/MILESTONES.md#four-steps-inside-r3) produced an extra command in a deliberately changed model. All 13 answer checks still passed. The proof that reopening must stay silent failed.
- [Four attempts, one write](rattle-r6/attempt/README.md) follows two rollbacks and a commit. The third attempt performed a fresh check. A one-byte change made the write cite the second check instead. Eight of nine proof obligations still passed.
- [Two perfect scores](rattle-r6/finite/RETENTION.md) came from a separate finite calculation. Both one-bit encodings retained a way to learn the outcome in all eight states. One encoding lost the ability to learn it from a particular reply.

[Explore the examples](https://radiolaria.dev/understand/rattle-r6/) · [Sixteen steps and eight experiments](rattle-r6/MILESTONES.md) · [What was observed in Green](rattle-r6/EVIDENCE.md). The proofs cover the specified models. Green M2.24 runs independently of Rattle.

## Mathematics 3.0

**Green M3.0 Preview 1 · 30 December 2026.** Two print orders each contain 119 books. Both weigh 96 billable kilograms. One costs €1,333 and the other €1,571. At a €1,530 ceiling, asking whether the order fits in eight boxes settles the decision under the study tariff. [Inspect the two orders](green-m3.0/research/gutenberg/NOTE-EN.md) · [Check the Lean proof and its assumptions](green-m3.0/research/gutenberg/lean/README.md)

| Follow the question | What the record establishes |
| --- | --- |
| [Can we choose a supplier without asking?](../green-m3-preview1/EVIDENCE.md#m7boundary) | At fee 51, Rye and Y win either way. At 52, the winner depends on whether X can serve Rye. In the laboratory sweep that question matters at fees 52 through 135. |
| [Did less computation mean fewer paid questions?](../green-m3-preview1/EVIDENCE.md#m7cost) | The two runs used 105 and 74 programs. Both sent 14 paid training inquiries. Each ended with five unresolved attempts. |
| [What does one receipt establish?](../green-m3-preview1/EVIDENCE.md#d2-01) | The same issuer receipt accompanied three different buyer states on reopening. The buyer’s own record matters. |

[Ten chapters from M0 to M9](../green-m3-preview1/history/README.md) · [Eight studies, ZH1–ZH4 and D1–D4](../green-m3-preview1/MILESTONES.md) · [Walk through 14 recorded screens](https://radiolaria.dev/understand/radik-math-3/tours/#screens) · [64 research records](../green-m3-preview1/EVIDENCE.md) · [Source tables and local checks](green-m3.0/research/README.md)

## Personal Green

**Green M3.0 Preview 2 · 31 December 2026.** A club needed 550 books and had 526. A print shop using a Dell running Ubuntu booked the missing 24. The experimenters withheld the first reply. After a full restart, the buyer’s Mac still held 97.20 GAME EUR in reserve. One lookup recovered the original receipt. The buyer closed the case with one booking and no payment.

[Replay the 18 events](https://radiolaria.dev/understand/radik-math-3/mr01/MR01.html) · [Read the MR01 account](../green-m3-preview2/MR01/MR01.md) · [Inspect the event data](../green-m3-preview2/MR01/MR01.json)

**Which parts can I try at home?** MR01 used two preconfigured engineering builds. The public Mac exercise calculates the shortfall locally. The Ubuntu seller exercise uses a simulated buyer. Both platforms support saving drafts in separate conversations and reopening them. The release checks used simulated provider responses. Live 01 used earlier builds.

[How Preview 2 developed](../green-m3-preview2/MILESTONES.md) · [What the checks establish](../green-m3-preview2/EVIDENCE.md) · [Choose a platform](../green-m3-preview2/PLATFORMS.md)

## Earlier Radiolaria experiments

These studies trace the foundations of Radik. Each link opens its own test conditions and results.

| Theme | Recorded work |
| --- | --- |
| Independent decisions | [One flight request, three owners](https://radiolaria.dev/milestones/airline-independent-owners/) · [Two domains, shared rules](https://radiolaria.dev/milestones/two-domains-shared-rules/) · [Shared kernel](https://radiolaria.dev/milestones/domain-neutral-kernel/) |
| Work that survives a change | [Reuse and recheck](https://radiolaria.dev/milestones/reuse-recheck-and-continue/) · [Combine saved work](https://radiolaria.dev/milestones/compose-and-reuse-work/) · [Photo selection after audio loss](https://radiolaria.dev/milestones/workspace-survives-audio-loss/) · [Sentinel after a simulated outage](https://radiolaria.dev/milestones/sentinel-local-continuation/) |
| Consent and the cost of checking | [Testflix renewal](https://radiolaria.dev/milestones/testflix-current-consent/) · [Experience changes the next check](https://radiolaria.dev/milestones/experience-changes-next-check/) · [Preferences and inspection costs](https://radiolaria.dev/milestones/preferences-and-check-budget/) |
| Work across owners | [Wedding seating](https://radiolaria.dev/milestones/wedding-computation-and-checks/) · [Football and an external author](https://radiolaria.dev/milestones/football-exchange-and-authoring/) |
| Collections | [Twenty cases in five domains](https://radiolaria.dev/milestones/incident-to-proof-atlas/) · [Published reference corpus](https://radiolaria.dev/milestones/published-reference-corpus/) · [All website milestones](https://radiolaria.dev/milestones/) |

[Back to the story index](#radik-experiments-and-milestones) · [Choose a release](RELEASES.md)
