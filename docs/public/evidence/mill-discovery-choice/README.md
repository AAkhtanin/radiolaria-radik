# After the mill moves

**Download this folder and open [index.html](index.html) locally.** Try “Address only” and “Verified B”, then choose two decisions with the same inspection note. In the price comparison, change the cheaper mill’s class. The page works without a network, script, account or server. A repository preview may show the HTML source.

**Songbo Bu’s questions**

- **M1 · Discovery.** An address alone stopped at an identity check. Once a new buyer trusted directory B, searching for *flour* found the same mill without an introduction.
- **M2 · The cook’s decision.** With both directories offline, the kitchen could accept or refuse one handoff. The driver supplied the observation and decision. No moisture sensor was involved.

**Andrey’s extension (AAkhtanin)**

- **M3 · Choice.** For one 1 kg bag, 3.65 beats 4.25 GAME EUR when both sellers qualify. When the cheaper seller’s confirmation says Wholesale, only the 4.25 offer meets the Retail rule. Missing proof leaves the class unknown. This comparison covers the offers received and authorizes no purchase.

## Verify offline

In the extracted folder, with standard Node.js 22.12 or newer, run

```sh
node verify.mjs
```

No package installation is needed. A successful run exits zero and reports 156 distinct RSA envelopes, 21 Ed25519 statements and 77 exchanges. Compare the distribution hash with an independently obtained value first.

**Try your own rule.** Run `node verify.mjs --ceiling 400` to recompute the first three supplier conditions at a hypothetical 4.00 cap. Only the Retail pair still has an eligible offer. Change 400 to 425 to see why the boundary matters. No new quote or authority is created.

[Methods, records and fresh runs](METHOD.md) · [Source provenance](origins.json) · [File hashes](manifest.json) · [License](LICENSE)

The studies are separate. The two Internet observations illustrate directory reach. Neither is a remote run of the comparison. This edition supports replay and fresh calculations on captured data. A full Green installation requires private build inputs.
