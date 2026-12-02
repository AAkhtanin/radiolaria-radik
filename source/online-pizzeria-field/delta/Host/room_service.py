"""Forced command for authenticated participants of one private exhibition round."""
import json
import os
from pathlib import Path
import re
import select
import socket
import sqlite3
import sys
import time

ROLES = ('pizzeria', 'bank', 'customer')
PUBLISHERS = {'merchant':'pizzeria','kitchen':'pizzeria','membership':'pizzeria','agreement':'pizzeria',
              'bank':'bank','activation':'bank','wallet':'bank','settlement':'bank','customer':'customer'}
IMMUTABLE = {'merchant','kitchen','membership','bank','wallet','customer'}
LIMIT = 131072

def need(ok, label):
    if not ok:
        raise ValueError(label)

def encode(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()

def initialize(db):
    db.executescript("""
    CREATE TABLE claims(person TEXT PRIMARY KEY, role TEXT UNIQUE, inner_key TEXT UNIQUE);
    CREATE TABLE docs(name TEXT PRIMARY KEY, body BLOB NOT NULL);
    CREATE TABLE visits(person TEXT PRIMARY KEY, seen INTEGER NOT NULL);
    CREATE TABLE closure(reason TEXT PRIMARY KEY);
    CREATE TABLE revoked(person TEXT PRIMARY KEY);
    """)

def state(db, conf, person, now):
    claims=dict(db.execute('SELECT person,role FROM claims'))
    seen=dict(db.execute('SELECT person,seen FROM visits'))
    role=claims.get(person)
    docs={name:json.loads(body) for name,body in db.execute('SELECT name,body FROM docs')
          if role and (name!='wallet' or role=='customer') and (name!='settlement' or role=='pizzeria')}
    closed=db.execute('SELECT reason FROM closure LIMIT 1').fetchone()
    return dict(world=conf['world'],seat=role,seats={r:{'player':p,'last_seen':seen.get(p)} for p,r in claims.items()},
                server_time=now,ends_at=conf['end'],join_until=conf['join'],closed=closed[0] if closed else None,
                docs={} if closed else docs,network=public_network(conf),directory=conf['directory'])

def public_network(conf):
    return dict(relay_key=conf['relay_key'],ready=(Path(conf['state'])/'relay.ready').is_file(),
                enrolled=(Path(conf['state'])/'directory.ready').is_file())

def request(db,conf,person,msg,now):
    need(person in conf['players'] and isinstance(msg,dict) and msg.get('world')==conf['world'],'different_round')
    cmd=msg.get('action')
    with db:
        db.execute('BEGIN IMMEDIATE')
        need(now<conf['end'],'round_expired')
        need(not db.execute('SELECT 1 FROM revoked WHERE person=?',(person,)).fetchone(),'player_revoked')
        db.execute('INSERT OR REPLACE INTO visits VALUES(?,?)',(person,now))
        closed=db.execute('SELECT reason FROM closure LIMIT 1').fetchone()
        role=db.execute('SELECT role FROM claims WHERE person=?',(person,)).fetchone()
        if cmd=='status':
            need(set(msg)=={'world','action'},'room_status_fields')
        elif cmd=='leave':
            need(role and set(msg)=={'world','action'},'leave_requires_seat')
            if not closed:
                db.execute('INSERT INTO closure VALUES(?)',('Player '+person+' left. Start a fresh round.',))
            # A second admitted owner sees the first closure under the same transaction.
        else:
            need(not closed and now<conf['end'],'round_closed')
            if cmd=='claim':
                need(set(msg)=={'world','action','role','key'} and msg['role'] in ROLES,'room_role')
                need(now<conf['join'],'join_offer_expired')
                key=msg['key']
                need(type(key) is str and re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}',key),'player_transport_key')
                prior=db.execute('SELECT person,role,inner_key FROM claims WHERE person=? OR role=? OR inner_key=?',
                                 (person,msg['role'],key)).fetchall()
                if prior:need(prior==[(person,msg['role'],key)],'seat_already_taken')
                else:db.execute('INSERT INTO claims VALUES(?,?,?)',(person,msg['role'],key))
            elif cmd=='publish':
                name=msg.get('name')
                need(role and PUBLISHERS.get(name)==role[0] and set(msg)=={'world','action','name','value'},'wrong_seat_for_document')
                val=msg['value']
                need(isinstance(val,dict) and len(encode(val))<=LIMIT,'public_document_size')
                if name in ('customer','bank','kitchen','merchant'):
                    peer=val.get('merchant') if name=='merchant' else val
                    need(isinstance(peer,dict) and peer.get('role')==('pizzeria' if name=='merchant' else name)
                         and peer.get('run_id')==conf['world'],'public_identity_wrong_world')
                    if name=='merchant':need(val.get('directory')==conf['directory'],'public_directory_binding')
                previous=db.execute('SELECT body FROM docs WHERE name=?',(name,)).fetchone()
                body=encode(val)
                need(not previous or name not in IMMUTABLE or previous[0]==body,'bound_document_changed')
                db.execute('INSERT OR REPLACE INTO docs VALUES(?,?)',(name,body))
            else:raise ValueError('unknown_room_action')
        return state(db,conf,person,now)

def stream(db,conf,person):
    role=db.execute('SELECT role FROM claims WHERE person=?',(person,)).fetchone()
    need(role and (Path(conf['state'])/'relay.ready').is_file(),'seat_transport_unavailable')
    port=conf['guest_port'] if role[0]=='customer' else conf['host_port']
    def allowed():
        return time.time()<conf['end'] and not db.execute('SELECT 1 FROM closure LIMIT 1').fetchone() and not db.execute('SELECT 1 FROM revoked WHERE person=?',(person,)).fetchone()
    need(allowed(),'round_closed')
    with socket.create_connection(('127.0.0.1',port)) as client:
        while allowed():
            ready,_,_=select.select([0,client],[],[],1)
            if 0 in ready:
                data=os.read(0,65536)
                if not data:break
                client.sendall(data)
            if client in ready:
                data=client.recv(65536)
                if not data:break
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()

def main():
    conf=json.loads((Path(__file__).resolve().parent/'config.json').read_bytes())
    person=sys.argv[1]
    need(person in conf['players'],'unknown_participant')
    db=sqlite3.connect(Path(conf['state'])/'room.sqlite')
    original=os.environ.get('SSH_ORIGINAL_COMMAND','')
    if original=='relay':stream(db,conf,person);return
    need(original=='room','field_command_refused')
    while True:
        line=sys.stdin.buffer.readline(LIMIT+2048)
        if not line:break
        need(line.endswith(b'\n') and len(line)<LIMIT+2048,'request_limit')
        try:result={'ok':True,'state':request(db,conf,person,json.loads(line),int(time.time()))}
        except (ValueError,KeyError,TypeError,sqlite3.Error) as exc:
            reason=str(exc)
            result={'ok':False,'error':reason if re.fullmatch('[a-z_]{2,70}',reason) else 'invalid_room_request'}
        sys.stdout.buffer.write(encode(result)+b'\n');sys.stdout.buffer.flush()

if __name__=='__main__':main()
