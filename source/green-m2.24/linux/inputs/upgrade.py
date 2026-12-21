"""Stopped-service code update preserving the actual installation and history."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import stat
import sys

OLD='17e954bd9b92878fbc74113df4a10952c850d40799dac7c5da861c91dc190909'
NEW='b3e90910956d918bd0b03dabef11ca8b495c6f47d9b8d41fed6da7080bb30f32'
os.umask(0o077)
root=Path('/state')
inputs=Path('/inputs')
client=root/'Radik Online Pizzeria/Mac_client'
code=client/'candidate'
incoming=client/'M224-incoming'
retired=client/'en1-retained'
data=client/'Green Station data'
history=client/'Training/Personal Green/home.sqlite'

def need(ok,name):
    if not ok:raise ValueError(name)

def sha(f):
    need(f.is_file() and f.resolve(strict=True)==f and f.stat().st_nlink==1,'bound_file')
    return hashlib.sha256(f.read_bytes()).hexdigest()

def tree(path):
    result={}
    for f in path.rglob('*'):
        need(not f.is_symlink() and (f.is_file() or f.is_dir()),'source_type')
        if f.is_file():result[str(f.relative_to(path))]=sha(f)
    return result

def checkpoint(label,**details):
    print(json.dumps(dict(stage=label,**details),sort_keys=True),flush=True)

def sync():
    fd=os.open(client,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

pin,approval,*options=sys.argv[1:]
need(options in ([],['stage-only']),'option')
need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.getuid()==10001,'platform')
need(sha(inputs/'pins.json')==pin and tree(inputs)==dict(json.loads((inputs/'pins.json').read_bytes()),**{'pins.json':pin})
     and sha(inputs/'candidate/BUILD.json')==NEW and approval=='APPROVE BUILD '+NEW,'operator_choice')
need(root.stat().st_uid==os.getuid() and stat.S_IMODE(root.stat().st_mode)==0o700 and
     all(path.resolve()==path for path in (client,code,incoming,retired,data,history)),'private_state')
lock=os.open(root/'rc2.lock',os.O_NOFOLLOW|os.O_RDWR)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
need(history.is_file() and not any(history.parent.glob('home.sqlite-*')),'unclean_history')
# A qualifying baseline has a local admission history but has never served
# an external directory. Foreign listings and open obligations stay blocked.
preimage=sha(history)
db=sqlite3.connect(history.as_uri()+'?mode=ro&immutable=1',uri=True)
db.execute('PRAGMA trusted_schema=OFF')
need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'sqlite_integrity')
need(not db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view')").fetchone(),'unsupported_schema')
for table in ('domain_listing','domain_offers','domain_reservations','domain_claims','jobs','carts','listed'):
    need(not db.execute('SELECT 1 FROM '+table).fetchone(),'history_requires_separate_review')
owner=json.loads(db.execute("SELECT body FROM config WHERE name='owner'").fetchone()[0])
archived=bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_admissions'").fetchone())
old_table='legacy_admissions' if archived else 'domain_admissions'
admissions=db.execute('SELECT id,receipt FROM '+old_table+' ORDER BY id').fetchall()
previews={k:(raw,src,exam) for k,raw,src,exam in db.execute('SELECT * FROM domain_preview')}
if archived:need(not db.execute('SELECT 1 FROM domain_admissions').fetchone(),'update_already_used')
db.close()
source=retired if retired.exists() else code
need(sha(source/'BUILD.json')==OLD,'unsupported_original')
original=json.loads((source/'BUILD.json').read_bytes())
need(tree(source)==dict(original['pins'],**{'BUILD.json':OLD,'REVIEW.json':sha(source/'REVIEW.json')}),'original_source')
genesis=json.loads((data/'state/pilot_genesis.json').read_bytes())
need(genesis['initial_build_id']==OLD,'original_genesis')
for k,body in admissions:
    raw,src,exam=previews[k]
    rec=json.loads(body)
    result=rec['root_review']['result']
    need(rec['id']==k and rec['owner']==owner and rec['installation']==genesis['installation_id'] and
         rec['build']==OLD and rec['exam_sha256']==hashlib.sha256(exam).hexdigest() and
         rec['implementation']==json.loads(exam)['implementation'] and json.loads(exam)['passed'] and
         result['decision']=='ACCEPT' and result['permission_created'] is False and
         result['target_root_id']=='root:green:installation:'+rec['installation'],'historical_scope')
checkpoint('read_only',owner=owner,database=preimage,installation=genesis['installation_id'],archive=archived)
# Keep a complete old code directory on this same volume. No data copy.
if not retired.exists():
    if not incoming.exists():
        shutil.copytree(inputs/'candidate',incoming)
    need(tree(incoming)==tree(inputs/'candidate'),'incomplete_staging')
    code.rename(retired)
    sync()
if not code.exists():
    need(tree(incoming)==tree(inputs/'candidate'),'incomplete_staging')
    incoming.rename(code)
    sync()
need(tree(code)==tree(inputs/'candidate') and not incoming.exists(),'unexpected_code')
checkpoint('code_staged',previous=OLD,current=NEW)
runtime=runpy.run_path(str(inputs/'guest.py'))
runtime['verify_runtime']()
entry=runpy.run_path(str(code/'config/pilot_cli.py'))
build=entry['admit_sources']()
runtime['verify_wheels'](entry,build,root)
from config import menu_cli, pilot_genesis as g, pilot_layout, pilot_installation as installation
menu_cli.install_native(build)
from app import home_domain_package as pkg
from app.home_domains import Domains
state=installation.current(data,pilot_layout._basis(data)[1])
need(state['build']['build_id'] in (OLD,NEW) and len(state['index']['decisions'])<=1,'prior_selection')
need(state['builds'][OLD]['review_ref']['sha256']==sha(retired/'REVIEW.json'),'archived_source')
for k,(raw,src,exam) in previews.items():
    need(Domains.key(raw,src)==k and (not exam or pkg.inspect(raw,src)==json.loads(exam)['implementation']),
         'prior_item_incompatible')
if state['build']['build_id']==OLD:
    state=installation.approve_change(data,build,approval=approval)
need(state['build']['build_id']==NEW and len(state['index']['decisions'])==1,'current_build')
checkpoint('active_build',decision=state['last_decision_ref'],build=NEW)
if options:
    checkpoint('PAUSED_BEFORE_SQLITE',database=sha(history))
    raise SystemExit(0)
need(sha(history)==preimage,'prior_history_changed')
if not archived:
    with sqlite3.connect(history) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        db.execute('ALTER TABLE domain_admissions RENAME TO legacy_admissions')
        db.execute('CREATE TABLE domain_admissions(id TEXT PRIMARY KEY, receipt BLOB NOT NULL)')
        db.execute('CREATE TABLE legacy_previews AS SELECT * FROM domain_preview')
        db.execute('UPDATE domain_preview SET exam=NULL')
        need(db.execute('SELECT id,receipt FROM legacy_admissions ORDER BY id').fetchall()==admissions,
             'history_changed')
checkpoint('complete',database=sha(history),admissions=[hashlib.sha256(raw).hexdigest() for _,raw in admissions],
           previous=OLD,current=NEW,installation=genesis['installation_id'])
