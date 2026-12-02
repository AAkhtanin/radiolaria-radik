# Evidence map

Paths in this page refer to the downloaded NETWORK-19 evidence archive. They identify records, not live endpoints or authority grants.

## The supported result

| Claim | Inspect | What the record supports |
| --- | --- | --- |
| Three current live customer-role calls | `REPORT.xml`, `evidence/records/live_proof.json`, `evidence/records/live_task_chain.json`, `evidence/live/WIRE_PRIVACY.json` | One accepted O/A/C round; other participants made zero model calls |
| The actual model-selected basket reached the order | `evidence/records/live_accepted_result.json`, `evidence/records/live_proof.json`, `evidence/records/author_2.json`, `evidence/records/proposal_2.json`, `evidence/records/proposal_work_2.json`, `evidence/records/order.json` | Exact cart/product/Work/review/transfer/recipient joins, not narrative alongside an unrelated payment |
| Model admission was not a purchase mandate | `evidence/records/live_owner_role_decision.json`, `evidence/records/mandate.json`, accepted product/effect fields | The task was prebounded to the 22.10 scenario; a separate one-use owner mandate binds the precise checked recipient proposal |
| One bank outcome and a separate kitchen outcome | `evidence/records/merchant_settlement.json`, `evidence/records/wallet_read_response.json`, `evidence/records/kitchen_ticket.json`, `evidence/records/kitchen_full_outcome.json` | Same order; kitchen and settlement bind the exact signed payment statement |
| Bank reply recovery | `evidence/records/wallet_read_response.json`, `evidence/RESULT.json` | A duplicate READ returned the original signed `POSTED` record; the debit count stayed one |
| Stable recorded counts after UI reopen | `evidence/RESULT.json`, `evidence/records/live_closure.json` | Three participant UIs/history were reopened; no additional recorded order, debit or ticket |
| Arithmetic | `evidence/records/merchant_settlement.json`, `evidence/records/order.json`, `REPORT.xml` | 2210 gross = 2166 merchant net + 44 fee; customer balance 8000 → 5790 |
| Current source and location | `evidence/records/roster.json`, `linux-drs/service-inventory.json` in the separate distribution, distribution build inventories | One Mac, three installations, ARM64 Linux discovery in local Docker Desktop; loopback endpoints |
| Separate negative/alternative controls | `evidence/accept/`, `evidence/revise/`, `evidence/alt/`, `evidence/clarify/`, the saved `OBSERVED.json` and `CONNECTED_PASS.json` controls | Zero external provider calls and zero purchases in those controlled cases |
| Earlier failures preserved | `evidence/records/prior_no_sale.json`, `evidence/review/prior_wire_refusal.json`, `REPORT.xml` | Three old informational calls plus one old Host refusal; neither created a sale |
| Three-body marker audit | `evidence/live/WIRE_PRIVACY.json` | Original audit reports no tested private markers in three retained current customer request bodies |

The saved qualification report includes an 8000-input tariff check. The shipped passive verifier checks its recorded result and bindings; it does not execute the WASM module over all 8000 values again.

## How to read the recovery sequence

`afterCut` has one debit, one order and **zero** tickets. The original bank outcome is then obtained by READ; the purchase completes and the kitchen records one ticket. `afterReopen` reads the retained history with one debit, one order and one ticket. These are different observations. A banking outcome cannot stand in for the kitchen's later acceptance.

UI/history reopening is not evidence of a full bank/kitchen/DRS restart. If a later service-restart record is added, it must carry its own run identity and retain the distinction.

## Verification layers

1. **Bytes:** manifest, sizes and SHA-256 bind the selected files to a downloaded version. A manifest alone does not establish who published it.
2. **Signatures and joins:** keys, envelopes, exact request/product references and order links allow a reader to verify consistency of the recorded experiment. Public keys need a trusted publication path or independent key pins for stronger identity claims.
3. **Packaged passive semantic/native check:** `verify_recorded.py` uses the pinned Mac runtime and saved observations. Its commands are in [REPLAY.md](REPLAY.md).
4. **A new live reproduction:** requires current local owner decisions and a fresh run. Reading the old file or copying an old signed result grants none of those permissions.

A separate curator check covered seven selected Root envelopes, the signed live transfer, four key sets, three request/return binding chains and the integer accounting. It rejected three coordinated amount/hash mutations. Its scope was partial; it did not execute the application, repeat model calls, run the original Mac verifier or reconstruct the private marker set.

## Run identities

| Identity | Value |
| --- | --- |
| Accepted Mac build-manifest SHA-256 | `e216f26a27e8310c1bfc2cdbc5f738c18969bd26b1c6c220d39ac5bb442309c7` |
| Linux service inventory SHA-256 | `d3dca69ffd98bd79cb54333baca3ccbbe6fb28ae9d1cdd11067543b8cecf2434` |
| Task | `radik-task:30f433d230e84191ae0f7ca58e85a0e3` |

The authoritative task, result, world, order and ticket identifiers are retained without shortening in `REPORT.xml` and `PUBLICATION.json`. Build hashes are not Git commits; the publication records source commits separately.
