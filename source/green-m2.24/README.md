# Green M2.24 sources

[Start here](../../docs/public/green-m2.24/README.md) · [Component guide](../../docs/public/green-m2.24/PLATFORMS.md) · [Project license](../../LICENSE)

The three source directories correspond to the sealed component archives. Their [file maps](inventory/) record the archive digests, relative paths, SHA-256 values and permission bits, including the runtime dependencies. Install from the named release ZIPs. A repository snapshot lacks the bundled Mac Python runtime, third-party wheels and compiled owner application.

- [Mac](mac/) contains the launchers, application, model policy boundaries, local directory sources and record reader. Start with [the Mac notices](mac/Mac_client/THIRD_PARTY_NOTICES.txt).
- [Debian](linux/) includes the host controller, installation logic, service and visitor. Review the [platform guide](../../docs/public/green-m2.24/PLATFORMS.md) before considering an update.
- [Owner](owner/) contains the native window sources, build command and verifier. The [notices](owner/NOTICES.txt) belong with the window.

The component READMEs are preserved for comparison with the tested packages. The release guide clarifies the scope of older storage layouts and the distinction between a signed offer digest and a database-row digest. Existing review records describe the exact engineering inputs. They authorize no user actions.
