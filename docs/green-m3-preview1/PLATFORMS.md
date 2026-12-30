# Installation and release comparison

<!-- radik-m3-atlas:start -->
## What opens on each platform?

**Choose a platform.** Both downloads include a local training market. On Ubuntu Desktop, Preview 1 opens only that market. Its launcher disables model calls and external services. On Mac, Home also has a personal message field and provider controls. The published market tests do not establish a live agent reply to an arbitrary new task.

| Task | Apple silicon | Ubuntu Desktop 26.04.1 x86-64 |
|---|---|---|
| Reopen a local market case | Available | Available |
| Type a personal question without a file | Your message → Ask Green | Outside the shipped market window |
| Start a new independent conversation | Context isolation needs a separate test | Outside this profile |
| Delegate a new task to a live model | Provider and owner session required. No such release trial is claimed here. | Disabled in this profile |
| Explore the presentations in a browser | Open the offline atlas | Open the same offline atlas |

[Decision map](https://radiolaria.dev/understand/radik-math-3/map/) · [Presentation library](https://radiolaria.dev/understand/radik-math-3/tours/) · [Download the one-file atlas](Green-M3-Atlas.html)

Save the HTML file using the repository’s download control, then open it in a browser. A repository preview may show the source code. The historical studies have their own environments. The teaching market uses local roles.
<!-- radik-m3-atlas:end -->

| Platform | Version | Status | Archive SHA-256 |
|---|---|---|---|
| Apple silicon Mac | Green M3.0 Preview 1 | Developer Preview · no Apple notarization | 0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa |
| Ubuntu Desktop 26.04.1 x86-64 | Green M3.0 Preview 1 | Developer Preview · local training | 88d000c51b329607bd2d3e12529bf8446fb73c83be877e39e622511f72966db1 |

## Ubuntu setup

Read the [Ubuntu desktop guide](ubuntu/README.md), [dependency list](ubuntu/DEPENDENCIES.md) and [build instructions](ubuntu/BUILD.md). The English edition updates the guide and packaging only. The launcher and all 629 runtime files match the original reviewed payload. The qualified system uses CPython 3.14.4 and the specific libraries listed in ABI.json. Ubuntu ships separately from the Mac ZIP. The table above identifies the full application archive.

- Application Green-M3.0-Preview1-Ubuntu-amd64.tar.gz (3201161 bytes)
- Source Green-M3.0-Preview1-Ubuntu-source.tar.gz (3176617 bytes)
- Source SHA-256 dafdd6cade21376f424df219d765037723c46d3b7d86a603f1d15db20ff323bf
- Product revision d05a5a6de87110a5552ba7c67fdc8cae74a05917
- runtime/BUILD.json SHA-256 d559d84f1947fb35ac9f37690f6ddc33daef38244254c07486007a72ab7b73e5

Verify the download with the supplied SHA256SUMS and an independently obtained digest. Follow the Ubuntu README to extract into a fresh private folder. Run `./Green --check` before `./Green`. Stop if any check fails. No profile migration is provided.

1. Enable the market, select **X can serve Rye** and check G4 at 51, 52 and 52. Expect Rye+Y for 443, then Rye+X for 420, then reuse of the current fact. Close the window and reopen the same profile. The saved fee is 52. The next form starts at 51.
2. Close that window. Use `./Green risk` and enable the market in this separate profile. Choose **X cannot serve Rye** and **Risk review** at fee 5. Approve two training units, select **Reply lost after record** and send once. Reopen the same profile. Use **Check original status** once if offered. Use a saved receipt locally if available. Keep an unresolved case intact.

Both lessons are local. The Ubuntu profile has no live model, service, payment, order or Water access.

## What changes

Green M2.24 remains the release of record at revision 00dfe1963f0b43af90467b33aebbb2e01491dbb9. Its distribution and milestones stay intact. Preview 1 carries forward the private rc2 Training market with clearer slot labels, separate next-decision and saved-case information, and matching terminal and browser version labels. The final Mac revision also distinguishes declining a paid inquiry from asking a free coverage question. The market starts off. Historical research experiments remain separately scoped.

An earlier private Mac trial used Green-M3.0-rc2-Mac-arm64.zip, revision f7fd6440b4882299f9d4293295907313049818ee, SHA-256 c14ca90e7756b9b35547e017027240df73abf1e1238337197729cac04a9cdaa5. Install separately from rc1 and rc2. This kit does not provide a direct upgrade from those private trials.

## Mac setup

The current source revision below identifies the local Preview tree. The inherited source tag refers to earlier software. The [distribution record](MIRRORS.md) identifies this developer edition. The build identifier covers the prepared application. The digest in the platform table covers the entire ZIP.

**This developer preview has no Apple Developer ID distribution signature or notarization.** The interpreter retains its ad hoc signature. A second clean Mac remains unverified. Stop if macOS blocks the package. Keep system protections enabled.

Use an Apple silicon Mac running current macOS with Terminal, sandbox-exec, system OpenSSL and a modern browser. CPython 3.14.5 and local dependency wheels are bundled.

- ZIP file Green-M3.0-Preview-1-Mac-arm64.zip (39792850 bytes)
- Source revision 1c13b34ce6474a180b54e3c814ab6000bffebc00
- Build identifier 916fb08f50a0c31be42329a2664e9dfb2547c71a0992af4480b4884656adc4ab

1. Put the ZIP and its separate CANDIDATE.sha256 file in one folder. Check the digest against your independent delivery record. In Terminal, from that folder, run

        shasum -a 256 -c CANDIDATE.sha256

   Expect **Green-M3.0-Preview-1-Mac-arm64.zip: OK**. Stop on a mismatch. A matching digest alone cannot establish who supplied the files.

2. Extract with Archive Utility to an empty, writable private local folder outside shared and synchronized paths. Keep the whole folder. Open Manage.command and choose verify. Check the build identifier.
3. Open Mac_client/Open Green.command. Keep Terminal open. Choose **Set up this Green installation** only for an empty teaching workspace. Keep the local browser address private. Use the [market lesson](README.md) without signing in.

## Moving, updating and returning on Mac

Pick the final path before setup. Spaces are supported. For a different location extract the original ZIP into a separate empty folder with its own local identity. Leave the linked installation and all outstanding obligations in place. Stop on a location or integrity error.

For an approved test upgrade from Green M2.24 follow the instructions in the supplied Mac kit on a disposable teaching installation. Rollback enters a maintenance hold. Restore the Preview code before returning to Home. No code switch releases an unresolved hold. Never merge folders or launch retired code directly.

## Scope of the review

The Mac archive retains the original test labels, including Private Preview. They describe the local review at build time. The developer preview is for local training. Review the [Mac distribution record](mac/release/README.md) and [Mac source comparison](mac/source/README.md). A separate physical backup of the development branches has yet to be confirmed. Green M2.24 remains the stable release.

[FAQ](FAQ.md) · [Release files](MIRRORS.md) · [Lesson](README.md)
