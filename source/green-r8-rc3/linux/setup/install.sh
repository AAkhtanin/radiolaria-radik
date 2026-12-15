#!/bin/sh
# R8-RC3 fresh installation. No pull, enable, account changes or publication.
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 077
die() { printf '%s\n' "$*" >&2; exit 1; }
test "$(id -u)" = 0 || die 'Run this installation with sudo on your own server.'
test "$(uname -sm)" = "Linux aarch64" || die 'Requires Linux arm64.'
src=$(CDPATH= cd -P -- "$(dirname -- "$0")/../radik-green-rc2" && pwd)
dst=/opt/radik-green-rc2
unit=/etc/systemd/system/radik-green-rc2.service
image='python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56'
digest=cedbdf1f8f51a784e34f0ab7255f8d3c71bc64439ace4640f748bf0bac555f2e
for f in "$dst" "$unit"; do
    if test -e "$f" || test -L "$f"; then die "Already exists: $f. No upgrade attempted."; fi
done
for p in /usr/bin/python3 /usr/bin/docker /usr/bin/systemctl /usr/bin/sha256sum /usr/bin/stat /usr/bin/sudo /usr/sbin/visudo; do
    test -x "$p" || die "Missing prerequisite: $p"
done
test "$(systemctl show radik-green-rc2.service --property=LoadState --value)" = not-found || die 'Service name taken.'
for db in passwd group; do
    for value in 10001 green-owner-rc2; do
        getent "$db" "$value" >/dev/null && die "Reserved account or ID already in use: $value" || test "$?" = 2
    done
done
test -d /opt && test ! -L /opt || die 'Requires an existing /opt directory.'
test "$(df -Pk /opt | awk 'END{print $4}')" -ge 1048576 || die 'Allow 1 GiB or more under /opt.'
docker_local() { /usr/bin/docker --host unix:///var/run/docker.sock "$@"; }
names=$(docker_local ps -a --filter 'name=^/radik-green-rc2$' --format '{{.ID}}')
test -z "$names" || die 'Container name taken.'
test "$(docker_local image inspect "$image" --format '{{.Os}}/{{.Architecture}}')" = linux/arm64 || die 'Cache the exact arm64 image from the guide first.'
layers=$(docker_local image inspect "$image" --format '{{range .RootFS.Layers}}{{println .}}{{end}}')
test "$layers" = 'sha256:055ab12bd547e17a0630037f06a186cf405e3f61bb03a614562ca8f5ab52a8be
sha256:753e476ed7f12ee33c3133a60e1e8dbb43d4cc28159abd3f97defc4092025e77
sha256:092e7c3a12ec4da5f81a42cfbec9abba39d501faebb61baea4b8e9e6b8c4895e
sha256:ef2a4cea11ecc7d69fabf109d73edffce7c5139ada3c4a2da7e7ec3726e76885' || die 'Unexpected image layers.'
docker_local run --pull=never --rm --network none --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges --read-only "$image" /usr/local/bin/python3.14 -ISB -c '
import sys,ctypes
if sys.version_info[:3]!=(3,14,7) or ctypes.CDLL(None).syscall(444,0,0,1)<5:
    raise SystemExit("Requires CPython 3.14.7 and Landlock ABI 5 or later.")
ctypes.CDLL("libseccomp.so.2")'
# Copy exactly the signed-off source set into fresh, root-owned storage.
mkdir -m 0700 "$dst"
cd "$dst"
cp -R --no-preserve=ownership,mode -- "$src"/. .
test -z "$(find . ! -type f ! -type d -print -quit)" || die 'Unexpected link or file type.'
test "$(find . -type f | wc -l)" -eq 524 || die 'Incomplete package.'
printf '%s  SHA256SUMS\n' "$digest" | sha256sum --strict -c -
sha256sum --strict --quiet -c SHA256SUMS
find inputs -type d -exec chmod 0755 {} +
find inputs -type f -exec chmod 0644 {} +
chmod 0755 start attach
install -d -m 0700 -o 10001 -g 10001 state
install -m 0644 radik-green-rc2.service "$unit"
systemctl daemon-reload
systemctl start radik-green-rc2.service
if ! /usr/bin/python3 -ISB - <<'CHECK'
import json, subprocess, time
from pathlib import Path
log = Path('state/events.jsonl')
while subprocess.run(['systemctl','is-active','--quiet','radik-green-rc2.service']).returncode == 0:
    if log.is_file():
        lines = log.read_bytes().split(b'\n')[:-1]
        if any(json.loads(line).get('event') == 'ready' for line in lines):
            subprocess.run(['/usr/bin/python3','-ISB','check_instance.py'], check=True, stdout=subprocess.DEVNULL)
            break
    time.sleep(1)
else:
    raise SystemExit('Green stopped before it reported readiness.')
CHECK
then
    systemctl stop radik-green-rc2.service
    die 'Startup check failed. Storage preserved. Inspect this unit before continuing.'
fi
printf '%s\n' 'Linux Green is ready. No listing has been published. Continue with the owner connection.'
