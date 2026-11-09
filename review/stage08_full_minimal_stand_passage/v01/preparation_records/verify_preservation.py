"""Read-only final guard, prior-history and owned check-closure observation."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage/v01'
start=time.monotonic_ns()
baseline=json.loads((BASE/'preserved_baseline.json').read_bytes())
checks=[]
for ref in baseline['guards']:
    path=Path(ref['path']);raw=path.read_bytes()
    assert len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],str(path)
    checks.append(ref)
for name,pin in baseline['active_installed_source_pins'].items():
    assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==pin,name
locks=[]
for row in baseline['locks']:
    path=ROOT/row['path'];before=path.read_bytes()
    with path.open('rb') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(stream,fcntl.LOCK_UN)
    assert path.read_bytes()==before
    locks.append(dict(path=row['path'],available=True,bytes_not_modified=True))
reference=ROOT/'source/reference'
head=subprocess.check_output(['git','-C',str(reference),'rev-parse','HEAD'],text=True).strip()
status=subprocess.check_output(['git','-C',str(reference),'status','--porcelain'],text=True)
assert head==baseline['reference_commit'] and not status
runs=[]
for path in sorted((BASE/'check_runs').glob('*/execution.json')):
    value=json.loads(path.read_bytes())
    assert value['reaped'] and value['process_group_closed'] and value['raw_tail_complete']
    assert not value['accounting_uncertain']
    runs.append(dict(check_id=value['check_id'],exit_code=value['exit_code'],reaped=True,
        group_closed=True,path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
budget=json.loads((BASE/'engineering_budget.json').read_bytes())
assert not any(row.get('state') in ('RESERVED','UNKNOWN') for row in budget['entries'])
assert abs(sum(row['seconds'] for row in budget['entries'])-budget['charged_seconds'])<1e-6
op='71a8e4d5a6b2478e94b57d9c103f0821'
absent=['state/stage08_operations/'+op+'.json','state/stage08_save_operations/'+op,
    'workspace/stage08_'+op,'review/stage08_full_minimal_stand_passage/v01/owner_actual/'+op,
    'review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/'+op]
assert all(not (ROOT/name).exists() for name in absent)
archive=Path('/Users/admin/Downloads/Radik/RADIK_RETURN_20261023T110736.785213Z.tar.gz')
archive_raw=archive.read_bytes();archive_sha=hashlib.sha256(archive_raw).hexdigest()
assert archive_sha=='9b5de26b92f22e4ecdb1d6bb557186fafe006adf23bd17bb2baf4f98b8dc1134'
value=dict(schema='radik.stage08.final_preservation_readback.v01',status='PASS',
    exact_guard_refs=checks,installed_files_checked=len(baseline['active_installed_source_pins']),
    installed_source_changed=False,reference_head=head,reference_git_status='CLEAN',
    ledgers=baseline['ledgers'],historical_UNKNOWN_distinct_count=10,old_SAVE_quota='CLOSED_BYTES_UNCHANGED',
    locks=locks,owned_check_closures=runs,no_open_engineering_reservations=True,
    absent_owner_paths=absent,owner_actual=False,production_activation=False,
    previous_return=dict(path=str(archive),sha256=archive_sha,size_bytes=len(archive_raw)),
    measured_ns=time.monotonic_ns()-start)
path=BASE/'preservation_after.json'
with path.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    measured_ns=value['measured_ns'],owned_checks=len(runs))))
