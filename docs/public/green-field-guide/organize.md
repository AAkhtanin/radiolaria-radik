# Organize a three-player room

**Archived field guide · Green 21.1-field.2.** These steps use the 21.1 kit. For room codes, see [Green 21.2 player guides](../online-pizzeria-21-2/README.md#choose-your-player-guide) or the [Green 21.3 guide](../online-pizzeria-21-3/README.md). For Personal Green, [choose a release](../RELEASES.md).

One of the three participants can operate the VPS and also choose any game role. The organizer arranges connectivity and sends personal invitations. The bank owner activates the tariff, the seller accepts it and the buyer confirms each exact basket in their respective Green windows.

## Before the appointment

1. Share the [same Mac download](download.md) and the [walkthrough](play-online.md) with both guests. Ask them to check **Chip** and **macOS** in **About This Mac**. They can launch Green and explore the local domains before the room exists.
2. The room needs the operator's provisioned Linux arm64 VPS, Docker and the pinned DRS and relay base images. Verify the server’s SSH host fingerprint by a trusted channel. Keep the operator key and the private configuration on the operator's Mac. The public distribution includes the operator tools. The [engineering setup instructions](downloads/VPS_OPERATOR_EN.md) specify the required services, configuration fields and commands.
3. Make sure each guest's network can reach the authorized SSH endpoint. If the provider firewall allows only the organizer's address, add an inbound SSH allowance for each distinct guest public IPv4 (/32) under your existing access policy, keeping the organizer's rule. Two players at the same public IP can use one address rule and still need separate player cards. Players make outbound connections; no home-router port forwarding is required.
4. Keep the [field sheet](downloads/FIELD_SHEET_EN.md) ready. Record observed first launch, chip, OS and results. Keep actual addresses, operator keys, local browser access links and personal invitations out of any shared test report.

## Issue three individual invitations

1. Assign the people letters A, B and C for both rounds. Each clicks their intended seat at Green home and chooses **Save my player card**. All three browsers can download a file called `Green-player.radik-player`. Save the cards in separate A, B and C folders so one download does not overwrite or substitute for another. Pair each card with that person's current public IPv4.
2. Start the packaged room tool with a **new, previously unused** round directory outside the installed kit. Pass the three cards and addresses in A, B, C order and your private operator configuration. The exact copyable invocation and orderly shutdown command are in the [VPS operator guide](downloads/VPS_OPERATOR_EN.md). A meeting organizer who already has a privately prepared room launcher can use it to select the same inputs. That local launcher refers to that operator’s own setup.
3. The room produces a personal `.radik-room` file for each player. Return **Player A.radik-room** to A, **Player B.radik-room** to B, and **Player C.radik-room** to C using your agreed private channel. Keep the room process open for the session. The 40-minute join window and two-hour round lifetime start at issuance. Create invitations when participants are ready to join.
4. Each participant uses **Open room invitation**, chooses their own file and presses **Join as …**. Watch the public seat list update. The seat belongs to the installation that completes the claim. If the wrong seat is occupied, coordinate a fresh round before beginning any purchases. Credentials and existing order histories stay in the installation that owns them.

## Facilitate round A

A plays Pizzeria & Kitchen, B plays Bank and C plays Customer. When all three are connected, ask A to admit the players. B activates the tariff, A accepts it, and C reads the signed menu. Have C decline the first draft for 31.00 GAME EUR (two mushroom pizzas and one lemonade). Then C prepares a fresh draft for 21.75 (one mushroom pizza and three lemonades), confirms it, checks the original bank outcome if the reply is missing, and requests the kitchen ticket.

After the first ticket, A can publish the new price of 14.60 for mushroom. B can change the fee from 2% to 3%, and A must accept the new terms. C reads the new menu for the next order. The same basket now totals 22.10 GAME EUR. [Exact screen instructions for all three people](play-online.md)

Record the order and ticket identifiers and the last confirmed outcomes on the field sheet. If a response is missing, keep the room open and read the original bank outcome. A loss of connectivity alone cannot tell anyone whether the bank recorded the payment.

## Rotate seats in a new round

Finish outstanding purchases and reconcile uncertain outcomes first. **Green home** lets a player inspect another screen while keeping their seat. **Leave world** ends the shared round for all three seats. A recorded confirmation dialog can appear if a bank outcome is unresolved. Inspect the original outcome while the room is reachable. If an owner explicitly leaves it unresolved, record that state.

Close round A using the operator tools and preserve its private round folder. Create a fresh round directory and send three new personal invitations. Reuse each player’s own copy of Green and their public card. In round B, A takes **Customer**, B takes **Pizzeria & Kitchen** and C takes **Bank**. Reconfirm membership, the tariff and the merchant’s acceptance in this room. The earlier purchase history belongs to round A. After round B, close its processes and remove any temporary guest access rules that were opened solely for this meeting.

## What to report

Mark a step passed only after observing the screen or receipt. For an interrupted step, record the exact message and the last locally confirmed order. The published rehearsal supplies a comparison point, while the two guests’ first launch, three physical Macs and optional owner-authorized live price change each get their own field entry. [Release evidence](checkpoints.md)
