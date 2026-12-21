"""Offline package check for Green Owner M2.24. Read-only, no application import."""
import hashlib
import json
from pathlib import Path
import stat
import sys


def check():
    if sys.argv[1:] or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError('Use python3 -ISB check.py')
    home = Path(__file__).resolve(strict=True).parent
    if Path(__file__).absolute() != home/'check.py':
        raise ValueError('Use the physical package folder')
    manifest = home/'SHA256.json'
    if manifest.is_symlink() or manifest.stat().st_nlink != 1 or not manifest.is_file():
        raise ValueError('Invalid inventory')
    named = json.loads(manifest.read_bytes())
    actual = {}
    for f in home.rglob('*'):
        s = f.lstat()
        if stat.S_ISDIR(s.st_mode):
            continue
        if s.st_nlink != 1 or not stat.S_ISREG(s.st_mode):
            raise ValueError('Unexpected object')
        if f == manifest:
            continue
        key = f.relative_to(home).as_posix()
        actual[key] = [hashlib.sha256(f.read_bytes()).hexdigest(), stat.S_IMODE(s.st_mode)]
    if named != actual or 'Green Owner.app/Contents/MacOS/GreenOwner' not in actual:
        raise ValueError('File, permission or content mismatch')
    print('Green Owner M2.24 package verified')
    print('Inventory SHA-256', hashlib.sha256(manifest.read_bytes()).hexdigest())
    print('Files checked', len(actual))


if __name__ == '__main__':
    check()
