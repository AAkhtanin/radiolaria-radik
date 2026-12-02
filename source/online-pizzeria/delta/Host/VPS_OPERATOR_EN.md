# One Mac, three Green installations and a hosted directory

The VPS holds a dedicated per-world DRS and a role-restricted OpenSSH relay. Run Green independently for the pizzeria, bank and customer. The kitchen belongs to the pizzeria. Each role keeps its own private keys and application state. In the one-Mac exercise all three Green windows run on the Mac, and customer discovery, addressed sales traffic and both role tunnels use the real VPS.

## Operator setup

Use a Linux/arm64 VPS with Docker Engine, an SSH key already authorized to operate Docker and an independently verified Ed25519 host fingerprint. The two frozen 20.1 donor images must be available to the operator. On a Mac that already has the verified images, the Linux/arm64 index IDs are:

- `radik-network18-drs:lab` — `sha256:544b5586d78af1782762436862ed8194a6d514a3826023faa078ae7f1be7eae0`
- `radik-network18-relay:lab` — `sha256:16bf1d9e0d712f5f614aa8fd1852ef4391e1af8d5f4677d51cec4ec23316fec7`

Use Docker save/load over the operator’s pinned SSH connection when provisioning a new server. The backend checks the Linux/arm64 image configuration digests selected by those indexes and builds the current DRS layer from the source and inventory in this kit. The scoped relay and directory both bind inside the new world. The VPS publishes only random loopback ports, reached from the operator’s authorized SSH port. Existing DRS instances are separate.

Create a private local `vps.json` with your own connection details. Guest enrollment on a second physical Mac also requires privileged SSH management on that VPS and installed OpenSSH, Python 3 and /usr/bin/nc. Keep this file outside the application and outside all files given to guests.

```json
{
  "address": "YOUR_VPS_IPV4",
  "port": 22,
  "user": "YOUR_DOCKER_OPERATOR",
  "identity": "/absolute/path/to/your/operator/key",
  "known_hosts": "/absolute/path/to/your/verified/known_hosts",
  "fingerprint": "SHA256:OWNER_VERIFIED_ED25519_FINGERPRINT"
}
```

From the kit directory, make an empty private world folder. Initialize it using a local Python 3. The bundled macOS Python at `Mac_client/candidate/support/cpython/bin/python3.14` also works.

```sh
mkdir -m 700 MyWorld
python3 -B Host/world_host.py init MyWorld --vps-config /absolute/path/to/vps.json
```

The output file `MyWorld/online-host-setup.json` is public material for the operator’s Green UI. It includes the directory identity and the assigned local service ports. On the pizzeria Mac reserve loopback port 29443 for the hosted directory route. Actions belong to the role identified on each Green screen.

1. In **Online Pizzeria**, select **Create a world as the pizzeria and kitchen**, open `online-host-setup.json`, choose **Create as Pizzeria**, and then **Start my kitchen**. Export the public merchant document as `merchant.json`. Run `python3 -B Host/world_host.py offer MyWorld merchant.json`. Give the resulting `guest-offer.json` to the customer and verify its SHA-256 independently. On the separate bank installation choose **Join a host as a customer or bank**, open the same offer, set the local bank service port to the value of `ports.bank` in `online-host-setup.json`, and choose **Join as Bank**. Export the public bank document as `bank.json`.
2. The guest imports the offer, chooses **Join as Customer** and exports their guest request. Verify its fingerprint with the guest. Run `python3 -B Host/world_host.py register MyWorld guest.json bank.json`.
3. In a second operator Terminal run `python3 -B Host/world_host.py forward MyWorld` and keep it open. It supervises one operator gateway and independent transport identities for the bank and pizzeria. The guest’s own Green opens its separately pinned customer connection. The relay assigns only the bank listener to the bank key and the merchant and kitchen listeners to the merchant key.
4. Import `MyWorld/issue-peers.json` at the pizzeria and issue admission. Save the signed export as `issued.json`. Run `python3 -B Host/world_host.py enroll MyWorld issued.json`. Admit the kitchen and bank with the issued file. Have the bank export its sealed training instrument. Run `python3 -B Host/world_host.py deliver MyWorld sealed.json`. Give the guest only `redeem-guest.json`. Publish the merchant menu with the resulting activation pin, and review and accept the tariff in the appropriate role windows.
5. Read the public menu, propose a basket and confirm using the customer window. Reconcile any uncertain outcome before sending another business request. Use the role windows for the next independently approved order in the same running world.
6. Run `python3 -B Host/world_host.py report MyWorld` before closing the game to collect the remote directory’s request and response digests. Use `python3 -B Host/world_host.py revoke MyWorld` to end guest access and stop this world, or `close MyWorld` to stop its hosted processes. Stop the operator forward with Ctrl+C. The isolated per-world volume retains history on the VPS.

The published guest offer in this configuration names a loopback port. On the operator Mac, the operator forward supplies that port. A guest on a different physical Mac needs their own authorized bridge to the same relay. Field guest setup is described in FIELD_GUEST_EN.md. The SSH transport scopes a connection; the game separately enforces mTLS, owner admission, effect scope, expiry, cart binding and signed records.
