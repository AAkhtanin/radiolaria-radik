"""Bounded LocalDRS records for previously completed synthetic Station measurements."""
from pathlib import Path
import json
import tempfile
from config import pilot_genesis as g
from hedgehog.drs import LocalDRS
from .contracts import digest,require
from .pilot_station_evidence import read_witness

HOME='state/station_work_memory'
FORMAT='radik.station.drs_contribution.v02'


def key(shift,kind,readings):
    return digest([FORMAT,shift,kind,readings])


def path_for(identifier):
    require(len(identifier)==64 and all(c in '0123456789abcdef' for c in identifier),'station_memory_name')
    return HOME+'/work/'+identifier+'.json'


def check_origin(project,record,shift,kind,reads,reader):
    identifier=key(shift,kind,reads)
    require(record['record_id']==identifier and record['type']==FORMAT and record['layer']=='work'
            and record['status']=='CHECKED_HISTORICAL_DATA' and record['domain']=='RADIK_SYNTHETIC_STATION',
            'station_memory_record_type')
    p=record['provenance']; tasks=json.loads(reader(g.TASKS))
    task=tasks['tasks'][p['task']]
    ref=next((r for r in task['results'] if r['sha256']==p['result_sha256']),None)
    require(task['status']=='COMPLETED' and ref is not None and Path(ref['filename']).name==ref['filename'],
            'station_memory_unaccepted_origin')
    raw=reader('workspace/owner_documents/output/'+ref['filename'])
    require(digest(raw)==ref['sha256'],'station_memory_result_bytes')
    outcome=json.loads(raw)
    require(outcome['result_id']==ref['result_id'] and outcome['proof_ref']==p['witness']
            and outcome['task_id']==p['task'] and outcome['station']['shift']==shift,'station_memory_result_origin')
    witness=read_witness(p['witness'],reader)
    leaf=witness['tree']['nodes'][p['cell']]
    require(leaf['operation']==kind and leaf['value']['readings']==reads and leaf.get('memory') is None
            and record['content']==dict(value=leaf['value'],return_id=leaf['return_id'],result_id=leaf['result']['result_id'])
            and leaf['material']['selected']==digest(reads) and record['time_envelope']=={
                'accepted_at':outcome['accepted_at'],'valid_to':outcome['valid_to']}, 'station_memory_work_join')
    return record['content']


def lookup(project,shift,kind,reads,now):
    identifier=key(shift,kind,reads);name=path_for(identifier)
    reader=lambda p:g.read(project,p)
    try:
        raw=reader(name)
    except FileNotFoundError:
        return None
    exact=json.loads(raw)
    require(LocalDRS(project/HOME).read_record('work',identifier)==exact,'station_memory_readback')
    content=check_origin(project,exact,shift,kind,reads,reader)
    if not exact['time_envelope']['accepted_at']<=now<exact['time_envelope']['valid_to']:
        return None
    return dict(record_id=identifier,record_sha256=digest(raw),provenance=exact['provenance'],
                prior_return=content['return_id'],prior_result=content['result_id'],value=content['value'],
                evaluated_at=now,valid_to=exact['time_envelope']['valid_to'])


def remember(project,outcome):
    from config import pilot_layout
    read=lambda n:pilot_layout.read(project,n)
    proof=read_witness(outcome['proof_ref'],read)
    task=json.loads(read(g.TASKS))['tasks'][outcome['task_id']]
    require(task['status']=='COMPLETED' and task['results'][-1]['result_id']==outcome['result_id'],'station_memory_after_completion')
    shift=outcome['station']['shift']
    for n in proof['tree']['nodes'].values():
        if not n['parent'] or n.get('memory') is not None:
            continue
        v=n['value'];kind=n['operation'];reads=v['readings'];identifier=key(shift,kind,reads)
        record=dict(record_id=identifier,layer='work',type=FORMAT,domain='RADIK_SYNTHETIC_STATION',
             status='CHECKED_HISTORICAL_DATA',content=dict(value=v,return_id=n['return_id'],result_id=n['result']['result_id']),
             time_envelope=dict(accepted_at=outcome['accepted_at'],valid_to=outcome['valid_to']),
             provenance=dict(task=outcome['task_id'],result_sha256=task['results'][-1]['sha256'],witness=outcome['proof_ref'],cell=n['cell']))
        check_origin(project,record,shift,kind,reads,read)
        path=path_for(identifier)
        commit_record(project,path,record)
        actual=LocalDRS(project/HOME).read_record('work',identifier)
        require(actual==json.loads(read(path)),'station_memory_committed_readback')
        check_origin(project,actual,shift,kind,reads,read)


def commit_record(project,path,record):
    """Stage through the native LocalDRS and publish only by exclusive creation."""
    identifier=record['record_id']
    staging=Path(tempfile.mkdtemp(dir=project/'state'))
    staged_file=staging/'work'/(identifier+'.json')
    try:
        drs=LocalDRS(staging); written=drs.write_record(record)
        require(written==staged_file,'station_memory_staging_path')
        require(drs.read_record('work',identifier)==record,'station_memory_staged_readback')
        try:
            g.exclusive(project,path,written.read_bytes())
        except FileExistsError:
            pass
    finally:
        # The native writer has exactly one known layer and one record here.
        # Remove those owned entries without a recursive descriptor-relative walk.
        staged_file.unlink(missing_ok=True)
        if staged_file.parent.exists():
            staged_file.parent.rmdir()
        staging.rmdir()


DIAGNOSTIC_HOME='state/station_diagnostic_memory'


def diagnostic_path(identifier):
    return path_for(identifier).replace(HOME+'/',DIAGNOSTIC_HOME+'/',1)


def read_diagnostic(project,ref,expected):
    identifier=expected['record_id']
    require(ref['path']==diagnostic_path(identifier),'station_diagnostic_locator')
    actual=json.loads(g.checked_bytes(project,ref))
    require(actual==expected==LocalDRS(project/DIAGNOSTIC_HOME).read_record('work',identifier),
            'station_diagnostic_readback')
    return actual


def write_diagnostic(project,record):
    path=diagnostic_path(record['record_id'])
    commit_record(project,path,record)
    ref=g.reference(path,g.read(project,path))
    read_diagnostic(project,ref,record)
    return ref
