# Green 20.1 source changes

The 16 files under [delta/](delta/) have the paths, bytes and file modes of the corresponding guest archive members below its top-level directory. They cover all changes to application code, host tools, browser assets and operator instructions relative to the [public NETWORK-19 distribution](../../docs/public/evidence/network-19-typed-cart/PUBLICATION.json).

Of the 11 changed application paths, nine update files in the [accepted NETWORK-19 source](https://github.com/AAkhtanin/radiolaria-radik/tree/9842ca5f930a864c8fdb49733fd389b9ced826e8/source/network-19/application). Two introduce the guest instrument handler and guest relay connection. The guest and operator guides, host controller, relay configuration and Mac start note account for the other five published files. The Linux directory service and bundled runtime match NETWORK-19 byte for byte.

[DELTA.json](DELTA.json) lists every changed archive member, including the hashes of four generated inventories. Across both complete archives, six members were added, fourteen changed, 1,109 matched and zero were removed. The guest kit is distributed by the operator. Use the [checkpoint and offline verifier](../../docs/public/evidence/network-20-1-guest-rehearsal/README.md) to compare a copy with this source.
