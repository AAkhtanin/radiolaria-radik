# From Model-Written Code to a Verifiable Settlement

Five-slide engineering checkpoint · 30 November 2026 · Radik / Radiolaria

Original experiment and frozen evidence: [`64da091d791f82318c9885bad68688dc2041d857`](https://gitlab.com/radiolaria/radik/-/tree/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement).

The slide text distinguishes the recorded authoring session, the later live sale, a separate operator-reported offline control and the added local arithmetic replay. [PDF](PRESENTATION.pdf) · [Evidence and commands](README.md).

---

## 1. Three local decisions enabled one purchase

Discovery located the offer. The bank activated its tariff, the merchant accepted the terms, and the customer authorized the basket. The coordinator connected their work while each owner retained its decision.

The bank applied the model-written fee. The merchant's kitchen issued one ticket.

| Customer debit | Merchant payable | Bank fee |
| --- | --- | --- |
| **67.00** | **66.50** | **0.50** |

GAME_EUR · four pizzas and four lemonades · one kitchen ticket

**Scope:** one developer-controlled Mac, synthetic funds. The recorded outcome ends at kitchen acceptance. Cooking and delivery are outside it. The kitchen is a service under the merchant's authority.

Sources: [Recorded sessions and scope](https://gitlab.com/radiolaria/radik/-/blob/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/README.md) · [Signed outcomes](records.json).

---

## 2. A fresh bank admitted the same 95 bytes

**Authoring:** one live model call produced one WAT submission. The operator recorded 8,000 input checks, one admission and two previews, with no purchase.

**Sale:** a fresh bank Host qualified the same 95-byte WASM and issued a different admission in another world.

The module retained its SHA-256. **Execution used the receiving owner's local admission.**

| Authoring world | Sale world |
| --- | --- |
| `portable:71a84dbe6791a7867112e89a230e6434` | `portable:9ef220394f3f4a479a2582dd5903cc36` |
| Admission `7997b59285615ae8489b77cd4b8e8ee032753d89b959952f5ddc000d41cd9512` | Admission `da36977a292ebb36f9b4a7a4e7841a64a784c91c85643835524078e273996fef` |

Same module in both sessions: `b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea` · **95 bytes**.

**Scope:** public records contain lifecycle references; the original qualification and approval receipts are not all included. This comparison shows the observed new-admission path, not an additional negative test of reusing the earlier admission.

Sources: [Authoring record](authoring.json) · [Receiving-world settlement](records.json).

---

## 3. The quote and settlement consumed their child results

The quote consumed a recipe return of two mushroom portions per pizza and priced four pizzas plus four drinks at **6,700 minor units**.

The tariff child returned **50**. Its parent consumed that result and calculated **6,650** for the merchant. At 200 basis points, the uncapped fee is 134; the configured maximum limits it to 50.

The signed settlement binds module and order. The kitchen ticket binds the exact bank POSTED statement.

**−6700 + 6650 + 50 = 0**

One debit · one merchant payable · one bank fee · one kitchen ticket

**Scope:** sale: 12 live calls, three each for customer, merchant, bank and kitchen. Tariff author: zero calls during the sale. The recorded computations do not imply parallel execution.

Source: [Consumed results and signed bindings](records.json).

---

## 4. Reading the original outcome avoided a second debit

**SEPARATE OFFLINE CONTROL · OPERATOR-REPORTED**

The bank committed the payment, but its reply was lost.

After restart and retirement of the active tariff, reconciliation read the original signed outcome. The recorded counts remained **one payment POST, one fee execution and one debit**.

The kitchen issued one ticket after confirmation. Reading the previous outcome did not create a new payment permission.

**Scope:** this control ran in another world. The live 67.00 sale had zero reconciliation reads. The public verification commands do not re-run this control.

Source: [Operator's control summary](https://gitlab.com/radiolaria/radik/-/blob/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/README.md#what-failed-safely-in-separate-offline-worlds).

---

## 5. Two local commands check the records and replay the fee

The record verifier checks **three Ed25519 signatures, two pinned keys and one order**, including the bank-to-kitchen receipt binding.

```sh
python3 -I -B verify.py
# VERIFIED: 3 Ed25519 signatures ...
```

The arithmetic replay executes the published WASM on **all 8,000 allowed inputs** and checks every result against the tariff formula.

```sh
node checks/wasm_domain_check.cjs tariff.wasm
# PASS: 8000/8000 tariff inputs match; 0 mismatches.
```

Run from this evidence directory with Python, the `cryptography` package and Node installed. Both commands use local files. They make no model calls or purchases.

**The evidence package separates computation, local admission and signed outcomes.**

**Scope:** the commands verify recorded statements under the accepted keys and recompute the fee. They do not replay the original bank Host, verify all lifecycle approval receipts, establish a real bank's identity or repeat the operator's private privacy audit. The 8,000-input replay is distinct from the originally recorded Host qualification.

Sources: [Record verifier](verify.py) · [WASM domain replay](checks/wasm_domain_check.cjs) · [Evidence and prerequisites](README.md).
