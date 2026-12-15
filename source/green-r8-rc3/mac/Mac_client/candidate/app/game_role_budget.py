"""One durable reservation book for four independent Green installations."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import time

from .contracts import canonical, digest, require
from config import pilot_genesis as g, pilot_layout

SCHEMA = 'green.game_shared_role_allowance.v01'
from . import typed_cart

CART_SCHEMA = 'green.shared_cart_role_allowance.v03'
SEATS = ('customer', 'pizzeria', 'bank', 'kitchen')
SCOPE = 'state/game_role_scope.json'
ROLES = ('orchestrator', 'architect', 'critic')


def terms(world, expires, ceiling):
    require(re.fullmatch('portable:[a-f0-9]{32}', world) and type(expires) is int and
            type(ceiling) is int and 3 <= ceiling <= 30, 'game_allowance_shape')
    return dict(schema=SCHEMA, world=world, seats=list(SEATS), role_ceiling=ceiling, expires_at=expires,
                purpose='ONE_LOCAL_TRAINING_CART', drs_roles=0,
                purchase=dict(currency='GAME_EUR', payee='root:radik:pizzeria', minor=6700,
                              items=[['mushroom',4,1425],['lemonade',4,250]], uses=1))


def cart_terms(case, expires, ceiling, installation, build):
    from . import shared_cart_author as author

    author.document(case)
    require(case['version'] in typed_cart.VERSIONS, 'cart_version_required')
    held = {item['item']: item for item in case['items']}
    items = [['mushroom', 1, 1460], ['lemonade', 3, 250]]
    require(re.fullmatch('portable:[a-f0-9]{32}', case['world'])
        and type(expires) is int and type(ceiling) is int and 3 <= ceiling <= 6
        and type(installation) is str and type(build) is str
        and len(held) == len(case['items'])
        and all(held[name]['available'] is True and held[name]['unit_price_minor'] == unit
                for name, _, unit in items), 'cart_allowance_case_terms')
    return dict(schema=CART_SCHEMA, world=case['world'], expires_at=expires, role_ceiling=ceiling,
        installation=installation, build=build, case=case, use=typed_cart.PRODUCT,
        role_seats=dict(customer=ceiling, pizzeria=0, bank=0, kitchen=0, drs=0),
        approved_cart=dict(items=items, currency='GAME_EUR', minor=sum(q * u for _, q, u in items),
                           payee='root:radik:pizzeria', grants_payment=False))


def _cart_table(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cart_terms'").fetchone() is not None


def _approved_cart(db, marker, *, current=False):
    require(_cart_table(db) == (marker is not None), 'cart_allowance_profile_mismatch')
    if marker is None:
        return None
    pin, raw = db.execute('SELECT sha256, body FROM cart_terms').fetchone()
    value = json.loads(raw)
    require(canonical(value) == raw and digest(raw) == marker['approval_sha256'] == pin
        and db.execute('SELECT ceiling,expiry FROM decisions WHERE id=?', (pin,)).fetchone()
            == (value['role_ceiling'], value['expires_at'])
        and db.execute('SELECT world,expiry,ceiling FROM game').fetchone()
            == (value['world'], value['expires_at'], value['role_ceiling'])
        and marker['actor'] == 'customer'
        and all(marker[k] == value[k] for k in ('schema', 'world', 'installation', 'build'))
        and value == cart_terms(value['case'], value['expires_at'], value['role_ceiling'],
                                value['installation'], value['build']), 'cart_allowance_approval_changed')
    require(not current or value['case']['version']==typed_cart.VERSION, 'cart_version_required')
    return value


def path(root):
    root = Path(root)
    require(root.resolve(strict=True)==root and root.is_dir() and root.stat().st_uid==os.getuid(),
            'game_allowance_root')
    return root/'shared_game_budget.sqlite'


@contextmanager
def book(root):
    target = path(root)
    require(target.resolve(strict=True)==target and target.is_file() and target.stat().st_uid==os.getuid()
        and target.stat().st_nlink==1, 'game_allowance_owned_book')
    db = sqlite3.connect(target.as_uri()+'?mode=rw', uri=True, isolation_level=None)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.execute('COMMIT')
    except BaseException:
        if db.in_transaction:
            db.execute('ROLLBACK')
        raise
    finally:
        db.close()


def initialize(root, approved, *, decision, now=None):
    now = int(time.time()) if now is None else now
    cart = approved.get('schema') == CART_SCHEMA
    require(not cart or approved['case']['version']==typed_cart.VERSION, 'cart_version_required')
    expected = (cart_terms(approved['case'], approved['expires_at'], approved['role_ceiling'],
                           approved['installation'], approved['build']) if cart else
                terms(approved['world'], approved['expires_at'], approved['role_ceiling']))
    phrase = 'APPROVE CART ROLES ' if cart else 'APPROVE GAME '
    require(approved == expected and now < approved['expires_at'] and decision == phrase + digest(approved),
            'game_allowance_owner_decision')
    target = path(root)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    os.close(fd)
    with book(root) as db:
        db.execute('CREATE TABLE game(world TEXT PRIMARY KEY, expiry INTEGER NOT NULL, ceiling INTEGER NOT NULL, revoked INTEGER NOT NULL)')
        db.execute('CREATE TABLE decisions(id TEXT PRIMARY KEY, ceiling INTEGER NOT NULL, expiry INTEGER NOT NULL, at INTEGER NOT NULL)')
        db.execute('CREATE TABLE seats(actor TEXT PRIMARY KEY, installation TEXT UNIQUE NOT NULL)')
        db.execute('CREATE TABLE claims(id TEXT PRIMARY KEY, actor TEXT NOT NULL, installation TEXT NOT NULL, operation TEXT NOT NULL, round TEXT NOT NULL, role TEXT NOT NULL, context TEXT NOT NULL, status TEXT NOT NULL, reason TEXT, UNIQUE(actor,round,role))')
        db.execute('INSERT INTO game VALUES(?,?,?,0)', (approved['world'],approved['expires_at'],approved['role_ceiling']))
        db.execute('INSERT INTO decisions VALUES(?,?,?,?)', (digest(approved),approved['role_ceiling'],approved['expires_at'],now))

        if cart:
            db.execute('CREATE TABLE cart_terms(sha256 TEXT PRIMARY KEY, body BLOB NOT NULL)')
            db.execute('INSERT INTO cart_terms VALUES(?,?)', (digest(approved), canonical(approved)))
            db.execute('INSERT INTO seats VALUES(?,?)', ('customer', approved['installation']))


def _current(db, world, now):
    current, expiry, ceiling, revoked = db.execute('SELECT world,expiry,ceiling,revoked FROM game').fetchone()
    require(current == world and not revoked, 'game_allowance_revoked_or_foreign')
    require(now < expiry, 'game_allowance_expired')
    return ceiling


def remaining(db):
    ceiling, = db.execute('SELECT ceiling FROM game').fetchone()
    used, = db.execute("SELECT count(*) FROM claims WHERE status<>'NO_LOCAL_RESERVATION'").fetchone()
    return ceiling - used


def top_up(root, approved, *, decision, now=None):
    now = int(time.time()) if now is None else now
    require(approved == terms(approved['world'],approved['expires_at'],approved['role_ceiling'])
            and decision == 'APPROVE TOP UP ' + digest(approved), 'game_top_up_explicit_decision')
    with book(root) as db:
        _approved_cart(db, None)
        old = _current(db, approved['world'], now)
        expiry, = db.execute('SELECT expiry FROM game').fetchone()
        require(old < approved['role_ceiling'] and approved['expires_at'] == expiry, 'game_top_up_terms_changed')
        db.execute('INSERT INTO decisions VALUES(?,?,?,?)',
                   (digest(approved),approved['role_ceiling'],expiry,now))
        db.execute('UPDATE game SET ceiling=?', (approved['role_ceiling'],))


def revoke(root, world, *, decision):
    require(decision=='REVOKE GAME '+world,'game_revocation_owner_decision')
    with book(root) as db:
        require(db.execute('UPDATE game SET revoked=1 WHERE world=?',(world,)).rowcount==1, 'game_allowance_foreign_world')


def claim(root, world, actor, installation, operation, round_id, role, context, *, now=None, cart_marker=None):
    now = int(time.time()) if now is None else now
    require(actor in SEATS and role in ROLES and re.fullmatch('[a-f0-9]{64}',context) is not None,
            'game_claim_identity')
    identity = 'radik-call:' + digest([world,actor,installation,operation,round_id,role,context])[:32]
    with book(root) as db:
        approved = _approved_cart(db, cart_marker, current=True)
        if approved is not None:
            require(actor == 'customer' and installation == approved['installation'],
                    'cart_allowance_only_admitted_customer')
        _current(db, world, now)
        require(remaining(db)>0, 'game_allowance_exhausted')
        db.execute('INSERT OR IGNORE INTO seats VALUES(?,?)',(actor,installation))
        require(db.execute('SELECT installation FROM seats WHERE actor=?',(actor,)).fetchone()==(installation,),
                'game_allowance_foreign_installation')
        require(db.execute('SELECT id FROM claims WHERE actor=? AND round=? AND role=?',
                   (actor,round_id,role)).fetchone() is None, 'game_claim_replayed_or_held')
        db.execute('INSERT INTO claims VALUES(?,?,?,?,?,?,?,\'HELD\',NULL)',
                   (identity,actor,installation,operation,round_id,role,context))
    return identity


def mark_dispatch(root, world, actor, identity, *, now=None, cart_marker=None):
    now = int(time.time()) if now is None else now
    with book(root) as db:
        approved = _approved_cart(db, cart_marker, current=True)
        if approved is not None:
            require(actor == 'customer' and db.execute('SELECT installation FROM claims WHERE id=? AND actor=?',
                (identity, actor)).fetchone() == (approved['installation'],), 'cart_allowance_dispatch_identity')
        _current(db, world, now)
        require(db.execute("UPDATE claims SET status='MAY_HAVE_DISPATCHED' WHERE id=? AND actor=? AND status='HELD'",
                           (identity,actor)).rowcount==1, 'game_dispatch_replayed_or_unbound')


def note_terminal(root, actor, identity, outcome, *, cart_marker=None):
    with book(root) as db:
        approved = _approved_cart(db, cart_marker)
        if approved is not None:
            require(actor == 'customer' and db.execute('SELECT installation FROM claims WHERE id=? AND actor=?',
                (identity, actor)).fetchone() == (approved['installation'],), 'cart_allowance_terminal_identity')
        status = db.execute('SELECT status FROM claims WHERE id=? AND actor=?',(identity,actor)).fetchone()
        require(status in (('HELD',),('MAY_HAVE_DISPATCHED',)), 'game_terminal_unbound')
        terminal = ('COMPLETED' if outcome=='COMPLETED' and status==('MAY_HAVE_DISPATCHED',)
                    else 'LOCAL_NOT_SENT_COUNTED' if status==('HELD',)
                    else 'DELIVERY_UNRESOLVED')
        db.execute('UPDATE claims SET status=?,reason=? WHERE id=?',(terminal,outcome,identity))


def reconcile_absent(root, project, identity, *, lock_fd):
    """Release only an unstarted claim with no matching local reservation under owner lock."""
    from .pilot_sessions import _lock
    from . import pilot_state
    project = Path(project)
    require(project.parent==root and project.name in SEATS, 'game_reconcile_actor')
    _lock(project, lock_fd)
    proof = json.loads(g.read(project,SCOPE))
    require(not (project/pilot_state.ACTIVE).exists() and not (project/pilot_state.ACTIVE).is_symlink(),
            'game_reconcile_operation_not_closed')
    _selected, ledger, _tasks = pilot_state.snapshot(project)
    require(ledger['active_attempt_id'] is None and ledger['ledger_sha256']==digest(
        {key:value for key,value in ledger.items() if key!='ledger_sha256'})
        and all(row['attempt_id']!=identity for row in ledger['attempts']), 'game_reconcile_local_reservation_exists')
    with book(root) as db:
        require(db.execute("UPDATE claims SET status='NO_LOCAL_RESERVATION',reason='CLOSED_OWNER_LOCK_PROVED_ABSENT' "
                           "WHERE id=? AND actor=? AND installation=? AND status='HELD'",
              (identity,project.name,proof['installation'])).rowcount==1,'game_reconcile_dispatch_or_replay')


def scope(project):
    layout = pilot_layout.current(project)
    if layout is None:
        return None
    review = json.loads(layout.build.review_bytes)
    if review.get('game_role_allowance') != SCHEMA:
        return None
    project = Path(project)
    from . import field_owner_advice
    if field_owner_advice.ordinary(layout):
        marker=project/SCOPE
        require(not marker.exists() and not marker.is_symlink(), 'field_advice_foreign_legacy_scope')
        return None
    require(project.name in SEATS, 'game_allowance_owned_participant')
    marker = json.loads(g.read(project,SCOPE))
    cart = marker.get('schema') == CART_SCHEMA
    expected = {'schema','actor','world','installation','build'} | ({'approval_sha256'} if cart else set())
    require(set(marker)==expected and (review.get('shared_cart_role_allowance')==CART_SCHEMA
            if cart else marker['schema']==SCHEMA)
            and marker['build']==layout.build.identity and marker['actor']==project.name,
            'game_allowance_scope_binding')
    genesis = json.loads(g.read(project,'state/pilot_genesis.json'))
    require(genesis['installation_id']==marker['installation'], 'game_allowance_genesis_binding')
    return project.parent, marker


def _cart_marker(marker):
    return marker if marker['schema'] == CART_SCHEMA else None


def cart_approval(project, *, current=True):
    """Read the installed decision. Historical consumers receive no live allowance."""
    layout = pilot_layout.current(project)
    location = Path(project) / SCOPE
    if (layout is None or json.loads(layout.build.review_bytes).get('shared_cart_role_allowance') != CART_SCHEMA
            or (not location.exists() and not location.is_symlink())):
        return None
    root, marker = scope(project)
    if _cart_marker(marker) is None:
        return None
    with book(root) as db:
        value = _approved_cart(db, marker,current=current)
        if current:
            _current(db, marker['world'], int(time.time()))
        return value


def cart_input(project, goal, profile, criterion, documents, *, current=True):
    from . import shared_cart_author as author

    marked = any(f'"version":"{version}"'.encode() in raw for raw in documents for version in typed_cart.VERSIONS)
    approval = cart_approval(project, current=current)
    if approval is None and not marked:
        return None
    require(approval is not None, 'cart_allowance_required')
    case = approval['case']
    require(documents == [author.document(case)] and
            approval['use'] == typed_cart.PRODUCT and (goal, profile) == (case['question'], 'explain'),
            'cart_allowance_input_binding')
    return approval


def check_remaining(project, required_attempts, *, required=False):
    joined = scope(project)
    require(joined is not None or not required, 'game_allowance_missing')
    if joined is not None:
        root, marker = joined
        with book(root) as db:
            _approved_cart(db, _cart_marker(marker),current=True)
            _current(db, marker['world'], int(time.time()))
            require(remaining(db)>=required_attempts, 'game_allowance_waiting_for_top_up')


def reserve_project(project, operation, binding, role, context):
    from . import home_owner_work
    home_owner_work.before_reserve(project,operation)
    from . import field_owner_advice
    field_owner_advice.boundary(project,'reserve',operation=operation,binding=binding,role=role)
    joined = scope(project)
    if joined is None:
        return None
    root, marker = joined
    return claim(root, marker['world'], marker['actor'], marker['installation'],
                 operation['owner_operation_id'], binding['round_id'], role, context, cart_marker=_cart_marker(marker))


def dispatch_project(project, attempt):
    from . import field_owner_advice
    field_owner_advice.boundary(project,'send',attempt=attempt)
    joined = scope(project)
    if joined:
        root, marker = joined
        mark_dispatch(root, marker['world'], marker['actor'], attempt, cart_marker=_cart_marker(marker))


def settle_project(project, attempt, outcome):
    joined = scope(project)
    if joined:
        root, marker = joined
        ledger = json.loads(g.read(project,g.LEDGER))
        matches = [row for row in ledger['attempts'] if row['attempt_id']==attempt]
        require(len(matches)==1 and matches[0]['outcome']==outcome,
                'game_terminal_local_record_required')
        note_terminal(root, marker['actor'], attempt, outcome, cart_marker=_cart_marker(marker))
