# Radik — give it a task, follow the work

**[Start here · Green 21.3 for Apple Silicon](docs/public/online-pizzeria-21-3/README.md)** · [Download Green 21.3](https://gitlab.com/radiolaria/radik/-/raw/0d918448987663f5c0c07ab911d4cab357c19b43/docs/public/downloads/Radik_Online_Pizzeria_21.3-r05_Mac_arm64.tar.gz?inline=false) · [Previous Green 21.2](docs/public/online-pizzeria-21-2/README.md)

**Radik is an interactive application built on the Radiolaria reference kernel.** Bring a question and the files it depends on. Follow the model contributions, local work and decisions behind the saved outcome.

**Green** is the browser workspace. **Liquid Transfer Station** is a domain application with synthetic instrument readings, investigation cases and inspectable work. Both are available in Green 21.3.

**[Earlier Green + Station preview (22 November)](https://gitlab.com/radiolaria/radik/-/releases/mac-green-station-preview-20261122/downloads/Radik_Green_Station_Mac_Preview_20261122.tar.gz)** · **[Installation guide](https://gitlab.com/radiolaria/radik/-/wikis/green-station-mac-preview)** · **[Wiki](https://gitlab.com/radiolaria/radik/-/wikis/home)** · **[FAQ](https://gitlab.com/radiolaria/radik/-/wikis/faq)**

For the 22 November preview, extract its archive and open `Radik Green Station/OPEN_RADIK.command`. CPython 3.14.5 and the required dependencies are included. Green opens first; **Liquid Transfer Station** opens the station, and **Open Green cockpit** returns to the same draft.

## Play Online Pizzeria with three people

Use the same Mac release for all three installations. One player opens **Create room** and shares the code. Two players choose **Join with code**. Each chooses a seat as customer, bank or pizzeria with its kitchen. The game uses training funds. Each owner approves their own actions.

[Current game and live role instructions for 21.3](docs/public/online-pizzeria-21-3/ONLINE_GAME_EN.md) · [Three-Mac field purchase and one-Mac live rehearsal, with answers and receipts](docs/public/evidence/green-field-and-live/README.md)

[21.2 pizzeria guide](docs/public/online-pizzeria-21-2/pizzeria.md) · [21.2 bank guide](docs/public/online-pizzeria-21-2/bank.md) · [21.2 customer guide](docs/public/online-pizzeria-21-2/customer.md)

[Earlier Green 21.2 release](docs/public/online-pizzeria-21-2/README.md) · [One-Mac rehearsal XML](docs/public/online-pizzeria-21-2/REPORT.xml) · [Earlier 21.1 field guide](docs/public/green-field-guide/README.md) · [Station–Workshop checkpoint](docs/public/green-field-guide/checkpoints.md)

### Follow a field purchase from discovery to kitchen acceptance

Green 21.2 connects a seller's published menu, the customer's selected offer, a **21.75 GAME_EUR** bank settlement, and the kitchen's separate acceptance. The saved field package contains **11 verifiable Ed25519 signatures** and matching bank records from different participants' copies.

[Inspect the field checkpoint and run the offline verifier](docs/public/evidence/green-21-2-field-drs/README.md).

## Follow a request across independent station and workshop owners

A station asked for 35 minutes with a technician and a test stand. The workshop returned a signed request for its own owner’s approval. After that approval, a live author supplied a missing operation. Two local Hosts admitted the same Wasm and each parent used its child’s return. The station accepted the workshop’s signed offer for minutes 95–130 of the shift.

[Read the checkpoint](docs/public/evidence/station-workshop-live-u3/README.md) · [Download the offline evidence reader and verifier](docs/public/downloads/RADIK_STATION_WORKSHOP_PUBLIC_20261202.tar.gz)

[Presentation and evidence map](docs/public/evidence/station-workshop-live-u3/presentation/README.md)

## Follow a live task that needed new code

A workshop scheduling task requested a missing operation. A live author supplied its code, the local Root admitted the examined module, and the parent used its output. A later revision found the same source through LocalDRS and obtained a fresh admission.

[Read the Green U3 checkpoint and replay the module offline](docs/public/evidence/green-u3-workshop/README.md)

## Join a shared training world with Green 20.1

Three Green installations completed a guest checkout through a relay on one Apple Silicon Mac. The operator supplies the guest kit. A second physical Mac and an independent network are the next trial.

[Guest guide, checksum and local rehearsal](docs/public/evidence/network-20-1-guest-rehearsal/README.md) · [Inspect the source changes](source/network-20-1/README.md)

## Verify the NETWORK-19 checkout

A live customer selected one mushroom pizza and three lemonades in a local three-participant world. One authorised 22.10 GAME_EUR purchase produced one bank debit and one kitchen ticket. After the bank reply was withheld, the customer recovered the original receipt. Browse the recorded answers or verify the signed outcome offline on Apple Silicon.

[Read the checkpoint and its three entry points](docs/public/evidence/network-19-typed-cart/README.md) · [Explore the live responses](docs/public/evidence/network-19-typed-cart/checkout.html) · [Machine-readable report](docs/public/evidence/network-19-typed-cart/REPORT.xml)

## Understand the architecture

Follow one task through useful computation, independent owner decisions and retained evidence. The illustrated note connects the architecture to a recorded bank settlement and a proposed enterprise reporting application.

[![One task across independent owners, with bounded work and retained evidence.](docs/public/architecture/enterprise-2026-12-01/architecture.png)](docs/public/architecture/enterprise-2026-12-01/README.md)

[Read the architecture](docs/public/architecture/enterprise-2026-12-01/README.md) · [Open the illustrated PDF](docs/public/architecture/enterprise-2026-12-01/ARCHITECTURE.pdf) · [Inspect the recorded bank example](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/README.md)

## See why the history matters

- **A source changes.** An inventory total starts at 28 pieces. The amended source reports boxes; a child branch returns the packing conversion and the total becomes 36. [Explore the controlled file exercise](https://gitlab.com/radiolaria/radik/-/wikis/green-file-task).
- **A measurement returns.** New evidence changes a station determination while the earlier answer remains recorded. A later case retrieves the old result and uses its own fresh readings. [Inspect the measurement-return experiment](https://gitlab.com/radiolaria/radik/-/wikis/liquid-transfer-station#what-a-returned-measurement-changes).
- **A case stops.** A declined request or an uncertain role outcome retains its own status. A receiver acknowledgment and a signal's recovery remain distinct events. [Follow the recorded station cases](https://gitlab.com/radiolaria/radik/-/wikis/liquid-transfer-station).

These examples have separate evidence records. The [version map](https://gitlab.com/radiolaria/radik/-/wikis/evidence-and-status) identifies what was observed in each one.

## Earlier Mac preview — 22 November 2026

The package was checked on **Apple Silicon, macOS 26.5.2 (25F84), Chrome 157.0.8103.80**. The local check covered launch, workspace creation, two selected files, draft retention across navigation, updating synthetic telemetry and orderly shutdown, with **zero model attempts**.

The next acceptance checks are live sign-in, submission through **Send**, a complete connected station investigation on this package, then installation and a first task on a second physical Mac.

| Entry | Use it for |
| --- | --- |
| [Release and installer](https://gitlab.com/radiolaria/radik/-/releases/mac-green-station-preview-20261122) | Download the complete Mac package |
| [Use Radik](https://gitlab.com/radiolaria/radik/-/wikis/use-radik) | Prepare a question, review files and follow the outcome |
| [Recorded exhibition](https://gitlab.com/radiolaria/radik/-/archive/389d6450995855e472f5913d927601adf2ab3465/radik-389d6450995855e472f5913d927601adf2ab3465.zip) | Extract and open `exhibitions/liquid-transfer-station/index.html`; no new model requests |
| [Engineer start](https://gitlab.com/radiolaria/radik/-/wikis/engineer-start) | Follow the source and evidence for each version |
| [READ_RADIK.xml — start here with an AI assistant](https://gitlab.com/radiolaria/radik/-/raw/main/docs/public/READ_RADIK.xml) | One reading map for installation, architecture, current source, examples and historical evidence |
| [Release curator XML](https://gitlab.com/radiolaria/radik/-/releases/mac-green-station-preview-20261122/downloads/green-station-curator.xml) | Inspect the exact package, station inventory and recorded checks |
| [Roadmap](https://gitlab.com/radiolaria/radik/-/wikis/roadmap) | See the next acceptance checks and planned expansion |

**Source:** [`8622a8b`](https://gitlab.com/radiolaria/radik/-/tree/8622a8b0cd17d65a7615db559a37fa9a557577e1), tag `mac-green-station-preview-20261122`. The default `main` branch is the documentation entry. The release asset supplies the installable runtime; the pinned preview tree supplies its source.

Installer SHA-256:

```text
e3f8b77166f3ca70a3b91eea7db07f8fab5913e2586c383f42d537341ce1d7a4
```

## One entry for your AI assistant

Give your assistant **[READ_RADIK.xml](https://gitlab.com/radiolaria/radik/-/raw/main/docs/public/READ_RADIK.xml)** and ask it to follow the reading map. It connects the application, installation guide, architecture, current browser source, reference kernel, recorded examples and Stage01–08 history.

The map explains which documents to read and which questions to trace through the code. It keeps implementation, observed runs and planned work attached to their versions. The linked source and evidence provide the detail behind each claim.

## Architecture and earlier evidence

[How it works](https://gitlab.com/radiolaria/radik/-/wikis/how-it-works) · [Authority and data](https://gitlab.com/radiolaria/radik/-/wikis/authority-and-data) · [Memory and time](https://gitlab.com/radiolaria/radik/-/wikis/memory-and-time) · [Work and branching](https://gitlab.com/radiolaria/radik/-/wikis/work-and-branching)

The 17 November terminal run, 18 November Mac Pilot and Stage01–08 records remain historical evidence with their own versions. Their installation requirements and measurements apply to those releases. The current Green package starts with the download above.

<details>
<summary>Read the preserved terminal-pilot and Stage08 documentation</summary>

Stage08's nine finite functional criteria are accepted on ratified composite
evidence. Original Actual25 failed dispositions and historical UNKNOWN records
remain unchanged. The finite FULL03 optimization is separately accepted.

## Radik: an interactive application on Radiolaria

Type a task, choose the source texts and follow the work behind the answer. Radik combines model-role proposals with native execution, local acceptance, source bindings and task memory. At the 17 November checkpoint, the local terminal supported comparison, explanation and verification tasks, successive task entry within an admitted session, result inspection and normal exit.

The subject of a task comes from the user. The current capabilities set the boundaries of what Radik can do with it. One recorded free-input run compares two museums; that is an example of the interactive path, not the application's domain.

**Mac Pilot, 18 November 2026.** That versioned package provided installation, separate owner login and repeated-session entry. A [recorded installation and task on the author's Mac](docs/public/MAC_PILOT_OWNER_RUN_20261118.md) reached a result, checked memory writeback and normal closure. The next independent check is another Mac, its user's own account and their first task.

- [Wiki home](https://gitlab.com/radiolaria/radik/-/wikis/home)
- [Use Radik](https://gitlab.com/radiolaria/radik/-/wikis/use-radik)
- [How it works](https://gitlab.com/radiolaria/radik/-/wikis/how-it-works)
- [Authority, data and permission](https://gitlab.com/radiolaria/radik/-/wikis/authority-and-data)
- [Memory and time](https://gitlab.com/radiolaria/radik/-/wikis/memory-and-time)
- [Roadmap](https://gitlab.com/radiolaria/radik/-/wikis/roadmap)
- [Engineer and LLM reading map](https://gitlab.com/radiolaria/radik/-/wikis/engineer-start)
- [Evidence and full application history](https://gitlab.com/radiolaria/radik/-/wikis/evidence-and-status)
- [Mac Pilot source, 18 November](https://gitlab.com/radiolaria/radik/-/tree/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac)
- [Interactive source baseline, 17 November](https://gitlab.com/radiolaria/radik/-/tree/e8537504264f5ea8fa5d38d5895e6cad533c64cd)

Radik is the application. [Radiolaria](https://radiolaria.dev/) supplies its reference kernel and runtime architecture.

- [Accepted Stage08 source and dossier](https://gitlab.com/radiolaria/radik/-/tree/5ab152aff5417f159b93a2bd6edb70b63fc072d9/review/stage08_full_minimal_stand_passage/v01/actual_acceptance_01)
- [FULL03 measurement and scope](https://gitlab.com/radiolaria/radik/-/blob/5acff8196504ed0b5a6aaa8f4692cd8779696456/review/stage08_full_minimal_stand_passage/v01/perf_carrier_full03_acceptance_01/README.md)
- [17 November local-preview source](https://gitlab.com/radiolaria/radik/-/tree/e8537504264f5ea8fa5d38d5895e6cad533c64cd)
- [Preview guide and limits](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/docs/local_interactive_preview.md)
- [17 November source export map](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/PUBLICATION_UPDATE_LOCAL_PREVIEW_01.json)
- [Agent entry](https://gitlab.com/radiolaria/radik/-/blob/e8537504264f5ea8fa5d38d5895e6cad533c64cd/review/stage08_full_minimal_stand_passage/v01/READ_RADIK_STAGE08.xml)

## Recorded local-preview task — 17 November 2026

The owner freely entered a compare task using two selected fictional museum
texts. Three real model roles, native Work, local Root acceptance, exact durable
result/readback, memory writeback and normal EXITED were observed. No E or SAVE
ran. TaskStore persistence is not effect SAVE; this task did not exercise warm
memory reuse. Compare/explain/verify have their separately qualified controlled
and data coverage; only compare used the real provider in this session.

The answer distinguishes B's explicit Thursday evening entry, membership 18
versus 20, separate guest tickets and unknown conditions. Missing evening detail
for A is not treated as a prohibition. This is evidence from supplied texts,
not an external fact check. Raw receipts remain unchanged; acceptance is separate.

At that checkpoint, the v03 response contract separated semantic model fields from host-supplied
identity/request bindings. Exact stored model responses and public final text
remain visible; neither model output nor memory grants action permission. Current
Root/Host, consent, source and execution checks remain in force.

That preview update published the full reviewed implementation delta: original UI,
transport/consumers, host binding and visibility, with 271 installed origins
mapped to 242 distinct bodies. Four other installed pins are outside that current
export: three private preserved-state bodies and one already-public historical
reference descriptor. Earlier export maps remain historical.

The 17 November preview used 1–4 approved UTF-8 files, finite nine-role accounting,
E=0/SAVE=0, one-use session admission and manual owner-specific setup. Its consumed
admission is historical evidence, not transferable installation material. The
18 November Mac Pilot adds a package and installation-owned session launcher;
its next checkpoint is an independent Mac, its user's own account and first task.

That 17 November session reached READY in 26.300 s, displayed its answer
314.921 s after confirmation and closed 4.997 s after exit. Total 517.181 s
includes 167.777 s human waiting. These scopes are not a universal latency claim.
FULL03's isolated whole-process 21.88% / native-E 26.30% reduction is a separate
measurement, not a startup or provider-speed claim.

The descendant source branch is `stage08/accepted-actual25-20261116`. The earlier
[WIP snapshot](https://gitlab.com/radiolaria/radik/-/tree/7e24c197cc48901ae95e981eecd35a4df4c7f1a1)
and published history remain preserved. Stage04–07 materials, licenses and frozen
reference `800f38c3407b3f4ec93dc943c977ffeecb614881` remain unchanged.
This main commit is a landing page; source and finite evidence are pinned above.

This authorized source-only lineage is not a full mirror of the original private
repository or the Mac runtime. [Origin and missing history](PUBLICATION_ORIGIN_STAGE08.json)
are preserved; unavailable objects/tags are not invented. Credentials, runtime
state, runnable owner admissions, private payloads and diagnostic archives are
not uploaded. The historical source-only export remains distinct from the
[18 November Mac Pilot release](https://gitlab.com/radiolaria/radik/-/releases/mac-pilot-20261118); the named release asset supplies the installation package.

## Mac Pilot installation and owner-run record — 18 November 2026

The [Mac Pilot source](https://gitlab.com/radiolaria/radik/-/tree/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac) records the reviewed package revision. The complete installable archive is the named release asset above, not the Git tree. Its SHA-256 is `8ab7944b454c0969fc6ef9d1ec98bd744995172475f7a7a076093707215a9ce4`.

The package's [controlled acceptance record](https://gitlab.com/radiolaria/radik/-/blob/772c61f72d2fe0d1c6f1df4ab149e32d8f2a8793/pilot/mac/PILOT_ACCEPTANCE.json) covers two sessions using synthetic provider responses and genuine native Work and persistence. The separately supplied [owner Terminal record](docs/public/MAC_PILOT_OWNER_RUN_20261118.md) shows a new installation, separate authorization, three model-role attempts, an accepted informational task, result and memory inspection, and `CLOSED`. These are separate observations; neither establishes an installation on a different physical Mac.

Follow `START_HERE_RU.txt` for the environment check, installation, your own login and the supplied museum example. For later sessions, use its installed `RUN --recover-auth` instructions with the same data root; history and remaining budget persist. The pilot remains informational: E0 / effect SAVE0.

See [LICENSE](LICENSE). Existing attribution and evidence authorship are retained.

</details>

See [LICENSE](LICENSE). Existing licensing, attribution and evidence authorship are retained.
