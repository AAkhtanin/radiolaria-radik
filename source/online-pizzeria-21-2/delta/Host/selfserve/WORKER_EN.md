# Player access and automatic room provisioning

The public HTTPS lobby accepts the three player cards and records the source IPv4 of each TLS connection. Room creation needs three distinct installation keys. The operator's Mac can be offline. The dedicated player SSH listener at TCP 2443 accepts participants' key-authenticated room commands and pipes; administrative SSH on TCP 22 keeps its existing access policy. Only the player sshd reads this release's enrollment-key directory.

## Installation on the Linux arm64 VPS

1. Use the existing pinned role-relay image and the common DRS service. Install the reviewed server files as root-owned files under `/opt/radik-selfserve`. The worker needs `Host`, `Mac_client/candidate/BUILD.json`, Docker and the operating system's Python, OpenSSH server and account-management utilities. The common DRS container is `radik-shared-drs`. `/var/lib/radik-shared-drs/sockets` holds one protected Unix socket directory per tenant. The relay receives only its own directory.
2. Run `/opt/radik-selfserve/Host/selfserve/install-worker.sh PUBLIC_VPS_IPV4` once on the VPS. The argument is the server's own public IPv4, fixed in the distributed client configuration. No player enters an address. Configure the lobby TLS unit as documented separately.
3. Permit inbound public TCP 443 for the pinned HTTPS lobby and TCP 2443 for the player sshd in the provider and host firewalls. Retain the current management rule for TCP 22. Do not open any per-room business port. A participant changing Internet egress after accepting an invitation needs a new admission.
4. Check `systemctl is-active radik-room-worker radik-player-sshd` and the lobby service. For diagnostics use `journalctl -u radik-room-worker`: it records the random job ID and fixed failure classification. Private worker state lives beneath `/var/lib/radik-selfserve-worker/worlds`.

The worker allows three concurrent rooms and up to twelve fresh rooms in a rolling hour. Rooms live for at most two hours from provisioning, with up to forty minutes for the initial joins. Closed rooms retire their key grants, scoped container, key volume, room account and DRS admission. Closed job markers are retained for twenty-four hours to preserve retry behavior. This worker does not perform purchases or act for a domain owner.

## Maintenance

For a graceful drain, pause new lobby creation and allow active rooms to close. The shared DRS can keep serving enrolled rooms independently. Once the rooms have closed, stop the self-service worker, the dedicated player sshd and the lobby, and remove only the two public game-port rules. Existing operator-led rooms and management SSH are separate services. Archive any required evidence before decommissioning the host. For a routine worker restart use `systemctl restart radik-room-worker`; it recovers existing prepared rooms from its protected state.
