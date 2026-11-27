# W13: where did the extra outlet flow come from?

In this ten-second Liquid Transfer Station example, the outlet carried 0.160 kg/s more than the inlet. Over the same interval the section's inventory fell by 1.6 kg. That decrease accounts for the difference. The station accepted a **mass-balance residual of 0.000 kg/s** for this synthetic observation.

| Quantity | Window 12 | Window 13 |
| --- | ---: | ---: |
| Inlet flow (kg/s) | 3.200 | 3.200 |
| Outlet flow (kg/s) | 3.360 | 3.360 |
| Section inventory (kg) | 348.8 | 347.2 |

The net flow into the section was `3.200 - 3.360 = -0.160 kg/s`. The inventory changed at `(347.2 - 348.8) / 10 = -0.160 kg/s`. Subtracting the inventory change rate from the net flow gives zero, within the simulator's inclusive training band of +/-0.300 kg/s. Sensor independence, calibration, timing alignment and unmeasured boundary flows remain open questions.

## What ran

An operator submitted a **Visitor question** about the frozen window. A single live Orchestrator selected the interval balance check. Two native cells computed the change in stored mass and the net flow over the interval. The Root cell combined their returns, and the application used that result in the saved answer. The three cells made three native Work invocations. Opening **Task history** in a fresh process returned the same saved answer and evidence reference. The durable attempt count stayed at one, and both sessions closed normally.

## What the export check covered

On the released preview, **Download case** failed for this manual case. The exporter expected the evidence format produced by a shift investigation. The saved answer remained readable. On a separate private repair build, the same export handler produced an archive. Its standalone reader verified the original answer digest and the native result used by the application. The repair also read and re-exported an older shift case and rejected altered evidence. This offline check used zero new provider calls. A browser click on the repaired build is still pending.

[Read the machine-readable evidence](station-w13.xml) for the input values, calculation, content digests and the separate live and offline outcomes. The values above support an independent arithmetic check. The digests identify the complete source and result records held in the original evidence collection. [Inspect the released balance calculation](../../../../pilot/mac/review/stage08_full_minimal_stand_passage/v01/native_runtime/hedgehog/kernel/station_domain_v01.py).
