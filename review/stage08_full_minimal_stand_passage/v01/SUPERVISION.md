# Stage08 elapsed supervision and AUTH cancellation

The current exact SOURCE and command readiness decision is [final_owner_readiness_review_09.json](../../../../v01/repair_09/final_owner_readiness_review_09.json) (SHA256 `0a32397b8740aace39ac1334dc26621da5c79bff21452318f2746ece7f77ffbd`). The current owner profile is elapsed-only; the historical supervision text below describes earlier finite profiles and remains evidence only.

The terminal keeps flushed safe `STAGE08 {JSON}` frames and separate durable raw captures. Parent wall/CPU and native-span elapsed time continue to update. Child CPU is the last validated child sample, with sample and observation ages; it is never labelled a fresh OS sample. Before the first sample it is unavailable. Phase transitions and verified checkpoint readbacks remain distinct from semantic progress.

Overall wall, cumulative-native, early-checkpoint and semantic-idle limits are explicitly `None` in the current profile. Their remaining-time displays are `null`; no synthetic large timestamp or threshold enforcement replaces them. A late verified checkpoint can be recorded in this elapsed-only profile. Heartbeats, CPU and periodic display still grant no semantic acceptance or additional calls. The original bounded historical timing source is unchanged.

Before the owner reservation, `AUTH_PREFLIGHT_START` states the separately consented two-attempt/60-second shared refresh allowance. `AUTH_PRECHECK` exposes only the fixed safe status, operation, grant/scopes-presence Booleans, UTC expiry/observation, remaining seconds, 120-second usability guard and eligibility. It contains no token, raw scopes, connection identity or private response. Successful current eligibility is checked again at the real admission boundary; the preflight output is not durable authority.

An interrupted AUTH request retains the first exception object and timestamp. Its worker cancellation, owned connection close and bounded join use one cleanup deadline, capped by the active refresh HTTP deadline. A joined worker is insufficient for COMPLETE when response/connection cleanup failed. Before-dispatch uncertainty prevents later send; durable uncertainty forbids automatic resend. An already attempted rotated write is retained with uncertain eligibility rather than restoring old credentials.

The parent retains a separate safe preflight failure record before releasing the owner lock. It validates the public cleanup observation and records `UNKNOWN_NOT_OBSERVED` if none is available; it does not consume the owner reservation or create the owner terminal workspace. Failure of that diagnostic write cannot replace the original exception. [preflight_failure_record_actual_review_09.json](../../../../v01/repair_09/preflight_failure_record_actual_review_09.json) (SHA256 `d26b6aaff5d1c31a15885fdc4a7c005bafc45aaed75fda29ed7efb1ae2aea468`) binds the exact focused control.

After child launch, a genuine failure/cancel retains one first cause and one cleanup boundary of at most 30 seconds. Later cleanup/display/persistence errors remain separate. `CHILD_CLOSED` precedes RETURN packaging and reports actual reap, process-group closure, raw-tail and final-write facts; it cannot establish independent owner actual acceptance or delivery. Raw model output and raw exception text are never copied into progress frames.

The accepted `ELAPSED_SUPERVISOR_09_02` control used three real stdlib children and synthetic past timestamps with the production monitor/event writer. Its effective fixture cleanup was 20 seconds within the 30-second cap; it did not measure a 30-second owner cleanup or execute E. The accepted `AUTH_HTTP_CANCEL_09_02` control used exact HTTP/refresh bodies, real worker threads/self-SIGINT and fake HTTPS/store/controller data. It proved six scoped cancellation/failure cases, not real AUTH eligibility or HTTP behavior. Original failed controls remain unchanged. Complementary entry and owner-prepare evidence is bound by the final SOURCE readiness review.

<details>
<summary>Historical finite-profile supervision and controls, unchanged</summary>

# Stage08 live supervision

The terminal prints flushed `STAGE08 {JSON}` frames containing selected parent facts and validated child-event metadata. Raw child stdout and stderr remain in their separate evidence files. Arbitrary output, model text, credentials and raw exception messages are not copied into progress frames.

After the existing admission and source checks, `START` is flushed before the owner reservation and child spawn. The exam retains its finite limits: 7,800 seconds of operation wall time, 3,600 seconds of cumulative native time, at most nine fresh role attempts, one E and one successful SAVE. A model attempt remains bounded by 600 seconds, and the shared cleanup ceiling remains 30 seconds. Console output grants no additional attempt, time, permission, retry or acceptance. Final admission and command hashes are recorded separately after the complete source freeze.

## Display frames

| Kind | Displayed fields and meaning |
| --- | --- |
| `START` | `output_paths` for raw stdout, raw stderr, receipt and first-failure evidence; `limits_seconds` for operation, native, cleanup, early checkpoint and semantic idle bounds; `model_attempt_limit_seconds`; `status_interval_seconds`; `raw_child_output_displayed=false`. |
| `PHASE` | Validated `transition`, `phase`, `event_sequence`, and parent-observed `wall_seconds`. Transitions are `PHASE_ENTER`, `PHASE_EXIT`, `E_ENTER` or `E_EXIT`. |
| `CHECKPOINT_COMPLETED` | Validated `phase`, bounded `label`, `event_sequence`, `readback_verified=true`, and the existing clock's `semantic_progress_credited` decision. The referenced bytes were checked before this frame. |
| `STATUS` | Current parent `wall_seconds`, `parent_cpu_seconds`, cumulative `native_seconds`, `remaining_operation_seconds`, `remaining_native_seconds`, and current validated `phase`; the last reported child CPU value and both ages described below; `semantic_progress_credited=false`. |
| `PRIMARY_FAILURE` | Bounded `phase`, `code`, `error_class`, saved `first_failure_at_monotonic_ns`, `durable_first_failure_recorded`, and `automatic_retry=false`. No raw exception text is displayed. |
| `SECONDARY_FAILURE` | Bounded diagnostic `code`, `error_class`, `sequence`, `durable_diagnostic_recorded`, `first_failure_unchanged=true`, and `cleanup_deadline_unchanged=true`. This is a separate cleanup or persistence observation, not a replacement cause. |
| `CHILD_CLOSED` | `status`, `child_exit_code`, `children_reaped`, `process_group_closed`, `lock_released`, `final_receipt_persisted`, `final_reservation_persisted`, `wall_seconds`, and `return_packaging_started=false`. The final-write fields are verified Booleans in the owner route and `null` when a caller does not assert that evidence. This frame precedes the RETURN packaging call. |

The ordinary status interval is 30 seconds. The isolated control uses a shorter declared interval to test live visibility without waiting for an owner operation.

## Clocks and progress

Wall time and remaining operation time come from the parent's shared monotonic clock. Native time comes from the existing cumulative native-span clock; it is not process CPU time. Parent CPU is the current parent process CPU delta since the display observer was constructed.

`child_cpu_seconds_last_observed` is the child's most recent validated `elapsed_process_cpu_ns` sample. It is not a fresh operating-system sample at each display tick. `last_child_observation_age_seconds` measures time since the parent received that validated event. `child_cpu_sample_age_seconds` measures time since the child's event timestamp. All three fields are `null` before the first validated sample. The ages continue to grow between child observations.

A phase message establishes a validated protocol transition. A completed checkpoint establishes an exact readback. Neither alone establishes new semantic progress. The unchanged timing contract grants useful E progress only to an applicable verified report within its existing checkpoint and semantic-idle deadlines. Heartbeats, CPU counters and periodic display never update those deadlines. A late report does not rescue an expired boundary.

## Failure and closure

The first failure saves one stop instant before cleanup and attempts durable first-failure persistence before emitting `PRIMARY_FAILURE`. The display truthfully reports whether persistence succeeded. The repair introduces `FailureRecorder` to retain later errors separately without replacing the saved cause or renewing the cleanup clock. The same cleanup boundary controls interrupt, terminate, kill and reap of the exact child process group.

The separate `secondary_failures.json` retains at most 32 sanitized rows, plus total and omitted counts. Each row binds its observation time, the first-failure digest and the saved cleanup stop/deadline; an integer `errno` may be included. Raw exception text is excluded. Diagnostic persistence or display failure is recorded without recursively replacing the first cause. The receipt reports whether the diagnostic record was durably verified.

A failed poll, group probe or signal no longer abandons all remaining closure observations. Nonblocking observations and the original once-only signal schedule remain bounded by the same saved deadline. Raw-tail persistence runs independently of a failed closure probe; its EOF, flush and close result is reported as `raw_tails_complete`. Tail bytes never create late progress or success.

For new attempts, `FAILED_CLOSED_NO_RETRY` requires both actual reap and process-group closure. If either remains unconfirmed, the status is `FAILED_CLOSURE_UNCONFIRMED_NO_RETRY` and a durably updated reservation is `UNKNOWN`, with retry still forbidden. Lock release, final receipt persistence and reservation persistence failures are separate diagnostics. The admitted RETURN tail requires confirmed closure, released lock and verified final receipt/reservation writes. `CHILD_CLOSED` precedes that tail; its Boolean flags must be read even when closure is unconfirmed. Child closure is not delivery confirmation or independent owner actual acceptance.

Closure-display and final-print exceptions pass through the same guarded diagnostic path. A failed closure display blocks packaging and triggers an evidence-only final receipt/reservation update. If final printing fails after a publisher already returned, the failure remains in separate diagnostic evidence; the packaged receipt is not rewritten and the publisher is not invoked again. Verified process closure and durable final-file writes are reported separately.

These repaired source semantics now have accepted focused fault-control and successor owner-preparation evidence. [Failed owner repair 03](FAILED_OWNER_REPAIR_03.md) records the immutable failed actual, the prior coverage gap, the exact accepted controls and the separate successor scope. These SOURCE results do not establish a completed successor owner actual.

## Accepted control and limits of its evidence

`SUPERVISOR_01` used a real outer observer, the production `supervise_child` loop and two real stdlib children. The success and failure cases both delivered START, phase, verified checkpoint and a non-null sampled-CPU STATUS while the child remained alive. The outer observer released each child only after those messages arrived. Synthetic raw markers remained exclusively in the raw child captures.

The failure child ignored interrupt and terminate, then was killed and reaped under the same saved boundary. The independent review measured first-failure display latency at 1,161,458 ns, verified the original cause and cleanup stop identity, and confirmed that repeated cleanup entry did not renew the deadline. It did not inject a failure into cleanup observation or diagnostic persistence. Both closure frames preceded an explicit nonexecuted RETURN boundary. The outer execution exited 0, reaped its child, closed its group and retained complete raw tails in 0.902310042 seconds.

The phases and checkpoint payloads were synthetic stdlib control data. This control created no real owner admission, owner lock or reservation, imported no application module, and made zero native Work, Wasm, E, model, AUTH, SAVE or publisher calls. Production lock-release and RETURN wiring are source-reviewed separately. Its effective cleanup interval was one second, computed from the shortened fixture signal schedule; the production cleanup ceiling remains 30 seconds. These results establish live supervisor behavior, not Stage08 connected owner actual acceptance.

The following paths identify primary evidence in the owned project. Final archive inclusion is determined by its exact selection; these references do not assert inclusion in an earlier RETURN.

| Material | Primary project-relative path | SHA256 | Bytes |
| --- | --- | --- | ---: |
| Control result | `review/stage08_full_minimal_stand_passage/isolated/TERMINAL_CONTROL_01/result.json` | `f58d5818be48f82850d0aa166ca4c6e206c567ae91582939a22be68e5b46318b` | 5167 |
| Outer execution | `review/stage08_full_minimal_stand_passage/v01/check_runs/SUPERVISOR_01/execution.json` | `92917ec47cfb40baa471e3e82f8852bf1c0d96b97c9f6e307dd81107c5eec8ce` | 1023 |
| Independent source review | `review/stage08_full_minimal_stand_passage/v01/readiness_02/terminal_source_review_01.json` | `38c9c555da2c2f9ee77e16925e52416a00d6a3e97a7077363c5dff06f7530b4d` | 4238 |
| Independent actual control review | `review/stage08_full_minimal_stand_passage/v01/readiness_02/terminal_actual_review_01.json` | `efca230437a3a80987a2d8b4a7199d7553fe3f1db2eddceb623e4aaf30b99fac` | 8909 |

The accepted production monitor source was `owner_terminal.py` at SHA256 `d15a6294fa732c8aa03a3b06083971060fa25d77d3a66fd89f7171b34aba4e76`; the control helper was `check_terminal_progress.py` at SHA256 `a1a13a12335088a02a1e04453af29e5d9d8ab0834194f7eea520fe8064a30970`. The actual reviewer is `/root/stage07_recovery_reviewer`. Historical authors and conclusions retain their original identities.

The repair's distinct control source is `review/stage08_full_minimal_stand_passage/v01/repair_03/check_secondary_cleanup.py`. It declares one artificial EINTR poll fault after a real stdlib child emits its primary failure. PID, pipes, OS signals, wait/reap and the independent final group-absence probe belong to that actual owned child. It also declares two synthetic BrokenPipe display faults through the production guard and checks unchanged first-cause/deadline bindings and a false display result. Actual owner finalization is not executed by that control. The helper records its actual child identity and performs final closure confirmation under the same boundary even if a control assertion fails.

`CLEANUP_03` completed this control in 0.358996667 seconds of outer wall time. Actual child PID 30991 exited by SIGKILL (`-9`); confirmed reap and final group absence occurred within the unchanged one-second fixture cleanup boundary. The final group-absence observation was 278,111,959 ns after the primary failure. Both raw tails were complete. The durable diagnostics contain the declared EINTR poll fault and two BrokenPipe display faults, with unchanged first cause and deadline. Independent reviewer `/root/stage07_recovery_reviewer` accepted these observations.

This control exercised production supervision and `FailureRecorder`, with no owner admission or application/native/model/AUTH/E/SAVE/publisher calls. Its safe frame sink was in memory; it did not repeat or expand `SUPERVISOR_01` live outer-observer coverage. Full owner finalization and publisher execution were outside its scope. None of the injected exceptions may be assigned retrospectively to the old owner attempt; that historical exception remains unknown.

| Repair control evidence | Primary project-relative path | SHA256 | Bytes |
| --- | --- | --- | ---: |
| Control result | `review/stage08_full_minimal_stand_passage/isolated/SECONDARY_CLEANUP_03/result.json` | `2fda384e14007fe539222135b8f1c13f99e27119720020dd0d1286afb922b21b` | 3185 |
| Durable secondary diagnostics | `review/stage08_full_minimal_stand_passage/isolated/SECONDARY_CLEANUP_03/secondary_failures.json` | `c936f3387c2da1d799f6587fc0159212707eaf3453fb943285661a872953038b` | 1118 |
| Actual child launch | `review/stage08_full_minimal_stand_passage/isolated/SECONDARY_CLEANUP_03/child_launch.json` | `19e7ca55976294364e5826f4022b50e89e1a3ef2fb0ea6ee8502d692ac046dd0` | 293 |
| Final closure confirmation | `review/stage08_full_minimal_stand_passage/isolated/SECONDARY_CLEANUP_03/fixture_final_closure.json` | `bfbcdef45fcdfb4fd7fc0e435ac59201f1f72d55ad12d6f1e1a9f51029923ed3` | 649 |
| Outer execution | `review/stage08_full_minimal_stand_passage/v01/check_runs/CLEANUP_03/execution.json` | `557dd35a5dc3afe8607dc5fc83444c149e26eb87ead4956b3b2fcffae8208be5` | 1009 |
| Independent actual review | `review/stage08_full_minimal_stand_passage/v01/repair_03/secondary_cleanup_actual_review_03.json` | `2da1d87196129bd618552aea1021a7bbb18e455bf573cbba00a0e6420da2639f` | 4847 |

The separate accepted [owner preparation review](owner_prepare_actual_review_03.json), SHA256 `9b7d0d256cab06e376aba606b9f4ee3f34848d39bd4a5c49ef3384bec12a9f4b`, covers the actual owner launch/prepare/eligibility branch in isolated mirrors and the exact production parent command readback. It stops before application/AUTH and does not execute the successor scenario. Final documentation, preservation, commit and RETURN delivery closure remain separate from these completed controls.

</details>


## Hop5 entry and reporting closure

Prospective entry epochs bind public boot identity, exact unused admission and the failed-precheck head. New entry preserves historical records and cumulative refresh debit; same-boot rollback refuses. The child attaches to the exact parent epoch. Consumed admissions cannot recover into another owner execution.

Owner cleanup and reporting cleanup are separate domains. The observed owner cleanup keeps its original20-second deadline; reporting cleanup keeps its original30-second deadline. Neither renews its first-failure anchor. A direct-child exit does not prove its group absent; closure records both. Durable first failure and separate secondary diagnostics survive reporting failure. Reporting cannot trigger an automatic examination retry.

Final preflight uses actual parser/gates/child preparation on isolated state. Synthetic AUTH and the post-prepare protocol are explicit seams; real credentials and complete owner actual remain unverified. Local-work timing stays ELAPSED_ONLY, while external waits, real authority expiry and untrusted-code execution bounds remain enforced.
