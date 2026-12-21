#!/bin/sh
# Build the local arm64 owner window with an ad hoc bundle seal.
set -eu
umask 077
PATH=/usr/bin:/bin
export PATH
cd "$(dirname "$0")"
out=${1:-'Green Owner.app'}
test ! -e "$out" && test ! -L "$out" || { echo 'Choose a fresh output path.' >&2; exit 1; }
tmp=$(mktemp -d "${TMPDIR:-/private/tmp}/green-owner-build.XXXXXXXX")
dest="$tmp/Green Owner.app"
mkdir -p "$dest/Contents/MacOS"
cp src/Info.plist "$dest/Contents/Info.plist"
trap 'rm -f -- "$tmp/page.inc"; rmdir "$tmp" 2>/dev/null || true' EXIT
/usr/bin/python3 -ISB - "$tmp/page.inc" <<'PY'
from pathlib import Path
import sys
src=Path('src')
page=(src/'home.html').read_text(encoding='utf-8')
for name,key in [('item.html','<!-- ITEM -->'),('item.js','/* ITEM */')]:
    assert page.count(key)==1
    page=page.replace(key,(src/name).read_text(encoding='utf-8'))
Path(sys.argv[1]).write_text('static const unsigned char pageBytes[] = {'+','.join(map(str,page.encode()))+'};\n')
PY
xcrun clang -target arm64-apple-macos14 -fobjc-arc -fblocks -I"$tmp" -framework Cocoa -framework WebKit src/window.m -o "$dest/Contents/MacOS/GreenOwner"
codesign --force --sign - --timestamp=none "$dest"
codesign --verify --strict "$dest"
test ! -e "$out" && test ! -L "$out" || exit 1
mv -n "$dest" "$out"
codesign --verify --strict "$out"
