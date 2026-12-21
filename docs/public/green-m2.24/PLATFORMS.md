# Green M2.24 platform guide

For the offline Home exercise, download **Mac** alone. To run a local teaching seller with its separate control window, use **Debian** and **Owner** together on one Apple silicon Mac. The visitor runs inside the Debian container. The Mac Home client has a separate workspace and catalogue.

## Verify the downloads

Use the named ZIP assets on GitHub or GitLab. The automatically generated source archives have different contents. Compare each download with its SHA-256 before opening it. Use `shasum -a 256 FILENAME` on macOS or `sha256sum FILENAME` on Linux.

```text
e7f54b083bbcec22cb72c4b08023ab74d73b02c5302e8464e4c4b76571b4e197  Green-M2.24-Mac-arm64.zip
d6df6d534ae3a4500375d0a056b9b414fb41cda47246490bbe8fdd1748c2485f  Green-M2.24-Debian-arm64.zip
3d9d2d13553786a56872d69e9169b9b0862aec6b9b86db4f7111f46735d17e04  Green-M2.24-Owner-Mac-arm64.zip
```

Extract each archive into a separate empty folder you own. Preserve file permissions. Keep the included files together and save logs elsewhere. Each section uses the corresponding extracted folder. The original teaching-edition labels remain inside these ZIPs.

## Mac Home

Use native Apple silicon, current macOS with `sandbox-exec`, Terminal, system OpenSSL and a browser. Python is bundled. Stop if macOS blocks a launch. Keep system protections enabled.

1. Open **Manage.command**, enter `verify` and check that the build starts with `3259323469f8`.
2. Open **Mac_client/Open Green.command** and keep Terminal open. Follow **One offline task** in the Mac README. The barley example should return 1 for a request of one unit from two and 0 for empty stock. It needs no publication, sign-in or payment.
3. Find **Package and exam details** under **Local services & receipts**. Use **Quit cockpit**, reopen the same workspace and compare the item and controls. Quit again before using **Record.command** to check the saved record offline.

## Debian arm64 service

Use host Python 3.11+ and authorized access to a local Docker Engine on Linux arm64 or Docker Desktop on Apple silicon. Docker access is privileged. The exact Debian image must already be present locally. The service requires Landlock ABI 5 or later, seccomp and a persistent named volume. Use a folder path without commas or symlinks.

Run each line separately. Stop if the image or package check fails. Run `init` only once for a new volume. Replace `VOLUME` with its output and `CID` with the full 64-character container ID printed by `start`. Keep both private.

```sh
docker image inspect python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56
python3 -ISB green.py check
python3 -ISB green.py init
python3 -ISB green.py start VOLUME
python3 -ISB green.py status CID
```

Wait for the `ready` event. A new service starts unconfigured. Keep the volume name for subsequent starts. A Linux host alone does not provide the Mac control window.

## Mac Owner

Use macOS 14+ on Apple silicon with Python 3.9+ and Docker Desktop on the **same Mac** as the running container. From the Owner folder, run both checks.

```sh
python3 -ISB check.py
codesign --verify --strict 'Green Owner.app'
```

The app carries an ad hoc signature and has no Apple notarization. Open **Green Owner.app**, enter the full local container ID and compare **Service identity and last signed quote** with the service ID in Debian status. Only the operator should approve first setup on a genuinely empty volume. Stop if an existing installation asks for first setup.

For a single read-only status window, set the shell variable `CID` to the verified local container ID and run the following from the Owner folder.

```sh
'Green Owner.app/Contents/MacOS/GreenOwner' --status "$CID"
```

## Check a teaching quote

If the operator has explicitly listed the fictional oats example from the Owner README, replace `SELLER` with the full seller signing fingerprint from the `listed` event. In the Debian folder run one authorized read.

```sh
python3 -ISB green.py visit CID SELLER oats
```

Each successful read creates a fresh signed quote and leaves stock unchanged. If the result is uncertain, inspect the original service activity before trying again.

**Correction to the Owner README, “A public teaching quote”, step 3.** Refresh activity and compare the full last quote digest in the identity panel with the visitor's top-level `offer` for that same latest read. Compare the Linux audit's `offers` values only with other audits of the same stored records.

| Output | What the Debian source hashes with SHA-256 |
| --- | --- |
| Owner `latest` and visitor `offer` | The signed offer inside the record. See `inputs/serve.py` line 169, `p.digest(latest['offer'])`, and `inputs/visit.py` line 77, `p.digest(result['offer'])`. |
| Audit `offers` | The complete stored body of each row. See `inputs/audit.py` lines 36–38 and 48, `records('domain_offers','body')`. |

The two kinds of digest normally differ. Comparing them directly cannot establish integrity or signature validity.

## Stop, restart and update

Withdraw active listings and confirm withdrawal before a planned stop. Closing Owner disconnects the controller while the service continues. Run these commands from the Debian folder. Skip `audit` on a volume where setup has never completed. Keep audit output private.

```sh
python3 -ISB green.py stop CID
python3 -ISB green.py audit VOLUME
python3 -ISB green.py start VOLUME
python3 -ISB green.py status NEW_CID
```

Use the new container ID and verify the same service identity. The tested en.1 upgrade used authentic old service code on a compatible M2.24 named volume with only local preview and admission history. The standard en.1 host-directory mount is outside the current CLI's accepted volume format. **Do not run `init` as an upgrade or copy a live store.** Use the Debian README's upgrade procedure only for the supported stopped volume. The old service refused the updated installation before database access. Recovery used the current code with the existing data.

## What was tested

The downloaded Debian ZIP passed a fresh local check on Apple silicon with Debian 12.15 arm64 and Python 3.14.7 in Docker. Two starts on the same unconfigured volume retained the service identity. Both stopped cleanly. With external networking disabled and no published ports, a signed search of the empty catalogue returned `REFUSED_NO_CURRENT_LISTING`. This check did not activate Owner setup.

Earlier local tests used the shipped Owner binary for seven read-only status sessions. Setup, listing and withdrawal used automated test builds. Two signed quotes were issued while the control channel was closed. After withdrawal, fresh searches returned no listing. Direct reuse of a cached listing was not tested. The legacy window read the latest quote using a test-only local connection.

These tests cover local operation. Remote Owner access, a VPS pairing, loss of the entire Mac, direct Mac Home access to the isolated seller and independent human installation remain unverified by these tests.
