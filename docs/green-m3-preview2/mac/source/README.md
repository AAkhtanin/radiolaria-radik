# Compare the Mac sources for Green M3.0 Preview 2

**Apple silicon Developer Preview. The application ZIP has no Apple Developer ID distribution signature or notarization.** Keep system protections enabled. Stop if macOS blocks the application. The comparison itself only reads files.

This supplement contains the complete text of 44 application files that changed since Preview 1, including 14 new files. The application ZIP contains the full Mac source tree under `Mac_client/candidate`. For the terms of use and the dependency inventory, read the [release notes](../release/README.md).

## Run offline

Use the original ZIPs. Extract the source supplement only. Keep the application archives intact and put them next to the extracted `Mac-source` directory. You can obtain Preview 1 from [GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-m3.0-preview1) or [GitLab](https://gitlab.com/radiolaria/radik/-/releases/green-m3.0-preview1). Repacking an extracted application changes its digest.

The comparison uses the Python standard library and runs in memory. The reference Python version is 3.14.5. From the folder containing `Mac-source`, run either command.

```sh
python3 -ISB Mac-source/source/compare.py Green-M3.0-Preview-1-Mac-arm64.zip
python3 -ISB Mac-source/source/compare.py Green-M3.0-Preview-1-Mac-arm64.zip Green-M3.0-Preview2-Mac-arm64.zip
```

1. The first command checks the original Preview 1 ZIP and its embedded build manifest. It applies `inputs/` in memory, recomputes the build identifier and substitutes it into the guide and maintenance templates. It checks the dependency list, license and 1,359 paths against the expected inventory. Success prints `SOURCE_STAGE_OK`.
2. The second command also checks the complete Preview 2 ZIP. It compares every reconstructed path, content digest, byte count and permission mode. Three additional records come from the issued archive. The full 1,362-file inventory and the ZIP digest include those records. Success also prints `PREVIEW_COMPARISON_OK`.

A mismatch stops the check. Compare both archive digests with the release records before investigating any differences.

## Reference data

| Item | SHA-256 |
| --- | --- |
| Preview 1 ZIP | `0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa` |
| Preview 1 BUILD.json | `916fb08f50a0c31be42329a2664e9dfb2547c71a0992af4480b4884656adc4ab` |
| Preview 2 ZIP | `2f07c11955920a0d5607e8c51f378861696b01ea32f66eea02a7e8ea77c7ad7c` |
| Preview 2 BUILD.json | `98c7b8b06cdcd91eacf1c943a88a288f51c03d9d3808f30e1a84b4c6540221a5` |
| Reconstructed file inventory | `be9214856b80822416b8d35586fe6ac4e1f99dbba0b297645a91d0864ae29fcd` |
| Complete file inventory | `91a6aeee803e488431328e603181c5aa5030600d8f67587da9bf8382e1efde36` |

`comparison.json` lists the original and new hashes for each source file. An empty original value (`null`) identifies an addition. Paths in `inputs/` are relative to `Mac_client/candidate/`. Files in `templates/` include the final maintenance guard. Each template is stored as plain text. The marker `@@BUILD@@` stands for the reconstructed BUILD.json digest. Inventories use sorted archive-relative paths without the top folder, with SHA-256, four-digit octal mode, byte count and path separated by tabs. Each line ends in LF.

The three release records are `Mac_client/candidate/REVIEW.json`, `Mac_client/CONTROL_REVIEW.json` and `seal.json`. The comparison cannot create or approve a release. It does not start Green, install dependencies, access an account or test a model response.
