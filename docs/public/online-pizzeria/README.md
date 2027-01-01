# Radik Green · Online Pizzeria 21.0 preview

**Online Pizzeria archive · 21.0.** [Compare the orders](../MILESTONES.md#the-pizzeria) · [Find your version](../RELEASES.md#the-pizzeria-and-checkout) · [Personal Green](../../green-m3-preview2/README.md)

[Download Green for Apple Silicon](https://github.com/AAkhtanin/radiolaria-radik/releases/download/online-pizzeria-21.0-preview.1/Radik_Online_Pizzeria_21.0-preview.1_Mac_arm64.tar.gz) · [Source and file inventory](../../../source/online-pizzeria/README.md) · [Acceptance report](REPORT.xml)

The same download lets each player join a shared training world as the **customer**, **bank** or **pizzeria**. The pizzeria operates the kitchen. Arrange a session with the world operator, who provides the connection file and a personal invitation. The directory and relay must be running for new exchanges.

**Archive** `Radik_Online_Pizzeria_21.0-preview.1_Mac_arm64.tar.gz` · **38,081,979 bytes** · **SHA-256** `61d7c7f6c360168bc23338ecc8625b8a7c6b1af7b158ffc6e1076e276a3d528c`

## First launch on a Mac

1. Download the archive into a writable folder and unpack it. Each player starts with a fresh copy. Reuse that folder when opening recorded orders.
2. Open **Radik Online Pizzeria → Mac_client → Open Green.command** in Finder. Keep the Terminal window open until you choose **Quit cockpit**. Green opens in a local browser window.
3. If macOS asks to open a downloaded file, first compare the archive checksum with the published value. On a managed Mac, respect the organization’s application controls and ask its administrator if launch is blocked. Gatekeeper’s first-download behavior on a second physical Mac still needs a field check.
4. Choose **Online Pizzeria**. The pizzeria selects **Create a world as the pizzeria and kitchen** and opens its public setup file. A bank or customer selects **Join a host as a customer or bank**, opens the host offer, compares its fingerprint with the host, chooses its role and sends its public invitation request.
5. After enrollment, redeem the personal admission. The bank activates a training tariff, the pizzeria accepts the merchant fee, and the other roles import the signed agreement. As customer, choose **Read current menu**, enter a basket, check the amount and confirm the exact order. The included `ONLINE_GAME_EN.md` explains receipt recovery and a second round. A fresh world has an 80.00 GAME EUR balance. The shared training policy allows up to eight confirmed orders within that budget.

A model account is optional for the ordinary training purchase. **Ask my Green** opens a role question in the ordinary task workflow. The role owner reviews the public attachment and model allowance. Starting a live task can require their own Codex sign-in and may use their account quota. A model response is a proposal. The corresponding owner confirms any publication, tariff or purchase separately.

## What changed between the two purchases

The customer selected one mushroom pizza and three lemonades in each round. At a pizza price of 14.25 the basket was 21.75. The bank charged the merchant 0.44 at 2%. After the seller published 14.60 and accepted the new 3% bank tariff, the same basket was 22.10. The tariff capped the second fee at 0.50. The first order kept its original terms.

## Scope

The operator hosts the pizzeria with its kitchen and a separate bank installation on the host Mac. The field guest path is prepared for the customer on a second Mac. This build targets Apple Silicon macOS. All amounts use fictional GAME EUR. A kitchen ticket records acceptance of an order. Remote first-time installation, Gatekeeper after download and a full purchase across two independent physical networks are pending. The operator guide in the archive covers each world’s relay and admissions. This preview requires a world operator for enrollment.

## Source and licenses

Radik ships the GNU AGPL v3 license at `Mac_client/LICENSE`. The archive includes the application, directory and host-tool sources. The [source inventory and predecessor](../../../source/online-pizzeria/README.md) identify changed files. The bundled CPython and pinned third-party libraries retain their own notices in `Mac_client/THIRD_PARTY_NOTICES.txt`, `Mac_client/candidate/support/cpython/licenses/` and the wheel metadata.
