# Radik · Questions about Green M2.24

**Looking for Personal Green?** Start with the [Preview 2 FAQ](docs/green-m3-preview2/FAQ.md) and [platform comparison](docs/green-m3-preview2/PLATFORMS.md).

**Looking for Green M3.0 Preview 1?** See the [Preview FAQ](docs/green-m3-preview1/FAQ.md), [platform requirements](docs/green-m3-preview1/PLATFORMS.md) and [training lesson](docs/green-m3-preview1/README.md). The answers below cover the stable Green M2.24 release.

[Radik](README.md) · [Downloads](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/green-m2.24) · [Mac guide](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/MAC.md) · [24 chapters](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/README.md)

## What can I do with Radik?

You can share a task, follow a decision back to the inputs it used and reopen the result later. Imagine one person recording measurements and a colleague providing a correction. When the colleague revises it, the recipient can use the original readings again. In the [local test](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/13.md), the result changed from 96 to 102.

## Can I look around before installing?

[Move a meeting by half an hour](https://radiolaria.dev/understand/radik-math/#map-schedule) and see whether three training sessions fit. The map shows saved trials. For a calculation you can change yourself, try the [cost of risk](https://radiolaria.dev/understand/radik-math/#math-risk). Then [open the formula guide](https://radiolaria.dev/understand/radik-math/#formulas).

## Which download should I choose?

Start with the [Mac client](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m2.24/Green-M2.24-Mac-arm64.zip) on Apple silicon. Check the [SHA-256](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m2.24/SHA256SUMS) and unpack the ZIP into a new empty folder. It includes the runtime dependencies. Some components still show preview labels. The [build hashes](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/BUILD-HASHES.txt) identify the files. For a local service, see [Debian ARM64 and Owner](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/PLATFORMS.md).

## What should happen on my first run?

[Set up one item](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/MAC.md) with two units in stock. In the examples, a request for one unit should return one. Empty stock should return zero. Quit Home and run `Record.command`. Note the local decision ID and receipt hash. Reopen the same case, quit and run the reader again. Both identifiers should match.

## Do I need an AI account?

The first task runs offline. A separate [live trial](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/20.md) used a model to interpret instructions. Calling a provider requires a separate sign-in and approval to share the input. The person responsible for the decision retains control of the next action.

## Can I bring my own rules?

Start with your own data in the [item editor](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/home_supplier_authoring.py). A package author can describe a rule within a [supported format](https://github.com/AAkhtanin/radiolaria-radik/blob/00dfe1963f0b43af90467b33aebbb2e01491dbb9/source/green-m2.24/mac/Mac_client/candidate/app/home_domain_package.py). A new calculation may need a developer to add an adapter and a check for the result. Write down an input that should pass and another that should fail before you test the rule.

## Can people work together online?

In [earlier trials](docs/public/evidence/green-field-and-live/README.md), three people used three Macs across three networks in Green 21.2. Three installations shared one Mac in Green 21.3. In M2.24 the [Debian visitor](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/PLATFORMS.md) ran inside a local container. Operation on a remote server while the controlling Mac is offline remains an open test.

## How can I check the arithmetic?

The [milestones package](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-m2.24/Green-M2.24-Milestones-EN.zip) includes a verifier. With Python 3.10 or later, run `python3 -ISB verify.py` from the folder containing the script. Compare its output with the [published calculations](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/checks.md). To check a result by hand, try the eight boxes in [chapter 22](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/22.md).

## What can I give my AI assistant?

[Get the XML and JSON together](https://radiolaria.dev/understand/radik-math/#ai). The mathematical appendix describes each rule. The machine manifest connects rules, roles and decisions. Use the same edition of both files. Ask your assistant to find [SCI.02](https://radiolaria.dev/understand/radik-math/#rule-SCI.02), explain which inputs the recipient reused and distinguish the worked example from the observation. Use the extended pair for source lines and checksums. [Reference](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24-math-r1/specs/mathematics-2.0/README.md)

## Does Green M2.24 run on Rattle?

Green M2.24 runs without Rattle. We used Rattle and AnTT to check small models of how a caller handles a reply. The first model detects a report assigned to the wrong case. The second detects a write justified by an earlier attempt. We tested selected recovery paths separately in Green. [See the evidence and its limits](docs/public/rattle-r6/EVIDENCE.md).

## Can I repeat the experiments without installing Green?

Yes. With Python 3.11 or later, [run the offline checks](docs/public/rattle-r6/README.md#try-it). They replay the examples and check the recorded results. To run the compiler on the eight-goal example, follow the [Direct guide](docs/public/rattle-r6/example/README_EN.md) with a prepared Rattle checkout and compiler. The [nine-goal example](docs/public/rattle-r6/attempt/README.md) includes source and a Python trace. Its laboratory driver and BUILD.bazel are separate.

## What would make an independent test useful?

Record your platform, the release, one input, the expected outcome and what you actually saw. Reopen the case and compare the saved result. If anything differs, note the first step where it happened and any help you needed. Keep local links, identifiers, private data and credentials on your machine. [See what has already been tested](https://github.com/AAkhtanin/radiolaria-radik/blob/green-m2.24/docs/public/green-m2.24/history/24.md).
