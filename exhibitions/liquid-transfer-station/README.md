# Liquid Transfer Station

Download the source archive of this exhibition branch from GitLab's **Code** menu. Extract it and open [index.html](index.html) in a browser. The station is a demonstration domain for Radik Green. The two exhibits run entirely from disk.

- [Replay four historical incidents](incident-replay.html). Select a case, move the observation slider or jump to a recorded milestone. The accompanying [sample projection](historical-cases.json) gives each window, UTC time, numeric value, unit, quality and recorded instrument origin.
- [Compare returned measurements](measurement-return.html). Switch the independent spot reading at W3's receiver checkpoint, then examine two subsequent cases. The [XML evidence](measurement-return.xml) includes request and acknowledgment bindings, readings and the W7 citation to W3.

## What the records establish

The incident replay covers three cases from an overnight synthetic recording and one earlier case. Its 182 displayed windows are excerpts. Missing coverage and stale samples remain qualified. A training receiver acknowledgment records delivery of a request.

The separate controlled experiment ran on build `c250893b85b945faede529af84d0fa9a69eae1b1df8fbcfd8d7c3fb19a36a5a4`. At the W3 checkpoint the same request and main reading yielded differences of 0.000 and +0.375 kg/s as the spot reading changed. In the three-case session the W6 pressure question stayed open after a flow reading arrived. W7 cited W3 and recorded its own −0.500 kg/s difference. This is a deterministic comparison of synthetic instruments. Physical calibration, causes of equipment changes and effectiveness of repairs require independent evidence.

## Reproduce the public checks

Run `python3 -I -S -B verify.py` from this directory. It uses the Python standard library to check the local links, match replay samples and event times to the JSON projection, verify the saved text digests, and recompute the XML flow differences and citation joins. The XML source hashes identify the preserved private evidence used to prepare the projection.

Chrome 157.0.8103.80 opened both presentations from an extracted archive with the tab network set offline. The check selected all four cases, followed recovery and saved-answer milestones, moved the slider, changed chart groups, switched both W3 returns, opened the receiver disclosure and the XML, and checked the W6 and W7 outcomes. Chrome recorded zero HTTP requests and zero page errors.

Exhibition source and synthetic data projections by the Radik project. The repository [license](../../LICENSE) applies.
