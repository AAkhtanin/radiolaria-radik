# Radiolaria: work, authority and evidence

Public architecture and demonstration note · revision 1.1

1 December 2026

## What one task can assemble

A task can assemble useful contributions from sources, models, deterministic programs and other owners. Each accepted result needs a defined meaning, identifiable inputs and a traceable computation. Missing evidence, refused disclosure and consumed resources remain visible. Each participant retains the decision authority over its own resources.

Radiolaria is a semantic execution runtime that assembles bounded work around a task. It connects qualified sources, models, deterministic computations and child tasks through explicit contracts, then checks which returned results downstream work actually consumes. Each participating owner keeps its own data, policy and decision authority. Cooperation does not create a shared super-owner. Memory preserves useful results and provenance; current conditions determine whether they can be used again. [1–5]

Radik is an application of that architecture. Its published banking example already connects model-authored computation, qualification by a receiving Host, independent business decisions, dynamic child work, a financial effect using synthetic funds, and signed retained results. The proposed COO report would apply these mechanisms to a new, finite reporting fixture. The report application, enterprise connectors and video described here are a proposal. [6]

### Three distinctions that make the diagram readable

- **A proposal, a permission and an executed result are different objects.** A model can propose work. A local owner decides what is allowed. The execution host records what actually ran.
- **Finding a source does not authorize its use or disclosure.** Discovery, source applicability, computation and release each have an explicit boundary.
- **Temporary work and retained evidence have different lifetimes.** Closing a task can release its execution context while keeping the accepted result and the history needed for accountability and safe recovery.

### Reading guide

The diagram and request flow explain the architecture. The ten-point review answers common architecture questions. The COO section defines the proposed report and video. The final sections identify existing evidence, the scope of the fresh checks, and the source versions behind this note.

<!-- page: landscape -->

## Whole architecture: one task, several independent owners

![Responsibility map: one local owner coordinates bounded work, a model contributes proposals, and another owner keeps its own decision boundary and history.](architecture.png)

The numbers show reading order. This is a map of responsibilities, not a mandatory sequence of every call. Discovery, validation and owner decisions can recur as the task develops. The initial bounded orchestrator proposal can precede construction of the later BSEP. Every model call has its own admission, context and budget checks. Consequential business actions take the scoped action path; an informational result can proceed to result acceptance without such an action. The adjacent owner applies its own checks to the request and released result. [1–5, 7]

The short names are defined below. The model lane is a computational contribution; a cloud provider's credential never grants authority over the enterprise's business resources.

<!-- page -->

## How a request becomes completed work

**Small glossary.** Root is an owner's local decision authority. DRS resolves qualified references and source metadata. AVF is the deterministic viability and ranking layer. BSEP means Bounded Semantic Evidence Packet. An ActionCommitPacket binds a scoped action decision to the checks performed by the Host and Effect Firewall. These labels name distinct responsibilities; the diagram is a reading aid for the source contracts.


**1. Establish the local task boundary.** The requester supplies intent. Local policy establishes purpose, permitted sources, scope, audience and resource limits. Root is the owner's local decision authority. A Root can operate deterministically under established policy; human approval is required where that policy calls for it. Intake acceptance does not authorize every later action. [1, 2]

**2. Find applicable material and propose a route.** DRS is a registry/resolver for qualified references, source metadata and applicable experience. Controlled stores hold source bodies and secrets. External discovery can identify another owner's material; disclosure still depends on that owner's decision. Historical relevance alone does not make a source current or usable. [1, 3]

**3. Qualify the semantic input.** AVF applies deterministic viability checks and ranking; a hard rejection cannot be rescued by a high score. The runtime builds a Bounded Semantic Evidence Packet (BSEP), including bounded facts, uncertainties, missing evidence and constraints, with role-specific projections. A live model critic, AVF and Root have different responsibilities. [1, 4]

**4. Execute and consume actual results.** The architect proposes structure and validation obligations. The runtime validates that proposal and constructs typed work. A child task can arise when required information or a calculation is missing. The parent uses named fields of the actual returned artifact. A generated program must pass the applicable qualification and admission process before use. [5, 6]

**5. Obtain a scoped commitment for a consequential action.** The local Root's commitment is represented by an ActionCommitPacket. The Host and Effect Firewall check the exact action, owner, admitted implementation, current bindings and attempt state. A past success receipt, a new prompt or a new credential does not itself authorize another effect. [1, 2]

**6. Accept the outcome and retain governed evidence.** Local acceptance checks the result against the task. Accepted outputs, references, decisions and operation evidence can be retained under policy. Integrity replay examines retained evidence without invoking the models or repeating an effect. Reuse of memory still requires current eligibility and authority. [1, 8]

**Actual ordering in the published dynamic Radik profile.** Local intake Root acceptance precedes the first orchestrator call. After that response is consumed, the runtime constructs the source family and DRS/AVF/BSEP material for the architect. Later critic input includes the actual executed work. The diagram therefore does not put a completed BSEP in front of every possible LLM call. [7]

### Why "fractal": vertical and horizontal branching

In Radiolaria, "fractal" means reusing the same bounded work pattern at different task scales. Vertically, a parent can open child work, which can repeat that pattern within depth, scope and budget limits. Horizontally, peer contributions can feed a larger task, such as operations and Finance feeding a quarterly report. Each parent consumes identified, typed results; no fixed two-way or three-way split is required. Several branches can share an owner; work across owners preserves their separate decision boundaries. Branching alone creates neither a new Root nor additional permission. Horizontal composition need not execute simultaneously. Consequential actions still require the responsible owner's current, scoped authorization. [1, 2, 5, 11]

<!-- page -->

## Architecture questions: 1–5

Policy ownership and source discovery are separate responsibilities. These answers distinguish architecture, application profiles and deployment choices.

### 1. Must parties disconnect before and after each task?

**Task-scoped execution is supported; universal disconnection is not required.** A working relationship can be assembled for a task and retired afterwards. The participants may already have a business relationship, established keys or reusable transport connections. Task lifetime, permission lifetime and connection lifetime are different. [1, 3]

### 2. What must participants know about each other?

**Unnecessary identity data can be withheld.** Participants still need to authenticate the relevant owner, service or key and verify the allowed purpose. Selective disclosure or pseudonymous identifiers can be used where the application permits them. Total mutual anonymity is not an architectural property. [2, 3]

### 3. Who can reconstruct an earlier interaction?

**Reconstruction follows each owner's evidence and disclosure policy.** An owner can inspect its own retained records. Cross-owner reconstruction depends on the evidence exchanged and additional access permitted by its owners. There is no general cryptographic “both parties must consent” rule that makes all traces unreadable otherwise. [2, 8]

### 4. How can an enterprise change its rules?

**Yes, within the authority it actually owns.** An enterprise can manage its policies, permitted sources and admitted capabilities through controlled updates. An update can change future eligibility; it does not overwrite another owner's policy or silently rewrite the evidence of an earlier transaction. [1–3]

### 5. Can authoritative sources update policy automatically?

**Authoritative material can supply evidence for a policy update.** Provenance, jurisdiction, effective dates and applicability must be evaluated, and the relevant owner must authorize activation. Downloading a document does not establish legal compliance or confer new permissions. A universal automatic legal-policy service is not claimed by the current implementation. [1, 3]

<!-- page -->

## Architecture questions: 6–10

### 6. What does transport protection establish?

**Protection is defined per boundary.** The recorded Radik transport profile uses mutually authenticated TLS, while signed artifacts bind particular content and outcomes. The cited transport runs used owner-pinned test identities on one physical Mac. These controls do not establish immunity to compromised endpoints, keys, dependencies or host administration. Encryption, authenticity, semantic correctness and permission remain separate checks. [3, 9]

### 7. What remains after a task is complete?

**Temporary execution can finish while governed history remains.** Accepted results, operation state, receipts and useful memory support accountability and recovery. Retention policies may delete selected content. Local completion does not prove that a remote SaaS has deleted logs or stopped an already-dispatched request. [7, 8]

### 8. What does local DRS retain or disclose?

**Local evidence is retained; only permitted information is released.** DRS can hold metadata and references to controlled stores rather than all raw payloads. Useful cooperation can disclose an approved result, receipt or aggregate. Evidence granularity follows the task and policy; it does not require copying another owner's private internal history. [3, 8]

### 9. How are missing replies and repeated attempts handled?

**A new task topology is not the security mechanism.** Authenticated exchanges, exact bindings, operation identity, current authority and retained attempt state govern the relevant boundaries. A retry cannot erase a previous unknown outcome by obtaining a new ID. Two separately authorized purchases may legitimately have the same parameters. Evidence replay is deliberately possible without replaying the effect. [1–3, 8]

### 10. What context reaches an existing model?

**Existing models can work from bounded task context without enterprise-specific retraining.** Approved fields and aggregates can keep sensitive raw data inside its owner's domain. Generic approved text is not automatically PII-free: the actual model requests and exports must be inspected for the selected profile. Local/private model placement requires a working adapter. Provider training and retention terms are separate from payload minimization. [4, 7]

<!-- page: landscape -->

## Proposed COO demonstration: useful work with separate ownership

**Status: proposed fixture; not an implemented fintech integration or recorded video.**

The first fixture uses synthetic business records for the closed calendar quarter Q4 2025: 1 October 2025 through 31 December 2025, with an explicit timezone and exclusive upper boundary of 1 January 2026. A current-year version would be labelled Q4-to-date with a cutoff. It would not describe future December activity as an observed completed quarter.

![Proposed COO-report fixture: operations, Finance and provider sources release only permitted contributions; the report retains their evidence. This is not a recorded enterprise integration.](fintech.png)

<!-- page -->

## Disclosure decisions for the proposed report

The logical domains may map to several services under one enterprise or to independently administered participants. A simulated vendor source must be labelled as a fixture; it is not evidence of a live vendor integration.

Discovery starts from registered or owner-declared sources and permitted subscription metadata. An unknown subscription remains a discovery task. Models can use report-local aliases where they do not need Customer IDs; authorized identifiers can be rendered locally in the final report.

**The application permission question:** may Finance explicitly authorize release of cost aggregates by Customer ID and service category while the COO remains unable to read raw accounting or billing? If yes, Finance computes and releases that allowed contribution. If no, the report uses permitted utilization measures and marks cost analysis unavailable. A derived aggregate is still a disclosure requiring permission.

<!-- page -->

## Define the five outputs before computing them

| Requested output | Computation and interpretation |
| --- | --- |
| Top 3 resource-intensive services, by client | Show staff hours, vendor hours/tickets and technical usage separately. An overall cost ranking requires approved, comparable cost aggregates and a declared allocation rule. Reconcile each Customer ID contribution and prevent double counting. Missing costs remain missing. |
| Top 3 busiest resources, by service and client | Use measured capacity-time divided by eligible available capacity-time within a comparable resource class. Define the denominator and time window. Show unattributed use explicitly. CPU-hours, storage accesses and identity activity cannot be added into one physical quantity. |
| Top 3 underutilized resources | Rank within a declared class or use an explicitly permitted economic measure. Low activity alone does not establish waste: backup storage, emergency identities and retained data can be intentional. This report does not delete, disable or cancel resources. |
| Top 3 processes below industry efficiency | Compare matched units, process definitions, cohorts, periods and aggregation methods. Keep elapsed time, human time, compute and cost distinct. An incompatible or unavailable benchmark yields no comparison. The first synthetic fixture labels its reference data as a demonstration reference, not an observed industry average. |
| Top 3 automated versus top 5 mostly manual processes | Derive straight-through and manual-touch shares from actual intervention events for completed eligible work items. Display sample size and human minutes per item. Unknown history is a coverage defect. Define whether the two lists may overlap rather than silently changing the ranking rule. |

For a compatible positive benchmark, a simple relative gap is **observed metric per completed unit / comparable reference − 1**. The report names that metric and its unit. A larger value is not automatically a worse business outcome for a different service mix.

The fixture also fixes currency, taxonomy revisions, source coverage and any allocation assumptions. Usage during the quarter and performance of work completed in the quarter are separate cohorts. Fewer than three valid comparisons produce fewer than three reported entries.

Process knowledge that exists only in someone's head requires an attributed contribution from the responsible person. A description can explain a workflow; it does not establish unrecorded historical hours or interventions.

<!-- page -->

## Video storyboard and acceptance

Target duration: approximately 6–8 minutes. This is a proposed filming sequence, not a delivery commitment.

| Scene | What the viewer can verify |
| --- | --- |
| 1. The request | Quarter, purpose, permitted audience, source scope and model-call budget are visible. The COO requests a report, not a payment or infrastructure change. |
| 2. Contributions | Operations returns measurements; Finance returns only an authorized aggregate; provider and benchmark contributions retain their source and owner identities. Show one sender record beside the actual receiver record. |
| 3. A real information gap | Ticket counts cannot silently become human-hours. A bounded child task requests an allowed measurement or documented mapping; the parent consumes its exact return. If none exists, that dimension stays unknown. |
| 4. A changed pending source | Change a revision or invalidate a still-pending contribution. Show the current check, affected work and re-evaluation or refusal. Earlier accepted results retain their original provenance. |
| 5. Management result | Display all five panels, drill into one numerical result, and show why the deliberately incompatible benchmark was excluded. Display actual calls and available usage measurements. |
| 6. Completion and reopening | Close the temporary task and reopen its permitted result and evidence. A request for raw restricted material remains refused while the useful report remains available. |

**Acceptance before filming:** all five numerical outputs match the fixture oracle; allocations reconcile; an allowed aggregate succeeds and a forbidden disclosure fails; complete recipient/model payloads and exports contain only allowed fields; revision bindings match the work actually consumed; budget exhaustion does not cause hidden retries; required history survives; no unauthorized business effect occurs.

**Budget precision.** The present published provider route demonstrates bounded call admission. It explicitly does not establish a hard server-side output-token cap, and closing a stream does not prove remote cancellation. The demo must show the limits actually enforced and label unknown usage. A strict billed-token ceiling requires a provider route with an enforceable reservation/cap. Deterministic computation can avoid unnecessary model calls without implying zero CPU, network or storage cost. [7]

<!-- page -->

## Enterprise security and accountability

The useful Zero Trust connection is explicit verification at resource and execution boundaries. NIST SP 800-207 rejects implicit trust based only on network location or ownership. Radiolaria's owner decisions, scoped inputs, present eligibility and execution checks can be explained against that principle. This is an architectural mapping, not a claim of certification or complete NIST conformance. [10]

| Enterprise question | Architectural answer |
| --- | --- |
| Who may contribute or see data? | Each owner controls its sources, permitted computations and released fields. Model input is itself a disclosure boundary. A Customer ID may still be sensitive. |
| What may a model decide? | Its outputs are bounded proposals or observations. It cannot issue a business permission through the admitted model interface. Local checks control use of those outputs. |
| What prevents an approved plan from becoming an unrelated action? | Exact task, source, implementation, recipient/purpose and action bindings are checked at the relevant boundary. Current state and operation history remain distinct from a prior approval. |
| What can an auditor reconstruct? | The authorized chain of sources, decisions, computations, consumed results and outcomes. A signature establishes a statement's origin/integrity; its content and coverage still determine what the statement proves. |
| What remains trusted? | Correct Host/validator implementation, deployed isolation, key handling, owner policy and the truth/coverage of source evidence. An endpoint compromise or false source data is not solved by calling an architecture Zero Trust. |

Two useful expressions summarize the typed distinctions:

**Valid signature ≠ factual truth ≠ current permission ≠ performed action.**

**Retained evidence from an earlier run ≠ permission for a new action now.**

Enterprise deployment must establish its actual process/OS isolation, secrets management, retention, source agreements and provider terms. The Python contracts alone are not a sandbox against arbitrary hostile code sharing the interpreter. Cryptographically inspectable evidence supports an audit; legal admissibility and regulatory classification depend on the applicable context. [1–4, 8–10]

<!-- page -->

## What already works: the published bank checkpoint

The public Radik record contains two distinct sessions. An authoring session produced a 95-byte WASM tariff from one live bank-role contribution, recorded qualification over integer inputs 1–8,000, admitted the module, and made two previews with zero purchases. A later sale used a fresh bank Host, requalified the identical bytes and obtained the relevant owners' separate business decisions. Code portability did not carry the old admission or spending authority into the sale. [6]

In the sale, a Recipe child returned two mushroom portions per pizza. The parent consumed that exact return. Four pizzas at 14.25 plus four lemonades at 2.50 yielded **67.00 GAME_EUR**. The tariff returned a **0.50** fee; settlement recorded **−6700 + 6650 + 50 = 0** in minor units, with a balance change from **80.00 to 13.00**, one debit and one signed kitchen ticket. The recorded outcome ends at kitchen acceptance.

The sale recorded **12 of 15 permitted live role calls** and three signed records. Customer, bank and merchant are the economic decision owners; the kitchen ticket is under the pizzeria's Root. Four participant windows therefore do not establish four independent Roots. The run used synthetic funds on one Mac. [6]

### Recorded baseline verification

The baseline technical review records the following unmodified offline checks on **1 December 2026 at 00:18 Europe/Tirane**, against commit `c575eed0095cbaf72bee5914a492c1429df4d010`:

- `python3 -I -B verify.py`: exit 0; three Ed25519 signatures and the recorded order, child-result, fee and settlement joins verified.
- `node checks/wasm_domain_check.cjs tariff.wasm`: exit 0; **8,000/8,000**, zero mismatches; exact 95-byte module, zero imports and one function export.

These checks verify recorded evidence and recompute the tariff's finite arithmetic domain. They do not rerun the historical live models, Host qualification, application settlement, private recovery controls or private privacy audit. The public package is an inspectable working example; it is not a public installer of the newer application or a completed COO-report implementation. [6]

The next report fixture would require explicit disclosure decisions, synthetic source records, agreed metrics, the chosen application/provider profile and acceptance. It can remain a bounded application exercise without changing the frozen core or committing to enterprise connectors.

<!-- page -->

## Source versions and verification pointers

This public revision updates the explanation and diagrams. It adds no execution result. The two diagrams are architectural projections; the bank exhibit is a recorded experiment, and the enterprise report remains a proposal.


Core baseline: `cf4840cfde1d64db1a208502c21aa3e8bfbfa716`.

Radik public evidence and presentation: `c575eed0095cbaf72bee5914a492c1429df4d010`, containing the banking evidence first published at `64da091d791f82318c9885bad68688dc2041d857`.

Current architecture law controls the core description. Historical design documents do not override it. Source-level observations of the published application profile are not a source audit of every later privately built application.

1. [Current architecture law: request flow, ownership, effects and memory](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/specs/current_architecture_lock_v01.md#L237).
2. [Deterministic Root decision boundary](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/root_decision_v01.py); [independent owners](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/multiroot_v01.py); [Host execution checks](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/work_execution_host_v01.py); [Effect Firewall](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/effect_firewall_v01.py).
3. [Local DRS](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/local_drs_v02.py); [external disclosure contracts](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/external_drs/gate5_contracts_v01.py).
4. [AVF viability/ranking](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/avf_v02.py#L355); [bounded context packets](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/context_packets.py); [semantic contributions](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/semantic_work_v01.py).
5. [Runtime work construction and actual child-result consumption](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/work_composition_v01.py#L201).
6. [Bank checkpoint README](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/README.md); [presentation](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/PRESENTATION.md); [record verifier](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/verify.py); [WASM domain check](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/checks/wasm_domain_check.cjs).
7. [Radik intake](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/pilot/mac/app/dynamic_native.py#L268); [orchestrator-to-BSEP ordering](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/pilot/mac/app/dynamic_roles.py#L619); [provider dispatch and budget limitations](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/pilot/mac/app/openai_plan_transport.py#L2368).
8. [Integrity replay without repeated effects](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/integrity_replay_v01.py); [Radik retained accepted results](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/pilot/mac/app/task_store.py#L516).
9. [Recorded network bank profile](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/drs-network-bank-07/README.md); [portable peers profile](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/drs-portable-peers-06/README.md).
10. [NIST SP 800-207: Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final).

11. [Recursive child work](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/fractal_runtime_v02.py#L18683); [depth, scope and budget bounds](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/hedgehog/kernel/fractal_runtime_v02.py#L10689); [task geometry and owner boundaries](https://gitlab.com/radiolaria/radiolaria-os/-/blob/cf4840cfde1d64db1a208502c21aa3e8bfbfa716/docs/showcase/radiolaria_os_v01/chapters/02_geometry.md#L21).
