# Download Radik Green for Mac

**Archived field guide · Green 21.1-field.2.** These steps use the 21.1 kit. For room codes, see [Green 21.2 player guides](../online-pizzeria-21-2/README.md#choose-your-player-guide) or the [Green 21.3 guide](../online-pizzeria-21-3/README.md). For Personal Green, [choose a release](../RELEASES.md).

**Online Pizzeria 21.1-field.2** includes the three-player online game, Oil Station, Warehouse and the ordinary Green task editor. All three players download the same file.

[Download Green for Apple Silicon — 38.1 MB](https://github.com/AAkhtanin/radiolaria-radik/releases/download/online-pizzeria-21.1-field.2/Radik_Online_Pizzeria_21.1-field.2_Mac_arm64.tar.gz)

[Release on GitHub](https://github.com/AAkhtanin/radiolaria-radik/releases/tag/online-pizzeria-21.1-field.2) · [Download from the pinned installer commit](https://raw.githubusercontent.com/AAkhtanin/radiolaria-radik/e6c0452e4f59b62cc601518a030846eef9879972/docs/public/downloads/Radik_Online_Pizzeria_21.1-field.2_Mac_arm64.tar.gz) · [Checksum file](downloads/RELEASE_SHA256SUMS.txt)

| Before downloading | What to check |
| --- | --- |
| Mac | Select **Apple menu → About This Mac**. An Apple M-series chip takes the arm64 installer. Record the macOS version for the field test. The recorded rehearsal used an M3 Pro on macOS 26.5.2. |
| Account | The ordinary training game, local simulator and recorded stock example can be used without signing in to a model. Your own live Green task requires separate authorization. |
| Online game | An organizer must be running a room and must issue each player a personal invitation. Oil Station and the saved Warehouse example also work when the external directory is unavailable. |
| File | `Radik_Online_Pizzeria_21.1-field.2_Mac_arm64.tar.gz` · 38,073,174 bytes |
| SHA-256 | `76cc9a7162ef3d43f51c79b4e5c46c1235fb73db62268de33b8e2846db8d88cf` |

## What happens on the first launch

1. Download the archive. If your browser has already expanded it, look for the **Radik Online Pizzeria** folder. Otherwise double-click the archive in Finder. Keep the entire extracted folder somewhere you can write to. Keep using that copy for the second round and for history.
2. Open **Mac_client → Open Green.command**. A Terminal window starts the local application, and Green opens in your browser. Leave Terminal open while you use Green. The player does not type commands into that window.
3. If macOS blocks the downloaded launcher, first verify the file and its source. For a copy you trust, look in **System Settings → Privacy & Security** for **Open Anyway**, then review the confirmation. On a managed Mac an administrator may need to handle this. The two visitor Macs' exact first-launch prompts will be recorded at the field meeting.
4. In Green, choose your activity. For the online game select **Pizzeria & Kitchen**, **Bank** or **Customer**. Select **Save my player card**, send the public card to your organizer, wait for your personal invitation, then return to the role screen. Selecting a role at home prepares the join screen. Your seat is claimed when the room accepts **Join as …**. [Follow the game screen by screen](play-online.md)
5. If you are exploring alone, choose **Oil Station** or **Warehouse**. The [local guide](local-domains.md) explains which buttons show a recorded result, which change the simulator and which prepare a new task for your review.

![Green home with the Customer, Bank and Pizzeria & Kitchen seat buttons and the three local workspaces](media/01-green-home.png)

*The Online Pizzeria card on the left contains all three seats. The adjacent cards open Oil Station, Warehouse and the ordinary task editor.*

## Verify the file yourself

If you want to compare the hash manually, open Terminal in the folder containing the downloaded archive and run:

```sh
shasum -a 256 Radik_Online_Pizzeria_21.1-field.2_Mac_arm64.tar.gz
```

The first part of the output should match the 64-character SHA-256 above. The release source is distributed with the application, together with its license and third-party notices. [Pinned source map](https://github.com/AAkhtanin/radiolaria-radik/blob/2224d1b76d1ba13c151ab587f0cdc99f0ce93171/source/online-pizzeria-field/DELTA.json)

## What has been exercised

Three installations on one physical Mac played through a real Linux VPS. After the players changed seats, the second room accepted a new order. Independent verification counted 30 distinct Ed25519 signatures across the two rounds. The 21.1 rehearsal left the first visitor downloads, play on three physical devices and live price advice open. [The later three-Mac purchase](../evidence/green-21-2-field-drs/README.md) used Green 21.2. [Compare the experiments](../MILESTONES.md#the-pizzeria). [Field release XML](downloads/FIELD_REPORT.xml) · [Two-round field sheet](downloads/FIELD_SHEET_EN.md) · [Published checkpoints and presentation](checkpoints.md)
