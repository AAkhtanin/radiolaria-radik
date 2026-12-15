"""Issue a synthetic instrument to the named customer in a signed training roster."""
import base64
import time
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

PURPOSE = 'SHARED_GUEST_TOY_INSTRUMENT'
VERSION = 'green.guest_wallet_delivery.v01'


def parameters(seat):
    label = seat.c.canonical([VERSION, seat.world, seat.c.sha(seat.roster),
                              seat.roster['peers']['customer']['installation_id']])
    return padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=label)


def issue(seat):
    cert = x509.load_pem_x509_certificate(seat.roster['peers']['customer']['tls_certificate_pem'].encode())
    encrypted = cert.public_key().encrypt(seat.c.canonical(seat.start['private_setup']), parameters(seat))
    body = dict(version=VERSION, admission=seat.c.sha(seat.invite), valid_until=seat.invite['value']['until'], customer=seat.roster['peers']['customer']['installation_id'],
                ciphertext=base64.b64encode(encrypted).decode('ascii'))
    return seat.c.sign(seat.cap, seat.keys, PURPOSE, body, seat.c.sha(seat.roster))


def redeem(seat, packet):
    body = seat.c.verify(packet, seat.roster['peers']['bank']['public_keys'], PURPOSE, seat.c.sha(seat.roster))
    seat.c.shape(body, ('version', 'admission', 'valid_until', 'customer', 'ciphertext'))
    seat.c.require(body['version'] == VERSION and body['admission'] == seat.c.sha(seat.invite) and
                   body['valid_until'] == seat.invite['value']['until'] and int(time.time()) < body['valid_until'] and
                   body['customer'] == seat.own['installation_id'],
                   'guest_wallet_wrong_recipient')
    key = serialization.load_pem_private_key(seat.i.read(seat.folder/'private/tls_key.pem', private=True), password=None)
    return seat.c.decode(key.decrypt(base64.b64decode(body['ciphertext'], validate=True), parameters(seat)))
