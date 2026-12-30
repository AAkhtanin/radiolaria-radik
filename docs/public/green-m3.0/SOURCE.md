# What the source downloads reproduce

Green M3.0 Preview 1 is a developer preview. The [release inventory](../../green-m3-preview1/RELEASE-FILES.json) identifies all seven files. Use the exact filenames, sizes and digests. Read the [license](../../../LICENSE) and the [notices](../../green-m3-preview1/mac/release/THIRD_PARTY_NOTICES.txt) with the distribution. The Preview tag identifies the documentation, comparison inputs and distribution record. References to earlier tags and private reviews inside the packages describe their history. The separately named source packages belong to this Preview.

## Mac

**Mac download notice.** This Apple silicon build has no Apple Developer ID distribution signature or notarization. macOS may block it. Keep protections enabled and stop if blocked. A second clean Mac remains untested. Earlier local review labels remain on screen. Use a new folder for this version.

1. Obtain the [Mac source supplement](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m3.0-preview1/Green-M3.0-Preview1-Mac-source.zip) and the reviewed [Preview ZIP](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m3.0-preview1/Green-M3.0-Preview-1-Mac-arm64.zip). The ZIP includes the application sources, launcher, manager and build records. Keep the included license files.
2. Use the exact [stable Mac base](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m2.24/Green-M2.24-Mac-arm64.zip) from [Green M2.24](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-m2.24). Its SHA-256 is e7f54b083bbcec22cb72c4b08023ab74d73b02c5302e8464e4c4b76571b4e197. A folder zipped again has a different digest.
3. Follow the [source comparison](../../green-m3-preview1/mac/source/README.md). The reference run uses CPython 3.14.5 and zlib 1.2.12. It compares 21 overlays and 1,345 staged files before the three final review and seal records. The original interpreter and wheels are reused. This check cannot issue a new review decision.
4. Check [23 dependency records](../../green-m3-preview1/mac/release/DEPENDENCIES.tsv) and the included licenses. The [editable WebAssembly example](fee-source/README.md) reconstructs the inherited 95-byte fee module with the pinned Wasmtime version. Compare it separately.

## Ubuntu

Use the dedicated [Ubuntu source](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m3.0-preview1/Green-M3.0-Preview1-Ubuntu-source.tar.gz) and [Ubuntu application](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m3.0-preview1/Green-M3.0-Preview1-Ubuntu-amd64.tar.gz) files. The automatic archives of this repository have a different purpose. Follow the [build recipe](../../green-m3-preview1/ubuntu/BUILD.md) in the [qualified desktop environment](../../green-m3-preview1/ubuntu/DEPENDENCIES.md). The approved runtime has 627 pinned files. The launcher checks the local platform and Python libraries. An OS version alone is insufficient.

## Check the delivery

Read [SHA256SUMS](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m3.0-preview1/SHA256SUMS) and the [platform guide](../../green-m3-preview1/PLATFORMS.md) before running anything. Verify the full application and the matching source file. A digest verifies bytes. It does not verify the identity of a publisher.

[Preview overview](README.md) · [Release](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-m3.0-preview1) · [Stable release](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-m2.24)
