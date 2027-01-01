# Play Online Pizzeria with three Macs

**Archived field guide · Green 21.1-field.2.** These steps use the 21.1 kit. For room codes, see [Green 21.2 player guides](../online-pizzeria-21-2/README.md#choose-your-player-guide) or the [Green 21.3 guide](../online-pizzeria-21-3/README.md). For Personal Green, [choose a release](../RELEASES.md).

Use this walkthrough for Green **21.1-field.2**. Three people share a training world. The customer chooses what to buy. The bank sets the seller’s fee and keeps the payment record. The pizzeria publishes the menu, accepts the fee and runs its own kitchen. All amounts are fictional **GAME EUR**. A normal purchase uses zero external model calls and needs no model account.

## Before opening Green

1. Each player downloads the same Apple Silicon archive. In **Apple menu → About This Mac**, look for **Chip** and note the chip and macOS version for the field sheet. The acceptance machine was an Apple M3 Pro with macOS 26.5.2. The launcher checks for native arm64 execution and macOS 11 or later. Acceptance on other macOS versions is still a field observation. [Download, checksum and release details](download.md)
2. Extract the complete archive into a folder you can write to. In Finder, open **Mac_client → Open Green.command**. Keep the Terminal window that appears open. Green prepares its bundled runtime on first launch, then opens **Radik · Cockpit** in the default browser. Chrome was used in the rehearsal. If the browser tab does not open, use the local reopen link printed in your own Terminal. Keep that link private.
3. If macOS asks about opening the downloaded launcher, check the release source and checksum before approving it. If the verified launcher was blocked, open **System Settings → Privacy & Security** and use **Open Anyway** if macOS offers it and your device policy permits it. A managed Mac may require its administrator. If Terminal says it is running through Rosetta, reopen Terminal in native mode and launch again.
4. Keep your extracted folder. The installation creates its own player identity and saves its own orders there. Use that same copy for both rounds, including after a restart.

The first screen is **Green workspace**. Under **Online Pizzeria** there are three role buttons. The other entries are **Open Oil Station**, **Open Warehouse** and **New task with files**. You can explore those local screens before the organizer opens a room. [Walk through the local domains](local-domains.md)

## Make a card, receive an invitation, claim a seat

Choose one person as the organizer. They prepare the room and may also play any role. Use the following assignments if you want to recreate the checked game.

| Player | Round A | Round B |
| --- | --- | --- |
| A | Pizzeria & Kitchen | Customer |
| B | Bank | Pizzeria & Kitchen |
| C | Customer | Bank |

1. Click your Round A role on Green home. The **Online Pizzeria** screen says to save your card, open your personal invitation and shows the selected role. This first click opens the right screen. You claim the seat after receiving an invitation.
2. Click **Save my player card**. Find the downloaded file **Green-player.radik-player** in the browser’s download list. Give the organizer that public file and your current **public IPv4** privately. Friends on the same Wi-Fi may have the same public IPv4. Each still sends their own card.
3. Wait for the organizer to give you your personal file, for example **Player B.radik-room**. The organizer keeps their room process running. If the VPS firewall grants SSH access by source IP, the organizer must allow each distinct current participant IP to reach it. Guests only need outbound access from their Macs. [Operator guide](https://github.com/AAkhtanin/radiolaria-radik/blob/2224d1b76d1ba13c151ab587f0cdc99f0ce93171/docs/public/online-pizzeria-field/VPS_OPERATOR_EN.md)
4. In Green click **Open room invitation**, choose your own file, then click **Join as Pizzeria**, **Join as Bank** or **Join as Customer**. For a straightforward start, let the pizzeria claim first, followed by the bank and customer. The room line shows the seats as **open** or assigned to **Player A**, **Player B** or **Player C**, along with your seat and connection status. An occupied seat is disabled. Coordinate before choosing another open seat.
5. Check **Join by** and **round ends** on your screen. There are 40 minutes to claim a seat and up to two hours for the round, measured from issuance. Individual signed menus, requests and approvals have their own validity periods.

![Green customer role screen showing Save my player card and Open room invitation before a seat is claimed](media/02-customer-card.png)

*First save your public card. After the organizer replies, open the personal room invitation here and claim your seat.*

## Admit the three players and agree the fee

Do these steps in the indicated windows. Some actions appear only after the other owner has finished their step.

| Who | What to click | What to look for |
| --- | --- | --- |
| Pizzeria | **Admit these players** when all three seats are occupied and the connection is ready. | Green starts the kitchen under the pizzeria owner, passes the required signed admissions and publishes the initial menu. Wait for **Menu published.** |
| Bank | Review the displayed merchant-funded rate and bounds. Click **Bank owner — Activate training tariff**. | The bank indicates it has activated the tariff and is awaiting merchant acceptance. The starting example uses 2%. |
| Pizzeria | Click **Accept merchant fee**. | Green passes the signed agreement to the participants. This action belongs to the seller. |
| Customer | Click **Read current menu**. | Look for **Signed menu verified at the seller.** The menu line shows its revision, available items and prices. The example begins at revision 2, with mushroom at 14.25 and lemonade at 2.50. |

Reading the menu can finish while the two owners are agreeing the tariff. If a basket appears and **Confirm exact training cart** is missing, check with the pizzeria and bank that both have approved the current terms. A refresh of the displayed menu does not authorize a purchase.

## Round A · decline a basket, then buy one

**Customer** works in **What would you like to order?** Use quantities and item names from the current menu. Green shows the interpreted lines before you confirm them.

1. Enter **“Could I get two mushroom pizzas and one lemonade?”** Click **Prepare training proposal**. At the starting prices you should see a total of **31.00 GAME EUR**. Read the line quantities and total. Choose **Decline proposal**. The screen shows **Proposal declined. No purchase.** The bank should still have zero debits and the kitchen zero tickets.
2. Enter **“Please put 1 mushroom pizza and three lemonades in my cart.”** Click **Prepare training proposal**. Check for menu revision **2**, one mushroom at **14.25**, three lemonades at **2.50** each and total **21.75**. The ordinary training path labels this a controlled proposal and shows zero provider calls. If the listed items differ from the order you intended, decline and rephrase.
3. Click **Confirm exact training cart** once. If the screen says **Bank response unavailable. Check the original outcome.**, click **Check original bank outcome**. A debit may already exist. This button reads the original signed payment result. If the bank replied immediately, continue directly from **Original bank payment confirmed. A kitchen ticket can be requested.**
4. Click **Request kitchen ticket**. Wait for **Kitchen accepted this order.** The customer can record the order and ticket IDs. A ticket establishes receipt by the simulated kitchen. Cooking, delivery and real payment are outside this exercise.
5. Compare the three windows. The bank ledger should show **one debit**, balance **58.25** from the initial **80.00**. The pizzeria’s settlement should show gross **21.75**, seller **21.31**, fee **0.44**. Its kitchen line identifies the accepted order and ticket. Use the order ID to connect all three views.

## Change the price and bank tariff while the world stays open

1. On the **customer’s Mac**, after receiving the first ticket, click **Start another order in this world**. The first order stays in the order list. This prepares a new intent in the same world.
2. On the **pizzeria’s Mac**, in **New mushroom price (GAME EUR)** enter **14.60** and click **Preview price**. Check the proposed prices and availability, then click **Confirm and publish menu**. For a different exercise, **Edit the menu** also offers **Add menu item**, item name, category, price, **Available** and **Remove item**. Use **Preview updated menu** for that editor, then confirm publication. An item marked unavailable is retained as sold out.
3. On the **customer’s Mac**, click **Read current menu** again. Verify revision **3**, mushroom **14.60** and lemonade **2.50** on the customer’s own screen.
4. On the **bank’s Mac**, in **Proposed merchant fee (%)** enter **3.00**. Click **Preview bank tariff**. Inspect the percentage and limits, then click **Bank owner — Activate training tariff**. On the **pizzeria’s Mac**, click **Accept merchant fee** for the new terms. Wait for the agreement to propagate.
5. On the **customer’s Mac**, request the same one mushroom pizza and three lemonades. Click **Prepare training proposal**. Check revision **3** and total **22.10**, then **Confirm exact training cart**. Use **Check original bank outcome** if the result is uncertain. Once payment is confirmed, click **Request kitchen ticket**. Compare the new order and ticket IDs with those of the first order.

| Check in round A | Gross | Bank fee | Seller receives | Customer balance after |
| --- | ---: | ---: | ---: | ---: |
| First purchase, 2% | 21.75 | 0.44 | 21.31 | 58.25 |
| Second purchase, 3% | 22.10 | 0.50 | 21.60 | 36.15 |

The merchant funds the fee. Its upper limit in this tariff is **0.50 GAME EUR**, which explains the second fee. At this point the round has two paid orders, two distinct tickets, total gross **43.85**, total fees **0.94** and total seller receipts **42.91**. The earlier order retains its original signed terms.

## Close the round, open its history and rotate roles

**Green home** returns to the home screen while keeping a current seat. **Leave world** closes the shared round for all three once a seated player leaves successfully. Agree to finish, verify the last outcome and note the IDs before anyone leaves.

1. Each participant selects **Leave world**. If Green asks **“Keep the original payment outcome unresolved and leave?”**, cancel to stay and use **Check original bank outcome** first. Confirming that dialog deliberately records an unresolved departure. It does not issue a refund. In a separate test the bank already had one debit and the kitchen had no ticket.
2. To check history after restart, **Quit cockpit**, reopen **Open Green.command** from the same extracted copy, and choose the original role on Green home. In the room screen click **Open recorded Customer world …**, **Open recorded Bank world …** or **Open recorded Pizzeria world …** for the world you just played. The saved view identifies the role and orders. Compare the signed order and ticket IDs or settlement totals you noted. Click **Choose another role** to leave history.
3. For Round B the organizer starts a fresh room, reuses the three existing cards, confirms the players’ current public IPv4s and distributes **new** personal room invitations. A selects **Customer**, B **Pizzeria & Kitchen**, C **Bank**. Open the invitation and claim the new seat. Repeat admission, owner approval of the initial tariff and a purchase. Round B has its own balance, menu and receipts. The rehearsal completed a new **21.75 GAME EUR** purchase with the rotated roles.

## Optional · ask Green to propose a price

Reserve this exercise for a pizzeria owner who wants to use their own model access. It is separate from the three-player purchase described above. The field rehearsal made zero external role calls. A fresh live price proposal on the three physical Macs remains an optional field check.

1. At the pizzeria, after the menu is ready, find the **Ask my Green** section. In **What would you like your role to consider?**, enter a public question in English, for example **“What price in GAME EUR would you recommend for mushroom in the current menu? Give the item name and exact price.”** Click **Prepare an ordinary Green task**, then **Open the task in Green**. If another attachment draft is open, complete it or remove its attachments before preparing this task.
2. The ordinary editor shows the question and one public role attachment. Review its contents. On a fresh workspace read the displayed local policy and allowance, select **Approve the displayed owner policy** and click **Create workspace** if you accept it. Select **Start live session** and complete your own Codex sign-in if requested. Click **Review task and files**, inspect the exact input, then **Send** only if you want to use your model allowance.
3. Wait for the task to finish. Read the actual answer, select **End live session** and return to your pizzeria’s room via **Green home**. In **Ask my Green** select **Verify the completed Green answer**. When a supported price appears, select it from **Value from the verified answer**, enter the menu item named in the answer in lowercase (for example `mushroom`), select its category and click **Review this value as a role owner**. A usable price in the answer includes an amount and the unit **GAME EUR**.
4. Review the actual menu preview. Only **Confirm and publish menu** publishes the new revision. Have the customer read the current menu and record what they really saw. If the proposal lacks a selectable price or the menu context has changed, leave it unpublished and record that outcome. An ordinary purchase can continue using the currently agreed menu.

## When a screen looks different

- **My browser or Terminal closed.** If the original launcher is still running, reopen its printed local link on that same Mac. After an intentional quit, relaunch from the same extracted folder to read saved history. Check the last recorded order before authorizing another purchase.
- **My seat is taken.** Read the names in the room line. The same personal invitation can select an available seat before claiming one. To change an already claimed seat, finish the current round and open a fresh room with new invitations.
- **I see “Disconnected.”** Keep the room and operator Terminal open. Select **Reconnect to room**, wait for **Connected** and read the original state. If it still fails, check your current public IPv4 and room deadlines with the organizer. A change of network can require fresh authorization.
- **I can read a menu but a control is missing.** Check your seat, whether an operation is pending and whether the current tariff has been accepted. **Request kitchen ticket** appears after confirmed payment. **Start another order in this world** appears after the ticket. Changing a price requires publication by the pizzeria, followed by a fresh read by the customer.
- **The room or a document expired.** Follow the timestamps on screen. Read a fresh signed menu when the room still permits it. If a new room is needed, first reconcile any unknown payment in the original round if it remains accessible. Record the last confirmed state otherwise.
- **I want to explore while others set up.** Use **Green home** for the Oil Station simulator, Warehouse example or an editable ordinary task. Return through your role button when the group is ready. [Local domain controls](local-domains.md)

The sealed download was exercised on **one physical Mac**, using three independent Green installations, a remote Linux VPS and three business owners. The review checked **30 distinct signatures** across the two purchase rounds. The 21.1 rehearsal left play on three physical Macs, first launch on visitors’ machines and live price advice open. [The later three-Mac purchase](../evidence/green-21-2-field-drs/README.md) used Green 21.2. [Compare the experiments](../MILESTONES.md#the-pizzeria). [English acceptance XML](https://raw.githubusercontent.com/AAkhtanin/radiolaria-radik/2224d1b76d1ba13c151ab587f0cdc99f0ce93171/docs/public/online-pizzeria-field/REPORT.xml) · [Field sheet](https://github.com/AAkhtanin/radiolaria-radik/blob/2224d1b76d1ba13c151ab587f0cdc99f0ce93171/docs/public/online-pizzeria-field/FIELD_SHEET_EN.md)
