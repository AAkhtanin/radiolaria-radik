# What can disappear while the score stays perfect?

A caller can still have a way to learn the outcome after losing one particular way to learn it. That distinction explains why two rejection policies both score eight out of eight in the Radik observer and still leave different information available.

This finite calculation uses the published [observer](https://github.com/AAkhtanin/radiolaria-radik/blob/b3476081ebdd37f828d91932563bd4bae4796095/docs/public/rattle-r6/finite/automata.json) and [comparison table](https://github.com/AAkhtanin/radiolaria-radik/blob/b3476081ebdd37f828d91932563bd4bae4796095/docs/public/rattle-r6/finite/projections.json). It covers three delivery profiles with pre-checked reply classes. It is a separate calculation from the Rattle experiments.

## Three possible replies

In the single-delivery profile, observer state 67 expects request 9001. The caller cannot close the case anymore. Can it still establish that the owner posted? Consider three alternatives from this same state.

| Reply | Signature tick | Full edge, with symbol ID | Full observation | 0101 | 0001 |
| --- | ---: | --- | --- | ---: | ---: |
| 9002, other | 20 | 67 → 67 via 126 | Still uncertain | 0 | 0 |
| 9001, own | 20 | 67 → 78 via 145 | Posted | 1 | 0 |
| 9001, own | 60 | 67 → 78 via 137 | Posted | 1 | 1 |

The side information on these three edges agrees. With 0001 the two tick-20 replies look identical. The tick-60 reply can still settle the question. That remaining possibility earns the same point as before.

The lost distinction has a concrete witness. After a tick-20 reply under 0001, worlds 165 and 411 can both remain possible. No state of the original single-delivery observer contained both.

## Counting retained opportunities

A four-digit code is the truth table of a function. The caller receives **one bit per rejected presentation** for this part of the observation. The four output bits in order are a for (20, other), b for (20, own), c for (60, other), d for (60, own). All other observations stay fixed.

Start with each of the eight original states where the posting count could be zero or one, a future observation can establish one, and closure is unreachable. Count a state only if **every corresponding projected prefix** still admits **some continuation** that establishes posting while closure remains unreachable. No delivery assumption is needed to count possibilities.

| Original states by profile | Count | Unrelated loop | Confirming alternatives | Condition |
| --- | ---: | --- | --- | --- |
| single/61, duplicate/61 | 2 | c | d | c ≠ d |
| single/65, duplicate/65, ordinal/43 | 3 | a | d | a ≠ d |
| single/67, duplicate/67, ordinal/45 | 3 | a | b or d | a ≠ b or a ≠ d |

Why do these local comparisons decide the entire future? The checker verifies three structural facts on the graph.

1. Each of the eight states u has exactly one distinct target v, where posting is known. Every other edge loops at u. All edges from v loop there with labels also available on loops at u.
2. Even with the constant rejection code 0000, every reachable set of original states containing u is either {u} or {u, v}. Every other one-bit projection refines that constant observation, so the same bound holds for all projected prefixes containing u.
3. The rejection edges at u share their side information. A confirming bit distinct from the unrelated loop can only lead to v. If all confirming bits equal the loop bit, the caller can observe any continuation while u remains possible. In either case closure stays unreachable.

Write [P] for 1 if P holds and 0 otherwise. Adding the three rows gives

**K = 2[c ≠ d] + 3[a ≠ d] + 3[(a ≠ b) ∨ (a ≠ d)].**

With binary outputs, K = 8 exactly when a = c and a ≠ d. The bit b is free. The four codes are 0001, 0101, 1010 and 1110.

## Preserving the full collection of possible-world sets

Keeping every point still permits merging the two tick-20 observations at state 67. To preserve the original collections one must also separate a from b. More generally, for every row above, merging an unrelated loop with a confirmation creates the union of the worlds at u and v. The checker verifies that each such union is absent from its original profile.

Conversely, across all three profiles, the only pairs of rejection edges from the same source with equal side information and **different** destinations have classes ab (5 pairs), ad (10), or cd (4). Separating these pairs keeps each destination unambiguous from the initial state onward. This leaves **0101 and 1010**, which differ only by exchanging the names of the two bit values.

Five pairs of edges of classes bd already share destinations. They collapse under both codes. The collection of possible-world sets in each profile is preserved even as the number of labelled edges falls from 1,614 to 1,609.

## Check it locally

Use Python 3.11 or later. Run from the finite directory containing automata.json and projections.json.

~~~sh
python3 -ISB check_retention.py
~~~

The checker verifies the observer fingerprint, constructs reachable sets of original states from each projected prefix, checks the local rules against global reachability, and compares each of the 16 results with the published table, including lost state IDs. The output column K counts retained original opportunities. The column learn counts all learning-only states of the new observer. The column delta sums the sizes of the symmetric differences of possible-world collections, separately by profile.

This analysis assumes the published finite graph and its classification of documents. It does not establish authentication from request numbers, eventual delivery, or a minimum encoding for arbitrary protocols.
