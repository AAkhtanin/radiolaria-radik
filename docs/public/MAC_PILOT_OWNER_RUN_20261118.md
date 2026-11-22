# Mac Pilot: one owner-run session on 18 November 2026

The first Mac Pilot was published on **18 November 2026** from commit [`772c61f7`](https://gitlab.com/radiolaria/radik/-/commit/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793). The owner then supplied a Terminal record showing installation, an interactive task and normal closure on his own Mac.

[Download Radik Mac Pilot](https://gitlab.com/radiolaria/radik/-/releases/mac-pilot-20261118). Choose **`Radik_Mac_Pilot_772c61f7.tar.gz`** under Assets, extract it and open **`START_HERE_RU.txt`**.

## What the Terminal record shows

| Step | Observed result |
| --- | --- |
| First setup | The launcher obtained the owner's explicit approval for the displayed finite policy and reported `NEW_PILOT_INSTALLATION`. The installation summary reported `AUTH_model_calls: 0`. |
| Authorization and readiness | The launcher requested separate owner browser authorization. Session preparation subsequently reached **Radik is ready** (English translation), indicating that it was ready for a typed task. |
| Task and disclosure | The owner entered a Russian question, selected `museum_a.txt` and `museum_b.txt`, reviewed their displayed text and confirmed sending it to the model with `yes`. |
| Work and acceptance | Orchestrator, Architect and Critic products were reported as checked and consumed. The terminal reported actual native Work, the local Root's acceptance, a saved result and memory writeback confirmed by readback. The session reported **3 of 9 role attempts**. |
| Inspection | The owner used `history`, `result`, `details` and `memory`. History showed one `COMPLETED` task. Details exposed the model-visible requests and checked role products. |
| Memory | The displayed memory search had no candidates; a new `WRITEBACK` followed. Its record stated `creates_permission: false`. This observation demonstrates a fresh write, not reuse in a later task. |
| Exit | After `exit`, the launcher reported **`CLOSED`**, printed the location of a session receipt and returned to the shell. |

## The task and answer

The question asked which of two museums supported a Thursday-evening visit and which information remained missing. The two supplied example texts totalled **221 bytes**. The accepted answer selected museum B because Thursday-evening admission was explicit, distinguished its membership price from the unspecified guest-ticket price, and retained the unknown opening hours and conditions.

The terminal stated the scope of its source checks: exact UTF-8 quotation bytes and source identities were checked; external truth and semantic entailment were not certified. The role details showed bounded model requests with no callable tools. These observations describe this informational task.

## The input corrections are part of the record

Before the successful submission, an empty or invalid source-path entry produced `preview_source_path`; the application explicitly reported that no model request had been made for that input. A subsequent `/task` was rejected as an unsupported command. The owner then entered **`task` without a slash**, supplied the two filenames and completed the task normally.

For a first run, wait for each prompt, enter one filename per line, and finish a multiline entry with `.end` followed by Enter. The criterion prompt and the later `yes` disclosure confirmation are separate steps. [Terminal guide](https://gitlab.com/radiolaria/radik/-/wikis/use-radik).

## What this adds to the evidence

This is an **owner-run Mac Pilot observation**, separate from the 17 November preview. It shows a first installation and an informational task reaching a saved result, inspected memory and normal reported closure. The supplied transcript is retained privately; personal filesystem paths, installation identifiers and local admission material are omitted from this public summary.

The run remained **E0 / effect SAVE0**. Task-result and memory persistence are separate from an external effect through the action corridor. The record does not establish warm reuse, an independent clean-Mac installation or a new performance benchmark. In particular, the earlier preview's 314.921-second timing is not a measurement of this session.

**Next independent check:** install the release on another Mac, authorize with that user's own account, and complete the first task. The release's checked environment is Apple Silicon, macOS 26.5.2 and the exact Homebrew CPython 3.14.5 build described in the package. [Roadmap](https://gitlab.com/radiolaria/radik/-/wikis/roadmap).
