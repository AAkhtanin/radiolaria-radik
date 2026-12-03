# Evidence map: Station–Workshop

2 December 2026. Presentation sources are fixed at Radik commit [`9b9ecd32d175da7c30d6ce7e42184f4b41828a10`](https://gitlab.com/radiolaria/radik/-/commit/9b9ecd32d175da7c30d6ce7e42184f4b41828a10).

The case connects an external request, the workshop’s own authorization, newly authored computation, two local admissions and a retained answer. The public package lets a reader validate the signed request chains and rerun the pure selector. Historical model calls and native Host events remain observations represented by the retained records.

## Claims and evidence

| Claim used in the presentation | Inspect this source | What the public verifier establishes |
| --- | --- | --- |
| The station’s question reached a different owner | [First receipt](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/first_receipt.json): `request.value.source`, `target`, `id` and `offer.value.request_digest` | The station signed the question. The workshop signed an offer bound to that exact request. The two owner IDs differ. |
| The first response required the workshop owner | First receipt: `offer.value.document.status = WORKSHOP_OWNER_REQUIRED`, `next_decision_owner` | The signed response names the workshop as the next decision owner. It offers no time interval. |
| No authoring or installation preceded that decision in the recorded run | [Execution record](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/case-replay.json): `initial` | The retained projection records zero author, station and workshop attempts, zero module installations and zero bookings. The verifier checks those fields and their link to the signed first offer. It does not newly observe model traffic. |
| The workshop issued a separate, limited grant | [Author grant](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/author-grant.json): `value` and `signature` | The workshop signature binds the original request and offer, one orchestrator, one architect, zero retries, zero bookings and one exam per Host with 8,000 inputs each. |
| The live run completed one orchestrator call and one author call at the workshop | Execution record: `roles`, `closure.model_attempts`; [original report](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/experiment.xml): `Counts` | The saved role projection contains one completed `orchestrator` and one completed `architect`. The original report records zero station and directory role attempts. These are historical counts, not new calls made by the verifier. |
| Two Hosts used identical module bytes with distinct local admissions | Execution record: `hosts.green` and `hosts.workshop`; [accepted Wasm](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/accepted.wasm) | The module hash matches the signed final offer. Recorded roots and admission IDs differ. Each recorded acceptance targets its own root and binds its own module, need and result. The verifier checks those recorded relationships, not a new native admission. |
| Each parent used its own child’s exact return | Execution record: each Host’s `child`, `parent_uses`, `binding` and `parent` | For input 843 the pure module returns 4. Each `parent_uses` record marks that Host’s child result ID and `/value` as `USED`. The signed offer binds the two parent result IDs. |
| The station accepted the workshop’s proposal for [95, 130) | [Final receipt](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/final_receipt.json): `offer.value.document`, `consumption` | The workshop signed the interval and the station signed its consumption. The interval spans 35 minutes. The final offer links the original request and offer within the same case. |
| An authentic offer cannot be substituted for the other request | [Verifier](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/verify.mjs): the two crossed request/offer pairs | Both swaps fail specifically at `offer_request_binding`, while the original pairs pass. |
| The station reopened the receipts after the provider and DRS stopped | Execution record: `closure`; original report: `Readback` | The projection records passive reopening, the same two provider request IDs and model-attempt totals of `[0, 2]`. The public verifier reads retained files. It does not shut down services or reproduce that original lifecycle. |

## The order of decisions

The first signed response records a requirement for the workshop owner’s approval. It is not a record of a native missing-operation discovery on either Host. The local owner’s separate decision and signed grant precede the recorded authoring and Host sequence. A new linked request in the same case receives the final proposal. The first receipt remains intact.

The grant’s terms SHA-256 is `6adb6df2e055ba625b49f40c3e28eb0587e482cce250321b9422c849bf7c3414`. It appears as the grant commitment’s `artifact_hash` and as `OwnerDecision/@terms_sha256` in the original XML.

The full-kit [independent review](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/INDEPENDENT_REVIEW_EN.txt) places both live calls after the owner decision and before the final offer. Raw owner-dialog records, raw model transports and the complete native logs are not part of this public selection. The public grant proves its signed scope; it does not independently establish that a human clicked a particular interface.

## Same computation, two local admissions

The accepted module is **86 bytes** with SHA-256:

```text
7dd5248b416fc6158d748c0d37b9a8e40781c5d50aca540dc5911dfa1face8f7
```

| Recorded Host | Root | Admission |
| --- | --- | --- |
| Workshop authoring task | `root:radik:dynamic:39974538:97499822:117a92f1` | `capability_admission:e3376fe0e399b338981fda99184e80cd5fbe4e60e272bfa4f4d2e6b36ba00c4b` |
| Addressed workshop | `root:green:provider:0dd25d9ba68e410bbe23eb8cbcb9ed61` | `capability_admission:9c766ac4d50b7440af65d654f26dd2a3dc31765ef8ad11b6d6e72ed6139011a2` |

The [WAT source](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/author.wat) has SHA-256 `635a8809a328152554f2e8121c773cf35d8847c5ec9168d83e3d6468436f9bc3`. The replay verifies that source pin and executes the supplied Wasm. It does not rebuild Wasm from WAT.

Both exam tables contain inputs **1 through 8,000**. Inputs 1–4,096 encode every pair of two six-bit masks. The selector returns the first common eligible position, or zero if none exists. The remaining 3,904 declared inputs are reserved and return zero. This is full coverage of the declared finite selector domain, not a claim about every possible calendar or arbitrary generated code.

The verifier executes the pure module against an independently expressed reference and both tables. The trial tables and `case-replay.json` are not individually signed. The final workshop offer signs the module hash, interval and both parent result IDs. It does not sign every runtime field in the selected projection.

The original full-kit reviewer recomputed the earliest interval from the two source calendars. Those calendars remain with the workshop. This public selection verifies the signed interval and the selector’s behavior. It does not independently reconstruct the earliest calendar overlap from the source calendars.

## Exactly what “11 signatures” means

The two request chains each include five signed envelopes: station question, directory discovery, workshop locator, workshop offer and station consumption. The separate workshop grant adds one envelope. That gives **11 signed-envelope checks** across the retained chains. The same signed locator appears in both chains, so the package contains **10 distinct signature values** in those 11 positions. This count is not a count of independent signers. The local roster contains three enrolled signing identities: station, workshop and directory.

The `StationConsumption/@signer` annotation in the original XML names the workshop as offer signer. The final JSON receipt distinguishes the signatures unambiguously: the workshop signs `offer`, and the station signs `consumption`. The presentation follows the JSON envelopes.

## Replay and trust

Extract the complete [public evidence archive](https://gitlab.com/radiolaria/radik/-/raw/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/downloads/RADIK_STATION_WORKSHOP_PUBLIC_20261202.tar.gz), retain its directory structure, and run in the folder containing `verify.mjs`:

```sh
node verify.mjs
```

The publisher checked the command with Node.js 26. The curator’s review also passed on Node.js 24.22.3 on Linux. These are observed environments, not a claim that every earlier Node version is supported. Replay needs no dependencies, model account, live peer or new booking.

| Pin | SHA-256 |
| --- | --- |
| Public archive, 68,375 bytes | `51166c8c54f888c3f24120c9520eb2eeb27989324141a56ae28d67fcde398c30` |
| Raw local enrollment roster | `f6e5bc98b4da0cc01f03f088b8200b504bd0554a420f6934ea44dd1c1a5f05bb` |

The verifier pins the enrollment roster and checks its key bindings. To authenticate the roster’s origin independently, confirm that fingerprint with the owner through a separate trusted channel. A matching signature establishes a statement by an enrolled key under that trust assumption. The public evidence does not establish independent organizational identities or renew expired execution authority.

The original experiment used **two installations on one Mac**, with local peer enrollment. It produced a planning proposal, **zero bookings** and no physical station action. A second-machine or independent-network trial is a separate checkpoint.
