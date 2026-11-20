Radik Green Mac Pilot

Verified platform
Apple Silicon (arm64), macOS 26.5.2, and the exact Homebrew CPython 3.14.5
prerequisite below were exercised on one Mac. Python is supplied separately.
The shipped source and Python runtime surface are verified before execution.

/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14/bin/python3.14

Open the pilot
1. Download the installer from the GitLab Release assets and unpack it in a
   writable folder. Spaces in the path are supported.
2. Open Radik Mac Pilot/OPEN_RADIK.command. From Terminal in the extracted folder:
      open 'Radik Mac Pilot/OPEN_RADIK.command'
   First launch installs the pinned offline wheel set into this local copy.
3. Use Recorded / Examples, then Airfare · baggage price changed. The fictional
   fare sheets and calculated comparison are available immediately.

Create a workspace and send a task
1. Select New task. On first use, review the local policy and select Create
   workspace. Keep the generated Radik Green Workspace beside the application
   folder. Reopening the same copy keeps the task history and accounting.
2. Select Start live session. When needed, use the official owner authorization
   opened by Radik to sign in to your own account. Enter your credentials only
   on the provider's authorization page.
3. Enter a question and choose or drop one to four UTF-8 text files, each up to
   16 KiB. Review task and files shows the exact text before you choose Send.
   Use material appropriate to share with your own model provider.
4. Use the Task Inspector to read completed roles and the accepted outcome.
   End live session closes the working session when it is ready for input.
   Quit cockpit closes the local service. Closing a tab leaves it running.

The initial policy allows 18 role attempts cumulatively and up to nine per
session, with an expiry 14 days from first setup. Ordinary cold tasks can
use three roles. The browser and terminal are informational with E0 and SAVE0.
Reopening or reinstalling the same workspace preserves its policy and history.
The RUN and RUN --cockpit terminal modes remain available with --data-root
pointing to the same local workspace.

Check scope
The public Example is based on the bundled fictional source texts. The live
packaged check used an isolated provider fixture on this Mac. This establishes
the observed browser, persistence and restart behavior. Live sign-in on the
owner's account and operation on a second Mac remain to be checked.
