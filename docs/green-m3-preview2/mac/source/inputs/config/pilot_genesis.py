"""Exclusive fresh-install genesis and owner policy for the Mac pilot.

This module performs no AUTH, APP import, session admission or model reservation.
It does not reinterpret legacy ledger versions or reconstruct historical rights.
The pre-import launcher supplies an independently reviewed exact build binding;
owner consent is a separate explicit setup decision. Existing state is never a
fresh installation, including when setup stopped before its final commit.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

GENESIS = 'state/pilot_genesis.json'
INTENT = 'pilot_setup_intent.json'
COMMIT = 'state/pilot_genesis_committed.json'
POLICY = 'state/pilot_owner_policy.json'
LEDGER = 'state/console_model_turns.json'
TASKS = 'workspace/owner_documents/state/dynamic_tasks.json'
VERSION = 'radik.console_turn_ledger.v06'
BLOCKED = {'.git', '.aws', '.ssh', '.codex', '.private', 'private', 'arena', '.env'}
_BUILD_KEY = object()


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def reference(path, raw):
    return dict(path=path, sha256=digest(raw), size_bytes=len(raw))


def _parts(name, *, blocked=None):
    if blocked is None:
        blocked = BLOCKED
    require(type(name) is str and name and not name.startswith('/') and '\\' not in name
            and '\0' not in name and all(p not in ('', '.', '..') and p.lower() not in blocked
            for p in name.split('/')), 'pilot_genesis_owned_path')
    return name.split('/')


@contextmanager
def _parent(root, name, *, create=False):
    root = Path(root)
    require(root.is_absolute() and root == root.resolve(strict=True), 'pilot_genesis_root')
    for p in (root, *root.parents):
        require(not p.is_symlink(), 'pilot_genesis_root_symlink')
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root_info = os.fstat(fd)
        require(stat.S_ISDIR(root_info.st_mode) and root_info.st_uid == os.getuid()
                and (root_info.st_dev, root_info.st_ino) == (root.lstat().st_dev, root.lstat().st_ino),
                'pilot_genesis_root_owner')
        parts = _parts(name)
        for part in parts[:-1]:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                    os.fsync(fd)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            if os.fstat(child).st_uid != os.getuid():
                os.close(child)
                raise ValueError('pilot_genesis_directory_owner')
            os.close(fd)
            fd = child
        yield fd, parts[-1]
        require((root_info.st_dev, root_info.st_ino) == (root.lstat().st_dev, root.lstat().st_ino)
                and not root.is_symlink(), 'pilot_genesis_root_changed')
    finally:
        os.close(fd)


_STATION_ARTIFACT = re.compile(
    r'(?:review/pilot_sessions/[0-9a-f]{32}/child_evidence/'
    r'preview_(?:shift_witness|station_display|station_refusal)_[0-9a-f]{64}'
    r'|review/direct_plan_passage/transport_observations/[0-9]+/(?:public_output|result)_[0-9a-f]{32}'
    r'|workspace/owner_documents/output/[0-9a-f]{32}-[0-9a-f]{64})[.]json'
)


def read(root, name, cap=None):
    if cap is None and not _STATION_ARTIFACT.fullmatch(name):
        cap = 16 * 1024 * 1024
    with _parent(root, name) as (parent, leaf):
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, 'rb') as stream:
            a = os.fstat(stream.fileno())
            require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_uid == os.getuid()
                    and (cap is None or a.st_size <= cap), 'pilot_genesis_regular_owned_file')
            raw = stream.read(a.st_size + 1)
            z = os.fstat(stream.fileno())
            named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        stamp = lambda row: (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
        require(stamp(a) == stamp(z) == stamp(named) and len(raw) == a.st_size,
                'pilot_genesis_read_changed')
        return raw


def exclusive(root, name, raw):
    """Never suppress EEXIST; partial setup reconciliation is explicit below."""
    require(type(raw) is bytes, 'pilot_genesis_write_bytes')
    with _parent(root, name, create=True) as (parent, leaf):
        fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        with os.fdopen(fd, 'wb') as stream:
            require(stream.write(raw) == len(raw), 'pilot_genesis_short_write')
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(parent)
    require(read(root, name) == raw, 'pilot_genesis_write_readback')


def checked_bytes(root, ref):
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}
            and type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256'])
            and type(ref['size_bytes']) is int and ref['size_bytes'] >= 0, 'pilot_genesis_reference')
    raw = read(root, ref['path'])
    require(reference(ref['path'], raw) == ref, 'pilot_genesis_reference_changed')
    return raw


def checked_json(root, ref):
    return json.loads(checked_bytes(root, ref))


@dataclass(frozen=True)
class BuildBinding:
    """Exact independently reviewed input; not consent or execution permission."""
    code_root: Path
    manifest_bytes: bytes
    review_bytes: bytes
    manifest_ref_bytes: bytes
    review_ref_bytes: bytes
    reviewer: str
    _key: object = None

    @property
    def identity(self):
        return digest(self.manifest_bytes)


_STATION_PIN_SYNTAX = ContextVar('station_pin_syntax', default=None)


def _validate_pin_syntax(items, blocked):
    for name, expected in items:
        _parts(name, blocked=blocked)
        require(type(expected) is str and re.fullmatch('[0-9a-f]{64}', expected), 'pilot_genesis_build_pin')


@contextmanager
def station_pin_syntax_scope():
    """Reuse only syntax of identical immutable manifest entries within one station send."""
    checked = lru_cache(maxsize=4)(_validate_pin_syntax)
    token = _STATION_PIN_SYNTAX.set(checked)
    try:
        yield
    finally:
        _STATION_PIN_SYNTAX.reset(token)
        checked.cache_clear()


def _validate_build_material(manifest, review, manifest_ref, reviewer):
    require(type(manifest) is dict and set(manifest) == {'schema', 'platform', 'python', 'pins'}
            and manifest['schema'] == 'radik.mac_pilot.build.v01'
            and manifest['platform'] == dict(system='Darwin', machine='arm64')
            and manifest['python'] == '3.14.5'
            and type(manifest['pins']) is dict and 1 <= len(manifest['pins']) <= 4096,
            'pilot_genesis_build_shape')
    require(type(reviewer) is str and reviewer.startswith('/root/') and reviewer != '/root'
            and review.get('schema') == 'radik.mac_pilot.build_review.v01'
            and review.get('author') == '/root' and review.get('reviewer') == reviewer
            and review.get('status') == 'ACCEPTED_EXACT_PILOT_SOURCE_IMPORT_IO'
            and review.get('manifest_ref') == manifest_ref
            and review.get('model_or_effect_execution_allowed') is False,
            'pilot_genesis_independent_build_review')
    items = manifest['pins'].items()
    checked = _STATION_PIN_SYNTAX.get()
    if checked is None or not all(type(name) is str and type(value) is str for name, value in items):
        _validate_pin_syntax(items, BLOCKED)
    else:
        checked(tuple(items), frozenset(BLOCKED))


def admit_build(code_root, manifest_ref, review_ref, *, reviewer):
    """Called only after the shipped entry's externally pinned pre-import gate."""
    manifest_raw = checked_bytes(code_root, manifest_ref)
    review_raw = checked_bytes(code_root, review_ref)
    manifest, review = json.loads(manifest_raw), json.loads(review_raw)
    _validate_build_material(manifest, review, manifest_ref, reviewer)
    for name, expected in manifest['pins'].items():
        require(type(expected) is str and re.fullmatch('[0-9a-f]{64}', expected), 'pilot_genesis_build_pin')
        require(digest(read(code_root, name)) == expected, 'pilot_genesis_build_changed')
    # Preserve acquired bytes. JSON formatting is not an authorization change,
    # and canonicalizing a body would sever its exact source reference.
    return BuildBinding(Path(code_root), manifest_raw, review_raw,
                        canonical(manifest_ref), canonical(review_ref), reviewer, _BUILD_KEY)


def build_facts(binding):
    """Immutable admitted material only; never a current file/use permission."""
    require(type(binding) is BuildBinding and binding._key is _BUILD_KEY, 'pilot_genesis_build_origin')
    manifest_ref, review_ref = json.loads(binding.manifest_ref_bytes), json.loads(binding.review_ref_bytes)
    manifest, review = json.loads(binding.manifest_bytes), json.loads(binding.review_bytes)
    require(reference(manifest_ref['path'], binding.manifest_bytes) == manifest_ref
        and reference(review_ref['path'], binding.review_bytes) == review_ref,
        'pilot_genesis_build_binding_changed')
    _validate_build_material(manifest, review, manifest_ref, binding.reviewer)
    return manifest, review


def recheck_build(binding):
    manifest, review = build_facts(binding)
    manifest_ref, review_ref = json.loads(binding.manifest_ref_bytes), json.loads(binding.review_ref_bytes)
    current_manifest, current_review = checked_bytes(binding.code_root, manifest_ref), checked_bytes(binding.code_root, review_ref)
    require(current_manifest == binding.manifest_bytes and current_review == binding.review_bytes,
            'pilot_genesis_build_binding_changed')
    for name, expected in manifest['pins'].items():
        require(digest(read(binding.code_root, name)) == expected, 'pilot_genesis_build_changed')
    return binding.identity


EXHIBITION_INITIAL = 'radik.exhibition.owner_policy.v01'
EXHIBITION_CHANGE = 'radik.exhibition.owner_policy.v02'
EXHIBITION_REDUCTION = 'radik.exhibition.cumulative_reduction.v01'
EXHIBITION_LIMIT = 99


PERSONAL_INITIAL = 'green.personal.home_policy.v01'
PERSONAL_TASKS = 'green.personal.home_tasks.v01'
PERSONAL_APPROVAL = 'APPROVE PERSONAL HOME'


def personal_policy(policy):
    return type(policy) is dict and policy.get('schema') == PERSONAL_INITIAL


def personal_home(build):
    review = json.loads(build.review_bytes)
    return (review.get('r10_profile') == 'ordinary' and not review.get('shared_account')
            and review.get('reviewer') == '/root/green_revision_reviewer'
            and review.get('field_owner_advice') == 'green.field_owner_advice.v1'
            and review.get('execution_scope') == 'M6_INFORMATION_ONLY')


LEGACY_TASKS = 'radik.dynamic.task_store.v01'
EXHIBITION_TASKS = 'radik.exhibition.task_store.v01'


def task_store_version(policy):
    if personal_policy(policy):
        return PERSONAL_TASKS
    return EXHIBITION_TASKS if exhibition_policy(policy) else LEGACY_TASKS


def store_limits(version):
    if version == PERSONAL_TASKS:
        # No task or source quota. Keep the normal JSON reader's byte safety bound.
        return (None, None, 16 * 1024 * 1024)
    if version == LEGACY_TASKS:
        return (64, 64, 1048576)
    require(version == EXHIBITION_TASKS, 'task_store_shape')
    # At most one fresh task per counted attempt and four named inputs per task.
    return (666, 4 * 666, 16 * 1024 * 1024)


def exhibition_policy(policy):
    return isinstance(policy, dict) and policy.get('schema') in (EXHIBITION_INITIAL, EXHIBITION_CHANGE, EXHIBITION_REDUCTION)


def validate_policy(policy, *, installation_id, build_id, now, require_current=True):
    changed = type(policy) is dict and policy.get('schema') in ('radik.mac_pilot.owner_policy.v02', EXHIBITION_CHANGE, EXHIBITION_REDUCTION)
    require(type(policy) is dict and set(policy) == ({'schema', 'installation_id', 'initial_build_id',
            'approved_at', 'expires_at', 'max_cumulative_attempts', 'max_session_attempts', 'profiles',
            'E_allowed', 'SAVE_allowed', 'automatic_retry', 'owner_decision'}
            | ({'predecessor_policy_ref'} if changed else set()))
            and policy['schema'] in (PERSONAL_INITIAL, 'radik.mac_pilot.owner_policy.v01', 'radik.mac_pilot.owner_policy.v02', EXHIBITION_INITIAL, EXHIBITION_CHANGE, EXHIBITION_REDUCTION)
            and (policy['schema'] != EXHIBITION_REDUCTION or policy['max_cumulative_attempts']==EXHIBITION_LIMIT)
            and policy['installation_id'] == installation_id and policy['initial_build_id'] == build_id
            and type(policy['approved_at']) is int and policy['approved_at'] >= 0
            and ((policy['expires_at'] is None and policy['max_cumulative_attempts'] is None)
                 if personal_policy(policy) else
                 (type(policy['expires_at']) is int and policy['approved_at'] < policy['expires_at']
                  and type(policy['max_cumulative_attempts']) is int
                  and 3 <= policy['max_cumulative_attempts'] <= (666 if exhibition_policy(policy) else 90)))
            and type(policy['max_session_attempts']) is int and policy['max_session_attempts'] == (policy['max_cumulative_attempts'] if exhibition_policy(policy) else 9)
            and policy['profiles'] == ['compare', 'explain', 'verify']
            and policy['E_allowed'] is False and policy['SAVE_allowed'] is False
            and policy['automatic_retry'] is False
            and policy['owner_decision'] == ('EXPLICIT_LOCAL_POLICY_CHANGE' if changed else 'EXPLICIT_LOCAL_SETUP_APPROVAL'),
            'pilot_genesis_policy')
    if changed:
        prior = policy['predecessor_policy_ref']
        require(type(prior) is dict and set(prior) == {'path','sha256','size_bytes'}
            and type(prior['sha256']) is str and re.fullmatch('[0-9a-f]{64}', prior['sha256'])
            and type(prior['size_bytes']) is int and prior['size_bytes'] > 0,
            'pilot_policy_predecessor_reference')
    require(type(now) is int and now >= policy['approved_at'], 'pilot_genesis_clock_rollback')
    require(not require_current or personal_policy(policy) or now < policy['expires_at'], 'pilot_owner_policy_expired')
    return policy


@contextmanager
def setup_lock(root):
    """Kernel ownership, not an age/PID rule; the persistent lock is not deleted."""
    with _parent(root, 'pilot_setup.lock') as (parent, leaf):
        fd = os.open(leaf, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
                    and stat.S_IMODE(info.st_mode) == 0o600, 'pilot_genesis_lock_owner')
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield fd
        finally:
            os.close(fd)


def _initial_values(intent):
    require(type(intent) is dict and set(intent) == {'schema', 'installation_id', 'build_id', 'owner_policy', 'root_anchor'}
            and intent['schema'] == 'radik.mac_pilot.setup_intent.v01'
            and type(intent['installation_id']) is str
            and str(uuid.UUID(intent['installation_id'])) == intent['installation_id']
            and type(intent['build_id']) is str and re.fullmatch('[0-9a-f]{64}', intent['build_id'])
            and type(intent['owner_policy']) is dict
            and type(intent['root_anchor']) is dict
            and set(intent['root_anchor']) == {'device', 'inode', 'uid'}
            and all(type(x) is int and x >= 0 for x in intent['root_anchor'].values()), 'pilot_genesis_intent')
    policy = dict(intent['owner_policy'], installation_id=intent['installation_id'])
    require(policy.get('schema') in (PERSONAL_INITIAL, 'radik.mac_pilot.owner_policy.v01', EXHIBITION_INITIAL), 'pilot_genesis_initial_policy_version')
    validate_policy(policy, installation_id=intent['installation_id'], build_id=intent['build_id'],
                    now=policy.get('approved_at'), require_current=False)
    genesis = dict(schema='radik.mac_pilot.genesis.v01', installation_id=intent['installation_id'],
                   initial_build_id=intent['build_id'], policy_ref=reference(POLICY, canonical(policy)),
                   created_at=policy['approved_at'], legacy_history_imported=False,
                   root_anchor=dict(intent['root_anchor']))
    genesis_ref = reference(GENESIS, canonical(genesis))
    ledger = dict(version=VERSION, scope='console', installation_id=intent['installation_id'],
                  genesis_ref=genesis_ref, attempts=[], active_attempt_id=None)
    ledger['ledger_sha256'] = digest(ledger)
    tasks = dict(version=task_store_version(policy), selected_task_id=None, active_task_id=None,
                 sources={}, tasks={}, queue=[], sequence=0)
    values = {POLICY: policy, GENESIS: genesis, LEDGER: ledger, TASKS: tasks}
    commit = dict(schema='radik.mac_pilot.genesis_commit.v01', intent_ref=reference(INTENT, canonical(intent)),
                  initial_refs=[reference(name, canonical(value)) for name, value in sorted(values.items())])
    return values, commit


def initialize(root, build, *, max_cumulative_attempts, expires_at, approval, now=None, exhibition=False):
    require(type(exhibition) is bool and (not exhibition or json.loads(build.review_bytes).get('exhibition_policy') == EXHIBITION_INITIAL), 'unreviewed_exhibition_installation')
    """Create one explicit new installation or reconcile its exact unfinished intent.

    Repeated setup returns the committed identity without comparing mutable state
    to empty initial bytes. Runtime v06 validation owns subsequent state changes.
    An unfinished intent may only complete its exact declared deterministic files;
    changed or unrelated data refuses rather than regenerating/resetting identity.
    """
    root = Path(root)
    now = int(time.time()) if now is None else now
    build_id = recheck_build(build)
    personal = max_cumulative_attempts is None and expires_at is None
    require(not personal or (not exhibition and personal_home(build)), 'unreviewed_personal_home')
    require(approval == (PERSONAL_APPROVAL if personal else 'APPROVE ' + str(max_cumulative_attempts)), 'pilot_owner_approval_required')
    with setup_lock(root):
        info = root.lstat()
        anchor = dict(device=info.st_dev, inode=info.st_ino, uid=info.st_uid)
        names = set(os.listdir(root))
        if COMMIT.split('/')[0] in names and (root / COMMIT).exists():
            intent = json.loads(read(root, INTENT))
            values, expected = _initial_values(intent)
            require(intent['root_anchor'] == anchor, 'pilot_data_root_binding_changed')
            require(json.loads(read(root, COMMIT)) == expected, 'pilot_genesis_commit_changed')
            for name in (POLICY, GENESIS):
                require(read(root, name) == canonical(values[name]), 'pilot_genesis_identity_or_policy_changed')
            require(intent['build_id'] == build_id, 'pilot_setup_build_update_requires_reviewed_route')
            require(max_cumulative_attempts == intent['owner_policy']['max_cumulative_attempts']
                    and expires_at == intent['owner_policy']['expires_at'], 'pilot_setup_policy_change_requires_owner_route')
            # Required mutable files must still exist. This observation neither
            # validates their runtime history nor repairs them to empty genesis.
            ledger, tasks = json.loads(read(root, LEDGER)), json.loads(read(root, TASKS))
            require(ledger.get('version') == VERSION
                    and ledger.get('installation_id') == intent['installation_id']
                    and ledger.get('genesis_ref') == reference(GENESIS, canonical(values[GENESIS]))
                    and tasks.get('version') == values[TASKS]['version'],
                    'pilot_setup_existing_state_missing_or_foreign')
            return dict(status='EXISTING_INSTALLATION_PRESERVED', installation_id=intent['installation_id'])
        if INTENT in names:
            intent = json.loads(read(root, INTENT))
            require(set(intent) == {'schema', 'installation_id', 'build_id', 'owner_policy', 'root_anchor'}
                    and intent['schema'] == 'radik.mac_pilot.setup_intent.v01'
                    and intent['build_id'] == build_id
                    and intent['owner_policy']['max_cumulative_attempts'] == max_cumulative_attempts
                    and intent['owner_policy']['expires_at'] == expires_at,
                    'pilot_partial_setup_binding_changed')
            require(intent['root_anchor'] == anchor, 'pilot_data_root_binding_changed')
        else:
            require(not exhibition or (type(max_cumulative_attempts) is int and max_cumulative_attempts <= EXHIBITION_LIMIT), 'exhibition_new_policy_limit')
            require(names == {'pilot_setup.lock'}, 'pilot_existing_data_not_a_fresh_installation')
            identity = str(uuid.uuid4())
            policy = dict(schema=PERSONAL_INITIAL if personal else EXHIBITION_INITIAL if exhibition else 'radik.mac_pilot.owner_policy.v01', installation_id=identity,
                          initial_build_id=build_id, approved_at=now, expires_at=expires_at,
                          max_cumulative_attempts=max_cumulative_attempts, max_session_attempts=max_cumulative_attempts if exhibition else 9,
                          profiles=['compare', 'explain', 'verify'], E_allowed=False, SAVE_allowed=False,
                          automatic_retry=False, owner_decision='EXPLICIT_LOCAL_SETUP_APPROVAL')
            validate_policy(policy, installation_id=identity, build_id=build_id, now=now)
            intent = dict(schema='radik.mac_pilot.setup_intent.v01', installation_id=identity,
                          build_id=build_id, root_anchor=anchor,
                          owner_policy={k: v for k, v in policy.items() if k != 'installation_id'})
            exclusive(root, INTENT, canonical(intent))
        values, commit = _initial_values(intent)
        validate_policy(values[POLICY], installation_id=intent['installation_id'], build_id=build_id, now=now)
        permitted = {INTENT, 'pilot_setup.lock', *values}
        permitted_dirs = {str(p) for name in values for p in Path(name).parents if str(p) != '.'}
        for parent, dirs, files in os.walk(root, followlinks=False):
            for name in dirs:
                path = Path(parent) / name
                require(not path.is_symlink() and str(path.relative_to(root)) in permitted_dirs,
                        'pilot_partial_setup_foreign_directory')
            for name in files:
                path = Path(parent) / name
                require(not path.is_symlink() and str(path.relative_to(root)) in permitted,
                        'pilot_partial_setup_foreign_file')
        # The same held build is reacquired before publishing any genesis state.
        recheck_build(build)
        missing = []
        for name, value in values.items():
            raw = canonical(value)
            if (root / name).exists() or (root / name).is_symlink():
                require(read(root, name) == raw, 'pilot_partial_setup_state_changed')
            else:
                missing.append((name, raw))
        for name, raw in missing:
            exclusive(root, name, raw)
        exclusive(root, COMMIT, canonical(commit))
        return dict(status='NEW_INSTALLATION_GENESIS_COMMITTED', installation_id=intent['installation_id'])
