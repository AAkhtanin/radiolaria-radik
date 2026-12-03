# Play as the bank · Green 21.2

You set a merchant-funded fee and read the resulting training ledger. The seller decides whether to accept the fee, and the customer authorizes the exact basket. The ordinary game works without a model account.

## Open Green and take your seat

1. [Download Green 21.2 for Apple Silicon](https://gitlab.com/radiolaria/radik/-/raw/74f90e6fed7a63a055a4d0cb18b84014e3f68964/docs/public/downloads/Radik_Online_Pizzeria_21.2_Mac_arm64.tar.gz?inline=false). In Finder, double-click the archive to extract it in a writable folder. Inside the extracted folder, open **Mac_client → Open Green.command**. A Terminal window starts Green and the workspace opens in your browser. Keep Terminal open during play. If macOS blocks the launcher, verify your download against the [release checksum](SHA256SUMS). For a verified copy you trust, use **System Settings → Privacy & Security → Open Anyway** if offered, then confirm in macOS. A managed Mac may need its administrator. [First-launch guide](ONLINE_GAME_EN.md#before-you-meet)
2. Choose **Bank** on Green home under **Online Pizzeria**. Three players use the same release. An easy arrangement is for the pizzeria to create the room and the bank and customer to join. Any role can create it. That person clicks **Create room → Copy invitation code** and sends the code privately to the other two. If someone else creates it, paste their code into **Invitation code from another player** and click **Join with code**.
3. Leave the room screen open while the count rises to **3/3**. Use **Check room** if you reopen Green during enrollment. Once Green connects, click **Join as Bank**. Your screen should show your seat and **Connected**. Each role can be claimed once. If the 40-minute enrollment window expires, click **Return to room selection** and agree on a new code. Once connected, read **Join by** and **round ends** on your screen.

## Activate the tariff

1. Wait for the pizzeria to click **Admit these players**. Read the **Merchant-funded tariff** on your bank screen, including its rate, minimum and maximum fee.
2. Click **Bank owner — Activate training tariff**. Tell the pizzeria to click **Accept merchant fee**. Once the seller accepts and the customer has read the menu, the customer can confirm an exact basket.
3. For one mushroom pizza and three lemonades at the opening prices, follow the **Bank ledger**. It should show **one debit** and a buyer balance of **58.25 GAME EUR** from an opening **80.00**. The matching seller settlement is **21.75** gross, **21.31** to the pizzeria and a **0.44** bank fee.
4. If the customer says their payment reply is missing, ask them to click **Check original bank outcome**. Keep the same order open and compare its ID and debit count when the reply reappears. The customer can then request the kitchen ticket.

## Try a new tariff

After the first order, agree on a second purchase. Enter **3.00** in **Proposed merchant fee (%)**, click **Preview bank tariff**, inspect the rate and limits, then click **Bank owner — Activate training tariff**. The pizzeria accepts the revised fee. If it also publishes a mushroom price of **14.60** and the customer rereads the menu, the same basket costs **22.10**. Its fee is **0.50** at the displayed cap. The first order keeps its original settlement.

## Finish or switch roles

Agree with the other players before choosing **Leave world**, which closes the shared round. **Green home** lets you visit other screens while keeping the seat. To read a finished game, open the same extracted copy, return to **Online Pizzeria** and click the **Open recorded … world …** button for that round. For a role swap, one player creates a fresh room, everyone joins with its new code and each claims a different seat.

The published 21.2 rehearsal used three installations on one Mac through the public server. It covered one purchase and its history. The second purchase and role swap above are optional field exercises.

[All roles and field instructions](README.md) · [Published 21.2 rehearsal](REPORT.xml)
