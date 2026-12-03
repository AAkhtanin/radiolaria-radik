"""Rebuild the frozen Green 21.3 r05 archive from Green 21.2 and its public delta."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile


BASE = '3926c29836c64979ffee5e30cbb2f043d8563f8433f15c75956189101f9d3054'
DELTA = '5d2c4a2a26b01c68afc2b9ad403094b253fa93ebdc7b2978e493c40065b398ee'
RELEASE = 'e0951e3b126fc5f8517dcf99bab7cefa35b46f415eab3aa564fdb1dd592055ca'
PREFIX = 'Radik Online Pizzeria/'
MANIFEST = 'MANIFEST.json'
MODES = {0o600, 0o644, 0o755}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def safe_name(name):
    parts = name.split('/')
    require(all(part not in ('', '.', '..') for part in parts)
            and not any(c in name for c in ('\\', ':', '\x00')), 'unsafe member path')
    return name


def record(body, mode):
    return dict(bytes=len(body), mode=mode, sha256=digest(body))


def inventory(files):
    return {n: record(*entry) for n, entry in files.items() if n != MANIFEST}


def source_bytes(root, name):
    path = root / safe_name(name)
    require(path.resolve(strict=True) == path and path.is_file(), 'expected regular file: ' + name)
    return path.read_bytes()


def rebuild(donor, source, output):
    require(not os.path.lexists(output), 'output already exists')
    source = source.resolve(strict=True)
    delta_raw = source_bytes(source, 'DELTA.json')
    require(digest(delta_raw) == DELTA, 'unexpected DELTA.json')
    delta = json.loads(delta_raw)
    require(delta['base_archive_sha256'] == BASE and delta['archive_sha256'] == RELEASE, 'release references')
    require(donor.is_file() and not donor.is_symlink(), 'expected a regular donor archive')
    compressed = donor.read_bytes()
    require(digest(compressed) == BASE, 'wrong 21.2 donor archive')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(compressed), mode='r:gz') as archive:
        for member in archive:
            require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and member.name.startswith(PREFIX)
                    and member.mode in MODES, 'unexpected donor member type, path or mode')
            name = safe_name(member.name[len(PREFIX):])
            require(name not in files, 'duplicate donor member: ' + name)
            files[name] = (archive.extractfile(member).read(), member.mode)
    require(json.loads(files[MANIFEST][0]) == inventory(files), 'donor manifest mismatch')

    for name, expected in delta['files'].items():
        require(safe_name(name) != MANIFEST and expected['mode'] in MODES, 'unexpected delta member')
        body = source_bytes(source, 'delta/' + name)
        require(record(body, expected['mode']) == expected, 'changed delta file: ' + name)
        files[name] = (body, expected['mode'])
    manifest = json.dumps(inventory(files), sort_keys=True, indent=2) + '\n'
    files[MANIFEST] = (manifest.encode('utf-8'), 0o644)

    with tempfile.NamedTemporaryFile(dir=output.parent, prefix='.rebuild-') as temp:
        with gzip.GzipFile(fileobj=temp, filename='', mtime=0, compresslevel=9, mode='wb') as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for name, (body, mode) in sorted(files.items()):
                    member = tarfile.TarInfo(PREFIX + name)
                    member.size, member.mode = len(body), mode
                    archive.addfile(member, io.BytesIO(body))
        temp.flush()
        os.fsync(temp.fileno())
        temp.seek(0)
        require(digest(temp.read()) == RELEASE, 'reconstructed archive digest differs')
        os.link(temp.name, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('donor', type=Path, help='original 21.2 .tar.gz')
    parser.add_argument('source', type=Path, help='directory containing DELTA.json and delta/')
    parser.add_argument('output', type=Path, help='new .tar.gz path in an existing directory')
    args = parser.parse_args()
    try:
        rebuild(args.donor, args.source, args.output)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')
    print(f'{RELEASE}  {args.output}')
