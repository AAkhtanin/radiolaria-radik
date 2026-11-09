# Stage08 AUTH boundary and separate recovery route

Current status: **AUTH_ONLY_SOURCE_READY_OWNER_RECOVERY_REQUIRED**. The grant
remains expired; the separate owner recovery route is independently verified to
the pre-authorization boundary, and authorization has not been executed. The owner
operation `ee00a10e-6b76-4e0e-9512-da353cd87523` actually ran and stopped with
`AUTHORIZATION_REQUIRED` at the existing-grant boundary. Its reservation is
consumed. Neither that operation nor the earlier `71a8e4d5-a6b2-478e-94b5-7d9c103f0821`
operation is reusable. This document issues no Stage08 owner admission and no
successful actual or `FULL_MINIMAL_STAND` acceptance.

## Preserved failed actual

The terminal receipt records **14.078060834 seconds** wall time, child PID 33702,
exit code -2 and zero native elapsed time. It confirms child reap, process-group
closure, complete raw tails and released lock. Application bootstrap and its
source/callback observations were reached; model-client creation, normal-session
creation and session commands were not reached. Console and legacy ledgers
remain at 59 and 16 attempts, with five UNKNOWN rows each and no active attempt.
The earlier failed receipt retains its distinct historical unconfirmed-reap
flags; the later closure does not rewrite it.

The delivered failure archive remains unchanged:

- `/Users/admin/Downloads/Radik/RADIK_RETURN_20261023T182650.510283Z.tar.gz`
- SHA-256 `551a738a23cb06da34ed83f1a36cc9e669d2ea5d01b9757dbc1842f598112b72`
- 2,680,374 bytes; 355 payload files and 356 verified tar members.

The authoritative independent review is root
`review/stage08_full_minimal_stand_passage/v01/auth_repair_04/failed_auth_actual_independent_review.json`,
SHA-256 `5deec3a10d3876fcad790b2aa05e428147165b051fc773a426a71112ed3f3b11`.
It binds the receipt, reservation, delivery and preserved copies. Successful
delivery does not mean successful Stage08 execution. No file outside the exact
archive manifest is claimed as an archive member.

The original primary failure omitted grant presence, expiry and scope details.
It therefore did not by itself distinguish an absent grant from expiry or
insufficient scope. The separately admitted **AUTH_CHECK_04** now identifies the
current blocker: the existing grant is present and has the required scopes, but
it is expired. The normal PlanAuth no-refresh inspection observed expiry
`1792701439` (`2026-10-22T20:37:19Z`) at `1792781336`
(`2026-10-23T18:48:56Z`), with **-79,897 seconds** remaining. It returned
`AUTHORIZATION_REQUIRED`, operation `grant`, `eligible=false` and
`owner_window_covered=false`. This public diagnosis does not rewrite the older
failure record. No credential values are included in this document.

The safe result is root
`review/stage08_full_minimal_stand_passage/v01/auth_repair_04/AUTH_CHECK_04.json`,
SHA-256 `aec75f84860d76821e5e976624d1b800d48cd52719a783cbea068290b83eb4d8`.
The actual check took **0.354504 seconds** and exited 2 for the expected refusal;
its result is CLOSED, child reaped and process group closed, with no cleanup
uncertainty. It made no AUTH HTTP, refresh or browser call and created no
Stage08 reservation. Only the bounded safe projection is retained; raw streams
and private-value hashes are not retained.

## Why the old commands are insufficient

Installed `config/launch.py --status` reads stored public status and a model
ledger. It does not construct PlanAuth or check current grant usability.
The installed `review/transport/radik_owner_start.py` parses `--recover-auth`,
but its installed-profile dispatch requires `--console` before the older
AUTH-only branch is reached. Under the selected Stage05 profile, that old
recovery invocation is not a working AUTH-only route. Removing profile checks
or entering an exam to reach authorization would not be an appropriate repair.

The new standalone entry is candidate `config/plan_auth_only.py`. Its exact
[independent source review](auth_only_source_review_04.json) has SHA-256
`8ac5c94ff49bee1852247f208b948a5b9938a515c3a5ba5d980d059a8fa9865c` and status
`ACCEPTED_AUTH_ONLY_NO_EXAM`. It pins exactly seven source modules before
imports: `config/plan_auth_only.py`, `app/__init__.py`, `app/plan_auth.py`,
`config/application_profile_gate.py`, `config/stage08_profile.py`,
`review/transport/plan_dependencies.py` and `review/transport/direct_plan_gate.py`.
It verifies loaded origins and a fresh absent bytecode-cache path under
`-I -S -B`. The installed eligibility gate remains effective. It creates no
Stage08 context and does not substitute a fake OWNER context or a test predicate.

## Inspection and explicit authorization have separate effects

Existing-grant inspection calls the real
`PlanAuth(project, allow_refresh=False).connection_receipt()`. It performs no
AUTH HTTP, refresh, browser opening, catalog request or inference. Only the
standard private-store API reads and validates its own grant, registration and
host records. Existing lock bookkeeping and registration-directory fsync retain
their normal semantics; inspection does not replace credential records.

Public output contains only curated status/operation, grant presence, required
scope presence, expiry, observation time, remaining seconds and the bounded
eligibility decision. Unvalidated facts remain null. Tokens, connection identity,
JWT, raw scope lists, authorization URLs and arbitrary exception text are not
returned. A check of local grant validity is not proof of remote inference
entitlement.

The normal no-refresh predicate rejects a grant expiring within 120 seconds.
The standalone entry additionally requires **7,950 seconds** of remaining
validity for a future owner window: the conservative 7,800-second operation cap,
30-second cleanup cap and 120-second freshness threshold. This is a coverage
condition, not a measured runtime requirement or a promise about issuer token
lifetime. Role requests still reread current grant eligibility before reserving
a model attempt and recheck expiry before HTTP; inspection cannot restore a
consumed operation or grant permission to an expired request.

The entry prepares distinct `--authorize` and `--recover-auth` branches.
Selection depends on the actual validated registration/grant presence.
`--preflight-only` checks the chosen branch and installed dependencies, then
stops before browser or AUTH HTTP. Only an explicit owner invocation without
that flag may authorize or recover; it finishes with another no-refresh grant
inspection and never continues into Stage08, catalog, model, Work, E, SAVE or
an archive publisher. No owner authorization is performed by source review.

## Verified owner recovery command

AUTH_CHECK_04 is an actual successful diagnosis of an ineligible expired grant,
not an authorization success. **AUTH_ROUTE_04** verified the exact
`--recover-auth --preflight-only` route through the real installed profile,
pinned dependency verification and validated registration/grant checks in
**0.872640375 seconds**. It closed and reaped its process group and stopped before
`authorize_owner`, browser, AUTH HTTP or refresh. Its authoritative independent
review is root
`review/stage08_full_minimal_stand_passage/v01/auth_repair_04/recovery_route_independent_review_04.json`,
SHA-256 `4fabaec37b6879297aeafe8052c7d87004aaaca9da0c316d115d887337d3413c`.
That review binds result SHA-256
`ed1903d395eb3735299289a66c87698ee8d49a94a53a0425c3a0b6ea4cf36093` and the
following owner command. It differs from the tested argv only by removing
`--preflight-only`. The source remains the exact seven-pin review above.

```sh
/Users/admin/Projects/RadiolariaRadik/.venv-plan/bin/python -I -S -B /Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/candidate_checkout/config/plan_auth_only.py --review-sha256 8ac5c94ff49bee1852247f208b948a5b9938a515c3a5ba5d980d059a8fa9865c --recover-auth
```

The owner command intentionally omits `--preflight-only`: when the owner invokes
it, it may open the standard authorization flow. The agent has not run that action.
It terminates after a fresh no-refresh grant check and does not launch an exam.
A newly valid grant still must cover the separate 7,950-second conservative
future-owner window; current validity and sufficient remaining lifetime are
distinct checks. This AUTH command issues no new Stage08 admission and cannot
reuse either consumed owner identity. Authorization-server success and the
resulting lifetime are not promised by route verification. If final eligibility
remains false, the command refuses readiness and creates no owner identity.

AUTH_PARENT_04 additionally reached the real pre-reservation grant gate under
the owner lock. It refused the expired grant in **0.396752875 seconds** with no
Stage08 reservation or evidence writes. Five explicitly synthetic expiry
controls passed. The independent result is root `review/stage08_full_minimal_stand_passage/v01/auth_repair_04/parent_precheck_independent_review_04.json`, SHA-256 `1290ed573002d0a163b22ad777e2b969e13eb2e6365e4c76b1fb4a40aac2ddf0`. This is a direct real AUTH gate control plus static ordering in `supervise`, not a full future owner admission or invocation. The synthetic controls do
not substitute for the actual existing-grant observation or authorize a scenario.

Final cumulative engineering charge is **484.365773335 seconds**, leaving
**415.634226665 seconds** of the original 900-second budget. This AUTH passage
adds **37.316986834 seconds**, including a five-second finalization allowance;
packaging is separate. No previous allowance, failed attempt, reservation or
UNKNOWN history is reset. Final delivery is recorded separately, without claiming
that authorization itself has succeeded.

Accepted Stage04–07, immutable reference, previous reviews, reservations,
UNKNOWN entries and CLOSED quotas remain preserved. The full Stage08 dossier
retains earlier source-readiness decisions as history; this AUTH boundary is the
current blocker. A fresh future Stage08 identity and independently reviewed
admission remain separate from fixing authorization.
