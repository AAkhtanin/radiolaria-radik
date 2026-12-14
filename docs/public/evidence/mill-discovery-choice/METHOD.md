# Reading the mill studies

These five records come from separate automated exercises on 13–14 December 2026. All prices are in GAME EUR. The data use integer cents. Keys identify test installations, without a claim about legal identity or real supplier quality. The anonymized setting does not turn the exercise into a human usability study.

## What to inspect

### M1 · Songbo Bu’s discovery question

[move.json](evidence/move.json) contains the mill’s route events, selected buyer journals and Home inputs. A signed publication at A precedes the move. The publication outcome at B was initially UNKNOWN. A signed search at B showed the listing before the seller withdrew at A. A new search at A then returned no match for flour.

The address-only installation recorded IDENTITY_REQUIRED and NOT_TESTED. Its no-dial observation is local telemetry. Another clean installation confirmed the directory, allowed search and submitted the word *flour* with its rule. Its first listing reference appears in the subsequent read. The seller signed the same terms on both routes, with digest `0c1588947292d219aeae9713dcb80a48e65f330358e806c3d1bce6d7edd0dd02`. The training credential confirms the selected *inspected* attribute. One bag at 245 cents fits the 300-cent ceiling. The reader checks directory replies, seller documents, the buyer’s question, the credential and the links between them. The absence of an introduction is limited to the captured input path.

### M2 · Songbo Bu’s decision question

[handoff.json](evidence/handoff.json) has its own buyer and quote. The cook’s receiver document, buyer’s approval and seller’s handoff bind lot WG-18 to one destination and the same terms. The transfer digest is `09265ae6b1697e57b297e3186e229e9d025ed97a5a930cb432a570e6a5cb351f`. The kitchen signed the registration, permission, observation and outcome. The reader checks the embedded local review hashes, decisions, scope and receipt arithmetic. It does not run the kernel again.

| Driver input | Cook role | Stock before → after |
| --- | --- | --- |
| Dry bag, intact packaging. | Accept | 0 → 1 |
| The bag is wet. | Refuse | 0 → 0 |
| Visual inspection completed. | Accept | 0 → 1 |
| Visual inspection completed. | Refuse | 0 → 0 |

Each fork starts with the same stock snapshot and transfer. Each result reopens with its original receipt digest. The closed ports, absence of observed dials, starting snapshot and reopened displays are observer records. The two neutral texts coincide, although their signed observation IDs and grants differ. Never total the four histories. No personal trial or physical inspection is included.

### M3 · Andrey’s extension

[choice.json](evidence/choice.json) preserves the kitchen journal, seller copies of requests and replies, ranking traces, stock views and digests of results reopened in a new process. One kitchen, two independent mills and one local directory ran on one Mac. Before search, the kitchen chose its issuer, required Retail, set a 500-cent cap and required 60 seconds of validity. It wanted a complete pickup total for one 1 kg bag of wheat flour.

The reader follows KITCHEN → SOURCE → SEARCH → OPEN → READ → COMPARISON. It checks both seller copies and the signature on the issue-specific binding to rule, search, read, offer and price document. A seller’s quantity flag alone cannot satisfy the class requirement. It reconstructs each exclusion and compares the remaining totals. It checks the recorded inputs to ranking and each reopened result digest.

| Saved comparison | Lowest eligible total in cents | Reason |
| --- | --- | --- |
| Both, reverse, repeat | 365 each | Two Retail confirmations. Submission order and a repeated reference leave the result unchanged. |
| Ineligible | 425 | The issuer confirms Wholesale for the 365 seller on the second search. |
| Unconfirmed | 425 | Same second search, class proof omitted for the cheaper seller. |
| Low budget | None | Both exceed 250. |
| Tie | 365 and 365 | Two qualifying totals. |
| Incomplete | 365 | The 120 document lacks a complete pickup total. |
| Legacy reading | 365 | Earlier price-only rule, with no class test. The partial total still fails. |

The same signed price documents recur across the first two searches. Each search has fresh replies. Six searches produced twelve reads and nine historical comparisons. Stock views for each seller show 13 bags and zero reserved. History records show no new request in the retained traces. These local observations cannot establish a current offer, global minimum, reservation, payment or delivery. No hidden model calls are needed to check them.

### Separate field observations

- [Wheat](evidence/field-mills.json) covers two sellers and four buyer installations with a temporary remote directory. Signed match counts in time order are 0, 2, 2, 1, 1, 0. Two visitors read both sellers before the recorded restart. North withdrew before the next search. A late buyer read South alone. Five replies cover 425 and 616 cents.
- [Tulips](evidence/field-flowers.json) covers a separate shared directory and compatible clients. Signed counts are 0, 1, 1, 0. Two visitors received 575-cent replies. Each showed 12 available.

These records retain searches and direct reads, excluding connection profiles and transport settings. They support signature, request and count checks. The physical layout, restart and removals come from the operators’ logs. In each study Linux clients ran on one Mac and the directory was on a separate server. The temporary wheat setup admitted a single external client address. No claim covers arbitrary clients, continuous service or a distributed M3.

## Trust and provenance

[origins.json](origins.json) identifies the private input archives, two English page sources, build members and original record files by SHA-256. The five record groups correspond respectively by name to R3A M1, R3B M2, R4 M3 qualified offers, R33 two owners and R33V shared directory. Their private containers are outside this distribution. The public files are selections of original records. SQLite rows for WG-18 were decoded as JSON. Counters and cold-read hashes stand in for unrelated runtime data. Signed payloads retain the protocol’s exact canonical representation. No signed fields have been redacted.

[verify.mjs](verify.mjs) uses the M3 canonical codec and comparison checks. It preserves integer nanoseconds, orders object keys, escapes non-ASCII code units and hashes compact UTF-8 JSON. RSA/SHA-256 covers the purpose, value and version. Self-signed test certificates travel with their messages. Their DER hashes identify signers. An Ed25519 issuer signs its value directly. The historical rules select the public issuer keys. The reader pins the sorted set of 23 certificate fingerprints and three issuer keys. Certificate and document windows are checked at recorded times. Nothing restores trust today.

[manifest.json](manifest.json) lists byte counts and SHA-256 for every packaged file except itself. The reader also checks an edition digest after the semantic checks. A replacement of the entire bundle including its reader requires an outside trust anchor to detect. Obtain the expected archive hash or Git commit separately. A self-signed key cannot independently prove who operated a machine.

## New calculations and negative controls

Run the commands in a clean extracted folder with Node.js 22.12+ and its built-in modules. Tested on macOS with Node.js 26.0.0. There is no dependency on an installation, package registry or network.

```sh
node verify.mjs
node verify.mjs --ceiling 400
node controls.mjs
```

The second command accepts an integer from 1 to 100000 cents. It checks the historical record first and changes only the budget in a separate calculation using the two verified offers and the three supplier conditions. At 400, the 425 fallback drops out. At 425 it qualifies again. A new calculation has no new signature.

[controls.mjs](controls.mjs) requires writable temporary space. It verifies the original, creates four disposable copies and recomputes each outer manifest after changing a reported observation, a stock total, a winner or a signature. Each must fail the corresponding content check before the final edition check. It then verifies the original again. These are tests of the independent reader.

## Fresh Green exercises on Apple Silicon

The original application route requires the matching private Green builds, their pinned runtime, isolated training installations and an approved training issuer. This evidence edition cannot launch them. The public installer is a different build. The Python files are exact application sources for inspection, with internal dependencies deliberately omitted. Only the Node commands above are standalone.

With those prerequisites, use new isolated states for each study and fresh test identities. Keep signing keys at their owning installations.

1. In [Discovery](source/m1/home_discovery.py), publish through A, confirm visibility at B and withdraw at A. Try the B address alone, then use a clean buyer to verify B and search for flour under the inspected rule. Read the mill directly.
2. In [Pickup](source/m2/home_pickup.py) and [the document contract](source/m2/home_pickup_wire.py), approve the terms, register the signed handoff and isolate the kitchen. From separate copies of that initial training state, grant the cook scope, supply an observation and choose acceptance or refusal. Reopen the signed receipt in each history.
3. In [Choice](source/m3/home_choices.py) and [Public terms](source/m3/home_public_terms.py), set the rule before discovery. Collect two all-in quotes, then obtain new replies on the same terms with a different class binding. Compare and reopen both results. Keep any transactional capability disabled.

These steps describe the original local route. No live directory, credentials, working profile or external deployment is supplied.
