# Radik: interactive application engineering handoff

**Documentation V03, prepared for publication · 17 November 2026.** This handoff starts from the working interactive application. It is a reading map and a record of scope, not a new execution result.

## Product and implementation

Radik runs user-entered informational tasks on the Radiolaria reference kernel. The user chooses the topic, wording and source texts. Current supported task forms are `compare`, `explain` and `verify`. The local installation already supports task submission, live runtime events, inspection commands and another task within the admitted session and remaining budget.

A portable package for a clean colleague machine and a convenient launcher for fresh sessions remain separate product work. This distinction does not make the current application a domain-specific demonstration.

| Object | Version |
| --- | --- |
| Published implementation | [e8537504264f5ea8fa5d38d5895e6cad533c64cd](https://gitlab.com/radiolaria/radik/-/tree/e8537504264f5ea8fa5d38d5895e6cad533c64cd) |
| Public landing tree | [f09cc384f54632160e31d0a1f78e2a40c875c850](https://gitlab.com/radiolaria/radik/-/tree/f09cc384f54632160e31d0a1f78e2a40c875c850) |
| Reference kernel | [800f38c3407b3f4ec93dc943c977ffeecb614881](https://gitlab.com/radiolaria/radiolaria-os/-/tree/800f38c3407b3f4ec93dc943c977ffeecb614881) |
| Accepted Stage08 evidence | [5ab152aff5417f159b93a2bd6edb70b63fc072d9](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage08_full_minimal_stand_passage/v01/actual_acceptance_01/README.md) |
| FULL03 acceptance | [5acff8196504ed0b5a6aaa8f4692cd8779696456](https://gitlab.com/radiolaria/radik/-/blob/5acff8196504ed0b5a6aaa8f4692cd8779696456/review/stage08_full_minimal_stand_passage/v01/perf_carrier_full03_acceptance_01/README.md) |

For a specific review concern, begin with the [question-to-mechanism index](https://gitlab.com/radiolaria/radik/-/wikis/engineer-start#find-the-mechanism-behind-your-question).

## Read the actual path

1. [Current preview](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/docs/local_interactive_preview.md), then [task intake and terminal](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/local_interactive_preview.py).
2. [Task specification](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/task_spec.py), including profile and meaning scope.
3. [Role contexts and consumption](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_roles.py), [transport](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/openai_plan_transport.py) and [prepared dispatch](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/prepared_dispatch.py).
4. [AVF, route Root and BSEP](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_semantics.py).
5. [Native orchestration](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_native.py), [business Work](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_work.py) and [nested CONTROL review](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_control.py).
6. [Memory eligibility and writeback](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/memory.py), [time](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/dynamic_temporal.py), [TaskStore](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/task_store.py).
7. [Entry](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/stage08_entry.py) and [operation closure](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/app/normal_session.py). The historical finite Stage08 dispatcher is not the preview's free-input command loop.

## Preserve the causal distinctions

**Cold and warm:** intake precedes memory selection. A qualifying warm path can use saved material through current checks. Otherwise a cold task proceeds through Orchestrator, route AVF/Root, runtime-built BSEP, Architect, native Work, Critic and final local acceptance.

**BSEP:** Bounded Semantic Evidence Packet. It is built by runtime and relationally validated. Architect receives the checked source-family projection, BSEP binding, predecessor product and current task/policy/sources; the full BSEP remains in the native source family. BSEP is neither a state matrix nor executable topology nor action permission.

**Model context:** explicit role requests carry no continuing conversation identifier and expose no tools. Their actual source texts and predecessor products are supplied by Radik. Do not claim that roles receive only BSEP, never exchange information, or cannot disclose data to the configured provider. Selected texts are sent after explicit consent.

**Native Work:** typed source/quote/provenance and producer-consumer checks establish concrete bindings. The accepted short comparison retains the model's semantic recommendation; native checks do not independently prove all meaning or arithmetic.

**Root/Host/Firewall:** local Root is native decision machinery. The current informational Host uses PURE capabilities and an empty action-packet registry. An external effect requires its separate scoped current permission and the bounded effect handle. TaskStore persistence is not effect SAVE.

**Time/memory:** current eligibility includes exact meaning scope, owner/policy/source relationships and time. A new read does not reset the original acceptance clock. A historical grant, receipt or replay is not current authority.

**AVF and game theory:** the current terminal has a finite route adapter. Accepted historical Stage05 evidence also retains the reference allocator changing seven selected checks from 4/3 to 3/4 under nine native work units. The reference kernel separately implements finite bargaining with feasibility, individual-rationality and Pareto checks, followed by Nash-product ranking. That recommendation remains advisory; it is not a Nash-equilibrium solver and is not called by the current three-route selector. The nine native units in the historical allocation are distinct from the preview's nine model-role attempts. [Source and recorded controls](https://gitlab.com/radiolaria/radik/-/wikis/how-it-works).

**Work structure:** `decomposed` Work consumes actual extraction outputs. The finite `nested` path uses parent/child CONTROL review of the exact Work obligation; it is not general recursive business decomposition. U1–U4 are foundation work steps. Variable horizontal/nested product composition remains bounded engineering work.

## Application history at a glance

The stages below are application milestones, distinct from reference Gates and U1–U4. This table is condensed from the same chronology as the [full evidence map](https://gitlab.com/radiolaria/radik/-/wikis/evidence-and-status#from-stage01-to-the-interactive-application). Read that map for the actual and controlled scope, composite acceptances, retained failures and version boundaries.

| Milestone | Contribution and evidence |
| --- | --- |
| **Stage01: canonical semantics and separated role contexts** | A defined semantic path with distinct inputs and outputs for the model roles. [Early-stage map](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/g2e_successor_passage/publication_drafts/stage04_examination_v01/READ_RADIK_STAGE04.xml#L91) |
| **Stage02: the owner's authorization** | An actual authorization path, with current applicability checked again for subsequent operations. [Authorization record in the stage map](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/g2e_successor_passage/publication_drafts/stage04_examination_v01/READ_RADIK_STAGE04.xml#L92) |
| **Stage03: fixed live work and a basic console** | Model contributions connected to native work, cold/warm/delta paths and a real local file write. [Fixed-profile record](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/g2e_successor_passage/publication_drafts/stage04_examination_v01/READ_RADIK_STAGE04.xml#L93) |
| **Stage04: tasks that can continue and survive a normal restart** | Dynamic document tasks, bounded same-task continuation, switching between tasks, selective source-change recomputation and qualified memory. [Accepted stage navigation](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/g2e_successor_passage/p31_actual_acceptance/reference_navigation.json) |
| **Stage05: experience changes the next check** | Source-bound experience that affects a later admitted native operation or bounded allocation. [Formal acceptance](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage05_qualified_experience_passage/v10_actual_acceptance/stage05_acceptance.json) |
| **Stage06: a result crosses an owner boundary** | External DRS exchange between two local peers with distinct Roots, state and signer capabilities. [Two-peer dossier](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage06_external_drs_passage/v01/actual_acceptance_01/README.md) |
| **Stage07: acquire a missing finite PURE capability** | A missing capability can be generated, independently admitted and consumed by the same task; a later task can rediscover and readmit it. [Capability dossier](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage07_pure_capability_passage/v01/actual_acceptance_01/README.md) |
| **Stage08: connect the finite minimal stand** | Bring role reasoning, selective change, peer evidence, PURE capability, composition and a permission-bound SAVE into the integrated profile. [Composite acceptance](https://gitlab.com/radiolaria/radik/-/blob/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage08_full_minimal_stand_passage/v01/actual_acceptance_01/README.md) |
| **FULL03: measure one optimization separately** | Reuse a guarded historical digest projection within its valid live scope while preserving fresh checks. [Accepted measurement](https://gitlab.com/radiolaria/radik/-/blob/5acff8196504ed0b5a6aaa8f4692cd8779696456/review/stage08_full_minimal_stand_passage/v01/perf_carrier_full03_acceptance_01/README.md) |
| **Local interactive preview: enter a task of your own** | A terminal entry path over the existing application, with chosen documents, live events, result inspection, history and normal exit. [Current preview](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/docs/local_interactive_preview.md) |

## Evidence baseline

Stage08's nine criteria are accepted on a composite basis: the achieved Actual25 execution/SAVE chain, corrected complete verification of the original seal and a separately genuine normal exit. Original failed/unknown statuses and the originally unexecuted exit remain preserved.

The later free-input observation demonstrates one real `compare`: three model-role calls, native Work, final Root acceptance, exact result readback, a checked fresh memory payload and normal closure. The raw `actual_acceptance=NOT_ASSERTED` field remains unchanged; reviewed disposition is separate. Warm use of that exact task and a real multi-task campaign were not established by that one record.

FULL03 compares one complete isolated E pair: 1057.05 to 825.72 seconds, a 21.88% reduction. It does not measure universal request performance or current startup speed.

Earlier accepted profiles separately establish selective reuse, normal-restart consumption, qualified experience, bounded peer exchange and finite PURE capability acquisition. Read each at its own pin and scope.

## Public export and next installation

The [export map](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/PUBLICATION_UPDATE_LOCAL_PREVIEW_01.json) maps 271 origins to 242 distinct bodies. Three private preserved-state bodies are absent; another pin refers to an already public historical descriptor. The source-only tree is not a portable reproduction of the owner's state or permission.

Prepare an independent state layout, current policy/admission and the user's own model access for another installation. Preserve unknown outcomes, consumed permissions and accumulated accounting when designing fresh sessions. A library record or old request binding cannot recreate live ownership.

The [roadmap pointer](ROADMAP.md) covers fresh sessions, clean-Mac installation, a clearer terminal, varied tasks and work composition, multiple independent Radiks and external DRS. The [XML reading map](READ_RADIK.xml) identifies the reading order. This handoff contains no private paths, used admissions or credentials.
