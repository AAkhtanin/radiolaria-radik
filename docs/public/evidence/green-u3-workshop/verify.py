"""Check the published live record and replay the bounded module locally."""
import hashlib
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

import wasmtime


HERE = Path(__file__).resolve().parent
SOURCE_SHA256 = "a6b1425b543eb964caa31ac1476b53a06adf53a4b327094ccf5bef1d557401ae"
WASM_SHA256 = "8b2d9b4cd7567734239771a87c446e7b6a8799bd22a1cf75f8bc08d2c3d1e5ba"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference(argument):
    if argument > 4096:
        return 0
    second_mask, first_mask = divmod(argument - 1, 64)
    for position in range(6):
        bit = 1 << position
        if first_mask & bit and second_mask & bit:
            return position + 1
    return 0


def main():
    wat = (HERE / "author.wat").read_bytes()
    wasm = (HERE / "accepted.wasm").read_bytes()
    require(hashlib.sha256(wat).hexdigest() == SOURCE_SHA256, "Source hash mismatch")
    require(hashlib.sha256(wasm).hexdigest() == WASM_SHA256, "Module hash mismatch")
    require(wasmtime.wat2wasm(wat) == wasm, "Rebuilt module differs from accepted bytes")

    store = wasmtime.Store()
    module = wasmtime.Module(store.engine, wasm)
    require(not module.imports and [item.name for item in module.exports] == ["transform"],
            "Unexpected module interface")
    transform = wasmtime.Instance(store, module, []).exports(store)["transform"]
    for argument in range(1, 8001):
        require(transform(store, argument) == reference(argument), f"Mismatch on input {argument}")
    print("PASS exact WAT-to-Wasm rebuild and all 8,000 bounded inputs")

    live = ElementTree.parse(HERE / "REPORT.xml").getroot().find("LiveNewTask")
    require(live is not None and live.get("provider_attempts") == "3"
            and live.get("operation_disposition") == "EXITED"
            and live.get("bookings") == "0" and live.get("retries") == "0",
            "Unexpected live disposition")
    original, revision = live.findall("Case")
    require([original.get("name"), revision.get("name")] == ["original", "revision"],
            "Unexpected cases")
    require(revision.find("SelectedHistory").get("earlier_result") == original.get("saved_result"),
            "Revision does not identify the original result")
    require(original.find("Exam").get("receipt_sha256") != revision.find("Exam").get("receipt_sha256"),
            "Expected separate exam receipts")
    require(json.loads(original.findtext("Admission"))["admission_id"] !=
            json.loads(revision.findtext("Admission"))["admission_id"], "Expected separate admissions")

    cases = [(original, 843, 4, "RECEIPTED_ROLE_PRODUCT", ["orchestrator", "architect"]),
             (revision, 331, 0, "SELECTED_HISTORICAL_SOURCE", ["orchestrator"])]
    for case, argument, expected, origin, roles in cases:
        exam = case.find("Exam")
        require(exam.get("source_sha256") == SOURCE_SHA256 and exam.get("module_sha256") == WASM_SHA256,
                "Exam digests do not match the distributed artifacts")
        source = case.find("ModuleSource")
        require(source.text == origin and source.get("sha256") == SOURCE_SHA256,
                "Unexpected author source")
        records = case.findall("Role")
        require([role.get("role") for role in records] == roles and
                all(role.text == "COMPLETED" for role in records), "Unexpected role records")
        need = json.loads(case.findtext("Admission"))["need"]
        require(need["input_value"] == argument and need["need_id"] == case.findtext("Need"),
                "Admission differs from the recorded need")
        require(expected == transform(store, argument) == json.loads(case.findtext("GuestOutput"))[0]["value"],
                "Recorded child output differs from replay")
        binding = json.loads(case.findtext("ParentConsumedField"))
        require(binding["disposition"] == "USED" and binding["output_field"] == "/value"
                and binding["source_artifact_id"] == case.findtext("guest_return"),
                "Parent binding differs from this child return")
        print(f"PASS {case.get('name')}: transform({argument}) = {expected}; parent record links /value")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, wasmtime.WasmtimeError, ElementTree.ParseError) as error:
        sys.exit(f"FAIL: {error}")
