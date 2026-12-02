# Who can authorize the workshop to write code?

Radik Station–Workshop engineering checkpoint, 2 December 2026.

[Public evidence at the fixed source commit](https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/README.md). The presentation is an editorial companion to the original records.

## Slide 1 — Who can authorize the workshop to write code?

A station asks for a shared maintenance window. The workshop controls whether its models may work

Engineering checkpoint, 2 December 2026

### Speaker notes

- Start with the authority question. The station can send a signed question, but only the workshop owner can authorize local authoring.
- This deck follows one planning case across two local installations on one Mac. It does not present a booking, physical action or independent-network demonstration.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/README.md
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/experiment.xml

## Slide 2 — The workshop kept authoring at zero

The external request reached the workshop before its owner authorized model work

Station: signed a planning question for 35 shared minutes.
Workshop: signed WORKSHOP_OWNER_REQUIRED and named its own Root as next decision owner.
Recorded initial counts: 0 author calls, 0 module installations.
DRS supplied signed discovery. A Root is a local decision authority.

### Speaker notes

- Show the first receipt before showing the result. The workshop signs WORKSHOP_OWNER_REQUIRED and the station signs consumption of that exact disposition.
- The initial zero counters come from the retained execution record. They are historical observations, not new model runs performed by the public verifier.
- The first reply does not claim that the scheduling operation was already discovered or tested. Native discovery and use on both Hosts happened after the local owner decision.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/first_receipt.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/case-replay.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/public_enrollment.json

## Slide 3 — The owner authorized one bounded run

The grant binds the original request and reply to a specific local scope

The workshop owner approves the local run. The workshop Root signs the grant.
Grant terms SHA-256: 6adb6df2e055ba625b49f40c3e28eb0587e482cce250321b9422c849bf7c3414.
Recorded work: 1 live Orchestrator call and 1 live Architect call.
Scope: 0 retries, 0 bookings. Station and DRS made zero role attempts.

### Speaker notes

- The signed grant allows one orchestrator and one architect, zero retries and zero bookings. It also binds the original request digest and the first signed offer.
- The recorded calls completed after the local decision and before the final offer. The public archive exposes the signed grant and selected role accounting. Raw model transports and the owner-dialog record remain in the original engineering kit.
- The grant is historical and time-bounded. Replaying a saved grant does not establish present authority to invoke a model or admit code.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/author-grant.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/case-replay.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/experiment.xml
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/author.wat

## Slide 4 — Same code, two local admissions

Each Host examined the same 86 bytes under its own Root

Same Wasm: 86 bytes, SHA-256 7dd5248b416fc6158d748c0d37b9a8e40781c5d50aca540dc5911dfa1face8f7.
Dynamic task Root: local admission e3376fe0…ba00c4b, 8,000 checked inputs.
Workshop owner’s Root: local admission 9c766ac4…9011a2, 8,000 checked inputs.
On each Host, child input 843 returns candidate 4. Its own immediate parent marks that exact child result /value as USED.

### Speaker notes

- These are two local admissions with different IDs. Sharing module bytes does not carry a prior admission into the other Root. The record does not include a separate attempted foreign-admission replay control.
- The 8,000-input domain contains all 4,096 combinations of two six-bit masks plus 3,904 reserved inputs. It is the declared selector contract, not an exhaustive test of arbitrary calendars or arbitrary generated code.
- The public verifier executes the 86-byte Wasm independently and compares outputs with a reference and both retained trial tables. It does not compile author.wat or rerun native Host admission.
- Input 843 selects candidate 4. Each native parent records its own guest result ID and /value as USED. The signed offer binds the module hash and both parent IDs. The guest, admission and use fields are an unsigned selection from retained logs.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/accepted.wasm
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/author.wat
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/green-exam.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/workshop-exam.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/case-replay.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/final_receipt.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/verify.mjs

## Slide 5 — The station retained both signed outcomes

A linked second request carries the final offer while the first receipt stays intact

First request: workshop signs WORKSHOP_OWNER_REQUIRED and station signs consumption.
Linked second request: the workshop signs the interval [95, 130) minutes from shift start. Its duration is 35 minutes. The station signs its receipt.
Both authentic cross-request offer swaps fail the binding check.
The original run records reopening both receipts with the provider and DRS stopped and no new peer or model call.
Bookings and station-control actions: 0.

### Speaker notes

- The first request had already closed. A new signed request in the same case receives a final offer that references the original request and reply, so the first disposition remains intact.
- Cross-pairing either authentic offer with the other request fails offer_request_binding. Valid signatures alone do not make an offer applicable to a different request.
- The original run recorded reopening both receipts after provider and DRS shutdown without peer redispatch or model use. The local verifier reads those saved files. It does not recreate the service shutdown.
- The signed final offer states [95,130), a 35-minute interval. Private workshop calendars are absent from the public selection, so the verifier cannot independently establish that it is the earliest interval from those calendars. Bookings and station-control actions remained zero.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/first_receipt.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/final_receipt.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/case-replay.json
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/verify.mjs
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/README.md

## Slide 6 — Verify the evidence on your own machine

Download the pinned package, inspect its contents and run the local verifier

Open index.html. Run node verify.mjs from the extracted evidence folder.
No account, dependency install or model call. Publisher checked Node.js 26.
Replay checks 11 signed envelope occurrences, two authentic cross-request offer substitutions and all 8,000 selector inputs against each Host’s retained table.
Scope: saved-record verification and pure Wasm execution. Historical calls and native Host runs remain historical.

### Speaker notes

- Use the pinned README and its public archive rather than a moving branch. The archive SHA-256 is 51166c8c54f888c3f24120c9520eb2eeb27989324141a56ae28d67fcde398c30.
- The verifier checks 11 signed envelope occurrences, representing 10 unique signature values because the same workshop-signed locator appears in both request chains.
- To authenticate the origins of the three local enrollment keys, independently confirm the roster fingerprint f6e5bc98b4da0cc01f03f088b8200b504bd0554a420f6934ea44dd1c1a5f05bb. Including keys in the archive does not establish their external identity by itself.
- The review independently runs the pure Wasm and checks retained signatures, bindings and values. It does not reproduce owner clicks, live model calls, native admission or shutdown. The private calendars are not included.
- Scope: two local installations on one Mac, planning only, no bookings or equipment commands. The public command is documented for Node.js 26 and also passed this curator review on Node.js 24.22.3/Linux.

### Sources

- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/README.md
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/verify.mjs
- https://gitlab.com/radiolaria/radik/-/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/evidence/public_enrollment.json
- https://gitlab.com/radiolaria/radik/-/raw/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/downloads/RADIK_STATION_WORKSHOP_PUBLIC_20261202.tar.gz
