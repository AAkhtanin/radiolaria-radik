"""Read-only public reference closure for unchanged historical validators.

References are data, never executable instructions. The scope excludes private
and operator state, credentials, caches, process temporary files and Git data.
The real validators still decide whether any historical reference is applicable.
"""
import ast
import hashlib
import json
from pathlib import Path
import time
ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage/v01'
CBASE=ROOT/'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01'
started=time.monotonic_ns();grant=json.loads((CBASE/'source_route_grant_02.json').read_bytes())
blocked={'private','local_operator','local_operator_private','.git','.codex','.aws','Arena','arena',
    'credentials.json','tokens.json','__pycache__','process-tmp','codex-home'}
files={};seen=set();queue=[];directories=set();total=0;current_depth=-1
prefixes=('state/','review/','config/','app/','workspace/owner_documents/')
def enqueue(text):
    if type(text) is not str or '\x00' in text or len(text)>2048:return
    if not text.startswith(prefixes+(str(ROOT)+'/',)):return
    p=Path(text)
    if p.is_absolute():
        if not p.is_relative_to(ROOT):return
        relative=p.relative_to(ROOT).as_posix()
    else:relative=text;p=ROOT/text
    if not relative.startswith(prefixes) or any(x in blocked or x.startswith('.env') for x in p.parts):return
    if '..' in p.parts or p.is_symlink() or not p.is_file() or p.resolve(strict=True)!=p:return
    if p==BASE/'engineering_budget.json':return
    if str(p) not in seen:seen.add(str(p));queue.append((p,current_depth+1))
def walk(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if key not in ('files','pins','code_pins','native_files','source_files','source_refs','evidence_refs','full_witness_pins','before_install_pins','install_files'):
                if key=='path' or key.endswith('_path'):enqueue(item)
                if isinstance(item,(dict,list)):walk(item)
    elif isinstance(value,list):
        for item in value:walk(item)

for ref in grant['read_refs']:
    if str(ref['path']).startswith(str(ROOT/'state')+'/') or str(ref['path']).startswith('state/'):
        enqueue(ref['path'])
for module in ('app/task_budget.py','app/normal_session.py','app/source_admission.py',
        'app/console_continuation.py','app/normal_profile.py','review/transport/direct_plan_gate.py',
        'config/application_profile_gate.py'):
    tree=ast.parse((ROOT/module).read_bytes());constants={}
    def value(node):
        if isinstance(node,ast.Constant):return node.value
        if isinstance(node,ast.Name):return constants.get(node.id)
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):
            a,b=value(node.left),value(node.right)
            if isinstance(a,str) and isinstance(b,str):return a+b
    for node in tree.body:
        if isinstance(node,ast.Assign):
            result=value(node.value)
            if isinstance(result,str):
                enqueue(result)
                for target in node.targets:
                    if isinstance(target,ast.Name):constants[target.id]=result
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant):enqueue(node.value)
        elif isinstance(node,ast.BinOp):enqueue(value(node))
while queue:
    assert len(seen)<=4096
    path,current_depth=queue.pop(0);size=path.stat().st_size
    assert size<=64*1024*1024
    raw=path.read_bytes();total+=len(raw);assert total<=256*1024*1024
    files[str(path)]=dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))
    for parent in path.parents:
        directories.add(str(parent))
        if parent==ROOT:break
    follow = (path.is_relative_to(ROOT/'state') or any(token in path.name for token in ('transition','proposal','receipt','admission','approval','continuation','ledger','turns'))) and not any(token in path.name for token in ('inventory','manifest','source_review'))
    if follow and current_depth<2 and path.suffix=='.json':walk(json.loads(raw))
    elif follow and current_depth<2 and path.suffix=='.jsonl':
        for line in raw.splitlines():
            if line.strip():walk(json.loads(line))
value=dict(schema='radik.stage08.public_historical_readset.v01',files=list(files.values()),
    directory_paths=sorted(directories),scope_prefixes=list(prefixes),private_paths_read=0,
    application_imports=0,native_calls=0,AUTH_calls=0,reference_semantics_still_validated_by_application=True,
    maximum_reference_depth=2,bytes_read=total,measured_ns=time.monotonic_ns()-started)
path=BASE/'historical_readset_01.json'
with path.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),files=len(files),
    maximum_reference_depth=2,bytes_read=total,measured_ns=value['measured_ns'])))
