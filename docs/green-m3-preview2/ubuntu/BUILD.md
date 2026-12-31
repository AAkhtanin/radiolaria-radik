# Rebuild Green M3.0 Preview 2 for Ubuntu

Use the qualified Ubuntu Desktop environment in DEPENDENCIES.md, GNU patch and GNU tar. Keep both downloads in one directory and compare their SHA-256 digests with the independently obtained release checksums first. Use a new, private workspace and an ordinary local account. The procedure needs no Internet connection, Git checkout, account connection, external service or earlier release.

```sh
set -eu
umask 077
app=Green-M3.0-Preview2-Ubuntu-amd64.tar.gz
source=Green-M3.0-Preview2-Ubuntu-source.tar.gz
mkdir "Fresh build"
tar -xzf "$source" -C "Fresh build"
cd "Fresh build/Green-Ubuntu-Preview2-source"
/usr/bin/python3 -ISB tools/rebuild_training.py ../training.tar.gz
/usr/bin/python3 -ISB assemble.py ../training.tar.gz ../candidate
/usr/bin/python3 -ISB tools/source.py "../$source"
cmp "../candidate/$app" "../../$app"
cmp "../$source" "../../$source"
cd ../candidate/Green-Ubuntu-amd64
sha256sum --strict --check --quiet SHA256SUMS
./Green --check
```

The two cmp commands finish silently on success. Archive names, numeric ownership, permissions, sorting and timestamps are fixed. Match Python and zlib versions for byte identity. Do not use optimized Python. Assembly checks include assertions.

The shared snapshot has 621 files. The upstream commit recorded by Training identifies rc2. Five Home files differ between Personal and the training baseline. The reverse patch in tools/rebuild_training.py applies to a temporary copy only. The training builder verifies the pinned inputs, Ubuntu adapter, review and manifest, then reproduces the 634-file intermediate archive with SHA-256 `88d000c51b329607bd2d3e12529bf8446fb73c83be877e39e622511f72966db1`. The final step applies the reviewed SQLite binding from linux/sqlite-review.json and includes the Personal client and local rehearsal. No user data is required. Internal hashes validate consistency. Publisher identification requires an independent trusted source.
