"""One explicit legacy-memory administrative transaction, never a live Session.

Intent blocks ordinary entry. Exact ordered pre/post states permit completion,
not repetition, after process loss. Historical DATA restores no Root/Host/AUTH.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import fcntl
import json
import os
import re
from pathlib import Path
import stat
import sys
import threading
import time
from . import pilot_genesis as g, pilot_layout as layout, pilot_installation as installation

LEGACY_BUILD='9c1be9e69e89e5bc5c6f2048ec9494160dfaaede9fbe9a6b536868aa55e40e1e'
MARKER='state/pilot_memory_reconciliation.json'
BASE='review/pilot_reconciliation/'
PLAN_VERSION='radik.pilot_memory_reconciliation_plan.v01'
ROUND_CLOSE='radik.pilot_memory_admin_round_close.v01'
OP_CLOSE='radik.pilot_memory_admin_operation_close.v01'
KEYS={'ledger','tasks','active','operation','grant','receipt','output','memory','payload','prior_result',
      'operation_index','grant_index','installation_index','intent','commit','genesis','policy'}
COPIED={'ledger','tasks','active','operation_index','grant_index','installation_index'}
_VIEW=ContextVar('radik_memory_reconciliation_read_view',default=None)
_VIEW_KEY=object()


def _json(root,name):
    raw=g.read(root,name);value=json.loads(raw)
    g.require(raw==g.canonical(value),'reconciliation_canonical');return raw,value


def validate_plan_shape(plan):
    g.require(type(plan)is dict and set(plan)=={'schema','installation_id','root_anchor','approved_build_id',
        'implementation_build_id','operation_id','task_id','refs','dependencies'}
        and plan['schema']==PLAN_VERSION and plan['approved_build_id']==LEGACY_BUILD
        and type(plan['refs'])is dict and set(plan['refs'])==KEYS
        and type(plan['dependencies'])is list and len(plan['dependencies'])<=256,
        'reconciliation_plan_shape')
    import uuid
    g.require(str(uuid.UUID(plan['operation_id']))==plan['operation_id']
        and str(uuid.UUID(plan['installation_id']))==plan['installation_id']
        and type(plan['task_id'])is str and plan['task_id'].startswith('radik-task:'), 'reconciliation_identity')
    fixed=dict(ledger=g.LEDGER,tasks=g.TASKS,active='state/normal_session_active.json',
        operation_index='state/normal_operation_index.json',grant_index='state/normal_grant_index.json',
        installation_index=installation.INDEX,
        intent=g.INTENT,commit=g.COMMIT,genesis=g.GENESIS,policy=g.POLICY)
    g.require(all(plan['refs'][key]['path']==name for key,name in fixed.items()),'reconciliation_fixed_paths')
    compact=plan['operation_id'].replace('-','')
    g.require(plan['refs']['operation']['path']=='state/normal_operations/'+compact+'.json'
        and plan['refs']['receipt']['path']=='review/pilot_sessions/'+compact+'/receipt.json', 'reconciliation_target_paths')
    public_patterns={
        'grant':r'state/normal_rounds/[0-9a-f]{32}\.json',
        'output':r'workspace/owner_documents/output/[0-9a-f]{32}-[0-9a-f]{64}\.json',
        'prior_result':r'workspace/owner_documents/output/[0-9a-f]{32}-[0-9a-f]{64}\.json',
        'memory':r'workspace/owner_documents/state/document_memory/work/drsmeaning_v01_[0-9a-f]{64}\.json',
        'payload':r'workspace/owner_documents/state/document_memory/payloads/[0-9a-f]{64}\.json'}
    for key,pattern in public_patterns.items():g.require(re.fullmatch(pattern,plan['refs'][key]['path'])is not None,'reconciliation_public_reference_realm')
    dependency_patterns=(r'state/normal_operations/[0-9a-f]{32}\.json(?:\.started|\.closed)?',
        r'state/normal_rounds/[0-9a-f]{32}\.json(?:\.closed)?',r'state/stage08_preview_scopes/[0-9a-f]{32}\.json',
        r'review/pilot_installation/builds/[0-9a-f]{64}/(?:BUILD|REVIEW)\.json',
        r'review/pilot_installation/(?:decisions|policies)/[1-9][0-9]?\.json',r'workspace/owner_documents/input/[0-9a-f]{32}\.txt')
    for ref in plan['dependencies']:
        g.require(any(re.fullmatch(p,ref['path'])is not None for p in dependency_patterns),'reconciliation_public_dependency_realm')
    paths=[]
    for ref in [*plan['refs'].values(),*plan['dependencies']]:
        g.require(type(ref)is dict and set(ref)=={'path','sha256','size_bytes'}
            and type(ref['sha256'])is str and len(ref['sha256'])==64
            and type(ref['size_bytes'])is int and 0<=ref['size_bytes']<=4*1024*1024,'reconciliation_reference')
        g._parts(ref['path']);paths.append(ref['path'])
    g.require(len(set(paths))==len(paths),'reconciliation_duplicate_dependency')
    return plan



def _admitted(plan,raw,admission,build):
    validate_plan_shape(plan);review=json.loads(admission)
    g.require(g.canonical(plan)==raw and review.get('reviewer')==build.reviewer
        and review.get('status')=='ACCEPTED_EXACT_MEMORY_RECONCILIATION_PLAN'
        and review.get('plan_sha256')==g.digest(raw)
        and review.get('implementation_build_id')==build.identity==plan['implementation_build_id'],
        'reconciliation_mutator_plan_binding')


def load_plan(path,expected_sha,review_path,review_sha,build):
    def external(value):
        value=Path(value).absolute();g.require(value.resolve(strict=True)==value and not value.is_symlink(),'reconciliation_plan_path')
        return g.read(value.parent,value.name,1024*1024)
    raw,review_raw=external(path),external(review_path)
    g.require(g.digest(raw)==expected_sha and g.digest(review_raw)==review_sha,'reconciliation_plan_binding')
    plan=validate_plan_shape(json.loads(raw));review=json.loads(review_raw)
    g.require(raw==g.canonical(plan) and review.get('reviewer')==build.reviewer
        and review.get('status')=='ACCEPTED_EXACT_MEMORY_RECONCILIATION_PLAN'
        and review.get('plan_sha256')==expected_sha and review.get('implementation_build_id')==build.identity
        ==plan['implementation_build_id'],'reconciliation_plan_review')
    _admitted(plan,raw,review_raw,build);g.recheck_build(build);return raw,plan,review_raw


def prefix(plan):return BASE+plan['operation_id'].replace('-','')+'/'


@contextmanager
def existing_lock(root):
    """Read-only preflight never creates a lock or missing directories."""
    with g._parent(root,installation.OWNER_LOCK)as(parent,leaf):
        fd=os.open(leaf,os.O_RDWR|os.O_NOFOLLOW,dir_fd=parent)
        try:
            info=os.fstat(fd)
            g.require(stat.S_ISREG(info.st_mode)and info.st_nlink==1 and info.st_uid==os.getuid()
                and stat.S_IMODE(info.st_mode)==0o600,'reconciliation_lock_origin')
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            installation.assert_administrative_lock(root,fd);yield fd
        finally:os.close(fd)


@contextmanager
def _inspection(root,plan,fd):
    # A pending-history read view, not permission to write or issue live work.
    g.require(_VIEW.get()is None,'reconciliation_nested_view')
    installation.assert_administrative_lock(root,fd)
    token=_VIEW.set((_VIEW_KEY,Path(root),plan['operation_id'],fd,os.getpid(),threading.get_ident()))
    try:yield
    finally:_VIEW.reset(token)


def _view(root,operation):
    v=_VIEW.get()
    if v is None:return False
    g.require(v[0]is _VIEW_KEY and v[1]==Path(root)and v[2]==operation
        and v[4:]==(os.getpid(),threading.get_ident()),'reconciliation_view_origin')
    installation.assert_administrative_lock(root,v[3]);return True


def require_normal_entry(root):
    if not(Path(root)/MARKER).exists():return
    _raw,marker=_json(root,MARKER)
    g.require(marker.get('schema')=='radik.pilot_memory_reconciliation_intent.v01','reconciliation_intent_shape')
    try:
        g.checked_bytes(root,marker['ready_ref']);g.checked_bytes(root,marker['receipt_ref'])
    except FileNotFoundError:raise ValueError('reconciliation_pending_completion')from None
    active=Path(root)/'state/normal_session_active.json'
    if active.exists():
        _raw,value=_json(root,'state/normal_session_active.json')
        g.require(value.get('operation_ref')!=marker['operation_ref'],'reconciliation_old_active_not_released')


def _held_path(plan,ref):return prefix(plan)+'held/'+ref['sha256']+'.bin'


def _inputs(root,plan,*,journal=False):
    """Constrain every dynamic locator by typed indexes before opening it."""
    validate_plan_shape(plan);held={};by_path={ref['path']:(key,ref)for key,ref in plan['refs'].items()}
    by_path.update({ref['path']:(ref['path'],ref)for ref in plan['dependencies']})
    def load(key):
        if key in held:return held[key]
        ref=plan['refs'].get(key)
        if ref is None:ref=by_path[key][1]
        body=g.checked_bytes(root,dict(ref,path=_held_path(plan,ref))if journal else ref);held[key]=body;return body
    def typed(ref):
        g.require(ref['path']in by_path and by_path[ref['path']][1]==ref,'reconciliation_unindexed_reference')
        return load(by_path[ref['path']][0])
    for key in KEYS-{'operation','grant','receipt','output','memory','payload','prior_result'}:load(key)
    tasks=json.loads(held['tasks']);active=json.loads(held['active'])
    g.require(active.get('operation_ref')==plan['refs']['operation']and active.get('round_ref')==plan['refs']['grant'],
        'reconciliation_active_locator_binding')
    load('operation');load('grant');load('receipt')
    g.require(plan['task_id']in tasks['tasks']and plan['refs']['output']['path']==
        'workspace/owner_documents/output/'+plan['task_id'].removeprefix('radik-task:')+'-'+plan['refs']['output']['sha256']+'.json',
        'reconciliation_output_locator')
    output=json.loads(load('output'));origin=output['semantic_pipeline']['memory_origin']
    g.require(plan['refs']['memory']['path']=='workspace/owner_documents/state/document_memory/work/'+origin['record_id'].replace(':','_')+'.json'
        and plan['refs']['payload']['path']=='workspace/owner_documents/state/document_memory/payloads/'+origin['payload_sha256']+'.json',
        'reconciliation_memory_locator')
    prior=tasks['tasks'][origin['prior_task_id']];matches=[r for r in prior['results']if r['result_id']==origin['result_id']]
    g.require(len(matches)==1 and plan['refs']['prior_result']['path']=='workspace/owner_documents/output/'+matches[0]['filename']
        and plan['refs']['prior_result']['sha256']==matches[0]['sha256'],'reconciliation_prior_locator')
    load('memory');load('payload');load('prior_result')
    required=set()
    for ref in json.loads(held['operation_index'])['operations']:
        material=json.loads(typed(ref));required.update((ref['path'],ref['path']+'.started'))
        expected='state/stage08_preview_scopes/'+ref['path'].rsplit('/',1)[-1]
        g.require(material['input_scope_ref']['path']==expected,'reconciliation_input_scope_locator')
        required.add(expected)
        if ref!=plan['refs']['operation']:required.add(ref['path']+'.closed')
    for ref in json.loads(held['grant_index'])['grants']:
        typed(ref);required.add(ref['path'])
        if ref!=plan['refs']['grant']:required.add(ref['path']+'.closed')
    index=json.loads(held['installation_index']);builds=[index['initial_build']]
    for sequence,ref in enumerate(index['decisions'],1):
        g.require(ref['path']==installation.BASE+'decisions/'+str(sequence)+'.json','reconciliation_build_decision_locator')
        row=json.loads(typed(ref));builds.append(row['build']);required.update((ref['path'],row['policy_ref']['path']))
    for build in builds:
        for key,file in(('manifest_ref','BUILD.json'),('review_ref','REVIEW.json')):
            g.require(build[key]['path']==installation.BASE+'builds/'+build['build_id']+'/'+file,'reconciliation_archived_build_locator')
            required.add(build[key]['path'])
    for sid in tasks['tasks'][plan['task_id']]['spec']['source_ids']:
        name=tasks['sources'][sid]['filename'];g.require(re.fullmatch(r'[0-9a-f]{32}\.txt',name)is not None,'reconciliation_source_locator')
        required.add('workspace/owner_documents/input/'+name)
    required-=set(ref['path']for ref in plan['refs'].values())
    g.require(required=={ref['path']for ref in plan['dependencies']},'reconciliation_dependency_closure')
    for name in sorted(required):load(name)
    return held


def _current_inputs(root,plan,held):
    for key,ref in plan['refs'].items():
        if key not in COPIED:g.require(g.checked_bytes(root,ref)==held[key],'reconciliation_current_dependency_changed')
    for ref in plan['dependencies']:g.checked_bytes(root,ref)


def _required_dependencies(root,plan,values,held):
    """Derive the consumer closure, not just validate a declared subset."""
    names=set();tasks=values['tasks'];ledger=values['ledger'];target=plan['refs']['operation']
    for ref in values['operation_index']['operations']:
        names.add(ref['path']);op=json.loads(held.get(ref['path'],held['operation']if ref==plan['refs']['operation']else b'null'));names.add(op['input_scope_ref']['path'])
        start=ref['path']+'.started'
        names.add(start)
        if ref!=target:names.add(ref['path']+'.closed')
    for ref in values['grant_index']['grants']:
        names.add(ref['path'])
        if ref!=plan['refs']['grant']:names.add(ref['path']+'.closed')
    index=values['installation_index'];builds=[index['initial_build']]
    for ref in index['decisions']:
        names.add(ref['path']);decision=json.loads(held[ref['path']]);builds.append(decision['build']);names.add(decision['policy_ref']['path'])
    for build in builds:
        names.update(build[key]['path']for key in('manifest_ref','review_ref'))
    task=tasks['tasks'][plan['task_id']]
    for sid in task['spec']['source_ids']:names.add('workspace/owner_documents/input/'+tasks['sources'][sid]['filename'])
    names-=set(ref['path']for ref in plan['refs'].values())
    g.require(names=={ref['path']for ref in plan['dependencies']},'reconciliation_dependency_closure')


def _original_case(root,plan,held,*,historical=False):
    from app import pilot_state,pilot_ledger
    values={key:json.loads(held[key])for key in KEYS}
    ledger,tasks,active=values['ledger'],values['tasks'],values['active'];task=tasks['tasks'].get(plan['task_id'])
    g.require(ledger['active_attempt_id']is None,'reconciliation_active_model_attempt')
    g.require(task is not None and tasks['active_task_id']==plan['task_id']and task['status']=='RUNNING'
        and not task['results']and len(task['history'])==3 and task['history'][-1]['kind']=='ROUND_STARTED',
        'reconciliation_original_task_shape')
    binding=task['history'][-1]['operation_round'];proof=binding['normal_round_scope']
    g.require(proof['operation_ref']==plan['refs']['operation']and proof['grant_ref']==plan['refs']['grant']
        and proof['owner_operation_id']==plan['operation_id']and proof['mode']=='COLD'and binding['max_attempts']==3
        and not any(r['round_binding']['round_id']==binding['round_id']for r in ledger['attempts'])
        and active==dict(schema='radik.normal_active_operation.v02',operation_ref=proof['operation_ref'],round_ref=proof['grant_ref']),
        'reconciliation_original_round_binding')
    g.require(plan['refs']['receipt']['path']=='review/pilot_sessions/'+plan['operation_id'].replace('-','')+'/receipt.json',
        'reconciliation_receipt_locator')
    claim=json.loads(held[plan['refs']['operation']['path']+'.started'])
    receipt=values['receipt']
    g.require(claim['operation_ref']==plan['refs']['operation']and claim['child_pid']==receipt.get('child_pid'),
        'reconciliation_original_child_join')
    g.require(receipt.get('owner_operation_id')==plan['operation_id']and receipt.get('operation_ref')==proof['operation_ref']
        and receipt.get('source_build_id')==LEGACY_BUILD
        and receipt.get('status')=='FAILED_CLOSURE_UNCONFIRMED_NO_RETRY'
        and receipt.get('first_failure',{}).get('code')=='pilot_history_accepted_without_completed_requests'
        and all(receipt.get(k)is True for k in('children_reaped','process_group_closed','lock_released'))
        and any(e.get('stage')=='DYNAMIC_WARM_COMPLETE'and e.get('child_pid')==receipt.get('child_pid')
            and e.get('run_binding')==receipt.get('run_binding')for e in receipt.get('events',[])),
        'reconciliation_original_failure')
    genesis=values['genesis'];intent=values['intent']
    info=Path(root).stat();anchor=dict(device=info.st_dev,inode=info.st_ino,uid=info.st_uid)
    g.require(intent['root_anchor']==plan['root_anchor']==anchor and genesis['installation_id']==plan['installation_id'],
        'reconciliation_physical_installation')
    selected=pilot_state.basis(root)
    g.require(selected['genesis_ref']==g.reference(g.GENESIS,held['genesis'])
        and (historical or selected['build_id']in(LEGACY_BUILD,plan['implementation_build_id'])), 'reconciliation_current_approved_build')
    pilot_ledger.validate_rows(ledger,genesis_ref=selected['genesis_ref'],installation_id=plan['installation_id'],
        personal=g.personal_policy(values['policy']),exhibition=g.exhibition_policy(values['policy']),maximum=values['policy']['max_cumulative_attempts'],settings={pilot_state.settings()['settings_sha256']:pilot_state.settings()})
    pilot_state.round_material(root,binding,ledger,tasks,selected)
    _required_dependencies(root,plan,values,held)
    accepted=values['output'];origin=accepted['semantic_pipeline']['memory_origin'];selection=origin['selection_origin']
    g.require(plan['refs']['output']['path']=='workspace/owner_documents/output/'+plan['task_id'].split(':')[-1]+'-'+g.digest(held['output'])+'.json'
        and g.digest(held['memory'])==selection['record_readback_sha256']
        and g.digest(values['memory']['content']['record'])==selection['record_plain_sha256']
        and values['memory']['content']['record']['meaning_record_id']==origin['record_id']
        and plan['refs']['memory']['path']=='workspace/owner_documents/state/document_memory/work/'+origin['record_id'].replace(':','_')+'.json'
        and plan['refs']['payload']['path']=='workspace/owner_documents/state/document_memory/payloads/'+origin['payload_sha256']+'.json'
        and g.digest(held['payload'])==origin['payload_sha256']
        and values['payload']['outcome']==values['prior_result'], 'reconciliation_memory_custody')
    # Full historical validation, not an old permission. Native DATA admission
    # happens inside this validator before importing its complete predicates.
    from config.native_profile_loader import ensure_pilot_data_native
    ensure_pilot_data_native(root)
    source_bodies={sid:held['workspace/owner_documents/input/'+tasks['sources'][sid]['filename']]for sid in task['spec']['source_ids']}
    pilot_state.validate_memory_result_material(tasks,plan['task_id'],accepted,source_bodies,held['prior_result'])
    prior=tasks['tasks'][origin['prior_task_id']]
    matches=[ref for ref in prior['results']if ref['result_id']==origin['result_id']]
    g.require(len(matches)==1 and plan['refs']['prior_result']==dict(path='workspace/owner_documents/output/'+matches[0]['filename'],
        sha256=matches[0]['sha256'],size_bytes=len(held['prior_result'])),'reconciliation_prior_result_locator')
    return values,binding,selected


def _bodies(root,plan,raw,decision):
    from app.task_store import retained_failure_postimage
    base=prefix(plan);held=_inputs(root,plan,journal=(Path(root)/MARKER).exists())
    from .pilot_layout import task_store_version
    tasks=json.loads(held['tasks']);after=retained_failure_postimage(tasks,plan['task_id'],json.loads(held['output']),decision['approved_at'],version=task_store_version(root))
    decision_raw=g.canonical(decision);decision_ref=g.reference(base+'decision.json',decision_raw)
    ledger=json.loads(held['ledger']);common=dict(final_head=ledger['ledger_sha256'],counted=len(ledger['attempts']),active_attempt_id=None,automatic_retry=False)
    round_close=dict(schema=ROUND_CLOSE,grant_ref=plan['refs']['grant'],administrative_decision_ref=decision_ref,**common)
    operation_close=dict(schema=OP_CLOSE,operation_ref=plan['refs']['operation'],disposition='FAILED_OR_UNKNOWN',administrative_decision_ref=decision_ref,**common)
    task_raw=g.canonical(after);round_raw=g.canonical(round_close);op_raw=g.canonical(operation_close)
    ready=dict(schema='radik.pilot_memory_reconciliation_ready.v01',decision_ref=decision_ref,
        task_after_ref=g.reference(g.TASKS,task_raw),round_close_ref=g.reference(plan['refs']['grant']['path']+'.closed',round_raw),
        operation_close_ref=g.reference(plan['refs']['operation']['path']+'.closed',op_raw),active_removal_required=True)
    ready_raw=g.canonical(ready);ready_ref=g.reference(base+'ready.json',ready_raw)
    receipt=dict(schema='radik.pilot_memory_reconciliation_receipt.v01',status='ADMINISTRATIVELY_RECONCILED_FAILED_AFTER_ACCEPTANCE',
        decision_ref=decision_ref,ready_ref=ready_ref,original_failed_receipt_ref=plan['refs']['receipt'],
        original_grant_ref=plan['refs']['grant'],ledger_ref=plan['refs']['ledger'],result_ref=plan['refs']['output'],
        counted=len(ledger['attempts']),ordinary_success=False,live_session_restored=False,new_model_calls=0,automatic_retry=False)
    receipt_raw=g.canonical(receipt);marker=dict(schema='radik.pilot_memory_reconciliation_intent.v01',operation_id=plan['operation_id'],
        operation_ref=plan['refs']['operation'],decision_ref=decision_ref,plan_ref=g.reference(base+'plan.json',raw),
        ready_ref=ready_ref,receipt_ref=g.reference(base+'receipt.json',receipt_raw))
    return held,after,ready,receipt,marker,{base+'plan.json':raw,base+'decision.json':decision_raw,base+'task_after.json':task_raw,
        base+'round_close.json':round_raw,base+'operation_close.json':op_raw,
        **{_held_path(plan,ref):held[key]for key,ref in plan['refs'].items()},
        **{_held_path(plan,ref):held[ref['path']]for ref in plan['dependencies']}},ready_raw,receipt_raw


def _decision(root,plan,raw,build,admission):
    base=prefix(plan);path=base+'decision.json';old=None
    if(Path(root)/path).exists():_raw,old=_json(root,path)
    approved_at=int(time.time())if old is None else old.get('approved_at')
    g.require(type(approved_at)is int and 0<=approved_at<=int(time.time()),'reconciliation_administrative_clock')
    expected=dict(schema='radik.pilot_memory_reconciliation_decision.v01',installation_id=plan['installation_id'],
        operation_id=plan['operation_id'],task_id=plan['task_id'],root_anchor=plan['root_anchor'],plan_sha256=g.digest(raw),
        implementation_build_id=build.identity,plan_admission_ref=g.reference(base+'plan_review.json',admission),
        implementation_manifest_ref=g.reference(base+'source/BUILD.json',build.manifest_bytes),
        implementation_review_ref=g.reference(base+'source/REVIEW.json',build.review_bytes),
        actor_uid=os.getuid(),approved_at=approved_at,confirmation=confirmation(plan,raw),new_model_calls=0,
        original_grant_reissued=False,original_failure_preserved=True)
    g.require(old is None or old==expected,'reconciliation_existing_decision_changed')
    return expected


def confirmation(plan,raw):return 'RECONCILE '+plan['operation_id']+' '+g.digest(raw)


def _state(root,plan,held,after,ready,receipt,marker,*,completed_history=False):
    completed_history=completed_history or (Path(root)/marker['ready_ref']['path']).exists()and(Path(root)/marker['receipt_ref']['path']).exists()
    current_ledger=g.read(root,g.LEDGER)
    g.require(json.loads(current_ledger).get('active_attempt_id')is None or completed_history,'reconciliation_active_model_attempt')
    if not completed_history:g.require(current_ledger==held['ledger'],'reconciliation_ledger_changed')
    task_raw=g.read(root,g.TASKS);before=task_raw==held['tasks'];post=task_raw==g.canonical(after)
    g.require(before or post or completed_history,'reconciliation_task_state_changed')
    def exists(ref):
        if not(Path(root)/ref['path']).exists():return False
        g.checked_bytes(root,ref);return True
    rc,oc=exists(ready['round_close_ref']),exists(ready['operation_close_ref'])
    rr,receipt_exists=exists(marker['ready_ref']),exists(marker['receipt_ref'])
    active_path='state/normal_session_active.json';active=(g.read(root,active_path)if(Path(root)/active_path).exists()else None)
    if not completed_history:
        for key in COPIED-{'tasks','active','ledger'}:
            g.require(g.read(root,plan['refs'][key]['path'])==held[key],'reconciliation_current_head_changed')
        g.require((not rc or post)and(not oc or rc)and(not rr or oc)
            and(active==held['active']or active is None and rr)and(not receipt_exists or rr and active is None),
            'reconciliation_illegal_durable_order')
    elif active is not None:
        current_active=json.loads(active)
        g.require(current_active.get('operation_ref')!=plan['refs']['operation'], 'reconciliation_completed_active_restored')
    pending=Path(root)/(g.TASKS.rsplit('/',1)[0]+'/dynamic_tasks.pending')
    if pending.exists():
        g.require(before and g.read(root,str(pending.relative_to(root)))==g.canonical(after),
            'reconciliation_foreign_or_partial_pending')
    return dict(task_post=post,round_close=rc,operation_close=oc,ready=rr,active_present=active is not None,receipt=receipt_exists,
        complete=rc and oc and rr and receipt_exists and(active is None or json.loads(active).get('operation_ref')!=plan['refs']['operation']))


def _native_observer(root,build):
    from config.native_profile_loader import ensure_pilot_data_native
    ensure_pilot_data_native(root)
    from app import dynamic_native,memory,native_authority,pilot_state
    from app.pilot_observation import SourceObservation,ADMIN_PROFILE
    captured=[]
    def export(label,body):
        captured.append(body)
        return dict(storage='INLINE_DATA_OBSERVATION',body=body)
    selected=dict(manifest=dict(pins={'runtime/'+name:pin for name,pin in json.loads(build.manifest_bytes)['pins'].items()}))
    observer=SourceObservation(root,selected,export,profile=ADMIN_PROFILE)
    observer.reconciliation_records=captured
    return observer


def inspect_material(root,plan,raw,build,descriptor,admission,*,observer=None):
    _admitted(plan,raw,admission,build)
    g.recheck_build(build);installation.assert_administrative_lock(root,descriptor)
    current=layout.current(root);g.require(current is not None and current.mode=='MATERIAL_ADMIN','reconciliation_admin_layout')
    g.require(plan['implementation_build_id']==build.identity,'reconciliation_implementation_changed')
    # A non-null active provider marker refuses before any journal mutation,
    # even when the rest of that prospective negative DATA is malformed.
    ledger=json.loads(g.read(root,g.LEDGER));g.require(ledger.get('active_attempt_id')is None,'reconciliation_active_model_attempt')
    journal=(Path(root)/MARKER).exists();held=_inputs(root,plan,journal=journal)
    observer=observer or _native_observer(root,build)
    observer.observe('ENTRY')
    values,binding,selected=_original_case(root,plan,held)
    g.require(journal or selected['build_id']==LEGACY_BUILD,'reconciliation_original_build_changed')
    decision=_decision(root,plan,raw,build,admission)
    held,after,ready,receipt,marker,staged,ready_raw,receipt_raw=_bodies(root,plan,raw,decision)
    if journal:g.require(g.read(root,MARKER)==g.canonical(marker),'reconciliation_intent_changed')
    state=_state(root,plan,held,after,ready,receipt,marker)
    with _inspection(root,plan,descriptor):
        from app import pilot_state
        pilot_state.snapshot(root)
    sys.audit('radik.pilot_memory_reconciliation.observation','pilot_source_exit')
    observer.observe('EXIT');_admitted(plan,raw,admission,build);g.recheck_build(build)
    state=_state(root,plan,held,after,ready,receipt,marker)
    if not state['complete']:_current_inputs(root,plan,held)
    state=_state(root,plan,held,after,ready,receipt,marker)
    return dict(observer=observer,native_observations=observer.reconciliation_records,held=held,after=after,ready=ready,receipt=receipt,marker=marker,staged=staged,
        ready_raw=ready_raw,receipt_raw=receipt_raw,decision=decision,state=state)


def _exact_create(root,path,body):
    if(Path(root)/path).exists():g.require(g.read(root,path)==body,'reconciliation_existing_stage_conflict')
    else:g.exclusive(root,path,body)


def _progress(label):
    sys.audit('radik.pilot_memory_reconciliation.boundary',label)
    print(json.dumps(dict(status='RECONCILIATION_PROGRESS',phase=label)),flush=True)


def apply(root,plan,raw,build,descriptor,approval,admission):
    _admitted(plan,raw,admission,build)
    g.require(approval==confirmation(plan,raw),'reconciliation_confirmation_required')
    inspected=inspect_material(root,plan,raw,build,descriptor,admission)
    if inspected['state']['complete']:
        return dict(status='ALREADY_RECONCILED',receipt_ref=inspected['marker']['receipt_ref'],new_model_calls=0,mutations=0)
    # Every post-observation advance reacquires exact material and legal state;
    # the observer supplies no applicability proof or authorization flag.
    for path,body in inspected['staged'].items():_exact_create(root,path,body)
    _exact_create(root,prefix(plan)+'plan_review.json',admission)
    _exact_create(root,prefix(plan)+'source/BUILD.json',build.manifest_bytes)
    _exact_create(root,prefix(plan)+'source/REVIEW.json',build.review_bytes)
    inspected=inspect_material(root,plan,raw,build,descriptor,admission,observer=inspected['observer'])
    _exact_create(root,MARKER,g.canonical(inspected['marker']));_progress('INTENT_DURABLE')
    for phase in('TASK','ROUND_CLOSE','OPERATION_CLOSE','READY','ACTIVE_RELEASED','RECEIPT'):
        checked=inspect_material(root,plan,raw,build,descriptor,admission,observer=inspected['observer']);state=checked['state']
        if phase=='TASK'and not state['task_post']:
            pending=g.TASKS.rsplit('/',1)[0]+'/dynamic_tasks.pending';body=g.canonical(checked['after'])
            _exact_create(root,pending,body)
            # Recheck after potential audit hooks and immediately before replace.
            inspect_material(root,plan,raw,build,descriptor,admission,observer=inspected['observer'])
            with g._parent(root,g.TASKS)as(parent,leaf):
                g.require(g.read(root,g.TASKS)==checked['held']['tasks'],'reconciliation_task_changed_before_replace')
                # The last current-state read may invoke an audit reader. Hold
                # and bind the exact pending postimage after that boundary.
                pending_fd=os.open('dynamic_tasks.pending',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
                with os.fdopen(pending_fd,'rb')as stream:
                    before=os.fstat(stream.fileno());pending_raw=stream.read(len(body)+1);after=os.fstat(stream.fileno())
                    named=os.stat('dynamic_tasks.pending',dir_fd=parent,follow_symlinks=False)
                    stamp=lambda row:(row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns)
                    g.require(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_uid==os.getuid()
                        and pending_raw==body and stamp(before)==stamp(after)==stamp(named),
                        'reconciliation_pending_postimage_changed')
                    # No application callback lies between this final identity
                    # check and the same-directory atomic replacement.
                    os.replace('dynamic_tasks.pending',leaf,src_dir_fd=parent,dst_dir_fd=parent);os.fsync(parent)
        elif phase=='ROUND_CLOSE':_exact_create(root,checked['ready']['round_close_ref']['path'],g.canonical(json.loads(checked['staged'][prefix(plan)+'round_close.json'])))
        elif phase=='OPERATION_CLOSE':_exact_create(root,checked['ready']['operation_close_ref']['path'],checked['staged'][prefix(plan)+'operation_close.json'])
        elif phase=='READY':_exact_create(root,checked['marker']['ready_ref']['path'],checked['ready_raw'])
        elif phase=='ACTIVE_RELEASED'and state['active_present']:
            g.require(g.read(root,'state/normal_session_active.json')==checked['held']['active'],'reconciliation_foreign_active')
            with g._parent(root,'state/normal_session_active.json')as(parent,leaf):os.unlink(leaf,dir_fd=parent);os.fsync(parent)
        elif phase=='RECEIPT':_exact_create(root,checked['marker']['receipt_ref']['path'],checked['receipt_raw'])
        _progress(phase+'_DURABLE')
    final=inspect_material(root,plan,raw,build,descriptor,admission,observer=inspected['observer'])
    g.require(final['state']['complete'],'reconciliation_completion_unconfirmed')
    return dict(status='ADMINISTRATIVELY_RECONCILED_FAILED_AFTER_ACCEPTANCE',receipt_ref=final['marker']['receipt_ref'],
        original_failure_preserved=True,new_model_calls=0,build_approval_required=True,
        native_observations=final['native_observations'])


def history_material(root,ledger,tasks,selected):
    if not(Path(root)/MARKER).exists():return None
    _raw,marker=_json(root,MARKER);raw=g.checked_bytes(root,marker['plan_ref']);plan=validate_plan_shape(json.loads(raw))
    g.require(marker['operation_id']==plan['operation_id']and marker['operation_ref']==plan['refs']['operation'],'reconciliation_history_identity')
    decision=json.loads(g.checked_bytes(root,marker['decision_ref']))
    g.require(decision['plan_sha256']==g.digest(raw)and decision['confirmation']==confirmation(plan,raw)
        and decision['root_anchor']==plan['root_anchor']and decision['installation_id']==selected['layout'].installation_id,
        'reconciliation_history_decision')
    manifest_raw=g.checked_bytes(root,decision['implementation_manifest_ref'])
    review_raw=g.checked_bytes(root,decision['implementation_review_ref'])
    review=json.loads(review_raw);manifest=json.loads(manifest_raw)
    g._validate_build_material(manifest,review,review['manifest_ref'],review['reviewer'])
    g.require(g.digest(manifest_raw)==plan['implementation_build_id'],'reconciliation_history_implementation')
    admission=g.checked_bytes(root,decision['plan_admission_ref']);admitted=json.loads(admission)
    g.require(decision['plan_admission_ref']['path']==prefix(plan)+'plan_review.json'
        and admitted.get('reviewer')==review['reviewer']
        and admitted.get('status')=='ACCEPTED_EXACT_MEMORY_RECONCILIATION_PLAN'
        and admitted.get('plan_sha256')==g.digest(raw)
        and admitted.get('implementation_build_id')==plan['implementation_build_id'],'reconciliation_history_plan_admission')
    before=json.loads(_inputs(root,plan,journal=True)['tasks'])
    g.require(type(decision.get('approved_at'))is int and decision['approved_at']>=before['tasks'][plan['task_id']]['history'][-1]['at'],
        'reconciliation_history_administrative_time')
    expected_decision=dict(schema='radik.pilot_memory_reconciliation_decision.v01',installation_id=plan['installation_id'],
        operation_id=plan['operation_id'],task_id=plan['task_id'],root_anchor=plan['root_anchor'],plan_sha256=g.digest(raw),
        implementation_build_id=plan['implementation_build_id'],plan_admission_ref=g.reference(prefix(plan)+'plan_review.json',admission),
        implementation_manifest_ref=g.reference(prefix(plan)+'source/BUILD.json',manifest_raw),
        implementation_review_ref=g.reference(prefix(plan)+'source/REVIEW.json',review_raw),actor_uid=plan['root_anchor']['uid'],
        approved_at=decision['approved_at'],confirmation=confirmation(plan,raw),new_model_calls=0,
        original_grant_reissued=False,original_failure_preserved=True)
    g.require(decision==expected_decision,'reconciliation_history_decision_shape')
    held,after,ready,receipt,expected,staged,ready_raw,receipt_raw=_bodies(root,plan,raw,decision)
    _original_case(root,plan,held,historical=True)
    g.require(marker==expected,'reconciliation_history_intent')
    pending=_view(root,plan['operation_id'])
    if not pending:require_normal_entry(root)
    # Rebuild the exact old ledger prefix. Later lawful operations are not
    # permission to mutate or refund the retained historical requests.
    old=json.loads(held['ledger']);prior=dict(ledger,attempts=ledger['attempts'][:len(old['attempts'])],active_attempt_id=None)
    prior['ledger_sha256']=g.digest({k:v for k,v in prior.items()if k!='ledger_sha256'})
    g.require(g.canonical(prior)==held['ledger'],'reconciliation_historical_ledger_prefix')
    before=json.loads(held['tasks']);target=plan['task_id'];expected_row=after['tasks'][target];actual=tasks['tasks'][target]
    if actual['history'][:len(expected_row['history'])]==expected_row['history']:
        g.require(actual['results'][:1]==expected_row['results']and actual['spec']==expected_row['spec'], 'reconciliation_retained_result_changed')
        from app import pilot_state
        sources={sid:held['workspace/owner_documents/input/'+before['sources'][sid]['filename']]for sid in before['tasks'][target]['spec']['source_ids']}
        pilot_state.validate_memory_result_material(tasks,target,json.loads(held['output']),sources,held['prior_result'])
    else:g.require(pending and g.canonical(tasks)==held['tasks'],'reconciliation_history_postimage_missing')
    return dict(plan=plan,decision_ref=marker['decision_ref'],round_close=json.loads(staged[prefix(plan)+'round_close.json']),
        operation_close=json.loads(staged[prefix(plan)+'operation_close.json']))
