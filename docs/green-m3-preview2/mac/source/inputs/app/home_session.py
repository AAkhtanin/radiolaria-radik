"""One Home controller. Public readiness observations never carry AUTH."""
import json
import time
from contextlib import nullcontext
from config import pilot_genesis as g
from . import home_owner_work as work, public_documents as p

DEFAULT_MINUTES = None
WAIT = ('WAITING_FOR_CLARIFICATION','WAITING_FOR_PERMISSION','WAITING_FOR_RECONCILIATION','QUEUED')
OPEN = WAIT + ('INTENT_REQUIRED','PREPARING','REVIEWING','SUBMITTED','CLOSING',
    'READING_TERMS','TERMS_FACT_REQUIRED','TERMS_REVIEWED','AUTHOR_PERMISSION_REQUIRED',
    'AUTHOR_REVISION_REQUIRED','AUTHOR_CONTINUATION_REQUIRED','AUTHOR_IN_PROGRESS',
    'DESIGN_IN_PROGRESS','READING_PUBLIC_DOCUMENT','READING_SUPPLIER_DOCUMENT')
ESTIMATE_OPEN=('ROLE_ACTIVE','NEEDS_DETAILS','NEEDS_TARE','NEEDS_TRANSFORM','SOURCE_AVAILABLE',
               'REVIEW_PENDING','ADMISSION_REQUIRED','AUTHOR_REVISION_REQUIRED',
               'PAPER_APPROVAL_REQUIRED','ANSWER_SAVED','OVER_BUDGET','UNRESOLVED')


def probe(app, login=False):
    """Owner event only, under the normal installation and AUTH-only locks."""
    from config import pilot_installation, pilot_layout
    from . import pilot_sessions
    from .plan_auth import PlanAuth, PLAN_SCOPES
    with pilot_installation.administrative_lock(app.project) as fd, pilot_layout.entered(
            app.approved_build,app.project):
        if login:
            from config.pilot_parent import authorize
            _,r=authorize(app.project,fd,recover_auth=True,progress=app.live.auth_progress)
        else:
            with pilot_sessions.auth_preflight(app.project,lock_fd=fd):
                r=PlanAuth(app.project,allow_refresh=False).connection_receipt()
        ok=(r.get('status')=='OWN_PLAN_GRANT_VERIFIED' and r.get('issuer_verified') is True
            and r.get('issued_client_identity_binding_verified') is True and PLAN_SCOPES<=set(r['scopes'])
            and type(r.get('expires_at')) is int and r['expires_at']>time.time()+120)
        return dict(verified=ok,checked=int(time.time()),status=r['status'],
                    until=r.get('expires_at'),connection=g.digest(r['connection_id'].encode()) if ok else None)


def slot(row):
    t=row.get('telemetry',{})
    return dict(attempt=row['attempt_id'],operation=row['owner_operation_id'],outcome=row['outcome'],
        dispatch=t.get('dispatch_may_have_started'),proof=t.get('not_sent_ref'),
        task=row['round_binding']['task_id'],role=row['role'])


def status(conversation):
    from config import pilot_installation
    from . import pilot_state
    app=conversation.cockpit
    value=dict(code='SETUP',maximum=app.maximum,minutes=DEFAULT_MINUTES,now=int(time.time()),
               model=pilot_state.settings()['model'],account=conversation.account)
    if app.phase in ('unconfigured','installing'):
        return value
    try:
        project=app.project
        genesis=json.loads(g.read(project,g.GENESIS))
        selected=pilot_installation.current(project,genesis)
        pol=g.checked_json(project,selected['policy_ref'])
        owner=app.home.domains.owner()
        g.require(selected['build']['build_id']==owner['build']==app.approved_build.identity
                  and owner['installation']==genesis['installation_id'],'home_installation_changed')
        g.validate_policy(pol,installation_id=owner['installation'],build_id=genesis['initial_build_id'],
                          now=value['now'],require_current=False)
        ledger=json.loads(g.read(project,g.LEDGER))
        g.require(ledger['installation_id']==owner['installation'] and
                  ledger['ledger_sha256']==g.digest({k:v for k,v in ledger.items() if k!='ledger_sha256'}),
                  'home_ledger_changed')
        count=len(ledger['attempts'])
        maximum=pol['max_cumulative_attempts']
        active=ledger['active_attempt_id']
        account=conversation.account
        value.update(owner=owner,spent=count,maximum=maximum,available=None if maximum is None else max(0,maximum-count),
                     session_limit=pol['max_session_attempts'],until=pol['expires_at'],
                     exhibition=g.exhibition_policy(pol),slot=slot(ledger['attempts'][-1]) if active else None)
        if active:
            g.require(value['slot']['attempt']==active,'home_slot_changed')
        permission=conversation.owner.public()
        last=ledger['attempts'][-1] if count else {}
        response=last.get('telemetry',{}).get('provider_status')
        category=last.get('telemetry',{}).get('provider_stream_refusal')
        if response in (401,403,429):
            category='PROVIDER_LIMIT' if response==429 else 'PROVIDER_ACCESS'
        refused=(last.get('attempt_id')!=getattr(conversation,'provider_checked',None)
                 and category in ('PROVIDER_ACCESS','PROVIDER_LIMIT'))
        if app.phase=='connecting':code='CONNECTING'
        elif active and value['slot']['outcome']=='UNKNOWN':code='UNRESOLVED'
        elif app.phase not in ('closed','idle') or conversation.job:code='WORKING'
        elif active or (project/pilot_state.ACTIVE).exists():code='UNRESOLVED'
        elif pol['expires_at'] is not None and value['now']>=pol['expires_at']:code='INSTALLATION_EXPIRED'
        elif maximum is not None and count>=maximum:code='EXHAUSTED'
        # The owner must be able to sign in when a previous provider refusal
        # is still visible but the locally checked plan has since expired.
        elif account and (not account['verified'] or account['until']<=value['now']+120):code='CONNECT'
        elif refused:code=category
        elif not account:code='CHECK'
        elif permission and permission['active']:
            grant=conversation.owner.held[0]
            code='READY' if ((grant['model'],grant['settings_sha256'])==work.selected_model()
                             and grant['connection']==account['connection']) else 'CHANGED'
        else:code='ALLOW'
        return dict(value,code=code)
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        return dict(value,code='CHECK_INSTALLATION')


def key(home,job):
    return dict(owner=home.setting('owner'),conversation=home.setting('conversation'),
                actor=job['actor'],turn=job['turn'],case=job['id'],
                child=job.get('child'),decision=job.get('decision'),version=job.get('contracts',{}).get('version'))


def stop_case(conversation,value):
    """Cockpit -> lookup -> generation -> SQLite. Stop the current tree atomically."""
    app=conversation.cockpit
    home=app.home
    p.shape(value,'owner conversation actor turn case child decision version')
    p.require(value['actor'] in ('personal','bank','customer','pizzeria'),'home_stop_actor')
    original=home.turn(value['turn'])
    parent=home.prior_job(value['turn'],value['actor'])
    p.require(parent and key(home,parent)==value and original['owner']==value['owner']
              and original['conversation']==value['conversation'],'home_stale_stop')
    if parent.get('stop'):
        return
    p.require(parent['state'] in OPEN or (hasattr(app,'open_desk') and parent['actor']=='personal'
              and parent['state'] in ESTIMATE_OPEN),'home_case_finished')
    if parent.get('clarification') and parent['state']=='WAITING_FOR_CLARIFICATION' and hasattr(home,'clarification'):
        return home.clarification.stop(parent,value)
    current=conversation.job
    if current and current.get('parent')==parent['id']:
        decision=current['decision']
    else:
        decision=parent.get('decision')
    with home.lookup_lock, (work.locked(app.project,decision) if decision else nullcontext()),home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        items=[parent]
        if parent.get('child'):
            row=db.execute('SELECT body FROM jobs WHERE id=?',(parent['child'],)).fetchone()
            p.require(row,'home_missing_child')
            child=json.loads(row[0])
            p.require(child['parent']==parent['id'] and child['turn']==parent['turn'] and
                      child['id']==parent['child'],'home_stop_child')
            if child['state'] in OPEN:
                items.append(child)
        proof=dict(schema='green.home.case_stop.v01',target=value,at_ns=time.time_ns(),
                   before={item['id']:p.digest(item) for item in items})
        for item in items:
            after=dict(item,prior_state=item['state'],state='OWNER_STOPPED',stop=proof)
            changed=db.execute('UPDATE jobs SET body=? WHERE id=? AND body=?',(p.raw(after),item['id'],p.raw(item)))
            p.require(changed.rowcount==1,'home_stale_stop')
    if current and current['id'] in proof['before']:
        conversation.stopping=True


def inspect(conversation,value):
    """Exact journal read only. It cannot reconcile an UNKNOWN or reissue work."""
    p.shape(value,'turn actor case')
    app=conversation.cockpit
    home=app.home
    parent=home.prior_job(value['turn'],value['actor'])
    p.require(parent and parent['id']==value['case'],'home_wrong_journal')
    ops={parent.get('operation')}
    with home.db() as db:
        for raw, in db.execute("SELECT body FROM jobs WHERE json_extract(body,'$.parent')=?",(parent['id'],)):
            child=json.loads(raw)
            p.require(child['turn']==value['turn'],'home_mixed_journal')
            ops.add(child.get('operation'))
    ledger=json.loads(g.read(app.project,g.LEDGER))
    return dict(case=parent['id'],active=ledger['active_attempt_id'],
        rows=[slot(r) for r in ledger['attempts'] if r['owner_operation_id'] in ops
              or r['attempt_id']==parent.get('prior_attempt')])
