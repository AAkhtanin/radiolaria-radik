"""Check the two public station projections offline with the Python standard library."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise ValueError(message)


class Page(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.links = []
        self.recordings = None
        self.recording = False
        self.feed((HERE / name).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            self.recording = attrs.get("id") == "recordings"
            if self.recording:
                self.recordings = ""
        if tag == "a":
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "script":
            self.recording = False

    def handle_data(self, data):
        if self.recording:
            self.recordings += data


def check_cases(replay):
    cases = json.loads(replay.recordings)
    source = json.loads((HERE / "historical-cases.json").read_bytes())
    expected = ["night-W764", "night-W2679", "prior-W59", "night-W440"]
    check(expected == [c["id"] for c in cases] == [c["id"] for c in source["cases"]], "case selection")
    count = 0
    for c, public in zip(cases, source["cases"]):
        label = c["id"]
        check(c["answer"] == public["saved_answer"] and
              hashlib.sha256(c["answer"].encode()).hexdigest() == public["saved_text_sha256"], label + " answer")
        check(c["observed"] == public["observed_utc"] and c["accepted"] == public["saved_utc"] and
              c["marks"] == public["milestones"] and c["action"] == public["training_actions"], label + " events")
        check(len(c["rows"]) == len(public["samples"]) > 0, label + " samples")
        for (w, utc, readings), (wid, stamp, observed) in zip(c["rows"], public["samples"]):
            check((w, utc) == (wid, stamp) and readings.keys() == observed.keys(), label + " window")
            for channel, fields in observed.items():
                check(fields[:2] == readings[channel] and bool(source["units"][channel]), label + " reading")
                check(len(fields) == 5 and fields[2] and
                      (fields[1] != "current" or (fields[3], fields[4]) == (wid, stamp)), label + " provenance")
            count += 1
    return count


def check_returns():
    xml = ET.parse(HERE / "measurement-return.xml").getroot()
    cases = {c.get("window"): c for c in xml.findall("session-cases/case")}
    check(set(cases) == {"W3", "W6", "W7"}, "controlled windows")
    pair = xml.find("paired-control")
    check(pair.get("request-id") == cases["W3"].get("request-id") and
          pair.get("original-answer-sha256") == cases["W3"].get("original-answer-sha256"), "checkpoint binding")
    def difference(row):
        main, spot = row.findall("reading")
        check([main.get("channel"), spot.get("channel")] == ["flowOut", "outletSpot"] and
              main.get("unit") == spot.get("unit") == "kg/s" and main.get("origin") != spot.get("origin") and
              main.get("sequence") == spot.get("sequence") == row.get("return-window")[1:] and
              main.get("quality") == spot.get("quality") == "current", "usable flow pair")
        delta = Decimal(spot.get("value")) - Decimal(main.get("value"))
        check(delta == Decimal(row.findtext("spot-minus-main")) and row.get("outcome") ==
              ("AGREES" if delta == 0 else "DIFFERS"), "signed comparison")
        return delta
    check({r.get("id"): difference(r) for r in pair.findall("alternative")} ==
          {"equal": Decimal(0), "different": Decimal("0.375")}, "W3 alternatives")
    for c in cases.values():
        check(re.fullmatch(r"[a-f0-9]{64}", c.get("request-id")) and
              re.fullmatch(r"[a-f0-9]{64}", c.find("receiver-acknowledgment").get("sha256")), "receiver reference")
    check(difference(cases["W3"]) == 0 and difference(cases["W7"]) == Decimal("-0.500"), "ordinary comparisons")
    check(cases["W7"].find("historical-citation").get("cited-case-id") == cases["W3"].get("id"), "citation")
    open_case = cases["W6"]
    check(open_case.get("outcome") == "WRONG_QUANTITY" and open_case.find("requested").get("unit") == "bar" and
          open_case.find("returned").get("unit") == "kg/s" and open_case.find("spot-minus-main") is None, "open pressure")


if __name__ == "__main__":
    entry, replay, comparison = [Page(p) for p in ("index.html", "incident-replay.html", "measurement-return.html")]
    check(set(("incident-replay.html", "measurement-return.html")) <= set(entry.links), "visitor entry")
    check("measurement-return.xml" in comparison.links, "XML link")
    for page in (entry, replay, comparison):
        for href in page.links:
            path = (HERE / href).resolve(strict=True)
            check(path.is_relative_to(HERE) or path == HERE.parent.parent / "LICENSE", "foreign link")
    count = check_cases(replay)
    check_returns()
    print(f"Verified four recorded cases, {count} sample windows, both W3 alternatives, W6 and W7.")
