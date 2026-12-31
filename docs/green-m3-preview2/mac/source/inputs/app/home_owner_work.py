"""One live cockpit's process-lifetime delegation for its owner's informational turns.

The ordinary Budget ledger remains the spend authority. Its complete suffix is
charged across tasks, descendants and corrections. A process-owned decision
file lock cannot be restored by reading a prior receipt. Revocation and the
actual socket write serialize on a second, generation-specific file lock.
"""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sqlite3
from contextlib import closing
import time

from config import pilot_genesis as g

ACTIVE=ContextVar('home_bound_run',default=None)
PROCESS=None
VERSION='green.personal_owner_work.v03'


def selected_model():
    from .pilot_state import settings
    current=settings()
    return current['model'],current['settings_sha256']


def valid_window(value):
    import uuid
    return (type(value) is str and re.fullmatch('[0-9a-f-]{36}',value) is not None and
            str(uuid.UUID(value,version=4))==value)


def earlier(first,second):
    return min((v for v in (first,second) if v is not None),default=None)


def within(d,used):
    now=time.time()
    return (d['issued']<=now and (d['until'] is None or now<d['until'])
            and 0<=used and (d['limit'] is None or used<d['limit']))


def name(identity,leaf):
    g.require(type(identity) is str and re.fullmatch('[a-f0-9]{32}',identity),'home_work_identity')
    return 'state/home_work/'+identity+'/'+leaf


def _review_file_state(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, getattr(info, 'st_flags', None))


def _matches_review(project, relative, expected):
    """Verify the exact signed receipt before consuming it or reserving a model call."""
    with g._parent(project, relative) as (directory, leaf):
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(fd)
            g.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                      and before.st_uid == os.getuid() and before.st_size <= 16 * 1024 * 1024,
                      'pilot_genesis_regular_owned_file')
            if before.st_size != len(expected):
                return False
            body = stream.read(before.st_size + 1)
            after = os.fstat(fd)
            named = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
            pinned = _review_file_state(before)
            g.require(pinned == _review_file_state(after) == _review_file_state(named),
                      'pilot_genesis_read_changed')
            if body != expected:
                return False
            if before.st_ctime_ns == after.st_ctime_ns == named.st_ctime_ns:
                return True

            # A status timestamp can advance without changing any signed byte.
            # Keep the original inode open. Require a second strict, stable read
            # and an unchanged directory entry before accepting this one receipt.
            confirmed = g.read(project, relative, cap=len(expected))
            final = os.fstat(fd)
            final_name = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
            g.require(pinned == _review_file_state(final) == _review_file_state(final_name)
                      and named.st_ctime_ns == final.st_ctime_ns == final_name.st_ctime_ns,
                      'pilot_genesis_read_changed')
            return confirmed == expected


def fd_open(project,rel):
    with g._parent(project,rel) as (directory,leaf):
        fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
    info=os.fstat(fd)
    g.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid(),
              'home_work_owned_lock')
    return fd


@contextmanager
def locked(project,identity):
    fd=fd_open(project,name(identity,'before-write.lock'))
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        yield
    finally:os.close(fd)


def count(project):
    return len(json.loads(g.read(project,g.LEDGER))['attempts'])


def check(project,authority,*,reserved):
    d=authority['decision']
    identity=d['id']
    g.require(g.read(project,name(identity,'decision.json'))==g.canonical(d) and
              not os.path.lexists(project/name(identity,'revoked.json')) and
              (d['model'],d['settings_sha256'])==selected_model() and
              within(d,count(project)-d['start_count']-int(reserved)),
              'home_work_revoked_expired_or_exhausted')
    guard=fd_open(project,name(identity,'cockpit.lock'))
    try:
        try:fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:raise ValueError('home_work_owner_cockpit_closed')
    finally:os.close(guard)


class Owner:
    def __init__(self,project,build):
        self.project,self.build=project,build
        self.held=None
        self.fd=None

    def enable(self,minutes,limit,purpose,*,identity,connection,policy_ref,model=None,window=None):
        selected_model_name,settings_key=selected_model()
        g.require((minutes is None or type(minutes) is int and minutes>0)
                  and (limit is None or type(limit) is int and limit>0)
                  and (model is None or model==selected_model_name)
                  and (window is None or valid_window(window))
                  and purpose in ('PERSONAL_INFORMATION','CURRENT_ROLE_AND_PERSONAL_INFORMATION'),
                  'home_work_policy_fields')
        project=self.project
        genesis=json.loads(g.read(project,g.GENESIS))
        from config import pilot_installation
        selected=pilot_installation.current(project,genesis)
        install=g.checked_json(project,selected['policy_ref'])
        spent=count(project)
        g.validate_policy(install,installation_id=genesis['installation_id'],
                          build_id=genesis['initial_build_id'],now=int(time.time()))
        if g.personal_policy(install):
            g.require(g.personal_home(self.build) and model==selected_model_name
                      and valid_window(window),'personal_session_scope_required')
            balance=None
        else:
            balance=install['max_cumulative_attempts']-spent
        g.require(selected['build']['build_id']==self.build.identity==identity['build'] and
                  selected['policy_ref']==policy_ref and genesis['installation_id']==identity['installation'] and
                  (balance is None or balance>0) and not json.loads(g.read(project,g.LEDGER))['active_attempt_id'],
                  'home_work_insufficient_installation_capacity')
        limit=earlier(limit,balance)
        g.require(not self.held or not self.public()['active'],'home_work_already_granted')
        self.stop()
        owner=identity['owner']
        key=secrets.token_hex(32)
        now=int(time.time());identity=secrets.token_hex(16)
        decision=dict(version=VERSION,id=identity,installation=genesis['installation_id'],build=self.build.identity,
            purpose=purpose,owner=owner,connection=connection,policy_ref=policy_ref,issued=now,until=earlier(install['expires_at'],None if minutes is None else now+minutes*60),start_count=spent,
            model=selected_model_name,settings_sha256=settings_key,origin_window=window,
            limit=limit,channel=g.digest(key.encode()))
        if json.loads(self.build.review_bytes).get('shared_account')=='green.mixed.home.1':
            from . import mixed_account
            sc=mixed_account.read(project,'scope')
            g.require(limit==6 and spent==0 and purpose=='PERSONAL_INFORMATION' and
                      minutes is not None and minutes<=480 and sc['connection']==connection,'mixed_one_permission')
            decision['until']=min(decision['until'],sc['until'])
        from . import route_pair_account as paired
        if paired.enabled(self.build):
            sc=paired.read(project,'scope')
            g.require(limit==56 and spent==0 and purpose=='PERSONAL_INFORMATION' and
                      minutes is not None and minutes<=480 and sc['connection']==connection,'pair_one_permission')
            decision['until']=min(decision['until'],sc['until'])
        g.require(decision['until'] is None or now<decision['until'],'home_work_installation_expired')
        for leaf in ('before-write.lock','cockpit.lock'):
            g.exclusive(project,name(identity,leaf),b'')
        fd=fd_open(project,name(identity,'cockpit.lock'))
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            g.exclusive(project,name(identity,'decision.json'),g.canonical(decision))
        except BaseException:
            os.close(fd)
            raise
        self.fd=fd
        self.held=decision,key

    def stop(self,expected=None):
        if self.held:
            decision,_=self.held
            g.require(expected is None or expected==decision['id'],'home_work_stale_revoke')
            with locked(self.project,decision['id']):
                try:
                    g.exclusive(self.project,name(decision['id'],'revoked.json'),g.canonical(dict(
                        decision=g.digest(decision),revoked_at_ns=time.time_ns())))
                finally:
                    os.close(self.fd)
                    self.fd=None
                    self.held=None

    def public(self):
        if self.held is None:return None
        d=self.held[0]
        used=count(self.project)-d['start_count']
        active=(within(d,used)
                and not os.path.lexists(self.project/name(d['id'],'revoked.json'))
                and g.read(self.project,name(d['id'],'decision.json'))==g.canonical(d))
        return dict(id=d['id'],until=d['until'],limit=d['limit'],counted=used,active=active,
                    remaining=(None if d['limit'] is None else max(0,d['limit']-used)) if active else 0,purpose=d['purpose'])

    def approval(self,review,turn,role_case,*,branch,design=None):
        g.require(self.held is not None,'home_work_owner_permission_required')
        d,key=self.held
        g.require(not role_case or d['purpose']=='CURRENT_ROLE_AND_PERSONAL_INFORMATION','home_work_role_permission_required')
        with locked(self.project,d['id']):
            check(self.project,dict(decision=d),reserved=False)
            material=dict(decision=d,branch=branch,operation=review['operation'],review=review['review_id'],turn=turn,
                          role_case=role_case,goal=review['goal'],sources=[v['sha256'] for v in review['sources']])
            if design is not None:
                material['design']=design
            material['signature']=hmac.new(bytes.fromhex(key),g.canonical(material),hashlib.sha256).hexdigest()
            g.exclusive(self.project,name(d['id'],'review-'+review['review_id']+'.json'),g.canonical(material))
        return dict(material=material,key=key)


@contextmanager
def entering(project,answer,review,operation,goal,rows):
    global PROCESS
    if type(answer) is not dict or 'home' not in answer:
        yield answer
        return
    g.require(set(answer)=={'home','inner'} and PROCESS is None,'home_work_one_task')
    permit=answer['home'];mat=permit['material'];d=mat['decision'];key=permit['key']
    unsigned={k:v for k,v in mat.items() if k!='signature'}
    g.require(g.digest(key.encode())==d['channel'] and hmac.compare_digest(mat['signature'],
        hmac.new(bytes.fromhex(key),g.canonical(unsigned),hashlib.sha256).hexdigest()) and
        (review,operation,goal,[g.digest(row['raw']) for row in rows])==
        (mat['review'],mat['operation'],mat['goal'],mat['sources']) and
        _matches_review(project,name(d['id'],'review-'+review+'.json'),g.canonical(mat)),
        'home_work_review_changed')
    from config import pilot_layout
    layout=pilot_layout.current(project)
    g.require(layout and (layout.installation_id,layout.build.identity)==(d['installation'],d['build']),
              'home_work_wrong_installation')
    check(project,mat,reserved=False)
    g.exclusive(project,name(d['id'],'used-'+review+'.json'),g.canonical(dict(review=review,operation=operation)))
    token=ACTIVE.set((project,mat))
    PROCESS=operation
    try:yield answer['inner']
    finally:
        PROCESS=None
        ACTIVE.reset(token)


def _dispatch(project,mat):
    if 'design' not in mat:
        return nullcontext()
    from .home_design import dispatch_guard
    return dispatch_guard(project,mat)


def before_reserve(project,operation):
    run=ACTIVE.get()
    if run is None:
        g.require(PROCESS is None,'home_work_foreign_thread')
        return
    held,mat=run
    g.require(held==project and operation['owner_operation_id']==mat['operation'],'home_work_other_operation')
    with locked(project,mat['decision']['id']), case_guard(project,mat), _dispatch(project,mat):
        check(project,mat,reserved=False)


def branch_for(app,job):
    home=app.home
    turn=home.turn(job['turn'])
    actor='personal' if job.get('parent') else job['actor']
    parent=home.prior_job(job['turn'],actor)
    g.require(parent and parent['id']==job.get('parent',job['id']) and not parent.get('stop')
              and (not job.get('parent') or parent.get('child')==job['id'])
              and turn['owner']==home.setting('owner') and turn['conversation']==home.setting('conversation'),
              'home_case_changed')
    return dict(turn=job['turn'],case=parent['id'],actor=actor,work=job['id'],
                conversation=turn['conversation'],location=home.path.parents[1].name,
                context=parent.get('home_context'),thread=turn.get('thread'))


@contextmanager
def case_guard(project,mat,*,observe=False):
    """The signed turn and the exact branch are held through a socket write."""
    b=mat['branch']
    d=mat['decision']
    g.require(b['location'] in ('Green Station data','Online Pizzeria data')
              and b['turn']==mat['turn'] and g.digest(dict(turn=b['turn'],actor=b['actor']))==b['case'],
              'home_branch_scope')
    path=project.parent/b['location']/'Personal Green/home.sqlite'
    info=path.lstat()
    g.require(path.resolve(strict=True)==path and info.st_uid==os.getuid() and info.st_nlink==1
              and stat.S_ISREG(info.st_mode),'home_branch_database')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        g.require(db.execute('PRAGMA journal_mode').fetchone()==('delete',),'home_branch_lock_mode')
        db.execute('BEGIN')
        def raw(value):
            return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
        def load(table,key,col='id'):
            row=db.execute('SELECT body FROM '+table+' WHERE '+col+'=?',(key,)).fetchone()
            g.require(row and raw(json.loads(row[0]))==row[0],'home_branch_record')
            return json.loads(row[0])
        turn=load('turns',b['turn'])
        g.require(g.digest(raw(turn))==b['turn'] and d['owner']==turn['owner']==load('config','owner','name')
                  and b['conversation']==turn['conversation']==load('config','conversation','name'),
                  'home_branch_identity')
        parent=load('jobs',b['case'])
        job=load('jobs',b['work'])
        context=parent.get('home_context')
        g.require(context==b['context'] and turn.get('thread')==b['thread'],'home_scope_changed')
        if context is not None:
            g.require(valid_window(context['window']) and context['model']==d['model']
                      and context['permission']==d['id'] and context['owner']==turn['owner']
                      and context['conversation']==turn['conversation'] and context['thread']==b['thread']
                      and (context['turn']==b['turn'] if 'turn' in context else
                           context['previous']==turn.get('previous_personal')),'home_work_context_changed')
        stop=parent.get('stop')
        g.require(parent['id']==b['case'] and parent['actor']==b['actor'] and
                  job['id']==b['work'] and job['turn']==parent['turn']==b['turn'] and
                  job.get('parent',job['id'])==b['case'] and
                  (parent==job or parent['child']==job['id']) and job['decision']==d['id']
                  and job['operation']==mat['operation'] and job['review']==mat['review']
                  and (job['state']=='SUBMITTED' if not stop else
                       job['state']==parent['state']=='OWNER_STOPPED' and job['stop']==stop),
                  'home_branch_superseded')
        if stop:
            for item in (parent,job):
                before={k:v for k,v in item.items() if k not in ('stop','prior_state')}
                before['state']=item['prior_state']
                g.require(stop['before'][item['id']]==g.digest(raw(before)), 'home_stop_origin')
            g.require(observe and stop['target']['case']==b['case'] and
                      stop['target']['turn']==b['turn'] and stop['target']['owner']==d['owner']
                      and b['work'] in stop['before'],'home_case_stopped')
        yield stop


class DeniedWrite(ValueError):
    """Raised only by the owned write fence before yielding to connection.request."""


def withdrawal(project,mat,stop):
    d=mat['decision']
    path=name(d['id'],'revoked.json')
    if os.path.lexists(project/path):
        raw=g.read(project,path)
        r=json.loads(raw)
        g.require(r==dict(decision=g.digest(d),revoked_at_ns=r['revoked_at_ns'])
                  and raw==g.canonical(r),'home_bad_revocation')
        return 'home_not_sent_revoked',g.digest(raw)
    if stop:
        return 'home_not_sent_stopped',g.digest(stop)
    return None


def fence_name(mat,attempt):
    g.require(re.fullmatch('radik-call:[a-f0-9]{32}',attempt),'home_attempt')
    return name(mat['decision']['id'],'write-'+attempt.split(':')[1]+'.json')


def proof_for(mat,row,wire,withdrawn):
    d=mat['decision']
    return dict(schema='green.home.write_fence.v01',decision=d['id'],owner=d['owner'],
        installation=d['installation'],build=d['build'],branch=mat['branch'],review=mat['review'],
        approval_sha256=g.digest(mat),operation=mat['operation'],attempt=row['attempt_id'],
        pending_sha256=g.digest(row),wire_sha256=wire,pid=os.getpid(),
        disposition=withdrawn[0] if withdrawn else 'WRITE_CLAIMED',
        stop_sha256=withdrawn[1] if withdrawn else None)


@contextmanager
def before_write(project,attempt,connection,wire):
    run=ACTIVE.get()
    if run is None:
        g.require(PROCESS is None,'home_work_foreign_thread')
        yield
        return
    held,mat=run
    d=mat['decision']
    with locked(project,d['id']),case_guard(project,mat,observe=True) as stop:
        ledger=json.loads(g.read(project,g.LEDGER))
        row=ledger['attempts'][-1]
        g.require(held==project and row['attempt_id']==attempt and row['owner_operation_id']==mat['operation']
                  and ledger['active_attempt_id']==attempt and row['outcome']=='PENDING'
                  and g.digest(connection.encode())==d['connection'],'home_work_unbound_dispatch')
        denied=withdrawal(project,mat,stop)
        proof=proof_for(mat,row,wire,denied)
        if denied:
            g.exclusive(project,fence_name(mat,attempt),g.canonical(proof))
            exc=DeniedWrite(denied[0])
            exc.proof=proof
            raise exc
        with _dispatch(project,mat):
            from . import mixed_account
            from . import route_pair_account
            if route_pair_account.active(project):
                route_pair_account.before_write(project,ledger,wire)
            if mixed_account.active(project):
                mixed_account.before_write(project,ledger,wire)
            g.exclusive(project,fence_name(mat,attempt),g.canonical(proof))
            check(project,mat,reserved=True)
            if 'design' in mat:
                g.require(time.time()<mat['design']['until'],'design_signed_terms_expired')
            yield


def confirm_denial(project,row,telemetry):
    """Inside the Budget transaction, before the only PENDING -> FAILED transition."""
    from . import pilot_sessions
    run=ACTIVE.get()
    g.require(run and run[0]==project and row['outcome']=='PENDING','home_no_owned_attempt')
    mat=run[1]
    d=mat['decision']
    current,operation=pilot_sessions.current(project)
    g.require(current and operation['owner_operation_id']==PROCESS==mat['operation']==row['owner_operation_id']
              and operation['build_id']==d['build'] and operation['policy_ref']==d['policy_ref']
              and g.read(project,name(d['id'],'decision.json'))==g.canonical(d)
              and _matches_review(project,name(d['id'],'review-'+mat['review']+'.json'),g.canonical(mat)),
              'home_no_owned_operation')
    with locked(project,d['id']),case_guard(project,mat,observe=True) as stop:
        proof=telemetry['home_fence']
        denied=(('home_not_sent_stopped',g.digest(stop)) if stop and proof['disposition']=='home_not_sent_stopped'
                else withdrawal(project,mat,stop))
        g.require(denied and proof==proof_for(mat,row,telemetry['wire_body_sha256'],denied)
                  and g.read(project,fence_name(mat,row['attempt_id']))==g.canonical(proof),
                  'home_unproved_prewrite')
