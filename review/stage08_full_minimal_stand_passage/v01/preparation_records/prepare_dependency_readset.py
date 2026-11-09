"""Pin read-only dependency verification inputs without importing application code."""
import hashlib
import json
from pathlib import Path
import re
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage/v01'
start=time.monotonic_ns();rows={};aliases=[];dirs=set()

def add(path,expected=None):
    path=Path(path);actual=path.resolve(strict=True)
    assert actual.is_file() and not actual.is_symlink()
    raw=actual.read_bytes();pin=hashlib.sha256(raw).hexdigest()
    assert expected is None or pin==expected
    reference=dict(path=str(actual),sha256=pin,size_bytes=len(raw))
    rows[str(actual)]=reference
    for parent in actual.parents:dirs.add(str(parent))
    if path!=actual:aliases.append(dict(path=str(path),target_ref=reference))
    return reference

bootstrap=json.loads((ROOT/'review/direct_plan_passage/bootstrap_identity.json').read_bytes())
add(bootstrap['base_executable'],bootstrap['base_executable_sha256'])
add(bootstrap['ensurepip_wheel'],bootstrap['ensurepip_wheel_sha256'])
add(ROOT/'.venv-plan/bin/python',bootstrap['base_executable_sha256'])
add(ROOT/'.venv-plan/pyvenv.cfg')
normalize=lambda name:re.sub(r'[-_.]+','-',name).lower()
locked={}
for name in ('config/requirements-plan-base.txt','config/requirements-plan-auth.txt'):
    add(ROOT/name)
    for line in (ROOT/name).read_text().splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        match=re.fullmatch(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9_.]+) --hash=sha256:([0-9a-f]{64})',line)
        assert match
        locked[normalize(match[1])]=(match[2],match[3])
assert len(locked)==11
inventory=json.loads((ROOT/'review/dependencies/inventory.json').read_bytes())
for row in inventory:
    if normalize(row['name']) in locked:
        assert (row['version'],row['sha256'])==locked[normalize(row['name'])]
        add(ROOT/'review/dependencies/wheels'/row['filename'],row['sha256'])
metadata=json.loads((ROOT/'review/direct_plan_passage/auth_dependency_metadata.json').read_bytes())
add(ROOT/'review/dependencies/direct_plan/wheels'/metadata['wheel']['filename'],metadata['wheel']['sha256'])
site=ROOT/'.venv-plan/lib/python3.14/site-packages'
cache_files=[]
for path in site.rglob('*'):
    assert not path.is_symlink()
    if path.is_dir():dirs.add(str(path))
    elif path.is_file():
        if '__pycache__' in path.parts:cache_files.append(str(path))
        else:add(path)
value=dict(schema='radik.stage08.read_only_dependency_verification_inputs.v01',files=list(rows.values()),
    read_aliases=aliases,directory_paths=sorted(dirs),preexisting_cache_files=cache_files,
    application_imports=0,native_calls=0,AUTH_calls=0,installed_bytes_not_modified=True,
    elapsed_ns=time.monotonic_ns()-start)
path=BASE/'dependency_readset_01.json'
with path.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(dict(files=len(rows),aliases=aliases,preexisting_cache_files=len(cache_files),
    elapsed_ns=value['elapsed_ns'],path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())))
