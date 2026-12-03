#!/bin/sh
# Run on the server after the reviewed release files have been installed under /opt.
set -eu
[ "$(id -u)" = 0 ] || { echo "Run as the service administrator." >&2; exit 1; }
[ "$#" = 1 ] || { echo "Usage: install-worker.sh public-vps-ipv4" >&2; exit 2; }
public_address=$(/usr/bin/python3 -I -c 'import ipaddress,sys; raw=sys.argv[1]; addr=ipaddress.IPv4Address(raw); assert addr.is_global and not addr.is_multicast and str(addr)==raw; print(addr)' "$1")
platform=/opt/radik-selfserve
for file in "$platform/Host/room_worker.py" "$platform/Host/room_admin.py" "$platform/Host/selfserve/player_sshd.conf" "$platform/Mac_client/candidate/BUILD.json"; do
  test -f "$file" || { echo "Missing release component: $file" >&2; exit 1; }
done
getent group radik-selfserve-players >/dev/null || groupadd --system radik-selfserve-players
getent group radik-lobby >/dev/null || groupadd --system radik-lobby
id radik-lobby >/dev/null 2>&1 || useradd --system --gid radik-lobby --no-create-home --shell /usr/sbin/nologin radik-lobby
install -d -o root -g root -m 0755 /var/lib/radik-selfserve /var/lib/radik-selfserve/player-keys
install -d -o root -g radik-lobby -m 0750 /var/lib/radik-selfserve-worker /var/lib/radik-selfserve-worker/results
install -d -o root -g root -m 0700 /var/lib/radik-selfserve-worker/worlds
install -d -o radik-lobby -g radik-lobby -m 0700 /var/lib/radik-selfserve-lobby /var/lib/radik-selfserve-lobby/jobs
install -d -o root -g root -m 0755 /etc/radik-selfserve
printf 'RADIK_PUBLIC_IPV4=%s\n' "$public_address" > /etc/radik-selfserve/worker.env
chmod 0600 /etc/radik-selfserve/worker.env
/usr/sbin/sshd -t -f "$platform/Host/selfserve/player_sshd.conf"
install -m 0644 "$platform/Host/selfserve/worker.service" /etc/systemd/system/radik-room-worker.service
install -m 0644 "$platform/Host/selfserve/player-sshd.service" /etc/systemd/system/radik-player-sshd.service
systemctl daemon-reload
systemctl enable --now radik-player-sshd.service radik-room-worker.service
systemctl is-active radik-player-sshd.service radik-room-worker.service
