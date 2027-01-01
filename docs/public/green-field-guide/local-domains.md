# Explore Oil Station, Warehouse and New task

**Archived field guide · Green 21.1-field.2.** The screenshots and launcher belong to this kit. [Choose a release](../RELEASES.md) or [explore the experiments](../MILESTONES.md).

Open **Mac_client → Open Green.command** from your extracted copy of Green. The first page is **Green workspace**. The station simulator, the warehouse recording and the file editor work without a game invitation, an external directory or a model account. Choose **Green home** to move between them. If you have joined a pizza game, **Green home** changes the screen. **Leave world** closes the shared round for all three players once a seated player leaves successfully.

## Reproduce a local incident in Oil Station

Choose **Open Oil Station**. The screen is titled **Liquid transfer station**. Its instrument readings come from a synthetic training bench. **Live** in the station header refers to the advancing simulator. You can investigate the following incident without sending anything to a model.

1. **Watch the starting condition.** Find **P1**, the main transfer line, and **P2**, the separate reference loop. Click the **Pump** or **Outlet** tile. The **Instrument trend** chart switches to the selected channel. Use **Signal** to select another instrument such as casing vibration. The window identifier next to **Live** changes as the simulated shift advances.
2. **Enable local case recording.** On a fresh copy you may see “Monitoring locally. Approve a workspace below to record incoming windows.” Scroll to **Ask about the shift**, read the displayed **Local workspace** policy, and, if you accept it, select **Approve the displayed owner policy → Create workspace**. You may leave **Start live session** untouched for this walk-through.
3. **Introduce one condition.** Under **Instructor controls**, tick **P1 condition change**. Watch the effective window number. This changes synthetic casing vibration, bearing temperature and power together. The next windows show the change in the trend. **Pause simulation** freezes sampling, **Step** advances one window when paused, and **Resume simulation** restarts sampling. The **−** and **+** controls change its display speed.
4. **Open the evidence.** In **Investigations**, select the case associated with the pump indicators. The case panel shows which observation was captured and its window. **Show timeline** expands the sequence. **Public JSON and receipts** exposes the underlying record. Use **Follow latest case** to resume following new observations after inspecting an earlier one.
5. **Select a window for a local note.** Expand **Instrument register and shift history**. Wait for readings if the station has just started. Choose **Attach latest window to cockpit draft**. This attaches the latest observed window, which can be later than the case you previously clicked. The simulator continues to advance.
6. **Follow one delivery until the receiver confirms it.** Expand **Local training notification · operator action**, enter a short note such as “Review P1 bearing and P2 reference in this simulated window,” and click **Prepare note**. Read the note, then choose **Authorize one local send**. The simulator deliberately withholds the immediate response. Click **Check receiver** to read back that same note. Once delivery has been verified, **Acknowledge receipt** records its acknowledgement. One local delivery is sufficient.
7. **Finish.** Choose **Clear all** to remove the instructor’s active interventions, or **Green home** to leave the station view. **Quit cockpit** closes the application.

![Liquid transfer station with synthetic process instruments and an investigation panel](media/05-oil-station.png)

*The instrument tiles select a trend. The investigation panel records what was observed in a particular window.*

### Other station controls

| Control | What happens |
| --- | --- |
| **Pressure sensor offset** | Adds an offset to the pump-discharge and section pressure readings. The separate **Pressure offset** slider lets you choose the size of an adjustment. |
| **Liquid temperature offset** | Raises the liquid-temperature reading independently of pump-bearing temperature. For a custom change, choose a step or ramp in **Apply adjustment**, then move the temperature slider. |
| **Held outlet pressure** | Holds the outlet pressure reading and its sequence. This gives you an example of stale sensor data. |
| **Shared vibration origin** | Feeds the second casing indication from the first instrument. Two similar readings may trace back to one source. Inspect the separate P2 reference. |
| **Armageddon · all five** | Applies the five primary training interventions together. For a first investigation, select a single checkbox so you can follow its effect. |
| **Queue question on latest window** | Stages the visitor’s question about the current observations. A fresh model investigation needs an appropriate owner policy, a live session and the displayed review/send action or a separately authorized automatic shift. |

![Instructor controls showing condition checkboxes, time controls and adjustment sliders](media/06-station-controls.png)

![The local training receiver has verified the note and enabled Acknowledge receipt](media/07-station-readback.png)

*After **Check receiver**, read the verified outcome. **Acknowledge receipt** records that you saw it.*

**Optional model investigation.** In **Ask about the shift**, the simulator and the model have separate controls. A signed-in owner can choose a case, select **Review frozen input** when it becomes available and inspect the exact observation before sending. **Unattended investigation shift** displays a role-attempt budget and an **Authorize and start shift** button when eligible. Read any visible checkboxes carefully. One can permit local training actions such as pausing P1 transfer. Another can let a shift close a case with uncertain delivery and continue to other cases. The walkthrough above uses the local training receiver and has no physical plant connection.

## Follow the stock count from 27 to 19 in Warehouse

From **Green home**, choose **Open Warehouse**. The heading is **Optical Workshop Inventory**.

| Choose | What you see | New model call |
| --- | --- | --- |
| **Explore recorded example** | Two saved results. The first counts 7 loose filters plus 5 boxes of 4, giving 27. In the revision the stores record says 3 boxes. The loose count stays 7, so the revised total is 19. Expand **Source documents and recorded result IDs** for the original and revised records. | Zero |
| **Start inventory task** | An editable, ordinary **New task** draft with the workshop question, the **Compare** profile and three attachments. | Zero to prepare the draft |

![Warehouse recording showing both filter counts and the control for starting a new task](media/03-warehouse-recorded.png)

The draft contains **bench.txt** (7 usable pieces), **packing.txt** (4 pieces per box) and **stores.txt** (5 usable boxes). It asks for the number of usable optical filters and an explanation of the contributions and uncertainty. If another draft already has attachments or is under review, finish it or remove its files before opening the warehouse starter.

![An editable warehouse draft with three separate source files, a question and an answer criterion](media/04-warehouse-draft.png)

To get a fresh answer, follow the owner-authorized steps below. After an eligible saved answer to the supplied warehouse question, **Revise to three boxes** opens a linked draft with the updated stores record and the same loose count and pack size. Review this second draft before sending it. The recording remains available regardless of whether you choose to run a new task.

## Ask your own question with New task

1. From **Green home**, choose **New task with files**. Type the request in **What would you like Radik to do?** A workable first question is “Compare these two notes and identify the quantity that changed.”
2. Choose **Choose files** or drag the files into the drop area. Green accepts up to four nonempty UTF-8 text files of up to 16 KiB each. Each row shows the filename and byte count. **Remove** takes that file out of the draft.
3. Select **Task profile** and read **Answer criterion**. **Compare** suits multiple records, **Explain** suits an explanatory question, and **Verify** reveals **Statement to verify** for a specific claim. The listed local calculation profiles use their own specific input shapes. If Green offers a different profile, choose **Use detected profile** or **Edit question**.
4. You can stop here and explore the local interface. To request a fresh model answer, read the displayed owner policy and attempt allowance. Choose **Approve the displayed owner policy → Create workspace** if prompted, then **Start live session**. Use your own account if sign-in is requested.
5. Choose **Review task and files** when available. The **Review the exact input** screen lets you inspect the task and the attached content. **Edit task** returns to the draft. **Send** submits it under the current owner policy.
6. Once Green completes the task, inspect the **Outcome** and the recorded execution or evidence tabs that are available for the result. Eligible file results offer **Revise this result**. **Task history** becomes available when this workspace has accessible saved results. Choose **End live session** when finished and **Quit cockpit** to exit.

The field release’s one-Mac acceptance exercised the local station notification, the warehouse recording and the editable three-file inventory draft without external model calls. A fresh model answer depends on the owner’s account, consent and available allowance.
