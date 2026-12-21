"""Renew this installation's existing access only for an admitted station role."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
from pathlib import Path
import sqlite3
import time

from .contracts import require
from . import pilot_station_queue as queue, station_shift_grant as grants

_ROLE = ContextVar('station_role_for_renewal', default=None)


@contextmanager
def role(run):
    token = _ROLE.set((run.sender.project, run.spec.task_id, run.controller.station_consent_bytes))
    try:
        yield
    finally:
        _ROLE.reset(token)


def reserve_renewal(db, project, task, expected, old_expiry):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT identity FROM claims WHERE task=?', (task,)).fetchone()
        require(row is not None, 'station_renewal_unclaimed_case')
        grant, ledger = grants.current(db, project, expected, identity=row[0], task=task)
        require(grant['version'] == 'radik.station.exhibition_shift.v02', 'station_renewal_consent_required')
        require(len(ledger['attempts']) < grant['counted'] + grant['cap'] or
                (ledger['attempts'] and ledger['active_attempt_id'] == ledger['attempts'][-1]['attempt_id']
                 and ledger['attempts'][-1]['round_binding']['task_id'] == task
                 and ledger['attempts'][-1]['outcome'] == 'PENDING'), 'station_renewal_exhausted')
        db.execute("""CREATE TABLE IF NOT EXISTS station_access_renewals(
            grant_id TEXT NOT NULL, expiry INTEGER NOT NULL, task TEXT NOT NULL, outcome TEXT NOT NULL,
            PRIMARY KEY(grant_id,expiry))""")
        require(db.execute('SELECT COUNT(*) FROM station_access_renewals WHERE grant_id=?',
                           (grant['id'],)).fetchone()[0] < grant['cap'], 'station_renewal_limit')
        # The committed reservation precedes OAuth I/O. A process loss cannot replay this refresh.
        db.execute('INSERT INTO station_access_renewals VALUES(?,?,?,?)',
                   (grant['id'], old_expiry, task, 'RESERVED'))
        return grant


@contextmanager
def authorized(project, old_expiry, http):
    from config import pilot_profile
    from .plan_auth import PlanAuthError
    scope = _ROLE.get()
    if scope is None or Path(scope[0]) != Path(project):
        raise PlanAuthError('AUTHORIZATION_REQUIRED', 'grant')
    project, task, grant_bytes = scope
    try:
        context = pilot_profile.current(project)
        require(context is not None and callable(getattr(http, 'bounded_refresh', None)),
                'station_renewal_live_context_required')
        expected = json.loads(grant_bytes)
        with queue.opened(project) as db:
            grant = reserve_renewal(db, project, task, expected, old_expiry)
    except (ValueError, OSError, sqlite3.Error) as exc:
        raise PlanAuthError('AUTH_REFRESH_OPERATION_REFUSED', 'refresh') from exc
    status = 'UNKNOWN'
    try:
        deadline = time.monotonic_ns() + int(min(30, max(0, grant['expires'] - time.time())) * 10**9)
        with http.bounded_refresh(deadline):
            yield
        status = 'SUCCEEDED'
    finally:
        with queue.opened(project) as db, db:
            db.execute("UPDATE station_access_renewals SET outcome=? WHERE grant_id=? AND expiry=? AND outcome='RESERVED'",
                       (status, grant['id'], old_expiry))

# Only the process/thread that owns the open operation can perform an explicit
# Critic login. A checkpoint is evidence and can never populate this binding.
_ACCESS_OWNER = ContextVar('station_access_owner', default=None)


@contextmanager
def session_connection(context, client, grant):
    import os
    import threading
    from config import pilot_profile
    from .plan_auth import PlanAuth
    if not getattr(client.auth,'station_renewal',False):
        yield
        return
    require(_ACCESS_OWNER.get() is None and pilot_profile.current(context.project) is context and
            type(client.auth) is PlanAuth and client.auth.store.root == context.project, 'station_access_session')
    auth = client.auth
    with auth.store.locked() as fd:
        registration = auth._registration(auth.store.read(fd,'registration.json'))
        if registration is None:
            account = None  # Legacy access remains usable without granting in-session account recovery.
        else:
            raw = auth._record(auth.store.read(fd,'connection.json'))
            auth._check_registration(registration,auth._host_record(auth.store.read(fd,'host.json')),raw)
            require(registration['registration_status']=='BOUND' and raw['connection_id']==grant.connection_id,
                    'station_access_connection')
            account = auth._recovery_account(raw)
    if account is None:
        yield
        return
    token = _ACCESS_OWNER.set((context,client,account,os.getpid(),threading.get_ident()))
    try:
        yield
    finally:
        _ACCESS_OWNER.reset(token)


def current_critic(run):
    import os
    import threading
    from config import pilot_profile, pilot_genesis as g
    from .dynamic_roles import DynamicRoleRun
    from . import pilot_state, pilot_sessions
    from .plan_auth import PlanAuthError
    owner = _ACCESS_OWNER.get()
    if owner is None or type(run) is not DynamicRoleRun:
        raise PlanAuthError('STATION_ACCESS_SESSION_REQUIRED','grant')
    context,client,account,pid,thread = owner
    require((pid,thread)==(os.getpid(),threading.get_ident()) and pilot_profile.current(client.project) is context
            and client is run.sender is run.controller.client and run.controller.role_run is run
            and run.stage==2 and run.pending is not None and run.pending._run is run and run.pending.role=='critic'
            and id(run.pending) not in client._reserved_role_requests,'station_access_live_critic')
    run.current()
    expected=json.loads(run.controller.station_consent_bytes)
    with queue.opened(client.project) as db:
        claim=db.execute('SELECT identity FROM claims WHERE task=? AND operation=? AND decision=?',
            (run.spec.task_id,context.owner_admission['owner_operation_id'],'ADMITTED')).fetchone()
        require(claim is not None,'station_access_claim')
        grant,ledger=grants.current(db,client.project,expected,identity=claim[0],task=run.spec.task_id)
    binding=client.budget._task_round
    active=json.loads(g.read(client.project,pilot_state.ACTIVE))
    require(grant['version']==grants.EXHIBITION_V2 and active['operation_ref']==grant['operation_ref'] and active.get('round_ref') is not None
            and active['round_ref']==binding['normal_round_scope']['grant_ref']
            and binding['task_id']==run.spec.task_id and binding['normal_round_scope']['owner_operation_id']==grant['operation']
            and ledger['active_attempt_id'] is None and len(ledger['attempts'])<grant['counted']+grant['cap'],
            'station_access_current_round')
    pilot_sessions.validate_current_round(client.project,binding,for_dispatch=True)
    attempts=[a for a in ledger['attempts'] if a['owner_operation_id']==grant['operation'] and a['round_binding']==binding]
    require([(a['role'],a['outcome']) for a in attempts]==[('orchestrator','COMPLETED'),('architect','COMPLETED')],
            'station_access_unused_critic')
    return account


def recover_critic(run, choice):
    from config.pilot_parent import _browser
    from .plan_auth import PlanAuthError
    require(choice=='AUTHORIZE BROWSER LOGIN','station_access_explicit_choice')
    account=current_critic(run)
    auth=run.sender.auth
    with auth.store.locked() as fd:
        prior=auth._record(auth.store.read(fd,'connection.json'))
        if auth._recovery_account(prior)!=account:
            raise PlanAuthError('STATION_ACCESS_CONNECTION_CHANGED','grant')
    auth.authorize_owner(recovery=True,browser_open=_browser)
    with auth.store.locked() as fd:
        if auth._recovery_account(auth._recovery_grant(fd))!=account:
            raise PlanAuthError('STATION_ACCESS_CONNECTION_CHANGED','grant')
    current_critic(run)
    return auth.access_for_plan(permit_refresh=False)
