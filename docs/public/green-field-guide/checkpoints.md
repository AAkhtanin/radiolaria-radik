# Engineering checkpoints

**Green 21.1 and earlier work.** The two rounds below ran on one Mac. [The later three-Mac purchase](../evidence/green-21-2-field-drs/README.md) used Green 21.2. [Compare the experiments](../MILESTONES.md#the-pizzeria).

## Online Pizzeria · three seats, two rooms

One Mac ran three separate Green installations as customer, bank and pizzeria. A Linux VPS hosted the directory and relay. The pizzeria ran its own kitchen. The rehearsal used signed room admissions and mutually authenticated TLS connections. Each amount below is in GAME EUR.

| Round and seat owners | Settled purchase | Fee | Merchant received | First bank reply |
| --- | ---: | ---: | ---: | --- |
| A · customer C, bank B, pizzeria A | 21.75 | 0.44 | 21.31 | Unknown to customer; original result recovered |
| A · same owners, new menu and tariff | 22.10 | 0.50 | 21.60 | Confirmed immediately |
| B · customer A, bank C, pizzeria B | 21.75 | 0.44 | 21.31 | Unknown to customer; original result recovered |

Round A closed with two debits and two kitchen tickets. The same order and ticket IDs survived restart. A fresh room gave the three installations their new seats, rejected the previous authority, and closed round B with one debit and one ticket. The independent review counted **30 distinct verified signatures**. A signed ticket acknowledges receipt by the simulated kitchen. There were **zero external role-model attempts** in this release rehearsal.

In a separate interruption check the customer explicitly left an unresolved order. The bank had one debit and the kitchen had no ticket. For play, check the original bank outcome while still in the room.

[Download the English field XML](downloads/FIELD_REPORT.xml) · [Read the field test sheet](downloads/FIELD_SHEET_EN.md) · [Field guide on GitHub](https://github.com/AAkhtanin/radiolaria-radik/blob/2224d1b76d1ba13c151ab587f0cdc99f0ce93171/docs/public/online-pizzeria-field/README.md) · [Source and release commit](https://github.com/AAkhtanin/radiolaria-radik/commit/2224d1b76d1ba13c151ab587f0cdc99f0ce93171) · [Pinned installer commit](https://github.com/AAkhtanin/radiolaria-radik/commit/e6c0452e4f59b62cc601518a030846eef9879972)

## Station → Workshop · who could authorize code authorship?

A station asked when a technician and a test stand would be free together for 35 minutes. The workshop returned a signed response requiring its own owner's decision. At that point it had spent zero author calls and installed zero modules.

1. **The workshop owner grants authority.** One live orchestrator call and one author call supplied source for the missing operation.
2. **Two local Hosts examine and admit the code.** Each Host checked the same 86-byte WebAssembly module on 8,000 inputs. Each parent calculation consumed the return from its own child operation.
3. **The station accepts the signed proposal.** The workshop offered minutes **[95, 130)** from the beginning of the shift. The station accepted the proposal in the same case. There were zero bookings and zero equipment commands.

![The station asks for a document. A separate workshop-owner decision precedes authorship, and the signed offer returns to the station.](media/station-workshop.svg)

[Read the illustrated PDF](downloads/PRESENTATION.pdf) · [Download editable slides](downloads/PRESENTATION.pptx) · [Read the presentation text](downloads/PRESENTATION.md) · [Claim-to-evidence map](downloads/EVIDENCE_MAP.md)

### Inspect the saved case offline

[Download the evidence archive with HTML reader and verifier](downloads/RADIK_STATION_WORKSHOP_PUBLIC_20261202.tar.gz) · [English experiment XML](downloads/STATION_WORKSHOP.xml) · [Two admissions diagram](media/two-local-admissions.svg)

1. Extract the evidence archive. In **Station Workshop**, open **index.html**. Follow the original request, the workshop’s owner grant and the resulting offer.
2. To rerun the public verifier, open Terminal in that folder and run `node verify.mjs`. The published replay used Node.js 26 and requires no network or model login.
3. The verifier checks the signed chains, rejects a genuine response attached to the wrong request, executes the supplied Wasm and checks the two recorded parent/child links. The private scheduling documents stay with the workshop. The publication includes an enrollment roster. Its independently communicated fingerprint is what allows a reviewer to establish trust in its keys.

Evidence archive: 68,375 bytes · SHA-256 `51166c8c54f888c3f24120c9520eb2eeb27989324141a56ae28d67fcde398c30`.

[Checkpoint source commit](https://github.com/AAkhtanin/radiolaria-radik/commit/9b9ecd32d175da7c30d6ce7e42184f4b41828a10) · [Presentation commit](https://github.com/AAkhtanin/radiolaria-radik/commit/884f2841528f53c9cd751b4de03a0f9f8a7d20c5) · [Published verifier and evidence map](https://github.com/AAkhtanin/radiolaria-radik/blob/9b9ecd32d175da7c30d6ce7e42184f4b41828a10/docs/public/evidence/station-workshop-live-u3/README.md)

## Architecture and earlier live work

The architecture note traces a request across independent owners. Its diagrams show which party can approve an operation and which records connect the decisions. An earlier banking checkpoint shows a bank-authored tariff used in a training settlement. Each experiment has its own account of live calls, signed evidence and replay conditions.

[Architecture PDF](downloads/ARCHITECTURE.pdf) · [Architecture commit](https://github.com/AAkhtanin/radiolaria-radik/commit/3b785edbe0150e39b31f47da25ca6a6507880d16) · [Bank-authored tariff and settlement](https://github.com/AAkhtanin/radiolaria-radik/blob/64da091d791f82318c9885bad68688dc2041d857/docs/public/evidence/bank-authored-tariff-settlement/README.md)
