"""Retain the checked exhibition prefix before Critic access or dispatch.

A prefix is historical evidence. The original live role run, its request
origins, round and current permission are still required to issue the Critic.
"""
import json
import uuid

from config import pilot_genesis as g
from .contracts import digest, require
from . import pilot_station_queue as queue

SCHEMA = 'radik.station.before_critic.v01'
LABEL = 'preview_shift_critic_checkpoint'


class AccessWait(Exception):
    """The current role reached its access gate without a new reservation."""
    def __init__(self, code, ref, role):
        super().__init__(code)
        self.code, self.ref, self.role = code, ref, role


def _refs(ledger, operation, task):
    return [a for a in ledger['attempts'] if a['owner_operation_id'] == operation and a['round_binding']['task_id'] == task]


def _cells(db, identity, consent):
    rows = db.execute('SELECT cell,grant_id,state,return_id FROM shift_cells WHERE request=? ORDER BY cell', (identity,)).fetchall()
    require(rows and all(grant == consent['id'] and state == 'RETURNED' and returned for _,grant,state,returned in rows),
            'station_checkpoint_unsettled_cells')
    return {cell:returned for cell,_,_,returned in rows}


def _open(db, project, identity):
    from .pilot_station_evidence import read_witness

    row = db.execute('SELECT operation,task,ref FROM shift_critic_prefixes WHERE identity=?', (identity,)).fetchone()
    require(row is not None, 'station_checkpoint_missing')
    operation, task, raw_ref = row
    ref = json.loads(raw_ref)
    expected = 'review/pilot_sessions/' + uuid.UUID(operation).hex + '/child_evidence/' + LABEL + '_' + ref['sha256'] + '.json'
    require(ref['path'] == expected and db.execute('SELECT operation,task,decision FROM claims WHERE identity=?',
        (identity,)).fetchone() == (operation, task, 'ADMITTED'), 'station_checkpoint_origin')
    body = read_witness(ref, lambda path:g.read(project, path))
    require(body['schema'] == SCHEMA and body['operation'] == operation and body['task'] == task and
            body['request']['identity'] == identity, 'station_checkpoint_scope')
    return ref, body


def capture(project, run, request, roles, tree, emit):
    from . import station_shift_grant as grants

    task = run.spec.task_id
    expected = json.loads(run.controller.station_consent_bytes)
    require(run.stage == 2 and (run.pending is None or
            (run.pending._run is run and run.pending.role == 'critic' and id(run.pending) not in run.sender._reserved_role_requests))
            and run.controller.station_projection.tree == g.canonical(tree) and
            roles == [run.station_role_evidence(k) for k in ('orchestrator', 'architect')], 'station_checkpoint_live_products')
    with queue.opened(project) as db:
        grant, ledger = grants.current(db, project, expected, identity=request['identity'], task=task)
        operation = grant['operation']
        attempts = _refs(ledger, operation, task)
        require(ledger['active_attempt_id'] is None and len(attempts) == 2 and all(
            a['role'] == role and a['outcome'] == 'COMPLETED' and a['attempt_id'] == b['host_binding']['observation']['reservation_id']
            for a,b,role in zip(attempts,roles,('orchestrator','architect'),strict=True)) and
            attempts[0]['round_binding'] == attempts[1]['round_binding'] and
            request == queue.execution(db, request['identity'], project=project, operation=operation, task=task),
            'station_checkpoint_claim_or_charges')
        attempted = [a['attempt_id'] for a in attempts]
        cells = _cells(db, request['identity'], expected)
        require(cells == {k:n['return_id'] for k,n in tree['nodes'].items()}, 'station_checkpoint_cell_charge_join')
        body = dict(schema=SCHEMA, operation=operation, task=task, request=request, consent=expected,
                    round_binding=attempts[0]['round_binding'], ledger_head=ledger['ledger_sha256'], attempted=attempted,
                    roles=roles, tree=tree, cells=cells)
        ref = emit(LABEL, body)
        with queue.transaction(db):
            tables(db)
            db.execute('INSERT INTO shift_critic_prefixes(identity,operation,task,ref) VALUES (?,?,?,?)',
                       (request['identity'],operation,task,queue.canonical(ref)))
            actual_ref, actual = _open(db, project, request['identity'])
            require(actual_ref == ref and actual == body, 'station_checkpoint_readback')
    return ref


def verify(project, identity, *, unreserved=False):
    """Replay original public terminal results and scoped cell bodies. Issues no grants."""
    from . import pilot_station_evidence as evidence, station_shift_case as case

    read = lambda name:g.read(project, name)
    with queue.opened(project) as db:
        ref, body = _open(db, project, identity)
        frozen = queue.get(db, identity)
        cells = _cells(db, identity, body['consent'])
        from . import station_shift_grant as grants
        grant, _ = grants.get(db, body['consent']['id'])
        require(grants.binding(grant) == body['consent'] and grant['operation'] == body['operation'] and
                grant['shift'] == frozen['shift'] and db.execute('SELECT grant_id FROM shift_deliveries WHERE identity=?',
                (identity,)).fetchone() == (grant['id'],), 'station_checkpoint_historical_grant')
    ledger = json.loads(read(g.LEDGER))
    state = json.loads(read(g.TASKS))
    task = body['task']
    binding = body['round_binding']
    row = state['tasks'][task]
    started, = [e['operation_round'] for e in row['history'] if e.get('operation_round')]
    req = body['request']
    require(started == binding and binding['round_id'] == req['round_id'] and
            binding['normal_round_scope']['owner_operation_id'] == body['operation'] and
            (req['window'], req['shift'], req['revision'], req['kind']) ==
            (frozen['window'], frozen['shift'], frozen['revision'], frozen['kind']), 'station_checkpoint_historical_round')
    attempts = _refs(ledger, body['operation'], task)
    if unreserved:
        require(len(attempts) == 2 and ledger['active_attempt_id'] is None and ledger['ledger_sha256'] == body['ledger_head'],
                'station_critic_may_be_reserved')
    need = attempts[:2]
    require(len(need) == 2 and all(a['round_binding'] == binding for a in need) and
            [a['attempt_id'] for a in need] == body['attempted'], 'station_checkpoint_historical_attempts')
    sha = req['observation_sha256']
    products, contexts = [], []
    for name, role, attempt in zip(('orchestrator','architect'),body['roles'],need,strict=True):
        product, context, _ = case.checked_role(role, name, row['spec'], sha, read, attempt)
        products.append(product)
        contexts.append(context)
    orch, arch = contexts
    require(orch['sources'] == arch['sources'] and orch['sources'][0]['text'].encode() == frozen['raw'] and
            orch['intake'] == arch['intake'] and orch['intake']['intake_root_ref'] == req['intake_root'] and
            arch['predecessor']['orchestrator'] == products[0] and arch['predecessor']['orchestrator_sha256'] == digest(products[0]),
            'station_checkpoint_source_join')
    window = evidence.capture_material([dict(raw=frozen['raw'],sha256=sha)])
    fingerprint = digest(task)[:24]
    root = 'root:radik:dynamic:' + ':'.join(fingerprint[n:n+8] for n in (0,8,16))
    tree = body['tree']
    from .dynamic_roles import STATION_EVIDENCE_CONTEXTS
    architect, deferred = products[1], []
    if orch['version'] in STATION_EVIDENCE_CONTEXTS:
        architect, deferred = case.funded_candidate(window, architect, tree['policy'], tree['prior_charges'])
    require(tree.get('deferred_checks', []) == deferred, 'station_checkpoint_funded_branches')
    case.engine(window).verify_tree(tree, window, sha, products[0], architect, task, root, reader=read)
    require(cells == body['cells'] == {k:n['return_id'] for k,n in tree['nodes'].items()}, 'station_checkpoint_return_join')
    return dict(ref=ref, window=req['window'], task=task, roles=body['attempted'], root_return=tree['return_id'],
                cells=cells, next_role='critic', critic_attempts=len(attempts)-2, live_authority_restored=False)


def tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS shift_critic_prefixes(
        identity TEXT PRIMARY KEY REFERENCES claims(identity), operation TEXT NOT NULL, task TEXT NOT NULL,
        ref TEXT NOT NULL, phase TEXT NOT NULL DEFAULT 'WAITING', reason TEXT)""")


def status(db, identity):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shift_critic_prefixes'").fetchone():
        return None
    row = db.execute('SELECT phase,reason,ref FROM shift_critic_prefixes WHERE identity=?',(identity,)).fetchone()
    if row and row[0] != 'RESUMED':
        return dict(phase=row[0], reason=row[1], checkpoint_ref=json.loads(row[2]), next_role='critic')
    return None


def blocked(db, grant):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shift_critic_prefixes'").fetchone():
        return False
    return bool(db.execute("SELECT 1 FROM shift_critic_prefixes p JOIN shift_deliveries d USING(identity) "
                           "WHERE d.grant_id=? AND p.phase!='RESUMED' LIMIT 1",(grant,)).fetchone())


def transition(project, identity, ref, before, after, reason):
    with queue.opened(project) as db, queue.transaction(db):
        changed = db.execute('UPDATE shift_critic_prefixes SET phase=?,reason=? WHERE identity=? AND ref=? AND phase=?',
                             (after,reason,identity,queue.canonical(ref),before))
        require(changed.rowcount == 1,'station_critic_choice_consumed')


def critic(project, run, request, roles, tree, emit):
    from . import station_shift_case as case, station_shift_refresh as access
    from .plan_auth import PlanAuthError

    try:
        return case.take_role(run,'critic')
    except PlanAuthError as error:
        if error.code not in ('AUTHORIZATION_REQUIRED','OWNER_REAUTHORIZATION_REQUIRED','EXPLICIT_OWNER_RECOVERY_REQUIRED',
                              'REFRESH_UNCERTAIN','AUTH_REFRESH_OPERATION_REFUSED') or run.pending is None or (
                id(run.pending) in run.sender._reserved_role_requests):
            raise
        # A refused role/expired shift cannot acquire login through this branch.
        access.current_critic(run)
        reason = error.code
    identity = request['identity']
    ref = capture(project,run,request,roles,tree,emit)
    checked = verify(project,identity,unreserved=True)
    require(checked['ref'] == ref,'station_checkpoint_wait_rebound')
    transition(project,identity,ref,'WAITING','WAITING',reason)
    preview = run.sender._local_preview
    if preview.cockpit:
        preview.finish()
        preview.cockpit_message('station_access',task_id=run.spec.task_id,window=request['window'],role='critic',
            code=reason,checkpoint=ref['sha256'],completed_roles=2,returned_cells=len(checked['cells']),
            attempted_pending_role=0,critic_attempts=0)
        choice = preview.cockpit_read('station_access',review_id=ref['sha256'])
    else:
        choice = None
    if choice != 'AUTHORIZE BROWSER LOGIN':
        reason = 'OWNER_DECLINED_LOGIN' if choice == 'KEEP EVIDENCE AND STOP' else 'OWNER_LOGIN_REQUIRED'
        transition(project,identity,ref,'WAITING','STOPPED',reason)
        raise AccessWait(reason,ref,'critic')
    transition(project,identity,ref,'WAITING','LOGIN_STARTED',reason)
    try:
        require(verify(project,identity,unreserved=True)==checked,'station_prefix_changed_before_login')
        access.recover_critic(run, choice)
        require(verify(project,identity,unreserved=True)==checked,'station_prefix_changed_during_login')
    except PlanAuthError as error:
        transition(project,identity,ref,'LOGIN_STARTED','STOPPED',error.code)
        raise AccessWait(error.code,ref,'critic') from error
    transition(project,identity,ref,'LOGIN_STARTED','LOGIN_CONFIRMED',None)
    # Revalidate the exact still-live ticket, then use ordinary reserve/catalog/POST.
    result = case.take_role(run,'critic',existing=run.pending)
    transition(project,identity,ref,'LOGIN_CONFIRMED','RESUMED',None)
    return result
