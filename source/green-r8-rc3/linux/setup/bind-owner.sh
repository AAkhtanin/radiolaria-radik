#!/bin/sh
# Bind a fresh, dedicated public key to the Green owner transport.
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
die() { printf '%s\n' "$*" >&2; exit 1; }
test "$(id -u)" = 0 && test "$#" = 1 || die 'Usage: sudo ./setup/bind-owner.sh /path/to/green-owner-rc2.pub'
case "$1" in *.pub) ;; *) die 'Expected a public .pub file.' ;; esac
test -f "$1" && test ! -L "$1" && test "$(stat -c %s -- "$1")" -le 256 || die 'Invalid public file.'
pub=$(cat -- "$1")
test "$(printf '%s\n' "$pub"|wc -l)" -eq 1 || die 'Only one public key is supported.'
printf '%s\n' "$pub" | grep -Eq '^ssh-ed25519 [A-Za-z0-9+/]{68} green-owner-rc2$' || die 'Use the public key made by connect.command.'
printf '%s\n' "$pub" | ssh-keygen -lf -
app=/opt/radik-green-rc2
user=green-owner-rc2
home=/var/lib/green-owner-rc2
entry=/usr/local/sbin/green-owner-rc2
grant=/etc/sudoers.d/green-owner-rc2
test "$(stat -c '%u:%a' "$app")" = 0:700 || die 'Expected the root-owned installation from install.sh.'
cd "$app"
printf '%s  SHA256SUMS\n' 'cedbdf1f8f51a784e34f0ab7255f8d3c71bc64439ace4640f748bf0bac555f2e' | sha256sum --strict -c -
sha256sum --strict --quiet -c SHA256SUMS
systemctl is-active --quiet radik-green-rc2.service
/usr/bin/python3 -ISB check_instance.py >/dev/null
for n in "$home" "$entry" "$grant"; do
    if test -e "$n" || test -L "$n"; then die "Already configured or occupied: $n"; fi
done
for db in passwd group; do
    getent "$db" "$user" >/dev/null && die 'Account name taken.' || test "$?" = 2
done
test -d /etc/sudoers.d && test -d /usr/local/sbin || die 'Missing sudoers.d or local sbin directory.'
visudo -cq
useradd --system --no-create-home --home-dir "$home" --user-group --shell /bin/sh "$user"
test "$(passwd -S "$user" | cut -d' ' -f2)" = L
test "$(id -Gn "$user")" = "$user"
test "$(id -u "$user")" != 10001 && test "$(id -g "$user")" != 10001
install -d -m 0750 -o root -g "$user" "$home" "$home/.ssh"
set -C
cat > "$entry" <<'GATE'
#!/bin/sh
set -eu
test "$#" -eq 0
if test "$(/usr/bin/id -u)" != 0; then
    test "$(/usr/bin/id -un)" = green-owner-rc2
    test "${SSH_ORIGINAL_COMMAND:-}" = green-home-rc2
    exec /usr/bin/sudo -n -- /usr/local/sbin/green-owner-rc2
fi
exec /usr/bin/env -i HOME=/root PATH=/usr/bin:/bin LANG=C SSH_ORIGINAL_COMMAND=green-home-rc2 /opt/radik-green-rc2/attach
GATE
chmod 0755 "$entry"
printf '%s\n' 'green-owner-rc2 ALL=(root) NOPASSWD: /usr/local/sbin/green-owner-rc2 ""' > "$home/sudo-rule"
chmod 0440 "$home/sudo-rule"
visudo -cf "$home/sudo-rule"
mv "$home/sudo-rule" "$grant"
visudo -cq
printf 'restrict,command="/usr/local/sbin/green-owner-rc2" %s\n' "$pub" > "$home/.ssh/authorized_keys"
chown root:"$user" "$home/.ssh/authorized_keys"
chmod 0640 "$home/.ssh/authorized_keys"
printf '%s\n' 'Owner connection ready. Open Linux Green Owner on the designated Mac.'
