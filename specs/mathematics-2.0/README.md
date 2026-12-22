# Mathematics 2.0 for Green M2.24

This reference describes how the [pinned application](https://github.com/AAkhtanin/radiolaria-radik/tree/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24) turns evidence into decisions. A question can change what the parent recommends. A high score cannot spend the owner's resources on its own. The rule that permits the next action belongs to the same profile as the calculation.

## Choose a pair

| Use | Mathematical record | Topology and index |
|---|---|---|
| Study, compare or load into an LLM | [MATH_APPENDIX_2_0.xml](MATH_APPENDIX_2_0.xml) | [MACHINE_MANIFEST_2_0.json](MACHINE_MANIFEST_2_0.json) |
| Audit the claims | [MATH_APPENDIX_2_0_EXTENDED.xml](MATH_APPENDIX_2_0_EXTENDED.xml) | [MACHINE_MANIFEST_2_0_EXTENDED.json](MACHINE_MANIFEST_2_0_EXTENDED.json) |

The XML contains the equations. The JSON describes the mesh of roles and dependencies, indexes the XML and maps the reviews. Both editions have identical mathematical content. Pick **one row**. For a small context window select the relevant XML sections and their referenced rules first. The expressions are human-readable Unicode with local definitions. Treat them as documentation.

[Browse the evidence index](EVIDENCE.md) for clickable citations by rule. The [review notes](audit/REVIEW.md) explain the tests, remaining unknowns and scope of the [Python inventory](audit/expression_index.tsv).

## A first reading

1. Start with **BAG.03–06**. A verified wet lot moves the teaching risk from 1/50 to 2/51. The decision to spend two units on a question crosses the threshold 2/75. Deduplicating the lot matters because an extra observation would move the threshold calculation.
2. Follow **WATER.09–20**. A useful reply changes a later allocation only through eligible, bounded evidence. A better ranking can cost more. The two trails in [passage 02](../../docs/public/green-m2.24/history/02.md) both returned 12, at costs six and eight. **NAV.04** distinguishes the native score builder from the formula declared by the module.
3. Read **GT.02–11**, then **AIR.06–16**. Pareto efficiency, an agreed bargaining convention, a bound on unilateral gains and independent consent answer different questions. Positive rescaling can reverse the released gain-floor ranking at zero. The strict comparator is analytical.
4. Use **RISK.03–12** and **ASK.01–11** to separate a single costed inquiry from the clarification of an owner's objective. In the constructed 32-plan example a one-quarter tail weight saves 2.875 against one named plan and 2.05 against the best immediate option. The second crossing is a property of this example.
5. Follow **PAIR.01–05** for the interpretation study. Both routes scored 13 correct on 13 matched phrases on each endpoint. One of 14 pairs remained incomplete. Three roles interpreted a request in one study branch. They do not define a required recursion at every child node.
6. Follow **MESH**, **ROOT**, **LIMIT** and **FUNDS** through a missed reply. A held exposure and a spent cost each occupy the balance once. Reading history cannot renew a grant. Inspect **SHIP** before inferring what a clean installation can do.

## Interpret a record

A rule ID such as `WATER.13` has the same meaning in both files. Locate `records[id]`, follow `node`, then read XML `formula[@id]` in its entirety. A record may contain several equations or one protocol invariant. Examples are local to that record. Distinguish a release observation from an illustrative input that reproduces it.

| Status | Meaning |
|---|---|
| IMPLEMENTED | The pinned source defines the rule. Reachability depends on the stated profile. |
| VERIFIED | A published scoped observation supports the identified result. This does not certify every input or every branch. |
| PARTIAL | Evidence exists but a material comparison or inference remains open. |
| LIMITATION | A discrepancy, prerequisite or boundary affects what a reader can infer. |
| THEORETICAL | A derived comparison or numerical witness. No new runtime capability is implied. |

In the extended pair, each `code` or `evidence` entry indexes `sources`. XML uses space-separated IDs. A code reference can be an implementation, configuration or public checker. A theoretical record cites the basis of the derivation. A history reference can explain a limit without proving the formula. The SHA-256 fields cover the original file and the inclusive range of original lines with their line endings. Each range has GitHub and GitLab permalinks at commit `00dfe1963f0b43af90467b33aebbb2e01491dbb9`. Use the path and line numbers in a local checkout when a web viewer truncates a large file.

## Read the topology

The JSON contains 25 groups of formulas and 11 functional roles. Draw one `view` at a time. Arrows carry the value indicated by `kind` and `value`. Each points to a named rule. `all` supplies common relationships where applicable. The graph describes multiple documented profiles. A feedback edge crosses into another decision. The same-pass Work graph must be acyclic. Local checks on a grant do not transfer ownership across an edge.

| View | Follow | Boundary |
|---|---|---|
| Direct study | HOME → ORCH → ROOT → SCORE → PAIR | Interpretation plus a conditional next step only |
| Three-role study | HOME → ORCH → ARCH → CRIT → ROOT → SCORE → PAIR | The critic can stop the path |
| Water | Current sources and eligible history → rank → budget → Work → parent → later evidence | Eligibility and owner choice still apply |
| Recovery | Authorized status inquiry → original receipt → reconciliation | No second dispatch of the original action |
| Effect | Current owner decision and bound Root review → gate → receipt | Both checks required within the relevant adapter |

The named graph nodes aggregate formulas. The section `MORE` is a reading group for additional domain calculations. Use the rule IDs on edges for precise subjects. Application rows provide a navigation map. They carry no grade or promise of a preconfigured service. The 26 criteria use short descriptive labels grouped according to [the published scope](../../docs/public/green-m2.24/history/scope.md). The allocation of example references to each criterion is editorial. Consult the [release history](../../docs/public/green-m2.24/history/README.md) for the original claims.

## Version and verification

The frozen kernel's [document authority index](https://github.com/AAkhtanin/hedgehog-os/blob/800f38c3407b3f4ec93dc943c977ffeecb614881/specs/document_authority_index_v01.json#L632-L649) preserves the earlier appendix and manifest as historical references. This application companion changes neither the kernel nor its authority index. It does not assign MATH2_BASE. Local delivery and automated tests leave the independent human installation criterion open.

From this directory, Python 3.11 or later suffices. These commands use only the standard library. They do not invoke Green, access a model or contact a server.

```sh
python3 -ISB verify_reference.py
python3 -ISB check_examples.py
python3 -ISB verify_reference.py --repo ../..
python3 -ISB inventory.py ../.. .
```

The first two commands also work on a standalone copy of this directory. The third requires a local Git repository containing the pinned commit. The fourth requires its released source tree in the working directory. The authoritative editing inputs for this documentation are the extended pair. After a reviewed edit, `verify_reference.py --write` regenerates only the compact pair. Regenerate the index with `evidence_index.py --write` and the inventory with `inventory.py ../.. . --write`. Review the changed scope, arithmetic and links before making any claim about a new release.
