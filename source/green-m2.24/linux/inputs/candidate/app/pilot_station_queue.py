"""Atomic observation/request records. This queue issues no execution rights."""
from dataclasses import dataclass
from hashlib import sha256
import json
from contextlib import closing, contextmanager
from pathlib import Path
import os
import re
import sqlite3
import stat
import time
import uuid


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def key(value):
    return sha256(canonical(value).encode()).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


@dataclass(frozen=True)
class FinalObservation:
    shift: str
    scope: str
    window: str
    ordinal: int
    revision: int
    findings: tuple[tuple[str, str], ...]
    capture_sha256: str
    amendment_dependency: str | None = None
    amendment_reason: str | None = None


def _validate(row):
    require(type(row) is FinalObservation and all(type(value) is str and 0 < len(value) <= 128
        and value.isprintable() for value in (row.shift, row.scope, row.window)), 'observation_identity')
    require(type(row.ordinal) is int and row.ordinal > 0 and type(row.revision) is int and row.revision >= 1,
        'observation_number')
    require(type(row.capture_sha256) is str and len(row.capture_sha256) == 64
        and all(char in '0123456789abcdef' for char in row.capture_sha256), 'observation_capture')
    require(type(row.findings) is tuple and all(type(pair) is tuple and len(pair) == 2
        and type(pair[0]) is str and 0 < len(pair[0]) <= 64 and pair[0].isprintable()
        and pair[1] in ('PRESENT', 'CLEAR', 'UNKNOWN') for pair in row.findings)
        and tuple(sorted(dict(row.findings).items())) == row.findings, 'observation_findings')
    require((row.amendment_dependency is None) == (row.amendment_reason is None)
        and (row.amendment_reason is None or row.amendment_reason in
             ('CALIBRATION_AMENDED', 'USED_SOURCE_CHANGED', 'INDEPENDENCE_LOST')),
        'observation_amendment_type')


def initialize(connection):
    connection.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS observations (
          shift TEXT NOT NULL, scope TEXT NOT NULL, window TEXT NOT NULL,
          ordinal INTEGER NOT NULL, revision INTEGER NOT NULL, body TEXT NOT NULL,
          PRIMARY KEY (shift, scope, window, revision),
          UNIQUE (shift, scope, ordinal, revision)
        );
        CREATE TABLE IF NOT EXISTS captures (
          shift TEXT NOT NULL, scope TEXT NOT NULL, window TEXT NOT NULL,
          revision INTEGER NOT NULL, exact_bytes BLOB NOT NULL,
          PRIMARY KEY (shift, scope, window, revision),
          FOREIGN KEY (shift, scope, window, revision) REFERENCES observations(shift, scope, window, revision)
        );
        CREATE TABLE IF NOT EXISTS requests (
          sequence INTEGER PRIMARY KEY, identity TEXT NOT NULL UNIQUE,
          shift TEXT NOT NULL, scope TEXT NOT NULL, window TEXT NOT NULL,
          revision INTEGER NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL,
          FOREIGN KEY (shift, scope, window, revision) REFERENCES observations(shift, scope, window, revision)
        );
        CREATE TABLE IF NOT EXISTS station_recoveries (
          shift TEXT, scope TEXT, window TEXT, revision INTEGER, request TEXT UNIQUE NOT NULL, body TEXT NOT NULL,
          PRIMARY KEY(shift,scope,window,revision), FOREIGN KEY(request) REFERENCES requests(identity),
          FOREIGN KEY(shift,scope,window,revision) REFERENCES captures(shift,scope,window,revision)
        );
    """)


def _request(connection, *, identity_material, row, kind, details):
    identity = key(identity_material)
    body = canonical(details)
    existing = connection.execute('SELECT body, window, revision FROM requests WHERE identity=?',
        (identity,)).fetchone()
    require(existing is None or existing == (body, row.window, row.revision), 'request_rebound')
    if existing is None:
        connection.execute('INSERT INTO requests(identity,shift,scope,window,revision,kind,body) VALUES (?,?,?,?,?,?,?)',
            (identity, row.shift, row.scope, row.window, row.revision, kind, body))
    return identity


def _changes(previous, current):
    if previous is None:
        return []
    before, after = dict(previous), dict(current)
    changes = []
    for name in sorted(before.keys() | after.keys()):
        prior, next_state = before.get(name, 'UNKNOWN'), after.get(name, 'UNKNOWN')
        if prior == next_state:
            continue
        if next_state == 'PRESENT':
            transition = 'ADDED'
        elif prior == 'PRESENT':
            transition = 'CLEARED' if next_state == 'CLEAR' else 'LOST_VISIBILITY'
        elif name in before and prior == 'UNKNOWN' and next_state == 'CLEAR':
            transition = 'RESTORED_CONFIRMED_CLEAR'
        else:
            continue
        changes.append(dict(finding=name, previous=prior, current=next_state, transition=transition))
    return changes


def initialize_sampler(connection):
    connection.execute('CREATE TABLE IF NOT EXISTS sampler_steps (shift TEXT, tick INTEGER, stamp INTEGER, '
                       'initial INTEGER, setting TEXT, PRIMARY KEY(shift,tick))')


def sampler_page(connection, after):
    initialize_sampler(connection)
    shift=connection.execute('SELECT shift FROM sampler_steps ORDER BY rowid DESC LIMIT 1').fetchone()
    if shift is None:
        return dict(shift=None,steps=[])
    rows=connection.execute('SELECT tick,stamp,initial,setting FROM sampler_steps WHERE shift=? AND tick>? '
                            'ORDER BY tick LIMIT 128',(shift[0],after)).fetchall()
    return dict(shift=shift[0],steps=[[n,t,first,json.loads(cfg)] for n,t,first,cfg in rows])


@contextmanager
def transaction(connection):
    if connection.in_transaction:
        yield
    else:
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            yield


def recovery_at(connection, row):
    found = connection.execute(
        'SELECT request, body FROM station_recoveries WHERE shift=? AND scope=? AND window=? AND revision=?',
        (row.shift, row.scope, row.window, row.revision)).fetchone()
    return dict(request=found[0], **json.loads(found[1])) if found else None


def _attach_baseline_return(connection, row, changes):
    """Only a full, observed return of the immediately preceding incident may close it."""
    if row.revision != 1 or any(state != 'CLEAR' for _,state in row.findings):
        return False
    if any(c['transition'] not in ('CLEARED','RESTORED_CONFIRMED_CLEAR') for c in changes):
        return False
    last = connection.execute(
        "SELECT identity,body,revision FROM requests WHERE shift=? AND scope=? AND kind='AUTOMATIC' ORDER BY sequence DESC LIMIT 1",
        (row.shift,row.scope)).fetchone()
    if last is None or last[2] != 1:
        return False
    opening = json.loads(last[1])['changes']
    cleared = {c['finding'] for c in changes if c['transition']=='CLEARED'}
    if not cleared or any(c['transition']!='ADDED' for c in opening) or cleared != {c['finding'] for c in opening}:
        return False
    if connection.execute('SELECT 1 FROM station_recoveries WHERE request=?',(last[0],)).fetchone():
        return False
    connection.execute('INSERT INTO station_recoveries VALUES(?,?,?,?,?,?)',
        (row.shift,row.scope,row.window,row.revision,last[0],canonical(dict(changes=changes,observation_sha256=row.capture_sha256))))
    return True


def finalize(connection, row, *, raw=None,sampler=None,associate_recovery=False,record_coverage_return=None):
    """Insert one immutable observation and its conditional request as one transaction."""
    _validate(row)
    body = canonical(dict(findings=row.findings, capture_sha256=row.capture_sha256,
        amendment_dependency=row.amendment_dependency, amendment_reason=row.amendment_reason))
    require(raw is None or (type(raw) is bytes and sha256(raw).hexdigest() == row.capture_sha256),
        'observation_capture_bytes')
    parts = (row.shift, row.scope, row.window, row.revision)
    identity = key([*parts, 'AUTOMATIC'])
    with transaction(connection):
        if sampler is not None:
            require(row.revision==1 and type(sampler) is dict and set(sampler)=={'setting'},'station_sampler_record')
            setting=sampler['setting']
            if setting is not None:
                require(type(setting) is dict and set(setting) in ({'tick','overlays','targets'},{'tick','overlays','targets','scenario'})
                        and setting['tick']==row.ordinal and type(setting['overlays']) is list and
                        set(setting['overlays'])<={'pump_condition','stale_outlet','pressure_rise','liquid_warming','shared_vibration'}
                        and set(setting['targets'])<={'pressure','temperature'}
                        and setting.get('scenario','normal') in ('normal','condition','shared','transition','stale','imbalance'),
                        'station_sampler_configuration')
                for name,entry in setting['targets'].items():
                    require(set(entry)=={'to','steps'} and entry['steps'] in (1,4)
                            and type(entry['to']) in (int,float) and abs(entry['to'])<=dict(pressure=.84,temperature=5.6)[name],
                            'station_sampler_adjustment')
            initialize_sampler(connection)
            rows=json.loads(raw)['rows']
            values=(row.shift,row.ordinal,rows[-1]['acquired_at'],rows[0]['acquired_at'] if row.ordinal==2 else None,
                    json.dumps(setting,sort_keys=True))
            stored=connection.execute('SELECT shift,tick,stamp,initial,setting FROM sampler_steps WHERE shift=? AND tick=?',values[:2]).fetchone()
            require(stored is None or stored==values,'station_sampler_step_changed')
            if stored is None:
                connection.execute('INSERT INTO sampler_steps VALUES(?,?,?,?,?)',values)
        actual = connection.execute('SELECT ordinal, body FROM observations WHERE shift=? AND scope=? AND window=? AND revision=?',
            parts).fetchone()
        if actual is not None:
            require(actual == (row.ordinal, body), 'observation_rebound')
            if raw is not None:
                require(connection.execute('SELECT exact_bytes FROM captures WHERE shift=? AND scope=? '
                    'AND window=? AND revision=?', parts).fetchone() == (raw,), 'observation_bytes_rebound')
            found = connection.execute('SELECT identity FROM requests WHERE identity=?', (identity,)).fetchone()
            return None if found is None else found[0]
        if row.revision == 1:
            prior = connection.execute('SELECT ordinal, body FROM observations WHERE shift=? AND scope=? '
                'ORDER BY ordinal DESC, revision DESC LIMIT 1', (row.shift, row.scope)).fetchone()
            require((prior is None or row.ordinal == prior[0]+1) and row.amendment_dependency is None,
                'observation_predecessor')
        else:
            prior = connection.execute('SELECT ordinal, body FROM observations WHERE shift=? AND scope=? AND window=? AND revision=?',
                (*parts[:3], row.revision-1)).fetchone()
            require(prior is not None and prior[0] == row.ordinal and
                prior[1] != body and row.amendment_dependency == json.loads(prior[1])['capture_sha256'],
                'observation_amendment_predecessor')
        if raw is not None and prior is not None and row.revision == 1:
            previous_capture = connection.execute('''
                SELECT c.exact_bytes FROM captures c JOIN observations o USING(shift,scope,window,revision)
                WHERE o.shift=? AND o.scope=? AND o.ordinal=? AND o.revision=1
            ''', (row.shift,row.scope,row.ordinal-1)).fetchone()
            require(previous_capture is not None, 'station_capture_predecessor_missing')
            from decimal import Decimal
            before = {sample['tick']: sample for sample in json.loads(previous_capture[0],
                parse_float=Decimal)['rows']}
            after = json.loads(raw,parse_float=Decimal)['rows']
            require(any(sample['tick']==row.ordinal-1 for sample in after)
                and all(before[sample['tick']]==sample for sample in after if sample['tick'] in before),
                'station_capture_changed_predecessor')
        previous = None if prior is None else json.loads(prior[1])['findings']
        changes = _changes(previous, row.findings)
        dependency = None if row.amendment_reason is None else dict(
            capture_sha256=row.amendment_dependency, reason=row.amendment_reason)
        if dependency is not None:
            require(row.capture_sha256 != row.amendment_dependency, 'observation_unchanged_amendment')
        connection.execute('INSERT INTO observations VALUES (?,?,?,?,?,?)',
            (row.shift, row.scope, row.window, row.ordinal, row.revision, body))
        if raw is not None:
            connection.execute('INSERT INTO captures VALUES (?,?,?,?,?)', (*parts, raw))
        if not changes and dependency is None:
            return None
        if associate_recovery and raw is not None and dependency is None and _attach_baseline_return(connection,row,changes):
            return None
        if record_coverage_return is not None and dependency is None and raw is not None and row.revision==1:
            if record_coverage_return(connection,row,changes,raw):
                return None
        return _request(connection, identity_material=[*parts,'AUTOMATIC'], row=row, kind='AUTOMATIC',
            details=dict(changes=changes, dependency=dependency, observation_sha256=row.capture_sha256))


def manual(connection, row, *, submission, question):
    _validate(row)
    require(type(submission) is str and 0 < len(submission) <= 128 and submission.isprintable()
        and type(question) is str and question.strip() and len(question.encode()) <= 2048 and '\0' not in question,
        'submission_material')
    with transaction(connection):
        actual = connection.execute('SELECT body FROM observations WHERE shift=? AND scope=? AND window=? AND revision=?',
            (row.shift, row.scope, row.window, row.revision)).fetchone()
        require(actual is not None and json.loads(actual[0])['capture_sha256'] == row.capture_sha256,
            'submission_missing_observation')
        return _request(connection, identity_material=[row.shift,row.scope,'MANUAL',submission], row=row,
            kind='MANUAL', details=dict(question=question, observation_sha256=row.capture_sha256))


def page(connection, *, shift, scope, after=0, limit=50):
    require(type(after) is int and after >= 0 and type(limit) is int and 1 <= limit <= 100, 'request_cursor')
    rows = connection.execute('SELECT sequence,identity,window,revision,kind,body FROM requests '
        'WHERE shift=? AND scope=? AND sequence>? ORDER BY sequence LIMIT ?',
        (shift, scope, after, limit)).fetchall()
    page_rows=[]
    for cursor, identity, window, revision, kind, body in rows:
        item=dict(cursor=cursor, identity=identity, window=window, revision=revision, kind=kind, body=json.loads(body))
        recovery=connection.execute('SELECT window,revision,body FROM station_recoveries WHERE request=?',(identity,)).fetchone()
        if recovery:
            item['observed_recovery']=dict(window=recovery[0],revision=recovery[1],**json.loads(recovery[2]))
        page_rows.append(item)
    return page_rows

SCOPE = 'training-transfer'
CRITERION = 'Check the scoped station observations and identify unresolved evidence.'
DB = 'state/pilot_station_requests.sqlite'
BUSY_STATUS = 'Storage busy · waiting for the station database'


def lock_contention(error):
    # SQLite may return extended codes, e.g. BUSY_SNAPSHOT or LOCKED_SHAREDCACHE.
    return (getattr(error, 'sqlite_errorcode', 0) & 0xff) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


@contextmanager
def opened(project, *, poll=False):
    from config import pilot_genesis as g

    path = Path(project) / DB
    with g._parent(project, DB) as (parent, leaf):
        fd = os.open(leaf, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600, 'station_queue_file_boundary')
        for suffix in ('-journal', '-wal', '-shm'):
            sidecar = path.with_name(path.name + suffix)
            try:
                side = sidecar.lstat()
            except FileNotFoundError:
                continue
            require(stat.S_ISREG(side.st_mode) and side.st_nlink == 1
                and side.st_uid == os.getuid(), 'station_queue_sidecar_boundary')
        # The background loop yields between polls. Other callers retain SQLite's normal busy wait.
        with closing(sqlite3.connect(path, **({'timeout': 0} if poll else {}))) as connection:
            named = path.lstat()
            require((named.st_dev, named.st_ino) == (info.st_dev, info.st_ino), 'station_queue_file_changed')
            initialize(connection)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS claims (
                  identity TEXT PRIMARY KEY REFERENCES requests(identity),
                  operation TEXT NOT NULL, task TEXT NOT NULL UNIQUE,
                  decision TEXT, reason TEXT
                )
            """)
            yield connection
    finally:
        os.close(fd)


def current_reading(reading, tick):
    return (reading['quality']=='current' and reading['sequence']==tick['tick']
            and reading['acquired_at']==tick['acquired_at'])


def balance_channels_current(inventory, tick, values):
    return (inventory['quality']=='current' and
            all(current_reading(values[name],tick) for name in ('flowIn','flowOut','inventory')))


def observed(raw):
    """Derive findings from finalized measurements, not the training controls."""
    from decimal import Decimal
    from .pilot_station_evidence import capture_material

    checksum = sha256(raw).hexdigest()
    public = capture_material([dict(raw=raw, sha256=checksum)])
    shift = public['shift_id']
    require(type(shift) is str and re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', shift) is not None,
        'station_shift_identity')
    prior, tick = public['rows'][-2:]
    require(tick['acquired_at'] <= int(time.time()), 'station_future_observation')
    values = {row['channel']: row for row in tick['observations']}

    def current(name):
        return current_reading(values[name],tick)

    def status(active, known):
        return 'PRESENT' if active else 'CLEAR' if known else 'UNKNOWN'

    names = ('discharge', 'endPressure')
    load = (Decimal(values['speed']['value']) - 1460) / 90
    limits = (Decimal('3.66') + Decimal('.16') * load, Decimal('3.30') + Decimal('.12') * load)
    high = current('speed') and any(current(name) and abs(values[name]['value'] - (limit - Decimal('.12'))) > Decimal('.12')
        for name, limit in zip(names, limits))
    pump = ('vibA', 'power', 'bearingTemp')
    valid_pump = all(current(name) for name in pump)
    independent_readings = all(current(name) for name in ('vibA', 'vibB'))
    inventory, = [item for item in prior['observations'] if item['channel'] == 'inventory']
    flow_known = balance_channels_current(inventory,tick,values) and not tick['operational_context'].get('coverage_gap')
    residual = (values['flowIn']['value'] - values['flowOut']['value']
        - (values['inventory']['value'] - inventory['value'])/Decimal(10))
    findings = {
        'pressure-departure': status(high, all(current(name) for name in (*names, 'speed'))),
        'thermal-departure': status(current('fluidTemp') and abs(values['fluidTemp']['value'] - 32) > 1, current('fluidTemp')),
        'condition-change': status(valid_pump and all(values[name]['value'] > Decimal(limit)
            for name, limit in zip(pump, ('2.60', '3.10', '41'))), valid_pump),
        'stale-sample': status(values['endPressure']['quality'] == 'stale', current('endPressure')),
        'shared-origin': status(independent_readings and values['vibA']['origin'] == values['vibB']['origin'],
            independent_readings),
        'balance-departure': status(flow_known and
            residual > Decimal('.30'), flow_known),
    }
    if public['schema'] == 'radik.station.observed_window.v02':
        findings.update({
            'inlet-coverage-lost': status(not current('flowIn'), True),
            'drive-unavailable': status(current('driveCommand') and current('driveState')
                and values['driveCommand']['value'] > values['driveState']['value'],
                current('driveCommand') and current('driveState')),
            'site-alarm': status(current('siteAlarm') and values['siteAlarm']['value'] == 1, current('siteAlarm')),
            'outlet-shared-origin': status(current('checkFlow') and current('flowOut')
                and values['checkFlow']['origin'] == values['flowOut']['origin'], current('checkFlow') and current('flowOut')),
        })
    return FinalObservation(shift, SCOPE, 'W'+str(tick['tick']), tick['tick'], 1,
        tuple(sorted(findings.items())), checksum)


def amend_calibration(connection, identity, predecessor, offset_milli):
    """Issue a new version of this frozen window; the acquired record remains immutable."""
    from dataclasses import replace
    from decimal import Decimal
    prior=get(connection,identity)
    require(prior['details']['observation_sha256']==predecessor and prior['revision']<=2
            and type(offset_milli) is int and 0<abs(offset_milli)<=500,'station_amendment_scope')
    body=json.loads(prior['raw'])
    item=next(v for v in body['rows'][-1]['observations'] if v['channel']=='flowOut')
    require(item['quality']=='current','station_amendment_current_observation_required')
    corrected=Decimal(str(item['value']))+Decimal(offset_milli)/1000
    item['value']=float(corrected)
    raw=(json.dumps(body,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    updated=replace(observed(raw),revision=prior['revision']+1,amendment_dependency=predecessor,
                    amendment_reason='CALIBRATION_AMENDED')
    new=finalize(connection,updated,raw=raw)
    require(new is not None,'station_amendment_missing_request')
    return new


def get(connection, identity):
    require(type(identity) is str and re.fullmatch('[0-9a-f]{64}', identity) is not None, 'station_request_id')
    row = connection.execute('''
        SELECT r.shift, r.window, r.revision, r.kind, r.body, c.exact_bytes
          FROM requests r JOIN captures c USING (shift,scope,window,revision)
          WHERE r.identity=? AND r.scope=?
    ''', (identity, SCOPE)).fetchone()
    require(row is not None, 'station_request_unknown')
    shift, window, revision, kind, text, raw = row
    details = json.loads(text)
    require(sha256(raw).hexdigest() == details['observation_sha256'], 'station_request_capture_changed')
    question = details.get('question')
    if kind == 'AUTOMATIC':
        changed = '; '.join(f"{item['finding']} {item['previous']} → {item['current']}" for item in details['changes'])
        question = ('Review the amended outlet calibration for this same observed window. Which independent contributions still apply?'
                    if details.get('dependency') or (revision>1 and not changed) else
                    'Review these measured station changes: '+changed+'. What needs independent evidence?')
    return dict(identity=identity, shift=shift, window=window, revision=revision, kind=kind,
        details=details, question=question, raw=raw)


def claim(connection, identity, operation):
    """Commit one identity before TaskStore registration or any external request."""
    with connection:
        connection.execute('BEGIN IMMEDIATE')
        get(connection, identity)
        if connection.execute('SELECT 1 FROM claims WHERE identity=?', (identity,)).fetchone():
            return None
        task = 'radik-task:' + uuid.uuid4().hex
        connection.execute('INSERT INTO claims(identity,operation,task) VALUES (?,?,?)', (identity, operation, task))
        return task


def resolve(connection, identity, *, operation, task, decision, reason):
    require(decision in ('ADMITTED', 'DENIED') and type(reason) is str and 0 < len(reason) <= 256,
        'station_request_decision')
    with connection:
        changed = connection.execute('UPDATE claims SET decision=?, reason=? WHERE identity=? AND operation=? AND task=? '
            'AND decision IS NULL', (decision, reason, identity, operation, task))
        require(changed.rowcount == 1, 'station_request_decision_scope')


def execution(connection, identity, *, project, operation, task):
    from config import pilot_genesis as g

    material = get(connection, identity)
    claimed = connection.execute('SELECT operation,task,decision,reason FROM claims WHERE identity=?',
        (identity,)).fetchone()
    require(claimed is not None and claimed[:3] == (operation,task,'ADMITTED'), 'station_claim_current')
    tasks = json.loads(g.read(project,g.TASKS))
    current = tasks['tasks'].get(task)
    require(current is not None and tasks['active_task_id']==task and current['status']=='RUNNING',
        'station_claim_current_task')
    starts = [event for event in current['history'] if event.get('operation_round')]
    require(len(starts)==1 and starts[0]['operation_round']['normal_round_scope']['owner_operation_id']==operation,
        'station_claim_current_operation')
    return dict(identity=identity,shift=material['shift'],window=material['window'],
        revision=material['revision'],kind=material['kind'],observation_sha256=material['details']['observation_sha256'],
        intake_root=claimed[3],round_id=starts[0]['operation_round']['round_id'])


def record_refusal(db, project, evidence, ref):
    from config import pilot_genesis as g
    identity, operation, task = (evidence[k] for k in ('request','operation','task_id'))
    name = 'review/pilot_sessions/'+uuid.UUID(operation).hex+'/child_evidence/preview_station_refusal_'
    require(ref['path'].startswith(name) and re.fullmatch(r'[0-9a-f]{64}\.json',ref['path'][len(name):])
            and g.checked_json(project,ref)['body'] == evidence,'station_refusal_evidence_join')
    require(db.execute('SELECT operation,task,decision FROM claims WHERE identity=?',(identity,)).fetchone() ==
            (operation,task,'ADMITTED'),'station_refusal_claim')
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS station_role_refusals(identity TEXT PRIMARY KEY REFERENCES claims(identity), evidence_ref TEXT NOT NULL)')
        db.execute('INSERT INTO station_role_refusals VALUES(?,?)',(identity,canonical(ref)))


def refusal_view(db, project, identity):
    from config import pilot_genesis as g
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='station_role_refusals'").fetchone():
        return None
    row = db.execute('SELECT r.evidence_ref,c.operation,c.task,c.decision FROM station_role_refusals r JOIN claims c USING(identity) WHERE identity=?',
                     (identity,)).fetchone()
    if not row:
        return None
    ref,operation,task,decision = json.loads(row[0]),*row[1:]
    require(decision=='ADMITTED' and re.fullmatch('[a-f0-9]{64}',ref['sha256']) and
            ref['path']=='review/pilot_sessions/'+uuid.UUID(operation).hex+'/child_evidence/preview_station_refusal_'+ref['sha256']+'.json',
            'station_refusal_locator')
    wrapper=g.checked_json(project,ref)
    failed=wrapper['body']
    require(wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and failed['request']==identity and
            failed['task_id']==task and failed['operation']==operation and failed['status'] in ('STATION_WORK_REFUSED','STATION_WORK_DEFERRED','STATION_DELIVERY_UNKNOWN'),
            'station_refusal_record_join')
    role=failed['proposal']
    tree=role.get('returned_work')
    return dict(role=role['role'],reason=failed['reason'],attempt=role['attempt'],product_path=role.get('product_path',[]),
        **({'deferred': True} if failed['status']=='STATION_WORK_DEFERRED' else {}),
        native_cells=len(tree['nodes']) if tree else 0,evidence_ref=ref,
        returned=[dict(cell=k,parent=n['parent'],operation=n['operation'],returned=n['return_id'])
                  for k,n in tree['nodes'].items()] if tree else [])


def historical_span_refusal(project, operation, task, ledger):
    """Project the original failed operation only at its last confirmed role."""
    from config import pilot_genesis as g
    attempts = [a for a in ledger['attempts'] if a['owner_operation_id'] == operation]
    if not attempts:
        return None
    final = attempts[-1]
    if final['role'] != 'architect' or final['outcome'] != 'COMPLETED' or final['round_binding']['task_id'] != task:
        return None
    path = 'review/pilot_sessions/'+uuid.UUID(operation).hex+'/receipt.json'
    try:
        rc = json.loads(g.read(project,path))
    except FileNotFoundError:
        return None
    reason = (rc.get('first_failure') or {}).get('code')
    if reason != 'dynamic_role_architect_projected_span' or rc['owner_operation_id'] != operation:
        return None
    close = g.checked_json(project,rc['normal_close_ref'])
    require(rc['normal_close_verified'] and close['disposition'] == rc['normal_disposition'] == 'FAILED_OR_UNKNOWN'
            and g.checked_json(project,close['operation_ref'])['owner_operation_id'] == operation,
            'station_historical_failure_closure')
    return dict(role='architect',reason=reason,attempt=final['attempt_id'],native_cells=0,
                origin='HISTORICAL_OPERATION_FIRST_FAILURE')


def projected(connection, project, shift, *, after):
    from config import pilot_genesis as g

    requests = page(connection, shift=shift, scope=SCOPE, after=after, limit=24)
    if not requests:
        return requests
    try:
        state = json.loads(g.read(project,'workspace/owner_documents/state/dynamic_tasks.json'))
        ledger = json.loads(g.read(project,'state/console_model_turns.json'))
    except FileNotFoundError:
        state, ledger = dict(tasks={},queue=[]), dict(attempts=[])
    automatic = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shift_deliveries'").fetchone()
    for row in requests:
        joined = connection.execute('SELECT operation,task,decision,reason FROM claims WHERE identity=?',
            (row['identity'],)).fetchone()
        from .exhibition_followup import card
        row['measurement_followups']=card(connection,row['identity'])
        row['status'] = 'PENDING'
        if joined is None:
            if automatic:
                delivery=connection.execute('SELECT grant_id FROM shift_deliveries WHERE identity=?',(row['identity'],)).fetchone()
                if delivery:
                    row.update(status='SHIFT_DELIVERY_RECORDED_AWAITING_TASK',grant_id=delivery[0])
            continue
        operation, task, decision, reason = joined
        actual = state['tasks'].get(task)
        starts = [] if actual is None else [event['operation_round'] for event in actual['history']
            if event.get('operation_round') and event['operation_round']['normal_round_scope']['owner_operation_id']==operation]
        require(len(starts) <= 1, 'station_claim_round_fork')
        attempts = [attempt for attempt in ledger['attempts'] if attempt['owner_operation_id'] == operation
            and attempt['round_binding']['task_id'] == task]
        stage = 'CLAIMED_BEFORE_TASK' if actual is None else 'TASK_RECORDED_NO_ADMISSION' if decision is None else decision
        row.update(status=stage, decision=decision, reason=reason,
            operation=operation, task_id=task, round_id=starts[0]['round_id'] if starts else None,
            task_status=actual['status'] if actual else None,
            history_number=state['queue'].index(task)+1 if actual and actual['results'] else None,
            attempts=[dict(id=item['attempt_id'],role=item['role'], outcome=item['outcome'],
                terminal=(item.get('telemetry') or {}).get('terminal_observed') is True,
                started_at=item['started_at'], finished_at=item.get('finished_at')) for item in attempts])
        from .station_shift_checkpoint import status as critic_status
        checkpoint = critic_status(connection,row['identity'])
        if checkpoint:
            row['auth_wait'] = checkpoint
            row['status'] = 'CRITIC_NOT_SENT' if checkpoint['phase']=='STOPPED' else 'CRITIC_ACCESS_'+checkpoint['phase']
        if actual and actual['status'].startswith('FAILED'):
            refusal = refusal_view(connection,project,row['identity']) or historical_span_refusal(project,operation,task,ledger)
            if refusal:
                require(attempts and refusal['attempt'] == attempts[-1]['attempt_id'] and
                        attempts[-1]['role'] == refusal['role'], 'station_refusal_projection_join')
                row.update(status='WORK_DEFERRED' if refusal.get('deferred') else 'ROLE_PRODUCT_REFUSED',refusal=refusal)
        if attempts and attempts[-1]['outcome'] in ('PENDING','UNKNOWN'):
            row['status'] = attempts[-1]['outcome']
            if row['status']=='UNKNOWN' and ledger.get('active_attempt_id')!=attempts[-1]['attempt_id']:
                from .station_unknown import disposition
                receipt=disposition(project,attempts[-1])
                if receipt:
                    row.update(status='UNKNOWN_CLOSED',unknown_disposition=receipt)
        elif attempts and 'not_sent_ref' in (attempts[-1].get('telemetry') or {}):
            from .pilot_ledger import checked_prewrite
            receipt = checked_prewrite(attempts[-1])
            require(g.checked_json(project, attempts[-1]['telemetry']['not_sent_ref']) == receipt,
                    'station_not_sent_evidence')
            row.update(status='REQUEST_NOT_SENT', reason=receipt['reason'])
        elif attempts and stage == 'TASK_RECORDED_NO_ADMISSION':
            row['status'] = 'ATTEMPT_WITHOUT_ADMISSION_RECEIPT'
    return requests
