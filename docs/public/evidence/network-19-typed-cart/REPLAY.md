# Verify saved observations without making a purchase

This path reads the accepted NETWORK-19 evidence on the exact packaged Mac runtime. It does not start a new model-assisted checkout, restore old permission, or issue a fresh payment mandate.

## Prerequisites and preparation

Use Apple Silicon macOS with the supplied Darwin/arm64 runtime. The recorded tested system was macOS 26.5.2; the launcher's macOS 11+ check is not evidence of testing every intervening version. The verifier pins bundled Python 3.14.5 and its dependency surface. A Linux Python interpreter is not a substitute.

Download the versioned evidence and Mac/Linux distribution assets whose exact URLs and checksums are in [PUBLICATION.json](PUBLICATION.json). Check the downloaded archive hashes against that pinned publication. Extract into a fresh directory, retaining the delivered files. Unpack `MAC_CLIENT_AND_LINUX_DRS.tar.gz`; copy the evidence archive's `evidence/` and `verify_recorded.py` next to the resulting `Mac_client/` directory.

The two commands below are the original commands from `REPLAY_EN.txt`. Run them from the directory containing `Mac_client/`, `evidence/` and `verify_recorded.py`. The first prepares the packaged environment without network access; it may create its local environment files. The second denies both network access and file writes while checking saved observations.

```sh
/usr/bin/sandbox-exec -p "(version 1)(allow default)(deny network*)" Mac_client/candidate/support/cpython/bin/python3.14 -I -S -B Mac_client/candidate/config/pilot_cli.py --prepare-browser
/usr/bin/sandbox-exec -p "(version 1)(allow default)(deny network*)(deny file-write*)" Mac_client/candidate/.venv-pilot/bin/python -I -S -B verify_recorded.py 4be76c99aec78d2eafa7e31b7e1cf9af6aefb9d1f69ca27d79d4686c3b4f3f2e
```

Retain the command, platform, exit status and printed result. A failure is a verification result to investigate, not a reason to disable the interpreter/source admission or rewrite the original records.

## What the argument means

`4be76c99…` is the SHA-256 of the exact `Mac_client/candidate/config/pilot_cli.py` bootstrap. The verifier checks it before compiling/executing that bootstrap. It is not the archive hash, a Git commit, a signature, or an authority token. The admitted bootstrap then checks the packaged source/runtime identities.

## What this verifies

The shipped checker consumes saved task/product/native-work bindings, current and historical cases, signed records and durable observations. It does not contact the model provider, repeat the sale, recreate the private privacy-marker scan, or prove independent real-world identities for the experiment's bank and merchant. It checks the recorded tariff qualification and worker evidence rather than rerunning the entire 8000-input qualification domain.

The current `Open Green.command` is a different entry point: it opens the packaged controlled 67.00 teaching game. It is not needed for this passive verification and does not transparently recreate the recorded 22.10 live checkout.

## Independent checks

The curator’s Linux inspection covered seven signed records and the separately signed transfer, three model request/return chains and the accounting. Three coordinated edits to signed records failed that check. The publisher also executed the original passive reader on Apple Silicon from fresh copies of both public assets. [Read the machine-readable delivery result](DELIVERY.json) for the platform, exact commands, exit statuses, asset hashes and returned order and ticket IDs.
