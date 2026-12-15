"""Single-writer local acquisition. The visitor view never supplies a measurement."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time
import uuid

from . import exhibition_plant as plant, exhibition_schedule, pilot_station_queue as queue
from .contracts import require
from .pilot_station_evidence import EXHIBIT_CAPTURE

SPEEDS = (.25, .5, 1, 2, 4, 8, 16)
SEED = 17291
MAX_COMMANDS = 8192
# 1 GiB of immutable samples, case and command indices. Refuse a full store without eviction.
MAX_DB_BYTES = 1024**3


def init(db):
    from .exhibition_followup import tables
    tables(db)
    page_size = db.execute('PRAGMA page_size').fetchone()[0]
    db.execute('PRAGMA max_page_count='+str(MAX_DB_BYTES//page_size))
    db.execute('CREATE TABLE IF NOT EXISTS exhibition_plant (slot INTEGER PRIMARY KEY CHECK(slot=1), body TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS exhibition_commands (seq INTEGER PRIMARY KEY, id TEXT UNIQUE, body TEXT, accepted REAL, applied INTEGER)')
    db.execute('CREATE TABLE IF NOT EXISTS exhibition_overflow (identity TEXT PRIMARY KEY REFERENCES requests(identity), recorded REAL NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS exhibition_events (seq INTEGER PRIMARY KEY, kind TEXT, tick INTEGER, utc REAL, body TEXT)')


def event(db, kind, tick, detail):
    db.execute('INSERT INTO exhibition_events(kind,tick,utc,body) VALUES (?,?,?,?)',
               (kind,tick,time.time(),json.dumps(detail,sort_keys=True)))


def read_state(db):
    row = db.execute('SELECT body FROM exhibition_plant WHERE slot=1').fetchone()
    if row:
        return json.loads(row[0])
    return dict(shift=str(uuid.uuid4()),tick=0,inventory=360,previous=None,until={},speed=1,paused=False,steps=0,
                targets={k:[0,0,0,1] for k in ('pressure','temperature')},episodes=False,next_episode=0,
                episode=0,seed=SEED,controller='RUNNING',last_utc=None,latest_capture=None)


def store(db, state):
    db.execute('INSERT INTO exhibition_plant VALUES(1,?) ON CONFLICT(slot) DO UPDATE SET body=excluded.body',
               (json.dumps(state,sort_keys=True),))


def plan_episode(state,tick):
    seq=state['episode']+1
    bits=hashlib.sha256(f"{state['seed']}/{seq}".encode()).digest()
    control=plant.CATALOG[int.from_bytes(bits[:2],'big') % len(plant.CATALOG)]
    duration=4+bits[2]%14
    state['until'][control]=max(state['until'].get(control,0),tick+duration-1)
    state.update(episode=seq,next_episode=tick+120+int.from_bytes(bits[3:5],'big')%121)
    return dict(control=control,first_window=tick,last_window=tick+duration-1,sequence=seq)


def validate_command(kind,value):
    if kind in ('pause','resume','step','clear','all','next','lose_ticket_ack'):
        require(value is None, 'station_command_value')
    elif kind=='presentation':
        require(value in ('sequential','independent'),'station_presentation_mode')
    elif kind=='speed':
        require(type(value) in (int,float) and value in SPEEDS,'station_speed')
    elif kind=='overlay':
        require(type(value) is dict and set(value)=={'name','active'} and value['name'] in plant.CATALOG
                and type(value['active']) is bool,'station_controls')
    elif kind=='target':
        require(type(value) is dict and set(value)=={'name','to','steps'} and value['name'] in ('pressure','temperature')
                and type(value['to']) in (int,float) and abs(value['to'])<=dict(pressure=.84,temperature=5.6)[value['name']]
                and type(value['steps']) is int and value['steps'] in (1,4),'station_adjustment')
    else:
        raise ValueError('unknown_station_command')


def submit(db, body):
    require(set(body)=={'id','kind','value'} and str(uuid.UUID(body['id']))==body['id'],'station_command_identity')
    validate_command(body['kind'],body['value'])
    raw=json.dumps([body['kind'],body['value']],sort_keys=True,allow_nan=False)
    with queue.transaction(db):
        row=db.execute('SELECT seq,body,applied FROM exhibition_commands WHERE id=?',(body['id'],)).fetchone()
        if row:
            require(row[1]==raw,'station_command_conflict')
            return dict(sequence=row[0],applied=row[2])
        require(db.execute('SELECT COUNT(*) FROM exhibition_commands').fetchone()[0]<MAX_COMMANDS,'station_command_storage_full')
        seq=db.execute('INSERT INTO exhibition_commands(id,body,accepted) VALUES(?,?,?)',(body['id'],raw,time.time())).lastrowid
        return dict(sequence=seq,applied=None)


def apply(state,kind,v,tick):
    if kind in ('pause','resume'):
        state['paused']=kind=='pause'
    elif kind=='presentation':
        state['presentation']=v
    elif kind=='speed':
        state['speed']=v
    elif kind=='step':
        state['steps']+=1
    elif kind=='clear':
        state['until'].clear()
        state['targets']={k:[0,0,tick,1] for k in state['targets']}
    elif kind=='all':
        state['until'].update({k:tick+29 for k in plant.OVERLAYS})
    elif kind=='overlay':
        if v['active']:
            state['until'][v['name']]=tick+29
        else:
            state['until'].pop(v['name'],None)
    elif kind=='target':
        k=v['name']
        state['targets'][k]=[plant.adjustment(state,k,tick-1),v['to'],tick,v['steps']]
    elif kind=='lose_ticket_ack':
        state['lose_ticket_ack']=True
    elif kind=='next':
        return plan_episode(state,tick)


def record_coverage_return(db, row, changes, raw):
    """A usable interval after a recorded acquisition gap is a service event."""
    if changes != [dict(finding='balance-departure',previous='UNKNOWN',current='CLEAR',
                        transition='RESTORED_CONFIRMED_CLEAR')]:
        return False
    gap_sample,current=json.loads(raw)['rows'][-2:]
    if not gap_sample['operational_context'].get('coverage_gap') or current['operational_context'].get('coverage_gap'):
        return False
    before_tick=gap_sample['tick']-1
    gap_event=db.execute("SELECT seq FROM exhibition_events WHERE kind='ACQUISITION_GAP' AND tick=? "
                         "ORDER BY seq DESC LIMIT 1",(before_tick,)).fetchone()
    before=db.execute('SELECT revision,body FROM observations WHERE shift=? AND scope=? AND window=? '
                      'ORDER BY revision DESC LIMIT 1',(row.shift,row.scope,'W'+str(before_tick))).fetchone()
    if not gap_event or not before or before[0]!=1:
        return False
    gap_capture=db.execute('SELECT revision,exact_bytes,observations.body FROM captures '
                           'JOIN observations USING(shift,scope,window,revision) WHERE shift=? AND scope=? AND window=? '
                           'ORDER BY revision DESC LIMIT 1',(row.shift,row.scope,'W'+str(gap_sample['tick']))).fetchone()
    if not gap_capture or gap_capture[0]!=1:
        return False
    # The change projection omits CLEAR -> UNKNOWN. Compare the complete detector states.
    prior_findings=dict(json.loads(before[1])['findings'])
    gap_findings=dict(json.loads(gap_capture[2])['findings'])
    current_findings=dict(row.findings)
    if (prior_findings.pop('balance-departure',None),gap_findings.pop('balance-departure',None),
            current_findings.pop('balance-departure',None))!=('CLEAR','UNKNOWN','CLEAR'):
        return False
    if not prior_findings==gap_findings==current_findings:
        return False
    before_sample=json.loads(gap_capture[1])['rows'][-2]
    inventory=next(v for v in before_sample['observations'] if v['channel']=='inventory')
    if not queue.balance_channels_current(inventory,gap_sample,{v['channel']:v for v in gap_sample['observations']}):
        return False
    event(db,'BALANCE_COVERAGE_RESTORED',row.ordinal,dict(
        gap_event=gap_event[0],before_window='W'+str(before_tick),gap_window='W'+str(gap_sample['tick']),
        changes=changes,observation_sha256=row.capture_sha256))
    return True


def presentation_wait(db,state,project):
    """Hold scripted transitions only. Independent observations and commands still advance."""
    if state.get('presentation','sequential')=='independent':
        return None
    from config import pilot_genesis as g
    tasks=None
    for case,task,decision in db.execute(
            'SELECT r.identity,c.task,c.decision FROM requests r LEFT JOIN claims c USING(identity) '
            'WHERE r.shift=? ORDER BY r.sequence',(state['shift'],)):
        if decision=='DENIED':
            continue
        if task is None or project is None:
            return case
        if tasks is None:
            tasks=json.loads(g.read(project,g.TASKS))['tasks']
        status=tasks.get(task,{}).get('status','')
        if status!='COMPLETED' and not status.startswith('FAILED'):
            return case
        if db.execute('SELECT 1 FROM diagnostic_requests WHERE case_id=? AND settled IS NULL',(case,)).fetchone():
            return case
    return None


def advance(db, *, utc, due, gap=None, project=None):
    if not due and gap is None:
        idle=read_state(db)
        if not idle['steps'] and not db.execute(
                'SELECT 1 FROM exhibition_commands WHERE applied IS NULL LIMIT 1').fetchone():
            return idle,False
    with queue.transaction(db):
        state=read_state(db)
        tick=state['tick']+1
        if gap:
            state['pending_gap']=True
            event(db,'ACQUISITION_GAP',state['tick'],gap)
        commands=db.execute('SELECT seq,body FROM exhibition_commands WHERE applied IS NULL ORDER BY seq').fetchall()
        for seq,body in commands:
            kind,value=json.loads(body)
            if kind=='next':
                state['waiting_case']=presentation_wait(db,state,project)
                if state['waiting_case'] or state.get('script_tick')==tick:
                    continue
                state['script_tick']=tick
            detail=apply(state,kind,value,tick)
            db.execute('UPDATE exhibition_commands SET applied=? WHERE seq=?',(tick,seq))
            if detail:
                event(db,'REQUESTED_EPISODE',tick,detail)
        updated=False
        if state['steps'] or (due and not state['paused']):
            if state['episodes']:
                state['waiting_case']=presentation_wait(db,state,project)
            if state['episodes'] and not state['waiting_case'] and state.get('script_tick')!=tick:
                detail = exhibition_schedule.scheduled(state, tick)
                if detail:
                    state['script_tick']=tick
                    event(db, 'SPONTANEOUS_EPISODE', tick, dict(detail, sample_utc=utc))
            current=plant.sample(state,tick,utc)
            if state.pop('pending_gap',False):
                current['operational_context']['coverage_gap']=True
            if state.get('measurement_request'):
                event(db,'ADDITIONAL_OUTLET_MEASUREMENT',tick,dict(id=state.pop('measurement_request'),reading=next(x for x in current['observations'] if x['channel']=='outletSpot')))
            if state.get('pause_receipt') and current['observations']:
                rows={v['channel']:v for v in current['observations']}
                qualified=all(rows[k]['quality']=='current' and rows[k]['sequence']==tick and rows[k]['value']==0
                              for k in ('speed','flowIn','flowOut','driveState'))
                state['pause_confirmations']=state.get('pause_confirmations',0)+1 if qualified and not gap else 0
                if state['pause_confirmations']==3:
                    event(db,'TRAINING_PAUSE_MEASURED',tick,dict(id=state['pause_receipt'],case=state.get('pause_case'),
                        from_window=tick-2,to_window=tick,controller=state['controller']))
            if state['previous']:
                raw=queue.canonical(dict(schema=EXHIBIT_CAPTURE,data_origin='synthetic_training_bench',
                                         shift_id=state['shift'],rows=[state['previous'],current])).encode()
                observed=queue.observed(raw)
                case=queue.finalize(db,observed,raw=raw,associate_recovery=True,
                                    record_coverage_return=record_coverage_return)
                from .exhibition_followup import collect
                collect(db,observed,raw)
                recovery = queue.recovery_at(db, observed)
                if recovery:
                    event(db, 'OBSERVED_RECOVERY', tick, recovery)
                if case:
                    event(db,'OBSERVED_INCIDENT',tick,dict(id=case))
                state['latest_capture']=observed.capture_sha256
            state.update(tick=tick,previous=current,last_utc=utc,steps=max(0,state['steps']-1),
                         inventory=next(r['value'] for r in current['observations'] if r['channel']=='inventory'))
            updated=True
        if updated or commands or gap:
            store(db,state)
        return state,updated


def set_background(db, enabled):
    with queue.transaction(db):
        state=read_state(db)
        # Progress follows acquired samples while enabled. Restart leaves dispatch disarmed.
        state['episodes']=enabled
        store(db,state)
        event(db,'BACKGROUND_STARTED' if enabled else 'BACKGROUND_STOPPED',state['tick'],{})


def view(db, after):
    s=read_state(db)
    records=db.execute('SELECT c.exact_bytes FROM observations o JOIN captures c USING(shift,scope,window,revision) '
        'WHERE o.shift=? AND o.revision=1 AND o.ordinal>? AND o.ordinal>=? ORDER BY o.ordinal LIMIT 96',
        (s['shift'],after,max(0,s['tick']-95))).fetchall()
    rows=[json.loads(raw)['rows'][-1] for raw, in records]
    return dict(shift=s['shift'],tick=s['tick'],rows=rows,skipped=bool(rows and after+1<rows[0]['tick']),
        speed=s['speed'],paused=s['paused'],controller=s['controller'],episodes=s['episodes'],
        queued=db.execute('SELECT COUNT(*) FROM requests r LEFT JOIN claims c USING(identity) '
                          'WHERE r.shift=? AND r.scope=? AND c.identity IS NULL', (s['shift'], queue.SCOPE)).fetchone()[0],
        presentation=s.get('presentation','sequential'),waiting_case=s.get('waiting_case'),
        last_utc=s['last_utc'],active=[k for k,end in s['until'].items() if s['tick']<=end],
        commands=[dict(sequence=q,kind=json.loads(b)[0],applied=t) for q,b,t in db.execute(
            'SELECT seq,body,applied FROM exhibition_commands ORDER BY seq DESC LIMIT 12')],
        events=[dict(kind=k,window=t,utc=u,detail=json.loads(b)) for k,t,u,b in db.execute(
            'SELECT kind,tick,utc,body FROM exhibition_events ORDER BY seq DESC LIMIT 20')])


def reconcile(db,action_id):
    """Exact-ID receive-side lookup. A missing/early read cannot authorize a resend."""
    require(type(action_id) is str and len(action_id)==64 and all(c in '0123456789abcdef' for c in action_id),'training_id')
    with queue.transaction(db):
        attempt=db.execute('SELECT state FROM training_attempts WHERE id=?',(action_id,)).fetchone()
        require(attempt is not None,'training_unknown_attempt')
        item=db.execute('SELECT body FROM training_receiver WHERE id=?',(action_id,)).fetchone()
        tick=read_state(db)['tick']
        if item is None or tick<json.loads(item[0])['visible_from_window']:
            return dict(id=action_id,status='INCONCLUSIVE',automatic_retry=False)
        received=json.loads(item[0])
        if attempt[0]=='UNKNOWN_ACK':
            db.execute("UPDATE training_attempts SET state='RECONCILED_READ_BACK' WHERE id=?",(action_id,))
            event(db,'TRAINING_RECONCILED_READBACK',tick,received)
        return dict(id=action_id,status='RECEIVER_CONFIRMED',readback=received,automatic_retry=False)


def reopen_file(project):
    return Path(project).with_name(Path(project).name+'.service.url')


def write_reopen(project,url):
    from tempfile import NamedTemporaryFile
    path=reopen_file(project)
    with NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        f.write(url);f.flush();os.fsync(f.fileno())
    os.replace(f.name,path)


def clear_reopen(project,url):
    path=reopen_file(project)
    if not path.is_symlink() and path.exists() and path.read_text()==url:
        path.unlink()


@contextmanager
def service_owner(project):
    # Keep the first-install directory empty until ordinary setup succeeds.
    lock=Path(project).with_name(Path(project).name+'.service.lock')
    fd=os.open(lock,os.O_NOFOLLOW|os.O_CREAT|os.O_RDWR,0o600)
    try:
        info=os.fstat(fd)
        require(info.st_uid==os.getuid() and info.st_nlink==1 and stat.S_ISREG(info.st_mode),'station_service_lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


class Acquisition:
    def __init__(self,cockpit):
        self.cockpit=cockpit
        self.halt=threading.Event()
        self.thread=threading.Thread(target=self.run,name='station-acquisition')
        self.fault=None
        self.period=10
        self.initialized=False
        self.retry=False

    def run(self):
        due=time.monotonic()
        last_wall=None
        storage_wait=False
        startup_gap=None
        while not self.halt.wait(.25):
            with self.cockpit.lock:
                if self.cockpit.phase in ('unconfigured','installing','quitting') or (
                        self.fault and not self.retry and not storage_wait):
                    continue
                storage_phase=True
                try:
                    with queue.opened(self.cockpit.project,poll=True) as db:
                        now=time.time()
                        if not self.initialized:
                            init(db)
                            prior=read_state(db)
                            if prior['tick']:
                                startup_gap=dict(reason='service restart',last_utc=prior['last_utc'])
                                set_background(db,False)
                            self.initialized=True
                        prior=read_state(db)
                        if prior['episodes']:
                            grant=self.cockpit.shift_grant
                            from . import station_shift_grant as grants
                            try:
                                require(grant is not None,'station_shift_ended')
                                grants.current(db,self.cockpit.project,grants.binding(grant))
                            except (ValueError,FileNotFoundError) as error:
                                from .pilot_state import ACTIVE
                                if isinstance(error,FileNotFoundError) and error.filename!=Path(ACTIVE).name:
                                    raise
                                set_background(db,False)
                                self.cockpit.shift_grant=None
                                self.cockpit.shift_pending=None
                                self.cockpit.shift_notice='Shift authority ended · monitoring continues'
                        gap=None
                        if startup_gap:
                            gap=dict(startup_gap,resumed=now)
                        elif self.retry or (last_wall and now-last_wall>max(12,self.period+2)):
                            gap=dict(reason='storage recovery' if self.retry or storage_wait else 'sampling interruption',
                                     last_utc=prior['last_utc'],resumed=now)
                        state,moved=advance(db,utc=int(now),due=time.monotonic()>=due,gap=gap,project=self.cockpit.project)
                        from .exhibition_followup import publish_ready
                        publish_ready(self.cockpit.project,db,self.cockpit.approved_build)
                        # advance returns only after the transaction commits, including the tick and gap.
                        last_wall=now
                        startup_gap=None
                        self.period=10/state['speed']
                        if moved:
                            due=time.monotonic()+self.period
                        self.fault=None
                        self.retry=False
                        storage_wait=False
                    storage_phase=False
                    self.cockpit.live.drain()
                    self.cockpit.pump_shift()
                except (OSError,ValueError,sqlite3.Error) as error:
                    if storage_phase and queue.lock_contention(error):
                        self.fault=queue.BUSY_STATUS
                        storage_wait=True
                    else:
                        self.fault=type(error).__name__+' · '+str(error)[:120]
                        storage_wait=False
                        self.retry=False
