# Green M3.0 Preview 1

<!-- radik-m3-atlas:start -->
[Decision map](https://radiolaria.dev/understand/radik-math-3/map/) · [Presentation library](https://radiolaria.dev/understand/radik-math-3/tours/) · [Download the one-file atlas](Green-M3-Atlas.html)

The atlas collects ten chapters, eight studies, a G4 negotiation and 14 recorded screens. Save the HTML file using the repository’s download control, then open it in a browser. A repository preview may show the source code. The existing [release guide](MIRRORS.md) also points to the original Evidence ZIP. Open `Green-Preview1/lab/index.html` after extraction.

**Choose a platform.** Both downloads include a local training market. On Ubuntu Desktop, Preview 1 opens only that market. Its launcher disables model calls and external services. On Mac, Home also has a personal message field and provider controls. The published market tests do not establish a live agent reply to an arbitrary new task.
<!-- radik-m3-atlas:end -->

**Developer Preview for Apple silicon and Ubuntu Desktop 26.04.1 x86-64. Green M2.24 remains the stable release.**

[Installation and checksums](PLATFORMS.md) · [Interactive experiments](lab/index.html) · [Release files](MIRRORS.md)

**Mac download notice.** This archive has no Apple Developer ID distribution signature or notarization. macOS may prevent it from opening. Keep system protections enabled and stop if blocked. A second clean Mac has yet to be tested. The local training build retains its original private review labels.

**Ubuntu download notice.** Check the [tested system packages](ubuntu/DEPENDENCIES.md) first. Extract into a fresh directory. Keep your previous installation and its profiles intact.

The market lesson uses two local roles, simulated prices and a training allowance. No sign-in, provider call, real payment or order is needed.

## Try the decision first

From the folder containing [example.py](example.py), run this in a terminal with Python 3.10 or later.

    python3 -ISB example.py

At fee 75, Rye+Y costs 443 and wins whether X can serve Rye or not. To name **every** winner, Green needs to know if Rye+X also costs 443 and is available. The same script checks a separate packing example. How can 119 books weigh the same billable 96 kg yet cost either 1333 or 1571 euros? The ninth box triggers a surcharge. See [Gutenberg](EVIDENCE.md#zh2-02).

## Try it in Home

Follow the [platform instructions](PLATFORMS.md). On Ubuntu use the separate desktop guide for the G4 and Risk lessons. The browser controls and three walkthroughs below describe the Mac edition.

### On Mac

Open **Personal Green**, expand **Training market**, then choose **Enable market**. Start each numbered experiment in a fresh teaching workspace to keep observations from one lesson out of another. The first selection sets the simulated supplier's answer. The buyer still needs permission and a reason to ask.

1. **Change the question.** Select **X can serve Rye**. Set **Bank X fee** to 75 and choose **One lowest price**. Press **Check decision**. Expect Rye+Y for 443. Change the goal to **All lowest prices** and check again. Positive coverage adds Rye+X to the list. With the fact already known, either tied pair can be a valid single answer. [Why the objectives differ](EVIDENCE.md#p1-01)
2. **Change one number.** Select **X can serve Rye**, choose **Negotiation · G4**, set the fee to 51 and check. Rye+Y wins either way. At 52 coverage decides between Rye+X and Rye+Y. Check 52 again with the saved fact still eligible. Compare the number of coverage checks. Enter 75 without submitting, then select **Read saved state**. Editing the fee alone creates no decision. Compare the inputs under **Next decision** with the **Saved case**. [Fee boundary](EVIDENCE.md#p1-02)
3. **Lose the reply.** Select **X cannot serve Rye**, then **Risk review** at fee 5. Check, choose **Approve 2 training units**, select **Reply lost after record** and press **Send once**. Look for UNKNOWN with 2 held and 0 paid. When available, choose **Check original status** once. A completed recovery has 0 held and 2 paid. Read **Saved decisions & receipts**. A recommendation of 443 places no order. [Recovery accounting](EVIDENCE.md#p1-03)

Choose **Quit cockpit**, wait for Terminal to return and reopen the same installation. Compare the saved Risk case with the inputs for the next decision. A G4 form showing 51 is a request for a future calculation. The last saved answer belongs to Risk at 5. If recovery cannot finish, keep the workspace and follow the [FAQ](FAQ.md). Never resend to resolve uncertainty.

For a separate experiment, [decline the paid step](FAQ.md#what-did-i-decline) after the free coverage question.

## Reading the build identifiers

The archive, size, revision, build and digest at the top of the mathematical appendix and the machine manifest identify the exact Mac archive. The ubuntu_ fields identify the Ubuntu application and source archives listed in the platform table. The 64 records include earlier work, finite examples and analytical observations. They are not all formal proofs or features of this preview.

## Explore the record

[Milestones](MILESTONES.md) · [Evidence](EVIDENCE.md) · [Mathematical appendix](MATHEMATICAL_APPENDIX.xml) · [Machine manifest](MACHINE_MANIFEST.json) · [Release comparison](PLATFORMS.md) · [Release files](MIRRORS.md) · [Site map](SITE-MAP.md)

## Check the records offline

Extract the full documentation ZIP and open lab/index.html in a browser. The repository viewers may show HTML source. Each study links to a specific [record](EVIDENCE.md). The [chapter index](history/README.md) covers M0 through M9.

Use Python 3.10 or later in this folder. The first command compares the 64 records across text, JSON and XML, checks local links and recalculates 36 market decisions. The second checks the three primary downloads in a separate directory. The third repeats the packing calculation.

    python3 -ISB verify.py
    python3 -ISB verify.py /path/to/downloads
    python3 -ISB example.py

[Compact index](CLAIMS.json) · [Compact XML](CLAIMS.xml) · [Full text](READER.md)
