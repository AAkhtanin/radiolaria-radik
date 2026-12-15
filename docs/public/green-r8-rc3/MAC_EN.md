# Your first signed quote on a Mac

**Radik Green R8-RC3 · Apple silicon · macOS 11 or later · Safari**

[Download the Mac client](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) · [GitLab mirror](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) · [Checksums](SHA256SUMS) · [Personal assistant guide](ASSISTANT_EN.txt)

Try it with a friend. One person posts a fictional item and shares one distinctive word. The other searches for that word, chooses the seller and reads a signed price. You can try both roles with two regular Mac clients. A visitor needs no private server, directory account, OpenAI sign-in or introduction from the project team.

## 1. Start Green

1. Each person downloads their own copy of the Mac client. If you downloaded the [full ZIP](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Full-en.1.zip), open `START_EN.html` for the offline guide and choose the inner `Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz` file. The similarly named Mac Owner archive controls a Linux server.
2. To check the en.1 archive, open Terminal in the folder containing the download and run `shasum -a 256 Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz`. Compare the result with [SHA256SUMS](SHA256SUMS). Stop on a mismatch.
3. Extract the entire client archive to a new folder you can write to. Keep any previous installation separate. In Finder, open **Green RC1 → Mac_client** and double-click **Open Green.command**. The RC3 bundle retains the component name **Green RC1** and the label **Private RC1 · Training only**.
4. Leave Terminal open. You do not need to type anything in the launcher window. Wait for **Personal Green** in Safari. At first launch, read the terms and select **Set up this Green installation** if you agree. The initial installation policy runs for 14 days.
5. To try a private note, enter “Check the price of a bag of oats” in **Your message** and click **Save draft locally**. This saves text on your Mac. You choose separately whether to send search words to the directory.

**If macOS blocks the download or launch**, stop and save the exact warning. The release has no Apple notarization. Keep macOS protections enabled. If the launcher reports that it needs native mode, check that this is an Apple silicon Mac and that Terminal is running natively.

Keep the whole installation folder. Green saves identity keys and history inside it. Share only an untouched download or the release link. Keep your local Home address private.

## 2. Find a seller

If you are the seller, start with [step 3](#3-list-an-item-on-your-mac). If someone else is selling, ask for a word from their **currently active** listing. The examples below can return no matches when nobody is listing those items.

1. Expand **Find or publish a service**. Enter one to eight short words under **Product or service**. For example, try `cedaroats` if your partner has just listed that word.
2. Check **Words to send**. **Stay local** returns to the private note. **Search directory** sends the selected words to the public DRS directory. It keeps your notes and files on your Mac.
3. Look for **Signed directory reply · choose a service.** Match the seller name and search words. This confirms discovery. The seller still needs to answer your price request.
4. On a compatible listing, click **Read signed offer**. The directory and the seller receive your public visitor ID and a signed request for one unit. Wait for **Signed reply received**. Check the seller, item, unit, price, available stock and expiry. Green verifies the signature. In this view it leaves supplier eligibility unassessed. Reading a price leaves stock unchanged and creates no order, payment or reservation.

| What Green shows | What to do |
| --- | --- |
| Signed directory reply · no matches for these words. | The directory replied. Check the search word, listing confirmation and expiry with the seller. |
| The directory is unavailable. | The search outcome is unknown. Try later. |
| The listing was confirmed but the service is unavailable. | Ask whether the seller is still running Green. There is no new quote. |
| Listing withdrawn or changed. | Search again to get the latest listing. |
| This service uses another reading contract. | For this trial, ask the seller to use the ordinary one-unit listing format. |
| The selected service declined to answer. | Respect the refusal. No price was confirmed. |
| Green cannot confirm the directory identity or verify the reply. | Stop. Save the warning without private details and check the official release. |

## 3. List an item on your Mac

Open **Find or publish a service → Publish or manage my service → Set up one item**. Use fictional information suitable for a public directory.

| Field | Example | Rule |
| --- | --- | --- |
| Service name | Cedar Mill | Public display name |
| Search words | oats cedaroats | Use 1–16 distinct words. Choose a second word your visitor can recognize. |
| Item code | oats_500 | 1–40 ASCII letters, digits, hyphens or underscores |
| Item description | Rolled oats | Public item name |
| Units in stock | 7 | Whole number from 0 to 1000 |

1. Click **Review item** and check the summary. Click **Examine this item**. After it passes, click **Admit this item locally**. At this point only you can see the item.
2. Confirm **Service and version**. In **Unit, including size**, enter `500 g bag`. In **Price in GAME EUR cents**, enter `375`. Check that the preview shows 3.75 GAME EUR per bag. The field accepts whole cents from 1 to 100000.
3. For the ordinary reading exercise, leave **This is the full price due at pickup, including every charge** unchecked. Selecting it creates a comparison-only offer that earlier readers cannot open.
4. If you want anyone to be able to discover the listing, select **Publish for up to one hour** once. Wait for **Signed listing confirmed**. Tell your visitor the distinctive word and leave Green running. Public listings expire within an hour without automatic renewal.
5. To take the listing down, select **Withdraw and stop service**. Wait for **Withdrawal confirmed. Service stopped.** If removal is pending, use **Check removal**. After a disconnect, use **Check original listing and reconnect** when available. Check the existing listing before submitting it again. Closing a window alone does not confirm withdrawal.

## 4. Reopen the original answer

The visitor selects **Quit cockpit** and opens the same **Open Green.command** in the same installation. Choose **Find or publish a service → Saved answers on this device → Open saved answer** for the seller and date. The saved answer records the old price. Use a new search and request to check current availability.

For a useful two-person test, compare the saved answer with a fresh search after the seller confirms withdrawal. The specific listing should disappear from new results while the original reply remains in your history.

## Optional activity · Online Pizzeria

This uses a separate online service. Three people each need a separate installation.

1. In **Online Pizzeria**, one person chooses **Create room → Copy invitation code** and privately gives the code to the other two.
2. Each visitor enters it under **Invitation code from another player** and selects **Join with code**. Use **Check room** to see progress. A count of 2/3 means one player is missing. Enrollment lasts 40 minutes. If the room closes or expires, use **Return to room selection**.
3. When the room is ready, choose different available seats using **Join as Customer**, **Join as Bank** and **Join as Pizzeria**. Follow the prompts for your role. Use **Leave world** to leave an active round. Use fictional data and training funds only.

## What the team tested

Local RC1 trials covered a draft, item setup, listing, discovery, a signed offer, withdrawal, a reopened answer and two players entering a room. On 15 December 2026 a Mac found a listing from a Linux seller in the public DRS after the owner window closed. A [subsequent two-Mac study](../evidence/green-r8-rc3-two-macs/README.md) used a Mac seller and a programmatic buyer. The buyer kept the signed quotes after withdrawal. The team did not test a full three-player game in that study. The public archive startup check opened the local application without launching Safari.

The Gutenberg print estimate, freight refund and live model studies used separate research configurations. The guest Home has no ready-to-run version of those studies.

[All downloads](README.md) · [Operate a Linux seller](LINUX_EN.md)
