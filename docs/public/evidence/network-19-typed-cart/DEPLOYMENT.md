# Physical deployment of the accepted NETWORK-19 run

**The recorded run used three installations of a local Mac package with an ordinary browser interface.** The browser connected to local Python runtimes and participant services. It was not the entire application, and this experiment did not require a common cloud authority to make the bank's or merchant's decisions.

The recorded deployment used one physical Apple Silicon Mac. Three separate installations represented the customer, pizzeria and bank. The pizzeria installation also started its kitchen service. Linux discovery ran in Docker Desktop on that same machine. The external model API was the only model provider used by the accepted customer task.

```mermaid
flowchart TB
  subgraph Mac["One tested Apple Silicon Mac"]
    C["Customer installation: browser, backend, authoring runtime and peer"]
    P["Pizzeria installation: browser, backend, merchant and kitchen peers"]
    B["Bank installation: browser, backend and bank peer"]
    D["Linux discovery service in ARM64 Docker Desktop"]
    C <-->|"Menu and ticket messages, separate service identities"| P
    C <-->|"Payment and read requests, signed outcomes"| B
    P -->|"Publish service descriptor"| D
    C <-->|"Discover current descriptor"| D
  end
  C -->|"Three customer-role requests over HTTPS"| M["External model API"]
```

The diagram shows placement and communication. Authority is narrower than a process or machine boundary: bank posting, customer spending, merchant acceptance and discovery each have their own decision scope. The kitchen has a separate service identity within the pizzeria's logical Root. The DRS has its own discovery authority and does not acquire authority over the business owners.

## What actually runs

| Component | Installed program or process | Data and connections |
| --- | --- | --- |
| User interface | System browser plus local Python HTTP backend in each participant installation | Browser connects over HTTP to a dynamically allocated `127.0.0.1` port |
| Customer authoring | A supervised Python session, separate from the participant peer | Three actual Orchestrator/Architect/Critic requests to the recorded Responses adapter; receives checked source projections |
| Participant services | Separate Python processes for customer, pizzeria, bank and kitchen, launched through the reviewed macOS sandbox path | Current world membership and service identities; direct mutually authenticated TLS 1.3 loopback messages in this recorded profile |
| Native fee computation | Separate Python worker using Wasmtime 48.0.0 | Bounded fee computation; saved child result is consumed by the bank parent calculation |
| Linux discovery | Containerised Python service, unprivileged UID/GID 65532 | Descriptor publication and current-descriptor lookup; persistent volume; no payment or ticket relay |
| Model provider | External service reached by the local adapter | Receives the three actual request bodies; no bank, kitchen, merchant or DRS model calls in this run |

The source shows the spawning relationships. The closure record names the sessions and peers that closed. No independent OS process census was recorded, so this table is not a claim that the machine ran an exact total of five or any other number of processes.

## Stores and keys

The bank ledger and kitchen ticket ledger use separate owned SQLite stores. The Linux directory also uses SQLite for its publication/request/response records and a reconstructed LocalDRS index. Normal task memory and history retain their JSON/LocalDRS representation. The directory does not contain the bank's accounting store.

TLS material belongs to the participant installation. Native signer capability and service signing material have their own lifecycle. Provider login state stays in the local private account area and is distinct from prompt text. The public experiment records contain public keys and signed outputs, not a transferable permission to execute as an owner.

These are separate logical owners on a single developer-controlled operating system. This experiment does not establish isolation against that machine's administrator.

## Scope of discovery and the future internet run

The inspected Linux DRS accepts descriptor `PUBLISH` from the enrolled pizzeria and `DISCOVER/CURRENT` from the enrolled customer. It signs discovery responses. It does not accept the bank's payment operations, issue kitchen tickets, or relay those effect messages.

The accepted roster contains loopback addresses, and the supplied shared-world profile enforces loopback endpoints. A separate VPS service may exist operationally, but no VPS checkout route is established by this record. A later internet checkpoint must name the actual endpoint/forwarding/relay path used by each participant and identify where its TLS connection terminates.

## Source map

Paths below are relative to the downloaded distribution's `Mac_client/candidate/`, unless indicated otherwise.

| Question | Source or record |
| --- | --- |
| Launcher and installed package | `../Open Green.command`, `OPEN_RADIK.command`, `../START_HERE.txt` |
| Browser/backend boundary | `app/pilot_browser.py` |
| Supervised session | `config/pilot_parent.py` |
| Participant start/open/close behaviour | `config/shared_world_control.py` |
| Peer process, source discovery and service endpoints | `config/shared_world_peer.py` |
| Model transport | `app/openai_plan_transport.py` |
| Local provider login boundary | `app/plan_auth.py` |
| Bank and kitchen SQLite | `app/game_bank_ledger.py`, `app/network08_kitchen_ledger.py` |
| Native fee worker | `app/settlement_native.py`, `review/stage08_full_minimal_stand_passage/v01/native_runtime/hedgehog/wasm_pure_worker_v01.py` |
| Linux discovery implementation | Distribution `linux-drs/service.py`, `Dockerfile`, `service-inventory.json` |
| Actual placement and closure | `evidence/records/roster.json`, `evidence/records/live_closure.json`, the distribution’s `linux-drs/service-inventory.json` and `Dockerfile` |

This deployment description applies to accepted build `e216f26…` and Linux inventory `d3dca69…`. It supersedes neither historical experimental records nor future NETWORK-20 placement.
