# Radik Green M3.0 Preview 1 for Ubuntu

A local Home with the Mathematics 3.0 training market. Use an ordinary desktop account on the qualified Ubuntu 26.04 x86-64 environment. See [Dependencies](DEPENDENCIES.md) first. You need a graphical desktop, an executable local filesystem and a new, private directory. No service, network, browser account or other computer is required.

Download `Green-M3.0-Preview1-Ubuntu-amd64.tar.gz` and the matching `SHA256SUMS` from the same release. Verify the published digest independently. In the download directory, run the following commands. The first command selects only the application entry from the release file list.

```sh
awk '$2 == "Green-M3.0-Preview1-Ubuntu-amd64.tar.gz" {print}' SHA256SUMS | sha256sum --check --strict --quiet - &&
mkdir -m 700 "$HOME/Green Preview 1" &&
tar -xzf Green-M3.0-Preview1-Ubuntu-amd64.tar.gz -C "$HOME/Green Preview 1" &&
cd "$HOME/Green Preview 1/Green-Ubuntu-amd64" &&
sha256sum --strict --check --quiet SHA256SUMS &&
./Green --check &&
./Green
```

Choose **Enable market** and **X can serve Rye**. Leave **Negotiation · G4** at **51** and select **Check decision**. Expect Rye+Y at 443 without a question. Change the fee to **52**. The next check asks about coverage and recommends Rye+X at 420. Repeating it reuses the fact. Close the window and launch `./Green` again in the same directory. **Saved case** shows the prior terms. **Next decision** starts at G4 and 51.

For a second lesson, close the first window and run `./Green risk` in the same directory. The risk profile starts separately. Select **Enable market** on first use. Choose **X cannot serve Rye**, select **Risk review**, then click **Check decision**. A paid inquiry needs your approval and uses two training units. A used slot alone cannot establish delivery. To try recovery in this local lesson, approve two training units, select **Reply lost after record**, then **Send once**. Close and reopen `./Green risk`. Use **Check original status** once if offered. **Use saved receipt** completes local processing. With no status read left, stop and keep the case for review. There is no automatic retry. Recommendations never place an order.

Close the window before reopening the same profile. Use `./Green --status personal` to check it. The four profiles are personal, g4, risk and absent. The missing-record simulation can leave two training units on hold and block new cases in that profile. Use a separate disposable lesson for it. The first launch creates private local data in Profiles. Pick the final path before that launch. Keep this folder intact and private. Use a separate fresh extraction for another version and return to the original folder for its history. No profile migration is provided. Removing the folder removes its cases.

On first use, select **Enable market** separately in each profile. The profile menu shows **My cases** (personal), **Negotiation G4** (g4), **Risk review** (risk) and **Missing record** (absent). The English instructions here and in [BUILD.md](BUILD.md) cover the complete workflow. See QUICKSTART.md inside the application archive for an offline walkthrough. See [release notes](NOTICES.md) for this edition's build digest. If you downloaded the entire release directory, verify all its files with `sha256sum --strict --check --quiet SHA256SUMS` before use.
