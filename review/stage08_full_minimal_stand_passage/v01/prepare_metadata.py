"""Build candidate metadata from independently authored review references only."""
import argparse
import hashlib
import json
from pathlib import Path
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE=ROOT/'review/stage08_full_minimal_stand_passage/candidate_checkout'
BASE=CANDIDATE/'review/stage08_full_minimal_stand_passage/v01'
PUBLIC=ROOT/'review/stage08_full_minimal_stand_passage/v01'
OP='7cfd1cdfb9db4735a5d023e507339e8d'
PREDECESSOR='440f097f234b4a0dbbb481a17a693a2d'
UUID='7cfd1cdf-b9db-4735-a5d0-23e507339e8d'
REVIEWER='/root/stage07_recovery_reviewer'


def digest(value):
    raw=value if isinstance(value,bytes) else json.dumps(value,sort_keys=True,separators=(',', ':'),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def ref(path):
    raw=path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)),sha256=digest(raw),size_bytes=len(raw))


def write(path,value):
    raw=json.dumps(value,sort_keys=True,indent=2).encode()+b'\n'
    # Superseded metadata is retained; admission is not a consumed reservation.
    if path.exists() and path.read_bytes()!=raw:
        prior=path.with_name(path.stem+'.superseded.'+digest(path.read_bytes())[:12]+path.suffix)
        if not prior.exists():prior.write_bytes(path.read_bytes())
    path.write_bytes(raw)
    return ref(path)


def main():
    start=time.monotonic_ns()
    parser=argparse.ArgumentParser();parser.add_argument('--proposal',required=True)
    parser.add_argument('--source-review',required=True);parser.add_argument('--auth-review',required=True)
    parser.add_argument('--auth-only-review',required=True);parser.add_argument('--refresh-policy',required=True)
    args=parser.parse_args()
    proposal=json.loads((ROOT/args.proposal).read_bytes())
    source_path=ROOT/args.source_review;auth_path=ROOT/args.auth_review
    source=json.loads(source_path.read_bytes());auth=json.loads(auth_path.read_bytes())
    assert source['reviewer']==auth['reviewer']==REVIEWER and source['author']!=REVIEWER and auth['author']!=REVIEWER
    assert source['pins']==source['code_pins']==proposal['pins']
    assert all(proposal['pins'].get(k)==v for k,v in auth['pins'].items())
    assert source['auth_source_identity_sha256']==digest(auth['pins'])
    auth_only_path=ROOT/args.auth_only_review;refresh_path=ROOT/args.refresh_policy
    assert auth_only_path==BASE/'auth_only_source_review_06_02.json'
    assert refresh_path==BASE/'refresh_policy_successor_06.json'
    auth_only=json.loads(auth_only_path.read_bytes());refresh=json.loads(refresh_path.read_bytes())
    assert auth_only['reviewer']==REVIEWER and auth_only['author']!=REVIEWER
    assert refresh['owner_operation_id']==UUID and refresh['maximum_refresh_attempts']==2
    assert refresh['maximum_refresh_seconds']==60 and refresh['operation_seconds']==7800
    refresh_ref=ref(refresh_path);auth_only_ref=ref(auth_only_path)
    scope=dict(schema='radik.stage08.single_save_scope.v01',mode='OWNER_STAGE08',operation_id=OP,
        root_id='root:radik:stage08:'+OP,output_directory='workspace/stage08_'+OP+'/output',
        target='accepted_live_7cfd1cdfb9db.txt',
        quota_directory='state/stage08_save_operations/'+OP,material_type='text/plain; charset=utf-8',
        max_bytes=262144,adapter_id='mock_adapter:radik_owned_output',validity_seconds=7800,
        maximum_dispatch_attempts=1,overwrite=False,automatic_retry=False)
    scope_ref=write(PUBLIC/'save_scope_successor_06.json',scope);write(BASE/'save_scope_successor_06.json',scope)
    admission_ref=write(BASE/'source_admission_successor_06.json',dict(schema='radik.stage08.source_admission.v01',
        source_review_ref=ref(source_path),owner_execution_allowed=False,production_SAVE_allowed=False,
        status='SOURCE_ONLY',author='/root'))
    manifest=dict(schema='radik.stage08.profile.v01',profile_id='stage08_connected_finite_minimal_stand_v01',
        source_root=str(CANDIDATE.relative_to(ROOT)),state_root=str(ROOT),
        task_state_path='workspace/owner_documents/state/dynamic_tasks.json',
        modes=dict(COLD=3,MEMORY_ONLY=0,NATIVE_CONTINUE=0,INFORMATIONAL_DELTA=3),
        pins=proposal['pins'],auth_pins=auth['pins'],auth_source_identity_sha256=digest(auth['pins']),
        source_review_ref=ref(source_path),auth_source_review_ref=ref(auth_path),source_admission_ref=admission_ref,
        auth_only_review_ref=auth_only_ref,refresh_policy_ref=refresh_ref,
        native_files=proposal['native_files'],native_root=proposal['native_root'],native_file_count=96,native_module_count=62,
        source_inventory_ref=proposal['source_inventory_ref'],worker_manifest_ref=proposal['worker_manifest_ref'],
        historical_source_inventory_ref=proposal['historical_source_inventory_ref'],production_activation_changed=False)
    manifest_ref=write(BASE/'profile_manifest_successor_06.json',manifest)
    baseline=json.loads((PUBLIC/'preserved_baseline.json').read_bytes())
    mutable={'state/console_model_turns.json','workspace/owner_documents/state/dynamic_tasks.json'}
    guards=[]
    for item in baseline['guards']:
        relative=str(Path(item['path']).relative_to(ROOT))
        if relative not in mutable:guards.append(dict(item,path=relative))
    predecessor_terminal=PUBLIC/'owner_terminal_runs'/PREDECESSOR
    predecessor_reservation=ROOT/'state/stage08_operations'/(PREDECESSOR+'.json')
    prior=json.loads(predecessor_reservation.read_bytes())
    assert prior['state']=='CLOSED' and prior['outcome']=='FAILED_CLOSED_NO_RETRY'
    assert prior['receipt_ref']==ref(predecessor_terminal/'receipt.json')
    for old in ('71a8e4d5a6b2478e94b57d9c103f0821','ee00a10e6b764e0e9512da353cd87523',PREDECESSOR):
        terminal=PUBLIC/'owner_terminal_runs'/old
        guards.append(ref(ROOT/'state/stage08_operations'/(old+'.json')))
        guards.extend(ref(terminal/name) for name in ('receipt.json','first_failure.json','stdout.raw','stderr.raw'))
    for item in (BASE/'owner_admission.json',BASE/'owner_command_review_readiness_02.json',
            BASE/'profile_manifest.json',BASE/'owner_admission_successor_03.json',
            BASE/'owner_command_review_repair_03.json',BASE/'profile_manifest_successor_03.json',
            BASE/'owner_admission_successor_05.json',BASE/'owner_command_review_refresh_05.json',BASE/'profile_manifest_successor_05.json'):
        guards.append(ref(item))
    admission=dict(schema='radik.stage08.owner_admission.v01',owner_operation_id=UUID,run_id=OP[:12],
        predecessor_operation_id='440f097f-234b-4a0d-bbb4-81a17a693a2d',
        predecessor_receipt_ref=ref(predecessor_terminal/'receipt.json'),
        predecessor_reservation_ref=ref(predecessor_reservation),
        source_preparation_executes_owner=False,automatic_retry=False,max_model_attempts=9,max_E=1,max_successful_SAVE=1,
        save_scope_ref=scope_ref,save_consent=scope_ref['sha256'],profile_ref=manifest_ref,
        auth_only_review_ref=auth_only_ref,refresh_policy_ref=refresh_ref,refresh_consent=refresh_ref['sha256'],
        save_root_id=scope['root_id'],worker_manifest_ref=proposal['worker_manifest_ref'],
        limits=dict(operation_seconds=7800,native_seconds=3600,model_seconds=600,cleanup_seconds=30),
        baseline_console_ledger_ref=ref(BASE/'preserved_state_06/console_model_turns.json'),baseline_console_count=62,
        preserved_guard_refs=guards,
        evidence_directory='review/stage08_full_minimal_stand_passage/v01/owner_actual/'+OP,
        terminal_directory='review/stage08_full_minimal_stand_passage/v01/owner_terminal_runs/'+OP,
        peer_directory='workspace/stage08_'+OP+'/peer',
        command_review_ref=None,return_review_ref=None,
        status='CANDIDATE_AWAITING_FINAL_COMMAND_REVIEW',
        conditions=['Existing bound grant with current scopes and at least 120 seconds validity is required.',
            'Exact refresh consent permits at most two refresh attempts and 60 seconds within the existing operation deadline.',
            'No interactive authorization, automatic refresh retry or refresh outside this operation is admitted.',
            'Exact SAVE consent does not authorize another target, retry or operation.',
            'Independent actual acceptance remains required.'])
    owner_ref=write(BASE/'owner_admission_successor_06.json',admission)
    print(json.dumps(dict(profile_ref=manifest_ref,owner_admission_ref=owner_ref,
        save_scope_ref=scope_ref,measured_ns=time.monotonic_ns()-start)))


if __name__=='__main__':main()
