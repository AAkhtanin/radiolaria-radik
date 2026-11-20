#!/bin/zsh
set -euo pipefail
MODE=run
INSTALL_ROOT=''
while (( $# )); do
  case "$1" in
    --preflight-only) MODE=preflight; shift ;;
    --install-only) MODE=install; shift ;;
    --status) MODE=status; shift ;;
    --collect) MODE=collect; shift ;;
    --install-root) (( $# >= 2 )) || exit 2; INSTALL_ROOT=$2; shift 2 ;;
    *) print -u2 'Usage: OWNER_INSTALL_AND_RUN.zsh [--preflight-only|--install-only|--status|--collect] [--install-root /absolute/owned/folder]'; exit 2 ;;
  esac
done
PACKAGE_ROOT=${0:A:h}
KIT="$PACKAGE_ROOT/DISTRIBUTABLE/Radik_Mac_Pilot.tar.gz"
EXPECTED_KIT=af026a86732c455233f5cf87656ff6e303c4b7599b73afc882c2c0304d1a1fb6
EXPECTED_BUILD=b5c9f2b7b44850d0041d850342796d3536d404ae8d83db40740fd953d307b594
PYTHON=/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14/bin/python3.14
CODE="$HOME/Applications/RadikMacPilot-English-b5c9f2b7"
DATA="$HOME/Library/Application Support/RadikMacPilot-English-b5c9f2b7"
if [[ -n "$INSTALL_ROOT" ]]; then CODE="$INSTALL_ROOT/code"; DATA="$INSTALL_ROOT/data"; fi
check_directory_chain() {
  local candidate=$1 current=/ segment
  local -a components
  [[ "$candidate" == /* && "$candidate" != */../* && "$candidate" != */./* && "$candidate" != */.. && "$candidate" != */. ]] || { print -u2 'An absolute directory without dot components is required.'; exit 2; }
  components=("${(@s:/:)candidate}")
  for segment in "${components[@]}"; do
    [[ -n "$segment" ]] || continue
    current="${current%/}/$segment"
    [[ ! -L "$current" ]] || { print -u2 "Symlink directory refused: $current"; exit 2; }
    [[ ! -e "$current" || -d "$current" ]] || { print -u2 "Non-directory component refused: $current"; exit 2; }
  done
}
check_directory_chain "$PACKAGE_ROOT"
check_directory_chain "$CODE"
check_directory_chain "$DATA"
[[ -f "$KIT" && ! -L "$KIT" && $(/usr/bin/shasum -a 256 "$KIT" | /usr/bin/awk '{print $1}') == "$EXPECTED_KIT" ]] || { print -u2 'Exact kit missing or changed; do not continue.'; exit 2; }
[[ -f "$PYTHON" && -x "$PYTHON" && ! -L "$PYTHON" && $(/usr/bin/shasum -a 256 "$PYTHON" | /usr/bin/awk '{print $1}') == 2477b47fa3ae65b9574eb18a15edb364e96948eaa1875ad3f1c80d780efc9c12 ]] || { print -u2 "Pinned arm64 CPython 3.14.5 prerequisite is unavailable: $PYTHON"; exit 2; }
verify_installed_code() {
  # The installed manifest cannot authorize its own changed entry scripts.
  # Compare every installed kit body, including BUILD/REVIEW, to trusted kit bytes.
  "$PYTHON" -I -S -B - "$KIT" "$CODE" "$EXPECTED_KIT" <<'PY'
import hashlib, io, os, stat, sys, tarfile
from pathlib import Path
archive, code, expected = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mode, s.st_nlink, s.st_uid, s.st_mtime_ns, s.st_ctime_ns)
def held_file(parent, name):
    before = os.stat(name, dir_fd=parent, follow_symlinks=False)
    assert stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid() and before.st_nlink == 1
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, 'rb') as source:
        opened = os.fstat(source.fileno()); body = source.read(32 * 1024 * 1024 + 1); after = os.fstat(source.fileno())
    assert stamp(before) == stamp(opened) == stamp(after) == stamp(os.stat(name, dir_fd=parent, follow_symlinks=False))
    assert len(body) == before.st_size <= 32 * 1024 * 1024
    return body
parent = os.open(archive.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try: body = held_file(parent, archive.name)
finally: os.close(parent)
assert hashlib.sha256(body).hexdigest() == expected
root = os.open(code, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    root_identity = os.fstat(root)
    assert root_identity.st_uid == os.getuid()
    with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as stream:
        members = stream.getmembers()
        assert len(members) == len({m.name for m in members}) == 227
        for member in members:
            assert member.isfile() and not member.name.startswith('/') and all(p not in ('', '.', '..') for p in member.name.split('/'))
            held = os.dup(root)
            try:
                parts = member.name.split('/')
                for part in parts[:-1]:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=held)
                    assert os.fstat(child).st_uid == os.getuid()
                    os.close(held); held = child
                assert held_file(held, parts[-1]) == stream.extractfile(member).read(), 'English installed source changed: ' + member.name
            finally: os.close(held)
    named = code.lstat()
    assert stat.S_ISDIR(named.st_mode) and (named.st_dev, named.st_ino) == (root_identity.st_dev, root_identity.st_ino)
finally: os.close(root)
PY
}
if [[ -e "$CODE" ]]; then
  [[ -f "$CODE/BUILD.json" && ! -L "$CODE/BUILD.json" && $(/usr/bin/shasum -a 256 "$CODE/BUILD.json" | /usr/bin/awk '{print $1}') == "$EXPECTED_BUILD" ]] || { print -u2 'Existing code has a different build; it will not be overwritten.'; exit 2; }
  verify_installed_code
elif [[ -e "$DATA" ]]; then
  print -u2 'Data exists without this code installation; no reset or reconstruction is attempted.'; exit 2
fi
if [[ "$MODE" == preflight ]]; then print 'PASS_READ_ONLY_ENGLISH_KIT_PREREQUISITE_AND_TARGET_PREFLIGHT'; exit 0; fi
if [[ "$MODE" == status || "$MODE" == collect ]]; then
  [[ -f "$CODE/BUILD.json" && -d "$DATA" ]] || { print -u2 'Initialize this English installation first.'; exit 2; }
  if [[ "$MODE" == status ]]; then exec "$CODE/STATUS" --data-root "$DATA"; fi
  exec "$CODE/COLLECT_DIAGNOSTICS" --data-root "$DATA"
fi
if [[ ! -e "$CODE" ]]; then
  /bin/mkdir -p "${CODE:h}" "${DATA:h}"
  # Read the exact archive once into held bytes, then create only exclusive files.
  "$PYTHON" -I -S -B - "$KIT" "$CODE" "$EXPECTED_KIT" <<'PY'
import hashlib, io, os, stat, sys, tarfile
from pathlib import Path
archive, destination, expected = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
fd = os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
with os.fdopen(fd, 'rb') as source:
    before = os.fstat(source.fileno())
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid()
    body = source.read(32 * 1024 * 1024 + 1)
    after = os.fstat(source.fileno())
assert len(body) == before.st_size <= 32 * 1024 * 1024
assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
assert hashlib.sha256(body).hexdigest() == expected
with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as stream:
    members = stream.getmembers()
    assert len(members) == len({m.name for m in members}) == 227
    assert all(m.isfile() and not m.name.startswith('/') and all(p not in ('', '.', '..') for p in m.name.split('/')) for m in members)
    destination.mkdir(mode=0o700)
    root = os.open(destination, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for member in members:
            held = os.dup(root)
            try:
                parts = member.name.split('/')
                for part in parts[:-1]:
                    try: os.mkdir(part, 0o700, dir_fd=held)
                    except FileExistsError: pass
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=held)
                    os.close(held); held = child
                target = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, member.mode & 0o700 or 0o600, dir_fd=held)
                with os.fdopen(target, 'wb') as output:
                    output.write(stream.extractfile(member).read()); output.flush(); os.fsync(output.fileno())
            finally: os.close(held)
        os.fsync(root)
    finally: os.close(root)
PY
  verify_installed_code
fi
EXPIRES=$(/bin/date -u -v+14d '+%Y-%m-%dT%H:%M:%SZ')
# Genuine INSTALL verifies an existing installation without resetting its policy/history.
"$CODE/INSTALL" "$PYTHON" --data-root "$DATA" --max-attempts 18 --expires-at "$EXPIRES"
if [[ "$MODE" == install ]]; then print 'English installation verified; no account or model task was started.'; exit 0; fi
print 'Starting the English pilot; your own explicit browser authorization may be required.'
print "Local files: $DATA/workspace/local_preview_materials"
print 'After exit, the collector prints its archive path. Re-run this same wrapper to retain policy and usage.'
run_exit=0
"$CODE/RUN" --data-root "$DATA" --recover-auth || run_exit=$?
print "Session returned exit $run_exit. Collecting diagnostics without repeating the task."
collect_exit=0
"$CODE/COLLECT_DIAGNOSTICS" --data-root "$DATA" || collect_exit=$?
if (( collect_exit != 0 )); then print -u2 'Diagnostics failed; execution history is preserved. Use --collect after inspecting the failure; never repeat an uncertain task automatically.'; fi
if (( run_exit != 0 )); then exit "$run_exit"; fi
exit "$collect_exit"
