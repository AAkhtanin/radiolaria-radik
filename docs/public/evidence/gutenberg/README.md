# Gutenberg · The ninth box

**Would you take heavier paper at no extra charge?** A printer offered 150 albums for €1,500 either way. A program written for the job put 19 albums in a box on the original stock and 17 on the new stock. That ninth box triggered a pallet fee. The total rose from €1,640 to €1,890, past the buyer’s €1,800 limit.

[Read the case](GUTENBERG_CASE.md) · [Eight slides](GUTENBERG.pdf) · [Presentation notes](PRESENTER.md) · [Four prices](QUOTES.csv)

## Try the threshold

Save [the standalone calculator](calculator/index.html) as an HTML file and open it locally. Select V1 and V2. Then try 133 and 134 g/m² with 150 copies. That one-unit change adds €239 under this tariff. The two slider settings are a hypothetical comparison. The recorded change from 130 to 150 g/m² added €250.

## Follow the decision

In the R8E training run the buyer chose 130 copies, then approved a different destination. Two replies went missing after the recipients had recorded their actions. Three buyer restarts later, the records showed one print order, one slot and one freight booking. The €1,438 quote for A never became a purchase. The final cost using B was €1,488, leaving €312. Nothing shipped.

## Check what the program did

One faulty packing rule passed the original 150-copy example. It failed all 466 exact fills in the 8,000-input grid. From this folder run `node calculator/verify.mjs` with Node.js 22 or later. [How the checker works](calculator/README.md) · [Selected figures](OBSERVATIONS.json) · [Checksums](SHA256SUMS)

The public calculator replays the arithmetic. The five guided live runs used separate research builds. Their signed records remain private. The Green download provides a separate training exercise.
