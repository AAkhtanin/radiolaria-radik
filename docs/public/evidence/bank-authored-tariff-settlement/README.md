# A bank-authored WebAssembly tariff on one settled training sale

On 30 November 2026 a customer bought four mushroom pizzas and four lemonades for **67.00 GAME_EUR**. One debit took the balance from 80.00 to 13.00. The bank booked 66.50 payable to the merchant and 0.50 in fee revenue. The kitchen issued one signed ticket. Cooking, handover and delivery were outside the recorded outcome.

**[Download the original offline HTML](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/sale.html?inline=false)** and open it in a browser. Expand *Role answers, native returns and signed receipts* to inspect the four public answers. The [original XML](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/sale.xml?inline=false) lists the Recipe return, consuming parent, role counts and 14 observed events in order.

## Five-slide engineering checkpoint

[Presentation PDF](PRESENTATION.pdf) · [Markdown source](PRESENTATION.md) · [WASM domain replay](checks/wasm_domain_check.cjs)

The presentation follows the recorded authoring session, the later live sale and a separate operator-reported recovery control. The added arithmetic replay executes the original public module; it does not re-run historical Host qualification or reproduce the sale. The original HTML, XML, signed records, authoring projection, WAT, WASM and verifier remain unchanged from commit `64da091d791f82318c9885bad68688dc2041d857`.

## Follow the two sessions

| When | Observed action | Evidence |
| --- | --- | --- |
| Authoring session | One live bank role returned one WAT submission. The bank checked all 8,000 integer inputs, admitted the module once and ran two previews. The session made zero purchases. | [Author task, exam and original receipt digests](authoring.json) · [WAT](tariff.wat) · [95-byte WASM](tariff.wasm) |
| Sale preparation | A fresh bank Host qualified the identical 95 bytes. The bank activated the merchant-funded terms, the pizzeria accepted them, and the customer authorized this basket. | The signed settlement carries the module digest, activation and acceptance hashes, world, effective interval and order binding. |
| Quote | The kitchen Recipe returned **two mushroom portions per whole pizza**. The quote parent consumed that exact return, combined it with stock and priced four pizzas at 14.25 plus four lemonades at 2.50. | XML `recipe`; [recorded parent return](records.json). The returned and consumed body digest starts `d74730db`. |
| Settlement | The admitted tariff ran on the confirmed gross of 6,700 minor units. Its parent used the child's fee of 50 and returned a net of 6,650. The bank committed all three balanced entries together. | [Signed records and fee consumption](records.json). The fee was 2% rounded half-up, subject to a 10–50 minor-unit band and capped at the gross. |
| Kitchen | The kitchen accepted the bank's POSTED assertion for this order and returned a signed ticket. | The ticket binds the exact signed bank assertion by hash. All three signed records carry the same order digest. |

The sale used **12 of 15 permitted live role calls**, three each for customer, pizzeria, bank and kitchen. Discovery and the tariff author each used zero calls in the sale. The quote executed two native cells with three Work invocations and zero provider calls. Earlier exhibits document a [different 12-call checkout](../five-window-quote-wallet-checkpoint/README.md) and an [18-call game with two orders](../network-16-integrated-live-game/README.md).

## Verify locally

Keep these seven downloads together with the filenames shown: [verify.py](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/verify.py?inline=false), [records.json](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/records.json?inline=false), [authoring.json](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/authoring.json?inline=false), [tariff.wat](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/tariff.wat?inline=false), [tariff.wasm](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/tariff.wasm?inline=false), [sale.html](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/sale.html?inline=false) and [sale.xml](https://gitlab.com/radiolaria/radik/-/raw/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/sale.xml?inline=false). From that directory run:

```sh
python3 -I -B verify.py
```

The only extra Python package is `cryptography` (tested with CPython 3.14.5 and `cryptography==48.0.0`). The verifier uses local files, the standard library and Ed25519. A successful run prints `VERIFIED: 3 Ed25519 signatures` with the order ID. It checks the original WAT and WASM hashes, the signed settlement, POSTED assertion and kitchen ticket, the Recipe and fee return consumed by each parent, monetary totals, and the HTML/XML event joins. The signing key pins are SHA-256 of each raw 32-byte public key:

| Signer | Trusted fingerprint |
| --- | --- |
| Bank | `10b7d56156f30c896f08dec1e5816a16b1106c98061ee1255c2df3698dccb230` |
| Kitchen | `36cb4a1335fc578f1e55535f71096ed8eb505128e6cbe2bcc66a7559df1f25fa` |

We matched each participant's original public export to the customer's saved peer roster. The bank key verifies two statements. The kitchen key verifies the ticket under the protocol's pizzeria Root name. These identities originate in one synthetic world on one Mac. Their signatures establish custody within that setup. This record verifier reads recorded evidence; it makes zero provider calls and executes no WASM or purchase. An application installation on a fresh Mac is outside this exhibit.

### Replay every allowed tariff input

Keep [checks/wasm_domain_check.cjs](checks/wasm_domain_check.cjs) in the `checks` subdirectory. From the evidence directory run:

```sh
node checks/wasm_domain_check.cjs tariff.wasm
```

With Node installed, this command needs no additional packages or network. It verifies the binary's 95-byte size and SHA-256 before instantiation, requires zero imports and the single `transform` function export, then executes every integer input from 1 through 8,000. Each result is compared with `min(gross, 50, max(10, floor((gross * 200 + 5000) / 10000)))`. The sale input 6,700 returns fee 50 and merchant net 6,650. Expected result:

```text
PASS: 8000/8000 tariff inputs match; 0 mismatches.
```

Add `--json` for the runtime, module digest, formula and output-vector digest. The companion check was repeated with Node v24.22.3. This is a pure arithmetic replay of the published binary. It makes no model calls or purchases and does not repeat the original bank Host's qualification, admission, activation or settlement.

The authoring and sale records contain different build IDs. This bundle does not include their underlying build manifests. The identical WASM digest establishes the identity of the transferred module.

## What failed safely in separate offline worlds

| Control | Recorded outcome |
| --- | --- |
| Bank author supplied an incorrect tariff | A corrected submission passed and ran two previews. Two consecutive refusals left the task waiting for its owner with zero installations and zero previews. |
| Missing bank activation or merchant consent | Each missing record stopped the agreement reader. Altering either signed set of terms failed its content binding. Expired terms failed the scope/expiry check. These five checks incurred zero charges. |
| Equal amount on another order | The genuine paid-order reader rejected the signed assertion as inapplicable. An earlier retained kitchen receiver control also refused the foreign order with zero executor starts. |
| Bank committed and its reply was lost | After restart and retirement of the active tariff, reconciliation returned the original signed result. There was one payment POST, one fee execution and one debit. One kitchen ticket followed confirmation. |
| Failure during the postings transaction | The native fee had been calculated. The transaction rolled back with zero committed movements, zero tickets and the original 80.00 balance. The order remained UNKNOWN and the mandate BOUND. |

The private source archives and worker logs remain with the operator. The public authoring and consumption projections identify the recorded inputs and results. The companion replay above recomputes all 8,000 allowed arithmetic inputs. Reproducing the original Host qualification, these separate recovery controls, or a bank identity outside this host would require additional evidence. The verifier and replay do not repeat the operator's private 26-body privacy audit.
