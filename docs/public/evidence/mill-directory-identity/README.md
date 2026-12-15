# How did the kitchen know it was B?

**Recorded observations · one uninterrupted three-position series.** Extract the folder and open [index.html](index.html). Choose a radio button or use the arrow keys. Expand **Inspect this record** for full values. No installation, server, script or login is required to view it.

Only the matching reference led the operator to approve a read-only search. The kitchen found one mill and verified its signed one-bag offer. In the other two positions it never sent a product query. A dash leaves the count unknown. The older signed zero from A is shown separately. See [Method and limits](METHOD.md).

## Check locally

Use Node.js 22.12 or newer with standard built-ins. Tested with v26.0.0. From this directory run any of these commands.

```sh
node verify.mjs
node controls.mjs
node verify.mjs --expect owner
node verify.mjs --expect control
node verify.mjs --expect 216f50c613cb30255addd1b703a9b077159488a05fb7fe8d6c4b0097757e68c5
```

Try changing the last hex digit. The final section only predicts the operator's response to your chosen reference. It issues no grant and performs no search. The recorded evidence stays fixed.

A successful check means the reader verified the evidence for its stated scope, including the signed supplier answer and the order of withdrawal. The separate historical zero comes from [the original signed record](evidence/move.json). Check the distribution hash through an independent channel before trusting the tool.

## Provenance

The Radik Green M1 study and *After the mill moves* are credited in [METHOD.md](METHOD.md). This follow-up adapts their verification and disposable-copy controls. The unmodified [license](LICENSE) is GNU AGPL version 3. Source for the page is [view.mjs](view.mjs). The evidence and executable file hashes are in [manifest.json](manifest.json). No private installation data is needed for this replay.
