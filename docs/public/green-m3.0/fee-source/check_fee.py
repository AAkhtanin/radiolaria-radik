"""Compare the inherited Mac fee module without launching Green. GNU AGPL version 3."""
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from sys import argv
from zipfile import ZipFile
from wasmtime import wat2wasm

if len(argv) != 2 or version("wasmtime") != "48.0.0":
    raise SystemExit("Supply one Mac Preview ZIP and use wasmtime 48.0.0.")
archive = Path(argv[1])
if sha256(archive.read_bytes()).hexdigest() != "0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa":
    raise SystemExit("Expected the exact Mac Preview 1 ZIP.")
with ZipFile(archive) as kit:
    packaged = kit.read("Green-M3.0-Preview-1-Mac-arm64/Mac_client/candidate/config/live_bank_fee_v02.wasm")
source = Path(__file__).with_name("live_bank_fee_v02.wat")
rebuilt = bytes(wat2wasm(source.read_text(encoding="ascii")))
if rebuilt != packaged:
    raise SystemExit("The module bytes differ.")
print("Matching module", len(rebuilt), sha256(rebuilt).hexdigest())
