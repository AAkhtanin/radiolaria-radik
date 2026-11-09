# Prepared finite ordinary Stage08 route

This document describes prepared source. It does not issue a regular admission,
run an owner operation or claim `FULL_MINIMAL_STAND`. The regular route becomes
eligible only after independent acceptance of the connected Stage08 actual and
separate issuance of fresh operation authority. The accepted Stage04–07 scopes
and all `AFTER_MINIMAL_STAND` directions remain unchanged.

The supported profile combines one comparison task and approved source revision,
one secondary informational topic, qualified experience, a local informational
peer, finite archive-label capability, final native composition and one current
local SAVE. It is not arbitrary-domain authoring or an unbounded console.

## Future launch

From `/Users/admin/Projects/RadiolariaRadik`, the prepared launcher accepts this
argument structure. `FRESH_OPERATION_ID`, `FRESH_ADMISSION_SHA256` and
`FRESH_SAVE_SCOPE_SHA256` are unissued placeholders, not usable authority:

```sh
/Users/admin/Projects/RadiolariaRadik/.venv-plan/bin/python -I -S -B /Users/admin/Projects/RadiolariaRadik/review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/regular_terminal.py --admission state/stage08_regular_admissions/FRESH_OPERATION_ID.json --sha256 FRESH_ADMISSION_SHA256 --save-consent FRESH_SAVE_SCOPE_SHA256
```

The [regular parent](regular_terminal.py) pins its source and validates authority
before creating a reservation or child. It holds the existing owner lock and
reuses the exact [owner process monitor](owner_terminal.py). Its child follows
the same ordinary console entry with `--stage08-regular`, inherits stdin and
uses the canonical TaskStore, task-round budget and native consumers. The parent
prints supported command syntax, bounded progress and verified command-completion
references. Raw child streams remain in the operation's terminal directory.

Each future launch needs a new 32-character lowercase hexadecimal operation ID,
its UUID representation and the corresponding 12-character run ID. Neither the
failed exam operation `71a8e4d5a6b2478e94b57d9c103f0821`, the current successor
`ee00a10e6b764e0e9512da353cd87523`, nor an earlier regular operation can be reused
as regular authority. The regular parent does not invoke the exam RETURN selector or
claim automatic archive publication; it closes its own receipt and reservation.

## Commands and parameters

Send one UTF-8 JSON object per line, bounded by 4,096 bytes:

```json
{"action":"create-primary","parameters":{"sources":"comparison"}}
```

Both the labelled exam input source and ordinary stdin use
[the same parser, schema and prerequisite dispatcher](../../../config/stage08_commands.py)
and [the same application handlers](../../../app/stage08_session.py). Every
action is one-shot within an operation. Unknown fields or actions, duplicate
JSON keys, wrong parameter types, unadmitted logical names, missing prerequisites
and repeated mutations are refused before the handler mutates state. A refusal
ends the operation through the common failure/cleanup path; it is not a free
retry. Parameters below are exact supported values, not examples of a wider
parameter space.

| Action | Exact `parameters` | Required completed actions | Result |
|---|---|---|---|
| `create-primary` | `{"sources":"comparison"}` | None | Intake the admitted comparison sources and create the primary task. |
| `run-primary` | `{"task":"primary"}` | `create-primary` | Execute the primary cold role round and native consumers. |
| `qualify-experience` | `{"task":"primary"}` | `run-primary` | Consume and observe qualified experience from the primary result. |
| `switch-topic` | `{"sources":"archive-desk"}` | None | Create and select the secondary informational task. |
| `run-secondary` | `{"task":"secondary"}` | `switch-topic` | Execute the secondary cold role round. |
| `return-primary` | `{"task":"primary"}` | `run-primary` | Select the primary task and recheck retained memory under current eligibility. |
| `use-experience` | `{"task":"primary"}` | `qualify-experience` | Run the existing qualified-experience consumer and strategy-history checks. |
| `change-source` | `{"source":"comparison-left","revision":2}` | `run-primary` | Apply only the admitted replacement bytes to the same logical source. |
| `continue-primary` | `{"task":"primary"}` | `change-source` | Execute the source successor and selective informational delta, at most one E. |
| `peer-current` | `{"source":"rowan-support"}` | `continue-primary` | Obtain and consume current local peer material bound to the primary result. |
| `archive-label` | `{"source":"archive-shelf"}` | `continue-primary` | Admit and consume the finite capability for the admitted archive source. |
| `compose-final` | `{"task":"primary"}` | `peer-current`, `archive-label` | Validate all current input/result links and execute final native composition. |
| `save-once` | `{"scope_sha256":"FRESH_SAVE_SCOPE_SHA256"}` | `compose-final` | Validate current accepted output, Root, sources, consent and one-target scope before the native effect. |
| `peer-revoke` | `{"source":"rowan-support"}` | `peer-current` | Revoke current use of the peer material while preserving history. |
| `cancel-pending` | `{"sources":"archive-desk"}` | `switch-topic` | Create and cancel a pending task using the secondary sources; no in-flight model cancellation is claimed. |
| `replay` | `{"evidence":"current-session"}` | `compose-final` | Check the captured evidence and seal without re-execution or restored authority. |
| `exit` | `{}` | None | Close the ordinary session when no task is active. |

For `save-once`, replace the placeholder with the exact scope digest already
bound by this operation's admission and CLI consent. There is no arbitrary target
or grant parameter. The handler retains the finite repeated-SAVE refusal control;
it verifies the consumed quota without a second executor dispatch.

Prerequisites express current action dependencies, not the exam's ordinal order.
For example, peer and archive consumers may run in either order; the secondary
topic may be created first; an approved source may change without first performing
the experience demonstration; peer material may be revoked before SAVE. Current
eligibility is still checked by the real consumers. Revocation cannot be bypassed
by having completed an earlier command.

`exit` or EOF may close an incomplete ordinary session. Its report is
`ORDINARY_SESSION_CLOSED` and its parent receipt is `ORDINARY_CLOSED` if closure
succeeds. Neither status asserts that an exam, one E, one SAVE or all acceptance
criteria completed. Ordinary input waits consume operation wall time but do not
open a native span; command execution uses bounded native spans. Provider timing
and the shared cleanup deadline retain their existing semantics.

## Fresh authority and logical inputs

The future admission is data at
`state/stage08_regular_admissions/FRESH_OPERATION_ID.json`. Its exact reference
must carry schema `radik.stage08.regular_admission.v01`, status
`READY_FOR_ONE_FINITE_REGULAR_OPERATION` and `session_mode: INTERACTIVE`.
The [regular gate](../../../config/stage08_regular.py) requires:

- Independently accepted Stage08 actual evidence for the exact source profile,
  including the accepted final console ledger; acceptance alone grants no new
  execution or SAVE permission.
- A separate independent regular command review with a nonempty author distinct
  from `/root/stage07_recovery_reviewer`, bound to the fresh admission and actual
  acceptance. A draft, missing author or expired admission is refused.
- A fresh immutable snapshot of the persistent console ledger. It must preserve
  the accepted prefix and contain neither the new operation ID nor run ID. The
  parent compares it with current bytes under the owner lock; historical UNKNOWN,
  reservations and CLOSED quotas are not reset or acknowledged.
- Current issuance and expiry, exact source/profile and guarded-state references,
  and a fresh operation reservation. The full admitted operation must fit inside
  its validity period. An existing usable private grant remains necessary;
  automatic AUTH refresh is disabled.
- A separate exact SAVE scope at
  `state/stage08_regular_scopes/FRESH_OPERATION_ID.json`, mode
  `OWNER_STAGE08_REGULAR`, root `root:stage08:regular:FRESH_OPERATION_ID`, quota
  `state/stage08_save_operations/FRESH_OPERATION_ID`, and target
  `workspace/stage08_FRESH_OPERATION_ID/output/accepted_live_FIRST12.txt`.
  Its digest is both the CLI consent and `save-once` parameter. The target cannot
  be overwritten; dispatch attempts and successful SAVE are limited to one.

The input catalog is separately pinned at
`state/stage08_regular_catalogs/FRESH_OPERATION_ID.json`, schema
`radik.stage08.logical_input_catalog.v01`, with the same fresh operation ID.
It binds these logical entries:

| Catalog entry | Bound data |
|---|---|
| `comparison` | `left`, `right`, `updated_left` raw-file references, plus admitted `goal` and `criterion`. |
| `archive-desk` | One raw `document` reference, plus admitted `goal` and `criterion`. |
| `archive-shelf` | One raw `document` reference for the supported finite archive-label contract. |
| `rowan-support` | Two bounded producer document revisions, numbered 1 and 2, and bounded recipient `base_price` / `support_calls` integers. |

Each raw reference contains exactly `path`, `sha256` and `size_bytes`. Its path is
`review/stage08_full_minimal_stand_passage/v01/regular_inputs/FRESH_OPERATION_ID/ENTRY_FIELD.txt`,
where `ENTRY_FIELD` is one of `comparison_left`, `comparison_right`,
`comparison_updated_left`, `archive-desk_document` or `archive-shelf_document`.
The gate re-reads and hashes nonempty UTF-8 files of at most 16,384 bytes with no
NUL. The session uses those admitted bytes through the normal intake and checks
current sources again at consumption. Catalog contents are evidence and task
data; they confer no Root decision, model result, capability permission or SAVE
authority. Stdin cannot add a file path, another logical input or a new domain.

Ceilings remain at most nine fresh role attempts, one E, one successful SAVE,
7,800 operation seconds, 3,600 cumulative native seconds, 600 seconds per model
attempt and one shared 30-second cleanup boundary. All attempts, failures and
uncertain outcomes remain in persistent history. Fresh data/review issuance is
required for a later operation; changing source code or reopening an earlier
reservation is not part of this prepared route.
