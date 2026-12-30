# Rebuild the Ubuntu application

Use the qualified Ubuntu desktop environment described in DEPENDENCIES.md. Both archives use fixed paths, timestamps, ordering, numeric owners and modes. Compression can vary with other Python or zlib versions. Start from the directory containing both archives and SHA256SUMS. Use a new empty work directory. Each command must succeed before continuing.

```sh
set -eu
umask 077
awk '$2 == "Green-M3.0-Preview1-Ubuntu-amd64.tar.gz" {print}' SHA256SUMS | sha256sum --check --strict --quiet -
awk '$2 == "Green-M3.0-Preview1-Ubuntu-source.tar.gz" {print}' SHA256SUMS | sha256sum --check --strict --quiet -
mkdir "Green rebuild"
tar -xzf Green-M3.0-Preview1-Ubuntu-source.tar.gz -C "Green rebuild"
cd "Green rebuild/Green-Ubuntu-Preview1-source"
/usr/bin/python3 -ISB tools/build.py ../Green-Ubuntu-amd64
/usr/bin/python3 -ISB tools/portable.py ../Green-Ubuntu-amd64 ../Green-M3.0-Preview1-Ubuntu-amd64.tar.gz
cmp ../Green-M3.0-Preview1-Ubuntu-amd64.tar.gz ../../Green-M3.0-Preview1-Ubuntu-amd64.tar.gz
/usr/bin/python3 -ISB tools/source.py ../Green-M3.0-Preview1-Ubuntu-source.tar.gz
cmp ../Green-M3.0-Preview1-Ubuntu-source.tar.gz ../../Green-M3.0-Preview1-Ubuntu-source.tar.gz
../Green-Ubuntu-amd64/Green --check
```

The 621 original source pins identify the imported rc2 snapshot f7fd6440b4882299f9d4293295907313049818ee. The source tree already contains the exact reviewed replacement for support/browser/cockpit.js. The builder applies the Ubuntu admission patch only in the staging directory and adds six Linux files. The resulting BUILD.json has 627 pins. Its source_commit identifies the upstream snapshot, not the revision of the Linux port. Compare the printed BUILD.json SHA-256 with the value for this exact edition in the release notes.

The included decision is specific to that manifest and local training scope. A changed build needs a separate review. The manifest, review and launcher pins check consistency. They are not a publisher signature. No network, external repository, user profile or additional build service is used by the recipe.

The public packaging revision replaces the quick start outside runtime. The source archive carries that same guide in tools/QUICKSTART.md. The runtime build identifier is unchanged.
