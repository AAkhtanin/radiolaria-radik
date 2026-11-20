"""Explicit bounded post-close diagnostic snapshot; never credentials or retry.

This is a selected diagnostic capture, not a claim of complete archival replay.
Full managed task evidence is retained per selected operation. Installation
history and unrelated past task bodies are not recursively duplicated.
"""
import io
import json
import os
from pathlib import Path
import stat
import tarfile
import time
import uuid

from config import pilot_genesis as g, pilot_layout

MAX_BYTES=256*1024*1024
PUBLIC=('state/','review/pilot_sessions/','review/pilot_installation/','review/pilot_start_failures/',
    'review/pilot_child_failures/','review/pilot_reconciliation/',
    'review/direct_plan_passage/transport_observations/','workspace/owner_documents/')


def collect(project,*,operation_id=None,start_failure_id=None):
    from app import pilot_state
    layout=pilot_layout.current(project)
    g.require(layout is not None and layout.mode=='MATERIAL_ADMIN','pilot_collector_readonly_scope')
    selected,ledger,tasks=pilot_state.snapshot(project)
    g.require(operation_id is None or start_failure_id is None,'pilot_collector_one_selection')
    index=(pilot_state._json(project,pilot_state.OPERATIONS)[1] if (Path(project)/pilot_state.OPERATIONS).exists()
        else dict(schema='radik.pilot_operation_index.v01',operations=[]))
    operation_ref=None
    if start_failure_id is None and index['operations']:
        if operation_id is None:operation_ref=index['operations'][-1]
        else:
            choices=[ref for ref in index['operations']
                if pilot_state.reference(project,ref)['owner_operation_id']==operation_id]
            g.require(len(choices)==1,'pilot_collector_unknown_operation')
            operation_ref=choices[0]
    else:g.require(operation_id is None,'pilot_collector_unknown_operation')
    operation=None if operation_ref is None else pilot_state.reference(project,operation_ref)
    session=(None if operation is None else 'review/pilot_sessions/'+operation['owner_operation_id'].replace('-',''))
    bodies={};missing=[];total=0

    def add(name,*,optional=False):
        nonlocal total
        g._parts(name)
        g.require(name.startswith(PUBLIC),'pilot_collector_reference_scope')
        if name in bodies:return
        try:raw=pilot_layout.read(project,name,cap=64*1024*1024)
        except FileNotFoundError:
            if not optional:raise
            missing.append(dict(path=name,status='MISSING'));return
        total+=len(raw);g.require(total<=MAX_BYTES and len(bodies)<4096,'pilot_collector_resource_bound')
        bodies[name]=raw

    def folder(name,depth=0):
        g._parts(name)
        g.require(depth<=16,'pilot_collector_depth')
        path=Path(project)/name
        if not path.exists():missing.append(dict(path=name,status='MISSING_DIRECTORY'));return
        g.require(not path.is_symlink() and path.resolve(strict=True).is_relative_to(project),
            'pilot_collector_directory_scope')
        for child in sorted(path.iterdir()):
            info=child.lstat();relative=str(child.relative_to(project))
            g.require(not stat.S_ISLNK(info.st_mode),'pilot_collector_symlink')
            if stat.S_ISDIR(info.st_mode):folder(relative,depth+1)
            else:
                g.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'pilot_collector_file_kind')
                add(relative)

    def add_ref(reference):
        g.require(type(reference) is dict and set(reference)=={'path','sha256','size_bytes'},
            'pilot_collector_typed_reference')
        add(reference['path'])
        g.require(g.reference(reference['path'],bodies[reference['path']])==reference,
            'pilot_collector_reference_changed')

    for name in (g.GENESIS,g.POLICY,pilot_state.OPERATIONS,pilot_state.INDEX,g.LEDGER,g.TASKS,
                 'state/pilot_installation_index.json'):
        add(name,optional=True)
    add_ref(selected['policy_ref'])
    if selected['installation_decision_ref'] is not None:add_ref(selected['installation_decision_ref'])
    if operation is not None:
        add_ref(operation_ref);add_ref(operation['input_scope_ref'])
        add(operation_ref['path']+'.started',optional=True);add(operation_ref['path']+'.closed',optional=True)
        folder(session)
        from config import pilot_reconciliation
        if (Path(project)/pilot_reconciliation.MARKER).exists():
            _raw, admin = pilot_state._json(project,pilot_reconciliation.MARKER)
            if admin['operation_ref'] == operation_ref:
                add(pilot_reconciliation.MARKER)
                folder(pilot_reconciliation.BASE+operation['owner_operation_id'].replace('-',''))
    else:
        failure_root=Path(project)/'review/pilot_start_failures'
        if start_failure_id is not None:
            g.require(type(start_failure_id) is str and str(uuid.UUID(start_failure_id))==start_failure_id,
                'pilot_collector_failure_identity')
            failures=[start_failure_id]
        else:
            try:
                with g._parent(project,'review/pilot_start_failures/_selection') as (parent,_leaf):
                    failures=sorted(os.listdir(parent))
            except FileNotFoundError:failures=[]
            g.require(0<len(failures)<=64,'pilot_collector_pre_session_selection_bound')
            for name in failures:
                g.require(str(uuid.UUID(name))==name,'pilot_collector_failure_identity')
        for identity in failures:
            prefix='review/pilot_start_failures/'+identity
            add(prefix+'/first_failure.json');add(prefix+'/secondary_failures.json',optional=True)
    related=[]
    for task_id,row in tasks['tasks'].items():
        if operation_ref is not None and any(event.get('operation_round',{}).get('normal_round_scope',{}).get('operation_ref')==operation_ref
            for event in row['history']):related.append(task_id)
    for task_id in related:
        row=tasks['tasks'][task_id]
        folder('workspace/owner_documents/review/task_evidence/'+g.digest(task_id))
        for ref in row['results']:
            name='workspace/owner_documents/output/'+ref['filename'];add(name)
            g.require(g.digest(bodies[name])==ref['sha256'],'pilot_collector_result_changed')
        if row['spec'] is not None:
            for source in row['spec']['source_ids']:
                add('workspace/owner_documents/input/'+tasks['sources'][source]['filename'])
        for event in row['history']:
            proof=event.get('operation_round',{}).get('normal_round_scope')
            if proof is not None and proof.get('operation_ref')==operation_ref:
                add(proof['grant_ref']['path']);add(proof['grant_ref']['path']+'.closed',optional=True)
    transport=set()
    for name,raw in tuple(bodies.items()):
        if session is None or not name.startswith(session+'/child_evidence/') or not name.endswith('.json'):continue
        wrapper=json.loads(raw);value=wrapper.get('body',{})
        if value.get('schema')=='radik.mac_pilot.transport_scope.v01':
            directory=value['observation_directory']
            g.require(directory.startswith('review/direct_plan_passage/transport_observations/')
                and directory.rsplit('/',1)[-1].isdigit(),'pilot_collector_transport_scope')
            transport.add(directory)
    for name in transport:folder(name)
    capture=dict(schema='radik.mac_pilot.diagnostics.v01',operation_ref=operation_ref,
        installation_id=selected['layout'].installation_id,source_build_id=selected['build_id'],
        captured_at=int(time.time()),captured_count=len(bodies),captured_bytes=total,
        missing=missing,related_tasks=related,credential_files_included=False,
        scope=('PRE_SESSION_FAILURE_SELECTION_NOT_FULL_ARCHIVAL_REPLAY' if operation is None else
            'SELECTED_OPERATION_LOGS_STATE_AND_MANAGED_TASK_EVIDENCE_NOT_FULL_ARCHIVAL_REPLAY'),
        automatic_retry=False,production_model_or_effect_executed=False)
    manifest=dict(schema='radik.mac_pilot.diagnostics_manifest.v01',files={name:dict(
        sha256=g.digest(raw),size_bytes=len(raw)) for name,raw in sorted(bodies.items())})
    capture_raw,manifest_raw=g.canonical(capture),g.canonical(manifest)
    output='review/pilot_diagnostics/'+str(uuid.uuid4())+'/diagnostics.tar.gz'
    with g._parent(project,output,create=True) as (parent,leaf):
        fd=os.open(leaf,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600,dir_fd=parent)
        with os.fdopen(fd,'wb') as stream:
            with tarfile.open(fileobj=stream,mode='w:gz') as archive:
                for name,raw in [('CAPTURE.json',capture_raw),('MANIFEST.json',manifest_raw),
                                 *[('files/'+name,raw) for name,raw in sorted(bodies.items())]]:
                    info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.mtime=0
                    archive.addfile(info,io.BytesIO(raw))
            stream.flush();os.fsync(stream.fileno())
        os.fsync(parent)
    raw=g.read(project,output,MAX_BYTES+16*1024*1024)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        members=archive.getmembers()
        names=[member.name for member in members]
        payload={'CAPTURE.json':capture_raw,'MANIFEST.json':manifest_raw,
                 **{'files/'+name:body for name,body in bodies.items()}}
        g.require(len(names)==len(set(names))==len(payload) and set(names)==set(payload),
            'pilot_collector_archive_members')
        for member in members:
            g.require(member.isfile() and archive.extractfile(member).read()==payload[member.name],
                'pilot_collector_archive_readback')
    return dict(path=str(Path(project)/output),sha256=g.digest(raw),size_bytes=len(raw),capture=capture)
