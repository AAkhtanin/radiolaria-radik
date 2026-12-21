# Green Owner M2.24 for Apple silicon

Use this separate Mac window to manage **your own isolated training service**. Linux stores the merchant identity, history and offers. The window displays that history over one local connection. It can publish one teaching item, read activity and withdraw an offer. A signed quote leaves stock unchanged. It creates no booking, payment or permission to transact.

## Check before use

You need macOS 14 or later on arm64, the matching Green M2.24 Linux package running in local Docker Desktop, the standard Docker Desktop application location and its user-owned local socket. Docker access conveys administrator-level control of containers. Only an authorized operator should run the window. Do not give Docker access, container control, credentials or machine access to a visitor.

Verify the download SHA-256 against the independent delivery receipt before unpacking to a fresh private folder. In Terminal, from the physical extracted folder, run these local checks with Python 3.9 or later and macOS tools.

```sh
python3 -ISB check.py
/usr/bin/codesign --verify --strict 'Green Owner.app'
```

The checker expects the supplied names and modes. Keep extra files outside the folder. Hashes detect changes relative to the manifest. The outer receipt establishes which manifest you received. The bundle has a local ad hoc signature. There is no Developer ID assurance or Apple notarization. Respect macOS security decisions. If blocked, stop and report the exact message to your administrator. Do not disable protection.

## Launch and check identity

1. Start the verified local Linux service using its guide. Obtain the full 64-character lowercase container ID and the service ID from its status. Check the service owner and that no other operator is connected.
2. Open **Green Owner.app** in this folder. Enter only the full ID of the verified local training service. The window checks the running container, role label, pinned image, network isolation, read-only root filesystem and service user before connecting. It also checks the Linux application build. It never tries a remote server.
3. Expand **Service identity and last signed quote**. Compare the full service ID and, when present, installation ID with your prior record. A container ID may change on restart. The installed identity must survive. Stop on any unexpected change.
4. On a genuinely empty installation, decide personally whether to use **Approve local setup on Linux**. The setup ceiling is three attempts and the displayed expiry applies. This offline quote service makes no provider calls. Setup neither enables model use nor publishes an item. Never run setup as an update.

## A public teaching quote

Choose **Set up one item**. A training example uses service **Hill Mill**, words **oats rolled**, item code **Oats**, description **Rolled oats** and stock **5**. Use only fictional data. The visitor can read public fields.

1. Choose **Review item**, check the description, then **Examine this item**. Decide whether to **Admit this item locally**. Each step is separate.
2. Check the admitted item, enter **1 kg bag** and **245** cents. Verify **2.45 GAME EUR** and local pickup. Choose **Publish locally for up to one hour** only if intended. The service can expire earlier. Record the seller fingerprint from the identity panel.
3. Authorize a separate local read using the visitor procedure in the Linux package. Compare the merchant, listing, quantity and price with your selection. The service retains the signed answer. Its digest is shown by **Refresh activity** and the identity panel. Check this digest against the visitor's offer and the Linux audit output. A digest alone does not verify a signature.
4. Closing the window ends that controller connection. The service and current offer can continue independently. Reopen with the current container ID and compare the identities, signed count and last digest. **Withdraw this listing** ends visibility once the service confirms. After withdrawal, a fresh read on that listing should find no current offer. Previous signed records remain historical. To end the service itself follow the Linux stop instructions.

If a reply is lost or status is unknown, do not submit again. Check service activity and the existing installation first. An unresolved listing requires review before further publication. Never recreate the volume to clear a refusal. There is no remote SSH or VPS operation in this build.

## Update, rollback and recovery

Keep the previous verified package separately. Close the window and resolve or withdraw any active listing. Follow the Linux guide for compatibility checks, approved upgrade, service restart and recovery. Keep the actual volume, original receipts and outstanding state. Stop if an expected installation instead shows first setup. The window has no independent merchant database or reusable grant to migrate.

Install the new owner folder beside the previous one. Open the updated service, verify identity and inspect activity before any change. A previous admission may be historical only. When explicitly approved, review the same item, examine and admit it again on the current build. Check that the item identity and terms agree. A new publication requires a new decision.

For a frontend rollback close the new window and retain its package. The previous en.1 release used a separate SSH configuration. Do not use its remote launcher against this local service. The older read-only interface was evaluated only with an isolated local transport. If there is no independently supported matching transport, keep the window closed, use the authorized Linux offline audit and reopen this verified owner release. Never restore an old data snapshot over new activity. Read the Linux guide before rolling back service code. A denied version transition preserves the current data and requires the compatible reader.

## Assistant and operator reference

Verify the exact download and inventory, inspect local status and report the active identity to the operator. A single read-only status window can be opened from Terminal. Set `CID` to the verified complete local container ID first.

```sh
'Green Owner.app/Contents/MacOS/GreenOwner' --status "$CID"
```

It reads the rendered service state, prints local status and closes. Keep the output private. The regular interactive command is the same executable with `--local "$CID"`. The operator controls any setup, admission, disclosure, reading and withdrawal. An assistant cannot infer permission from the package, a previous receipt, a matching name or a successful status. Do not use remote hosts or credentials.

The included source uses the macOS 14 deployment target. Rebuilding requires Apple's Command Line Tools and their Python, clang, Cocoa, WebKit and codesign tools. From a disposable copy, use `/bin/sh build.sh "../Rebuilt Owner.app"` with a fresh destination. This produces a separate ad hoc signed app. Verify independently before use. Keep any rebuild outside this verified distribution.
