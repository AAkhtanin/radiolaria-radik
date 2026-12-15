# Green R8-RC3 application sources

[Installation and use](../../docs/public/green-r8-rc3/README.md) · [Checksums](../../docs/public/green-r8-rc3/SHA256SUMS) · [Dependencies and licenses](NOTICES.txt)

The distribution uses the source files in this tree. Download a platform archive to get the bundled runtime and wheels. A repository ZIP alone omits those dependencies.

* [Mac client](mac/Mac_client) contains the unchanged RC1 launcher, application, UI, runtime profile, reviewed native modules, test inputs and source inventories. Each installation creates local state. Never package an installation after its first launch.
* [Linux service](linux/radik-green-rc2) contains the RC2 service, its arm64 application tree, launcher, service unit and instance checker. [Installation helpers](linux/setup) are outside that sealed directory. The Python runtime is pinned in the Docker command and obtained separately. Extracting a source snapshot alone cannot satisfy the service manifest.
* [Mac owner](owner) contains the Objective-C, HTML and JavaScript sources, including the two shared item fragments, the build script and the connection helper. With Apple silicon, macOS 14+, Python 3 and Xcode command line tools, run `cd source/green-r8-rc3/owner` from the repository root and then `./build.sh`. The script uses a fresh output path and an ad hoc bundle signature. Toolchain changes can affect the binary. It does not notarize the app or enrol a server.
* [File inventories](inventory) map every relative archive entry to its SHA-256 and POSIX mode expressed in decimal. The runtime, wheel files and compiled owner app travel with their respective downloads. The source directory deliberately excludes personal storage and all deployment credentials.

### Checking what was shipped

Download the platform archive and the SHA256SUMS file from the same tag. Verify the archive before extraction. The release contains the same app files that are tracked here plus dependencies and user guides. The Mac application checks its source pins before admission. In a fresh Linux archive, from `Green RC2 Debian arm64/radik-green-rc2`, run `sha256sum --check SHA256SUMS`. All 523 entries must match. File names and case matter.

The Mac launcher and Linux payload retain original review metadata. Those documents describe prior engineering checks and grant no access to a running system. The public package adds instructions, notices, helper scripts and a locally signed owner bundle. The original service trial used a manually prepared connection. No operator, game account, model grant or training identity is supplied.
