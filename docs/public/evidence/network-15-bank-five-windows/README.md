# A posted debit and a missing reply

One training order cost 13.50 GAME_EUR. The game bank committed the debit once and the exercise withheld its reply. The customer saw `BANK_DELIVERY_UNKNOWN`. When the banker asked Green what the bank could confirm, Green cited the posted debit and recommended the customer's read-only lookup for the same order. It left merchant receipt and fulfillment open.

| Point in the game | Bank | Customer | Kitchen |
| --- | --- | --- | --- |
| After the lost reply | One debit and an original signed statement | Payment unconfirmed | Zero tickets |
| After one reconciliation read | The same debit and statement | Original statement verified, payment confirmed | Zero tickets |

The signed statement had the same bytes at the bank and customer. Its SHA-256 was `35dafa06d5efd472477621dcc9e25fd7b969503d8b5b9362a35f65aaabd30240`. The re-enrolled bank connection had read authority. The customer verified the original statement issuer separately. The game recorded one payment POST, one debit and one reconciliation read.

**Five windows, one live model participant.** On one Mac the customer, pizzeria and kitchen had participant views. The bank and DRS displayed read-only views of their local records. Only the bank used a live Green task. Orchestrator, Architect and Critic completed three role calls in total, with zero retries. Green ran one native Work check and created zero child tasks. The live menu flow separately ran two native Work operations.

**Which data reached Green?** The reviewer examined all three serialized outgoing role requests on the host, including permitted prior role products and Work. Each used one approved business record with five fields: order alias, amount in minor units, currency, bank disposition and read-only lookup instructions. The reviewer found none of the retained synthetic holder, card number or expiry values in those bodies. The verification code and challenge were transient in the reviewed private-input path. The finding applies to these three requests.

**How the result was recovered.** The cockpit recorded the historical answer before the report comparator raised a `KeyError`. The original runner retained its partial status. A separate read-only review matched the saved and historical answers and confirmed zero additional calls from the closed ledger and recorded events. The original runner had not saved a direct before-and-after history snapshot. Recovery added zero payments and zero model calls.

The XML includes the payment states, separate Work counts, request-audit scope and source fingerprints. [Download the XML report.](network-bank-five-windows.xml)
