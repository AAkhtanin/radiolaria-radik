#!/bin/sh
# Local preparation for the fixed Green Owner SSH alias. Sends no data.
set -eu
umask 077
export PATH=/usr/bin:/bin
fail() { printf '%s\n' "$*" >&2; exit 1; }
test "$(id -u)" != 0 || fail 'Run as the Mac owner, without sudo.'
test "$#" -le 1 || fail 'Usage: ./connect.command vps.example.org'
host=${1-}
if test -z "$host"; then
    printf 'Verified server name or IPv4 address: '
    IFS= read -r host
fi
case "$host" in ''|[-.]*|*[!a-zA-Z0-9.-]*|*..*|*.|*-) fail 'Use a verified name or IPv4 address without a username, spaces or port.' ;; esac
test "${#host}" -le 253 || fail 'Server name is too long.'
base="$HOME/.ssh"
key="$base/green-owner-rc2"
config="$base/config"
test -d "$base" && test ! -L "$base" || fail 'First verify the server with your administrator.'
test -f "$base/known_hosts" && ssh-keygen -F "$host" -f "$base/known_hosts" >/dev/null || fail 'This host must first be verified and saved in known_hosts by the owner.'
for file in "$key" "$key.pub" "$config"; do
    test ! -L "$file" || fail 'Symbolic link found. Have your administrator review the connection.'
done
if test -e "$config"; then
    test -f "$config" && test -r "$config" && test -w "$config" || fail 'Unable to update the owner configuration.'
    if grep -iq 'green-owner-rc2' "$config"; then fail 'Alias already configured. No change made.'; fi
fi
if test -e "$key" || test -e "$key.pub"; then fail 'A key already exists. No change made.'; fi
if ! ssh -G green-owner-rc2 </dev/null 2>/dev/null | awk '
    $1=="hostname" && $2=="green-owner-rc2" { plain=1 }
    $1=="proxycommand" || $1=="proxyjump" || $1=="remotecommand" || $1=="localcommand" { conflict=1 }
    END { exit (!plain || conflict) }'
then fail 'An existing SSH rule conflicts. Ask the administrator to review it.'; fi
ssh-keygen -q -t ed25519 -C green-owner-rc2 -N '' -f "$key" </dev/null
cat >> "$config" <<ALIAS

# Green RC2 owner connection
Host green-owner-rc2
  HostName $host
  User green-owner-rc2
  Port 22
  IdentityFile ~/.ssh/green-owner-rc2
  IdentitiesOnly yes
  IdentityAgent none
  BatchMode yes
  StrictHostKeyChecking yes
  UpdateHostKeys no
  ClearAllForwardings yes
  RequestTTY no
  ControlMaster no
  ControlPath none
  PreferredAuthentications publickey
  ForwardAgent no
  ForwardX11 no
ALIAS
ssh -G green-owner-rc2 </dev/null 2>/dev/null | awk -v target="$host" '
    $1=="hostname" && tolower($2)==tolower(target) { host=1 }
    $1=="user" && $2=="green-owner-rc2" { user=1 }
    $1=="port" && $2=="22" { port=1 }
    $1=="identityfile" && $2=="~/.ssh/green-owner-rc2" { key=1 }
    $1=="identitiesonly" && $2=="yes" { ids=1 }
    $1=="batchmode" && $2=="yes" { batch=1 }
    $1=="stricthostkeychecking" && ($2=="true" || $2=="yes") { strict=1 }
    END {exit !(host && user && port && key && ids && batch && strict)}' || fail 'Another SSH setting has priority. Keep the new files and ask your administrator to review the green-owner-rc2 block. Do not bind a key yet.'
printf 'Give your server administrator only this PUBLIC file:\n%s.pub\n' "$key"
ssh-keygen -lf "$key.pub"
