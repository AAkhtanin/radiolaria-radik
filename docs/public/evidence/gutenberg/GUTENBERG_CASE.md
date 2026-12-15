# Gutenberg · The ninth box

**How a paper change added €250 to a quote, and how a buyer recovered two lost replies without repeating an order**

Radiolaria Green • Engineering case study • 14–15 December 2026

A buyer needs 150 exhibition albums by Friday at 18:00. The printer can supply heavier paper at the same price. Should the buyer accept?

The first quote leaves €160 to spare. The new paper puts the job €90 over budget. The printer has kept its promise. The extra cost comes from the carrier.

The reason is one more box. The harder question comes later. The printer has accepted the job, the buyer has lost the reply, and the delivery address has changed. Which steps can the system safely repeat?

**Scope.** This study follows one recorded case, R8E, then examines separate experiments that challenge its conclusions. The buyer, printer, carrier and bank used local training records. All euro figures are simulated. The software ran, the buyer process restarted and selected trials used live model calls. No money left an account and no books shipped.

## One case from request to booking · R8E

The buyer asked for A4 hardcover albums, 120 pages, matte paper of at least 130 g/m², one delivery by 18:00 on 18 December and a maximum total of €1,800. The operator followed the buyer's instructions. The owner signed in and granted the session. The model helped interpret the request and write the missing packing calculation. The buyer retained the decisions about quantity, spending and destination.

### 1. Turn a request into a checkable quote

Green needed the packed weight and number of cartons to obtain a freight quote. Its workflow obtained the missing packaging facts from the training carrier, including the 400 g mass of an empty box. A live language model produced a small program in WebAssembly text format for the specified packing problem. The program had to pass review and a finite set of tests before it could run for this buyer.

The parent task used the program's actual return to build a loading plan. The carrier priced that plan and signed its reply. The calculation can be followed through three versions of the same case.

| Revision | Copies | Paper, g/m² | Box loads | Gross kg | Print | Freight | Total | Budget margin |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| V1 · Initial | 150 | 130 | 7 × 19 + 17 | 92.6729 | €1,500 | €140 | €1,640 | +€160 |
| V2 · Heavier paper | 150 | 150 | 8 × 17 + 14 | 104.2995 | €1,500 | €390 | €1,890 | −€90 |
| V3 · Fewer copies | 130 | 150 | 7 × 17 + 11 | 90.4729 | €1,300 | €138 | €1,438 | +€362 |

**Why €250 more?** The contract allows 12 kg per packed carton. Heavier albums reduce the capacity from 19 to 17. The 150 albums now need nine boxes. Under this tariff the ninth box triggers a €233 pallet surcharge.

| Freight component | V1 | V2 | Change |
| --- | ---: | ---: | ---: |
| Base charge | €7 | €7 | €0 |
| €5 per box | €40 | €45 | +€5 |
| €1 per started kilogram of total gross mass | €93 | €105 | +€12 |
| More than eight boxes | €0 | €233 | +€233 |
| **Total** | **€140** | **€390** | **+€250** |

Green stopped at V2. The operator then entered the buyer's separate decision to reduce the run to 130 copies, keeping the heavier paper and deadline. V3 fitted the budget. The same program was reviewed and tested for each of the three packing revisions. All six model calls preceded V1.

### 2. Recover an order after the printer goes silent

The buyer approved printing. The training bank posted €1,300. The printer recorded one order and one production slot. The test deliberately dropped the printer's reply after that record existed.

From the buyer’s point of view, the payment was confirmed while the order was uncertain. A new buyer process checked the original operations. It recovered the printer's original signed receipt. Sending another print order would have risked creating a second commitment.

### 3. Change the destination without buying freight twice

The buyer now needed delivery to venue B instead of the original venue A. The original €138 delivery to A had only been quoted. Both instructions for A had remained unsent. The queues were empty and the receiver records agreed. This evidence mattered because the passage of time alone cannot tell a buyer what a bank did.

B could use the existing eight-box manifest. A €50 route adjustment made freight **€188**. This was V4. A separate buyer decision authorized B. The training carrier accepted the booking. Its reply was also deliberately lost after recording. Green recovered the original signed booking by checking the original operation. The scheduled arrival was 17:00, an hour before the deadline.

| Ledger event | Change | Training balance |
| --- | ---: | ---: |
| Opening | — | €1,800 |
| Print | −€1,300 | €500 |
| Freight A | €0 | €500 |
| Freight B | −€188 | **€312** |

**The final total was €1,488.** V3's €362 was a projected margin. The balance after the print debit was €500. The final €312 reflects the B debit. Adding both freight quotes would count a charge that never occurred.

### 4. Check what survived

The case recorded four original instructions. The first paid for printing. The second placed the order and reserved a production slot. The third paid for freight. The fourth booked carriage. Four status requests recovered matching signed records. Two replies were deliberately lost. The observed journals contain zero repeated business instructions during recovery.

The buyer process restarted three times. History survived and active permissions did not return. The test advanced the contract clock by three hours without making the participants wait three hours. The trace ends at a confirmed training booking, before dispatch. These journals support a claim about messages and recorded effects in this case. They cannot count every internal execution at another party.

## Why test a program on 8,000 inputs?

The first controlled exercise, R5, exposed a problem with checking only the requested order. **Both the faulty and corrected programs returned the same answer for 150 albums.** The faulty one failed 466 of the 8,000 inputs. A particularly revealing order was 19 albums on 130 g/m² paper. They exactly fill one carton. An exact fill must leave a full final carton, never an empty one.

This packing contract covers 160 integer quantities from 1 to 160 and 50 integer paper weights from 130 to 179 g/m². Their product is 8,000. Sizes, binding, orientation and box limits are fixed. Each row runs a calculation against a separately derived answer. The model does not answer 8,000 questions.

R8E used three admissions and three working executions. This produced 24,000 recorded test rows over **8,000 distinct inputs**. Other operations can require different checks. Passing this grid says nothing about arbitrary shapes, uneven weights, other materials or a new packing rule.

### A calculation a reader can check

Each album contains 60 double-sided leaves. At 130 g/m² the paper weighs 60 × 0.210 × 0.297 × 130 = 486.486 g. The remaining materials add 110 g. With the box included, 19 albums weigh 11,733.234 g. A twentieth would raise the mass to 12,329.720 g. The 12 kg limit allows 19.

The program encodes capacity, final load and carton count in one integer. V1 returned `6360`, which equals `16 × (20 × 19 + 17) + 8`. The parent checked that the quantities add up, each load fits and one more album would exceed capacity. The output became the carrier's input through the checked manifest.

[Published packing contract and pricing calculation](https://github.com/AAkhtanin/radiolaria-radik/blob/9b7c0bfd512c8de72a3419c51f68b988aa7d8e0e/source/green-r8-rc3/mac/Mac_client/candidate/app/estimate_contract.py#L6-L98)

## What if the original freight decision is uncertain?

The following studies used distinct local histories and controlled roles. Each starts from its own ledger. They explore alternative outcomes that did not happen in R8E.

### R7A · A payment cannot stand in for a printer's receipt

After the buyer lost the printer's reply, the bank confirmed the debit, the printer was temporarily unavailable and a later lookup found the order. The buyer recovered one slot with €500 available. No delivery was sent. A genuine receipt for a different operation of the same amount failed the identity check. In a separate funds test, only one of two competing debits posted. Two engineering attempts had stopped before any business instruction.

### R7B · Seven ways to reach a freight decision

The original delivery A costs €138. After printing there is €500 available. In one case the bank twice answered `NOT_FOUND`. During that uncertainty Green still allowed for €138 of possible exposure and blocked B. A final, signed closure of the unused operation released that exposure. A separate control confirmed that converting a hold into a debit did not deduct the amount twice.

| Separate history | Final evidence about A | Available | What B may do |
| --- | --- | ---: | --- |
| No send | Payment and booking never issued | €500 | Seek a quote |
| Delayed payment | Bank closed the unused operation | €500 | Seek a quote |
| Early closure | Bank refused a still-valid request after restart | €500 | Seek a quote |
| Payment deadline | Refused at the cutoff and a second later | €500 | Seek a quote |
| Lost bank reply | Original debit recovered, no booking | €362 | Blocked |
| Carriage deadline | Paid, carrier refused | €362 | Blocked |
| Lost carrier reply | Original payment and booking recovered | €362 | Blocked |

Across these seven histories the journals recorded 22 original instructions, 26 status requests and zero repeated business sends during recovery. The verifier checked 360 signed documents. Four altered record sets failed. Two earlier verifier defects were corrected and retained in the engineering record.

### R7C · A new address needs its own decision

Four histories tested the successor route. In one, A's delayed payment closed unused and the buyer separately accepted B at €188, leaving €312. In another, the buyer declined B and kept €500. Two other buyers had already paid A, one with a booking and one without. B stayed blocked in both, with €362 available.

An equal price could not substitute for consent to a new destination. A timing control left one valid start second for a seven-hour journey. Increasing travel by one second removed the last feasible start. Changing the destination alone required no new packing execution. The records cover 15 original instructions and 19 status requests across the four histories.

### R7 follow-up · A carrier refusal does not refund a payment

In a separate trial the bank debited €138 for A, then the carrier refused. The buyer still had €362 available while the refund was uncertain. The bank recorded a distinct credit and its reply was lost. A restarted buyer retrieved that original credit, restoring the available amount to €500. The buyer could now request a price for B. No booking or B purchase followed.

This trial had five original instructions, one status read and zero repeated business sends. The new buyer process started about 0.125 seconds after the previous exit. The refund was confirmed 49.51 seconds after the response loss. There was no three-hour wait or simulated clock advance here.

The first packing examination had stopped without confirming completion. The accepted result covers a separately checked continuation for 130 albums on 150 g/m² paper with a fixed program. The proposed longer sequence and general recovery from an interrupted exam remain unproven.

## Which parts required live models?

The experiments separated three jobs. A language model could help interpret the request and propose a calculation. A checker could test that calculation against the stated contract. A buyer could approve a particular consequence. Success in any one of these jobs did not confer authority over the others.

The five live cases below each recorded six successful model calls. The role sequence was an orchestrator, an architect and a critic for interpretation, followed by a second round for the program. The packing tests and ordinary price calculations did not consume a model request per input.

| Case | Live calls | Recorded tokens | Test rows | What this run adds |
| --- | ---: | ---: | ---: | --- |
| R8B | 6 | 30,270 | 8,000 | A live proposal reached the parent task across software revisions |
| R8C | 6 | 31,151 | 8,000 | A new installation reached a quote on one frozen build |
| R8D | 6 | 31,486 | 24,000 | Three quotes reused one authored program |
| R8E | 6 | 31,478 | 24,000 | One case reached the training booking and recovered replies |
| R8H | 6 | 31,279 | 16,000 | A changed paper specification stopped the case at the budget limit |
| **Five cases** | **30** | **155,664** | **80,000** | **Ten checks of the same 8,000-point input space** |

These totals describe these five recorded paths alone. Local request and usage records support the counts. They do not independently certify the model served by the provider, the cost of the plan or the identity of a person behind a screen. R8E and R8H each recorded a commission and produced identical source and binary hashes. A fresh commission need not produce unique code.

## How the evidence developed

### R5 and R6 · Can another task use the result?

R5 supplied controlled proposals. After the first program failed, the corrected program passed all 8,000 inputs. For 150 albums it returned `6360`. The parent used that return, and the carrier quoted €140. A reviewer chose 157 copies. The same program produced nine cartons, 97.248302 kg and €383 freight without another author.

R6 reused the checked module for five calculations across two separate cases, with a fresh admission each time. The main case produced €1,640, €1,890 and €1,438, the sequence later exercised live. A separate control changed 157 copies to 131 on 130 g/m² paper. The total fell from €1,953 to €1,433. All estimates remained subject to buyer approval. The records include 40,000 test rows, six stale-response refusals and two altered result checks. Neither R5 nor R6 used a live model or a graphical customer journey.

### R8A · Can a second buyer reuse source without inheriting approval?

A browser driver exercised Home with developer-prepared programs. The first buyer had no matching program. The faulty version again failed on 466 exact fills. The correction yielded eight boxes for 148 albums and €1,619 total. The second buyer found the corrected source in the local catalogue, performed a fresh examination and obtained €1,953 for 157 albums. Both buyers recovered their quotes after restart. This exercise used a small local catalogue with at most one source record.

### R8B and R8C · Can a live author reach the first quote?

R8B completed 141 albums on 130 g/m² paper. Eight boxes weighed 87.304526 kg. Printing cost €1,410 and freight €135, leaving €255 below the ceiling. Authentication and response handling required engineering changes. The final launcher used a saved interpretation. The result covers one continuing case across revisions.

R8C therefore started with a blank installation and a single frozen build. After one sign-in request and one session grant, 152 albums fit exactly into eight cartons of 19. The parent consumed `6392`. The quote was €1,520 plus €141 for freight, leaving €139. The owner used guided wording. The saved display was reconstructed from records. No independent novice trial was claimed.

### R8D and R8E · Can the buyer change their mind?

R8D stopped after the three estimates. The operator entered the quantity change only after the overrun. Two altered copies substituted the old loading plan into later revisions. The checker rejected both, including a case where the number of cartons still matched. Eight boxes can have different contents and weights.

R8E started a fresh case and continued through the transactions described at the beginning of this study. Three technical rehearsals had failed before the recorded live run. A separate offline delay control used €131 of possible exposure and stopped at permission to request a new price. It contributes no transactions or model calls to the R8E live totals.

### R8F · Does the system always force a third quote?

Three controlled cases used the same build and a budget of €1,800. The second quote could lead to different actions.

| Copies | At 130 g/m² | At 150 g/m² | Outcome |
| ---: | ---: | ---: | --- |
| 141 | €1,545 | €1,794 | Within budget by €6. Buyer approved printing on V2 |
| 142 | €1,555 | €1,804 | Over by €4. Buyer chose 130 copies and obtained €1,438 |
| 136 | €1,492 | €1,502 | Existing source found. No author required |

In the 141-copy case only the €1,410 print debit posted. One order and one slot left €390 in the ledger. The €6 quote margin included projected freight that had yet to be purchased. A genuine older estimate failed the current-decision check. Seven actual calculations followed seven technical admissions across the three cases.

### R8G · Can changing one price change the decision?

A matched pair held quantity at 139, paper at 130 g/m², printing at €1,390 and the buyer's ceiling at €1,530. The carrier's base fee changed from €7 to €22. Freight rose from €134 to €149. One first quote was €6 below the limit. The other was €9 above it. Both ended on V1.

Another case stopped when the source catalogue was unavailable. A confirmed absence allowed a request for a program. A verified existing source avoided that request. An outage therefore could not trigger unnecessary authoring work.

An examiner chose one additional set after the build was frozen. A recorded cryptographic commitment matched the later disclosure. Its €1,300 budget and different rates produced the following results.

| Copies | Paper, g/m² | Cartons | Print | Freight | Total |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 137 | 130 | 8 | €1,264.51 | €99.24 | €1,363.75 |
| 137 | 158 | 9 | €1,264.51 | €217.04 | €1,481.55 |
| 109 | 158 | 7 | €1,006.07 | €91.61 | €1,097.68 |

The buyer's separate quantity decision left €202.32 of projected headroom. The four disclosed cases and one later selection used scripted roles and a developer-provided program on a shared computer. All 42 frozen files retained their hashes. This arrangement supports the recorded sequence of events, with no guarantee of secrecy from a machine administrator.

### R8H · Will the live path stop at a different limit?

The buyer retained 139 albums and a €1,530 ceiling. The 130 g/m² paper produced eight boxes and a €1,524 quote. At 162 g/m² the shipment grew to nine boxes. Freight increased from €134 to €389, bringing the price to €1,779. The increase comprised €5 for another box, €17 for additional billed mass and the €233 surcharge.

Green stopped €249 over budget. It kept the requested quantity. Both receipts survived restart and V2 remained current. There was no order, debit or reservation. A checker rejected a copy with the link between the calculation and its consumer removed. This was an open, assisted run with local training suppliers.

## What readers can verify

The public [R8-RC3 source tree](https://github.com/AAkhtanin/radiolaria-radik/tree/9b7c0bfd512c8de72a3419c51f68b988aa7d8e0e/source/green-r8-rc3) exposes the packing assumptions and price calculation. Readers can recompute the tables above. The release bundles the Mac client, Linux service and owner window. The research runs used separately reviewed builds and private training records. Installing the public package alone does not recreate the entire study.

The internal R8E review traced the proposed source to the checked binary, independently recomputed the finite packing calculation, matched its working returns to the parent and carrier inputs, and compared the four recipients' original receipts with the status replies and final buyer journal. It inspected the delivered record offline. Re-reading evidence is different from rerunning the case.

**The strongest conclusion is narrow.** In these observed local cases a bounded model-authored calculation affected a signed price, a material change could stop the workflow, and a restarted buyer could recover earlier commitments without a second business instruction. Extending that conclusion to unseen domains, independent first-time users, public financial institutions or delivery in the physical world requires new evidence. The separate R8I blind exercise remained pending at this reporting date.
