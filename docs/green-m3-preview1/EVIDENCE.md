# Evidence

Use [Milestones](MILESTONES.md) to jump to an entry. Each revision identifies its supporting reference snapshot. Prior reference entries retain the original rc2 scope. Historical checks describe earlier work. Home walkthroughs state what to look for in the candidate. The [local calculation](example.py) covers the price example and packing grid only. Private journals and identities are excluded. The 48 rc2 replay notes describe reference cases. This folder does not contain a runnable rc2 test suite. The manifest identifies the Mac candidate. The platform table records the two distinct builds.

[Mathematical appendix](MATHEMATICAL_APPENDIX.xml) | [Machine manifest](MACHINE_MANIFEST.json) | [Lesson](README.md)

## M0.BIND

**One saved result, one diagnostic** | Prior reference / IMPLEMENTED | A.1 estimate adapter

The estimate adapter invokes a local observer only on its first matching buyer, case and result sequence while the profile is current.

    observe => attached AND context=(buyer,case,sequence) AND records=[] AND profile_ok AND now<valid

**Preconditions**  The teaching harness supplies the observer and validated saved result. The destination, rates, currency, carton and version match.

**Counterexample**  Change the case while keeping the buyer and quantity. No comparison should run.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A second call with a previous observation records a restriction.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The expiry check precedes the observe call. The local table can already have been assembled. A diagnostic has no order authority.

## M0.PROJECTION

**Permission before projection** | Prior reference / VERIFIED | Print and seating study

The parent checks access and the complete scope before calling the adapter that emits local rows.

    emit => empty_log AND allow=true AND requested_scope=bound_scope AND type(revision)=int

**Preconditions**  An in-process adapter supplies the projections.

**Counterexample**  Change the revision or deny access. The adapter must remain unused.

**Evidence**  finite illustration. Only the first approved request for the bound revision is evaluated.

**Replay**  Use the rc2 reference case. Two deliveries to the same parent cause at most one adapter evaluation.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  This guard assumes trusted upstream binding.

## M1.CELL

**Sufficient information for a threshold** | Prior reference / VERIFIED | A.1 local observer

A threshold is decided exactly when every compatible complete row gives the same Boolean answer.

    C(v)={w : projection(w)=v}. L=min T(C(v)). H=max T(C(v)). yes iff H<=B. no iff L>B. ambiguous iff L<=B<H

**Preconditions**  All 8000 rows are verified and the projection profile matches.

**Counterexample**  At B=H a strict upper comparison would miss a valid yes.

**Evidence**  finite enumeration. 2504 nonconstant thresholds. Cartons alone 45, weight alone 2264, either alone 195.

**Replay**  Use the rc2 reference case. At n=30 the range is 33600 through 34700. A ceiling of 34100 is ambiguous from n alone.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  An incomplete table cannot support a definite answer.

## M1.COVER

**Verification of both endpoints** | Prior reference / IMPLEMENTED | A.1 local map

Every recorded cell has its claimed size, bounds all its rows and attains each endpoint.

    count(v)=|C(v)| AND all w in C(v) satisfy L(v)<=T(w)<=H(v) AND {L(v),H(v)} subset T(C(v))

**Preconditions**  Admitted identifiers occur once, and the ordered reference plans match.

**Counterexample**  Enlarging an upper endpoint by one may still bound every amount but fails attainment.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At a singleton amount both endpoints are attained by the same row.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  This tests the recorded finite domain only.

## M1.DOMAIN

**Exact packing domain** | Prior reference / IMPLEMENTED | A.1 finite packing

Every admitted copy count and paper density has one encoded stack plan in the reference enumeration.

    m=37422*g+1100000 tenths of a milligram. C=min(20,floor(116000000/m)). b=ceil(n/C). k=ceil((n*m+4000000*b)/10000000). t=1+((n-1) mod C). q=b-1. code=320*C+16*t+b

**Preconditions**  A.1 with 60 A4 sheets per copy, a 110 g cover, one upright stack per carton, 20 copies by height. Compare shipment tariff and stack code separately.

**Counterexample**  Changing the assumed capacity without updating the profile must fail the reference check.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. n=139 and g=130 give C=19, q=7, t=6 and code=6184.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  This encoding is specific to the fixed packing profile.

## M1.TARIFF

**Inclusive amount test** | Prior reference / VERIFIED | A.1 budget comparison

The supplement starts at the ninth box. Gross mass is rounded up once for the shipment.

    T(n,b,k)=1000*n+700+500*b+100*k+23300*[b>8]. fits=(T<=B)

**Preconditions**  The supplied b and k are for the same shipment. The fixed surcharge of later experiments is zero.

**Counterexample**  Applying the extra 23300 at exactly eight boxes changes the answer incorrectly.

**Evidence**  finite illustration. 8,000 packing rows checked. For 139 copies at 130 g/m2, 8 boxes and 87 started kg cost 152400 cents.

**Replay**  Use the rc2 reference case. 139 copies, 8 boxes and 87 started kg cost 152400 cents. A limit of 153000 leaves 600 cents.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  This calculation carries no permission to spend.

## M2.BAG

**Integer lifts with fixed margins** | Prior reference / IMPLEMENTED | Finite counted relations

Counted projections must admit a common table of nonnegative integer multiplicities. Two or more solutions form one reported class.

    sum_{x in J with projection_i(x)=r} z(x)=m_i(r). z(x) in N including 0. reported=min(2,number of feasible z)

**Preconditions**  Counted inputs agree on shared margins. Inconsistent margins already imply zero solutions.

**Counterexample**  Matching totals alone do not guarantee a feasible joint table.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Two binary one-column margins each equal to (1,1) allow both diagonal and off-diagonal unit tables.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Over 128 supported cells or a depleted work allowance yields unknown.

## M2.JOIN

**Existence, coverage and uniqueness** | Prior reference / VERIFIED | Finite set relations

Every exact realization is a subset of the natural join. The join itself is exact only when every supplied row extends. Uniqueness then requires each joint tuple to be indispensable.

    J=join_i R_i. s_i(r)=|{x in J : projection_i(x)=r}|. exists=(|J|>0). covered=all s_i(r)>0. unique=covered AND every x in J has some i with s_i(projection_i(x))=1

**Preconditions**  The supplied relations are complete projections with set semantics.

**Counterexample**  A nonempty join can still omit a supplied row. Testing size alone is insufficient.

**Evidence**  finite illustration. All three column comparisons agree, but no triple satisfies all relations.

**Replay**  Use the rc2 reference case. For binary AB and BC equality and AC inequality, all shared columns agree but J is empty.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The empty set can be a unique exact realization without an existing tuple when every input is empty.

## M2.KEY

**Delivery versus multiplicity** | Prior reference / IMPLEMENTED | Print and seating study

The receiver counts identical redelivery once and rejects conflicting values under a single local row key.

    id=(edge,source,key). rows(id)=1 for matching repeats. unequal values for one id => unknown

**Preconditions**  Roles, units and release flags pass validation before row use.

**Counterexample**  Reusing one identifier with changed contents must stop the report.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Two independent row identifiers for the same value give multiplicity two under bag semantics.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Set projection collapses equal values even across different sources.

## M2.TREE

**Counting extensions without listing the product** | Prior reference / IMPLEMENTED | Finite join trees

Separator messages count the ways each local row can be extended through the other branches.

    m(i,j,s)=sum over r in R_i with r|ij=s of product over k in N(i) except j of m(k,i,r|ki). support_i(r)=product over k in N(i) of m(k,i,r|ki)

**Preconditions**  The graph is a tree and nodes containing each column form a connected subtree. The empty product is one.

**Counterexample**  Disconnecting the nodes of a repeated column violates the running intersection check.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Two compatible rows on one independent branch and three on another give six extensions of the central row.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Cyclic schemas require a different computation.

## M3.CHOICE

**Conditional first question** | Prior reference / VERIFIED | A.1 finite conditional budget

Each legal first question is charged on all compatible rows. Only its mixed answer classes need the other question.

    N=|R|. E_i=sum of sizes of mixed classes under field i. mean_i=c_i+c_j*E_i/N. worst_i=c_i+c_j*[E_i>0]. mean mode minimizes (N*mean_i,worst_i,i). minimax minimizes (worst_i,N*mean_i,i).

**Preconditions**  Use all density rows with equal weight. Mixed classes require permission for both fields. Worst fee must fit the remaining allowance.

**Counterexample**  The cheapest first question can need a second field on most answers.

**Evidence**  finite illustration. 30 copies, equal density weights. Ask started kg at 34099 cents and boxes at 34100.

**Replay**  Use the rc2 reference case. For 30 copies and fees (1,5), allowance 6, mean mode asks k at 34099 cents and b at 34100.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No response probabilities or charges for wall time enter this score.

## M3.HITTING

**Minimal sufficient field sets** | Prior reference / VERIFIED | Three-bit selector control

Every pair of worlds with opposite labels must differ in at least one visible field.

    D(i,j)=(i XOR j) AND allowed. S sufficient iff S intersects every D(i,j) with label(i)=0 and label(j)=1. Keep inclusion-minimal S.

**Preconditions**  Only allowed bits may be selected.

**Counterexample**  If the only difference is forbidden there is no sufficient subset.

**Evidence**  finite enumeration. 2504 nonconstant thresholds. Cartons alone 45, weight alone 2264, either alone 195.

**Replay**  Use the rc2 reference case. Labels 0 and 1 only at indices 0 and 3 admit either mask 1 or mask 2 alone when all bits are allowed.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Static sufficiency does not determine the least expensive adaptive strategy.

## M3.WORK

**Choice versus observation** | Prior reference / IMPLEMENTED | A.1 teaching budget handler

The selective branch can stop or request one field. The other modes group all missing fields, including when the observer proposes stopping.

    missing={b,k} minus visible. control_work=missing. select_work={i} for a chosen field i, otherwise empty. spent_next=spent+cost(fields)

**Preconditions**  The request must still be live, allowed and affordable.

**Counterexample**  Observer failure must preserve the fixed field list.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. When n alone implies yes, a selective decision asks nothing while the fixed route can still request b and k together.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A grouped read is one request for two fields. This is a local teaching path.

## M4.CELL

**Cache the range, reconsider the goal** | Prior reference / VERIFIED | A.1 continuation

Only successfully computed endpoint pairs are kept under the physical inputs and specific evidence. The ceiling is applied again.

    cache_key=H(grid,physical(grant),search,{key:H(fact) for visible keys}). cache_value=(L,H_max)

**Preconditions**  The local saved range must have the expected key and pass the owner check. Reuse across revisions requires memo enabled.

**Counterexample**  Losing b must change the key even when the copy count stays unchanged.

**Evidence**  finite illustration. With two boxes, 34100 cents suffices. Withdrawing that fact reopens the question.

**Replay**  Use the rc2 reference case. For n=30 and b=2 the interval [33600,34100] answers yes at 34100 but still needs information at 34099.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A cache hit is neither a new grant nor a reset of prior expense.

## M4.CONFLICT

**Separate inconsistency from exhausted search** | Prior reference / IMPLEMENTED | A.1 consistency

An admitted partial assignment must extend to at least one physical row. An exhausted test cannot justify calling the assignment impossible.

    R(F)={w in R_n : all supplied coordinates match F}. checked AND R(F)=empty => conflict. unfinished => search.

**Preconditions**  Only currently usable facts enter this physical query.

**Counterexample**  Do not convert an exhausted search into a definite no.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At n=30, b=3 and k=19 each occur separately but never together. Removing the stale b allows k=19.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  An empty cell remains empty under additional restrictions on the same domain. A changed physical revision or removal of a premise needs a fresh test.

## M4.ELIGIBLE

**When an observation survives revision** | Prior reference / IMPLEMENTED | A.1 memory

The field value must have the right physical context and unit and remain valid by both time and revision.

    eligible iff valid(g) AND context(f)=physical(g) AND key and unit match AND value(f) is an integer in [1,1920] AND issued(f)<=now<until(f) AND epoch(f)<=epoch(g)<lease(f)

**Preconditions**  Prior recovery separately checks reuse permission, the source and a strictly earlier epoch. The current context includes the stock revision.

**Counterexample**  At the lease endpoint equality already rules out use.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Changing only a ceiling need not change the stock. Changing the stock invalidates a previous measurement even at the same weight.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  An eligible observation gives no independent permission to ask again.

## M4.FUTURES

**Equivalence under permitted continuations** | Prior reference / IMPLEMENTED | Finite continuation experiment

States can share a class only if their present outputs and every permitted continuation agree in the specified observation model.

    P0=labels(observation). Pnext(s)=label(P(s),[(out(s,a),P(next(s,a))) or disabled for each a]).

**Preconditions**  Deterministic labelled transitions and a fixed observer. Disabled events have their own marker.

**Counterexample**  Current-output equality alone can merge distinct futures.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Two identical current answers must split if one next check can ask a question and the other cannot.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Adding new observable events or a new audience can invalidate an earlier equivalence.

## M4.SURCHARGE

**Fixed surcharge and residual ceiling** | Prior reference / IMPLEMENTED | A.1 memory with fixed surcharge

After a compatible interval is established, translate the amount threshold by the fixed surcharge.

    B_eff=B-extra. yes iff H<=B_eff. no iff L>B_eff. otherwise the answer depends on the remaining rows.

**Preconditions**  The surcharge is fixed independently of the physical packing. All base prices are positive.

**Counterexample**  A contradictory physical pair must still stop before the zero-budget shortcut.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. When extra=B, even the cheapest positive order exceeds the ceiling.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The fixed and observation routes can acquire more data for comparison.

## M5.ATTEMPT

**Unresolved attempts retain their charge** | Prior reference / VERIFIED | MultiRoot teaching buyer

A buyer cannot start another question when its ledger still lacks evidence on an earlier attempt.

    pending=count(attempts)-count(non_null_evidence). enqueue requires pending=0 AND field in allow AND sum(charges)+fee(field)<=cap

**Preconditions**  The buyer also verifies the current grant and send right inside its local transaction.

**Counterexample**  Treating absent evidence as a negative reply could authorize an extra request.

**Evidence**  finite illustration. One pending unit blocks a second request costing five even under a six-unit cap.

**Replay**  Use the rc2 reference case. A pending charge of 1 under cap 6 blocks a new charge of 5 even though the total would fit.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The local ledger records an attempt. It cannot establish remote execution by itself.

## M5.COMMON

**A common question tree for adjacent ceilings** | Prior reference / IMPLEMENTED | Two-owner A.1 policy

Paired policies stop together or ask the same permitted field for every possible answer. Padding a determined case is disallowed.

    Pair=(T-1,T). Both decided => (0,0,stop). Exactly one decided => infeasible. Otherwise minimize (c_f*N+sum_g total_g,c_f+max_g worst_g,f) over feasible common fields.

**Preconditions**  Nonempty compatible rows, immediate stopping, allowed fields, c_b=1 and c_k=5 with enough allowance in the example. The recurrence charges each density row once per ceiling.

**Counterexample**  If only one threshold is resolved, asking a filler question violates immediate stopping.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. For n=30 and T=34100, the common k policy costs 250 per 50-row population. The two-ceiling total is 500 versus 250+50=300 ordinarily.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Identical field sequences protect only the specified paired observation. Answers, time and other prior knowledge can matter.

## M5.SAVE

**Separate receipt from authority to close** | Prior reference / IMPLEMENTED | MultiRoot teaching buyer

When a new decision is definite, losing the right to save leaves the case revoked without issuing a completion boundary.

    step in {yes,no} AND save=false => close(revoked), no new completion marker

**Preconditions**  The owner checks the case and evaluates available evidence before finalization.

**Counterexample**  A definite price answer alone cannot authorize saving.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A valid reply may remain chargeable after finalization rights are withdrawn.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Previous acknowledgments of already closed cases use a separate path.

## M5.STOCK

**Capacity is per resource owner** | Prior reference / IMPLEMENTED | Reduced stock trace check

A two-portion stock can satisfy one two-portion reservation. Duplicate order identifiers are excluded from the owner ledger.

    held_j=sum_{i<=j} 2*[result_i=RESERVED]. free_j=2-held_j. 0<=held_j<=2.

**Preconditions**  Initial stock is two portions, identifiers are distinct and this exercise has no release events.

**Counterexample**  Counting both buyers as successful on one owner exceeds capacity.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Two competing buyers of the same stock have at most one reservation. Two independent stocks can each serve one.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The reduced trace checker does not establish general distributed serializability.

## M6.AVF

**Advisory ranking after eligibility** | Prior reference / IMPLEMENTED | M6 AVF reference

Rank eligible question groups by their best losses. A masked candidate with displayed score zero cannot win or confer permission.

    v_q=min_policy loss(q,policy). s_q=2^(-number of distinct v strictly below v_q) for eligible q

**Preconditions**  This ranking fixture includes one expired reuse candidate

**Counterexample**  Unmasking the expired candidate contradicts the reference ordering even if its score stays zero.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Three distinct eligible losses give scores 1, 1/2 and 1/4. Expired reuse is masked with score zero.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  This is the checked AVF projection for this experiment. No generic score calibration or permission follows.

## M6.FEEDBACK

**One retained packaging observation** | Prior reference / IMPLEMENTED | M6 separate packaging experiment

An admitted earlier wet report changes the next decision under a fixed illustrative update rule.

    p=(1+n)/(50+n). Direct=365+135p. Inspect=367+60p. Fallback=425

**Preconditions**  One linked observation, no other changed terms, inspection costs 2

**Counterexample**  Do not count an unbound historical item or count one receipt twice.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At n=0 direct minus inspection is -1/2. At n=1 it is 16/17 and inspection wins.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A controlled dependency on history does not establish empirical causation or enter the Home market menu.

## M6.G4

**Negotiated leader with a floor** | Prior reference / VERIFIED | M6 and M7 finite market reference

G4 retains all highest products on the eligible Pareto front. Gains of zero and one have identical multiplicative weight.

    G4(a)=product_i max(1,g_i(a)). Leaders=argmax over eligible nondominated a

**Preconditions**  Individually rational deals and a fixed teaching unit

**Counterexample**  Scores for gain pairs (2,6) and (3,4) tie. Display order cannot authorize one.

**Evidence**  finite illustration. Rye+Y scores 330000. Equal products of 12 retain both leaders in a tie.

**Replay**  Use the rc2 reference case. Rye+Y has gains 110, 50 and 60 for participants and zero for the other roles. Its score is 330000.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  An advisory rule with a floor depends on gain scale. It grants no authority.

## M6.PARETO

**Feasible deals and Pareto order** | Prior reference / IMPLEMENTED | M6 arithmetic reproduced by M7 finite reference

Remove any individually rational deal that another eligible deal improves for one role without hurting any role.

    Use fixed role order (Buyer,Rye,Oak,Y,X). g_Buyer=V-p-f, g_chosen_mill=p-c, g_chosen_bank=f-e, all unused roles have gain 0. a dominates b iff g(a)≥g(b) componentwise and g(a)≠g(b).

**Preconditions**  Ready visible posted offers, compatibility, search plus price plus fee within budget, gains nonnegative

**Counterexample**  Two different deals with equal gain vectors do not dominate each other.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. With X fee 5 and Oak price 425, buyer gain is 120. Buyer utility is 117 after search cost 3.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Search is also paid outside the agreement. This reference applies only to the posted menu.

## M6.POLICY

**Price of a contingent question** | Prior reference / IMPLEMENTED | M6 risk laboratory, J only in the admitted Home example

Choose a complete contingent policy before the signal and include the inquiry fee once in each realized loss.

    L=loss(state,action(signal))+fee. P(L)=(1-p)P(L given favorable)+p P(L given adverse)

**Preconditions**  X cannot serve Rye. Y costs 75. One optional signal and prescribed late fallback. Processor ALERT excludes Oak+X. The example uses the fixed teaching likelihoods and a late penalty of 25.

**Counterexample**  Adding Oak+X after processor ALERT changes the admissible policy count.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At p=1/20 and X fee 5 the mean criterion chooses Oak+X directly. J buys the processor signal for 2 and recommends Rye+Y on ALERT.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A positive compatibility fact is outside this fallback contract. No posting occurs.

## M6.RISK

**Upper-tail decision loss** | Prior reference / IMPLEMENTED | M6 rational risk reference

The risk criterion combines average loss with the average of the upper loss tail. An atom on the boundary contributes only the required mass.

    E=sum_x p_x x. C_a=min_t[t+sum_x p_x max(0,x-t)/(1-a)]. J=E+w(C_a-E)

**Preconditions**  Normalized rational masses, probabilities hypothetical

**Counterexample**  Taking the full worst atom as the whole tail gives 100 and fails the split-tail identity.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. Loss 0 with mass 19/20 and 100 with mass 1/20 gives E=5, C=50, J=65/4.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No probability calibration or realized performance claim.

## M6.STABLE

**Unilateral deviations and partial evidence** | Prior reference / IMPLEMENTED | M6 Strong GT finite reference

One profitable deviation disproves stability. Missing alternatives prevent a positive certificate unless the relevant comparison is complete.

    d_i=max(0,max_a[u_i(a,s_-i)-u_i(s)]). Stable iff all d_i=0 and coverage is complete

**Preconditions**  Finite two-player reference with two moves each

**Counterexample**  Omit a deviation from DD and expect UNESTABLISHED.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. In the displayed dilemma DD is stable with payoffs (1,1), although CC yields (3,3).

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No coalition or mixed-strategy claim.

## M6.SUPPORT

**Classifying choices across admissible markets** | Prior reference / IMPLEMENTED | M6 local teaching component

A claim about every completion requires the intersection of its outcomes.

    N=intersection_w A(w), P=union_w A(w), I=U minus P

**Preconditions**  One unobserved coverage field, Boolean evidence, completed join

**Counterexample**  Opposite Boolean facts imply CONFLICT, never vacuous certainty.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At fee 5 the G4 leader is Rye+Y for either answer, but the first-choice mill depends on coverage.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No classification on an incomplete join.

## M7.BOUNDARY

**Two switches in the G4 question** | Prior reference / VERIFIED | M7 laboratory sweep and restricted Home illustration

In the fixed fee sweep the presence of Rye+X changes the negotiated winner only inside an integer interval.

    S_X=50*(185-f)*max(1,f-2), S_Y=330000. S_X>S_Y iff 52<=f<=135 for integer X fees 2 through 180 and compatible Rye.

**Preconditions**  Posted base menu with Y fee 75 and search 3. Oak+Y scores 225000. Oak+X scores 75*(125-f)*max(1,f-2) when eligible, with f<=122. Both fall below Rye+Y.

**Counterexample**  A monotone ask-above-51 rule incorrectly asks at 136.

**Evidence**  local component replay. Two received coverage states across 179 integer fees. The calculation requests coverage on 84 fees from 52 through 135 inclusive. Home checked 51 and 52 on one fresh installation, not 135 or 136.

**Replay**  Use the rc2 reference case. Scores at 51,52,135,136 are 328300,332500,332500,328300 for Rye+X. Coverage matters at 84 of 179 fees.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Only 51 and 52 of these four boundary points are Home inputs. The upper switch is a laboratory result.

## M7.COST

**Cost counters from paired runs** | Prior reference / VERIFIED | M7 archived comparison, checked again in M9

Count Work programs, native attempts and paid inquiries separately. The active mode reduced the first two counts while keeping all fourteen paid inquiries.

    reduction=100(A-C)/A. Confirmed cases plus pending cases equal issued cases

**Preconditions**  Archived M7 comparison, billing simulated with teaching units

**Counterexample**  Treating all 12 issuer records as 12 buyer confirmations overstates confirmed cases.

**Evidence**  local component replay. Control and active used 105 and 74 programs, 276 and 214 native attempts, 14 and 14 paid teaching sends. Each mode retained five pending attempts.

**Replay**  Use the rc2 reference case. Control A and observation B each used 105 programs and 276 native attempts. Active C used 74 and 214, down 29.52 and 22.46 percent respectively. Each arm sent 14 paid inquiries and closed with 9 confirmed and 5 unresolved cases holding 10 units.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Zero reduction in paid sends. No measured provider cost or fresh installer speedup follows.

## M7.LEDGER

**Pending and confirmed accounting** | Prior reference / IMPLEMENTED | M7 buyer accounting

A local inquiry allocates units once, and observation moves the same allocation from pending to confirmed.

    A=H+C=sum_i cost_i≤2. H sums pending rows, C sums observed rows

**Preconditions**  Coverage cost 0 and processor cost 2

**Counterexample**  Two entries for one field fail the uniqueness check even if one costs zero.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A lost processor answer gives H=2,C=0. A valid original gives H=0,C=2.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The bound is per case. An unresolved outcome does not imply a refund.

## M7.MEMORY

**Scope of a saved response** | Prior reference / IMPLEMENTED | M7 local evidence linkage

A previous coverage fact can be reused only after its request and evidence match the current grant and stored attempt.

    reuse requires observed row AND equal case, version, grant, ticket, request reference and expiry AND enabled reuse

**Preconditions**  Existing valid permission, domain and local terms

**Counterexample**  A mismatched version invalidates reuse even when the Boolean value is unchanged.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A change of goal can reuse the coverage bit while recomputing the new decision.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A retained price or previous processor signal cannot replace the new market terms.

## M7.OBJECTIVE

**The goal determines the useful question** | Prior reference / IMPLEMENTED | M7 single-field selector

A shared minimizer suffices for one minimum. All minimizers and G4 require the same complete leader set across worlds.

    ASK(one) iff intersection W_b is empty. ASK(all or G4) iff intersection W_b differs from union W_b

**Preconditions**  Two mills and two banks, one possible missing fact

**Counterexample**  Returning only Rye+Y for ALL loses an equal winner in one completion.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. At fee 75 the minimum is 443. Rye+Y always wins and Rye+X joins the tie only with coverage. ONE can skip the question. ALL needs the fact.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A sufficient answer does not authorize dispatch. In the one-minimum tie at 75, the active mode changed the single recommendation from Rye+X to Rye+Y while preserving optimality.

## M7.PLAN

**From decision to a Work program** | Prior reference / IMPLEMENTED | M7 integrated local buyer

Active selection queries coverage only when needed for the answer or required by the separate risk contract. A full planning Work still runs.

    need=selector.need OR goal=risk. Planning input=market with admitted bit when needed, otherwise partial market

**Preconditions**  Current terms, active mode, separately checked evidence

**Counterexample**  Treating risk as only a price comparison can omit a required fact.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. G4 at 51 can skip coverage. At 52 an initial plan needs it, while a subsequent permitted use can reuse it.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A skipped question does not imply a saved paid request or fewer remote model calls.

## M7.RECOVER

**One status query for an unknown result** | Prior reference / IMPLEMENTED | M7 local status path

Only an unresolved case with current read permission and no prior query can begin a status read. The recorded query precedes exchange.

    can_query=UNKNOWN AND read_allowed AND query_count=0

**Preconditions**  Existing issued operation and valid underlying terms

**Counterexample**  A status read cannot create another paid attempt.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. An empty first read leaves the operation unresolved. A second request reaches EXHAUSTED in this handler.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No guarantee that a missing answer eventually becomes available.

## M8.ADAPTER

**Single-field deployment adapter** | Prior reference / IMPLEMENTED | M8 adapter used by local Home

The market supplies a verified coverage bit or both completions. It uses the finite selector at zero fee for this one field.

    rows={(b,leaders_b)}. price=[0], allowance=0. ONE only for price_one, otherwise ALL

**Preconditions**  Two named mills and banks, visible and ready with only one possible unknown

**Counterexample**  Reject incomplete coverage instead of reporting a guaranteed winner.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A free question may still be required on a fresh case even with zero inquiry budget.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  The price of this field is separate from the two-unit processor signal.

## M8.ADAPTIVE

**Worst-case price of an adaptive question** | Prior reference / VERIFIED | M8 adaptive selector

Each useful field partitions the remaining rows. Prefer the least worst-case total price, then the cheapest first question, then the lowest index.

    V(C)=0 if resolved. Otherwise V(C)=min_j [p_j+max_v V(C restricted to j=v)] over available splits with every child solvable. No such split gives UNRESOLVED. Among ties minimize (p_j,j).

**Preconditions**  Complete relation, finite approved prices, unknown rows remain possible

**Counterexample**  A field with even one unresolved child cannot guarantee a complete response.

**Evidence**  finite enumeration. Exact selector on 16 rows reaches paths acd and ae at costs 3 and 4.

**Replay**  Use the rc2 reference case. An exact reading and a sufficient band both costing 1 tie on price. With equal first prices the lower index wins.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No depth or disclosure objective appears in this tie order. In the 16-row constrained example, the selector reaches depth 3 at worst cost 4. Another tree attains depth 2 at the same cost.

## M8.BOUNDS

**Abstention and search limits** | Prior reference / IMPLEMENTED | M8 finite selector

State exhaustion, missing information, conflict and a known price above allowance have distinct outcomes.

    rows≤128, fields≤8, winners per row≤32, visited cells≤8192. LIMIT iff computed finite V exceeds allowance

**Preconditions**  Well-typed input, complete flag reflects caller evidence

**Counterexample**  Treating a truncated search as evidence that no solution exists confuses distinct states.

**Evidence**  source inspection. The underlying source was inspected privately. This entry gives the reference revision only. The mathematical statement is scoped to the recorded assumptions.

**Replay**  Use the rc2 reference case. A one-bit split costing 1 with budget 0 yields LIMIT if the search completes. A zero search cap instead yields INCOMPLETE on a nonempty relation.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Invalid schemas can raise validation errors. No action authority is emitted.

## M8.CELL

**A common winner over the full cell** | Prior reference / VERIFIED | M8 finite selector

ONE needs a common winner across every consistent row. ALL needs equality of the entire winner sets.

    ONE: intersection_i W_i is nonempty. ALL: every W_i=W_1. Every W_i empty implies NO_ACTION first

**Preconditions**  Complete relation, empty set represents refusal

**Counterexample**  A pairwise overlap test would accept this three-row cell incorrectly.

**Evidence**  finite illustration. All pairs overlap, yet there is no winner common to all three worlds.

**Replay**  Use the rc2 reference case. AB, BC and AC have pairwise overlap but no common winner. ONE remains OPEN.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  An empty input relation yields CONFLICT separately.

## M8.DISCLOSURE

**What a sequence reveals** | Prior reference / PARTIAL | M8 synthetic replay on the packaged selector

The same final action can cover several worlds distinguished by a complete sequence of permitted answers.

    U(f)=count of nonempty classes of f having exactly one member

**Preconditions**  Fixed public geometry and deterministic selector, observed answers available

**Counterexample**  Equating price with disclosure predicts identical class sizes in the two threshold experiments.

**Evidence**  local component replay. In a 12-position synthetic example, output alone distinguished 4 singletons and the sequence distinguished 9. An equal-price example left 1 or 32 raw possibilities.

**Replay**  Use the rc2 reference case. Final answers give 4 singleton classes. Complete paths give 9. Separately, equal-price threshold fields can leave either 1 or 32 readings per class.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Both profiles are outside the ordinary training menu. This measures class sizes, not an empirical privacy probability.

## M8.MINIMAL

**Static sufficient field sets** | Prior reference / VERIFIED | M8 static reference

A field set suffices when every cell induced by its values already has a valid answer under the requested mode.

    valid(S) iff every cell of projection_S is resolved. Keep S iff valid(S) and no proper subset is valid

**Preconditions**  Checked complete relation and at most eight fields

**Counterexample**  A forbidden field cannot belong to a returned mask.

**Evidence**  finite enumeration. 2504 nonconstant thresholds. Cartons alone 45, weight alone 2264, either alone 195.

**Replay**  Use the rc2 reference case. For two different unique winners separated by one permitted bit the only minimal mask is 1.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Minimal by inclusion does not imply minimum price or adaptive optimality.

## M9.EXPIRY

**A receipt survives the right boundary** | Prior reference / VERIFIED | M9 rc2 local history

When a verified receipt has settled and a parent calculation is unfinished, the remaining permission determines whether it can be used locally.

    T=issued+518400. For an otherwise valid pending use, now<T permits local completion and now≥T projects HISTORICAL with no advice

**Preconditions**  Current clock and consistent case, operation, work, head and receipt

**Counterexample**  A fresh payment or a new external status read for this settled case would violate the recovery rule.

**Evidence**  installed Home. At minus one second local completion succeeded. At zero and plus one the receipt was historical. All six direct and switch trials kept two settled units, one simulated send and zero reads.

**Replay**  Use the rc2 reference case. At T-1 completion is possible once. At T and T+1 the display retains 2 settled and 0 held, with no current winner.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  A completed calculation that later expires is a separate EXPIRED path. No clock rollback guarantee.

## M9.GATE

**Explicit Home admission** | Prior reference / VERIFIED | M9 Home training panel

A new market is off. An initial view offers only activation. Planning accepts a closed list of fees and goals.

    f in {5,51,52,75}. goal in {g4,price_one,price_all,risk}. risk implies f=5

**Preconditions**  Current panel stamp for state-changing commands, exact field schema

**Counterexample**  136 is outside this menu even though the separate reference evaluates it.

**Evidence**  installed Home. From a fresh off state, 51 skipped and 52 asked. A quote profile was refused before reaching the market selector.

**Replay**  Use the rc2 reference case. A fresh G4 plan can skip coverage at 5 and 51, and needs it at 52 and 75. The fee 75 also gives the minimum-price tie when X serves Rye.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Only market.single_coverage.v1 under the local teaching handler. No evidence of model transport.

## M9.ISSUE

**Approval binds one local inquiry** | Prior reference / VERIFIED | M9 local buyer

Before handing off the request, the buyer commits a unique pending attempt and records that the permission was used.

    amount=2 AND approved AND permit=scope AND at≤now<until AND no existing processor attempt for this case

**Preconditions**  The exact approved plan and current grant are rechecked in the local transaction

**Counterexample**  After a plan revision, an earlier authorization cannot authorize the revised proposal.

**Evidence**  installed Home. In the approved local risk scenario one authorization led to one simulated transmission. No purchase or live request.

**Replay**  Use the rc2 reference case. An interrupted exchange can leave a pending amount even though no final advice was produced.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  No general distributed transaction guarantee. No provider or money moves.

## M9.RETAIN

**Retention on explicit case switch** | Prior reference / VERIFIED | M9 rc2 local history

A verified historical summary or an interrupted free observation can survive the case switch in the buyer control record.

    Retain the last projected row on a case switch only for HISTORICAL or a matching interrupted free question, with case, event, status, receipt and paid amount matching the old state and held=0.

**Preconditions**  Settled historical case or matching interrupted free request

**Counterexample**  A different receipt reference fails the retention check.

**Evidence**  installed Home. After a case switch and reopen the original receipt remained in the history window. Both tested interrupted free requests remained visible.

**Replay**  Use the rc2 reference case. An old settled receipt remains visible after a new plan and restart within the history window.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Display retention is bounded. The record gives no authority to reuse expired advice.

## M9.UNKNOWN

**No inference from silence** | Prior reference / VERIFIED | M9 local buyer projection

An operation without an observed receipt retains its full reservation. A new case is blocked while the result is unknown.

    UNKNOWN implies held=2 and paid=0. Status requires an enabled live case, read permission and no prior query

**Preconditions**  One original processor request and a valid pending record

**Counterexample**  Absence of a status record cannot authorize another issue.

**Evidence**  installed Home. One read restored a lost original. An empty read left two units held. Expired unanswered cases retained two units with zero status reads.

**Replay**  Use the rc2 reference case. An empty read leaves two units held. Expiry before any read leaves the count at zero.

**Revision**  9accd8836f8a123869fb264a102d27665a470ffd

**Limit**  Turning the panel off preserves the obligation. Eventual recovery is not guaranteed.

## ZH1-01

**Printing offers** | Historical Home and grid | Two offers, two objectives

At 146600 cents B can be named. Listing every winner requires checking whether A ties. The Mac recorded one live P01 and seven local decisions. The curator records eight separate local Ubuntu decisions.

    Reducing the cap from 152000 to 151999 cents preserves 8000 ASK outcomes at each cap.

**Preconditions**  Keep the price grid and alternatives fixed.

**Counterexample**  One single-answer case changes from KNOWN to ASK. One full-list case changes from ASK to NO_ACTION.

**Evidence**  Eight Mac rows and the separate 40004-comparison budget sweep.

**Replay**  Compare both objectives row by row for each cap and each possible price.

**Revision**  241333927b220c32a4fb5ac000706c9e9ed7ed82

**Limit**  Historical Ubuntu count by report. A matching total can hide different cases.

## ZH2-01

**Gutenberg packing** | Historical generation and finite calculation | 160 run sizes by 50 densities

One of three model responses generated 505 bytes of WebAssembly text. The 115-byte module covered 8000 inputs in the historical experiment.

    m=60*210*297*g+110000000 micrograms. c=min(20,floor(11600000000/m)). b=ceil(n/c). t=1+(n-1) mod c. kg=ceil((n*m+400000000*b)/1000000000).

**Preconditions**  Integer copies n=1..160. Paper g=130..179 g/m^2. Uniform stacks.

**Counterexample**  Using n mod c as the last box count makes a full final box look empty in 466 cases.

**Evidence**  Mac Home experiment and separate Ubuntu calculation recorded in the Gutenberg note.

**Replay**  Run example.py and compare t to the remainder for each pair.

**Revision**  4a25c732ac18d0ba8d974e3b94b12a79b58de0a1

**Limit**  Python repeats the arithmetic only. No model, compiler or generated module is invoked here.

## ZH2-02

**The eight-box question** | Prior Lean proof | Synthetic tariff A.1 in whole euros at a cap of 1530

The quote fits for 1 to 115 copies and fails for 140 to 160. Between 116 and 139 ask whether eight boxes suffice.

    P=10*n+7+5*b+kg+233*[b>8]. P<=1530 iff n<=115 or (116<=n<=139 and b<=8).

**Preconditions**  Same packing assumptions as ZH2-01.

**Counterexample**  119 copies at 96 billable kilograms can cost 1333 or 1571 euros. At 120 copies weight alone settles affordability.

**Evidence**  Historical Lean proof of the threshold rule. Weight examples are finite checks.

**Replay**  Run example.py and group each run size by kilogram count. Compare affordability within groups.

**Revision**  4a25c732ac18d0ba8d974e3b94b12a79b58de0a1

**Limit**  The proof covers the mathematical rule. Equivalence to the generated module remains outside its scope.

## ZH2-03

**Disclosure by answer** | Finite comparison | 1200 middle-band inputs

The binary reply leaves more possible densities on 992 inputs and the same number on 208.

    Compare count(g with identical b<=8 answer) to count(g with identical b).

**Preconditions**  Fixed known run size. Density is the only hidden field.

**Counterexample**  A binary reply can still leave exactly as few candidates as the box count.

**Evidence**  Gutenberg answer partitions.

**Replay**  Run example.py and count candidates separately per n.

**Revision**  4a25c732ac18d0ba8d974e3b94b12a79b58de0a1

**Limit**  Counts measure possibilities under a fixed prior set. They do not measure secrecy.

## ZH2-04

**Changing the budget** | Finite comparison | Distinct adjacent price cuts per run size

Of 2504 nonconstant cuts, 45 admit only a box threshold, 2264 only a weight threshold and 195 both.

    At the last affordable density, either b or kg or both increase on the next row.

**Preconditions**  Use monotone packing and tariff A.1.

**Counterexample**  One fixed field cannot settle every cut.

**Evidence**  Gutenberg boundary enumeration.

**Replay**  Run example.py and tally changed coordinates at each adjacent price rise.

**Revision**  4a25c732ac18d0ba8d974e3b94b12a79b58de0a1

**Limit**  Threshold selection is a research proposal. A supplier must permit the question.

## ZH2-05

**Repeated answers** | Finite comparison | One paper across all runs at 1530 euros

Five groups of paper yield five different last affordable run sizes.

    130-142 -> 139, 143-152 -> 136, 153-164 -> 128, 165-177 -> 120, 178-179 -> 115.

**Preconditions**  One unchanged density and cap.

**Counterexample**  Changing the budget to 1582 at n=120 distinguishes 178 from 179.

**Evidence**  Gutenberg repeated-observation classes.

**Replay**  Run example.py and group the densities by their last affordable n.

**Revision**  4a25c732ac18d0ba8d974e3b94b12a79b58de0a1

**Limit**  Additional observations can split these groups.

## ZH3-01

**Morning shift** | Historical exercise and finite comparison | Fictional outage records

41 confirmed minutes can accompany either an open B or a closed B. A confirmation at 00:36 instead of 00:31 gives 46 minutes.

    For a recorded end t, minutes=min(1440,t+10). Test minutes>45.

**Preconditions**  Count minutes after midnight. Include the missing record separately.

**Counterexample**  Missing end and confirmed 00:31 both give 41.

**Evidence**  1891 threshold variants in the separate shift table.

**Replay**  Enumerate t from 31 to 1920 plus one missing value. Compare status and total independently.

**Revision**  ed09ddee41c1dcc3d7b88eb42ee6ac6afacd1607

**Limit**  No provider network was used. The threshold extension is a separate calculation.

## ZH4-01

**Museum** | Sealed exercise | Synthetic Gemini task with a sealed key

Changing the rule changes one of twelve outcomes. Two possible worlds share one previous answer. A single moisture check distinguishes them. The facts supporting a decision can change even if its label stays the same.

    P,L,H,M first-question worst totals are (6,6,8,8) for A and (7,8,8,7) for B. With delayed notice P uniquely achieves 7. Requiring both complete labels costs 8.

**Preconditions**  P pests costs 2, L lacquer 1, H moisture 3, M support 2. Prefer lower first cost in A and P over M in B.

**Counterexample**  For P=0, L=0 and M=1, a remaining budget of 3 cannot cover the 5 needed after retaining PL. PM needs only moisture for 3. Adding L to PM gives no further saving.

**Evidence**  Two sealed rounds and the joint Museum analysis.

**Replay**  Compare minimax totals under each rule. On the changed branch remove one fact at a time from PM to test minimality.

**Revision**  bc1021c380c1a21b0b74e56f322136fa6740e3f7

**Limit**  This is a constructed task. The worst-case cost includes the first question.

## D1-01

**A common recommendation** | Proof by witnesses and finite control | Finite acceptable answer sets

If one row allows k choices and the whole family has no common recommendation, at most k+1 rows witness that fact.

    Take the row and for each of its k candidates select one row excluding it. Their intersection is empty.

**Preconditions**  Fix a finite anchor row with k admissible choices and assume the full intersection is empty. The square uses nonempty rows. For k=0 the anchor alone witnesses an empty intersection.

**Counterexample**  In the square [ab,ac] / [bc,bc] each row and column has a common letter. All four together have none.

**Evidence**  The argument works for a finite anchor row. Each of eight binary triples is absent or allows one of three nonempty subsets of two possible answers. Among 65535 tables with at least one triple present, 4928 admit a rule for each of two fixed projections (x,y) and (x,z), but no rule using x alone.

**Replay**  Intersect each row and column, then intersect the four cells. Repeat the exclusion argument per anchor candidate.

**Revision**  e6a5f61923ea61dc46dfd1e6bf968a4e89142ec2

**Limit**  The small enumeration alone does not prove the bound. This criterion concerns naming one acceptable choice.

## D2-01

**One receipt, three outcomes** | Historical component | Issuer and buyer views

The same issuer receipt permits UNKNOWN, PENDING_USE or CONFIRMED on the buyer side.

    Without a local original, a remaining status read decides whether checking is possible. With a saved original, local use can remain unfinished.

**Preconditions**  Check authority, time and status allowance separately.

**Counterexample**  An internal CONFIRMED step need not complete its parent.

**Evidence**  D2 buyer snapshots and recovery comparisons.

**Replay**  Compare missing, saved and applied originals. For a missing original compare one available read to zero.

**Revision**  3d1180d37df88ce20723fd8a88ed6fb31fd65823

**Limit**  Separate hold, charge and result. One listing in two queues was a separate observation with no server changes.

## D3-01

**Penalty units** | Analysis and historical component | NAV.04 with normalized b,P in [0,1] and eligibility mask H in {0,1}

Green subtracts P in score points before scaling by H. Treating P as a fraction of b changes the score by at most one quarter.

    H*b*(1-P)-H*max(0,b-P)=H*min(b,P)*(1-max(b,P)) <= 1/4.

**Preconditions**  Same values and scale for both formulas.

**Counterexample**  At H=1 and b=P=1/2 the scores differ by 1/4.

**Evidence**  In a separate floating-point test, 2533 of 5151 exact mathematical ties remained ties. Comparing penalty rules on the inspected Green path with P=0 gave no winner change.

**Replay**  Split the formula into b<=P and b>P. Bound x*(1-x) by 1/4.

**Revision**  74d7e622c42ac36be6ae7a6987aa936bb0cfac48

**Limit**  The fractional rule is hypothetical. The grid does not establish a product defect.

## D3-02

**Question price** | Analytical result | Separate fixed risk policy

At price 2 the break-even risk weight is 1/15. At price 6 asking is strictly advantageous only between 19/45 and 7/9.

    Ask iff c < min((5+45*w)/4,(19-9*w)/2).

**Preconditions**  0<=w<=1, fixed choice set.

**Counterexample**  Equality gives a tie at either endpoint.

**Evidence**  Joint D3 policy analysis.

**Replay**  Solve both strict inequalities for each c.

**Revision**  74d7e622c42ac36be6ae7a6987aa936bb0cfac48

**Limit**  This policy study does not describe an extra Home control.

## D4-01

**Twelve filters** | Historical harness | Separate Water experiment

At tick 7 a deadline of 8 leaves zero further integer ticks. A snapshot can expire or be superseded.

    Remaining full ticks=max(0,deadline-tick-1). Spent/held/remaining=21/0/19 in ARCHIVED, VERIFYING_ORIGINAL and RECOVERED.

**Preconditions**  Treat the deadline as exclusive. Compare the same projection of both journals.

**Counterexample**  Four histories agreed on nine records despite execution indicators 0,1,1,1.

**Evidence**  Curator replay of four histories. The three separate Mac Risk frames belong to another profile.

**Replay**  Compare ledger totals, then the nine records, then evidence of computation.

**Revision**  20537756e75248e3d28c9101918067796c79a95e

**Limit**  Water is outside ordinary Home. Matching records cannot by themselves reconstruct the number of computations.

## P1-01

**One price or every tie** | Home walkthrough | Preview 1 training market

At fee 75 a fresh case can name Rye+Y for 443. Listing all tied minima needs coverage.

    For two possible states, a single choice belongs to the intersection. Full lists require equal minimizer sets.

**Preconditions**  Start with no saved coverage. Keep the simulated outcome positive.

**Counterexample**  With positive coverage already known, a single answer may be Rye+X at the same price.

**Evidence**  Preview selector contract and the independent price example.

**Replay**  Follow the first walkthrough in README.md or run example.py.

**Revision**  1c13b34ce6474a180b54e3c814ab6000bffebc00

**Limit**  This is an expected lesson result. The calculation authorizes no order.

## P1-02

**Changing the fee** | Home walkthrough | Negotiation G4

At 51 either coverage answer leaves Rye+Y. At 52 the answer selects Rye+X if covered and Rye+Y otherwise.

    W(51,false)=W(51,true). W(52,false)!=W(52,true).

**Preconditions**  Start fresh. Change only the fee.

**Counterexample**  A repeat at 52 can reuse an eligible fact and omit a new question.

**Evidence**  Expected G4 selector cases for unknown and both known states.

**Replay**  Follow the second walkthrough in README.md. Compare the saved arguments with the next form.

**Revision**  1c13b34ce6474a180b54e3c814ab6000bffebc00

**Limit**  G4 uses a different objective from minimum price.

## P1-03

**A missing reply** | Home walkthrough | Training Risk at fee 5

A lost reply can leave two units held. A valid recovery converts the hold to one charge.

    Held/paid progresses 0/0 -> 2/0 -> 0/2. Coverage has a separate free slot.

**Preconditions**  Original saved by processor. One status read left, with authority still current.

**Counterexample**  If no status read remains, an unresolved hold can persist. A reserved slot alone cannot establish whether delivery occurred.

**Evidence**  Preview accounting contract and recovery path.

**Replay**  Follow the third walkthrough in README.md. Compare history after reopening.

**Revision**  1c13b34ce6474a180b54e3c814ab6000bffebc00

**Limit**  Expiry can leave historical evidence without current advice. No real order or payment.
