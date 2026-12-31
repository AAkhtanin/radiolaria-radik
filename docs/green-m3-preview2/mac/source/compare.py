"""Compare the Mac sources in memory without extracting or launching either kit."""
import hashlib, json, re, stat, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "Green-M3.0-Preview-1-Mac-arm64"
BASE_SHA = "0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa"
BASE_BUILD = "916fb08f50a0c31be42329a2664e9dfb2547c71a0992af4480b4884656adc4ab"
TITLE = "Green-M3.0-Preview2-Mac-arm64"
CODE = "Mac_client/candidate/"
BUILD = CODE + "BUILD.json"
RECORDS = {CODE + "REVIEW.json", "Mac_client/CONTROL_REVIEW.json", "seal.json"}
PRODUCT = re.compile(r"(?:(?:app|config)/[A-Za-z0-9_]+\.py|support/browser/[A-Za-z0-9_.-]+\.(?:html|css|js))")
OUTER = {"README.md", "manage.py", "Open Green in Chrome.command", "Mac_client/Open Green in Chrome.command"}


def require(condition, reason):
    if not condition:
        raise SystemExit("Comparison stopped. " + reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
        return h.hexdigest()


def row(data, mode):
    return [sha(data), mode, len(data)]


def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def listing(rows):
    return "".join(f"{h}\t{mode:04o}\t{size}\t{name}\n"
                   for name, (h, mode, size) in sorted(rows.items())).encode("ascii")


def archive(path, title, expected, keep=()):
    require(digest(path) == expected, "ZIP SHA-256 differs for " + path.name)
    rows, data, keys = {}, {}, set()
    with zipfile.ZipFile(path) as z:
        require(0 < len(z.filelist) < 5000 and sum(f.file_size for f in z.filelist) < 512*1024**2,
                "Unexpected archive size.")
        for f in z.filelist:
            prefix, _, name = f.filename.partition("/")
            require(name.isascii() and name.isprintable() and not set(name) & set(":\\")
                    and all(part not in ("", ".", "..") for part in name.split("/")), "Invalid path.")
            require(f.filename == f.orig_filename and prefix == title and name.casefold() not in keys,
                    "Unexpected or duplicate entry " + name)
            keys.add(name.casefold())
            attrs = f.external_attr >> 16
            mode = stat.S_IMODE(attrs)
            require(f.create_system == 3 and stat.S_ISREG(attrs) and mode in (0o600, 0o644, 0o700, 0o755),
                    "Unexpected type or mode for " + name)
            raw = z.read(f)
            rows[name] = row(raw, mode)
            if name in keep:
                data[name] = raw
    return rows, data


def base(path):
    rows, docs = archive(path, BASE, BASE_SHA, {BUILD})
    require(len(rows) == 1348 and rows[BUILD][0] == BASE_BUILD, "Unexpected Preview 1 contents.")
    manifest = json.loads(docs[BUILD])
    pins = manifest["pins"]
    require(len(pins) == 654 and all(rows[CODE+n][0] == h for n, h in pins.items()),
            "Preview 1 source manifest differs.")
    return rows, manifest


def check_dependencies(rows, release):
    header, *lines = (release / "DEPENDENCIES.tsv").read_text("ascii").splitlines()
    require(header == "sha256\tmode\tbytes\tpath" and len(lines) == 23, "Dependency count differs.")
    expected = {n for n in rows if n.endswith(".whl")}
    expected |= {CODE + "support/cpython/bin/python3.14", CODE + "support/runtime-provenance.json"}
    for line in lines:
        h, mode, length, name = line.split("\t")
        require(name in expected and rows[name] == [h, int(mode, 8), int(length)], "Dependency differs for " + name)
        expected.remove(name)
    require(not expected, "Missing dependencies.")
    require(digest(release / "LICENSE") == rows["Mac_client/LICENSE"][0], "License differs.")


def compare(source, previous, issued=None):
    release = source.parent / "release"
    spec = json.loads((source / "comparison.json").read_bytes())
    original, manifest = base(previous)
    rows = {n: r for n, r in original.items() if n not in RECORDS}
    pins = manifest["pins"]
    expected = set(spec["inputs"])
    require(expected and all(PRODUCT.fullmatch(n) for n in expected), "Unexpected source names.")
    actual = set()
    for f in (source / "inputs").rglob("*"):
        require(not f.is_symlink(), "Symbolic link in source inputs.")
        if f.is_file():
            actual.add(f.relative_to(source / "inputs").as_posix())
    require(actual == expected, "Source selection differs.")
    for n in sorted(expected):
        raw = (source / "inputs" / n).read_bytes()
        before, after = pins.get(n), sha(raw)
        require(before != after and spec["inputs"][n] == {"before": before, "after": after},
                "Changed source differs for " + n)
        full = CODE + n
        require((full in rows) == (before is not None), "Unexpected base file " + n)
        rows[full] = row(raw, rows[full][1] if full in rows else 0o644)
        pins[n] = after
    data = canonical(manifest)
    identity = sha(data)
    require(identity == spec["build_sha256"], "Reconstructed BUILD differs.")
    rows[BUILD] = row(data, original[BUILD][1])
    for n, entry in spec["outer"].items():
        require(n in OUTER, "Unexpected outer file " + n)
        template = source / "templates" / (n.replace("/", "_") + ".txt")
        raw = template.read_bytes().replace(b"@@BUILD@@", identity.encode("ascii"))
        require(sha(raw) == entry["sha256"], "Template differs for " + n)
        rows[n] = row(raw, entry["mode"])
    check_dependencies(rows, release)
    require(len(rows) == spec["compared_files"] and sha(listing(rows)) == spec["comparison_sha256"],
            "Reconstructed content, sizes or modes differ.")
    print("SOURCE_STAGE_OK", len(rows), "files,", len(expected), "application changes, BUILD", identity)
    if issued is None:
        return
    target = spec["application"]
    require(issued.stat().st_size == target["bytes"], "Preview 2 archive size differs.")
    final, _ = archive(issued, TITLE, target["sha256"])
    require(final.keys() == rows.keys() | RECORDS, "Unexpected output file set.")
    for n, record in rows.items():
        require(final[n] == record, "Preview 2 file differs for " + n)
    require(sha(listing(final)) == spec["inventory_sha256"], "Final inventory differs.")
    line = target["sha256"] + "  " + TITLE + ".zip\n"
    require((release / "CANDIDATE.sha256").read_text("ascii") == line, "Application checksum file differs.")
    print("PREVIEW_COMPARISON_OK", len(final), "files including", len(RECORDS),
          "release records, ZIP", target["sha256"])


if __name__ == "__main__":
    require(len(sys.argv) in (2, 3), "Use python3 -ISB compare.py PREVIEW1_ZIP [PREVIEW2_ZIP]")
    compare(HERE, *map(Path, sys.argv[1:]))

