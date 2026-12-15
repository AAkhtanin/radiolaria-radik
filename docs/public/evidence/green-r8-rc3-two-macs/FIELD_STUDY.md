# The shop answered before the first model call

**Radik Green R8-RC3 • Guided field observation • December 2026**

A participant installed the Mac client and listed a fictional product. The participant chose the quantity and price without telling the buyer. With a single search word the buyer found the shop through the public directory and requested a signed quote for one 500 g bag. The quoted price was 7.77 GAME EUR and the shop had 77 bags. The participant confirmed both numbers.

The seller took down the listing and offered the same product for 6.66. The buyer kept both signed replies. When the seller later started a private planning task, the buyer asked the shop for another price. **The shop answered while the task was open, at least 1.36 seconds before the first recorded model attempt.**

## What did the directory establish?

| Step | Observation | Evidence checked |
|---|---|---|
| 1 · Original offer | 7.77 GAME EUR per bag, 77 available | The buyer matched the signed reply to its request. |
| 2 · First withdrawal | The next search returned zero matches. | The directory signed a withdrawal for the first listing. The empty search preceded expiry. |
| 3 · Revised offer | 6.66 GAME EUR, still 77 available | The same seller identity, product, inventory and application package appeared in a new listing revision. |
| 4 · Timed request | Another quote at 6.66 | The terms stayed the same. The request and its signed answer were distinct. |
| 5 · Second withdrawal | The next search returned zero matches. | A second signed withdrawal referred to the revised listing. This search also preceded expiry. |

The buyer reopened both versions offline after a restart. The saved records matched their earlier copies byte for byte. No order, payment or reservation was requested. These events distinguish the directory's current answer from the buyer's history.

## Did the shop answer during a model call?

The seller application recorded 96.482 seconds from the opening of the personal case to its saved answer. The shop's signed response contained the seller's own start and finish timestamps. These can be compared with the personal case on the same Mac. No alignment with the buyer's clock is needed for this comparison.

| Event | Seconds from opening the personal case |
|---|---:|
| Case opened | 0 |
| Shop started handling the public request | 17.871930 |
| Shop finished the recorded handling interval | 17.930328 |
| Earliest possible start of the first logged role | 19.292068 |
| Personal answer saved | 96.482076 |

The local attempt ledger records whole seconds rounded down. Even at the earliest possible start, the first role followed the shop response by at least 1.361740 seconds. The three roles, orchestrator, architect and critic, were marked completed. None of the three recorded attempt intervals overlapped the public request. The timing of inference inside a remote provider was not measured.

The seller's recorded handling interval lasted **58.398 ms**. The buyer measured **189.299 ms** for the request and response. These are measurements of one exchange, taken over different intervals. They provide no performance guarantee.

## What did the private task calculate?

The participant entered fictional figures into a personal question. Each café needed six bags. Twelve cafés required 72 bags at 6.66 GAME EUR each, or 479.52 total. Keeping five good bags in reserve left exactly 72 for distribution. One damaged bag reduced that to 71. At that point, raising the budget could not fill the missing bag.

| Budget in GAME EUR | Intact · cafés | Spent | Left | One damaged · cafés | Spent | Left |
|---:|---:|---:|---:|---:|---:|---:|
| 450 | 11 | 439.56 | 10.44 | 11 | 439.56 | 10.44 |
| 500 | 12 | 479.52 | 20.48 | 11 | 439.56 | 60.44 |
| 650 | 12 | 479.52 | 170.48 | 11 | 439.56 | 210.44 |

All six rows in the saved answer matched a separate calculation in integer cents. The figures were supplied in the question. This trial did not establish automatic access to stock.

## How the evidence was checked

The buyer used a separate Mac client through its programmatic Home interface. The buyer's signed records were checked against their original requests. An opt-in export on the seller installation looked for three specific signed offer digests already known to the buyer. All three matched. The export included two directory receipts, which the team verified using the original directory certificate. Each receipt named the corresponding listing digest.

The public response timestamps came from the signed record already held by the buyer. The participant supplied local task and role times through an unsigned export. The time comparison depends on the local clock and records. Private files are withheld. The accompanying table and arithmetic check let a reader recalculate the figures without access to private journals. The trial involved one guided seller and did not test network separation, simultaneous model inference or general availability.

[Presentation](FIELD_STUDY.pdf) · [Numbers used for the calculation](observations.json) · [Arithmetic check](check.mjs)
