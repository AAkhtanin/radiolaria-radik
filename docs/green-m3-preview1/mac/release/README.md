# Green M3.0 Preview 1 | Mac distribution checklist

Developer Preview for local training on Apple silicon. Green M2.24 remains the stable release. The archive has no Apple distribution signature or notarization and may be blocked. The label Private in the original guide and interface describes the local technical review. The public download preserves the reviewed bytes.

## Check a separately obtained copy

1. Use the original Green-M3.0-Preview-1-Mac-arm64.zip and its matching CANDIDATE.sha256. Keep both filenames unchanged in the same folder. The final ZIP is 39,792,850 bytes. An earlier private file had the same name and different bytes.
2. From that folder run

       shasum -a 256 -c CANDIDATE.sha256

3. Expect one OK result against the exact filename. Confirm the digest independently against the authorized delivery notice. A checksum does not establish publisher identity.
4. Read the setup instructions in the accompanying platform guide. Stop if system checks refuse the file. The ZIP has no Apple distribution signature or notarization.

## Source and attribution

The earlier GitLab reference in the inherited application notices belongs to the earlier release. The historical reference does not identify the Preview source. Source revision 1c13b34ce6474a180b54e3c814ab6000bffebc00 records the final Mac change. The adjacent source directory contains inputs and an offline recipe for checking this source against the original M2.24 Mac ZIP. It needs no review archive. The installer and issuer records are outside this selection.

For the exact payload see DEPENDENCIES.tsv with 23 paths, lengths, modes and hashes, including the original interpreter, runtime provenance and all wheels. The inherited linux-drs directory does not represent a Preview Ubuntu client. Radik's license is in LICENSE. See THIRD_PARTY_NOTICES.txt and the notices in the original distribution for library terms.

The unmodified third-party notice describes the pre-publication source selection. Use the current release page for the public tag and downloads.
