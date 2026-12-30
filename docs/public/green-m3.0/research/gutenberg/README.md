# Gutenberg · Green M3 research materials

A packing function, an independent computation and a question about how much a buyer needs to know. Start with [the argument and the limits](NOTE-EN.md) or [the worked examples and FAQ](FAQ-EN.md). Archived study supporting ZH2-01 through ZH2-05. This directory excludes application installers, account data and private sessions.

1. Use Python 3.10+ and run `python3 -ISB verify.py` in this directory. The default mode compares every saved result. It writes no data. The two Mac exports, one intentional control and the independent Dell export are numerical tables. No model, Green installation, network or Lean compiler is required.
2. [160 run sizes](runs.tsv) use €1,530. [All 2,504 cuts](cuts.tsv) use lower-inclusive, upper-exclusive budget intervals. A dash in a question column means no threshold on that coordinate can separate the two sides at that cut.
3. The [XML appendix](mathematical-appendix.xml) and [JSON manifest](machine-manifest.json) are generated from the same numerical checks. Their claim identifiers correspond to the sections of the [note](NOTE-EN.md).
4. [Optional selector test](probe_green.py) uses the frozen math8.py digest. The [companion verifier](../verify.py) supplies the matching selector from this repository. Its [recorded result](selector-probe.json) concerns precomputed questions only.

[Formal evidence and replay](lean/README.md) cover ZH2-02. The default Python check verifies the recorded source bindings and diagnostics. A fresh Lean build is a separate step. ZH2-03–05 remain analytical and finite results. The private application trial is separate from the Lean development.
