# Green U3 · acquiring a missing operation during a live task

A workshop operator asked Green for the earliest 35-minute interval when a technician and a test stand would both be free. The application already knew how to read the calendars and identify eligible starting positions. The task encountered a specific gap in the native catalogue: selecting the first position allowed by both resources. A live author supplied a small WebAssembly program for that step. The local decision owner (Root) admitted the examined bytes. The parent task consumed the computed position in its saved answer.

| Observed on 2 December 2026 | Original task | Revision from the saved result |
|---|---|---|
| Technician availability, in minutes from shift start | [25, 80), [95, 150) | [25, 80), [105, 150) |
| Test stand availability | [0, 50), [70, 135) | [0, 50), [70, 135) |
| Source of the module | Architect authored WAT after the Orchestrator selected the operation | LocalDRS retrieved the earlier source; the new task examined and admitted the same module bytes again |
| Recorded argument → returned position | 843 → 4 | 331 → 0 (no common position) |
| Saved answer | [95, 130) | No interval fits. The last overlap is [105, 135), or 30 minutes. |
| Completed live calls | Orchestrator and Architect | Orchestrator |

[English XML report](REPORT.xml) · [Actual source from the live author](author.wat) · [Accepted WebAssembly module](accepted.wasm) · [Offline verifier](verify.py)

## Read the evidence

Start in the XML at `GreenU3Evidence/LiveNewTask`. Earlier sections are separately labelled component and ordinary-interface controls. In each live `Case`, follow `Need`, `Exam` and `Admission`. The two exams reference the same source and module hashes and have separate receipts. Each task has its own admission. Compare `guest_return` with `ParentConsumedField.source_artifact_id` to see which child's `/value` reached the parent. Read `SelectedHistory.earlier_result` to identify the original result selected during the revision. The session closed with `EXITED`, three provider calls, zero retries and zero bookings.

The program operates on up to six ordered choices. The application maps calendar times to choices and back. The 8,000 inputs in each recorded exam comprise 4,096 pairs of six-bit masks and 3,904 reserved values. This checkpoint covers this one finite operation in an informational task. Independent domain installation and a station-to-workshop exchange are future checks.

## Reproduce the computation

Use Python 3 and the Python package `wasmtime==48.0.0`. With the four linked files in the same directory, run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install wasmtime==48.0.0
.venv/bin/python -B verify.py
```

Once Wasmtime is installed the verifier runs offline. It compiles the published WAT, compares the bytes with the accepted module, enumerates an independent reference for all 8,000 inputs, executes the two recorded cases and checks their parent bindings in the XML. The role calls, owner decisions and session closure are historical observations. Running the verifier adds zero model calls, bookings or Green sessions.

## Artifact identities

| File | SHA-256 |
|---|---|
| Public `REPORT.xml` | `2c6b1d1e5ef5231d5e8f271769fccb5d624346dd917b8877c0cb163c4eda9aeb` |
| `author.wat` (514 bytes) | `a6b1425b543eb964caa31ac1476b53a06adf53a4b327094ccf5bef1d557401ae` |
| `accepted.wasm` (86 bytes) | `8b2d9b4cd7567734239771a87c446e7b6a8799bd22a1cf75f8bc08d2c3d1e5ba` |

The public XML omits the three provider response IDs from the live role records. This is the only byte-level edit to the organizer’s original XML (SHA-256 `90076cc64fd3b7aa5e28b1dd59ff6ae424fddb61fbec3efba5b62f5836984f77`). The WAT and Wasm are byte-identical to their live artifacts. The XML records the inspected Green build in `LiveNewTask.build`.
