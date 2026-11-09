"""Exact source/retained-evidence selection in a labelled isolated mirror.

This helper creates no owner operation and calls no actual publisher. It binds
the complete admitted code pin set and copies original evidence bytes, then
checks the real selector/privacy predicates with a recording-only build mock.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import types

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
BASE=ROOT/'review/stage08_full_minimal_stand_passage'
REVIEWER='/root/stage07_recovery_reviewer'


def require(value,code):
    if not value:raise ValueError(code)


def digest(data):return hashlib.sha256(data).hexdigest()


def exact(reference):
    path=Path(reference['path']);path=path if path.is_absolute() else ROOT/path
    require(path.resolve(strict=True)==path and not path.is_symlink(),'selector_check_path')
    with path.open('rb') as stream:
        info=os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=64*1024*1024,
            'selector_check_file_bound')
        data=stream.read(info.st_size+1)
    require(len(data)==info.st_size==reference['size_bytes'] and digest(data)==reference['sha256'],
        'selector_check_bytes')
    return path,data


def main():
    started=time.monotonic_ns()
    parser=argparse.ArgumentParser();parser.add_argument('--grant',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();grant_path=ROOT/args.grant;grant_raw=grant_path.read_bytes()
    require(digest(grant_raw)==args.sha256,'selector_check_grant_hash')
    grant=json.loads(grant_raw)
    require(grant.get('schema')=='radik.stage08.return_selector_check_grant.v01'
        and grant.get('status')=='SOURCE_ACCEPTED_FOR_STAGE08_RETURN_SELECTOR_CHECK'
        and grant.get('reviewer')==REVIEWER and grant.get('author')!=REVIEWER
        and grant.get('AUTH_model_Work_E_SAVE_owner_actual_allowed') is False
        and grant.get('actual_publisher_allowed') is False
        and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
        'selector_check_independent_grant')
    reads={str(grant_path)}
    for reference in grant['read_refs']:
        path,_=exact(reference);reads.add(str(path))
    require(str(Path(__file__).resolve()) in reads,'selector_check_helper_pin')
    selector_path,selector_raw=exact(grant['selector_ref'])
    publisher_path,publisher_raw=exact(grant['publisher_ref'])
    profile_path,profile_raw=exact(grant['profile_ref']);profile=json.loads(profile_raw)
    current_task_path,current_task_raw=exact(grant['preserved_current_task_ref'])
    require(current_task_path==ROOT/'workspace/owner_documents/state/dynamic_tasks.json',
        'selector_check_current_task_scope')
    require(all(str(path) in reads for path in (selector_path,publisher_path,profile_path)),
        'selector_check_explicit_read_closure')
    require(str(current_task_path) in reads,'selector_check_explicit_current_task_read')
    require(len(profile['pins'])==grant['expected_code_pin_count']==258,
        'selector_check_complete_pin_count')
    output=ROOT/grant['evidence_directory']
    require(output.parent==BASE/'isolated' and output.name.startswith('SELECTOR_') and not output.exists(),
        'selector_check_fresh_output')
    require(type(grant['retained_refs']) is list and 4<=len(grant['retained_refs'])<=512,
        'selector_check_retained_scope')
    support_refs=grant.get('support_refs',[])
    require(type(support_refs) is list and len(support_refs)<=4096,'selector_check_support_count')
    directories={str(Path(name).parent) for name in reads}
    directories.update(grant.get('directory_paths',[]))
    def audit(event,args):
        if event=='open':
            name,mode,flags=args
            if type(name) is int:
                if name in (0,1,2):return
                require(stat.S_ISREG(os.fstat(name).st_mode),'selector_check_fd')
                name=fcntl.fcntl(name,50,b'\0'*1024).split(b'\0',1)[0]
            path=Path(os.fsdecode(name)).absolute()
            own=path.resolve().is_relative_to(output)
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            require(own or not writing and str(path) in reads,'selector_check_read_scope')
        elif event in ('os.listdir','os.scandir'):
            require(type(args[0]) is not int and (Path(args[0]).resolve().is_relative_to(output)
                or str(Path(args[0]).absolute()) in directories),
                'selector_check_directory_scope')
        elif event=='os.mkdir':
            require(Path(args[0]).resolve().is_relative_to(output),'selector_check_write_scope')
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.exec','os.posix_spawn'):
            raise ValueError('selector_check_external_execution_refused')
        elif event in ('os.remove','os.rmdir','os.rename','os.link','os.symlink','os.chmod','os.utime','os.truncate'):
            raise ValueError('selector_check_mutation_refused')
    sys.pycache_prefix=str(output/'bytecode_absent');sys.addaudithook(audit)
    tail=types.ModuleType('stage08_return_selector_fixture');tail.__file__=str(selector_path)
    exec(compile(selector_raw,str(selector_path),'exec'),tail.__dict__)
    require(str(ROOT/tail.PUBLISHER)==str(publisher_path) and digest(publisher_raw)==tail.PUBLISHER_SHA,
        'selector_check_unchanged_publisher')
    publisher=types.ModuleType('stage08_selector_existing_publisher');publisher.__file__=str(publisher_path)
    exec(compile(publisher_raw,str(publisher_path),'exec'),publisher.__dict__)
    output.mkdir(mode=0o700);mirror=output/'fixture_project';mirror.mkdir(mode=0o700)
    # This module instance is rebound only for a clearly labelled synthetic
    # owner-closure fixture; no production path or admission is written.
    tail.PROJECT=mirror
    copied_bytes=0
    def write_bytes(name,data):
        nonlocal copied_bytes
        copied_bytes+=len(data)
        require(copied_bytes<=512*1024*1024,'selector_check_total_copy_bound')
        target=mirror/name
        require(target.resolve().is_relative_to(mirror),'selector_check_mirror_path')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        require(target.read_bytes()==data,'selector_check_copy_readback')
        return dict(path=name,sha256=digest(data),size_bytes=len(data))
    def write(name,value):return write_bytes(name,tail.canonical(value)+b'\n')
    source_copies=[]
    for name,pin in profile['pins'].items():
        path=ROOT/name
        data=path.read_bytes();require(digest(data)==pin,'selector_check_complete_source_pin')
        source_copies.append(write_bytes(name,data))
    profile_name=profile_path.relative_to(ROOT).as_posix()
    profile_ref=write_bytes(profile_name,profile_raw)
    support_origin_map=[];support_names=set()
    for reference in support_refs:
        path,data=exact(reference)
        require(str(path) in reads,'selector_check_explicit_support_read')
        name=path.relative_to(ROOT).as_posix()
        require(name.startswith(('workspace/owner_documents/','state/normal_operations/','state/normal_rounds/'))
            and name not in support_names,'selector_check_support_scope')
        support_names.add(name)
        copied=write_bytes(name,data)
        support_origin_map.append(dict(origin_ref=reference,fixture_copy_ref=copied,
            classification='EXACT_RETAINED_REFERENCE_SUPPORT_NOT_NEW_EXECUTION'))
    origin_map=[]
    for index,reference in enumerate(grant['retained_refs']):
        path,data=exact(reference)
        require(path.suffix=='.json','selector_check_retained_json')
        copied=write_bytes('fixture_evidence/retained/'+str(index)+'.json',data)
        origin_map.append(dict(origin_ref=reference,fixture_copy_ref=copied,
            classification='RETAINED_HISTORICAL_BYTES_NOT_NEW_NATIVE_EXECUTION'))
    closed_path,closed_raw=exact(grant['closed_record_ref'])
    closed_name=closed_path.relative_to(ROOT).as_posix()
    require(closed_name.startswith(('state/normal_operations/','state/normal_rounds/'))
        and closed_name.endswith('.json.closed') and closed_name in support_names
        and (mirror/closed_name).read_bytes()==closed_raw,'selector_check_exact_closed_record_support')
    round_path,round_raw=exact(grant['round_grant_ref'])
    round_name=round_path.relative_to(ROOT).as_posix()
    round_closed_path,round_closed_raw=exact(grant['round_closed_ref'])
    round_closed_name=round_closed_path.relative_to(ROOT).as_posix()
    require(tail.re.fullmatch(r'state/normal_rounds/[0-9a-f]{32}\.json',round_name) is not None
        and round_closed_name==round_name+'.closed'
        and round_name in support_names and round_closed_name in support_names
        and (mirror/round_name).read_bytes()==round_raw
        and (mirror/round_closed_name).read_bytes()==round_closed_raw,
        'selector_check_exact_round_companion_support')
    write('fixture_evidence/retained_closed_link.json',dict(
        classification='SYNTHETIC_CAUSAL_LINK_TO_UNCHANGED_HISTORICAL_CLOSED_RECORD',
        closed_operation_ref=dict(path=closed_name,sha256=digest(closed_raw)),
        actual_round_grant_ref=dict(path=round_name,sha256=digest(round_raw))))
    command_ref=write('fixture_command_review.json',dict(classification='SYNTHETIC_NOT_AUTHORITY'))
    admission=dict(terminal_directory='fixture_terminal',evidence_directory='fixture_evidence',
        profile_ref=profile_ref,command_review_ref=command_ref)
    admission_ref=write('fixture_admission.json',admission)
    review=dict(code_source_pins=profile['pins'],metadata_refs=[profile_ref],current_observation_paths=[],
        evidence_roots=['fixture_terminal','fixture_evidence','workspace/stage08_'+tail.COMPACT],
        basis={'classification':'SYNTHETIC_SELECTOR_CHECK_ONLY'},prior_archives=[])
    review_ref=write('fixture_return_review.json',dict(review,classification='SYNTHETIC_NOT_AUTHORITY'))
    receipt_ref=write('fixture_terminal/receipt.json',dict(schema='radik.stage08.owner_terminal_receipt.v01',
        admission_ref=admission_ref,children_reaped=True,process_group_closed=True,lock_released=True,
        run_binding='SYNTHETIC_SELECTOR_FIXTURE'))
    write(tail.RESERVATION,dict(state='CLOSED',receipt_ref=receipt_ref,retry_allowed=False,
        run_binding='SYNTHETIC_SELECTOR_FIXTURE',classification='SYNTHETIC_NOT_AUTHORITY'))
    def select(current_review):
        return tail.select_payload(publisher=publisher,admission_ref=admission_ref,admission=admission,
            review_ref=review_ref,review=current_review,receipt_ref=receipt_ref)
    payload,note=select(review)
    omissions=[item for item in note['excluded_files'] if item.get('reason')==
        'EXACT_PINNED_NATIVE_SCHEMA_DEFINITION_NOT_OBSERVATION_PAYLOAD']
    require({item['path'] for item in omissions}==set(tail.SCHEMA_DEFINITION_OMISSIONS)
        and len(omissions)==5,'selector_check_exact_five_schema_omissions')
    require(command_ref['path'] in payload and profile_name in payload
        and all(row['fixture_copy_ref']['path'] in payload for row in origin_map),
        'selector_check_evidence_and_command_retained')
    require(payload.get(closed_name)==closed_raw
        and any(row['original_ref']==dict(path=closed_name,sha256=digest(closed_raw))
            and row['observed_file_ref']['size_bytes']==len(closed_raw)
            for row in note['actual_reference_observations']),
        'selector_check_two_field_closed_record_selected')
    require(payload.get(round_name)==round_raw and payload.get(round_closed_name)==round_closed_raw
        and any(row['actual_grant_ref']['path']==round_name
            and row['status']=='PRESENT_HASHED_FROM_EXACT_GRANT_PATH'
            and row['companion_ref']==dict(path=round_closed_name,
                sha256=digest(round_closed_raw),size_bytes=len(round_closed_raw))
            for row in note['round_companion_observations']),
        'selector_check_actual_round_companion_selected')
    require(all(name in payload for name in set(profile['pins'])-set(tail.SCHEMA_DEFINITION_OMISSIONS)),
        'selector_check_all_other_source_bodies_retained')
    task_name=current_task_path.relative_to(ROOT).as_posix()
    historical_task_edges=[]
    historical_sources=(
        'review/stage05_qualified_experience_passage/v09/integration/inputs/scenario.json',
        'review/stage05_qualified_experience_passage/v09/integration/predecessor_install_state.json')
    for name in historical_sources:
        require(name in profile['pins'] and digest(payload[name])==profile['pins'][name],
            'selector_check_historical_source_bytes')
        for reference in tail.references(json.loads(payload[name])):
            if reference['path']==task_name:
                historical_task_edges.append(dict(source_ref=dict(path=name,
                    sha256=digest(payload[name]),size_bytes=len(payload[name])),
                    historical_nested_ref=reference,classification='SOURCE_LITERAL_NOT_CURRENT_ACTUAL_EDGE'))
    require(historical_task_edges and any(row['historical_nested_ref']['sha256']!=digest(current_task_raw)
        for row in historical_task_edges),'selector_check_different_historical_task_identity_required')
    require(not (mirror/task_name).exists() and task_name not in payload,
        'selector_check_no_historical_live_state_substitution')
    classified={item['file_ref']['path']:item for item in note['source_json_documents']}
    require(all(classified[name]['privacy_scanned'] is True
        and classified[name]['nested_references_followed'] is False for name in historical_sources),
        'selector_check_source_actual_classification')
    negatives=[]
    def refused(label,call,expected):
        try:call()
        except ValueError as error:require(error.args==(expected,),'selector_check_wrong_refusal')
        else:raise ValueError('selector_check_missing_refusal')
        negatives.append(dict(case=label,reason=expected,status='REFUSED'))
    changed=dict(review,code_source_pins=dict(review['code_source_pins']))
    schema_name=sorted(tail.SCHEMA_DEFINITION_OMISSIONS)[0];changed['code_source_pins'][schema_name]='0'*64
    refused('changed_schema_pin',lambda:select(changed),'stage08_return_source_changed')
    forged={'root_review_packet':{'synthesis_proposal':{'normalized_claims':[dict(
        claim_id='verify',subject='verify',predicate='g34_current_pure_work',object_or_value={},
        time_envelope_ref='fixture',provenance_refs=[],evidence_refs=[],confidence_micros=1000000,
        source_role='deterministic_runtime',source_mode='DETERMINISTIC',authority_class='EFFECT')]}}}
    refused('forged_public_claim_authority',lambda:tail.scan_json(publisher,forged,receipt_ref,[]),
        'return_private_fields_refused')
    malformed=write_bytes('state/normal_operations/'+'f'*32+'.json.closed',b'not-json\n')
    malformed_review=dict(review,metadata_refs=[malformed,*review['metadata_refs']])
    try:select(malformed_review)
    except json.JSONDecodeError:
        negatives.append(dict(case='malformed_registered_closed_json',reason='INVALID_JSON',status='REFUSED'))
    else:raise ValueError('selector_check_malformed_closed_json_accepted')
    # The target is already selected from fixture_evidence before this later
    # causal reference is processed. Its wrong exact digest must still refuse.
    bad=dict(origin_map[0]['fixture_copy_ref'],sha256='0'*64)
    write('fixture_evidence/late_bad_causal_ref.json',dict(classification='SYNTHETIC_BAD_REF',input_ref=bad))
    refused('changed_already_seen_causal_ref',lambda:select(review),'stage08_return_reference_changed')
    calls=[]
    def record_build(**kwargs):
        calls.append(dict(kind=kwargs['kind'],key=kwargs['key'],payload_count=len(kwargs['payload'])))
        return dict(status='MOCK_ONLY_NO_ARCHIVE')
    tail.publish_once(types.SimpleNamespace(_build=record_build),payload,review,tail.canonical(review))
    require(len(calls)==1,'selector_check_one_mock_dispatch')
    require(exact(grant['preserved_current_task_ref'])[1]==current_task_raw,
        'selector_check_current_task_changed')
    require(not any(name=='app' or name.startswith('app.') or name=='hedgehog' or name.startswith('hedgehog.')
        for name in sys.modules),'selector_check_no_application_imports')
    result=dict(schema='radik.stage08.return_selector_check.v01',status='PASS_FULL_SOURCE_AND_RETAINED_EVIDENCE_SELECTOR',
        selector_ref=grant['selector_ref'],publisher_ref=grant['publisher_ref'],profile_ref=grant['profile_ref'],
        complete_code_pin_count=len(profile['pins']),source_copies=source_copies,retained_origin_map=origin_map,
        support_origin_map=support_origin_map,copied_bytes=copied_bytes,
        selected_count=len(payload),selected_bytes=sum(map(len,payload.values())),
        schema_definition_omissions=omissions,public_field_annotations=note['public_field_annotations'],
        source_json_documents=note['source_json_documents'],
        actual_reference_observations=note['actual_reference_observations'],
        historical_closed_record_ref=grant['closed_record_ref'],
        historical_round_grant_ref=grant['round_grant_ref'],historical_round_closed_ref=grant['round_closed_ref'],
        round_companion_observations=note['round_companion_observations'],
        synthetic_two_field_closed_link_selected_without_byte_changes=True,
        historical_source_task_edges_not_followed=historical_task_edges,
        preserved_current_task_ref=grant['preserved_current_task_ref'],
        historical_task_state_absent_from_mirror_and_payload=True,current_task_bytes_unchanged=True,
        exact_negative_controls=negatives,mock_dispatches=calls,actual_publisher_calls=0,
        actual_AUTH_model_Work_E_SAVE_calls=0,app_native_imports=0,owner_actual=False,
        full_owner_tail_subprocess_executed=False,production_owner_reservation_created=False,
        fixture_only_PROJECT_rebinding=str(mirror),synthetic_receipt_and_reservation=True,
        elapsed_ns=time.monotonic_ns()-started)
    data=json.dumps(result,sort_keys=True,indent=2).encode()+b'\n';report=output/'result.json'
    with report.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    require(report.read_bytes()==data,'selector_check_result_readback')
    print(json.dumps(dict(path=str(report),sha256=digest(data),size_bytes=len(data))))


if __name__=='__main__':main()
