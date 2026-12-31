# Radik Green M3.0 Preview 2 for Ubuntu

Open Personal Green to work with independent conversations, UTF-8 text and attachments. You can save drafts and run a local word count without an account or an internet connection. For a language model, connect your own eligible ChatGPT account. The M9 training market runs separately.

## Verify and open

Read [the dependency guide](DEPENDENCIES.md) first. This preview targets the tested Ubuntu Desktop 26.04.1 x86-64 configuration. Use an ordinary desktop account and a private, writable local directory where programs may run. Choose a permanent location before first use.

Download `Green-M3.0-Preview2-Ubuntu-amd64.tar.gz` and compare the output of the following command with the SHA-256 published for that exact file. Stop on any discrepancy.

```sh
sha256sum Green-M3.0-Preview2-Ubuntu-amd64.tar.gz
```

From the same download directory, run the following commands. The new folder must not already exist. If any step fails, keep the existing installations intact.

```sh
umask 077
mkdir -m 700 "$HOME/Green Preview 2" &&
tar -xzf Green-M3.0-Preview2-Ubuntu-amd64.tar.gz -C "$HOME/Green Preview 2" &&
cd "$HOME/Green Preview 2/Green-Ubuntu-amd64" &&
sha256sum --check --strict --quiet SHA256SUMS &&
./Green --check &&
./Green
```

To reopen Home, return to the same application directory and run `./Green`. Use **New window** inside Green for a second view. **Minimize** keeps the session running. Restore it from the desktop window switcher or the tray where supported. Close all Personal windows to exit. Use `./Green --status` to check whether the profile is still open.

## Try a local task

1. Choose **New conversation**, type `Blue sky Blue` and click **Submit**. Green saves the request and waits for approval.
2. Select **Set up executor** or the **Local** button. Click **Choose Python file** and select `Personal/runtime/personal/text_report.py` in the application directory. This example counts words. Review the selected file and its SHA-256. Use only code you trust.
3. Set the attempt count and duration, then click **Allow budget**. A local executor needs a budget of 1–20 attempts and 1–60 minutes. Review the request and click **Approve once**. Expect three words, two unique words and a file named `words.csv`.
4. Choose **Export** beside the file. Save to a new name outside the application directory. Existing files are protected from overwrite. Inspect unfamiliar results as plain text. Keep the original extension when exporting model files.
5. Start a second conversation and attach a UTF-8 document with the paperclip. Confirm local storage, then approve sharing separately for that attempt. The example counts the words in the files when files are present. For a structured request, use **New task with files** and supply a success criterion. Choose an executor suited to the task.
6. Close all Personal windows, reopen Green and select the first conversation in the sidebar. The saved result remains available. A new conversation starts empty. When continuing a topic, review **Use this saved answer** to include or omit one earlier question and answer. Earlier attachments stay local unless selected again.

The message limit is 2,048 UTF-8 bytes. Attach up to three UTF-8 text files of at most 16 KiB each. **Save draft** keeps a request locally. **Activity log** shows recent events across conversations.

## Optional ChatGPT connection

Choose **Model** → **Continue with ChatGPT**. Complete authorization in the system browser. Review the account, model and usage notice. Sign-in and model discovery contact the provider. No live response is claimed for this package.

- **Use ChatGPT plan** enables a session across conversations and windows. The default has no local message quota or session timer. Provider limits, credential expiry and network timeouts still apply. Eligible requests may consume plan usage or credits. Green does not enforce a price cap.
- **Send to ChatGPT** sends text immediately, including the selected context. Check the destination before pressing Ctrl+Enter. Requests with files require separate review and permission. To review every send, open **Optional limits with per-message review**, set both values and select **Start limited session**.
- **Stop** interrupts current work. **Model** → **Revoke** ends the permission. A sent request may still count. If the outcome is unknown, inspect usage before acknowledging it. Green does not resend automatically.
- **Switch to local** closes the model session. **Disconnect** removes saved credentials locally and requests revocation. Check app access in ChatGPT if revocation cannot be confirmed. A restart requires fresh authorization to spend, even if a saved registration remains.

## Practice on this computer

Open **Training market** in the sidebar or run `./Green --training`. In **My cases**, choose **Enable market**, **X can serve Rye** and **Check decision** at fee 51. Expect Rye+Y for 443. At 52 the coverage question leads to Rye+X for 420. Reopen the lesson to see the saved case. The next decision starts at 51.

For a separate risk exercise, close the lesson and run `./Training/Green risk` from the application directory. See `Training/QUICKSTART.md` for the inherited Preview 1 lessons. Its commands assume you are inside `Training`. A lost reply calls for checking the original record. Do not send a second request to clear a hold.

**PB-47 · Rehearsal** is a local print-shop exercise with synthetic documents. It does not list a service for another user. This Home offers no independent seller registration in a shared external directory. Training units have no monetary value.

## Upgrade, return to an earlier version or remove

- Export any results you need outside Green. For a complete private backup, close every window, including training, and preserve the entire installation with its permissions. Keep backups private. `Personal Data` may contain credentials, code and messages in local files without separate encryption. `Training/Profiles` holds the lesson history. Never share a used installation.
- Verify each new release and extract it beside the previous one in a fresh directory. Each version starts with separate data. Leave the original installation at its original path and keep the same Linux owner. There is no profile migration or history merge.
- To roll back, close the newer version and run the earlier launcher from its original folder. Reopen a saved conversation or training case there. A backup must retain the original version, path, owner and permissions. An exported report alone cannot restore a conversation.
- To remove one version, review outstanding work and disconnect any linked account first. Close all its windows. Delete only that version's directory when you are ready to discard its local history. Exported files and other installations remain separate. The portable application installs no system service.

## Source and license

This Ubuntu edition was modified on 31 December 2026 to combine Personal Green, optional model sessions, local seller rehearsal and separate training. Radik Green is distributed under the GNU Affero General Public License version 3, without warranty. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt). The corresponding source and build scripts are in `Green-M3.0-Preview2-Ubuntu-source.tar.gz`.

The preserved upstream notices describe a different installer, tag, bundled Python and wheels. This Ubuntu edition uses system packages and includes no such interpreter, wheels or installer.
