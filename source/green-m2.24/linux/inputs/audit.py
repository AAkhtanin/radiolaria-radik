"""Read-only volume checks. Private files contribute metadata only."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys

state=Path('/state')
root=state/'Radik Online Pizzeria/Mac_client'
data=root/'Green Station data'
dbfile=root/'Training/Personal Green/home.sqlite'
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(f):
    need(f.resolve()==f and f.is_file(),'regular_file')
    return hashlib.sha256(f.read_bytes()).hexdigest()
def load(f):
    return json.loads(f.read_bytes())
def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
pin,=sys.argv[1:]
need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.getuid()==10001,'platform')
p=Path('/inputs/pins.json')
need(sha(p)==pin and load(p)['audit.py']==sha(Path(__file__)),'origin')
rows={}
for f in [state,*sorted(state.rglob('*'))]:
    s=f.lstat()
    rows[str(f.relative_to(state))]=[s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
need(dbfile.resolve()==dbfile and not list(dbfile.parent.glob('home.sqlite-*')),'stopped_only')
db=sqlite3.connect(dbfile.as_uri()+'?mode=ro&immutable=1',uri=True)
db.execute('PRAGMA trusted_schema=OFF')
need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'sqlite_integrity')
owner=json.loads(db.execute("SELECT body FROM config WHERE name='owner'").fetchone()[0])
def records(table,key):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name=? AND type='table'",(table,)).fetchone():return []
    return [hashlib.sha256(v).hexdigest() for v, in db.execute('SELECT '+key+' FROM '+table+' ORDER BY rowid')]
ledger=load(data/'state/console_model_turns.json')
policy=load(data/'state/pilot_owner_policy.json')
genesis=load(data/'state/pilot_genesis.json')
result=dict(metadata=digest(rows),size=len(rows),state_mode=stat.S_IMODE(state.stat().st_mode),uid=state.stat().st_uid,
    owner=owner,installation=genesis['installation_id'],anchor=genesis['root_anchor'],genesis=sha(data/'state/pilot_genesis.json'),
    database=sha(dbfile),ledger=sha(data/'state/console_model_turns.json'),tasks=sha(data/'workspace/owner_documents/state/dynamic_tasks.json'),
    build=sha(root/'candidate/BUILD.json'),review=sha(root/'candidate/REVIEW.json'),index=sha(data/'state/pilot_installation_index.json'),
    attempts=len(ledger['attempts']),pending=ledger['active_attempt_id'] is not None,maximum=policy['max_cumulative_attempts'],
    admissions=records('domain_admissions','receipt'),prior=records('legacy_admissions','receipt'),
    reservations=records('domain_reservations','receipt'),offers=records('domain_offers','body'),listings=records('domain_listing','body'))
print(json.dumps(result,sort_keys=True))
