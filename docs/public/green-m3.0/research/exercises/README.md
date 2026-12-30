# Ten finite Mathematics 3.0 exercises

Run locally with Python 3.11 or later. The script uses the standard library and contains every synthetic input.

    python3 -ISB run.py

The output is one JSON object keyed by stage. Each entry gives a claim, result, values and a deliberately wrong alternative. The same comparison must accept the expected result and reject the alternative. The program stops if either requirement fails. Keep Python assertions enabled.

These illustrations check small mathematical examples. They provide no integration evidence for a working application, external service, persistence mechanism or real transaction. No provider, account or installation is required. No monetary savings are inferred.

| Stage | Input and interpretation of the result |
| --- | --- |
| M0 | Three conditions govern a projection. The request must be allowed, match the bound revision and precede any prior evaluation. Two valid requests after an unauthorized request and a stale one produce one evaluation. |
| M1 | For 1–160 copies and densities 130–179 g/m², check all 8,000 capacity, mass and tariff rows. The displayed tuple is boxes, started kilograms, plan code, training cents and remaining cents for 139 copies at 130 g/m². |
| M2 | Binary equality on two edges and inequality on the third have matching projections and an empty joint relation. The two flags report pairwise agreement and joint existence. |
| M3 | The two decisions use 30 copies and ceilings of 34099 and 34100 cents. Equal weight is assigned to each density, including repeated box and mass rows. |
| M4 | Cache the range under two boxes. Reevaluate the original ceiling, the next ceiling and then the latter after withdrawing the box fact. |
| M5 | A five-unit next request faces a pending one-unit charge at cap six, settled evidence at cap six and settled evidence at cap five. The outputs indicate permission under the reduced rule with the question field already allowed. |
| M6 | The gain product floors each role at one. Check Rye+Y and a separate two-way tie. |
| M7 | Compare two possible coverage answers at each of 179 integer fees. The upper switch is a laboratory calculation. Home exposes only fees 5, 51, 52 and 75. |
| M8 | The pairwise-overlap flag and full common set refer to three possible winner sets AB, BC and AC. |
| M9 | A saved receipt already settled two units before the parent finished. Rows show status after attempted local completion, settled units, held units and additional status reads at −1, 0 and +1 seconds from expiry. |

## Exact input conventions

- Packing uses a mass unit of one ten-millionth of a kilogram. The copy mass is 37422 times density plus 1100000 in those units. The payload cap is 11.6 kg, at most 20 copies fit a box and each box adds 0.4 kg tare. Round shipment mass up once. The tariff in training cents is 1000 per copy, 700 fixed, 500 per box, 100 per started kilogram and 23300 extra from the ninth box.
- The first question costs 1 for boxes or 5 for started kilograms. Allowance is 6. A mixed answer group needs the other question. At 34099 cents, boxes first requires another question on 48 of 50 rows, so it costs 290 units across all rows against 250 for mass first. At 34100 cents, boxes alone settles every row for 50 units across the 50 rows.
- The market has buyer value and budget 550, search 3, mill prices 365 and 425, mill margins 50 and 75, bank expenses 2 and 15 and Y fee 75. Only X coverage of Rye changes. Compute eligible offers, remove dominated gain vectors and compare all tied maxima. The X factor is max(1, fee − 2), including the floor at fee 2. At 51, 52, 135 and 136 the Rye+X scores are 328300, 332500, 332500 and 328300. Compare these with the constant Rye+Y score 330000.
- The six-day right boundary excludes the instant of expiry. The last exercise assumes a valid retained receipt. A missing receipt requires a separate unresolved-outcome rule.
