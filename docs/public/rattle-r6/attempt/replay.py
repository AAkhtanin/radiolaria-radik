"""Review draft. A finite Python illustration of the four calls, independent of the prover."""

from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {
    "src/lib.rt": "3a3889d870ee6180425fb236921c45314fb4621a8b925881c6dbd279db020c87",
    "specs/Lib.antt": "64da2e0485f00a6813e7d6bc917007c48c4dfe8e651c728730eb890fd7b197b9",
    "proofs/Lib.antt": "2424b0c1ff7beb7598c10cd1ad5c12ba502e3e56764f34bdae0fcb9377bf81a4",
    "intentional-error.patch": "85ea5034a485c6886ea13bbea6ac0cf7db5483dd11eaffeb1307cc2866486c68",
}
MUTANT = "de75a7ea3a0548cb230d43dd7485553fb8dde2bfd60221f58a54b1a42042117e"


def require(condition, reason):
    if not condition:
        raise SystemExit("Check failed: " + reason)


def variants():
    files = {name: (ROOT / name).read_bytes() for name in PINS}
    for name, data in files.items():
        require(sha256(data).hexdigest() == PINS[name], name)
    original = files["src/lib.rt"]
    patch = files["intentional-error.patch"].splitlines()
    before, after = [line[1:] for line in patch if line.startswith((b"- ", b"+ "))]
    mutated = original.replace(before, after, 1)
    require(sha256(mutated).hexdigest() == MUTANT, "mutant differs from recorded B")
    restored = mutated.replace(after, before, 1)
    require(restored == original, "restoration")
    for label, source in [("A", original), ("B", mutated), ("A'", restored)]:
        # Only the selector comes from the source. The rest is a Python translation.
        selector = source.split(b"let used = pool.")[1].split(b";")[0]
        yield label, int(selector)


def replay(tags, selector):
    # D is available, N = 1, all five checks pass and the row is current.
    # These assumptions reduce eligibility to K = 0 in this trace.
    k = 0
    exits, checks = [], []
    for i, tag in enumerate(tags):
        live = tag if k == 0 else 0
        checks.append(live)
        supplied = (checks[1], checks[2])[selector] if i == 2 else live
        matched = k == 0 and supplied != 0
        durable = i >= 2
        used = 0
        if matched and durable:
            k, used = 1, supplied
        # finish clears H on every exit, including rollback.
        exits.append(((True, 0, k, 1), matched, used))
    return checks, exits


def main():
    rollback = ((True, 0, 0, 1), True, 0)
    closed = ((True, 0, 1, 1), False, 0)
    for label, selector in variants():
        count = 0
        # The recorded diagnostic fixes tags two and three only.
        for one in (1, 2):
            for four in range(5, 256):
                tags = (one, 3, 4, four)
                checks, exits = replay(tags, selector)
                require(checks == [one, 3, 4, 0], "new checks and closed case")
                require(exits[:2] == [rollback, rollback], "rollback")
                require(exits[2][:2] == ((True, 0, 1, 1), True), "commit")
                require(exits[3] == closed, "after close")
                used = exits[2][2]
                require(used == (tags[1] if label == "B" else tags[2]), "origin")
                count += 1
        require(count == 502, "tag combinations")
        status = "matches" if used == checks[2] else "mismatch"
        print(f"{label:2}  current={checks[2]}  used={used}  K=N=1  origin {status}")
    print("PASS  502 compatible tag combinations per variant. Python illustration only.")


if __name__ == "__main__":
    main()
