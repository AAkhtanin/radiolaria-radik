# Ubuntu runtime and build requirements

The qualification host runs Ubuntu Desktop 26.04.1 LTS, amd64 (x86-64), GNOME on Wayland, kernel 7.0.0-56-generic. The application checks Ubuntu release 26.04 and exact component fingerprints. The release number alone cannot predict compatibility. The two tab-separated inventories record 27 installed package versions and architectures observed on this host. They cover directly relevant packages, not every transitive dependency.

## Runtime

- Use a regular desktop account, a graphical session, a local executable filesystem with owner-only storage, and a working WebKit process sandbox. GTK 3, WebKitGTK and JavaScriptCoreGTK API 4.1 and their introspection typelibs are required. Tray integration depends on desktop support. The normal window switcher remains available.
- The launcher uses `/bin/sh`, coreutils and isolated system Python at `/usr/bin/python3`. The tested versions include CPython 3.14.4, glibc 2.43, SQLite 3.46.1, GTK 3.24.52, WebKitGTK 2.52.6 and JavaScriptCoreGTK 2.52.6. The ABI check compares the interpreter and four shared libraries with the approved fingerprints.
- Ubuntu supplies PyGObject, cryptography, attrs, jsonschema, jsonschema-specifications, referencing, rpds and PyJWT. Eight installed Python package trees plus the separate `jwt` tree are checked. The model dependency is checked even for a local Personal session.
- The local executor requires Linux Landlock ABI 6 or newer and the exact approved libseccomp 2.6.0 build. The tested kernel reports Landlock ABI 8. Green probes the restricted worker during startup.
- See [packages.tsv](packages.tsv) for the base desktop and build packages and [LOCAL-DEPENDENCIES.tsv](LOCAL-DEPENDENCIES.tsv) for the additional Python and worker packages. Ubuntu supplies the system components under their own licenses.

## Optional online features

Only connect a provider if you intend to use an eligible account. ChatGPT sign-in requires a configured system browser, working HTTPS with the system trust store, and a temporary loopback callback on 127.0.0.1. Green contacts the OpenAI authentication and API endpoints. Account, model availability and usage restrictions apply. A streaming response has a 120-second read inactivity timeout. The default work session has no local call count or wall-clock cutoff. Input and result sizes remain bounded. Local exercises require no model or external directory.

## Verification and rebuilding

Use tar and gzip to extract the archive. The source recipe also uses GNU patch. Consult the build instructions in the matching source archive. No Python interpreter, wheels, system packages or automatic installer are bundled.

Before opening Home, check the internal inventory with `sha256sum --check --strict --quiet SHA256SUMS` and run `./Green --check` in the application directory. Expect both `BUILD_OK` and `PERSONAL_OK`. This checks file integrity, the training review, the runtime profile and the worker probe. It does not open a graphical window, verify provider availability or authenticate the publisher.

If verification fails, stop and keep the original files. A system update can require a newly qualified build. Do not downgrade system packages, weaken isolation, alter permissions or edit fingerprints to pass verification.
