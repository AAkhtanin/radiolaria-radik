# Two prices, two withdrawals. What did the buyer keep?

**Radik Green R8-RC3 · December 2026 · Guided field study on two Macs**

The seller chose a price and stock count without disclosing them to the buyer. A single search word led the buyer to a 500 g bag at 7.77 GAME EUR, with 77 available. The seller withdrew the listing and posted the same item at 6.66. After the second withdrawal, search again found nothing. After a restart, the buyer could still open the two original signed quotes offline, byte for byte.

[Read the study](FIELD_STUDY.md) · [Four slides](FIELD_STUDY.pdf) · [Download the field study](FIELD_STUDY_EN.zip)

The seller also answered a third request while a private task was open. The shop finished at least 1.36 seconds before the first recorded model attempt. One seller used the Mac client with guidance. The buyer used the programmatic Home interface on a second Mac. The exercise stopped at quotes. Stock and funds never changed hands.

## Check the public figures

In this directory, or inside the extracted `Field-study` folder, run `node check.mjs` with Node.js 22 or later. The check uses only [relative times and fictional planning inputs](observations.json). It recomputes six budget and stock cases and checks the order of events on the seller's clock. The team checked three signed replies and two withdrawal receipts against private records. The public script checks the numbers only.

[File checksums](SHA256SUMS) cover the five files inside the ZIP. The original ZIP's SHA-256 is `407077a6fedf7b3289a893d56b43714e0639764d6b04974dec3c039ac89dfce1`.
