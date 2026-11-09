# Stage08 failed owner repair 03

This is an independently reviewed SOURCE correction after a real failed terminal attempt. It does not accept a connected Stage08 owner actual or claim `FULL_MINIMAL_STAND`. The old attempt, reservation, reviews and raw evidence remain immutable. A new owner attempt has not been run during this repair. Reviewer `/root/stage07_recovery_reviewer` accepted the exact successor owner-preparation route and focused cleanup/display control; final documentation, preservation, commit and RETURN delivery closure remain separate.

## Preserved actual and present process observation

The failed operation was `71a8e4d5-a6b2-478e-94b5-7d9c103f0821`. Its terminal actually started child PID 29485 under parent PID 29484, in process group 29485. The receipt reports 529,053,000 ns of wall time (0.529053 seconds), zero native elapsed time, and first failure `stage08_owner_command_independent_review` with class `ValueError`. The failure occurred before importing `app.stage08_entry` and before application/AUTH execution. This was a real terminal attempt; the connected application scenario was not reached.

The historical receipt remains `FAILED_CLOSED_NO_RETRY` with `children_reaped=false`, `process_group_closed=false` and `lock_released=true`. Its old reservation remains `CLOSED` with `retry_allowed=false`. Neither the status spelling nor the reservation state establishes historical reaping. The secondary cleanup exception was not recorded; its class remains unknown.

The separate recovery observation found parent PID 29484, child PID 29485 and group 29485 absent, with the owner lock available. That observation sent no signals. Current absence is not proof that the historical parent reaped its child. Recovery preserved 312 source/metadata snapshot files plus five original actual/reservation files separately; it did not rewrite the original receipt or reset the consumed reservation.

All paths in the evidence table are relative to the owned project. Archive inclusion is determined separately by exact selection, and is not implied for any earlier RETURN.

| Evidence | Project-relative path | SHA256 | Bytes |
| --- | --- | --- | ---: |
| Historical actual receipt | `review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/71a8e4d5a6b2478e94b57d9c103f0821/receipt.json` | `45a92bb86a20f7240a8d492eeacc12af017ba915b110c7968a91d4c85e3d0dc3` | 2864 |
| Historical first failure | `review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/71a8e4d5a6b2478e94b57d9c103f0821/first_failure.json` | `80a0c80856ea35347d0b64ebdb8aaaef8d9e1ce2fdfe3dbbd8f4f2cc68c5d2ba` | 145 |
| Historical consumed reservation | `state/stage08_operations/71a8e4d5a6b2478e94b57d9c103f0821.json` | `08744c560ac62719bc2515611dbaef0161240d024558b76de4315ded0a12a5b7` | 764 |
| Preservation and current process observation | `review/stage08_full_minimal_stand_passage/v01/repair_03/baseline_and_process_observation.json` | `368615862ddd4b9aff3db5d8c392bdb3285c75e65739acec206a19fe10561c8f` | 128341 |
| Independent failed-actual review | `review/stage08_full_minimal_stand_passage/v01/repair_03/failed_owner_actual_independent_review.json` | `f818d32703a665556d123c29df555cd13e1f471da4d1864720ca8f65f8b7c806` | 7359 |

## Contract defect and prior coverage gap

The old independent command review used `operation_id`; the actual child owner preparation required `owner_operation_id`. The old parent did not validate that identity or the command review's exact profile/source bindings before reservation and spawn. Consequently the parent launched a child that rejected the command review in bootstrap.

The preserved `COMMAND02` result covered parent load and argv construction. It did not execute the real launch owner branch through `prepare` and `require_eligible`. `SOURCE09` stopped through a different engineering branch. Their accepted observations remain valid within those scopes, but they did not prove positive owner-branch coverage. The independent failed-actual review explicitly records this missed contract inconsistency and reviewer accountability; its author is not changed.

The corrected source requires the canonical `owner_operation_id` consistently, rejects the obsolete alias, and shares the admission validator between parent and child. Accepted `OWNER_PREPARE_03` executed the actual launch branch through real `prepare` and `require_eligible` in the positive isolated case, with a real fixture lock and explicitly synthetic reservation. It stopped before application/AUTH. Missing canonical identity with the legacy alias present, and a different canonical UUID, were both refused with `stage08_owner_command_identity` by the actual parent load before reservation and independently by real child preparation.

The three case processes exited 0 and were reaped, and fixture locks were released. The reviewer checked all 3,492 copied files against their exact source/projection references and 261 current code pins. Production parent load and complete owner/child/RETURN argv construction used the exact final admission in a read-only check; no production reservation or child was created. This closes the earlier owner-branch coverage gap without upgrading the historical `COMMAND02` or `SOURCE09` claims. Outer execution took 7.166991041 seconds.

## Cleanup correction and distinct control

`FailureRecorder` preserves the first cause and stop instant while retaining separate bounded secondary diagnostics. The new `secondary_failures.json` contains at most 32 sanitized diagnostic rows with omitted counts, first-cause digest and unchanged cleanup deadline. Raw exception messages are excluded. Diagnostic persistence or display failures do not recursively replace the first failure.

The cleanup loop continues bounded real observations after a failed poll or signal, without restarting the signal schedule or cleanup deadline. Raw-tail persistence is independent of closure-probe failure. New failure receipts require both reap and group closure before using `FAILED_CLOSED_NO_RETRY`; otherwise they use `FAILED_CLOSURE_UNCONFIRMED_NO_RETRY`, and the updated reservation is `UNKNOWN`, never reusable. The old `CLOSED` reservation is preserved as historical evidence rather than converted to this new behavior.

`CHILD_CLOSED` separately exposes `final_receipt_persisted` and `final_reservation_persisted`; these are verified Boolean observations in the owner route rather than an inference from process closure. Closure-display failure is recorded through `FailureRecorder`, blocks packaging and triggers an evidence-only final-write update. Final-print failure after an already completed publisher call remains separate diagnostic evidence; it does not rewrite that packaged receipt or trigger another publisher call.

The new control source is `review/stage08_full_minimal_stand_passage/v01/repair_03/check_secondary_cleanup.py`. It uses one actual stdlib child and explicitly injects one artificial EINTR poll fault after the child's primary failure. It checks the unchanged first cause/deadline, separate durable diagnostic, actual signal/wait/reap operations, raw tails and an independent final process-group absence observation. Two additional declared BrokenPipe display injections exercise the production guard and its false return without replacing the primary cause. The helper durably records child PID/group and attempts final exact-group cleanup under the same boundary even after a control assertion failure.

Accepted `CLEANUP_03` used real child PID 30991, which exited by SIGKILL (`-9`). The first cause and original one-second fixture deadline remained unchanged; final group absence was observed 278,111,959 ns after the first failure, and both raw tails were complete. All three declared faults had separate durable diagnostics. Outer execution took 0.358996667 seconds and closed its own child/group with no accounting uncertainty.

The control created no owner admission and made no application, native Work, Wasm, model, AUTH, E, SAVE or publisher calls. It did not execute actual owner finalization or reconstruct the unknown historical cleanup exception. Earlier accepted streaming controls were not repeated or relabelled. Intermediate failed controls and their evidence remain in history.

## Separate successor scope

The source-admitted successor UUID is `ee00a10e-6b76-4e0e-9512-da353cd87523`, compact identity `ee00a10e6b764e0e9512da353cd87523`, run id `ee00a10e6b76`. This is a separately admitted future owner operation, not reuse or automatic retry of the consumed old identity. Its final production admission SHA256 is `78c82c76ba67a292d41e675acfe87ba11f4b185d77c5d0ffbf38f347ae637d2c` (11,070 bytes). The independently verified exact command is retained in [owner_prepare_actual_review_03.json](owner_prepare_actual_review_03.json).

| Resource | Successor path or bound |
| --- | --- |
| Candidate admission | `review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/owner_admission_successor_03.json` |
| Explicit SAVE scope | `review/stage08_full_minimal_stand_passage/v01/save_scope_successor_03.json` |
| Reservation | `state/stage08_operations/ee00a10e6b764e0e9512da353cd87523.json` |
| Owner actual evidence | `review/stage08_full_minimal_stand_passage/v01/owner_actual/ee00a10e6b764e0e9512da353cd87523` |
| Terminal evidence | `review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/ee00a10e6b764e0e9512da353cd87523` |
| Workspace | `workspace/stage08_ee00a10e6b764e0e9512da353cd87523` |
| Exact previously absent SAVE target | `workspace/stage08_ee00a10e6b764e0e9512da353cd87523/output/accepted_live_ee00a10e6b76.txt` |
| Separate SAVE quota directory | `state/stage08_save_operations/ee00a10e6b764e0e9512da353cd87523` |
| Finite limits | 7,800 seconds wall; 3,600 seconds cumulative native; 600 seconds per model attempt; 30 seconds cleanup ceiling |
| Unchanged role/effect extent | At most nine fresh role attempts, one E, one successful SAVE and one dispatch attempt |

SAVE remains limited to current accepted output, exact consent for the new scope, 262,144 bytes, no overwrite and no automatic retry. The changed identity does not expand native, model, AUTH or effect authority. Accepted Stage04–07, immutable reference, all prior ledger/history records, reservations, UNKNOWN entries and previous CLOSED quotas remain preserved.

## Accepted evidence and remaining closure

| Accepted evidence | Primary project-relative path | SHA256 | Bytes |
| --- | --- | --- | ---: |
| Cleanup control result | `review/stage08_full_minimal_stand_passage/isolated/SECONDARY_CLEANUP_03/result.json` | `2fda384e14007fe539222135b8f1c13f99e27119720020dd0d1286afb922b21b` | 3185 |
| Cleanup outer execution | `review/stage08_full_minimal_stand_passage/v01/check_runs/CLEANUP_03/execution.json` | `557dd35a5dc3afe8607dc5fc83444c149e26eb87ead4956b3b2fcffae8208be5` | 1009 |
| Independent cleanup review | `review/stage08_full_minimal_stand_passage/v01/repair_03/secondary_cleanup_actual_review_03.json` | `2da1d87196129bd618552aea1021a7bbb18e455bf573cbba00a0e6420da2639f` | 4847 |
| Owner preparation result | `review/stage08_full_minimal_stand_passage/isolated/OWNER_PREPARE_03/result.json` | `551ce633153d2e25d837aa45ab070c1c7db3a350b4e38e370a1ff899f595494c` | 4398 |
| Exact production command readback | `review/stage08_full_minimal_stand_passage/isolated/OWNER_PREPARE_03/production_command_result.json` | `7781495a8b2810df76a986824e4363e68282a87e7988d38e91354b7d7a3b8f39` | 4058 |
| Owner preparation outer execution | `review/stage08_full_minimal_stand_passage/v01/check_runs/OWNER_PREPARE_03/execution.json` | `245d9b42b0728b89b758523179f64ad36d4f2028af785d5c931f03e4f20edba8` | 1022 |
| Independent owner preparation review | `review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/owner_prepare_actual_review_03.json` | `9b7d0d256cab06e376aba606b9f4ee3f34848d39bd4a5c49ef3384bec12a9f4b` | 9782 |

The current source, exact successor command/admission and focused controls are accepted within their stated SOURCE scope. The accepted owner-preparation review confirms that all fresh production successor paths remain absent and the predecessor guard bytes remain exact. Private grant usability was not checked; the future command requires an existing usable grant and permits no AUTH refresh. No agent owner execution authority or ordinary-session authority was issued.

The engineering account assigns 63.619703753 seconds to this repair. Cumulative charged engineering time is 447.048786501 seconds from the original 900-second allowance, leaving 452.951213499 seconds. These figures include a precharged 25-second finalization allowance; they do not reset the original budget. Packaging is accounted separately.

Final documentation review, preservation/commit closure and RETURN selection/delivery remain to be recorded by finalization. No new owner scenario is executed by this SOURCE passage. Successful connected successor actual and its independent semantic acceptance remain future work; `FULL_MINIMAL_STAND` remains false.
