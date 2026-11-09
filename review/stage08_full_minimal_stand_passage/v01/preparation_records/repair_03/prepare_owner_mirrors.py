"""Prepare explicit isolated metadata projections; never execute candidate code."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
PASSAGE='review/stage08_full_minimal_stand_passage'
BASE=ROOT/PASSAGE/'candidate_checkout/review/stage08_full_minimal_stand_passage/v01'
OUTPUT=ROOT/PASSAGE/'v01/repair_03/mirror_inputs_05'

def require(value,code):
    if not value: raise ValueError(code)
def encode(value):
    return json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False).encode()+b'\n'
def digest(value):
    return hashlib.sha256(value).hexdigest()
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def reference(path):
    data=path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)),sha256=digest(data),size_bytes=len(data))
def locate(value):
    p=Path(value);p=p if p.is_absolute() else ROOT/p
    require(p.is_relative_to(ROOT) and p.resolve(strict=True)==p and not p.is_symlink(),'mirror_owned_input')
    return p
def exact(ref):
    p=locate(ref['path']);raw=p.read_bytes()
    require(len(raw)==ref['size_bytes'] and digest(raw)==ref['sha256'],'mirror_input_changed')
    return p,raw
def main():
    start=time.monotonic_ns();parser=argparse.ArgumentParser();parser.add_argument('--admission-sha256',required=True);args=parser.parse_args()
    admission_path=BASE/'owner_admission_successor_03.json';araw=admission_path.read_bytes();require(digest(araw)==args.admission_sha256,'mirror_exact_final_admission');admission=json.loads(araw)
    require(not OUTPUT.exists(),'mirror_outputs_once');OUTPUT.mkdir()
    profile_path,praw=exact(admission['profile_ref']);profile=json.loads(praw)
    inv_path,iraw=exact(profile['source_inventory_ref']);inventory=json.loads(iraw)
    source_path,sraw=exact(profile['source_review_ref']);source=json.loads(sraw)
    source_admission_path,saraw=exact(profile['source_admission_ref']);source_admission=json.loads(saraw)
    return_path,rraw=exact(admission['return_review_ref']);return_review=json.loads(rraw)
    command_path,craw=exact(admission['command_review_ref']);command_review=json.loads(craw)
    files={}
    def add(path,ref=None):
        path=locate(str(path));rr=reference(path)
        if ref is not None:require(rr['sha256']==ref['sha256'] and rr['size_bytes']==ref['size_bytes'],'mirror_ref_mismatch')
        files[str(path.relative_to(ROOT))]=dict(source_ref=rr,destination_rel=str(path.relative_to(ROOT)),kind='EXACT_CODE_OR_RESOURCE')
    for name,h in profile['pins'].items():
        p=ROOT/name;require(digest(p.read_bytes())==h,'mirror_code_pin');add(p)
    for row in inventory['files']:
        p=Path(row['path']);p=p if p.is_absolute() else ROOT/p
        if p.is_relative_to(ROOT):add(p,row)
        else:require(p.is_relative_to(Path('/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14')) and digest(p.read_bytes())==row['sha256'],'mirror_platform_input')
    hist_path,hraw=exact(profile['historical_source_inventory_ref']);add(hist_path)
    for rr in json.loads(hraw)['files'].values():
        # The preserved historical inventory retains its original path/hash, sized, and read-only-mode contracts.
        require(set(rr) in ({'path','sha256'}, {'path','sha256','size_bytes'}, {'mode','path','sha256','size_bytes'}), 'mirror_historical_ref_shape')
        p=locate(rr['path']);data=p.read_bytes()
        require('mode' not in rr or type(rr['mode']) is int and rr['mode']==292 and p.stat().st_mode & 0o777 == rr['mode'], 'mirror_historical_mode')
        require(digest(data)==rr['sha256'] and ('size_bytes' not in rr or len(data)==rr['size_bytes']), 'mirror_historical_bytes')
        add(p)
    refs=[profile[k] for k in ('source_review_ref','auth_source_review_ref','source_admission_ref','source_inventory_ref','worker_manifest_ref','historical_source_inventory_ref')]
    refs += [admission[k] for k in ('profile_ref','save_scope_ref','command_review_ref','return_review_ref','baseline_console_ledger_ref','worker_manifest_ref','predecessor_receipt_ref','predecessor_reservation_ref')]
    refs+=admission['preserved_guard_refs']+return_review['metadata_refs']+[return_review['publisher_ref']]
    for rr in refs:p,_=exact(rr);add(p,rr)
    for name in ('state/console_model_turns.json','review/direct_plan_passage/owner_start.lock'):add(ROOT/name)
    add(admission_path)
    results=[]
    for case in ('POSITIVE','MISSING_ID','WRONG_ID'):
        destination=f'{PASSAGE}/isolated/OWNER_PREPARE_03/{case}/owned_simulated_project';mirror=ROOT/destination;projected={};case_files=copy.deepcopy(files);folder=OUTPUT/case;folder.mkdir()
        def rewrite(value):
            if isinstance(value,list):return [rewrite(v) for v in value]
            if isinstance(value,dict):
                if set(value)=={'path','sha256','size_bytes'} and value['path'] in projected:return projected[value['path']]
                return {k:rewrite(v) for k,v in value.items()}
            return value
        def output(original,value):
            value=copy.deepcopy(value);value['fixture_projection']=dict(classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY',case=case,production_owner_execution=False)
            rel=str(original.relative_to(ROOT));target=folder/(str(len(projected)+1)+'_'+original.name);target.write_bytes(encode(value));rr=reference(target);projected[rel]=dict(rr,path=rel);case_files[rel]=dict(source_ref=rr,destination_rel=rel,kind='PROJECTED_METADATA');return projected[rel]
        inv=copy.deepcopy(inventory)
        for row in inv['files']:
            pp=Path(row['path'])
            if pp.is_absolute() and pp.is_relative_to(ROOT):row['path']=str(mirror/pp.relative_to(ROOT))
        inv['directory_paths']=[str(mirror/Path(v).relative_to(ROOT)) if Path(v).is_relative_to(ROOT) else v for v in inv.get('directory_paths',[])]
        output(inv_path,inv);output(source_path,rewrite(source));output(source_admission_path,rewrite(source_admission))
        pm=rewrite(profile);pm['state_root']=str(mirror);output(profile_path,pm)
        output(return_path,rewrite(return_review))
        aa=rewrite(admission);cc=rewrite(command_review)
        if case=='MISSING_ID':cc['operation_id']=cc.pop('owner_operation_id')
        elif case=='WRONG_ID':cc['owner_operation_id']='00000000-0000-4000-8000-000000000001'
        # The admission annotation participates in the real binding, not a test predicate.
        aa['fixture_projection']=dict(classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY',case=case,production_owner_execution=False)
        cc['owner_admission_binding_sha256']=digest(canonical({k:v for k,v in aa.items() if k!='command_review_ref'}))
        output(command_path,cc);aa['command_review_ref']=projected[str(command_path.relative_to(ROOT))];owner_ref=output(admission_path,aa)
        value=dict(schema='radik.stage08.owner_prepare_mirror.v01',classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY',case=case,destination_root=destination,files=list(case_files.values()),admission_ref=owner_ref,launch_relative=PASSAGE+'/candidate_checkout/config/launch.py',terminal_relative=PASSAGE+'/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/owner_terminal.py',production_admission_ref=reference(admission_path),source_pins=profile['pins'],authority_issued=False)
        path=folder/'mirror_manifest.json';path.write_bytes(encode(value));results.append(dict(id=case,mirror_manifest_ref=reference(path),expected_parent_reason=None if case=='POSITIVE' else 'stage08_owner_command_identity',expected_child_reason=None if case=='POSITIVE' else 'stage08_owner_command_identity'))
    report=dict(schema='radik.stage08.owner_prepare_mirror_preparation.v01',cases=results,source_admission_ref=reference(admission_path),application_imports=0,authority_issued=False,elapsed_ns=time.monotonic_ns()-start)
    path=OUTPUT/'readback.json';path.write_bytes(encode(report));print(json.dumps(dict(readback_ref=reference(path),cases=results,elapsed_ns=report['elapsed_ns'])))
if __name__=='__main__':main()
