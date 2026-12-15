"""Read finite local-growth records without importing native execution or AUTH."""
import json

from config import pilot_layout
from .contracts import digest, require

FORM = 'local_affine'
MODE = 'LOCAL_AFFINE_GROWTH_V01'
TOPIC = 'local_affine_growth'
RESULT = 'radik.pilot.local_affine_result.v01'
A_SCHEMA = 'radik.local_growth.contribution.v01'
B_SCHEMA = 'radik.local_growth.observation.v01'
CONTRACT = 'affine-u8-v01'


def parse_material(rows):
    def pairs(items):
        result = {}
        for key,value in items:
            require(key not in result,'local_growth_duplicate_json_key')
            result[key]=value
        return result
    require(len(rows)==2, 'local_growth_requires_two_typed_sources')
    records = {}
    for row in rows:
        raw = row['raw'] if 'raw' in row else row['text'].encode('utf-8')
        value = json.loads(raw,object_pairs_hook=pairs)
        require(type(value) is dict and value.get('schema') in (A_SCHEMA,B_SCHEMA)
                and value['schema'] not in records, 'local_growth_material_schema')
        records[value['schema']] = value
    a,b = records[A_SCHEMA],records[B_SCHEMA]
    require(set(a)=={'schema','value'} and set(b)=={'schema','sample','representation','rule'},
        'local_growth_material_fields')
    rule = b['rule']
    require(type(rule) is dict and set(rule)=={'contract','multiplier','offset'},
        'local_growth_unsupported_need')
    require(rule['contract']==CONTRACT and type(rule['multiplier']) is int
        and 1<=rule['multiplier']<=8 and type(rule['offset']) is int and 0<=rule['offset']<=255,
        'local_growth_unsupported_need')
    require(b['representation'] in ('canonical','raw') and all(type(x) is int and 0<=x<=255
        for x in (a['value'],b['sample'])), 'local_growth_source_value')
    return dict(a=a['value'],sample=b['sample'],raw=b['representation']=='raw',
        multiplier=rule['multiplier'],offset=rule['offset'])



def approved(project):
    layout = pilot_layout.current(project)
    return layout is not None and json.loads(layout.build.review_bytes).get('local_growth_scope')==MODE


def statement(short):
    return f"Total {short['total']} = A {short['a']} + B {short['b']}."


def _values(rows):
    return {row['parameter_name']:row['value'] for row in rows}


def _check_trials(worker, oracle):
    trials=worker['trials']
    require(type(trials) is list and all(type(row) is list and len(row)==3
        and all(type(value) is int for value in row) and 0<=row[2]<=100000 for row in trials)
        and [row[:2] for row in trials]==oracle
        and sum(row[2] for row in trials)==worker['measured_fuel'],'local_growth_worker_trials')


def validate_result(value, *, task_id, read, task=None, round_binding=None):
    """Check the exact portable result join; this reader issues no authority."""
    require(type(value) is dict and set(value)=={'version','task_id','goal','criterion','accepted_at','valid_to',
        'result_id','content','growth','proof_ref'} and value['version']==RESULT and value['task_id']==task_id,
        'local_growth_result_type')
    short=value['growth']
    require(type(short) is dict and set(short)=={'lane','a','b','total','consumed','prov','trials',
        'workers','generation','final_root','closed','native_cells'} and short['lane'] in ('SHORT','COLD','WARM')
        and all(type(short[k]) is int and 0<=short[k]<=255 for k in ('a','b')),
        'local_growth_result_summary')
    ref=value['proof_ref']
    require(type(ref) is dict and set(ref)=={'path','sha256','size_bytes'}
        and ref['path'].startswith('review/pilot_sessions/') and '/child_evidence/preview_growth_witness_' in ref['path'],
        'local_growth_proof_scope')
    raw=read(ref['path'])
    require(digest(raw)==ref['sha256'] and len(raw)==ref['size_bytes'],'local_growth_proof_bytes')
    wrapper=json.loads(raw)
    require(set(wrapper)=={'body','classification','type'}
        and wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
        and wrapper['type']=='builtins.dict','local_growth_proof_type')
    witness=wrapper['body']
    require(set(witness)=={'binding','held_text','mode','lane','b_intermediate','initial_root','initial','trigger','revised',
        'final','need','search','generation','memory_written','memory_retrieval','package','install_root',
        'resolution','guest','worker_results','host_events','work_attempts','historical_a','historical_b',
        'resources','final_root','native_D_cells','result','closed_dispatch_refusal','native_unscoped_refusal'},'local_growth_witness_shape')
    binding=witness['binding']
    require(set(binding)=={'goal','criterion','task_id','sources','operation_id'} and binding['task_id']==task_id
        and binding['goal']==value['goal'] and binding['criterion']==value['criterion'],'local_growth_task_identity')
    if task is not None:
        require(round_binding is not None and task['spec']['topic']==TOPIC
            and task['spec']['goal']==binding['goal'] and task['spec']['criterion']==binding['criterion']
            and task['origin_dependencies']['sources']==binding['sources']
            and digest(task['origin_dependencies'])==round_binding['dependencies_sha256']
            and round_binding['normal_round_scope']['owner_operation_id']==binding['operation_id']
            and ref['path'].split('/')[2]==binding['operation_id'].replace('-',''),
            'local_growth_proof_round_binding')
    texts=witness['held_text']
    require(type(texts) is list and len(texts)==len(binding['sources'])==2
        and all(type(part) is str and 0<len(part.encode('utf-8'))<=16384
            and digest(part.encode('utf-8'))==row['sha256']
            for part,row in zip(texts,binding['sources'],strict=True)),'local_growth_held_source_bytes')
    material=parse_material([dict(text=part) for part in texts])
    lane=short['lane']
    expected_b=(material['sample']*material['multiplier']+material['offset']) & 255 if material['raw'] else material['sample']
    require((short['a'],short['b'],lane!='SHORT')==(material['a'],expected_b,material['raw']),
        'local_growth_typed_source_values')
    if material['raw']:
        need=witness['need']
        params=need['permission']
        package=witness['package']
        guest=witness['guest']
        oracle=[[sample,(sample*material['multiplier']+material['offset']) & 255] for sample in range(256)]
        admission_worker=package['attempt']['worker_result']
        guest_worker=guest['worker_result']
        _check_trials(admission_worker,oracle)
        _check_trials(guest_worker,[[material['sample'],expected_b]])
        require((params['contract_version'],params['multiplier'],params['offset'],need['input_value'])
            ==(CONTRACT,material['multiplier'],material['offset'],material['sample'])
            and package['need']==need and guest['package_id']==package['package_id']
            and guest['guest_sha256']==package['wasm_sha256'] and guest['native_result_id']==short['consumed'][1]
            and witness['worker_results']==[admission_worker,guest_worker]
            and all(row['status']=='SUCCEEDED' and row['process_reaped'] for row in witness['worker_results'])
            and short['workers']==len(witness['worker_results'])==2 and short['trials']==256,
            'local_growth_native_oracle_join')
    else:
        require(witness['need'] is None and witness['package'] is None and witness['guest'] is None
            and short['workers']==short['trials']==0 and not witness['worker_results'],
            'local_growth_short_no_guest')
    require(short['generation']==int(lane=='COLD') and (
        (witness['generation'] is not None)==(lane=='COLD')) and (
        (witness['memory_retrieval'] is not None)==(lane=='WARM')),
        'local_growth_authoring_provenance')
    initial=witness['initial']
    final=witness['final']
    root_id='root:radik:local-growth:'+binding['operation_id']
    initial_rows={row['work_id']:row for row in initial['results']}
    final_rows={row['work_id']:row for row in final['results']}
    require(initial['status']=='NEEDS_CAPABILITY' and final['status']=='COMPLETED'
        and set(initial_rows)=={'a','b-observe','b-transform'}
        and initial_rows['b-transform']['status']=='NEEDS_CAPABILITY'
        and set(final_rows)==({'join'} if lane=='SHORT' else {'b-transform','join'})
        and _values(initial_rows['b-observe']['result']['output'])==witness['b_intermediate']
        and witness['b_intermediate']==dict(requires_transform=material['raw'],value=material['sample']),
        'local_growth_work_revisions')
    initial_revision=initial['program']['candidate']['revision_id']
    require(final['program']['candidate']['previous_revision_id']==initial_revision
        and all(program['candidate']['task_id']==task_id for program in (initial['program'],final['program'])),
        'local_growth_native_task_chain')
    a,b,join=initial_rows['a'],initial_rows['b-observe'] if lane=='SHORT' else final_rows['b-transform'],final_rows['join']
    require(all(row['status']=='COMPLETED' and row['result']['outcome']=='SUCCEEDED'
        and row['task_id']==row['invocation']['task_id']==task_id
        and row['invocation']['owning_root_id']==root_id
        and row['invocation']['invocation_id']==row['result']['invocation_id'] for row in (a,b,join)),
        'local_growth_native_result_binding')
    consumed=[row['result']['result_id'] for row in (a,b)]
    require(short['consumed']==witness['result']['consumed_results']==consumed
        and [(ref['source_artifact_id'],ref['output_field'],ref['disposition']) for ref in join['consumed_fields']]
            ==[(identity,'/value','USED') for identity in consumed]
        and _values(join['invocation']['inputs'])==dict(a=short['a'],b=short['b'])
        and _values(a['result']['output'])==dict(value=short['a'])
        and _values(b['result']['output'])['value']==short['b']
        and _values(join['result']['output'])==dict(total=short['total'])
        and witness['historical_a']['result_id']==consumed[0],'local_growth_exact_consumption')
    require(witness['result']['task_binding']==binding
        and witness['result']['native_result_id']==join['result']['result_id']==value['result_id']
        and witness['result']['total']==short['total']==short['a']+short['b'] and value['content']==statement(short)
        and witness['mode']==MODE and witness['lane']==lane
        and witness['closed_dispatch_refusal']==short['closed']=='local_growth_scope_closed'
        and witness['native_unscoped_refusal']=='work_task_dispatch_context_required'
        and witness['native_D_cells']==short['native_cells']==0
        and witness['final_root']['result']==short['final_root'] and short['final_root']['decision']=='ACCEPT'
        and short['final_root']['target_root_id']==root_id and short['final_root']['selected_candidate_id']==value['result_id']
        and short['final_root']['transaction_id']=='transaction:'+task_id
        and all(short['final_root'][key] is False for key in ('permission_created','effect_requested','final_output_created'))
        and value['accepted_at']==value['valid_to'],'local_growth_result_proof_join')
    return value

def open_recording(path, sha256):
    """Load controlled records into the read-only inspector, with exact bodies."""
    from pathlib import Path
    from config import pilot_genesis as genesis

    path=Path(path).expanduser().absolute()
    raw=genesis.read(path.parent,path.name,65536)
    require(digest(raw)==sha256,'local_growth_recording_digest')
    index=json.loads(raw)
    require(type(index) is dict and set(index)=={'schema','provenance','entries'}
        and index['schema']=='radik.pilot.local_growth_recording.v01'
        and index['provenance']=='CONTROLLED_PRODUCT_SUBMISSIONS'
        and type(index['entries']) is list and 1<=len(index['entries'])<=4,
        'local_growth_recording_schema')
    records=[]
    for entry in index['entries']:
        require(type(entry) is dict and set(entry)=={'result','witness'},'local_growth_recording_entry')
        raw_result=genesis.checked_bytes(path.parent,entry['result'])
        result=json.loads(raw_result)
        raw_witness=genesis.checked_bytes(path.parent,entry['witness'])
        ref=result['proof_ref']
        require(ref['sha256']==digest(raw_witness) and ref['size_bytes']==len(raw_witness),
            'local_growth_recording_witness_binding')
        def read(request):
            require(request==ref['path'],'local_growth_recording_unbound_path')
            return raw_witness
        validate_result(result,task_id=result['task_id'],read=read)
        records.append(result)
    return tuple(records)
