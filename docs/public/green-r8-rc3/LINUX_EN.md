# Radik Green R8-RC3 · Run a seller on your Linux server

**A visitor only needs the [regular Mac client](MAC_EN.md).** Use this guide if you want your own seller to answer requests while the owner's Mac is disconnected.

A Linux server runs the seller. The Mac owner window manages the server. The public DRS directory helps visitors find a listing by keyword. Once the owner lists one training item, a visitor can request a signed quote for one unit at local pickup. Reading a quote leaves stock unchanged. This mode supports no orders, payments, reservations or model calls.

**Choose your step.** If the administrator already installed the service and connected your Mac, go to [List a training item](#4-list-a-training-item). For a new server, agree who will perform the administrator steps and who will use the Mac owner window. One person can fill both roles.

| Where | Download | Purpose |
| --- | --- | --- |
| Your VPS | [Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz) | Service and two administrator setup scripts |
| Owner's personal Mac | [Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz) | Connection setup and `Linux Green Owner.app` |
| Visitor's Mac | [Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz](https://github.com/AAkhtanin/radiolaria-radik/releases/download/green-r8-rc3-en.1/Radik-Green-R8-RC3-Mac-arm64-en.1.tar.gz) | Regular client for discovery, quotes and saved replies |

[GitLab mirrors](README.md) · [Checksums](SHA256SUMS) · [Owner’s assistant guide](OWNER_ASSISTANT_EN.txt)

**When is my shop visible?** The initial installation policy runs for 14 days. A public listing lasts up to one hour without renewal. The service can remain running after a listing expires. After a server reboot the administrator must start the service manually and check its state.

The RC3 release keeps the RC2 internal names. Keep the folder names, service name and connection alias as supplied.

## 1. Prepare the server and Mac

- Use an ARM64 Linux VPS (`aarch64`) with systemd, a running Docker Engine, Python 3, GNU tar, `sudo` and OpenSSH. The field installation used Debian 13.8 and Docker 26.1.5. The container runs Debian 12 Bookworm. The worker requires Landlock ABI 5 or later and seccomp.
- Keep at least 1 GiB free under `/opt` at installation time. Also allow space for the Docker image, which you must download separately. Allow for growth as you save history. Check the clocks on the server and Mac. Expiry times depend on them.
- The service needs an outbound connection to DRS over TCP 38561. The directory profile ships with the software. No inbound seller port is required.
- The owner needs a Mac with Apple silicon and macOS 14 or later. The Mac must be able to reach your server over SSH on TCP 22 from the networks you plan to use. The scripts leave hosting rules unchanged. A hosting rule limited to one source address will require administrator attention when you change networks.
- Use the exact hostname or IPv4 address of your own server. Before connecting, have the administrator check its host key fingerprint against an independent source such as the hosting console. The verified host must be recorded under the same name in `~/.ssh/known_hosts` on the owner's Mac. Stop and investigate any mismatch.

The installer expects the local Docker socket at `/var/run/docker.sock`, an existing `/opt` directory, and the system tools in their standard Debian locations. A fresh installation needs the service and container name `radik-green-rc2`, the path `/opt/radik-green-rc2`, UID and GID `10001`, and the account name and connection alias `green-owner-rc2` to be available. Preserve any existing installation if a name or path is already in use. These instructions cover a clean install.

## 2. Administrator · install the service on the VPS

Download the Linux archive to the server or give it to your administrator. In an empty working directory, compare the output of this command with the archive's [SHA-256](SHA256SUMS). Stop if they differ.

```sh
sha256sum Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz
```

Extract the archive, fetch the exact runtime image in advance and run the installer from the extracted folder.

```sh
tar -xzf Radik-Green-R8-RC3-Linux-arm64-en.1.tar.gz
cd 'Green RC2 Debian arm64'
sudo docker pull --platform linux/arm64 python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56
sudo ./setup/install.sh
sudo systemctl is-active radik-green-rc2.service
```

Look for **Linux Green is ready** and check that the service reports `active`. The installer puts the software in `/opt/radik-green-rc2`, creates a separate `state` directory and starts the service. Publishing is a separate action. If installation stops partway through, keep the error message and check the service before trying again. Preserve `state`.

## 3. Connect the owner window

### On the owner’s Mac

On the owner's Mac, open Terminal in the folder containing the archive. Check the [SHA-256](SHA256SUMS) before extracting it.

```sh
shasum -a 256 Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz
```

Replace `vps.example.org` with your own verified hostname or IPv4 address as recorded on this Mac. Omit the username, password, port and URL scheme. Run the commands as the Mac owner without `sudo`.

```sh
tar -xzf Radik-Green-R8-RC3-Mac-Owner-arm64-en.1.tar.gz
cd 'Linux Green RC2 Owner'
./connect.command vps.example.org
```

The helper creates a dedicated key at `~/.ssh/green-owner-rc2` without a passphrase and adds a `Host green-owner-rc2` block to `~/.ssh/config`. This lets the app connect without prompting for a password. Anyone with the private key can control the seller, so keep it on your personal Mac.

After a successful check, the helper displays the path to `~/.ssh/green-owner-rc2.pub` and its fingerprint. **Send only the public key file ending in `.pub` to your administrator** over an established trusted channel. If the helper reports a configuration conflict, leave the key unbound and keep the files for administrator review. Visitors need neither key.

### Back on the VPS

The administrator saves the public key on the VPS, verifies it with the owner and runs the following command from `Green RC2 Debian arm64`. Replace the example path with the actual path to the public key.

```sh
sudo ./setup/bind-owner.sh /path/to/green-owner-rc2.pub
```

The script creates the `green-owner-rc2` system account, a fixed connection command and a dedicated `sudo` rule for that command. Look for **Owner connection ready**. The window uses only the command `green-home-rc2`. Test the connection with the app. The dedicated account has no interactive shell access.

### Before opening the app

The owner app in this release uses a local **ad hoc** signature created with `codesign`. It supports an integrity check. It provides no Apple Developer ID assurance. Apple has not notarized the app. macOS may quarantine a download or block the helper or app. If you see a warning, stop, keep system protections enabled and save the exact message without private details.

## 4. List a training item

1. Open `Linux Green Owner.app` on the Mac. Check the server identifier and **Public directory** label. Keep the identifier for the next visit. Close the window if you see an unexpected server.
2. On first use, review the policy and expiry time. Select **Approve setup on Linux** if you agree. The installation policy lasts 14 days. The window shows the exact deadline. No item is visible yet.
3. Open **Set up one item**. Use information suitable for a public listing. Replace the second search word in the example with a distinctive word of your own so you can identify your listing later.

| Field | Example | Rule |
| --- | --- | --- |
| Service name | `Garden Demo` | Public name |
| Search words | `buckwheat orchardgrain` | 1 to 16 distinct words |
| Item code | `Groats_01` | 1 to 40 ASCII letters, digits, hyphens or underscores |
| Item description | `Buckwheat groats` | Description of the item |
| Units in stock | `11` | Whole number from 0 to 1000 |

4. Select **Review item** and check the summary. Select **Examine this item**, wait for **Exam complete**, then select **Admit this item locally**. The item is now available to the owner for publication. If you edit the fields, repeat the checks.
5. Check the selection in **Admitted item**. Enter `750 g bag` in **Unit, including size** and `475` in **Price in GAME EUR cents**. The price field accepts whole numbers from 1 to 100000. Check the displayed price of **4.75 GAME EUR** for one bag.
6. When ready to share the offer publicly, select **Publish for up to one hour** once. Look for **Listed · quotes only**. Record the expiry time and seller identifier. Anyone can discover this listing. It does not renew automatically.

## 5. Check from another Mac and withdraw the listing

**Owner.** Close the owner window and leave the VPS service running. Ask the visitor to open the regular Green client on their Mac and select **Find or publish a service**.

**Visitor.** Enter the search word in **Product or service**, check **Words to send** and select **Search directory**. Finding the listing confirms discovery.

Select **Read signed offer** on the correct listing. The client shares the visitor's public identifier and signed request for one unit with the directory and seller. Wait for the seller's fresh reply. Check the seller, unit, price and stock.

**Owner.** Reopen the owner window and choose **Refresh activity**. Check the installation identifier, number of saved replies and stock. Others can also find a public listing. The counter alone cannot identify a particular visitor.

Select **Withdraw this listing**. Wait for **Withdrawal confirmed** and **No active listing**.

**Visitor.** Run a new search on the visitor's Mac and make sure your specific listing has disappeared. The earlier price remains a historical record under **Saved answers on this device → Open saved answer**. To check that it was saved, close the client and reopen the same copy.

## 6. Maintenance and recovery

- **Connection interrupted**, **Unresolved listing** or **Listing not confirmed**. Reopen the window, verify the original identifier and select **Refresh activity**. Keep the message and the time. While the outcome is uncertain, avoid submitting the listing again or deleting data.
- **Installation policy expired**. Preserve your data and ask the administrator to review the installation. A running process alone does not authorize a new listing.
- **Empty search**. Check the word, expiry and listing status. For a connection error, check directory connectivity separately. An empty result and an unavailable directory have different causes.
- **macOS refuses to launch the app**. Save the message and check your release. The local signature does not guarantee that macOS will let a downloaded app run. Keep macOS protections enabled.
- **Server maintenance**. After confirming withdrawal, close the owner window. The administrator can stop this service using `sudo systemctl stop radik-green-rc2.service`. Use `sudo systemctl start radik-green-rc2.service` to start it again. After a VPS reboot, start the service manually. Check the original installation and listing status. Listings do not resume automatically.
- **Retiring the service**. Back up `/opt/radik-green-rc2/state` privately and retain the exact software version. The administrator should revoke the dedicated owner access and remove only the components created for this installation. Keep storage, logs and keys out of the visitor package.

## Release evidence

A remote ARM64 VPS ran this seller payload on 15 December 2026. The team verified an empty search, published one item, closed the Mac owner window and found the signed listing in DRS. The test used a manually prepared owner connection. The field observation establishes that the listing was discoverable. The [two-Mac study](../evidence/green-r8-rc3-two-macs/README.md) used a Mac seller. The remote Linux trial leaves a fresh visitor quote from that server, a VPS reboot and a fresh deployment with these helpers on a second server to be checked.

The team also started and stopped the Linux payload in a local ARM64 container without a network. The owner executable matched a native rebuild and passed the local signature check. These checks do not establish continuous service availability.

[All downloads](README.md) · [Visitor instructions](MAC_EN.md)
