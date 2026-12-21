"""Versioned public identity for the opt-in discovery-only TLS service."""
import ipaddress
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from . import network08_identity as ident

VERSION = 'green.hosted_menu_directory.v01'
ROOT = ident.ROOTS['drs']
PURPOSES = ('NETWORK08_SESSION_HELLO', 'NETWORK08_DISCOVERY_RESPONSE')
# Replaced by the exact Linux service inventory at build time.
SERVICE_BUILD = 'b826417a835bfeb702c5bf230070ac52924f82b3bec47ed3d49e530685d11d3f'


PRIVATE_SERVICE_BUILD = 'd3dca69ffd98bd79cb54333baca3ccbbe6fb28ae9d1cdd11067543b8cecf2434'

ONLINE_SERVICE_BUILD = 'e998cde73f33ef203dc47702245a92f4311f79abf328ee854e46cfa6c53f4565'

FIELD_SERVICE_BUILD = '2fa65ced3004037a761c72168db19a6166ba5d17573dcba16890f9b8d011f40f'

SHARED_SERVICE_BUILD = '113e31862ac48b79f6b9e3c4c3ae5006e506ef79410a0185a56fe65bf0f3f473'


def address(endpoint):
    ident.require(type(endpoint) is dict and set(endpoint) == {'host','port'}, 'hosted_endpoint_shape')
    ip = ipaddress.IPv4Address(endpoint['host'])
    ident.require(str(ip) == endpoint['host'] and not (ip.is_multicast or ip.is_unspecified or
                  ip.is_reserved or ip.is_link_local) and type(endpoint['port']) is int and
                  0 < endpoint['port'] < 65536, 'hosted_numeric_unicast_endpoint')
    return str(ip), endpoint['port']


def identity(peer):
    ident.require(set(peer) == {'version','role','root','installation_id','instance','run_id','source_build',
                  'public_keys','endpoint','tls_certificate_pem','tls_sha256'}, 'hosted_identity_shape')
    ident.require((peer['version'],peer['role'],peer['root']) == (VERSION,'drs',ROOT)
                  and peer['source_build'] in (SERVICE_BUILD,PRIVATE_SERVICE_BUILD,ONLINE_SERVICE_BUILD,FIELD_SERVICE_BUILD,SHARED_SERVICE_BUILD), 'hosted_role_build_protocol')
    for name,prefix in [('run_id','portable'),('installation_id','installation'),('instance','instance')]:
        ident.require(re.fullmatch(prefix + ':[0-9a-f]{32}',peer[name]),'hosted_identity_domain')
    cert,fp = ident.certificate(peer['tls_certificate_pem'])
    ident.require(fp == peer['tls_sha256'] and cert.subject.get_attributes_for_oid(ident.NameOID.COMMON_NAME)[0].value
                  == peer['installation_id'],'hosted_identity_certificate')
    k = peer['public_keys']
    ident.require(set(k)=={'service_ed25519'} and re.fullmatch('[0-9a-f]{64}',k['service_ed25519']),
                  'hosted_service_signing_identity')
    address(peer['endpoint'])
    return peer


def signed_bytes(purpose, roster, value):
    ident.require(purpose in PURPOSES and re.fullmatch('[0-9a-f]{64}',roster),'hosted_signature_domain')
    return ident.canonical([VERSION, purpose, roster, value])


def verify(peer, envelope, purpose, roster):
    ident.require(set(envelope)=={'value','service_signature'},'hosted_signature_shape')
    raw=signed_bytes(purpose,roster,envelope['value'])
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(peer['public_keys']['service_ed25519'])).verify(
            bytes.fromhex(envelope['service_signature']),raw)
    except InvalidSignature as error:
        raise ValueError('hosted_directory_signature_invalid') from error
    return envelope['value']
