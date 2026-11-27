# Green inventory revision on 27 November 2026

A fresh live pair on one Apple Silicon Mac produced 28 pieces and then 36. West contributed six pieces to both answers. Its terminal return retained the same identity when West moved from branch B to A. East changed from 22 pieces to six boxes. A child calculation read five pieces per box from the packing sheet, and the revised Root consumed 6 + 30. These totals assume the stock records are additive. Whether the inventories overlap remains unresolved.

- [Engineering presentation (PDF, four pages)](green-revision.pdf) traces the inputs, accepted returns, role calls and restart.
- [Machine-readable report (XML)](green-revision.xml) includes input digests, cell-to-cell links, both output digests and the recorded accounting. Baseline and revision each used three real role calls. Reading both results after restart used zero.
- [Exact candidate source patch](revision-reuse.patch) can be applied to a clean working copy of the public preview at commit `8622a8b0cd17d65a7615db559a37fa9a557577e1`. From the repository root, with the downloaded patch saved locally, run the following commands.

```sh
git apply --check --directory=pilot/mac /path/to/revision-reuse.patch
git apply --directory=pilot/mac /path/to/revision-reuse.patch
shasum -a 256 pilot/mac/BUILD.json
```

Expected BUILD SHA-256 is `25ff6d63a8c6f0fa42202b1e50394d08bc244dc096365d9dfe9afaf0fd78dd1a`. The source patch SHA-256 is `24302b7a52290df5f18ba46b632ada7c64feabbc32536e3034235d8a6fdff786`. The released installer still targets its original build. The XML summarizes a single live pair. Independent verification of original witness digests requires access to their source bytes.

Applying the patch reproduced all eight changed files and all 268 candidate-pinned files present in the Git tree. Running the application also requires the packaged runtime and the twelve dependency wheels listed in the build manifest.
