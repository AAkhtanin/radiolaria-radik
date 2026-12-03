"""Root-side provisioning for a single force-command field room on the enrolled VPS."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import sqlite3
import subprocess
import sys
import time

BASE=Path('/var/lib/radik-field-rooms')
SELF_KEYS=Path('/var/lib/radik-selfserve/player-keys')
SELF_GROUP='radik-selfserve-players'
def check(ok, msg):
    if not ok:raise ValueError(msg)

def main(data):
    os.umask(0o022)
    name=data['name']
    check(re.fullmatch(r'radik21-[0-9a-f]{16}',name),'room_name')
    account='rfr'+name[8:]
    home=BASE/name
    check(home.resolve()==home,'room_location')
    if not BASE.exists():BASE.mkdir(mode=0o755)
    check(BASE.stat().st_uid==0 and BASE.stat().st_mode&0o022==0,'room_parent_permissions')
    operation=data['action']
    if operation=='init':
        home.mkdir(mode=0o755)
        public_room = data.get('selfserve') is True
        if public_room:
            check(re.fullmatch(r'[0-9a-f]{32}',data['job']), 'invalid_selfserve_job')
            (home/'.selfserve-job').write_text(data['job'])
        groups = ['--groups', SELF_GROUP] if public_room else []
        subprocess.run(['/usr/sbin/useradd','--system','--user-group','--no-create-home','--home-dir',str(home),'--shell','/bin/sh',*groups,account],check=True)
        user=pwd.getpwnam(account)
        store=home/'state';store.mkdir(mode=0o700)
        cfg=data['config'];cfg['state']=str(store)
        check(cfg['join']<cfg['end'] and len(cfg['players'])==3,'admission_scope')
        cfgfile=home/'config.json';cfgfile.write_text(json.dumps(cfg));os.chown(cfgfile,0,user.pw_gid);cfgfile.chmod(0o640)
        code=data['service'].encode()
        check(hashlib.sha256(code).hexdigest()==data['service_sha256'],'service_source')
        (home/'room_service.py').write_bytes(code)
        if public_room:
            check(SELF_KEYS.is_dir() and not SELF_KEYS.is_symlink() and SELF_KEYS.stat().st_uid==0 and SELF_KEYS.stat().st_mode&0o022==0,'dedicated_auth_directory')
            auth=SELF_KEYS/account
        else:
            ssh=home/'.ssh';ssh.mkdir(mode=0o755)
            auth=ssh/'authorized_keys'
        lines=[]
        for person in ('A','B','C'):
            player=cfg['players'][person]
            key=player['key'];ip=ipaddress.IPv4Address(player['ip'])
            check(re.fullmatch('ssh-ed25519 [A-Za-z0-9+/]{68}',key) and ip.is_global,'public_enrollment')
            expiry=time.strftime('%Y%m%d%H%M%SZ',time.gmtime(cfg['end']))
            lines.append(f'from="{ip}/32",restrict,expiry-time="{expiry}",command="/usr/bin/python3 -I -B {home}/room_service.py {person}" '+key)
        auth.write_text('\n'.join(lines)+'\n');os.chown(auth,0,user.pw_gid);auth.chmod(0o640)
        sys.path.insert(0,str(home))
        import room_service
        database=store/'room.sqlite'
        with sqlite3.connect(database) as db:room_service.initialize(db)
        os.chown(database,user.pw_uid,user.pw_gid);database.chmod(0o600)
        os.chown(store,user.pw_uid,user.pw_gid)
        return {'created':True}
    user=pwd.getpwnam(account)
    check(user.pw_dir==str(home) and home.stat().st_uid==0 and (home/'config.json').stat().st_uid==0,'owned_room')
    store=home/'state'
    auth=SELF_KEYS/account if (SELF_KEYS/account).is_file() else home/'.ssh/authorized_keys'
    with sqlite3.connect(store/'room.sqlite') as db:
        if operation=='status':
            return {'claims':list(db.execute('select person,role,inner_key from claims')),
                    'peers':{n:json.loads(b) for n,b in db.execute("select name,body from docs where name in ('customer','bank','merchant','kitchen')")},
                    'membership':next((json.loads(x) for x, in db.execute("select body from docs where name='membership'")),None),
                    'closed':bool(db.execute('select 1 from closure').fetchone())}
        if operation=='revoke':
            person=data['person'];check(person in ('A','B','C'),'player_label')
            db.execute('INSERT OR IGNORE INTO revoked VALUES(?)',(person,))
            db.execute('insert or ignore into closure values(?)',('Player '+person+' revoked. Open a new round.',))
            auth.write_text('')
            return {'revoked':person}
        if operation=='close':
            db.execute('insert or ignore into closure values(?)',('Room closed by the operator.',))
            auth.write_text('')
            return {'closed':True}
        if operation in ('directory.ready','relay.ready'):
            (store/operation).touch()
            return {'ready':True}
        raise ValueError('invalid_operator_operation')

if __name__=='__main__':print(json.dumps(main(json.load(sys.stdin))))
