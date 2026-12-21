"""Always-on multi-world entry for the existing Green discovery protocol.

Only a provisioned room's private relay receives its Unix socket mount. Each
request still authenticates the owner, certificate and signed grant in service.py.
"""
import argparse
import concurrent.futures
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import socket
import sqlite3
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import service as engine

STATE = Path('/state/tenants')
SOCKETS = Path('/sockets')
MAX_FRAME = 1024 * 1024
SIGNED_CLOCK_WAIT = 2
TABLES = ('create table if not exists seen(id text primary key);'
          'create table if not exists publications(revision integer primary key, descriptor blob, request_id text unique not null);'
          'create table if not exists receipts(id text primary key,role text,request blob,response blob);')


def valid_room(name):
    if not re.fullmatch('[a-f0-9]{32}', name):
        raise ValueError('invalid_room_identity')
    return name


def path_for(name):
    return SOCKETS / valid_room(name) / 'directory.sock'


def jsonfile(path):
    return json.loads(path.read_bytes())


def existing_engine(action, store, *args, data=None):
    result = subprocess.run([sys.executable, '-I', '-B', str(HERE/'service.py'), action,
                             '--state', str(store), *args], input=data, stdout=subprocess.PIPE, check=True, timeout=20)
    return result.stdout


def init_world(room):
    store = STATE / room
    if (store/'closed').exists():raise ValueError('room_closed')
    if not (store/'PUBLIC.json').exists():
        with tempfile.TemporaryDirectory(prefix='.initializing-', dir=STATE) as stage:
            fresh = Path(stage)/'world'
            existing_engine('init', fresh, '--port', '29443')
            fresh.rename(store)
    (SOCKETS/room).mkdir(mode=0o755, exist_ok=True)
    return jsonfile(store/'PUBLIC.json')


def frozen(path, raw):
    """Store one immutable canonical input before a dependent effect is admitted."""
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('different_enrollment_evidence')
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.evidence-', delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        # All writers hold .admin. Link rather than replacing an existing commitment.
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def packet():
    raw = sys.stdin.buffer.read(MAX_FRAME + 1)
    return engine.c.decode(raw, limit=MAX_FRAME)


def pin_exports(room, build, end, exports):
    c = engine.c
    c.hash_value(build)
    store = STATE / room
    own = jsonfile(store/'PUBLIC.json')
    c.require(not (store/'closed').exists(), 'room_closed')
    c.require(type(end) is int and int(time.time()) < end <= int(time.time()) + 7200, 'field_end')
    c.shape(exports, ('customer', 'bank', 'kitchen', 'pizzeria'))
    for role, peer in exports.items():
        engine.i.public(peer, build)
        c.require(peer['role'] == role and peer['run_id'] == own['run_id'], 'authenticated_peer_world')
    peers = dict(exports, drs=own)
    for field in ('installation_id', 'instance', 'tls_sha256'):
        c.require(len({p[field] for p in peers.values()}) == 5, 'independent_peer_exports')
    anchor = dict(tenant=room, build=build, until=end, peers=peers)
    frozen(store/'authenticated-peers.json', c.canonical(anchor))
    return {'pinned': True, 'sha256': c.sha(anchor)}


def verify_admission(room, anchor, membership, build, end, pin, now, *, clock_grace=0):
    c = engine.c
    c.shape(membership, ('roster', 'invitation'))
    roster = membership['roster']
    c.shape(roster, ('version', 'run_id', 'source_build', 'peers'))
    c.require(anchor['tenant'] == room and (anchor['build'], anchor['until']) == (build, end), 'anchor_scope')
    peers = anchor['peers']
    world = peers['drs']['run_id']
    c.require(roster['version'] == 'green.network08_roster.v01' and roster['run_id'] == world
              and roster['source_build'] == build and roster['peers'] == peers and c.sha(roster) == pin,
              'authenticated_roster_binding')
    invitation = c.verify(membership['invitation'], peers['pizzeria']['public_keys'],
                          'SHARED_TRAINING_WORLD_MEMBERSHIP', pin)
    fields=('version','world','profile','roles','issued','until','nonce')
    c.shape(invitation, fields+(('stock',) if 'stock' in invitation else ()))
    if 'stock' in invitation:
        stock=invitation['stock']
        c.shape(stock,('version','installation','recipe_sha256'))
        recipe=c.sha(dict(version='green.kitchen.recipe.v01',item='mushroom',ingredient='mushrooms',unit='portion',per_item=2))
        c.require(stock['version']=='green.kitchen_stock.binding.v01' and type(stock['installation']) is str
                  and re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',stock['installation'])
                  and stock['recipe_sha256']==recipe,'signed_kitchen_stock_scope')
    c.hash_value(invitation['nonce'])
    c.require((invitation['version'], invitation['world'], invitation['profile']) ==
              ('green.field_training_world.v01', world, 'shared_training_sale_v01')
              and invitation['roles'] == {role: c.sha(peer) for role, peer in peers.items()},
              'signed_field_admission')
    c.require(type(invitation['issued']) is type(invitation['until']) is int
              and invitation['issued'] < invitation['until'] == end <= invitation['issued'] + 7200,
              'signed_admission_deadline')
    if clock_grace and invitation['issued'] > now:
        now = engine.time_for_signed_issue(invitation['issued'], clock_grace)
    c.require(invitation['issued'] <= now < end, 'signed_admission_deadline')
    return c.sha(membership)


def enroll(room, build, end, pin):
    store = STATE / room
    if (store/'closed').exists():
        raise ValueError('room_closed')
    anchor = jsonfile(store/'authenticated-peers.json')
    membership = packet()
    evidence_hash = verify_admission(room, anchor, membership, build, end, pin, int(time.time()),
                                     clock_grace=SIGNED_CLOCK_WAIT)
    frozen(store/'signed-admission.json', engine.c.canonical(membership))
    if not (store/'grant.json').exists():
        existing_engine('enroll', store, '--offer', '/dev/stdin', '--build', build, '--field-end', str(end),
                        '--sha256', pin, data=engine.c.canonical(membership['roster']))
    grant = jsonfile(store/'grant.json')
    if (grant['roster_sha256'], grant['client_build'], grant['until']) != (pin, build, end):
        raise ValueError('different_enrollment')
    for _ in range(60):
        if path_for(room).is_socket():
            return {'ready': True, 'admission_sha256': evidence_hash, 'anchor_sha256': engine.c.sha(anchor)}
        time.sleep(.12)
    raise TimeoutError('directory_listener_not_ready')


def read_session(store):
    own = jsonfile(store/'PUBLIC.json')
    grant = jsonfile(store/'grant.json')
    anchor = jsonfile(store/'authenticated-peers.json')
    proof = jsonfile(store/'signed-admission.json')
    verify_admission(store.name, anchor, proof, grant['client_build'], grant['until'], grant['roster_sha256'], int(time.time()))
    if anchor['peers']['drs']!=own or grant['peers']!={role:anchor['peers'][role] for role in ('pizzeria','customer')}:
        raise ValueError('directory_pin_mismatch')
    cert = engine.ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    cert.minimum_version=ssl.TLSVersion.TLSv1_3
    cert.verify_mode=ssl.CERT_REQUIRED
    cert.load_cert_chain(str(store/'tls_certificate.pem'),str(store/'private/tls_key.pem'))
    cert.load_verify_locations(cadata=''.join(p['tls_certificate_pem'] for p in grant['peers'].values()))
    key=engine.Ed25519PrivateKey.from_private_bytes(engine.i.read(store/'private/service.key',private=True))
    if key.public_key().public_bytes_raw().hex()!=own['public_keys']['service_ed25519']:
        raise ValueError('directory_signer_binding')
    return cert, own, grant, key


def handle(connection, store, session, capacity):
    cert,own,grant,key = session
    authenticated = False
    try:
        with connection:
            connection.settimeout(5)
            with cert.wrap_socket(connection,server_side=True) as tls:
                authenticated = True
                with (store/'execution.lock').open('ab') as lock:
                    fcntl.flock(lock, fcntl.LOCK_SH)
                    if (store/'closed').exists() or time.time()>=grant['until']:return
                    with contextlib.closing(sqlite3.connect(store/'directory.sqlite',timeout=5)) as db:
                        engine.handle(tls, db, store, own, grant, key, clock_grace=SIGNED_CLOCK_WAIT)
    except (ValueError, KeyError, TypeError, sqlite3.DatabaseError) as exc:
        if authenticated:
            reason = str(exc) if isinstance(exc, ValueError) else ''
            safe = ('directory_request_not_current', 'directory_grant_not_current', 'directory_request_binding',
                    'directory_publication_sequence', 'directory_root_refused', 'directory_game_grant_expired')
            print('SHARED_DRS_REFUSED', reason if reason in safe else 'authenticated_request_rejected', flush=True)
    except (OSError, EOFError):
        pass
    finally:
        capacity.release()


RETENTION = 24 * 60 * 60

def purge(now, active):
    """Release expired tenant material; keep the short evidence window for replay."""
    with (STATE/'.admin').open('ab') as gate:
        try:
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        for store in STATE.iterdir():
            if store.is_symlink() or not store.is_dir():
                continue
            if store.name.startswith(('.initializing-', '.retiring-')):
                if now - store.stat().st_mtime > RETENTION:
                    shutil.rmtree(store)
                continue
            if not re.fullmatch('[a-f0-9]{32}', store.name) or store.name in active:
                continue
            closed, grant, identity = (store/n for n in ('closed','grant.json','PUBLIC.json'))
            if closed.exists():
                terminal = closed.stat().st_mtime
            elif grant.exists():
                terminal = jsonfile(grant)['until']
            else:
                terminal = (identity if identity.exists() else store).stat().st_mtime
            if now - terminal <= RETENTION:
                continue
            with (store/'execution.lock').open('ab') as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                path_for(store.name).unlink(missing_ok=True)
                try:
                    (SOCKETS/store.name).rmdir()
                except FileNotFoundError:
                    pass
                # Atomic retirement prevents opening half-removed enrollment data.
                retired = STATE/('.retiring-' + store.name)
                store.rename(retired)
                shutil.rmtree(retired)
        for area in SOCKETS.iterdir():
            if (not area.is_symlink() and area.is_dir() and re.fullmatch('[a-f0-9]{32}', area.name)
                    and not (STATE/area.name).exists() and now-area.stat().st_mtime>RETENTION):
                path_for(area.name).unlink(missing_ok=True)
                area.rmdir()


def serve():
    slots=threading.BoundedSemaphore(24)
    channels={}
    for area in SOCKETS.iterdir():
        if re.fullmatch('[a-f0-9]{32}',area.name) and not area.is_symlink():
            path_for(area.name).unlink(missing_ok=True)
    next_sweep=0
    with selectors.DefaultSelector() as selector, concurrent.futures.ThreadPoolExecutor(max_workers=24) as workers:
        while True:
            now=time.time()
            for room,(listener,ctx) in list(channels.items()):
                store=STATE/room
                if (store/'closed').exists() or now>=ctx[2]['until']:
                    selector.unregister(listener);listener.close()
                    path_for(room).unlink(missing_ok=True)
                    del channels[room]
            if now>=next_sweep:
                purge(now,channels)
                next_sweep=now+60
            for area in SOCKETS.iterdir():
                if not re.fullmatch('[a-f0-9]{32}',area.name) or area.name in channels:continue
                store=STATE/area.name
                if not (store/'grant.json').exists() or (store/'closed').exists():continue
                try:
                    session=read_session(store)
                    if now>=session[2]['until']:continue
                    with contextlib.closing(sqlite3.connect(store/'directory.sqlite')) as db:
                        db.executescript(TABLES)
                    sockpath=path_for(area.name);sockpath.unlink(missing_ok=True)
                    listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
                    try:
                        listener.bind(str(sockpath))
                        sockpath.chmod(0o666)
                        listener.listen(16)
                        selector.register(listener,selectors.EVENT_READ,area.name)
                    except BaseException:
                        listener.close();raise
                    channels[area.name]=(listener,session)
                except (OSError,ValueError,sqlite3.DatabaseError):
                    continue
            for event,_ in selector.select(.25):
                listener,session=channels[event.data]
                client,_=listener.accept()
                if slots.acquire(blocking=False):
                    workers.submit(handle,client,STATE/event.data,session,slots)
                else:
                    client.close()


def close_world(room):
    store=STATE/room
    if store.exists():
        with (store/'execution.lock').open('ab') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if not (store/'closed').exists():
                (store/'closed').touch(mode=0o600)
        for _ in range(40):
            if not path_for(room).exists():break
            time.sleep(.1)
        else:raise TimeoutError('directory_revoke_pending')
        # Leave the signed evidence in state; stop scanning closed room endpoints.
        try:(SOCKETS/room).rmdir()
        except FileNotFoundError:pass
    return {'closed':True}


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('serve','init','pin','enroll','report','close'))
    p.add_argument('room',nargs='?',type=valid_room)
    p.add_argument('--build');p.add_argument('--field-end',type=int);p.add_argument('--sha256')
    a=p.parse_args()
    STATE.mkdir(mode=0o700,exist_ok=True)
    if a.action=='serve':
        with (STATE/'.instance').open('ab') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            print('SHARED_GREEN_DIRECTORY_READY',flush=True)
            serve()
        return
    if not a.room:p.error('room required')
    with (STATE/'.admin').open('ab') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if a.action=='init':result=init_world(a.room)
        elif a.action=='pin':result=pin_exports(a.room,a.build,a.field_end,packet())
        elif a.action=='enroll':result=enroll(a.room,a.build,a.field_end,a.sha256)
        elif a.action=='report':result=json.loads(existing_engine('report',STATE/a.room))
        else:result=close_world(a.room)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
