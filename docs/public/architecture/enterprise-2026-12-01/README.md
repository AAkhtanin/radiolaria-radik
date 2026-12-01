# One task. Independent owners. Inspectable results.

Radiolaria assembles bounded work from sources, models, programs and child tasks. Each participating owner decides what may use or change its resources. Accepted results and operation history remain available under that owner's rules, with current checks before reuse.

**Start here:** [Illustrated architecture note (PDF)](ARCHITECTURE.pdf) · [Text and source links](ARCHITECTURE.md) · [Offline page](index.html)

## Follow one request

![Responsibility map with separate owner boundaries, bounded model contributions, current action checks and retained history.](architecture.png)

**Read the numbers as reading order, not a mandatory execution sequence.** Discovery, qualification and local owner decisions can recur. Work can branch into children or combine peer contributions; the next action still belongs to its responsible owner. An informational result need not perform a business effect.

[Open the full vector diagram](architecture.svg)

| Question | Where to look |
| --- | --- |
| What may this task use? | Local intake, source scope, audience and budget. |
| What do models contribute? | Bounded proposals and observations, checked before use. |
| Who authorizes an effect? | The responsible local owner, with exact Host and Effect Firewall checks. |
| What survives a lost reply or closed task? | Owner-governed operation evidence and accepted results; later use is checked again. |

## Examine a recorded example

The [bank checkpoint](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/README.md) follows a model-authored tariff computation into a later purchase with synthetic funds. The receiving bank admits the code locally; the customer, bank and merchant retain separate business decisions. Three signed records connect settlement, payment and kitchen acceptance for one order.

The exhibit includes [offline signature and record checks](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/verify.py) and a [replay of all 8,000 declared integer tariff inputs](https://gitlab.com/radiolaria/radik/-/blob/c575eed0095cbaf72bee5914a492c1429df4d010/docs/public/evidence/bank-authored-tariff-settlement/checks/wasm_domain_check.cjs). Those commands verify the published records and tariff arithmetic. They do not rerun the historical live models, full Host lifecycle or the separate private recovery/privacy controls. Trust in the fixture keys is established outside the exhibit.

## Explore a proposed enterprise application

![Proposed reporting fixture with separately permitted operational, financial and provider contributions.](fintech.png)

**Status: proposed fixture, not a recorded enterprise integration.** A COO report could combine permitted measurements and aggregates while raw accounting remains within Finance's boundary. A refused disclosure or incompatible benchmark remains visible. [Read the proposed outputs and acceptance criteria](ARCHITECTURE.md#proposed-coo-demonstration-useful-work-with-separate-ownership).

## Version and scope

- Public documentation revision: **1.1 — 1 December 2026**.
- Core source baseline: `cf4840cfde1d64db1a208502c21aa3e8bfbfa716`.
- Bank evidence baseline: `c575eed0095cbaf72bee5914a492c1429df4d010`.
- This documentation revision changes explanation and diagrams. The execution evidence remains at its original commits.
- [SHA-256 checksums](SHA256SUMS.txt) cover this public package. Checksums establish byte consistency, not independent identity or current permission.
