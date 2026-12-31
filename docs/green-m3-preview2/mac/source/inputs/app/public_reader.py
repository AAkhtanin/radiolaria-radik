"""Green discovery client. The immutable release supplies the public trust data."""
import ipaddress
import json
import secrets
import socket
import ssl
import time
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from app import public_documents as p

NAME = "catalogue.green.invalid"  # TLS service label, never resolved via DNS
PORT = 38561
PROFILE = "green.public.discovery.v01"


def key_id(cert):
    return cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def check_profile(profile, *, laboratory=False):
    p.shape(profile, "version address port anchor")
    p.require(profile["version"] == PROFILE and profile["port"] == PORT
              and type(profile["port"]) is int and type(profile["address"]) is str,
              "public_release_profile")
    ip = ipaddress.IPv4Address(profile["address"])
    allowed = str(ip) == "127.0.0.1" if laboratory else (
        ip.is_global and not ip.is_multicast and not ip.is_reserved)
    p.require(allowed and str(ip) == profile["address"], "public_release_address")
    pem = profile["anchor"]
    p.require(type(pem) is str and len(pem) < 8192, "public_anchor_size")
    ca = x509.load_pem_x509_certificate(pem.encode("ascii"))
    p.require(ca.public_bytes(serialization.Encoding.PEM).decode("ascii") == pem
              and ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca,
              "public_anchor_format")


def connect(profile, *, laboratory=False, protocol=None):
    """Only contact a release-approved directory. The server sends no routing data."""
    check_profile(profile, laboratory=laboratory)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    p.require(protocol in (None, 'green-exchange/1'), 'shared_protocol')
    ctx.set_alpn_protocols([protocol] if protocol else ['green-handoff/1', 'green-listing/1'])
    ctx.load_verify_locations(cadata=profile["anchor"])
    sock = socket.create_connection((profile["address"], PORT), timeout=8)
    try:
        conn = ctx.wrap_socket(sock, server_hostname=NAME)
    except BaseException:
        sock.close()
        raise
    try:
        if protocol:
            p.require(conn.selected_alpn_protocol() == protocol, 'shared_protocol_unavailable')
        leaf = x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
        card = p.receive(conn)
        cert = p.endpoint(card)
        p.require(card["port"] == PORT and key_id(cert) == key_id(leaf)
                  and cert.not_valid_before_utc <= leaf.not_valid_before_utc
                  and cert.not_valid_after_utc >= leaf.not_valid_after_utc, "public_issuer_join")
        return conn, card, leaf.public_bytes(serialization.Encoding.PEM).decode('ascii')
    except BaseException:
        conn.close()
        raise


def search(profile, words, *, laboratory=False, quantity=None):
    """Send normalized terms, plus a fixed quantity only when explicitly requested."""
    p.require(type(words) is list and len(words) <= 8 and
              all(p.words(p.label(w,64)) == [w] for w in words), "public_lookup_terms")
    data = dict(terms=words)
    if quantity is not None:
        from app import lot_reader
        data = lot_reader.query(words, quantity)
    start = time.time_ns()
    conn, card, leaf_pem = connect(profile, laboratory=laboratory)
    request = dict(version=p.VERSION, operation="DOMAIN_SEARCH",
                   nonce=secrets.token_hex(32), data=data)
    with conn:
        p.send(conn, request)
        reply = p.receive(conn)
    end = time.time_ns()
    value = p.verify(card, "reply.DOMAIN_SEARCH", reply)
    p.shape(value, "nonce request_sha256 received_ns finished_ns result")
    p.require(value["nonce"] == request["nonce"]
              and value["request_sha256"] == p.digest(request)
              and type(value["received_ns"]) is int and type(value["finished_ns"]) is int
              and value["received_ns"] <= value["finished_ns"], "public_reply_join")
    span = dict(operation="DOMAIN_SEARCH", request=request, reply=reply,
                signer=card["signer"], tls_certificate=leaf_pem, started_ns=start, ended_ns=end)
    if quantity is not None:
        lot_reader.read(card, words, quantity, span)
        return card, span
    result = value["result"]
    p.shape(result, "advertisements resolution")
    rows = result["advertisements"]
    p.require(type(rows) is list and len(rows) <= 32
              and result["resolution"]["records"] == ["offer:"+p.digest(x) for x in rows],
              "public_directory_candidates")
    signers = set()
    for row in rows:
        ad = p.advertisement(row)
        signer = ad["endpoint"]["signer"]
        p.require(ad["capability"] == p.DOMAIN_CAPABILITY and bool(set(ad["terms"]) & set(words))
                  and signer not in signers and signer != card["signer"]
                  and (ad["endpoint"]["port"] != 38565 or ad["descriptor"]["default"] == 1),
                  "public_directory_candidates")
        signers.add(signer)
    return card, span
