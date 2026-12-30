# Release files

Green M3.0 Preview 1 is a developer preview of the local Training market. Green M2.24 remains the stable release.

**Mac users** should read the [Apple distribution notice](PLATFORMS.md#mac-setup) before downloading. This build lacks an Apple Developer ID distribution signature and notarization. A second clean Mac has yet to be tested. Stop if the system blocks launch.

**Ubuntu users** should check the [specific desktop configuration](ubuntu/DEPENDENCIES.md) before downloading. There is no profile migration.

## Where to find the release

- [GitHub releases](https://github.com/AAkhtanin/radiolaria-radik/releases)
- [GitLab releases](https://gitlab.com/radiolaria/radik/-/releases)

Select Green M3.0 Preview 1 and compare each file against a separately obtained SHA256SUMS. Always use the full archive digest. The same application filename was used during review. The [platform table](PLATFORMS.md) records the precise downloads.

| File | Purpose |
|---|---|
| Green-M3.0-Preview-1-Mac-arm64.zip | Apple silicon application, with original local review labels |
| CANDIDATE.sha256 | Check of the Mac archive |
| Green-M3.0-Preview1-Ubuntu-amd64.tar.gz | Ubuntu application with English quick start |
| Green-M3.0-Preview1-Ubuntu-source.tar.gz | Ubuntu source and assembly tools |
| Green-M3.0-Preview1-Mac-source.zip | Mac source comparison and notices for use with the original M2.24 ZIP |
| Green-M3.0-Preview1-Evidence-EN.zip | Documentation, interactive examples and platform notes |
| SHA256SUMS | File digests for this distribution |

The original review records establish the scope of local tests. The earlier source and release references inside the packages remain historical. The public distribution preserves those records. See the [Mac recipe](mac/source/README.md), [Ubuntu recipe](ubuntu/BUILD.md) and [Milestones](MILESTONES.md).
