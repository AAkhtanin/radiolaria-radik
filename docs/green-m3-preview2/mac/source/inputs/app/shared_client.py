"""Green shared exchange. One authenticated request per outbound connection.

This module does not retain a cursor, run an order, retry or select an owner.
Before acting, join the original signed objects with verify_request or
verify_confirmation. A mailbox packet alone is not a completed case.
"""
from pathlib import Path
import json
import re
import secrets

from . import public_documents as p, public_reader

VERSION = "green-exchange/1"
REQUEST = "exchange.request.v1"
REPLY = "exchange.reply.v1"
LISTING = "exchange.listing.v1"
DOCUMENT = "exchange.document.v1"
MAX_SEQUENCE = (1 << 63) - 1
OPS = ("PUBLISH", "WITHDRAW", "STATUS", "SEARCH", "SEND", "INBOX")


def _copy(value):
    return json.loads(p.raw(value))


def _id(value):
    p.require(type(value) is str and re.fullmatch("[0-9a-f]{32}", value), "shared_id")


def _text(value, limit):
    p.require(type(value) is str and 1 <= len(value) <= limit and value.isprintable()
              and value.strip() == value, "shared_text")


def _terms(terms, *, search=False):
    p.require(type(terms) is list and (terms or search), "shared_terms")
    words = set()
    for term in terms:
        p.require(type(term) is str, "shared_term")
        tokens = p.words(term)
        p.require(tokens and (search or tokens == [term]), "shared_term")
        words.update(tokens)
    return words


def _signed(signed, field, purpose, shape):
    p.shape(signed, "version purpose value signature")
    p.shape(signed["value"], shape)
    return p.verify(signed["value"][field], purpose, signed)


def verify_listing(ad):
    """Check a complete listing. Its digest is p.digest(ad), including its signature."""
    value = _signed(ad, "owner", LISTING, "owner id revision title terms descriptor")
    _id(value["id"])
    p.require(type(value["revision"]) is int and value["revision"] >= 1, "shared_revision")
    _text(value["title"], 80)
    _terms(value["terms"])
    d = value["descriptor"]
    keys = ("minimum", "default", "maximum")
    p.require(type(d) is dict and all(type(d.get(k)) is int for k in keys)
              and 1 <= d["minimum"] <= d["default"] <= d["maximum"], "shared_limits")
    _text(d.get("description"), 1024)
    return value


def verify_message(message):
    """Check structure and sender signature only. No authority follows from text."""
    value = _signed(message, "sender", DOCUMENT, "sender recipient listing case id body")
    _id(value["id"])
    _id(value["case"])
    p.digest_format(value["listing"])
    p.digest_format(value["recipient"])
    p.require(value["sender"]["signer"] != value["recipient"], "shared_self")
    body = value["body"]
    p.require(type(body) is dict and body.get("kind") in ("REQUEST", "MESSAGE", "CONFIRMED"),
              "shared_kind")
    _text(body.get("text"), 2048)
    if body["kind"] in ("REQUEST", "CONFIRMED"):
        p.require(type(body.get("quantity")) is int and body["quantity"] > 0, "shared_quantity")
    if body["kind"] == "CONFIRMED":
        p.digest_format(body.get("request"))
    return value


def verify_request(ad, request):
    """The first document must address this exact advertised version and its owner."""
    listing, value = verify_listing(ad), verify_message(request)
    d, body = listing["descriptor"], value["body"]
    p.require(value["listing"] == p.digest(ad) and value["recipient"] == listing["owner"]["signer"]
              and body["kind"] == "REQUEST" and d["minimum"] <= body["quantity"] <= d["maximum"],
              "shared_request_binding")
    return value


def verify_confirmation(ad, request, confirmation):
    """Only the listing owner may confirm the original request in the same case."""
    initial, answer = verify_request(ad, request), verify_message(confirmation)
    body = answer["body"]
    p.require(answer["sender"] == ad["value"]["owner"]
              and answer["recipient"] == initial["sender"]["signer"]
              and answer["listing"] == initial["listing"] and answer["case"] == initial["case"]
              and body["kind"] == "CONFIRMED" and body["request"] == p.digest(request)
              and body["quantity"] == initial["body"]["quantity"], "shared_confirmation_binding")
    return answer


def _outgoing(card, op, data):
    p.require(op in OPS, "shared_operation")
    if op == "PUBLISH":
        p.shape(data, "ad")
        p.require(verify_listing(data["ad"])["owner"] == card, "shared_owner")
    elif op in ("WITHDRAW", "STATUS"):
        p.shape(data, "listing")
        p.digest_format(data["listing"])
    elif op == "SEARCH":
        p.shape(data, "terms after")
        _terms(data["terms"], search=True)
        if data["after"] != "":
            p.digest_format(data["after"])
    elif op == "SEND":
        p.shape(data, "message")
        p.require(verify_message(data["message"])["sender"] == card, "shared_sender")
    else:
        p.shape(data, "after")
        p.require(type(data["after"]) is int and 0 <= data["after"] <= MAX_SEQUENCE, "shared_cursor")


def _result(card, op, data, result):
    if op in ("PUBLISH", "WITHDRAW", "STATUS"):
        p.shape(result, "listing state")
        digest = p.digest(data["ad"]) if op == "PUBLISH" else data["listing"]
        valid = {"PUBLISH": ("LISTED", "REMOVED"), "WITHDRAW": ("REMOVED",),
                 "STATUS": ("LISTED", "REMOVED", "UNKNOWN")}
        p.require(result["listing"] == digest and result["state"] in valid[op], "shared_state")
    elif op == "SEND":
        p.shape(result, "digest sequence")
        p.require(result["digest"] == p.digest(data["message"])
                  and type(result["sequence"]) is int and 0 < result["sequence"] <= MAX_SEQUENCE,
                  "shared_storage")
    elif op == "SEARCH":
        p.shape(result, "ads next")
        rows, cursor = result["ads"], data["after"]
        p.require(type(rows) is list and type(result["next"]) is str, "shared_search")
        words = _terms(data["terms"], search=True)
        for ad in rows:
            value = verify_listing(ad)
            digest = p.digest(ad)
            p.require(digest > cursor and words <= _terms(value["terms"]), "shared_search_match")
            cursor = digest
        p.require(result["next"] == "" or (rows and result["next"] == cursor), "shared_search_next")
    else:
        p.shape(result, "messages next")
        rows, cursor = result["messages"], data["after"]
        p.require(type(rows) is list and type(result["next"]) is int, "shared_inbox")
        seen = set()
        for row in rows:
            p.shape(row, "sequence message")
            value = verify_message(row["message"])
            key = (value["sender"]["signer"], value["id"])
            p.require(value["recipient"] == card["signer"] and key not in seen
                      and type(row["sequence"]) is int and cursor < row["sequence"] <= MAX_SEQUENCE,
                      "shared_inbox_entry")
            seen.add(key)
            cursor = row["sequence"]
        p.require(result["next"] == 0 or (rows and result["next"] == cursor), "shared_inbox_next")
    return result


class Client:
    """Use an approved directory profile and the caller's existing local identity."""

    def __init__(self, profile, store, card, *, laboratory=False, directory_id=None):
        self.directory_id=directory_id
        p.require(type(laboratory) is bool, "shared_mode")
        self.profile, self.store, self.card = _copy(profile), Path(store), _copy(card)
        self.laboratory = laboratory
        p.endpoint(self.card)

    def call(self, op, data):
        card, data = _copy(self.card), _copy(data)
        _outgoing(card, op, data)
        conn, directory, _ = public_reader.connect(
            self.profile, laboratory=self.laboratory, protocol=VERSION)
        with conn:
            p.require(conn.selected_alpn_protocol() == VERSION, "shared_protocol")
            if self.directory_id is not None:
                p.require(p.digest(directory)==self.directory_id, 'shared_directory_changed')
            challenge = p.receive(conn)
            p.shape(challenge, "version directory challenge")
            p.require(challenge["version"] == VERSION and challenge["directory"] == directory["signer"]
                      and directory["signer"] != card["signer"], "shared_directory")
            p.digest_format(challenge["challenge"])
            nonce = secrets.token_hex(32)
            value = dict(version=VERSION, directory=challenge["directory"], challenge=challenge["challenge"],
                         nonce=nonce, op=op, data=data)
            request = dict(card=card, request=p.sign(self.store, REQUEST, value))
            p.verify(card, REQUEST, request["request"])
            p.send(conn, request)
            reply = p.verify(directory, REPLY, p.receive(conn))
        p.shape(reply, "request nonce ok result")
        p.require(reply["request"] == p.digest(request) and reply["nonce"] == nonce
                  and type(reply["ok"]) is bool and type(reply["result"]) is dict, "shared_reply")
        if not reply["ok"]:
            raise ValueError("shared_refused")
        return _result(card, op, data, reply["result"])
