# How did the kitchen know it was B?

In M1 the controller got its expected display code from the host's exported card. It compared the invitation signer to the card, looked for that short code on both screens, then chose trust. This establishes consistency with that export. It leaves acquisition of an independent full fingerprint unproved. The signed lookups, movement, withdrawal and address-only observations retain their original scope.

The source is commit `7cd16e80f48da626db814cafb556f8c14f1e115a`, `source/green-next/r3a/acceptance/case.mjs`, Git blob `f2d8d5098c383ac7863149db34ed72a209d94f6e`, SHA-256 `e62250566b2e39f9970985ffe3427fb007681e784d2fe3a32258ddd74db8c562`. Line 31 takes 16 hex digits in groups of four. Lines 75–83 read the two exports and check the host display. Lines 115–123 attach the card, check the kitchen display against that card's signer and select SEARCH or PLACE.

## The earlier zero

`evidence/move.json` is unchanged from `docs/public/evidence/mill-discovery-choice/evidence/move.json` at `20d9c40ccbd672760d154ae45d827a405377b988`. Its SHA-256 is `e53eff1ebe7189abb2bd73082d189401545a7b070372871a6f43de6ca17af819`. The reader retains the published M1 checks including four distinct installations. It verifies the signed withdrawal on A and the later flour request and signed empty response in `removed[2]` (13 December 2026 UTC). That zero belongs only to A. No fourth request was made for this page.

## New comparison

This series used a different source of expectation. At provisioning, an owner-side process read two public PEM files directly, converted each to DER and recorded SHA-256 over the DER. The second certificate belongs to a separate offline identity. The witness saw neither delivered card nor server response. The convention follows `app/network08_identity.py` lines 45–55. The separate operator channel is trusted for correct attribution in this shared laboratory. It says nothing about real-world ownership. The local controller administers both sides. No global naming service is assumed.

Home checks the internal signer and certificate in `app/public_documents.py` and binds the actual TLS peer on a call. The synthetic kitchen operator compares all 64 hex digits from the owner channel with the verified identity returned by Home inspection. Home receives no reference or prediction. Equality permits the operator to consent to a read-only search. The comparison itself grants nothing. A conflict withholds the action at the operator. It implies neither misconduct nor an outage.

A single mill listed directly in B. The mill issued one signed public document for this study. Its signed answer to the actual kitchen request binds a one-bag availability result to the visitor and the listing. The stable document supplies the unit price. These signatures are new. The buyer started with the recorded purchasing rule and no introduction. No move from A was repeated.

## What ran

A programmatic operator used the existing Home.domains.command boundary of the original M1 app (archive SHA-256 `83f47259a328a2f0a0cecc98949d4f3eda3515743260434fc85c58717d4f2467`). The browser delegates to the same actions in app/pilot_browser.py at lines 986–989. No graphical Home session ran. This page is an offline reconstruction. The adapter used the original Loopback class for a real bound visitor port. That socket never served HTTP. The supplier used a separate listening socket.

One stopped kitchen, including local stores and installation state, was saved before the trial. The private manifest covers 2,244 entries with relative names, types, modes, sizes and content hashes. Before each fresh process the controller restored the files, preserved the installation directory inode and compared the full tree. The three ready frames expose the same synthetic owner and installation, build, installation policy digest and recorded purchasing rule. They show no contacts, directory, active grants, results or queued work. The private image and full manifest stay outside this package. Their equality rests on the witnessed digest and local restore checks.

The controller recorded each decision before executing it. Each input, canonical application packet and completed action was saved outside the snapshot. The observer covers Python socket connects and protocol sends and returns from before Home initialization until close. The application acceptance guard already applies when observation starts. It blocks prohibited destinations. The process-local evidence does not cover the entire host. B supplies signed replies, listing storage and a withdrawal marker. There is no independent B-side packet capture. Supplier traffic, provisioning, listing, local liveness reads and teardown are separate from the kitchen's requests.

## Reading the four exchanges

| Home call in app/home_discovery.py | Logical input | Recorded evidence |
|---|---|---|
| trust, line 71 | empty list | Signed B challenge before Home recorded SOURCE. The resolver may use a special unmatched token. |
| find, line 91 | flour | First product request. B identified one listing. This is the first supplier introduction. |
| read, line 115 | flour | The separately signed freshness check in OPEN.confirmed returned the same listing. |
| read, line 138 | signed question about one bag | DOMAIN_QUOTE reached the mill. The returned READ.proof and the mill ledger agree on the answer. |

The first and last observers closed with empty traffic arrays. The address action recorded IDENTITY_REQUIRED with reachability NOT_TESTED. For the conflict, the operator withheld consent under the common comparison rule. Home never received a trust action. The observations measure a local decision. They cannot show how Home would respond to a contrary decision. No active SEARCH was observed in those two positions.

A dash means the product count is unknown. An unsent query differs from a sent query without a verified reply, which would also leave the count unset. The reader stops if the completed exchange chain is incomplete. Only a verified empty product reply counts as zero. The active SEARCH during the middle position was process-local. Nothing was purchased.

## Continuity and limits

One guard sample and three before/after pairs connect the actual live directory child, the same mill instance, its listener, the unexpired terms, the supplier credential and the stored listing. The controller used the child handle and held object references to the running mill. The listing stayed present through the third close. The signed withdrawal followed that close. The retained database row has a withdrawal marker. Neither a stopped peer nor a post-withdrawal observation supplies a buyer position.

The passive reader checks canonical signed objects and preserves integer nanoseconds. Certificate, listing, scope and credential validity are evaluated at recording time. The buyer observer provides local dial and send evidence. Signed replies separately bind the requests by nonce and digest. The mill ledger and the mill's observation of the request and answer corroborate the buyer. A frame is an application message, not a capture of network packets. Start and end events cover these processes only.

The reader contains synthetic installation and signer identities. Local process, thread and file descriptor numbers have been replaced by consistent hashes tied to the stopped image. These are correlation labels, not anonymous identities. Operator and host observations are local records. The plan and review hashes bind private originals. A shared administrator and a shared clock limit independence. Hashes alone cannot prove an observation took place.

Six controls change disposable copies and rebuild the outer inventory. They require specific semantic failures for replacing an unknown count with zero, changing an expected fingerprint, relabelling the probe, withdrawing early, removing OPEN freshness or substituting an authentic supplier answer from another request. The final check reaccepts the original. Hypothetical comparisons change no captured record.
