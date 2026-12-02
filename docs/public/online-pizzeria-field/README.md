[Download the Apple Silicon field kit](https://gitlab.com/radiolaria/radik/-/releases/online-pizzeria-21.1-field.2/downloads/Radik_Online_Pizzeria_21.1-field.2_Mac_arm64.tar.gz) · [English acceptance XML](REPORT.xml) · [Operator card](OWNER_RU.txt) · [Guest card](GUEST_RU.txt) · [Field sheet](FIELD_SHEET_EN.md)

# Online Pizzeria · three-player field test

## Before you meet

Use a Mac with Apple Silicon. Open Apple menu → About This Mac and record the chip and macOS version on the field sheet. The rehearsal machine is an Apple M3 Pro running macOS 26.5.2. Record each visitor’s first launch on the field sheet. Each player needs a writable folder and a network route to the organizer’s SSH endpoint. The customer, bank, pizzeria and kitchen use training GAME EUR. Playing the deterministic game requires no model sign-in. Each owner signs in separately to use **Ask my Green**.

Download the same archive on all three Macs, compare its SHA-256 with the GitLab release, then extract it. In Finder open **Mac_client → Open Green.command** and leave that Terminal window open. If Gatekeeper blocks a verified copy, use **System Settings → Privacy & Security → Open Anyway**, then follow macOS’s confirmation. Managed devices may need their administrator. Keep the same extracted folder for the second game and for history.

## Enter the room

1. On Green home, A selects **Pizzeria & Kitchen**, B **Bank**, C **Customer**. Each chooses **Save my player card** and gives their public card and current public IPv4 address to the organizer privately.
2. The organizer starts the room and returns one personal invitation file per player. Use **Open room invitation** on your own Mac and choose **Join as Pizzeria**, **Join as Bank** or **Join as Customer**. Read the seat list. Two people can share a public IP and still need separate cards.
3. The pizzeria selects **Admit these players** when all three seats are present. The bank selects **Bank owner — Activate training tariff**. The pizzeria selects **Accept merchant fee**. The customer selects **Read current menu**. The signed menu, operational peer services and bank journal belong to their respective owners.

## Play two rounds

The customer enters “Please put one mushroom pizza and three lemonades in my cart.” Choose **Prepare training proposal**, check the basket and total, then **Confirm exact training cart**. **Decline proposal** keeps the wallet balance intact. A withheld reply appears as an uncertain delivery. Select **Check original bank outcome** for the same order. After bank confirmation select **Request kitchen ticket**. Record the order and ticket on the sheet.

For the second order choose **Start another order in this world**. The pizzeria enters 14.60 for the mushroom price and selects **Preview price → Confirm and publish menu**. The bank enters 3.00 for its revised rate and selects **Preview bank tariff → Bank owner — Activate training tariff**. The pizzeria selects **Accept merchant fee**, and the customer selects **Read current menu** before preparing the same basket. Expected purchase totals are 21.75 then 22.10, with merchant fees of 0.44 then 0.50. Earlier receipts retain their original terms.

**Green home** keeps the seat. For a temporary disconnection choose **Reconnect to room**, inspect the same order and reconcile any uncertain payment. Leaving closes the shared round. If the payment cannot be reconciled, the customer can explicitly leave its original order unresolved. Reopen the same installation’s **Online Pizzeria** history for the recorded world and role. After **Leave world**, the organizer creates a fresh room and gives each player a fresh invitation. For round B, A chooses **Customer**, B **Pizzeria & Kitchen**, C **Bank**. Each uses the original installation. The two rounds have separate balances and receipts.

## Try the local entries

- **New task with files** opens Green’s question and attachment editor. Review the inputs before sending with your own session.
- **Open Oil Station** opens **Liquid Transfer Station**. On a fresh installation review the displayed local policy, check **Approve the displayed owner policy**, then select **Create workspace**. This initializes the local simulator. Expand its instrument register, apply a simulated pump condition, inspect P1 alongside P2, then use **Attach latest window to cockpit draft**. The local notification desk offers **Prepare note → Authorize one local send → Check receiver → Acknowledge receipt**. Its inbox is on this browser. The separate automatic shift requires owner consent.
- **Open Warehouse → Explore recorded example** shows the recorded original and revised counts, 27 and 19. **Start inventory task** opens the ordinary editable draft with bench, stores and packing documents. The original counts seven loose filters plus five boxes of four. After a genuine original result, **Revise to three boxes** uses the ordinary revision flow. Sending either draft uses the owner’s applicable live allowance.

## Optional owner-assisted price proposal

From the pizzeria, open **Ask my Green** and enter a public price question. Choose **Prepare an ordinary Green task → Open the task in Green**. Check the pizzeria’s own session and allowance, review the public inputs and select **Send**. End that session and choose **Verify the completed Green answer**. Inspect the answer, select a supported value and choose **Review this value as a role owner**. The pizzeria separately approves publication. The customer selects **Read current menu** to verify the revision. Record actual attempts or the specific reason the exercise was blocked. A proposal alone changes no price.

## Installing another domain

The separate Station → Workshop and laboratory experiments use Peer documents. Their installer checks a versioned package manifest and archive hash, admits the exact executable and installs private initial records and the provider's form/contract metadata. The local owners enroll certificate, signing keys, installation identity, Root and reviewed capabilities. DRS publishes a signed contact pointer. The consumer validates the signed document and request binding. Workshop code authorship requires a separate workshop-owner decision and exam. For implementation follow the retained Station → Workshop engineer instructions and the independently authored laboratory package. This release exposes the named home entries above.


## What was exercised on the sealed download

On an Apple M3 Pro running macOS 26.5.2, three fresh installations played through the remote Linux VPS. Pizzeria and Kitchen published the revised price and issued tickets. Bank activated both tariffs. Customer declined, purchased, and recovered the original signed bank outcome after a lost response. Round A settled 21.75 and 22.10 GAME EUR, with merchant fees of 0.44 and 0.50. Restart preserved both order IDs. A new round completed with rotated seats and rejected the earlier authority.

With the remote directory unavailable, New task with files opened the ordinary editor, Oil Station opened the simulator and completed a local training notification, and Warehouse opened its 27/19 recording and an editable three-document draft. These operations spent zero model attempts. The three-device field session, each visitor’s Gatekeeper experience, and live owner-approved price advice are pending. Use the field sheet to record them.

## Domain engineering reference

The separate Station–Workshop and Station–Lab engineering kits use the same four component entry points: `src/install.py` for pinned packages, `src/service.py` for the addressed service, `src/protocol.py` for the exchanged document contract, and `src/native_entry.py` for native execution. The operator enrolls the new domain’s Root, signing keys and declared capability. The package supplies the reviewed handler, form metadata and initial private inputs. The three-player kit exposes the domains listed above. [Public Station–Workshop receipts and engineering evidence](../evidence/station-workshop-live-u3/README.md)

In an additional room the customer chose **Leave world** during an uncertain bank reply. Green asked whether to leave the original payment unresolved. The recorded order kept that disposition. The bank had one debit and the kitchen had zero tickets. For ordinary play, choose **Check original bank outcome** before leaving.
