# Reproduce the Mac source comparison

This source supplement starts with the unchanged Green M2.24 Apple silicon ZIP. The inputs folder contains the complete sources for generating the 21 application overlays. This includes the Home templates. The reference guide is a template. The build identifier replaces its placeholder during composition. The original template preserves the wording of the private review. See the adjacent release guide for the current distribution notice.

## Inputs

Use a POSIX filesystem with case-preserving filenames and mode bits. The tested environment used CPython 3.14.5 and zlib 1.2.12. The comparison needs only the Python standard library and the supplied source supplement. Allow 350 MiB of temporary disk space. It does not install the application or contact a service.

- Green-M2.24-Mac-arm64.zip must match SHA-256 e7f54b083bbcec22cb72c4b08023ab74d73b02c5302e8464e4c4b76571b4e197. An expanded or recompressed copy is unsuitable.
- The optional Green-M3.0-Preview-1-Mac-arm64.zip must match 0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa. The digest covers the entire final Mac ZIP.
- The source revision is 1c13b34ce6474a180b54e3c814ab6000bffebc00. The expected BUILD is 916fb08f50a0c31be42329a2664e9dfb2547c71a0992af4480b4884656adc4ab.

## Run

Keep the source directory intact. If you have the original M2.24 archive, open this directory in Terminal and run the first command with its path. If you also have the Preview archive, run the second command with both paths.

    python3 -ISB compare.py /path/to/Green-M2.24-Mac-arm64.zip
    python3 -ISB compare.py /path/to/Green-M2.24-Mac-arm64.zip /path/to/Green-M3.0-Preview-1-Mac-arm64.zip

The first check validates M2.24, regenerates the overlays and verifies 1,345 paths, content lengths, file modes and digests against the prepared inventory. The second compares all 1,345 with the issued ZIP. It checks the complete ZIP digest and accounts separately for the three issuer records. All temporary output is discarded. A failed comparison ends the check.

## Scope

The source comparison reproduces the pre-approval stage only. The installer, approval decision, control records and release process are outside this selection. It cannot issue a review decision or produce an authorized installation. The embedded interpreter and wheels come from the verified stock archive. They are not recompiled. Retain the adjacent release directory with its license, original attribution, dependencies and verification instructions.

