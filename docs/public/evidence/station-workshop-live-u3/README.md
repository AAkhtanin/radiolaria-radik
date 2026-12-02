# Who could authorize the workshop to write code?

On 2 December 2026 a station asked a workshop for the earliest 35 minutes when a technician and test stand would both be free. The station could sign the question. The workshop returned a signed `WORKSHOP_OWNER_REQUIRED` response. At that point the workshop had made zero author calls and installed zero modules.

After a separate local decision by the workshop owner, the workshop Root signed a grant for one orchestrator and one author. The author supplied the missing operation. Two local Hosts admitted the same Wasm independently. Each parent used the exact return of its own child. The station accepted the workshop’s signed offer for **[95, 130) minutes from shift start**. Bookings and station-control actions remained at zero.

[Presentation (PDF)](presentation/PRESENTATION.pdf) · [Editable slides](presentation/PRESENTATION.pptx) · [Evidence map](presentation/EVIDENCE_MAP.md)

## Read the case

1. Open [index.html](index.html) in a browser from the extracted folder. Expand the three decisions and the two native returns. It works offline.
2. Give [experiment.xml](experiment.xml) to an automated reviewer. It contains the original case, the two local admissions, both child/parent pairs and the result.
3. Compare the [first signed receipt](evidence/first_receipt.json), the [workshop grant](evidence/author-grant.json) and the [final signed receipt](evidence/final_receipt.json). The first request was already closed. A new signed request in the same case linked the original question and offer to the final proposal.
4. Read the [independent review of the original engineering kit](INDEPENDENT_REVIEW_EN.txt) for a second account, including how the reviewer independently recomputed the interval from the workshop calendars.

## Replay the public evidence

Extract the complete download, keep its directory structure and run the following inside the folder containing this README. Node.js supplies the crypto and Wasm runtime. This replay was checked with Node.js 26 and requires no installation of dependencies, account or model access.

```sh
node verify.mjs
```

| Check | Evidence and expected result |
| --- | --- |
| Who decided? | Eleven Ed25519 signatures cover the two request chains and the workshop grant. The station signed the questions and their consumption. The workshop signed the two offers and its own grant. The directory signed discovery. |
| Can a genuine offer be moved between requests? | Cross-pair each of the two authentic offers with the other question. Both combinations fail the request-binding check. |
| Which code ran? | The two recorded admissions use the same [Wasm bytes](accepted.wasm), SHA-256 `7dd5248b416fc6158d748c0d37b9a8e40781c5d50aca540dc5911dfa1face8f7`. The [author’s WAT source](author.wat) is also included. The verifier executes the Wasm and compares its output with an independent reference and each Host’s 8,000 recorded trials. |
| Did the parent use the child? | Input 843 returned candidate 4. Each parent marked its own child’s exact result ID and output field `/value` as `USED`. The signed offer binds both sets of result IDs. See the [execution record](evidence/case-replay.json). |
| What persisted? | The original run recorded a passive reopen of the same two receipts after the workshop and directory had stopped. The public replay reads the retained records on disk. |

## Scope and trust

The original run used two Green installations on one Mac, local peer enrollment, one live workshop orchestrator call and one live workshop author call. The offers were planning documents. The 8,000 inputs cover the specified finite selector domain, including its reserved inputs. They establish agreement with the reference for this particular operation. A more complex domain needs checks for its own contract.

The original XML, two receipt files, workshop grant, public enrollment, author source and Wasm are reproduced byte for byte. The unsigned [execution record](evidence/case-replay.json) selects fields from the original logs and gives source digests. The trial tables support replay of the admitted module. Private calendars, local owner-dialog records and raw model transports remain in the engineering kit. The independent review describes that fuller kit. The public replay verifies the signed interval and the recorded parent/child links. Recalculating calendar availability from source requires the original calendars.

The [local enrollment roster](evidence/public_enrollment.json) has SHA-256 `f6e5bc98b4da0cc01f03f088b8200b504bd0554a420f6934ea44dd1c1a5f05bb`. Confirm this fingerprint separately with the owner to establish the origin of the three enrolled public keys. In the original XML, `StationConsumption/@signer` identifies the workshop as offer signer. In the final receipt, `consumption.signature.owner_root_id` separately identifies the station that accepted it.

Original engineering kit SHA-256: `aa4779c2994e62bf957ca6f7f023d1c1112855343dba17744810b544079b9570`. The public download contains the files described here and has its own digest.
