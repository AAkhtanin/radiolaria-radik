# Green 21.2 · Online Pizzeria

**Online Pizzeria archive · 21.2.** [Compare the orders](../MILESTONES.md#the-pizzeria) · [Find your version](../RELEASES.md#the-pizzeria-and-checkout) · [Personal Green](../../green-m3-preview2/README.md)

**[Download Green for Apple Silicon](https://github.com/AAkhtanin/radiolaria-radik/releases/download/online-pizzeria-21.2/Radik_Online_Pizzeria_21.2_Mac_arm64.tar.gz)** · [First launch and game instructions](ONLINE_GAME_EN.md) · [Acceptance XML](REPORT.xml) · [Field sheet](FIELD_SHEET_EN.md) · [SHA-256](SHA256SUMS)

Extract the whole archive and open **Mac_client → Open Green.command** in Finder. Keep its Terminal window open. In Green choose **Customer**, **Bank** or **Pizzeria & Kitchen**. One person chooses **Create room → Copy invitation code**. The others paste the same code and choose **Join with code**. When the counter reaches **3/3** and the room opens, each installation claims its own seat. The player gateway and directory run on the VPS. Each player gives their own business approvals. For the ordinary training game, no model sign-in is required.

## Choose your player guide

One person can create the room from any seat. Each of the other players joins using the same private invitation code.

| Seat | English | Русский |
| --- | --- | --- |
| Pizzeria and kitchen | [Play as the pizzeria](pizzeria.md) | [Пиццерия и кухня](ru/01-pizzeria.md) |
| Bank | [Play as the bank](bank.md) | [Банк](ru/02-bank.md) |
| Customer | [Play as the customer](customer.md) | [Покупатель](ru/03-customer.md) |

## What was exercised

The rehearsal Mac connected to the publicly addressed VPS. Three separate Apple Silicon installations on one physical Mac joined one room. The bank recorded one training debit for 21.75 GAME EUR. Merchant net was 21.31, fee 0.44, and buyer balance 58.25. The kitchen issued one ticket. The players reopened the same order after restart. Independent review compared the original signed bank and kitchen receipts. The ordinary game spent zero model attempts.

On 3 December 2026, three participants used three physical Macs to complete a separate field purchase for 21.75 GAME EUR. The customer, bank and kitchen records identify the same order. The [three-Mac field checkpoint](../evidence/green-21-2-field-drs/README.md) includes the signed discovery, payment and kitchen records. The field export does not document each guest’s first macOS launch prompt.

Archive: 38,090,999 bytes. SHA-256: `3926c29836c64979ffee5e30cbb2f043d8563f8433f15c75956189101f9d3054`. [Source changes and reproducible file map](../../../source/online-pizzeria-21-2/README.md) · [Station–Workshop engineering checkpoint](../green-field-guide/checkpoints.md)
