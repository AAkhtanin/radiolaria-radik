# Two correct reports, one wrong recipient

**Radik · Green M2.24 · Formal methods with Rattle and AnTT**

Two cases are open. One receiver has checked a document. The other has saved its document. Both report success. Now swap the reports just before the caller acts on them.

| Case | What happened | Correct caller | After the swap |
| --- | --- | --- | --- |
| Alpha | Validated, no write | Pending | **Closed** |
| Beta | Validated and saved | Closed | **Pending** |

One case closes either way. Both receivers still meet their contracts. **Which case closed?** Answering that question requires the caller to keep each report attached to its case.

[Read the caller](example/minimal/src/lib.rt) · [See the one-line change](example/intentional-error.patch) · [Inspect the compiler diagnostic](example/B.stderr)

## What the compiler caught

We ran this small library twice using the same Linux compiler. The counts below refer to proof obligations in the example.

| Version | Sealed | Outcome |
| --- | --- | --- |
| Original | 8/8 | Both functions meet their contracts. |
| Reports swapped | 7/8 | Only the caller’s per-case guarantee fails. |
| Original restored | 8/8 | The generated files match the first run byte for byte. |

The second experiment asks a harder question. Suppose the **right** case keeps the **right** document after a rollback. The next check may produce exactly the same data. How can the caller establish which check justified the final write? In a separate model we substituted the witness from an abandoned attempt. The recorded result was **9/9 → 8/9 → 9/9**. [Explore the four attempts and the assumptions behind them](EVIDENCE.md#which-attempt).

## Follow the experiments

Which error can get through all 13 answer checks? Reopen a case and emit one extra command. The [proof of silence](https://github.com/AAkhtanin/radiolaria-research-lab/blob/164286d3a04dcfb780bcc120df36008a4b234bb9/models/P2/series/B/theorem.stderr) catches it. Follow [six models and two examples](MILESTONES.md#follow-the-eight-experiments) back to their individual changes and diagnostics, or read the [sixteen steps](MILESTONES.md#sixteen-steps-through-the-study) from the first lost reply to the client decision.

The two shorter examples have separate [case](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/case/reproduce.py) and [attempt](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/examples/attempt/reproduce.py) drivers in [Research Lab](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/REPRODUCE.md). Inspect the archived evidence offline or follow the guide for a fresh compiler run.

**Verified collection** · [GitHub](https://github.com/AAkhtanin/radiolaria-research-lab/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/MILESTONE.md) · [GitLab](https://gitlab.com/radiolaria/research-lab/-/blob/2e92ffc607b4c96dea4b49e95605eb223021160e/MILESTONE.md)

## Try it

With Python 3.11 or later, run this from the directory containing this page. Keep the original LF line endings.

```sh
python3 -ISB check.py
python3 -ISB verify.py
```

[The offline check](check.py) verifies the ten example files, checks the swap and the recorded diagnostic, then explores the two cases, four attempts and six event orders in Python. It takes no credentials and starts no services.

For a real compiler run, follow the [Rattle reproduction guide](example/README_EN.md). It covers the **eight-goal example**. Bring a prepared checkout and a trusted compiler. The [evidence guide](EVIDENCE.md) distinguishes the compiler run, the Python checks and observations from the Green application.

[verify.py](verify.py) replays the saved finite data, checks the two machine-readable files against one another and runs the local illustrations. It uses Python only. The [attempt source and diagnostic](attempt/README.md) accompany the second illustration.

## What does one bit buy?

Two interfaces both preserve eight opportunities to learn about a posting after closure becomes impossible. One leaves 68 ambiguous observer states, the other 71. The [finite study](finite/README.md) shows why. All 16 binary encodings are included.

## Read with a model

[Research appendix · XML](Research-Appendix.xml) · [Machine manifest · JSON](Machine-Manifest.json) · [Two-function example · ZIP](Rattle-Two-Reports.zip)

A useful first question is “What exactly changes in the two mutations, which properties still hold, and which assumptions must be supplied by the caller?” Have the reader cite claim IDs and open the linked evidence. The manifest indexes the files inside this study. The two machine-readable files can also be read on their own.

## The open question

How should separately verified libraries express that a write belongs to **this case** and **this still-live attempt**, even when the document survives a rollback? The [short technical note](example/NOTE_EN.md) states the question for Rattle and AnTT users.

[Eight-page brief](Radik-Rattle-Brief.pdf) · [Research milestones](MILESTONES.md) · [Evidence and scope](EVIDENCE.md) · [Green M2.24](https://radiolaria.dev/radik/download/) · [Mathematics 2.0](https://radiolaria.dev/understand/radik-math/)

## Which check still counts?

Two local calls validate the same reply. If the later call rolls back, can the earlier call still save its result? [Compare both recorded schedules](EVIDENCE.md#which-check-remained-live) and [inspect the sequential model](attempt/README.md). The [finite derivation](finite/RETENTION.md) explains what can disappear even when an observer retains all eight opportunities to learn.
