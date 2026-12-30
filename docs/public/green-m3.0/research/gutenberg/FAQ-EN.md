# Gutenberg · worked examples

## The problem

Green asked a model for a reusable packing function. After a restart the Mac used it for a different order without another model call. We checked every permitted input and obtained the same table from an independent calculation on a Dell running Ubuntu. [Study and limits](NOTE-EN.md) · [Run the checks](verify.py) · [XML](mathematical-appendix.xml) · [JSON](machine-manifest.json).

## Milestones

- **Program reuse.** A private Mac Home session produced one packing program. The two 8,000-row runs matched before and after restart. A deliberately wrong last-box rule failed on 466 inputs.
- **Independent calculation.** Dell produced the same 8,000 values in Python. The private Ubuntu training client separately demonstrated recovery with a receipt and an unresolved outcome without one.
- **Information needed for a decision.** At €1,530 a known run size resolves 136 out of 160 possible run sizes immediately. For the remaining 24, one yes/no threshold question is sufficient. See [the exact counts and assumptions](NOTE-EN.md).
- **Formal milestone.** A [Lean proof](lean/Gutenberg.lean) shows exactly when the eight-box rule works and what a correct answer must distinguish. Both toolchains recorded on the Dell rejected three deliberately false variations.

## FAQ

**Why can 96 kilograms correspond to two different decisions?** A ninth box triggers a surcharge. Weight alone can hide the tariff change.

**Does one answer guarantee privacy?** No. It can preserve more possible densities than the exact box count, but an exact budget verdict can also leave just one possibility. Several answers may reveal more than any individual one.

**Does Green place a real order?** This study uses an illustrative tariff and synthetic orders. A price verdict grants no spending authority.

**Did Linux run the generated program?** The Dell independently computed the numerical reference in Python. Its desktop trial covered the M9 training panel. The live generation and WebAssembly exams took place on the Mac.

**Can I use this in M3.0-rc2?** The original private candidate predates the live Gutenberg route. These results describe a separate experimental profile. The [Preview lesson](../../../../green-m3-preview1/README.md) lists the available controls.

**What happens one cent outside the interval?** At €1,529.99 the rule incorrectly accepts 139 books at 142 g/m². At €1,534.00 it incorrectly rejects 140 books at 130 g/m². Both orders need eight boxes. These are the only mismatches at the two immediately adjacent cent values in the finite grid.

**Does Lean prove the app keeps a secret?** No. It establishes a price decision rule under a specified tariff. An observer can sometimes infer a density even from a single correct answer. The counts measuring this effect were computed separately.
