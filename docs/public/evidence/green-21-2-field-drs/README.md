# From a discovered menu to a signed kitchen ticket

**Green 21.2 · field session of 3 December 2026 · synthetic funds**

Three participants on three Macs completed a training purchase of one mushroom pizza and three lemonades. The seller published two menu revisions through an external directory (DRS). The customer discovered revision 2 and used its pointer and content hash in a specific order. The bank signed the payment and settlement; the kitchen signed its acceptance of that same order. The preserved records carry **11 independently checkable Ed25519 signatures**.

The result is **21.75 GAME_EUR: 21.31 payable to the seller and a 0.44 bank fee**. Two bank records exported separately from the bank installation match the received copies byte for byte. The kitchen is a separate service identity under the seller's Root. The customer also supplied copies of the order, signed bank statement and signed kitchen ticket. All three matched the corresponding records in this checkpoint byte for byte.

## Inspect the record

- [Download the original evidence ZIP](downloads/RADIK_21_2_FIELD_DRS_TRACE_20261203_V2.zip).
- [Read the original Russian field account](index.html) after downloading; GitLab may display HTML as source.
- [Read the offline verifier](verify.mjs).
- [Inspect the customer's signed discovery reply](customer-found.json), [bank settlement](sale/bank-settlement.json), and [kitchen receipt](sale/kitchen-receipt.json).

The original ZIP is **32,980 bytes**. SHA-256:

```text
8acdb2ec588b8fb230d525ea3b02eb86813e7c19ea7fd38d3eeec6a060adf101
```

## Follow one purchase

| Step | Preserved record | What it establishes |
| --- | --- | --- |
| Publish the menu | [Revision 1](seller/menu-r1-publish-ack.json) and [revision 2](seller/menu-r2-publish-ack.json) | Seller-signed pointers and separate DRS acknowledgments for two publications. |
| Discover the current offer | [Customer FOUND](customer-found.json), matching [the stored VPS result](VPS.json) | The signed directory reply identifies revision 2; the request, nonce and response body match the server copy. |
| Confirm the basket | [Order](sale/order.json) | The exact order uses that pointer, menu hash and revision. The bank and kitchen records bind this order's hash. |
| Record the payment | [POSTED statement](sale/bank-statement.json) and [settlement](sale/bank-settlement.json) | The bank records 2,175 minor units, with 2,131 payable to the seller and a fee of 44. |
| Accept the order | [Kitchen receipt](sale/kitchen-receipt.json) | TICKET_ISSUED for the same order, bound to the exact signed bank statement by reference and hash. |
| Compare participants' copies | [Separate bank export](participants/RADIK_21_2_BANK_13702497.zip) | Both signed bank documents are byte-identical to the copies supplied with the seller's records. |
| Check the customer’s copies | [Original customer export manifest](participants/customer/SHA256SUMS.txt) and [local observation](participants/customer/local-observation.json) | The customer’s order, bank statement and kitchen ticket match the files in `sale/`. The unsigned observation identifies the same order and world. |

A directory result establishes what was found. A bank statement establishes the bank's payment outcome. The kitchen's own receipt establishes order acceptance. Their explicit bindings let a reviewer follow the workflow while retaining each issuer's distinct meaning.

## Verify offline

Extract the original ZIP. Open Terminal in its `RADIK_21_2_FIELD_DRS_TRACE` folder and run:

```sh
shasum -a 256 -c SHA256SUMS.txt
node verify.mjs
```

The curator ran the supplied verifier with **Node.js 24.22.3**. It uses only built-in Node modules, reads local evidence, and makes no network requests, purchases or model calls. The same commands also work from this repository directory.

The verifier checks 11 unique signatures: three directory requests, two seller pointers, two publication ACKs, one FOUND reply, two bank records and one kitchen receipt. It checks the order bindings and the recorded 2,175 = 2,131 + 44 allocation. Signature validation uses the supplied public keys; establishing trust in those keys requires an independently known enrollment or fingerprint. An archive hash or Git commit identifies bytes, not a real bank's identity.

The supplied `SHA256SUMS.txt` covers the 18 original companion files. The new `PUBLICATION_SHA256SUMS.txt` also covers this README and the original downloadable ZIP; its scope is file integrity. In a separate curator check, all three entries in the nested bank manifest passed and the two bank copies matched. Those additional manifest and copy checks are not functions of `verify.mjs`.

### Cross-check the later customer export

From the checkpoint directory in a repository checkout, run this additional check:

```sh
node participants/customer/verify.mjs
```

It checks all four entries in the [customer’s original manifest](participants/customer/SHA256SUMS.txt) against the published bytes, including the customer filename `kitchen-ticket.json` for [the kitchen receipt](sale/kitchen-receipt.json). These are additional copies of existing records. The signature count remains eleven. The original V2 download predates this supplement.

## Field observations and scope

Participants reported using **three physical Macs**. The operator's [VPS export](VPS.json) records three registered player keys and three source IPv4 addresses. [SSH summaries](ROOM.json) record successful key authentications for each seat. The [routing comparison](NETWORKS.json) reports three distinct origin autonomous systems, with agreement between the RIPE and CAIDA-derived results. The publication omits the source IPs, raw SSH log and full routing tables, so those network observations cannot be independently recalculated from this ZIP.

The participants supplied the following MacBook Pro configurations. The hardware summary comes from their About This Mac screens and applies to this session.

| MacBook Pro | Chip | Memory | macOS Tahoe |
| --- | --- | ---: | --- |
| 14-inch | Apple M3 Pro | 36 GB | 26.5.2 |
| 16-inch | Apple M4 Pro | 48 GB | 26.6.2 |
| 14-inch | Apple M5 | 24 GB | 26.6.2 |

The bank's [local export summary](PARTICIPANTS.json) reports one debit and a remaining balance of **58.25 GAME_EUR**. These counters are unsigned observations, not an included full ledger. The local [seller/kitchen summary](sale/LOCAL_VERIFICATION.json) reports one order and one ticket. The signed documents establish the specific recorded outcomes; they do not prove a general exactly-once property.

During this session the customer screen first reported that the bank response was unavailable. Later the customer and seller saw the same kitchen ticket. The independent customer export corroborates the final records. The temporary absence of the bank response is a screen observation.

Participants reported that the 60-second validity window on the signed menu request could expire while the customer typed. A separate live pricing question stopped at `game_allowance_owned_participant` with 0 of 9 attempts used, before sending a model request. Both observations concern Green 21.2. A local kitchen event was retained. No end-to-end OpenTelemetry trace was recorded for this field purchase.

This checkpoint contains the successful field purchase and its discovery records. It does not supply a new restart/recovery experiment, model-call audit, TLS handshake capture, or full OpenTelemetry/packet trace. The menu body and complete tariff admission artifacts are not included. Earlier one-Mac rehearsals and Station–Workshop remain separate experiments with their own evidence.

## Provenance

The 19 source files, their original relative paths, original manifest and original ZIP are preserved byte for byte. This README, the publication manifest and the later customer cross-check were added alongside those files. The archive is a recorded evidence package; running its verifier inspects that record without replaying the purchase.
