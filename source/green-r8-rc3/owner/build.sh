#!/bin/sh
# Build the normal arm64 owner window with a local ad hoc bundle seal.
set -eu
cd "$(dirname "$0")"
dest=${1:-"Linux Green Owner.app"}
test ! -e "$dest" && test ! -L "$dest" || { echo 'Choose a fresh output path.' >&2; exit 1; }
out=$dest
tmp=$(mktemp -d /private/tmp/green-owner-build.XXXXXXXX)
dest="$tmp/Linux Green Owner.app"
mkdir -p "$dest/Contents/MacOS"
cp src/Info.plist "$dest/Contents/Info.plist"
trap 'rm -f -- "$tmp/page.inc"; rmdir "$tmp" 2>/dev/null || true' EXIT
python3 -ISB - "$tmp/page.inc" <<'PY'
from pathlib import Path
import sys
src=Path('src')
page=(src/'home.html').read_text()
for name,key in [('item.html','<!-- ITEM -->'),('item.js','/* ITEM */')]:
    assert page.count(key)==1
    page=page.replace(key,(src/name).read_text())
Path(sys.argv[1]).write_text('static const unsigned char pageBytes[] = {'+','.join(map(str,page.encode()))+'};\n')
PY
xcrun clang -target arm64-apple-macos14 -fobjc-arc -fblocks -I"$tmp" -framework Cocoa -framework WebKit src/window.m -o "$dest/Contents/MacOS/GreenOwner"
codesign --force --sign - --timestamp=none "$dest"
codesign --verify --strict "$dest"
test ! -e "$out" && test ! -L "$out" || exit 1
mv -n "$dest" "$out"
codesign --verify --strict "$out"
