"""Exact read-only registry inputs used by the unchanged historical profile gate."""
import ast
import hashlib
import json
from pathlib import Path
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage/v01'
CANDIDATE=ROOT/'review/stage08_full_minimal_stand_passage/candidate_checkout'
started=time.monotonic_ns()
constants={}
def literal(node):
    if isinstance(node,ast.Constant):return node.value
    if isinstance(node,ast.Name):return constants[node.id]
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):return literal(node.left)+literal(node.right)
    if isinstance(node,ast.Dict):return {literal(k):literal(v) for k,v in zip(node.keys,node.values)}
    raise ValueError('not_a_literal')
for node in ast.parse((CANDIDATE/'config/application_profile_gate.py').read_bytes()).body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
        try:constants[node.targets[0].id]=literal(node.value)
        except (ValueError,KeyError,TypeError):pass
files={};origins=[];directories=set()
def read(reference,origin):
    path=ROOT/reference['path']
    assert not path.is_symlink() and path.resolve(strict=True)==path and path.is_relative_to(ROOT)
    assert not set(path.parts)&{'private','.git','.codex','.aws','local_operator_private','Arena','arena'}
    raw=path.read_bytes();pin=hashlib.sha256(raw).hexdigest()
    assert pin==reference.get('sha256',pin),str(path)
    assert len(raw)==reference.get('size_bytes',len(raw)) and len(raw)<=67108864
    files[str(path)]=dict(path=str(path),sha256=pin,size_bytes=len(raw))
    assert len(files)<=4096 and sum(r['size_bytes'] for r in files.values())<=268435456
    origins.append(dict(path=str(path),origin=origin,declared_hash_checked='sha256' in reference))
    for p in path.parents:
        directories.add(str(p))
        if p==ROOT:break
    return raw
profiles=dict(constants['HISTORICAL_MANIFESTS']);profiles[constants['MANIFEST']]=None
for name,pin in profiles.items():
    reference=dict(path=name)
    if pin:reference['sha256']=pin
    manifest=json.loads(read(reference,'REGISTERED_PROFILE_LITERAL'))
    docs={key:json.loads(read(manifest[key],name+'#/'+key)) for key in
          ('source_review_ref','auth_source_review_ref','source_admission_ref','historical_source_inventory_ref')}
    for logical,ref in docs['historical_source_inventory_ref']['files'].items():
        read(ref,manifest['historical_source_inventory_ref']['path']+'#/files/'+logical)
    if name==constants['MANIFEST']:
        ref=docs['source_review_ref']['preserving_upgrade_ref']
        upgrade=json.loads(read(ref,name+'#/source_review_ref/preserving_upgrade_ref'))
        read(upgrade['predecessor_manifest_ref'],ref['path']+'#/predecessor_manifest_ref')
        for label,row in upgrade['predecessor_state'].items():
            read(row['snapshot_ref'],ref['path']+'#/predecessor_state/'+label+'/snapshot_ref')
value=dict(schema='radik.stage08.historical_profile_readset.v01',files=list(files.values()),
    directory_paths=sorted(directories),origins=origins,registered_profile_count=len(profiles),
    application_imports=0,native_calls=0,AUTH_calls=0,historical_bytes_changed=False,
    measured_ns=time.monotonic_ns()-started)
out=BASE/'profile_readset_01.json'
with out.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(dict(path=str(out),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
    files=len(files),measured_ns=value['measured_ns'])))
