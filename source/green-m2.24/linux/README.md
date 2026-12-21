# Green M2.24 • Debian arm64 seller

Private teaching edition. A fresh volume, local catalogue and owner window serve signed, informational quotes for a synthetic item. Commands use an offline local Docker Engine on Linux arm64 at /var/run/docker.sock, or Docker Desktop on Apple silicon with its existing local user socket. No host ports, bridge networking, remote Docker, SSH, VPS, account, model, payment, real stock or inbound Internet service are required or enabled. The owner window connects to a container on the same Apple silicon computer. A Linux host alone does not supply that separate Mac GUI. Remote combinations are unverified.

Use an account already entitled to access the local Docker Engine. Docker access is privileged. This package makes no system or group changes. The external prerequisite is a locally provisioned arm64 Python 3.14.7 Debian image with the exact repository digest below. Do not fetch from the network or substitute an image. Containers need working Linux Landlock ABI 5 or later, seccomp, a named volume with stable device/inode, a local POSIX filesystem and loopback TLS. The operator script needs Python 3.11+ and a readable extracted directory with original executable/read permissions, no symlinks, no comma in the path, and no extra files. Verify the archive SHA-256 against the separate delivery receipt before opening anything. Open a terminal at this folder.

```
docker image inspect python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56
python3 -ISB green.py check
python3 -ISB green.py init
python3 -ISB green.py start VOLUME
python3 -ISB green.py status CID
```

Replace VOLUME with the new volume name and CID with the full 64-character container identifier. Keep the volume name. Run init just once. A root-only one-time volume initializer assigns this empty volume to UID/GID 10001, mode 0700. The service itself is unprivileged. Start first checks the entire inventory, then boots asynchronously. Wait until status shows ready. Keep container identifiers local. Never pass a remote daemon or profile to these commands.

## Use and verify

1. In the separate Green owner window choose the local container, compare the server fingerprint with status and approve setup only for your intended teaching volume. The installation policy minimum of three counts no provider call here. Existing policies remain unchanged. There is no model route in the service.
2. Enter synthetic material only. For example, use Hill Mill, Oats, Rolled oats, 5 units and search words oats rolled. Preview, inspect the exam and admit only a valid item. Publish a single unit with terms 1 kg bag and 245 game cents. This button grants a local catalogue exchange for at most 60 minutes, capped by policy validity. The packaged directory starts empty. Publication explicitly checks the attached local directory's signed challenge and a changed card must be refused. No general search permission is restored. No signed response implies a sale.
3. Compare the signing fingerprint with the listed event in status. You may disconnect the owner and use a fresh synthetic visitor in the running service.

```
python3 -ISB green.py visit CID SELLER oats
```

Replace SELLER with the full seller signer digest. This operation is an explicit, single read of that seller from this local catalogue. It verifies the live signed catalogue response, item signature, request binding, offer and terms. Inspect the status, price, unit, availability, visitor and receipt digest. It does not verify any commercial eligibility. Every visit creates a distinct visitor and, on success, another signed quote. Never repeat an uncertain read to infer the result. Reconnect, inspect activity and the latest quote digest, then withdraw. A fresh lookup should show REFUSED_NO_CURRENT_LISTING. No visitor can use a listing after a proven withdrawal. Check status again after any disconnect.
4. For a normal restart withdraw first, stop and audit, then start with the very same VOLUME. Reconnect using the new CID. Original quote digests and counts remain visible. No old active placement or lookup reopens. There is no automatic recovery of stale grants. Setup expiry and TLS certificate validity can stop future placements.

```
python3 -ISB green.py stop CID
python3 -ISB green.py audit VOLUME
python3 -ISB green.py start VOLUME
```

Audit is a private, read-only operator summary of a stopped volume. Keep it local. If publication was interrupted or marked unknown, inspect owner status before any next action. Keep the original volume and ask the private maintainer to examine unresolved withdrawal or index errors. Never clear the ledger or manufacture a setup decision.

## Supported previous edition

The transition is for the authentic en.1 Debian installation on the same local volume layout, with a closed service, reviewed code, an unexpired owner policy and local preview/admission history only. It refuses previous commercial activity, active grants, listing history and mismatched or partial records. It cannot import arbitrary directories or legacy VPS configurations. Preserve the entire previous release separately. Do not copy a live store or initialize a second identity. Use the offline support procedure for any installation outside the verified layout.

```
python3 -ISB green.py audit VOLUME
python3 -ISB green.py upgrade VOLUME
python3 -ISB green.py audit VOLUME
python3 -ISB green.py start VOLUME
```

The interactive command requires an exact, new build decision. The new BUILD is b3e90910956d918bd0b03dabef11ca8b495c6f47d9b8d41fed6da7080bb30f32. Compare it to the private receipt before consenting. The old code directory remains on the volume. The installer uses the existing build-change transaction, checks the initial identity, policy and account and preserves original receipts and preview bytes in the same database. Old admissions are historical. Run the item exam and admit again before publication. No permission is imported.

If stopped after the active build decision and before the SQLite transition, a start must refuse. Run audit, check the identity and unchanged old database, then repeat upgrade with the same verified release and explicit approval. The historical build decision must not duplicate. Other incomplete source or index errors require local review before any action. No automatic retries.

## Rollback and privacy

Before a change, stopping leaves the old service operable on the original state. After a committed change the previous executable is incompatible. Never point an externally networked launcher at this volume. With the approved isolated previous launcher and the same installed current code, its installed_code check must refuse before database access. Verify audit has not changed and start the current edition on this volume. Do not move the retained code over the selected build, rewind the database or reset balances. An older runtime that can actively edit the new state is outside the supported contract.

Container logs and local volume contents are private. Do not share them, export data directories, or use real items. Remove only your own stopped trial containers and disposable volume after any open matters are resolved. Keep code, decision, identity and history together for ongoing use. The installer never removes a volume by itself.

## Components and notices

See inputs/candidate/LICENSE, inputs/candidate/THIRD_PARTY_NOTICES.txt, inputs/candidate/support/runtime_profile.json, inputs/linux-wheels.txt and each wheel's bundled license. The local directory component is inputs/linux-drs. Its data is local to this volume. Python, Docker, Docker Desktop, macOS and the Linux container image are external prerequisites under their own licenses. These components are not included as an engine or system installation.
