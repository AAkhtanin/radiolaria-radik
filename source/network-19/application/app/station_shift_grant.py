"""Explicit, operation-bound shift consent and single-dispatch ownership in the station journal."""
from contextlib import contextmanager
import json
import re
import time
import uuid

from config import pilot_genesis as g
from .contracts import digest, require
from . import pilot_station_queue as queue

WORD = 'AUTHORIZE STATION SHIFT'
CELL_LIMITS=(7,21,2,5,3)
EXHIBITION_V1='radik.station.exhibition_shift.v01'
EXHIBITION_V2='radik.station.exhibition_shift.v02'
EXHIBITION_VERSIONS=(EXHIBITION_V1, EXHIBITION_V2)


def native_limits():
    return dict(zip(('cells','cumulative_cells','depth','width','parallelism'),CELL_LIMITS,strict=True))


def tables(db):
    db.execute('''CREATE TABLE IF NOT EXISTS shift_consents(
        id TEXT PRIMARY KEY, shift TEXT NOT NULL, operation TEXT UNIQUE NOT NULL,
        body TEXT NOT NULL, stopped INTEGER)''')
    db.execute('''CREATE TABLE IF NOT EXISTS shift_cells(
        cell TEXT PRIMARY KEY, lineage TEXT NOT NULL, request TEXT NOT NULL, grant_id TEXT NOT NULL,
        state TEXT NOT NULL, return_id TEXT)''')
    db.execute('''CREATE TABLE IF NOT EXISTS shift_deliveries(
        identity TEXT PRIMARY KEY REFERENCES requests(identity), grant_id TEXT NOT NULL REFERENCES shift_consents(id))''')


def facts(project):
    from .pilot_state import ACTIVE
    active = json.loads(g.read(project, ACTIVE))
    ref = active['operation_ref']
    op = g.checked_json(project, ref)
    require(not (project/(ref['path']+'.closed')).exists(), 'station_shift_closed_operation')
    policy = g.checked_json(project,op['policy_ref'])
    ledger = json.loads(g.read(project,g.LEDGER))
    now = int(time.time())
    require(policy['approved_at']<=now<policy['expires_at'], 'station_shift_policy_expired')
    return op,ref,policy,ledger


MOCK_ACTIONS = ('obtain_measurement','inspection_ticket','notify_desk','pause_transfer','monitor')


def create(db, project, shift, approval, cap, *, mock=False, continue_after_unknown=None):
    tables(db)
    require(approval==WORD and str(uuid.UUID(shift))==shift and type(cap) is int and cap>0,'station_shift_owner_consent')
    with db:
        db.execute('BEGIN IMMEDIATE')
        op,ref,policy,ledger=facts(project)
        require(db.execute('SELECT 1 FROM observations WHERE shift=? LIMIT 1',(shift,)).fetchone(), 'station_shift_no_window')
        require(type(mock) is bool and (not mock or g.exhibition_policy(policy)), 'station_mock_grant_profile')
        require(continue_after_unknown is None or (type(continue_after_unknown) is bool and g.exhibition_policy(policy)),
                'station_shift_uncertain_delivery_choice')
        spent=len(ledger['attempts'])
        available=min(policy['max_cumulative_attempts']-spent,op['counted']+op['max_model_attempts']-spent)
        require(3<=cap<=available and ledger['active_attempt_id'] is None, 'station_shift_capacity')
        grant=dict(version='radik.station.exhibition_shift.v01' if g.exhibition_policy(policy) else 'radik.station.owner_shift_grant.v02',id=str(uuid.uuid4()),shift=shift,scope=queue.SCOPE,
                   operation=op['owner_operation_id'],operation_ref=ref,policy_ref=op['policy_ref'],build=op['build_id'],
                   counted=spent,cap=cap,native=native_limits(),expires=policy['expires_at'],owner_choice=approval,effects=list(MOCK_ACTIONS) if mock else 0,concurrency=1)
        if continue_after_unknown is not None:
            grant.update(version=EXHIBITION_V2,continue_after_unknown=continue_after_unknown)
        require(not db.execute('SELECT 1 FROM shift_consents WHERE operation=?',(grant['operation'],)).fetchone(),
                'station_shift_already_used')
        db.execute('INSERT INTO shift_consents VALUES(?,?,?,?,NULL)',
                   (grant['id'],shift,grant['operation'],json.dumps(grant,sort_keys=True)))
    return grant


def get(db,grant_id):
    row=db.execute('SELECT body,stopped FROM shift_consents WHERE id=?',(grant_id,)).fetchone()
    require(row is not None,'station_shift_missing_grant')
    return json.loads(row[0]),row[1]


def stop(db, grant_id):
    with db:
        db.execute('BEGIN IMMEDIATE')
        grant,_=get(db,grant_id)
        db.execute('UPDATE shift_consents SET stopped=COALESCE(stopped,?) WHERE id=?',(int(time.time()),grant_id))
    return grant


def binding(grant):
    return dict(id=grant['id'],sha256=digest(grant))


def current(db,project,expected,*,identity=None,task=None,reserved=False):
    require(type(expected) is dict and set(expected)=={'id','sha256'},'station_shift_grant_binding')
    grant_id=expected['id']
    grant,stopped=get(db,grant_id)
    added={'continue_after_unknown'} if grant.get('version')==EXHIBITION_V2 else set()
    require((set(grant)-added)=={'version','id','shift','scope','operation','operation_ref','policy_ref','build',
                         'counted','cap','native','expires','owner_choice','effects','concurrency'}
            and (not added or type(grant.get('continue_after_unknown')) is bool)
            and grant['id']==grant_id and binding(grant)==expected and grant['owner_choice']==WORD
            and grant['version'] in ('radik.station.owner_shift_grant.v02',*EXHIBITION_VERSIONS) and grant['scope']==queue.SCOPE
            and grant['native']==native_limits() and (grant['effects']==0 or (grant['version'] in EXHIBITION_VERSIONS and grant['effects']==list(MOCK_ACTIONS))) and grant['concurrency']==1 and type(grant['cap']) is int
            and grant['cap']>=3,'station_shift_grant_bytes_changed')
    op,ref,policy,ledger=facts(project)
    spent=len(ledger['attempts'])
    require((grant['version'] in EXHIBITION_VERSIONS)==g.exhibition_policy(policy) and stopped is None and int(time.time())<grant['expires']==policy['expires_at']
            and grant['operation_ref']==ref and grant['operation']==op['owner_operation_id']
            and grant['build']==op['build_id'] and grant['policy_ref']==op['policy_ref']
            and grant['counted']<=spent<=grant['counted']+grant['cap'], 'station_shift_not_current')
    if identity is not None:
        row=db.execute('SELECT r.shift,d.grant_id,c.task,c.operation FROM requests r JOIN shift_deliveries d USING(identity) '
                       'LEFT JOIN claims c USING(identity) WHERE r.identity=?',(identity,)).fetchone()
        require(row is not None and row[:2]==(grant['shift'],grant_id) and
                (task is None or row[2:]==(task,grant['operation'])), 'station_shift_delivery_binding')
    if reserved:
        require(task is not None and ledger['attempts'] and ledger['active_attempt_id']==ledger['attempts'][-1]['attempt_id']
                and ledger['attempts'][-1]['outcome']=='PENDING' and ledger['attempts'][-1]['round_binding']['task_id']==task,
                'station_shift_current_reservation')
    return grant,ledger


def claim_next(db,project,expected,*,include_request=False):
    grant_id=expected['id']
    with db:
        db.execute('BEGIN IMMEDIATE')
        grant,ledger=current(db,project,expected)
        remaining=grant['cap']+grant['counted']-len(ledger['attempts'])
        if remaining<3 or ledger['active_attempt_id'] is not None:
            return None
        from .station_shift_checkpoint import blocked
        if blocked(db,grant_id):
            return None
        # A correction or visitor question about the same frozen window is related work.
        # Keep those rows in the journal for owner review and select the next independent window.
        uncertain_tasks=[a['round_binding']['task_id'] for a in ledger['attempts']
                         if a['outcome']=='UNKNOWN'] if grant['version']==EXHIBITION_V2 else []
        independence=''
        if uncertain_tasks:
            placeholders=','.join('?' for _ in uncertain_tasks)
            independence=("AND NOT EXISTS(SELECT 1 FROM claims old_claim JOIN requests old USING(identity) "
                          "WHERE old.shift=r.shift AND old.scope=r.scope AND old.window=r.window "
                          "AND old_claim.task IN ("+placeholders+")) ")
        item=db.execute("SELECT r.identity FROM requests r LEFT JOIN claims c USING(identity) "
                        "LEFT JOIN shift_deliveries d USING(identity) WHERE r.shift=? AND r.scope=? "
                        "AND c.identity IS NULL AND d.identity IS NULL "+independence+"ORDER BY r.sequence LIMIT 1",
                        (grant['shift'],queue.SCOPE,*uncertain_tasks)).fetchone()
        if item:
            db.execute('INSERT INTO shift_deliveries VALUES(?,?)',(item[0],grant_id))
            # Read the frozen material before committing the delivery reservation.
            return queue.get(db,item[0]) if include_request else item[0]
    return None


def cell_context(db,project,expected,request,task):
    grant,_=current(db,project,expected,identity=request['identity'],task=task)
    lineage=digest([request['shift'],request['window'],request['identity'] if request['kind']=='MANUAL' else 'AUTOMATIC'])
    previous=db.execute('SELECT COUNT(*) FROM shift_cells WHERE lineage=?',(lineage,)).fetchone()[0]
    return lineage,previous,grant['native']


def charge_cell(db,project,expected,request,task,cell):
    with db:
        db.execute('BEGIN IMMEDIATE')
        lineage,previous,limits=cell_context(db,project,expected,request,task)
        count=db.execute('SELECT COUNT(*) FROM shift_cells WHERE request=?',(request['identity'],)).fetchone()[0]
        require(count<limits['cells'] and previous<limits['cumulative_cells'],'station_native_budget_exhausted')
        db.execute('INSERT INTO shift_cells VALUES(?,?,?,?,?,NULL)',(cell,lineage,request['identity'],expected['id'],'RESERVED'))


def finish_cell(db,cell,returned):
    with db:
        changed=db.execute("UPDATE shift_cells SET state='RETURNED',return_id=? WHERE cell=? AND state='RESERVED'",(returned,cell))
        require(changed.rowcount==1,'station_cell_settlement')


@contextmanager
def before_send(project,task,expected):
    """Serialize Stop against the socket write. Never hold this transaction during the response wait."""
    with queue.opened(project) as db:
        with db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT d.identity,d.grant_id FROM shift_deliveries d JOIN claims c USING(identity) '
                           'WHERE c.task=?',(task,)).fetchone()
            require(row is not None and row[1]==expected['id'],'station_shift_no_dispatch_grant')
            _, ledger = current(db,project,expected,identity=row[0],task=task,reserved=True)
            yield ledger['attempts'][-1]
