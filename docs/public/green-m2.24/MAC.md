# Run a first local task on Mac

[Downloads](README.md) · [All platforms](PLATFORMS.md) · [Engineering history](history/README.md)

**Question to check.** A merchant has two units of barley. Can its rule offer one unit on request? What if the stock is empty? This exercise ends at a local decision. Nothing is listed, reserved or purchased.

## Install

1. Use Apple silicon in native mode, current macOS, Terminal, a modern browser, system OpenSSL and sandbox-exec. Download the named Mac archive. Compare its digest with [SHA256SUMS](SHA256SUMS). For example, in the download folder run `shasum -a 256 Green-M2.24-Mac-arm64.zip`.
2. Unpack with Archive Utility to an empty writable folder you own outside shared or synchronized storage. Keep the folder together. Stop if macOS blocks an artifact. Leave system protections enabled.
3. Open **Manage.command** and enter `verify`. The complete Mac BUILD digest appears in [BUILD-HASHES.txt](BUILD-HASHES.txt). The program includes a local interpreter and wheels.
4. Open **Mac_client/Open Green.command**. Keep Terminal open. The original Home still uses its earlier Private RC1 label. Confirm this edition through its verified files and seal.json. The local link is private.
5. Select **Set up this Green installation** only after reviewing and accepting the local policy. The default ceilings are 90 attempts per installation and 9 per operation. A first setup starts no provider session. Leave sign-in, account controls and Allow untouched for this exercise.

## Inspect the decision twice

In Personal Green, open **Find or publish a service → Publish or manage my service → Set up one item**. Enter Meadow Pantry, barley, Barley, Dry barley and 2 units in the respective fields. Choose **Review item**, then **Examine this item**. Note the first 12 characters of the identifier in **Exam complete**. It is also visible under **Service and version**. Choose **Admit this item locally** only for the examined item.

In **Local services & receipts → Package and exam details**, find the rule and six examples. Compare empty stock with the two-unit case. The number available for a one-unit request should be zero and one respectively. The field `package_sha256` identifies the package contents. The local decision ID binds both the package and its input data.

1. Choose **Quit cockpit** and wait for Terminal to finish. Open **Record.command** from the edition folder. Match the identifier after `Local decision` to the one recorded earlier. Keep the receipt hash shown after `receipt`.
2. Reopen the same **Open Green.command** and find the original decision and controls. Quit again. Run **Record.command** a second time. Compare the decision ID and receipt hash to the first output. Recreating an item would invalidate the comparison.

A future independent installer can report the OS version, download check, observed results, whether assistance was needed and whether both readings agreed. For a failure, record the first step and a redacted error. Keep original data locally. Never send links to local sessions, personal screenshots, databases or credentials.

## Existing installations

Never unpack a new version over an existing workspace. Consult the upgrade section in the Mac ZIP and the full build digest supplied alongside this guide. Only the supported managed launcher was tested for refusing a rollback into incompatible data. An earlier copy of a database can conceal commitments made after that copy. Keep the current history in place.
