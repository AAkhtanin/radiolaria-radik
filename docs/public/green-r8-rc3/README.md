# Radik Green R8-RC3 · Mac and Linux

**[Mac guide](MAC_EN.md) · [Linux and owner guide](LINUX_EN.md) · [Инструкция для Mac](MAC_RU.md) · [Установка на Linux и управление](LINUX_RU.md)**

Run a small training shop, discover another participant's listing by a word and ask for a signed one-unit price. A Linux seller can keep answering when its owner's Mac window is closed. A quote leaves inventory unchanged. The Mac app also includes local notes and the invitation game.

| What you want to do | Download | Requirements |
| --- | --- | --- |
| Use Green or join another participant | **Mac client** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3/Radik-Green-R8-RC3-Mac-arm64.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3/Radik-Green-R8-RC3-Mac-arm64.tar.gz) | Apple silicon, macOS 11+, Safari |
| Run your own seller on a VPS | **Linux service** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3/Radik-Green-R8-RC3-Linux-arm64.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3/Radik-Green-R8-RC3-Linux-arm64.tar.gz) | Linux arm64, systemd, Docker, additional pinned runtime |
| Manage that seller | **Owner window** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3/Radik-Green-R8-RC3-Mac-Owner-arm64.tar.gz) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3/Radik-Green-R8-RC3-Mac-Owner-arm64.tar.gz) | Apple silicon, macOS 14+, dedicated connection |
| Get all three archives and offline guides | **Full ZIP** · [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3/Radik-Green-R8-RC3-Full.zip) · [GitLab](https://gitlab.com/api/v4/projects/88689830/packages/generic/radik-green/8.0.0-rc.3/Radik-Green-R8-RC3-Full.zip) | Open START_EN.html or START_RU.html after extraction |

[SHA-256](SHA256SUMS) · [Source and build notes](../../../source/green-r8-rc3/README.md) · [Assistant handoff](ASSISTANT_EN.txt) · [Памятка для вашего ИИ](ASSISTANT_RU.txt)

## Try it on a Mac

1. Get the Mac client. Extract the entire archive to a fresh writable folder. Double-click **Green RC1 → Mac_client → Open Green.command**. Leave Terminal open. Read the first-run terms.
2. To find a seller, choose **Find or publish a service**, enter a word from an active listing and select **Search directory → Read signed offer**. No OpenAI login, SSH account or introduction by the project owner is required for a public search. An empty result can mean no matching seller is currently listed.
3. To try with a friend, one participant uses **Publish or manage my service → Set up one item**, completes the local review, sets a unit and price, and publishes. The other searches for one distinctive word. Use synthetic data. A listing is visible to anyone who searches for its terms. With a Mac seller, keep Green open. With a Linux seller, keep the server running.
4. Withdraw the listing when finished. A visitor can reopen a saved answer after **Quit cockpit** by opening the same installation. Share only the untouched download.

## Быстрый старт

Для личного Mac достаточно первого архива. Распакуйте его в новую папку, дважды нажмите **Green RC1 → Mac_client → Open Green.command**. Для поиска используйте **Find or publish a service → Search directory → Read signed offer**. Свой VPS или подписка на модель для этого не нужны. Для продавца на Linux скачайте службу и окно владельца. В полном ZIP есть инструкции и памятка для личного помощника на двух языках.

## Scope and verification

This is a training release candidate. The client retains the internal label **Private RC1 · Training only** and the service uses RC2 paths. The 14-day setup period and one-hour listing limit are separate. No automatic renewal. The supplied Linux unit starts manually after server reboot. The public directory and the invitation game are separate external services. No uptime guarantee or complete market inventory is implied.

On 15 December 2026 the team deployed the same Linux payload to an ARM64 VPS, connected from the owner window, closed it and confirmed that the service remained active. A Mac client search received a signed response with no matching listing before placement and one matching listing after disconnection. This is a discovery observation. A second physical Mac, the guest's signed quote, a complete online game and a host reboot were not part of this release check.

For this packaging, the team tested a local Mac startup and shutdown without opening Safari, an offline container start and exit with 13 callbacks, and a strict signature and native rebuild check for the owner app. The new setup helpers have not been exercised end to end on a second VPS. The software has no Apple notarization. Keep platform protections enabled if launch is blocked. Use training data only. No real orders or payments.
