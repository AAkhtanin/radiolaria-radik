# Radik Green R8-RC3 · Mac and Linux

**Training release candidate · English documentation edition en.1**

[Get the Mac client](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) · [First steps](MAC_EN.md) · [Run a Linux seller](LINUX_EN.md)

Can you find a shop with just one word, ask it for a signed price and reopen the answer after the shop leaves the directory? Two people can try this with two Macs. A shop owner who prefers to disconnect their Mac can run the seller on their own Linux server.

## Choose a download

| I want to… | Download | What I need |
| --- | --- | --- |
| Search, offer an item or join a game | **Mac client** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) | Apple silicon, macOS 11+, Safari |
| Host a seller on a server I control | **Linux service** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3-en.1/Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz) | Linux ARM64, Docker, systemd, separately downloaded image and [server prerequisites](LINUX_EN.md) |
| Control the Linux seller | **Mac Owner** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3-en.1/Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz) | Apple silicon, macOS 14+, dedicated owner connection |
| Download all three and read offline | **Full ZIP** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Full-en.1.zip) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3-en.1/Radik-Green-R8-RC3-Full-en.1.zip) | Extract the ZIP and open `START_EN.html`. Then extract the archive for your platform. |

[SHA-256 checksums](SHA256SUMS) · [Download manifest](DOWNLOADS.json) · [Application source and build notes](https://github.com/AAkhtanin/radiolaria-radik/tree/9b7c0bfd512c8de72a3419c51f68b988aa7d8e0e/source/green-r8-rc3) · [GitHub release](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-r8-rc3-en.1) · [GitLab release](https://gitlab.com/radiolaria/radik/-/releases/green-r8-rc3-en.1)

The en.1 downloads include English guides. The [original RC3 release](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-r8-rc3) remains available with bilingual guides and its own checksums. The automatic source archives omit bundled runtime dependencies. Use the named downloads above for installation.

The en.1 inventories cover 1,695 files. Compared with the original public inventories, six top-level guides changed and seven translated files were removed. The other 1,689 files match in SHA-256 and mode. [Inspect the inventories](../../../source/green-r8-rc3/inventory). The runtime observations below refer to RC3.

## Try it with a friend

1. **Each participant** extracts a fresh Mac client into a separate writable folder. Open **Green RC1 → Mac_client → Open Green.command**, leave Terminal open and review **Set up this Green installation** in Safari. The RC3 distribution keeps the RC1 client and RC2 server component names.
2. **Seller** · In **Find or publish a service → Publish or manage my service → Set up one item**, [create a fictional item](MAC_EN.md#3-list-an-item-on-your-mac). Complete the review, set a unit and price, and publish only if you intend public visibility. Wait for confirmation. Keep Green running and give your friend one distinctive search word. If you host on Linux, use the [owner window](LINUX_EN.md) to publish and leave the server running.
3. **Visitor** · In **Find or publish a service**, enter the word and click **Search directory**. Choose the seller and click **Read signed offer**. Finding a listing confirms discovery. A separate signed response confirms the quoted price. Reading uses no real money and leaves stock unchanged. You need no OpenAI login or server account.
4. **Both** · The seller withdraws and waits for confirmation. The visitor checks a new search, selects **Quit cockpit**, reopens the same installation and looks under **Saved answers on this device** for the earlier receipt. Keep your installation private. Share only an original download.

For help from a personal assistant, share the [Mac guide for your assistant](ASSISTANT_EN.txt) or [owner guide for your assistant](OWNER_ASSISTANT_EN.txt) with your question. Keep keys, local addresses and history private.

## What to expect

- **Visibility.** Listings are public for up to one hour and do not renew automatically. The initial installation policy lasts 14 days. The administrator starts the Green service manually after a reboot. A running service can have no active listing.
- **Scope.** Use fictional data and GAME EUR training funds. The price exercise creates no order, payment or reservation. The directory and the three-player game use separate external services. The research studies on print estimates and refunds used separate configurations.
- **Mac launch.** The software has no Apple notarization. The owner app uses an ad hoc signature. If macOS blocks a launch, stop and keep platform protections enabled.

## What the team observed

**Two Macs.** In a guided trial, a buyer used the programmatic Home interface on a second Mac. After two withdrawals, the original signed prices of 7.77 and 6.66 GAME EUR were still readable offline. [Read the field study and check the figures](../evidence/green-r8-rc3-two-macs/README.md).

**Linux seller.** In a separate field test a Mac found the Linux seller through the public directory after the owner closed the control window. The test used a manually prepared connection and established discovery. The 4.60 GAME EUR signed quote came from a local container exercise.

**Research.** In [Gutenberg](../evidence/gutenberg/README.md), a model-authored calculation affected a carrier’s price. Its research builds and training records were separate. [Follow 31 engineering checkpoints](CHECKPOINTS.md).

**Original release checks.** These included a local Mac launch and shutdown without Safari, a local Linux ARM64 container launch and a native owner-app rebuild. A fresh second server with the new installer, a VPS reboot test and a full three-player session remain outside these checks.
