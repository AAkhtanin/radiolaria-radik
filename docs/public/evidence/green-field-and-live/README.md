# One purchase across independent owners

How a menu, a bank payment and a kitchen ticket stayed linked across independent owners in two December experiments.

[Download the offline presentation (ZIP)](downloads/Green_Field_and_Live_EN.zip) · [Open the data used in the presentation](observations.json)

## Two experiments, two orders

| | Green 21.2 · field purchase | Green 21.3 · live rehearsal |
|---|---|---|
| Who took part | Three people, three physical Macs, three networks | Three independent installations on one physical Mac |
| Basket | One mushroom pizza, three lemonades | One mushroom pizza, two lemonades |
| Bank and kitchen | 21.75 paid · 21.31 to seller · 0.44 fee | 19.25 paid · 18.86 to seller · 0.39 fee |
| What was retained | 11 signatures. The customer’s exported order, bank statement and kitchen ticket matched the other records byte for byte. | 9 live role calls. One debit, one ticket. The same order and saved role answers reopened after restart. |

On 3 December 2026, three people joined one room on three physical Macs. The pizzeria published two menu revisions. The customer received a signed FOUND reply for revision 2 from the external directory (DRS). Its pointer and content hash identify the menu used by the order. The bank recorded payment. The kitchen signed its own ticket for that order. [Read the field checkpoint](https://gitlab.com/radiolaria/radik/-/blob/e5de896206c72b68a985009ad43a6b15c438df20/docs/public/evidence/green-21-2-field-drs/README.md).

## What the models answered in Green 21.3

Each owner authorized one question. The Orchestrator, Architect and Critic each completed a call on that question. The excerpts below come from the three saved, verified answers.

### Pizzeria · set a price

> I recommend keeping the mushroom pizza at 14.25 GAME EUR.

The owner reviewed the recommendation and signed menu revision 3. The customer then read the new revision.

### Bank · explain the fee

> If the bank rounds the fee to the nearest minor unit with halves rounded up, the fee is 0.44 GAME EUR and net settlement is 21.31 GAME EUR.

The bank was asked about a hypothetical 21.75 sale. For the actual 19.25 purchase, the ledger shows a 0.39 fee and 18.86 for the seller.

### Customer · stay within budget

> You can add 2 whole lemonades and have 0.75 GAME EUR left.

One mushroom pizza cost 14.25 and each lemonade 2.50. The proposal totalled 19.25 against a budget of 20.00. The customer confirmed that basket.

## Recovery and trace

The first bank reply was lost. Green read the original payment result and the kitchen issued one ticket. After a full restart the bank still showed one debit and the customer’s account held 60.75 GAME EUR. The purchase trace downloaded from history matched the first export byte for byte.

The saved trace contains 18 OpenTelemetry spans, including the client’s timed directory exchange and the bank and kitchen handlers. A separate server-side DRS span was not observed. Green 21.2 retained a kitchen event for its field order. The 18 spans belong to the later 21.3 rehearsal.

## How we repeat the work

The field run establishes the route used by those participants and networks. Three independent installations let engineers repeat application changes on one Mac while keeping the owners, their approvals and their records separate. A change to transport, guest installation or account sign-in is a reason to repeat the corresponding field check.

[Verify the signed 21.2 records](https://gitlab.com/radiolaria/radik/-/raw/e5de896206c72b68a985009ad43a6b15c438df20/docs/public/evidence/green-21-2-field-drs/downloads/RADIK_21_2_FIELD_DRS_TRACE_20261203_V2.zip?inline=false) · [Read the 21.3 acceptance XML](https://gitlab.com/radiolaria/radik/-/raw/3f3b8ba9d322313d555171f071d7787d49132c90/docs/public/online-pizzeria-21-3/REPORT.xml) · [Get Green 21.3](https://gitlab.com/radiolaria/radik/-/blob/3f3b8ba9d322313d555171f071d7787d49132c90/docs/public/online-pizzeria-21-3/README.md)
