# An invited customer on a second Mac

The second Mac needs the same release and the operator's two public offer files. The pizzeria and bank can run on the operator’s Mac. The customer's Mac may be behind one or multiple NAT gateways. It makes an outbound SSH connection to the VPS. The operator's opening of the world and the guest’s application admission are separate decisions.

## Guest

1. Ask the operator for `guest-offer.json` and `field-offer.json`. Compare both file fingerprints with the operator using your agreed second channel.
2. Double-click `Host/Open guest connection.command`. Select the field offer in Finder. Keep the resulting Terminal window open and send only the generated `field-request.json` to the operator. Terminal prints its location and fingerprint. The private key stays in your own macOS user storage.
3. Open `Mac_client/Open Green.command`, choose **Online Pizzeria → Join a host as a customer or bank**, import `guest-offer.json`, choose **Join as Customer**, and send the public invitation request from Green to the operator. When the operator returns `redeem-guest.json`, import it, redeem the admission and import the signed tariff agreement. Choose Read current menu. The local guest bridge accepts connections only on 127.0.0.1 and only until the field offer expires.
4. At the end choose Quit cockpit, then close the guest bridge with Ctrl+C. Keep your own Green installation for its read-only history.

## Operator

1. With your per-world VPS and `guest-offer.json` ready, run `python3 -B Host/field_gateway.py offer MyWorld`. The field offer lives for 40 minutes. Give both offers to the invited person and verify their fingerprints.
2. Add a narrowly scoped provider firewall rule allowing this guest's current public IPv4 /32 to reach your existing SSH port. Keep the operator’s separate access rule. Confirm both guest request fingerprints with your guest. Register the game customer and bank as usual. The world relay's actual VPS port is now recorded in your own `relay-bindings.json`.
3. Run `python3 -B Host/field_gateway.py admit MyWorld /path/to/field-request.json GUEST_PUBLIC_IPV4`. This creates one unprivileged, world-specific gateway account on the VPS. Its root-owned authorized key requires this source IP, expires with the field offer, disables forwarding/PTY/agent/X11, and runs only a fixed byte stream to this world's loopback guest SSH port. The server needs OpenSSH, Python 3 and /usr/bin/nc. There is no guest shell and no operator key transfer. Grant the separate Green customer admission through the pizzeria and bank controls.
4. End the game with `python3 -B Host/world_host.py revoke MyWorld`, which stops the active world transports. Then use `python3 -B Host/field_gateway.py revoke MyWorld` to disable future outer connections and expire the scoped account. Remove only the guest /32 rule you created. Provider rules are managed by the operator.
5. Field acceptance in an independent network, including first download and the browser join on the second Mac, remains pending. It requires that participant to perform the join from their own network. Record their OS/CPU, first-run Finder behavior, connection result, signed menu and checkout receipts. Read back from the guest installation after closing Green.

The default click-to-open route assumes a single guest on the second Mac and the two merchant-side services on the operator's Mac. Membership and historical file checks are carried out by Green after transport is established.
