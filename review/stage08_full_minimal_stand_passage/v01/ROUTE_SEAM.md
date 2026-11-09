# Stage08 explicit ordinary route

This is an implementation note, not an acceptance result. No application import,
owner run, model turn, AUTH, native E or SAVE was executed while writing it.

The source root is the Stage08 candidate checkout. The state root remains
`/Users/admin/Projects/RadiolariaRadik`. The ordinary `config/launch.py --console`
dispatcher selects Stage08 only with its exact owner admission digest and the
separate `--stage08-save-consent` digest. The consent digest identifies the exact
SAVE scope document. A process-local typed context does not replace
`state/application_profile.json`, install files, or grant permission to any other
process. Historical profile records remain readable through their own original
authors and reviews.

The console finite model-scope selector remains `console`. `TurnBudget` keeps
the current persistent ledger and its normal round validation. The new
reservation predicate permits at most nine appended attempts belonging to one
operation, preserves the entire starting prefix, and runs inside the existing
ledger transaction before reservation. The canonical normal operation UUID is
`71a8e4d5-a6b2-478e-94b5-7d9c103f0821`; its compact effect-scope representation is
`71a8e4d5a6b2478e94b57d9c103f0821`. Neither representation names an old operation.

`app/stage08_entry.py` calls the existing transport, normal operation and budget
machinery. It passes `project`, `client`, `operation`, `scope` and `emit` to
`app.stage08_session.run`. The session delegates to the existing runtime task
dispatcher and TaskStore. The live task store stays at
`workspace/owner_documents/state/dynamic_tasks.json`; the separate Stage08
workspace contains only new evidence, peer state and the named effect target.

The entry uses `PlanAuth(..., allow_refresh=False)`. An unusable existing grant
refuses before refresh or new authorization. The original constructor default
and historical profiles retain their previous behavior. No credential values
are exported. A fresh catalog and the existing live transition gate remain
required for each applicable model request.

The native map is a coherent materialization of unchanged accepted Stage05
afterimages and necessary frozen-reference modules. Every registered module and
schema maps to `native_root/logical_path` and exact admitted bytes. Stage08 checks
declared map counts; historical loader bounds remain unchanged. The origin
observation covers all actually loaded native modules, and all registered schema
resources. It does not claim to import every unused module. This common root is
required because the existing U3 source freeze reads sibling Host, worker,
memory-binding and schema bytes through `__file__`.

The separate peer bootstrap validates the complete source inventory before
imports. It uses this same materialized native root, fresh signing capability,
its own producer directory and inherited pipes. Its audit fence denies network,
new process creation, other peer state and writes outside the producer folder.
This is application-level isolation, not an operating-system security claim.

## Assembly fields

The profile manifest uses schema `radik.stage08.profile.v01` and contains:

- `profile_id`, `source_root`, `state_root`, `task_state_path`, `modes`;
- `pins`, `auth_pins`, `auth_source_identity_sha256`;
- `source_review_ref`, `auth_source_review_ref`, `source_admission_ref`;
- the unchanged Stage05 `historical_source_inventory_ref`;
- `native_root`, `native_files`, `native_file_count`, `native_module_count`;
- `source_inventory_ref` with exact absolute file rows and directory paths.

The future owner admission uses schema `radik.stage08.owner_admission.v01` and
contains the exact profile and SAVE-scope references, the baseline console
ledger reference/count, immutable guard references, the independent command
review reference, operation/run identities, finite limits, separate terminal,
entry-evidence and peer directories, and the session fields. The command review
binds `owner_admission_binding_sha256`, calculated over every admission field
except `command_review_ref`; this avoids a circular digest while binding all
operational bytes. The source review status is
`STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION`; the separate command review
status is `STAGE08_OWNER_COMMAND_SOURCE_READY`. Neither status closes Stage08
actual acceptance.

The isolated route grant uses schema `radik.stage08.isolated_route_grant.v01`,
status `SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_ROUTE_CHECK`, the actual independent
reviewer, exact `pins`, exact `read_refs`, `directory_paths`, `profile_ref`,
`owner_admission_ref`, an unused isolated `evidence_directory`, and
`max_wall_seconds` at most 300. Both `AUTH_model_Work_E_SAVE_allowed` and
`production_state_writes_allowed` are false; `stop_boundary` is
`BEFORE_PLAN_AUTH_CONSTRUCTOR`. A preliminary source review may use
`SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_CHECKS` only in this SOURCE context. The
isolated driver has a real timer and a filesystem/network/process audit fence.

## Supervisor and remaining acceptance

The supervisor holds the existing owner lock and consumes a new exclusive
reservation. Its first durable failure precedes cleanup. It uses one cumulative
operation/native clock and one cleanup deadline for the whole child process
group. The accepted clock excludes actual provider spans from the conservative
native wall total; heartbeat and CPU activity grant no semantic progress.
Normal completion requires an exact child `FINAL` readback and exit zero.
Reservation closure never permits another attempt.

Required checks remain source review, full read-only route preflight, targeted
new native seams, negative budget/currentness controls, synthetic clock and
cleanup controls, and final owner-command/tail review. Only recorded results
may discharge these items. The historical RETURN is not rebuilt by this code.

The future terminal invokes `return_after_owner.py` once only after its application
process group is reaped, lock released and operation reservation durably CLOSED.
Packaging has a separate 60-second ceiling (58 seconds before forced cleanup).
It uses the unchanged publisher and its permanent build reservation; failure or
uncertain delivery permits no automatic rebuild. Its source review has schema
`radik.stage08.owner_return_review.v01`, status
`SOURCE_ACCEPTED_FOR_ONE_STAGE08_OWNER_RETURN`, the actual independent reviewer,
`approved_invocation_count: 1`, fixed operation UUID, `owner_actual_acceptance:
PENDING_INDEPENDENT_REVIEW`, `public_push_authorized: false`, `publisher_ref`,
`code_source_pins` equal to the profile pins, `metadata_refs`, `basis`, and
`prior_archives`. `evidence_roots` must contain exactly the admitted terminal and
application evidence directories plus the fixed Stage08 workspace.
`current_observation_paths` may contain only the console ledger, canonical task
state and new operation reservation. The new exact SAVE quota directory is also
selected if present. Exact linked public evidence under those roots, canonical
owner documents and normal-operation records is followed by reference.

The selector preserves original payload bytes, applies the existing secret-key
scanner, and permits only exact finite Stage06 public nonce/claim and Stage07
empty worker-diagnostic/claim shapes. Every such field is inventoried with file,
JSON pointer, value and containing-object hashes. Raw terminal streams remain
local and their exclusion is recorded. Packaging grants no behavior acceptance.
The route fixture tests the same selector and a single mock publisher dispatch;
it creates no real archive and makes no delivery claim.

All Stage08 candidate imports use an absent operation-local bytecode prefix with
`-B`; no existing candidate or dependency cache may replace pinned source bytes.
The peer child admits only its declared standard/wire descriptors; any other
opened descriptor must resolve to an admitted regular file.

The proposed route fixture sends four explicitly synthetic primary-evidence
shapes through the same RETURN selector, each with a one-MiB body and exact
causal references. It also checks a bad later reference to an already selected
path. Every encountered exact reference is verified independently of path
selection deduplication. These are payload/identity checks, not native consumers,
real owner records, a publisher run or full parent-tail subprocess execution.

The native materialization has 96 files and 63 Python source files; 62 are
importable `hedgehog`/`demo` modules. The remaining Python file is the retained
continuous-delta test source. The exact loader count refers to the 62 modules,
not to every file with a `.py` suffix.
