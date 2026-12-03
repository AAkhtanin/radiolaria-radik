"""Unprivileged HTTPS rendezvous for the three-seat Green field game."""
import argparse
import base64
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import ssl
import threading
import time
from collections import OrderedDict
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Refused(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def need(condition, status, message):
    if not condition:
        raise Refused(status, message)


def is_hex(value, length):
    return isinstance(value, str) and len(value) == length and re.fullmatch('[a-f0-9]+', value) is not None


def good_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', value):
        return False
    raw = base64.b64decode(value[12:], validate=True)
    return raw.startswith(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20') and len(raw) == 51


def public_ip(value):
    try:
        address = ipaddress.IPv4Address(value)
    except (ValueError, TypeError):
        return False
    return str(address) == value and address.is_global and not address.is_multicast


def digest(value):
    return hashlib.sha256(value.encode('ascii')).hexdigest()


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')


class LobbyStore:
    def __init__(self, database, jobs, results, *, max_rooms=8, create_per_hour=6, now=time.time):
        self.database = Path(database)
        self.jobs, self.results = Path(jobs), Path(results)
        self.max_rooms, self.create_per_hour = max_rooms, create_per_hour
        self.now = now
        self.jobs.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with closing(self.connect()) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS rooms(id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE,
                    created INTEGER NOT NULL, source TEXT NOT NULL, until INTEGER NOT NULL,
                    state TEXT NOT NULL DEFAULT 'waiting');
                CREATE TABLE IF NOT EXISTS players(session TEXT PRIMARY KEY, room TEXT NOT NULL REFERENCES rooms(id)
                    ON DELETE CASCADE, label TEXT NOT NULL, key TEXT NOT NULL, ip TEXT NOT NULL,
                    UNIQUE(room,label), UNIQUE(room,key));
                CREATE INDEX IF NOT EXISTS rooms_expire ON rooms(until);
            """)
            db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)', ('invite_key', secrets.token_bytes(32)))
            self.master = bytes(db.execute("SELECT value FROM settings WHERE name='invite_key'").fetchone()[0])

    def connect(self):
        db = sqlite3.connect(self.database, timeout=4, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    def share(self, room_id):
        return hmac.new(self.master, b'green.room.invite.v1:' + room_id.encode('ascii'), 'sha256').hexdigest()[:48]

    def cleanup(self, db, now):
        expired = db.execute("SELECT id FROM rooms WHERE until<=? AND state!='closed'", (now,)).fetchall()
        for row in expired:
            (self.jobs / (row['id'] + '.json')).unlink(missing_ok=True)
        db.execute("UPDATE rooms SET state='closed' WHERE until<=? AND state!='closed'", (now,))
        db.execute("DELETE FROM rooms WHERE state='closed' AND until<?", (now - 86400,))

    def emit_job(self, room, players):
        path = self.jobs / (room['id'] + '.json')
        if path.exists():
            return
        body = json_bytes(dict(players=[dict(key=p['key'], ip=p['ip']) for p in players], until=room['until']))
        tmp = self.jobs / ('.' + secrets.token_hex(16) + '.tmp')
        try:
            with tmp.open('xb') as f:
                f.write(body)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

    def worker_result(self, room_id, players, now):
        try:
            with (self.results / (room_id + '.json')).open('rb') as f:
                raw = f.read(12289)
        except FileNotFoundError:
            return None
        need(len(raw) <= 12288, 503, 'invalid_worker_result')
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise Refused(503, 'invalid_worker_result')
        if result == {'state': 'closed'}:
            return result
        need(isinstance(result, dict) and set(result) == {'state','invitations'} and result['state'] == 'ready'
             and isinstance(result['invitations'], list) and len(result['invitations']) == len(players) == 3,
             503, 'invalid_worker_result')
        fields = {'version', 'room', 'world', 'player', 'key', 'host', 'port', 'host_key', 'join', 'end'}
        common = None
        for p, inv in zip(players, result['invitations']):
            need(isinstance(inv, dict) and set(inv) == fields and inv['version'] == 'green.field_invite.v1'
                 and inv['key'] == p['key'] and inv['player'] == p['label']
                 and isinstance(inv['room'], str) and re.fullmatch('radik21-[a-f0-9]{16}', inv['room'])
                 and isinstance(inv['world'], str) and re.fullmatch('portable:[a-f0-9]{32}', inv['world'])
                 and public_ip(inv['host']) and good_key(inv['host_key']) and type(inv['port']) is int
                 and 1 <= inv['port'] <= 65535 and type(inv['join']) is int and type(inv['end']) is int
                 and inv['join'] < inv['end'] <= now + 7500, 503, 'invalid_worker_result')
            current = {k:v for k,v in inv.items() if k not in ('key','player')}
            need(common is None or current == common, 503, 'invalid_worker_result')
            common = current
        if common['end'] <= now:
            return {'state': 'closed'}
        return result

    def request(self, action, msg, peer_ip):
        fields = {'key','session'}
        if action == 'join':
            fields.add('invite')
        need(action in ('create','join','status'), 404, 'unknown_operation')
        need(isinstance(msg, dict) and set(msg) == fields and good_key(msg['key']) and is_hex(msg['session'],64),
             400, 'invalid_request')
        if action == 'join':
            need(is_hex(msg['invite'],48), 400, 'invalid_invite')
        need(public_ip(peer_ip), 403, 'public_ipv4_required')
        session = digest('green.lobby.session:' + msg['session'])
        now = int(self.now())
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.cleanup(db, now)
            person = db.execute('SELECT * FROM players WHERE session=?', (session,)).fetchone()
            if person:
                need(hmac.compare_digest(person['key'], msg['key']), 403, 'wrong_session')
                room_id, label = person['room'], person['label']
                if action == 'join':
                    need(label in 'BC' and hmac.compare_digest(self.share(room_id), msg['invite']), 409, 'session_bound')
                if action == 'create':
                    need(label == 'A', 409, 'session_bound')
            elif action == 'status':
                raise Refused(404, 'unknown_session')
            elif action == 'create':
                total = db.execute("SELECT count(*) FROM rooms WHERE state!='closed'").fetchone()[0]
                local = db.execute('SELECT count(*) FROM rooms WHERE source=? AND created>?', (peer_ip, now-3600)).fetchone()[0]
                recent = db.execute('SELECT count(*) FROM rooms WHERE created>?', (now-3600,)).fetchone()[0]
                need(total < self.max_rooms and local < self.create_per_hour and recent < self.max_rooms*4,
                     429, 'room_capacity')
                room_id = secrets.token_hex(16)
                token_hash = digest(self.share(room_id))
                db.execute('INSERT INTO rooms(id,token,created,source,until) VALUES(?,?,?,?,?)',
                           (room_id, token_hash, now, peer_ip, now+2400))
                label = 'A'
            else:
                row = db.execute('SELECT * FROM rooms WHERE token=?', (digest(msg['invite']),)).fetchone()
                need(row is not None and row['state'] == 'waiting' and row['until'] > now, 403, 'invite_unavailable')
                room_id = row['id']
                existing = db.execute('SELECT key FROM players WHERE room=?', (room_id,)).fetchall()
                need(len(existing)<3 and msg['key'] not in (p['key'] for p in existing), 409, 'seat_unavailable')
                label = 'ABC'[len(existing)]
            if person is None:
                db.execute('INSERT INTO players(session,room,label,key,ip) VALUES(?,?,?,?,?)',
                           (session,room_id,label,msg['key'],peer_ip))
            room = db.execute('SELECT * FROM rooms WHERE id=?', (room_id,)).fetchone()
            players = db.execute('SELECT * FROM players WHERE room=? ORDER BY label', (room_id,)).fetchall()
            state = room['state']
            reply = dict(state=state, players=len(players))
            if state!='closed' and len(players)==3:
                # Commit participant enrollment before making an independently consumed job visible.
                db.commit()
                db.execute('BEGIN IMMEDIATE')
                room = db.execute('SELECT * FROM rooms WHERE id=?',(room_id,)).fetchone()
                state = room['state']
                result = self.worker_result(room_id, players, now) if state != 'closed' else {'state':'closed'}
                if result is None and state == 'waiting':
                    self.emit_job(room,players)
                elif result is None:
                    raise Refused(503,'worker_result_unavailable')
                elif result['state'] == 'closed':
                    db.execute("UPDATE rooms SET state='closed',until=min(until,?) WHERE id=?", (now,room_id))
                    (self.jobs / (room_id + '.json')).unlink(missing_ok=True)
                    state = 'closed'
                else:
                    state='ready'
                    invitation=result['invitations']['ABC'.index(label)]
                    db.execute("UPDATE rooms SET state='ready',until=? WHERE id=?", (invitation['end'],room_id))
                    reply['invitation']=invitation
            reply['state']=state
            if label == 'A' and state == 'waiting':
                reply['invite'] = self.share(room_id)
            return reply


class RateLimit:
    def __init__(self):
        self.lock = threading.Lock()
        self.hosts = OrderedDict()
        self.window, self.total = None, 0

    def allow(self, source):
        window = int(time.monotonic()) // 60
        with self.lock:
            if window != self.window:
                self.window, self.total = window, 0
                self.hosts.clear()
            count = self.hosts.get(source,0)
            if count >= 240 or self.total >= 2400:
                return False
            self.hosts[source] = count+1
            self.total += 1
            return True


def unique_keys(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError('duplicate_fields')
    return value


class Handler(BaseHTTPRequestHandler):
    server_version = 'GreenRoom/1'
    sys_version = ''

    def log_message(self, *unused):
        pass

    def answer(self, status, data):
        body = json_bytes(data)
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Connection','close')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            need(self.server.limit.allow(self.client_address[0]),429,'rate_limited')
            paths = {'/v1/create':'create','/v1/join':'join','/v1/status':'status'}
            need(self.path in paths,404,'unknown_operation')
            need('Transfer-Encoding' not in self.headers and len(self.headers.get_all('Content-Length',[]))==1
                 and self.headers.get_content_type()=='application/json',400,'json_required')
            raw_size=self.headers['Content-Length']
            need(re.fullmatch('[0-9]{1,4}',raw_size) and 0<int(raw_size)<=3072,413,'request_too_large')
            wire = self.rfile.read(int(raw_size))
            need(len(wire)==int(raw_size),400,'incomplete_request')
            msg=json.loads(wire, object_pairs_hook=unique_keys)
            self.answer(200,self.server.store.request(paths[self.path],msg,self.client_address[0]))
        except Refused as e:
            self.answer(e.status,{'error':e.message})
        except (ValueError,UnicodeError,RecursionError):
            self.answer(400,{'error':'invalid_json'})
        except (OSError, sqlite3.Error):
            self.answer(503,{'error':'service_unavailable'})

    def do_GET(self):
        if self.path in ('/health','/healthz') and self.server.limit.allow(self.client_address[0]):
            self.answer(200,{'service':'green-room','version':1})
        else:
            self.answer(404,{'error':'unknown_operation'})


class TLSServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True
    request_queue_size=48

    def __init__(self, bind, context, store):
        self.context, self.store = context, store
        self.capacity = threading.BoundedSemaphore(32)
        self.limit = RateLimit()
        super().__init__(bind, Handler)

    def process_request(self, request, address):
        if not self.capacity.acquire(False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.capacity.release()
            raise

    def process_request_thread(self, request, address):
        try:
            request.settimeout(7)
            with self.context.wrap_socket(request,server_side=True) as tls:
                self.finish_request(tls,address)
        except (OSError,ssl.SSLError):
            pass
        finally:
            request.close()
            self.capacity.release()


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bind',default='0.0.0.0')
    p.add_argument('--port',type=int,default=8443)
    p.add_argument('--cert',required=True)
    p.add_argument('--key',required=True)
    p.add_argument('--db',required=True)
    p.add_argument('--jobs',required=True)
    p.add_argument('--results',required=True)
    args=p.parse_args()
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(args.cert,args.key)
    store=LobbyStore(args.db,args.jobs,args.results)
    with TLSServer((args.bind,args.port),context,store) as server:
        server.serve_forever()


if __name__=='__main__':
    main()
