# The ninth box · An offline companion to Gutenberg

Open `index.html` in a browser with JavaScript enabled. Everything needed for the calculator is inside that one file. It makes no network requests, writes no data, calls no model and sends no orders. No installation or account is required.

### A one-minute demonstration

1. Select **V1**. The buyer wants 150 albums on 130 g/m² paper. Eight cartons keep the price at €1,640.
2. Select **V2**. The printer charges the same €1,500. At 150 g/m² the job needs nine boxes. Freight goes up by €250, including a €233 pallet charge. The total exceeds the €1,800 quote ceiling by €90.
3. Select **V3**. The buyer chooses 130 albums on the heavier paper. Freight falls to €138. The new quote leaves €362 of headroom.
4. Compare the **133** and **134** buttons. Both examples use 150 albums. This hypothetical change adds €239. The first carton now fits 18 instead of 19, so a ninth box becomes necessary. One extra box adds €5, rounding up the shipment mass adds €1, and the pallet adds €233.
5. Explore other settings with the two sliders. Arrow keys work when a slider has focus. The heading over the total identifies recorded inputs and hypothetical estimates.

### Which results came from a recorded case?

The V1–V3 buttons load the inputs of the R8E local training case dated 14 December 2026. All displayed totals are calculated locally. Only those three pairs match that case's original venue A estimates. The fixed €1,800 budget is a comparison limit. The calculator has no bank balance.

| Revision | Albums | Paper, g/m² | Packed kg | Cartons | Freight | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V1 | 150 | 130 | 92.6729 | 8 | €140 | €1,640 |
| V2 | 150 | 150 | 104.2995 | 9 | €390 | €1,890 |
| V3 | 130 | 150 | 90.4729 | 8 | €138 | €1,438 |

The later B booking is contextual information outside the calculator. R8E recorded one print debit of €1,300, zero freight debits for A and one debit of €188 for B, leaving €312. No real payments, dispatch or goods were involved. The exercise does not authenticate receipts or recreate the live workflow.

### Inspect the arithmetic

The [published physical assumptions and encoding](https://github.com/AAkhtanin/radiolaria-radik/blob/9b7c0bfd512c8de72a3419c51f68b988aa7d8e0e/source/green-r8-rc3/mac/Mac_client/candidate/app/estimate_contract.py#L6-L51) and [carrier pricing rule](https://github.com/AAkhtanin/radiolaria-radik/blob/9b7c0bfd512c8de72a3419c51f68b988aa7d8e0e/source/green-r8-rc3/mac/Mac_client/candidate/app/estimate_contract.py#L82-L98) are pinned to public R8-RC3. These links document the formulas. The rates and historical figures above come from the R8E case.

Each album uses 60 A4 leaves measuring 210 × 297 mm, plus 110 g of other materials. The 220 × 310 × 10 mm covers fit in one upright stack inside a 230 × 320 × 200 mm carton. The carton weighs 400 g empty. Each packed box may weigh at most 12 kg.

Let `g` be the whole-number paper weight in g/m². The calculator uses integer units of 0.1 mg throughout the mass calculation.

- Album mass equals `37,422 × g + 1,100,000` units.
- Carton capacity equals the smaller of 20 albums and the integer part of `116,000,000 / album mass`.
- Cartons are filled to capacity, with a final nonempty box for any remaining albums. Exact fits never add an empty carton.
- Freight costs €7 plus €5 per box, €1 per started kilogram of combined packed mass, and one €233 surcharge if more than eight boxes are needed. Printing costs €10 per album.

### Run the independent arithmetic check

Keep both files in the same directory. Using a trusted local copy and Node.js 22 or newer, run the command below from that directory. The verification was tested on Node.js 26.0.0. No external packages are needed.

```sh
node verify.mjs
```

The checker reads the exact calculator script from the HTML file. A separate implementation computes masses in integer nanograms from sheet dimensions, adds one album at a time until the next would violate a limit, allocates the cartons, then computes freight in cents. It compares both implementations for all 8,000 pairs of 1–160 albums and 130–179 g/m² paper. Eight invalid inputs must be rejected.

A deliberately faulty comparison rule adds one box even on exact fills. It fails on 466 rows. This reconstructs the arithmetic defect for teaching. The historical rejected WebAssembly program is outside this package. The fixed calculation must have zero mismatches.

The check also exercises the five buttons and both sliders using a simulated document. It does not open a browser or test rendering. A successful run prints `PASS`. Any failed assertion stops the check with a nonzero exit code.
