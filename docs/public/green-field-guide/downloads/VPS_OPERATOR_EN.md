# Open a field room

The operator needs a registered Linux/arm64 VPS, Docker Engine and privileged SSH with the verified Ed25519 host key. Participants use outbound SSH to that endpoint. The per-world directory and relay listen on the server's loopback. Participants need no inbound ports. Keep the operator configuration, operator work folder and the three invitations private.

From the extracted kit, prepare a private vps.json containing address (numeric public IPv4), port, user, identity (local SSH identity file path), known_hosts (local pinned host-key file path) and fingerprint (independently checked SHA256 host fingerprint). Use the preprovisioned Linux/arm64 DRS and relay base images. The operator needs Docker, Python 3 and OpenSSH on the VPS. Green constructs a per-world directory using the packaged service and its inventory. Give every participant the same public installer, including the organizer if also playing.

Collect each public card from **Save my player card**. Confirm each player's current public IPv4 privately. Arrange the cards in A/B/C order. The room field files are personal. Run the following from the top-level kit with paths and source addresses supplied at the meeting. Use a fresh non-existent round folder outside the kit.

```sh
/usr/bin/python3 -B Host/field_round.py "$HOME/Private Radik/Round A" \
  --vps "$HOME/Private Radik/vps.json" \
  --player "$HOME/Private Radik/Card A.radik-player" "$PLAYER_A_IPV4" \
  --player "$HOME/Private Radik/Card B.radik-player" "$PLAYER_B_IPV4" \
  --player "$HOME/Private Radik/Card C.radik-player" "$PLAYER_C_IPV4"
```

Keep this Terminal window open while playing. Give each named player only their own Player A/B/C.radik-room. All three can use the same uplink, with a distinct key per player. Each installation generates its private player, transport and business keys locally. The join window is 40 minutes. The session ends two hours after issuance; published menus, wallet requests and approvals have their own shorter validity. While the original room and its authority remain active, reconcile an uncertain order by its original ID. Once the original authority closes, keep its recorded disposition in history. A fresh room has separate admissions and balances. Do not copy the data directory between players.

To close the current round from a second Terminal:

```sh
/usr/bin/python3 -B Host/field_round.py "$HOME/Private Radik/Round A" --close
```

To revoke a participant, use the same command with **--revoke-player B** in place of **--close**. Revocation closes that round for all three seats. Preserve the operator folder. After closing A, create a new **Round B** folder and send new invitations using the same public player cards and current public IPv4 addresses.

The operator can play any role using their own ordinary Green. Only the bank activates a tariff, the pizzeria accepts it, and the customer confirms the exact purchase. In a disconnected or closed room, inspect the original order and participant-local history. Record a genuinely unknown outcome as unknown.
