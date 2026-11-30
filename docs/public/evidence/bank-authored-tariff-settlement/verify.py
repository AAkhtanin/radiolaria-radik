"""Verify this public exhibit offline. Requires Python 3 and cryptography."""
import hashlib
import json
import sys
from html import unescape
from pathlib import Path
from xml.etree import ElementTree

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


HERE = Path(__file__).resolve().parent
# SHA-256 of the raw 32-byte Ed25519 keys from the two issuer exports,
# independently matched to those roles in the customer's saved roster.
BANK_PIN = "10b7d56156f30c896f08dec1e5816a16b1106c98061ee1255c2df3698dccb230"
KITCHEN_PIN = "36cb4a1335fc578f1e55535f71096ed8eb505128e6cbe2bcc66a7559df1f25fa"
BANK = "root:radik:game_bank"
MERCHANT = "root:radik:pizzeria"  # Kitchen ticket issuer in this protocol
WAT = "30820d5cc4a9999964b5e3da267108afb140d8bdf1286adc873004b7ce125a30"
WASM = "b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea"
HTML = "6fc737a433ac86f54a1bb3260bcea359aa4522d723bf2f1ebfc7677f809a41b6"
XML = "578b9056f2fd2b9fb365705a2d2fd7876c745af788196cda858b378df7df32f4"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def hashed(obj):
    return sha(canonical(obj))


def domain(label, obj):
    name = label.encode("ascii")
    data = canonical(obj)
    return sha(b"HEDGEHOG_KERNEL_V01\x00" + len(name).to_bytes(4, "big") + name
               + len(data).to_bytes(8, "big") + data)


def original(name, expected):
    data = (HERE / name).read_bytes()
    check(sha(data) == expected, name + " original SHA-256")
    return data


def signed(envelope, keys, pin, root, purpose, manifest):
    commitment, sig, value = (envelope[k] for k in ("commitment", "signature", "value"))
    public_hex, = keys["public_key_hexes"]
    public = bytes.fromhex(public_hex)
    check(len(public) == 32 and sha(public) == pin, purpose + " trusted key fingerprint")
    check(keys["root_ids"] == [root] and keys["algorithm"] == sig["algorithm"] == "Ed25519",
          purpose + " signer")
    key_id = domain("hedgehog.kernel.root_key_id.v01",
                    dict(algorithm="Ed25519", root_id=root, public_key_hex=public_hex))
    check(keys["key_ids"] == [key_id] and commitment["key_id"] == key_id, purpose + " key ID")
    check(commitment["owner_root_id"] == root and commitment["transaction_id"] == "transaction:gate5:reference"
          and commitment["commitment_scope"] == "gate5:" + purpose + ":v01"
          and commitment["manifest_hash"] == manifest, purpose + " scope")
    check(keys["key_set_version"] == commitment["commitment_version"] == sig["signature_version"] == "v0.1"
          and all(sig[k] == commitment[k] for k in ("commitment_id", "owner_root_id", "transaction_id", "key_id")),
          purpose + " signature header")
    check(commitment["artifact_hash"] == hashed(value), purpose + " signed body")
    digest = domain("hedgehog.kernel.root_commitment.v01", commitment)
    check(sig["commitment_hash"] == digest, purpose + " commitment digest")
    Ed25519PublicKey.from_public_bytes(public).verify(bytes.fromhex(sig["signature_hex"]), bytes.fromhex(digest))
    return value


def verify_receipts(records):
    order = records["order"]
    order_hash = hashed(order)
    keys = records["receipt_public_keys"]
    settlement = signed(records["settlement"], keys["bank"], BANK_PIN, BANK, "MERCHANT_TARIFF_SETTLEMENT",
                        hashed(dict(version="green.bank.merchant_tariff.v03", purpose="MERCHANT_SETTLEMENT")))
    paid = signed(records["paid_statement"], keys["bank"], BANK_PIN, BANK, "CHECKOUT_MERCHANT_STATEMENT",
                  hashed(dict(profile="green.private_checkout.v01", purpose="MERCHANT_PAYMENT_DISPOSITION",
                              issuer=BANK, audience=MERCHANT)))
    ticket = signed(records["kitchen_ticket"], keys["kitchen"], KITCHEN_PIN, MERCHANT, "CHECKOUT_KITCHEN_RECEIPT", order_hash)
    check(all(row["order_sha256"] == order_hash and row["order_id"] == order["order_id"]
              and row["currency"] == order["currency"] == "GAME_EUR" and row["payee"] == MERCHANT
              for row in (settlement, paid, ticket)), "same order, currency and merchant")
    check(order["bank"] == paid["issuer"] == BANK and order["payee"] == paid["audience"] == MERCHANT
          and ticket["audience"] == ticket["payer"] == paid["payer"] == order["payer"], "receipt audiences")
    check(paid["state"] == "POSTED" and ticket["state"] == "TICKET_ISSUED" and ticket["simulated"] is True
          and ticket["bank_receipt_ref"] == paid["receipt_id"]
          and ticket["bank_receipt_sha256"] == settlement["paid_statement_sha256"] == hashed(records["paid_statement"]),
          "ticket to original posted statement")
    gross, fee, net = (settlement[k] for k in ("gross", "fee", "net"))
    check((gross, fee, net) == (6700, 50, 6650) and fee + net == gross
          and paid["amount_minor"] == ticket["amount_minor"] == order["amount_minor"] == gross,
          "gross, merchant payable and fee")
    check(ticket["lines"] == order["lines"] and all(x["amount_minor"] == x["quantity"] * x["unit_price_minor"]
          for x in order["lines"]) and sum(x["amount_minor"] for x in order["lines"]) == gross, "cart arithmetic")
    check(settlement["world"] == paid["run_id"] == order["run_id"] and
          all(ticket[k] == order[k] for k in ("cart_sha256", "draft_sha256", "source_revision")), "order bindings")
    offer = settlement["applied"]["offer"]
    check(offer["world"] == order["run_id"] and offer["bank"] == BANK and offer["merchant"] == MERCHANT
          and offer["terms"]["wasm_sha256"] == WASM and offer["terms"]["funding"] == "MERCHANT"
          and offer["issued_at"] <= order["confirmed_at"] < offer["valid_until"], "applied tariff")
    use = settlement["native"]
    check(use["module_sha256"] == WASM and use["order_sha256"] == order_hash and
          (use["gross"], use["fee"], use["net"]) == (gross, fee, net), "native order use")
    row = records["fee_consumption"]
    check(row["guest"] == use["guest"] and row["parent"] == use["parent"] and
          row["consumed"] == dict(disposition="USED", output_field="/value", source_artifact_id=use["guest"])
          and row["output"] == [dict(parameter_name="value", value=fee, value_type="INTEGER")]
          and row["parent_output"] == [dict(parameter_name="net", value=net, value_type="INTEGER"),
                                       dict(parameter_name="order_hash", value=order_hash, value_type="TEXT")],
          "fee child and consuming parent")
    return settlement, paid, ticket


def verify_view(records, view, xml, author, settlement, paid, ticket):
    order = records["order"]
    for name in ("order", "receipt_public_keys", "settlement", "paid_statement", "kitchen_ticket"):
        check(view[name] == records[name], "original HTML " + name)
    check(view["postings"] == dict(customer=-6700, merchant_payable=6650, bank_fee_revenue=50)
          and view["debits"] == view["tickets"] == 1 and view["balance_minor"] == 8000 - 6700, "booked entries")
    check(xml.attrib == dict(transport=view["classification"], world=order["run_id"], currency=order["currency"],
                             order=order["order_id"]), "XML sale identity")
    check(xml.find("author").attrib == dict(module=WASM, task=author["task"], build=author["build"])
          and author["world"] != order["run_id"], "separate authoring session")
    edge, child, parent = view["quote_edge"], view["recipe_return"], records["parent_return"]
    return_hash = hashed(child)
    return_id = "file-return:" + return_hash
    check(edge["kind"] == "PARENT_CONSUMED" and edge["consumed_sha256"] == return_hash and edge["return_id"] == return_id
          and edge["child"] == child["cell"] and edge["cell"] == child["parent"] == parent["cell"], "Recipe edge")
    check(parent["children"] == [dict(cell=child["cell"], parent=parent["cell"], return_id=return_id)]
          and parent["value"]["recipe_return_sha256"] == return_hash and parent["value"]["recipe_return"] == return_id
          and parent["value"] == view["answers"]["customer"]["value"] and parent["value"]["total_minor"] == order["amount_minor"]
          and order["consumed_work_ref"] in parent["work"], "Recipe used by quote parent")
    recipe = xml.find("recipe")
    check(json.loads(recipe.text) == child and recipe.attrib == dict(child=child["cell"], parent=parent["cell"], consumed=return_id),
          "XML Recipe return")
    events = view["observed_events"]
    xml_events = [dict(stage=e["phase"], actor=e["service"], time_ns=str(e["unix_ns"]), subject=e["subject"]) for e in events]
    check([e.attrib for e in xml.findall("event")] == xml_events and len(events) == 14
          and all(e["world"] == order["run_id"] for e in events), "XML and HTML trace")
    expected = [("quote.child.returned", return_id, child["cell"]), ("quote.parent.consumed", return_id, parent["cell"]),
                ("bank.posted", order["order_id"], paid["receipt_id"]),
                ("kitchen.ticket", order["order_id"], ticket["receipt_id"]),
                ("kitchen.received", order["order_id"], ticket["receipt_id"])]
    check([(e["phase"], e["subject"], e["receipt"]) for e in events if e["phase"] in {x[0] for x in expected}] == expected,
          "trace receipt joins and order")
    check(xml.find("ticket").attrib == dict(receipt=ticket["receipt_id"], count="1") and
          xml.find("native-fee").attrib == dict(guest=settlement["native"]["guest"], consumer=settlement["native"]["parent"]),
          "XML native return and ticket")
    check(view["external_role_attempts"] == 12 and view["role_counts"] == dict(customer=3, pizzeria=3, bank=3, kitchen=3, drs=0),
          "live role accounting")


def main():
    author = json.loads(original("authoring.json", "61a51fef16a70f802f7cd0ca111bf69e3e971951c535936cb2aae5b5d68cfe00"))
    original("tariff.wat", WAT)
    check(len(original("tariff.wasm", WASM)) == 95 and author["source_sha256"] == WAT
          and author["module_sha256"] == WASM and author["exam_inputs"] == 8000 and author["mismatches"] == 0
          and len(set(author["preview_guest_results"])) == 2 and author["financial_effects"] == 0, "author evidence")
    record_bytes = (HERE / "records.json").read_bytes()
    records = json.loads(record_bytes)
    settlement, paid, ticket = verify_receipts(records)
    html = original("sale.html", HTML).decode()
    view = json.loads(unescape(html.split("<pre>", 1)[1].split("</pre>", 1)[0]))
    xml = ElementTree.fromstring(original("sale.xml", XML))
    verify_view(records, view, xml, author, settlement, paid, ticket)
    check(sha(record_bytes) == "1b33590bb7b44492fa8cd37d9e0f2dd2476e86b8fd2d26d4923c34044525e894",
          "original public record selection")
    print("VERIFIED: 3 Ed25519 signatures for " + records["order"]["order_id"])
    print("Recipe return consumed; native tariff applied. Gross 67.00, merchant 66.50, bank 0.50 GAME_EUR; 1 kitchen ticket.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError, ElementTree.ParseError, InvalidSignature) as error:
        sys.exit("Verification failed: " + (str(error) or type(error).__name__))
