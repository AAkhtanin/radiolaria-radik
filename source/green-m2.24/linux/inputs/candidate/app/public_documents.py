"""Public service capabilities on the Green length-framed TLS transport.

This audience accepts only service advertisements and read-only document requests.
The private room HELLO, membership policy and commerce keys are separate.
"""
import json
import os
from pathlib import Path
import re
import secrets
import socket
import socketserver
import ssl
import sys
import struct
import threading
import time
from types import SimpleNamespace
import unicodedata

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from . import network08_identity as ident

VERSION = 'green.public_service_document.v01'
CAPABILITY = 'public.price_list.v01'
DOMAIN_CAPABILITY = 'public.home_domain.v01'
MAX_FRAME = 131072
TRAINING_SLOTS=range(38464,38496)
require = ident.require
raw = ident.canonical


def digest(value):
    return ident.sha(raw(value))


def shape(value, fields):
    require(type(value) is dict and set(value) == set(fields.split()), 'public_document_shape')


def label(value, limit):
    require(type(value) is str and value == value.strip() and value.isprintable()
            and 0 < len(value.encode()) <= limit, 'public_label')
    return unicodedata.normalize('NFC', value)


def words(value):
    return re.findall(r'[^\W_]+', unicodedata.normalize('NFKC',value).casefold(), re.UNICODE)


def tag(value):
    return 'term' + ident.sha(value.encode())


def digest_format(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value), 'public_digest')
    return value


def endpoint(card):
    shape(card, 'port certificate signer')
    require(type(card['port']) is int and 1024 <= card['port'] <= 65535, 'public_loopback_endpoint')
    cert, fp = ident.certificate(card['certificate'])
    require(fp == card['signer'], 'public_certificate_pin')
    return cert


def inventory(items):
    require(type(items) is list and 1 <= len(items) <= 32, 'public_price_list_bounds')
    seen = set()
    for item in items:
        shape(item, 'item unit_price_minor available')
        name = label(item['item'],96)
        require(name == item['item'] and name.casefold() not in seen and type(item['available']) is bool
                and type(item['unit_price_minor']) is int and 1 <= item['unit_price_minor'] <= 100000,
                'public_unique_priced_item')
        seen.add(name.casefold())
    return items


def certificate_for(store):
    return ident.read(store/'tls_certificate.pem').decode('ascii')


def sign(store, purpose, value):
    key = serialization.load_pem_private_key(ident.read(store/'private/tls_key.pem',private=True), password=None)
    body = dict(version=VERSION, purpose=purpose, value=value)
    signature = key.sign(raw(body), padding.PKCS1v15(), hashes.SHA256()).hex()
    return dict(body, signature=signature)


def verify(card, purpose, signed):
    cert = endpoint(card)
    shape(signed,'version purpose value signature')
    require(signed['version'] == VERSION and signed['purpose'] == purpose, 'public_signature_purpose')
    require(type(signed['signature']) is str and len(signed['signature']) == cert.public_key().key_size // 4,
            'public_signature_size')
    body = {k:signed[k] for k in ('version','purpose','value')}
    try:
        cert.public_key().verify(bytes.fromhex(signed['signature']),raw(body),padding.PKCS1v15(),hashes.SHA256())
    except (ValueError,TypeError, InvalidSignature) as error:
        raise ValueError('public_signature_invalid') from error
    return signed['value']


def advertisement(signed, *, current=True):
    value = signed['value']
    is_domain=value.get('capability')==DOMAIN_CAPABILITY
    shape(value,'capability policy owner endpoint terms revision issued until '+('descriptor' if is_domain else 'menu_sha256'))
    card = value['endpoint']
    verify(card,'owner.public_listing',signed)
    digest_format(value['policy'])
    if is_domain:
        desc=value['descriptor']
        shape(desc,'package_sha256 input result reserve label minimum maximum default')
        digest_format(desc['package_sha256'])
        require(all(type(desc[k]) is str and re.fullmatch(r'green\.domain\.[a-z_]+\.v01',desc[k]) for k in ('input','result'))
                and (desc['reserve'] is None or desc['reserve']=='green.domain.reservation.v01')
                and label(desc['label'],80)==desc['label']
                and all(type(desc[k]) is int for k in ('minimum','maximum','default'))
                and 1<=desc['minimum']<=desc['default']<=desc['maximum']<=1440,'public_domain_descriptor')
    else:
        digest_format(value['menu_sha256'])
    require(value['capability'] in (CAPABILITY,DOMAIN_CAPABILITY) and label(value['owner'],96) == value['owner']
            and type(value['revision']) is int and value['revision'] >= 1, 'public_advertisement')
    require(type(value['terms']) is list and 1 <= len(value['terms']) <= 24
            and all(words(label(x,64)) == [x] for x in value['terms'])
            and len(set(value['terms'])) == len(value['terms']), 'public_service_terms')
    require(type(value['issued']) is int and type(value['until']) is int
            and 0 < value['until'] - value['issued'] <= 12*3600, 'public_listing_scope')
    if current:
        require(value['issued'] <= time.time() < value['until'], 'public_listing_expired')
    return value


def receive(sock):
    def exact(size):
        parts = bytearray()
        while len(parts) < size:
            chunk = sock.recv(size-len(parts))
            if not chunk:
                raise EOFError('public_frame_incomplete')
            parts.extend(chunk)
        return bytes(parts)
    size, = struct.unpack('!I',exact(4))
    require(0 < size <= MAX_FRAME,'public_frame_bound')
    body = exact(size)
    value = json.loads(body)
    require(raw(value) == body, 'public_canonical_frame')
    return value


def send(sock, value):
    body = raw(value)
    require(len(body) <= MAX_FRAME,'public_frame_bound')
    sock.sendall(struct.pack('!I',len(body))+body)


def request(card, operation, data, *, signed_refusals=False,profile=None):
    endpoint(card)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.check_hostname = False
    ctx.load_verify_locations(cadata=card['certificate'])
    nonce = secrets.token_hex(32)
    message = dict(version=VERSION, operation=operation, nonce=nonce, data=data)
    start = time.time_ns()
    host='127.0.0.1'
    if profile is not None:
        from . import field_profile
        host=field_profile.destination(profile,card,operation)
    elif sys.platform=='linux' and card['port']==38461 and operation in ('PUBLISH','WITHDRAW','DOMAIN_SEARCH'):
        host='172.29.239.2'
    with socket.create_connection((host,card['port']),timeout=8) as sock:
        with ctx.wrap_socket(sock,server_hostname=None) as secure:
            require(ident.sha(secure.getpeercert(binary_form=True)) == card['signer'],'public_tls_peer')
            if profile is not None:field_profile.validate(profile)
            send(secure,message)
            reply = receive(secure)
    end = time.time_ns()
    value = verify(card,'reply.'+operation,reply)
    shape(value,'nonce request_sha256 received_ns finished_ns result')
    require(value['nonce'] == nonce and value['request_sha256'] == digest(message)
            and type(value['received_ns']) is int and type(value['finished_ns']) is int
            and value['received_ns'] <= value['finished_ns'], 'public_reply_join')
    if 'error' in value['result'] and not signed_refusals:
        raise ValueError(str(value['result']['error'])[:96])
    return value['result'], dict(operation=operation,request=message,reply=reply,
                                 signer=card['signer'],started_ns=start,ended_ns=end)


class Listener:
    """One owner and one finite protocol behind an independently scheduled responder."""
    def __init__(self, store, role, handle, code, *, port=0, public_training=False):
        self.store = Path(store)
        if not self.store.exists():
            ident.initialize(self.store,role,'portable:'+secrets.token_hex(16),'127.0.0.1',0,
                             SimpleNamespace(identity=VERSION,code_root=code))
        setup = ident.load_setup(self.store,VERSION)
        require(setup['role'] == role, 'public_service_owner_role')
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(str(self.store/'tls_certificate.pem'),str(self.store/'private/tls_key.pem'))
        class Handler(socketserver.BaseRequestHandler):
            def handle(handler):
                handler.request.settimeout(8)
                try:
                    with ctx.wrap_socket(handler.request,server_side=True) as secure:
                        msg = receive(secure)
                        shape(msg,'version operation nonce data')
                        digest_format(msg['nonce'])
                        require(msg['version'] == VERSION and type(msg['operation']) is str
                                and len(msg['operation']) <= 16, 'public_request_profile')
                        if public_training:
                            require(msg['operation']=='DOMAIN_QUOTE','public_training_operation')
                        started = time.time_ns()
                        try:
                            result = handle(msg['operation'],msg['data'])
                        except (ValueError,IndexError,KeyError,TypeError) as error:
                            reason = str(error)
                            result = dict(error=reason if re.fullmatch(r'public_[a-z_]+',reason) else 'public_request_refused')
                        payload = dict(nonce=msg['nonce'],request_sha256=digest(msg),received_ns=started,
                                       finished_ns=time.time_ns(),result=result)
                        reply=sign(self.store,'reply.'+msg['operation'],payload)
                        if msg['operation']=='READ' and 'document' in result:
                            sys.audit('radik.home.menu_reply',payload['request_sha256'],result['document']['revision'])
                        send(secure,reply)
                        if public_training:
                            sys.audit('green.domain.reply',dict(operation=msg['operation'],request=digest(msg),
                                reply=digest(reply),received_ns=started,finished_ns=payload['finished_ns'],
                                source='READER' if port in range(38564,38596) else handler.client_address[0]))
                except (OSError,EOFError,ValueError,TypeError,KeyError):
                    return
        host='127.0.0.1'
        if public_training and sys.platform=='linux':
            require(role=='pizzeria' and port==0,'public_training_profile')
            # Only the local Docker deployment can select a listener slot.
            port=int(os.environ['GREEN_TRAINING_SLOT'])
            field=port in range(38564,38596)
            entries=[line.split() for line in Path('/etc/hosts').read_text().splitlines()]
            host,=[r[0] for r in entries if len(r)>1 and socket.gethostname() in r[1:] and r[0].startswith('172.29.240.' if field else '172.29.239.')]
            require(host=='172.29.240.3' if field else port in TRAINING_SLOTS and int(host.split('.')[-1]) in range(3,31),'public_training_profile')
        slots=[port]
        if public_training and sys.platform=='darwin':
            import errno
            require(role=='pizzeria' and port==0,'public_training_profile')
            slots=secrets.SystemRandom().sample(TRAINING_SLOTS,len(TRAINING_SLOTS))
        for port in slots:
            try:
                self.server=socketserver.TCPServer((host,port),Handler,bind_and_activate=True)
                break
            except OSError as exc:
                if len(slots)==1 or exc.errno!=errno.EADDRINUSE or port==slots[-1]:raise
        if public_training:sys.audit('green.domain.listener',host,port)
        self.thread = None
        self.card = dict(port=self.server.server_address[1],certificate=certificate_for(self.store),
                         signer=setup['tls_sha256'])

    def start(self):
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True,name='green-public-document')
        self.thread.start()

    def close(self):
        if self.thread:
            self.server.shutdown()
            self.thread.join()
        self.server.server_close()


def fetch(ad):
    record = advertisement(ad)
    require(record['capability']==CAPABILITY,'public_menu_capability')
    result, span = request(record['endpoint'],'READ',dict(advertisement=digest(ad),capability=record['capability']))
    shape(result,'document')
    doc = result['document']
    require(type(doc) is dict and set(doc) in ({'revision','currency','items'}, {'revision','currency','items','sale'}),
            'public_document_shape')
    inventory(doc['items'])
    require(doc['currency']=='GAME_EUR' and type(doc['revision']) is int and doc['revision']==record['revision']
            and digest(doc)==record['menu_sha256'], 'public_document_revision_join')
    advertisement(ad)
    return doc, span
