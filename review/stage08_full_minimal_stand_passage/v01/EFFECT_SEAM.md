# Stage08 current effect seam

This candidate reuses the accepted `native_authority` SAVE capability, packet
construction, current Root decision, Host installation and exclusive native
Firewall dispatch. It does not call the old document console or reinterpret a
composite result as `AcceptedDocumentResult`. `SingleSaveQuota` receives one new
nominal grant kind, `STAGE08_CURRENT_COMPOSITE`; all existing shape checks,
durable transition law, old kinds and old quota paths remain unchanged.

The native adapter is called `MOCK_CONSEQUENTIAL` by the frozen contract. Its
executor performs a real exclusive local file write. Evidence describes both
facts. The publisher is unrelated to this application effect.

## Fixed future scope

The reviewed `save_scope.json` uses exactly these fields:

```json
{
  "schema": "radik.stage08.single_save_scope.v01",
  "mode": "OWNER_STAGE08",
  "operation_id": "71a8e4d5a6b2478e94b57d9c103f0821",
  "root_id": "root:radik:stage08:71a8e4d5a6b2478e94b57d9c103f0821",
  "output_directory": "workspace/stage08_71a8e4d5a6b2478e94b57d9c103f0821/output",
  "target": "accepted_live_71a8e4d5a6b2.txt",
  "quota_directory": "state/stage08_save_operations/71a8e4d5a6b2478e94b57d9c103f0821",
  "material_type": "text/plain; charset=utf-8",
  "max_bytes": 262144,
  "adapter_id": "mock_adapter:radik_owned_output",
  "validity_seconds": 7800,
  "maximum_dispatch_attempts": 1,
  "overwrite": false,
  "automatic_retry": false
}
```

The final scenario may choose a smaller size or validity ceiling. The exact
scope bytes are pinned by the source admission and passed to the owner command.
The command must separately express consent to that scope digest. Only the
future active owner operation may return that same digest from its current
consent reader. A source review alone cannot satisfy this condition. SOURCE
preparation does not create this quota, a production consent or an output file.

`Stage08Effect` accepts the scope reference, explicit consent digest, real UTC
operation start/deadline and live session callbacks. It uses the real UTC clock
for policy and dispatch even when earlier U3 or peer controls use logical time.
It re-reads the pinned scope, current two-document bytes, current final object
and explicit operation consent before preparation and each native current-input
validation. Validity is bounded by the operation and current accepted result.

The session provides an `AcceptedFinal` object and a validator which must return
that identical object after validating the actual native consumer chain. Its
material contains the exact Work-produced `content`, task identity, revision,
sources, `work_result_id` and `input_bindings` for `document`, `peer`, `pure` and
`retained_child`. Each binding includes its actual result ID and SHA-256 plus
applicable receipt/input references. The current native Root must select the
candidate `radik:stage08:final:` plus the material digest. The final result ID is
`radik:stage08:accepted:` plus the digest of `{material_sha256, root_decision_id}`.
JSON records alone cannot recreate the live Root triple, session identity or
current validator result.

Before the native packet or executor starts, the quota durably appends RESERVED.
The grant commits to the current material, content, Root, sources and exact scope
digest, which also fixes the size bound, adapter, operation and target. A missing
or invalid receipt leaves UNKNOWN; successful exact readback leaves CLOSED.
Neither state permits another dispatch. The native executor uses O_EXCL and
does not overwrite existing files. The supervisor prepares only the fixed owned
parent directories before the owner operation starts.

## Addressed isolated check

A separately labelled `ISOLATED_EFFECT_SEAM` scope must name a `fixture_` ID,
`workspace/isolated_effect/output`, `state/isolated_effect_quota`, and an isolated
project below this passage's `isolated/` directory. It cannot name the production
operation, consent, target or quota. A real native Root, packet, Host, Firewall
and output receipt may be exercised there after independent exact-source review.
The fixture validates the effect boundary, not a Stage08 actual result.

Required controls are exact final input/result binding; absent or foreign Root;
withdrawn consent; expired UTC scope; changed source or material; existing target;
successful one-shot receipt/readback; and repeated SAVE refusal with no second
executor start. The existing persistent quota corruption/UNKNOWN transition
controls remain credited only while their executable dependencies are unchanged.

## Frozen API basis

- `app/native_authority.py`: `admit_save`, `prepare_save`, current SAVE validators
  and the exclusive file executor.
- `app/native_document.py`: `CurrentDocumentSource`, exact two-source descriptors
  and the accepted packet/Host consumption example in `save_output`.
- `hedgehog/work_execution_host_v01.py`: `build_root_work_execution_host_v01`,
  `install_current_action_v01`, `dispatch_current_action_v01`.
- `docs/common_action_and_dynamic_composition_contract_v01.md`: current
  construction order and receipt evidence boundaries, frozen reference commit
  `800f38c3407b3f4ec93dc943c977ffeecb614881`.

This document is an author design record. It is not independent acceptance and
does not authorize an execution.
