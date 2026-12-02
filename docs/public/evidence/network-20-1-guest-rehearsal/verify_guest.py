"""Compare a guest archive with the pinned source and inventory, without extraction."""
import argparse
import hashlib
import json
import sys
import tarfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[4] / "source" / "network-20-1"


def digest(stream):
    sha = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        sha.update(block)
    return sha.hexdigest()


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def inventory(path, expected_hash, prefix):
    members = {}
    manifest = None
    with path.open("rb") as stream:
        require(digest(stream) == expected_hash, f"Archive SHA-256 mismatch: {path.name}")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r|gz") as archive:
            for entry in archive:
                require(entry.isfile() and entry.name.startswith(prefix), "Unexpected archive member")
                name = entry.name[len(prefix):]
                require(name not in members and not {"", ".", ".."}.intersection(name.split("/")),
                        f"Invalid or duplicate path: {name}")
                body = archive.extractfile(entry)
                if name == "MANIFEST.json":
                    raw = body.read()
                    manifest = json.loads(raw)
                    sha = hashlib.sha256(raw).hexdigest()
                else:
                    sha = digest(body)
                members[name] = {"sha256": sha, "bytes": entry.size, "mode": entry.mode & 0o777}
    return members, manifest


def verify(guest, base):
    delta = json.loads((SOURCE / "DELTA.json").read_bytes())
    members, manifest = inventory(guest, delta["guest_sha256"], "Radik Guest 20.1/")
    payload = {name: entry for name, entry in members.items() if name != "MANIFEST.json"}
    require(guest.stat().st_size == delta["guest_bytes"], "Guest size mismatch")
    require(manifest == payload, "Guest inventory differs from its manifest")

    changes = {entry["path"]: entry for entry in delta["changes"]}
    for name, change in changes.items():
        expected = {"sha256": change["sha256"], "bytes": change["bytes"], "mode": int(change["mode"], 8)}
        require(members.get(name) == expected, f"Changed member differs: {name}")
        if change["published_source"]:
            with (SOURCE / "delta" / name).open("rb") as src:
                require(digest(src) == expected["sha256"], f"Repository source differs: {name}")
    published = sum(entry["published_source"] for entry in changes.values())
    print(f"PASS guest digest, {len(payload)} payload files, {published} repository files")

    if base:
        previous, _ = inventory(base, delta["base_distribution_sha256"], "Network 19/")
        removed = previous.keys() - members.keys()
        different = {name for name in members if members[name] != previous.get(name)}
        require(not removed and different == changes.keys(), "Distribution delta differs")
        for name, entry in changes.items():
            require(previous.get(name, {}).get("sha256") == entry["previous_sha256"],
                    f"Predecessor differs: {name}")
        unchanged = len(members) - len(different)
        require(unchanged == delta["unchanged_members"], "Unchanged member count differs")
        print(f"PASS base digest, {len(different)} added or modified, {unchanged} unchanged, 0 removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guest", type=Path)
    parser.add_argument("--base", type=Path, help="Optional NETWORK-19 distribution")
    args = parser.parse_args()
    try:
        verify(args.guest, args.base)
    except (ValueError, OSError, tarfile.TarError, KeyError) as error:
        sys.exit(f"FAIL: {error}")
