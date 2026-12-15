"""Bridge a release-authorized search to Green Home's existing signed discovery protocol."""
import sys
import time
from cryptography import x509
from cryptography.x509.oid import ExtendedKeyUsageOID

from . import public_documents as p, public_reader as reader

VERSION = "green.directory.anchored.v01"
SLOT = 38564


def laboratory(release):
    # The isolated Linux exam network is never accepted on a user's Mac.
    return sys.platform == "linux" and release["address"] == "172.29.240.2"


def supported(release):
    return (sys.platform == 'darwin' and p.digest(release)=='1d69154e408a128a4ef13e5d3f762cf05e0be1a3401c5a65545996eb6bf27bb5'
            and laboratory(release) is False)

def settings(release):
    p.require(supported(release), "public_directory_identity")
    reader.check_profile(release, laboratory=laboratory(release))
    return release


def validate(info, *, live):
    p.shape(info, "profile release card tls_certificate issued expires state")
    p.require(info["profile"] == VERSION and info["state"] == "ACTIVE", "public_directory_scope")
    release = settings(info["release"])
    p.require(info["card"]["port"] == reader.PORT, "public_directory_identity")
    app = p.endpoint(info["card"])
    root = x509.load_pem_x509_certificate(release["anchor"].encode("ascii"))
    leaf = x509.load_pem_x509_certificate(info["tls_certificate"].encode("ascii"))
    leaf.verify_directly_issued_by(root)
    p.require(reader.key_id(leaf) == reader.key_id(app)
              and not leaf.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
              and ExtendedKeyUsageOID.SERVER_AUTH in leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
              and leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
              == [reader.NAME], "public_directory_identity")
    start, end = info["issued"], info["expires"]
    p.require(type(start) is type(end) is int and 0 < end-start <= 3600
              and all(c.not_valid_before_utc.timestamp() <= start < end <= c.not_valid_after_utc.timestamp()
                      for c in (root, leaf, app)), "public_directory_scope")
    if live:
        p.require(start <= time.time() < end, "public_directory_scope")
    return info


def open_search(release):
    settings(release)
    card, proof = reader.search(release, [], laboratory=laboratory(release))
    leaf = x509.load_pem_x509_certificate(proof["tls_certificate"].encode("ascii"))
    start = proof["started_ns"] // 10**9
    info = dict(profile=VERSION, release=release, card=card, tls_certificate=proof["tls_certificate"],
                state="ACTIVE", issued=start, expires=min(start+3600, int(leaf.not_valid_after_utc.timestamp())))
    return validate(info, live=True), proof


def destination(info, card, operation):
    validate(info, live=True)
    release = info["release"]
    p.require(supported(release), "public_training_route")
    if operation == "DOMAIN_SEARCH":
        p.require(card == info["card"], "public_directory_identity")
    else:
        p.require(operation == "DOMAIN_QUOTE" and sys.platform == "darwin"
                  and card["port"] == SLOT and card["signer"] != info["card"]["signer"], "public_training_route")
    return release["address"]


def origin(source, info, endpoint):
    proof = source["proof"]
    p.require(source["action"] in ("SEARCH","PLACE") and proof["tls_certificate"] == info["tls_certificate"]
              and info["issued"] == proof["started_ns"]//10**9
              and proof["started_ns"] <= proof["ended_ns"] <= source["at_ns"]
              and proof["signer"] == info["card"]["signer"], "public_directory_identity")
    if endpoint is not None:
        p.require(endpoint["port"] in (SLOT,38565), "public_training_route")
