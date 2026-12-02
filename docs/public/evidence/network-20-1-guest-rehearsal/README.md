# Green 20.1 · guest kit for a shared training world

Three independent Green installations completed the guest checkout on **one Apple Silicon Mac**. The invited customer reached the directory, pizzeria, bank and kitchen through a local OpenSSH relay, with mutual TLS 1.3 to each service. A second person can now check their own copy before joining a trial. The next field test covers a second physical Mac, its first download and Gatekeeper prompt, and access from an independent network.

## What happened on 2 December 2026

| Observation | Result |
|---|---|
| Platform and launch | macOS 26.5.2 (25F84), Apple Silicon, Linux arm64 in Docker Desktop on the host Mac. Finder opened Green from a fresh extraction. The guest requires no Docker installation. |
| Menu and decision | The customer read signed menu revisions 2 and 3. Declining a 31.70 GAME_EUR basket produced zero debits and zero tickets. |
| Confirmed purchase | One mushroom pizza and three lemonades cost 22.10 GAME_EUR. The bank recorded one debit, credited the merchant 21.66, took a 0.44 fee and left 57.90 in the customer wallet. |
| Lost reply and reopen | After the bank reply was withheld, the customer read the original bank receipt, then requested a kitchen ticket. Reopening the three installations showed the same order, one debit and one ticket. |
| Revocation | The host removed this guest’s access and closed the existing channels. The guest’s next signed directory lookup failed. The counts stayed the same. |
| Timing and calls | The automated local rehearsal took 87.299 seconds including setup, checkout, revocation, reopening and closure. External model calls and changes to the live VPS were both zero. First-time guest onboarding time is still unknown. |

[Public XML summary](REPORT.xml) · [Guest archive SHA-256](SHA256SUMS) · [Source changes](../../../../source/network-20-1/) · [NETWORK-19 baseline](../network-19-typed-cart/README.md)

## Check the guest copy

Ask the world operator for **Radik_Guest_20_1.tar.gz** (38,061,543 bytes). The operator sends the host offer and the personal invitation separately. To compare the archive with this checkpoint, download [SHA256SUMS](SHA256SUMS) into the same directory and run the following on macOS.

```sh
shasum -a 256 -c SHA256SUMS
```

Expected SHA-256 is `9087f804c533287f475a5ddde526ff14f7f527556c707b0c6aa11a20b4f8356f`.

For a full offline file check, open a checkout of this Git commit and run the following. The checker uses Python 3.8+ and its standard library. It reads the archive and published source without installing or launching Green. To compare the full distribution delta as well, add `--base /path/to/MAC_CLIENT_AND_LINUX_DRS.tar.gz` with the [published NETWORK-19 kit](../network-19-typed-cart/PUBLICATION.json).

```sh
python3 -B docs/public/evidence/network-20-1-guest-rehearsal/verify_guest.py /path/to/Radik_Guest_20_1.tar.gz
```

## Join as Customer

1. On an Apple Silicon Mac extract the kit to a writable folder. In Finder open **Mac_client → Open Green.command** and choose **Shared Training World**.
2. Use **Open host offer**, compare its fingerprint with the host through a separate channel, choose **Customer**, then return **Download public invitation request** to the host.
3. When the host sends your invitation and signed tariff agreement, choose **Redeem world admission**, import the agreement, then use **Read current menu**. Review the exact training cart before confirming it.
4. If the bank reply is missing, use **Check original bank outcome**. Then use **Request kitchen ticket**. After quitting and reopening Green, use **Open recorded Customer world** to read that order again.

The field trial requires a provisioned guest relay and the host’s current offer. Gatekeeper behavior on an independently downloaded copy remains to be observed. The archive includes the same [guest instructions in Russian](../../../../source/network-20-1/delta/GUEST_RU.txt) and [operator setup, access revocation and rollback](../../../../source/network-20-1/delta/OWNER_RU.txt).
