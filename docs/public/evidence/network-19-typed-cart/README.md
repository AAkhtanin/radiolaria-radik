# Three live calls, one authorised purchase

## NETWORK-19: from a model-selected cart to separate bank and kitchen outcomes

A checkout crosses several decisions. The customer chooses a basket, the bank records a payment, and the merchant accepts the order. A lost bank acknowledgement leaves the customer uncertain; it does not make another debit appropriate.

This Radik checkpoint follows one actual typed model result through that entire path. Three live customer-role calls selected one mushroom pizza and three lemonades. The exact selection survived native checking, review, signed transfer and recipient-side repricing. A separate one-use purchase mandate then led to **one debit of 22.10 GAME_EUR and one kitchen ticket**. When the bank's acknowledgement was withheld, a read recovered its original signed payment record.

The model's accepted answer, the customer's authority to buy, the bank's outcome and the kitchen's acceptance remain separate, linked records. The full path is inspectable in the supplied evidence.

### Start here

| Visitor action | Current entry |
| --- | --- |
| Inspect the recorded **22.10** purchase | [Download the offline HTML with the three role returns](https://gitlab.com/api/v4/projects/88689830/repository/files/docs%2Fpublic%2Fevidence%2Fnetwork-19-typed-cart%2Fcheckout.html/raw?ref=checkpoint%2Fnetwork-19-typed-cart-2026-12-02) or [verify the saved records on Apple Silicon](REPLAY.md). |
| Start a fresh offline training game | Download the [Mac/Linux distribution](https://gitlab.com/api/v4/projects/88689830/packages/generic/release-assets/network-19-typed-cart-2026-12-02/MAC_CLIENT_AND_LINUX_DRS.tar.gz), extract it into a writable folder and open `Network 19/Mac_client/Open Green.command`. Select **Training Pizzeria**. This runs the controlled **67.00 GAME_EUR** scenario. |
| Make a new live shared-world purchase | An independently tested visitor setup is pending. The captured checkout used fresh enrolment, a role-call allowance and a separate single-use purchase mandate. |

- [What was installed, where it ran, and who controlled each component](DEPLOYMENT.md)
- [Claims and the exact records that support them](EVIDENCE_MAP.md)
- [Verify the recorded run on the pinned Mac runtime](REPLAY.md)
- [Source, build and download identities](PUBLICATION.json) and [file-by-file correspondence](SOURCE_MAP.json)
- [Accepted application code](https://gitlab.com/radiolaria/radik/-/tree/9842ca5f930a864c8fdb49733fd389b9ced826e8/source/network-19/application) and [the 17-file change](https://gitlab.com/radiolaria/radik/-/compare/a6f9948f53b6c93040d091ace77fc50316d8f0a6...9842ca5f930a864c8fdb49733fd389b9ced826e8)
- [Original experiment summary](REPORT.xml)

[Download the public evidence for the recorded checkout](https://gitlab.com/api/v4/projects/88689830/packages/generic/release-assets/network-19-typed-cart-2026-12-02/RADIK_NETWORK_19_PUBLIC_EVIDENCE_20261202.tar.gz). The versioned download contains the records and verification material. Use the published archive URL and checksum in `PUBLICATION.json`; a moving development branch is not the identity of this experiment.

## One request, one recorded outcome

The customer asked for one mushroom pizza to share among three people and a lemonade each, with a budget of 23 GAME_EUR. Menu revision 3 supplied the prices. The model selected item names and quantities; the native computation supplied and checked the prices.

| Item | Quantity | Unit price | Total |
| --- | ---: | ---: | ---: |
| Mushroom pizza | 1 | 14.60 | 14.60 |
| Lemonade | 3 | 2.50 | 7.50 |
| **Basket** | | | **22.10 GAME_EUR** |

The bank recorded **21.66 payable to the merchant** and **0.44 bank fee**. The customer's balance moved from 80.00 to 57.90. The kitchen ticket binds the specific signed payment statement for this order.

| Recorded observation | Customer balance | Debits | Orders | Kitchen tickets |
| --- | ---: | ---: | ---: | ---: |
| Before purchase, including a declined controlled proposal | 80.00 | 0 | 0 | 0 |
| Bank acknowledgement withheld | 57.90 | 1 | 1 | 0 |
| Purchase completed after reading the bank's prior outcome | 57.90 | 1 | 1 | 1 |
| Participant UIs/history reopened | 57.90 | 1 | 1 | 1 |

Amounts use synthetic GAME_EUR. A ticket records the simulated kitchen's acceptance, not cooking or delivery.

## How the result crosses the decision boundaries

Discovery identifies the participant's current service information. The signed menu and its revision supply the source for the task. The three customer roles produce and review a structured cart; native checking binds its quantities and prices to that source. A signed transfer carries the accepted product to the recipient, which checks and prices it again.

That transfer has no payment effect. The customer separately authorises a one-use mandate for the exact checked proposal. The bank owns its ledger update; the kitchen separately owns its ticket. The missing bank acknowledgement is resolved with a read of the original outcome. Reopening saved history reads records without reviving an execution grant.

This experiment was deliberately admitted for one exact 22.10 basket. The response schema allowed other quantities and clarification, and the model's actual selection is retained. A separate controlled alternative basket reached 31.70 and did not inherit the 22.10 purchase permission. This is a bounded live product-to-effect experiment, not an unrestricted shopping benchmark.

## Which calls and controls belong to this result?

The successful live run used **three calls**: Orchestrator, Architect and Critic of the customer. The pizzeria, bank, kitchen and DRS made **zero** model calls in that run. Their services processed the verified products and owner decisions.

Separate controlled ACCEPT, REVISE, ALT and CLARIFY cases used no external provider calls and made no purchases. Earlier failures remain in the evidence: three informational role calls did not create a usable cart, and one later response was refused by the Host. The cumulative accounting is four prior calls plus three current calls. Those older attempts are not presented as part of the successful three-call run.

## What you can inspect and verify

The retained request bodies, structured outputs, native work results, review decisions, signed transfer, one-use mandate, bank records and kitchen ticket preserve the links from the selected basket to the final order. The passive verifier uses the exact packaged Mac runtime and reads these saved records. See [REPLAY.md](REPLAY.md) for commands and the bootstrap pin.

A separate read-only curator check verified seven selected Ed25519 decision/outcome envelopes and the signed product transfer, the three request/return binding chains, and the integer accounting. Three in-memory amount changes with coordinated hash recomputation were rejected by signature verification. That partial check is distinct from executing the shipped semantic/native verifier.

## Choose the right mode

| Mode | Result |
| --- | --- |
| **Inspect or verify this record** | Examine the accepted 22.10 live run without new model calls, payment or authority |
| **Run the packaged offline training** | The current `Open Green.command` opens the separate controlled 67.00 teaching scenario described in its `START_HERE.txt` |
| **Conduct a new live checkout** | Requires the current shared-world procedure, new owner admission, account access and a separate purchase mandate; it is not what the passive replay command does |

The current package does not advertise the third mode as a one-click public reproduction of this recorded sale. Publication metadata states which entry points are supported for this version.

## Conditions of this checkpoint

The accepted run used one developer-controlled Apple Silicon Mac, three participant installations and an ARM64 Linux DRS in Docker Desktop. Peer endpoints were loopback. The browser UI connects to a local installed runtime; model requests go to the external model API. [DEPLOYMENT.md](DEPLOYMENT.md) names the components and stores.

The archive establishes recovery of the withheld bank acknowledgement and reopening of the three participant UIs/history. It does not establish a full bank/kitchen service restart, checkout through a public VPS, a second physical Mac or independent operating-system administrators. Those require their own recorded runs.

The recorded privacy audit covers the three actual customer request bodies and reports zero matches for its tested private markers. The private marker set is not supplied for an independent rerun of that detector. The published keys allow verification of this experiment's signatures; real-world bank identity must be established separately.

Source changes for the NETWORK-19 typed-cart repair are confined to application integration and reuse the reviewed native runtime packaged with this build. Exact source/build/archive identities are recorded separately in `PUBLICATION.json`.
