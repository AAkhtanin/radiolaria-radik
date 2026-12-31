"""Finite explicit build/policy decisions; history is not live authority.

The genesis inode/UUID and cumulative ledger never change on update. The owned
index is the commit point; immutable preceding bodies are retained. An orphan or
pending publication refuses instead of generating a replacement decision. No
code is approved here: every new build already has independent exact admission.
"""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import stat
import time
import re

from . import pilot_genesis as g

INDEX = 'state/pilot_installation_index.json'
OWNER_LOCK = 'review/direct_plan_passage/owner_start.lock'
BASE = 'review/pilot_installation/'


def assert_administrative_lock(root, descriptor):
    g.require(type(descriptor) is int and descriptor >= 0, 'pilot_installation_lock_descriptor')
    opened = os.fstat(descriptor)
    with g._parent(root, OWNER_LOCK) as (parent, leaf):
        named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        g.require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == named.st_nlink == 1
            and opened.st_uid == os.getuid() and stat.S_IMODE(opened.st_mode) == 0o600
            and (opened.st_dev,opened.st_ino) == (named.st_dev,named.st_ino),
            'pilot_installation_lock_origin')
        probe = os.open(leaf,os.O_RDONLY | os.O_NOFOLLOW,dir_fd=parent)
        try:
            excluded = False
            try:fcntl.flock(probe,fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:excluded = True
            g.require(excluded,'pilot_installation_lock_released')
            fcntl.flock(descriptor,fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:os.close(probe)


@contextmanager
def administrative_lock(root):
    """Same kernel lock as the parent/child route; never delete or age it out."""
    with g._parent(root, OWNER_LOCK, create=True) as (parent, leaf):
        fd = os.open(leaf, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        try:
            info = os.fstat(fd)
            g.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o600, 'pilot_installation_lock_owner')
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield fd
        finally:
            os.close(fd)


def _replace(root, name, value):
    raw = g.canonical(value)
    g.exclusive(root, name + '.pending', raw)
    with g._parent(root, name) as (parent, leaf):
        os.replace(leaf + '.pending', leaf, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)
    g.require(g.read(root, name) == raw, 'pilot_installation_index_readback')


def _json(root, ref, *, canonical_required=True):
    raw = g.checked_bytes(root, ref)
    value = json.loads(raw)
    g.require(not canonical_required or raw == g.canonical(value), 'pilot_installation_canonical')
    return value


def _archive(root, build):
    """Keep exact admitted manifests/reviews, not every old executable tree."""
    identity = g.recheck_build(build)
    prefix = BASE + 'builds/' + identity + '/'
    result = {}
    for name, body in (('BUILD.json', build.manifest_bytes), ('REVIEW.json', build.review_bytes)):
        target = prefix + name
        if (Path(root) / target).exists():
            g.require(g.read(root, target) == body, 'pilot_installation_archive_conflict')
        else:
            g.exclusive(root, target, body)
        result['manifest_ref' if name == 'BUILD.json' else 'review_ref'] = g.reference(target, body)
    return dict(build_id=identity, **result)


def _build(root, record):
    g.require(type(record) is dict and set(record) == {'build_id', 'manifest_ref', 'review_ref'}
        and record['manifest_ref']['path'] == BASE + 'builds/' + record['build_id'] + '/BUILD.json'
        and record['review_ref']['path'] == BASE + 'builds/' + record['build_id'] + '/REVIEW.json',
        'pilot_installation_build_record')
    manifest = _json(root, record['manifest_ref'], canonical_required=False)
    review = _json(root, record['review_ref'], canonical_required=False)
    g.require(record['manifest_ref']['sha256'] == record['build_id'], 'pilot_installation_build_digest')
    declared = review.get('manifest_ref')
    g.require(type(declared) is dict and set(declared) == {'path','sha256','size_bytes'}
        and declared['sha256'] == record['build_id'] and declared['size_bytes'] == record['manifest_ref']['size_bytes'],
        'pilot_installation_historical_review_join')
    g._parts(declared['path'])
    # Historical source review keeps its original code-realm manifest locator.
    # This is custody/validation of material, never execution of archived code.
    g._validate_build_material(manifest, review, review.get('manifest_ref'), review.get('reviewer'))
    return dict(record, source_identity_sha256=g.digest({'runtime/' + name: value
        for name, value in manifest['pins'].items()}))


def _archive_names(root):
    """Finite owned metadata closure; no private state or executable-tree walk."""
    files, directories = set(), set()
    try:
        with g._parent(root, BASE.rstrip('/')) as (parent, leaf):
            top = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                def walk(fd, prefix, depth):
                    g.require(depth <= 3, 'pilot_installation_archive_depth')
                    for name in os.listdir(fd):
                        g.require(type(name) is str and name not in ('.','..') and '/' not in name,
                            'pilot_installation_archive_name')
                        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                        g.require(info.st_uid == os.getuid(), 'pilot_installation_archive_owner')
                        relative = prefix + name
                        if stat.S_ISDIR(info.st_mode):
                            directories.add(relative)
                            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                            try:walk(child, relative+'/', depth+1)
                            finally:os.close(child)
                        else:
                            g.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                                'pilot_installation_archive_file')
                            files.add(relative)
                        g.require(len(files)+len(directories) <= 256, 'pilot_installation_archive_bound')
                walk(top, BASE, 0)
            finally:
                os.close(top)
    except FileNotFoundError:
        return set(), set()
    return files, directories


def current(root, genesis):
    raw = g.read(root, INDEX)
    index = json.loads(raw)
    genesis_ref = g.reference(g.GENESIS, g.canonical(genesis))
    g.require(raw == g.canonical(index) and type(index) is dict
        and set(index) == {'schema', 'genesis_ref', 'initial_build', 'decisions'}
        and index['schema'] == 'radik.pilot_installation_index.v01'
        and index['genesis_ref'] == genesis_ref and type(index['decisions']) is list
        and len(index['decisions']) <= 32 and not (Path(root)/(INDEX+'.pending')).exists(),
        'pilot_installation_index')
    initial = _build(root, index['initial_build'])
    g.require(initial['build_id'] == genesis['initial_build_id'], 'pilot_installation_initial_build')
    builds, policies = {initial['build_id']: initial}, {genesis['policy_ref']['path']: genesis['policy_ref']}
    selected_build, policy_ref, previous, approved_at = initial, genesis['policy_ref'], None, genesis['created_at']
    selections = {None: dict(build=initial, policy_ref=policy_ref, decision_ref=None,
        approved_at=approved_at, counted=0, next_counted=None, operation_count=0,
        operation_prefix_sha256=g.digest(dict(schema='radik.pilot_operation_index.v01',operations=[])),
        next_operation_count=None, next_approved_at=None)}
    files = {initial['manifest_ref']['path'], initial['review_ref']['path']}
    selection_key, previous_count = None, 0
    for sequence, ref in enumerate(index['decisions'], 1):
        row = _json(root, ref)
        g.require(type(row) is dict and set(row) == {'schema', 'genesis_ref', 'sequence', 'kind',
            'previous_ref', 'approved_at', 'build', 'policy_ref', 'owner_decision',
            'counted', 'ledger_head', 'task_state_sha256', 'operation_count', 'operation_prefix_sha256'}
            and row['schema'] == 'radik.pilot_installation_decision.v01' and row['genesis_ref'] == genesis_ref
            and row['sequence'] == sequence and ref['path'] == BASE+'decisions/'+str(sequence)+'.json'
            and row['previous_ref'] == previous and type(row['approved_at']) is int
            and row['approved_at'] >= approved_at and type(row['counted']) is int
            and previous_count <= row['counted']
            and (g.personal_policy(_json(root, policy_ref)) or row['counted'] <= _json(root, policy_ref)['max_cumulative_attempts'])
            and type(row['operation_count']) is int
            and selections[selection_key]['operation_count'] <= row['operation_count']
            and (g.personal_policy(_json(root, policy_ref)) or row['operation_count'] <= 1024)
            and all(type(row[key]) is str and re.fullmatch('[0-9a-f]{64}', row[key])
                for key in ('ledger_head','task_state_sha256','operation_prefix_sha256')), 'pilot_installation_decision')
        selections[selection_key]['next_counted'] = row['counted']
        selections[selection_key]['next_operation_count'] = row['operation_count']
        selections[selection_key]['next_approved_at'] = row['approved_at']
        files.add(ref['path'])
        if row['kind'] == 'BUILD':
            selected_build = _build(root, row['build'])
            g.require(selected_build['build_id'] not in builds and row['policy_ref'] == policy_ref
                and row['owner_decision'] == 'APPROVE BUILD '+selected_build['build_id'],
                'pilot_installation_build_approval')
            builds[selected_build['build_id']] = selected_build
            files.update(selected_build[key]['path'] for key in ('manifest_ref','review_ref'))
        else:
            g.require(row['kind'] == 'POLICY' and row['build'] == {key:selected_build[key]
                for key in ('build_id','manifest_ref','review_ref')}, 'pilot_installation_policy_build')
            policy = _json(root, row['policy_ref'])
            prior = _json(root, policy_ref)
            g.validate_policy(policy, installation_id=genesis['installation_id'],
                build_id=genesis['initial_build_id'], now=row['approved_at'], require_current=True)
            reduced=policy['schema']==g.EXHIBITION_REDUCTION
            if reduced:
                signed_review=_json(root,selected_build['review_ref'],canonical_required=False)
                g.require(signed_review.get('station_schedule_profile')=='radik.exhibition.8h.v01'
                    and g.exhibition_policy(prior) and row['counted']<=g.EXHIBITION_LIMIT<prior['max_cumulative_attempts'],
                    'exhibition_reduction_lineage')
            g.require((reduced or policy['schema'] == (g.EXHIBITION_CHANGE if g.exhibition_policy(prior) else 'radik.mac_pilot.owner_policy.v02'))
                and policy['predecessor_policy_ref'] == policy_ref
                and policy['approved_at'] == row['approved_at']
                and (reduced or policy['max_cumulative_attempts'] >= prior['max_cumulative_attempts'])
                and row['owner_decision'] == policy_approval(policy['max_cumulative_attempts'], policy['expires_at'], reduced=reduced, counted=row['counted']),
                'pilot_installation_policy_approval')
            policy_ref = row['policy_ref']
            g.require(policy_ref['path'] == BASE+'policies/'+str(sequence)+'.json',
                'pilot_installation_policy_locator')
            files.add(policy_ref['path'])
            policies[policy_ref['path']] = policy_ref
        previous, approved_at = ref, row['approved_at']
        selection_key, previous_count = ref['sha256'], row['counted']
        selections[selection_key] = dict(build=selected_build, policy_ref=policy_ref,
            decision_ref=ref, approved_at=approved_at, counted=previous_count,
            next_counted=None, ledger_head=row['ledger_head'], operation_count=row['operation_count'],
            operation_prefix_sha256=row['operation_prefix_sha256'],
            next_operation_count=None, next_approved_at=None)
    actual_files, actual_directories = _archive_names(root)
    expected_directories = set()
    for name in files:
        directory = name.rsplit('/',1)[0]
        while directory != BASE.rstrip('/'):
            expected_directories.add(directory)
            directory = directory.rsplit('/',1)[0]
    g.require(actual_files == files and actual_directories == expected_directories,
        'pilot_installation_uncommitted_archive')
    return dict(index=index, index_bytes=raw, build=selected_build, builds=builds,
        policy_ref=policy_ref, policies=policies, last_decision_ref=previous, approved_at=approved_at,
        selections=selections)


def initialize_archive(root, build):
    """Initial setup only. Repeat exact setup retains all changing user data."""
    with g.setup_lock(root), administrative_lock(root):
        from config import pilot_layout
        _raw, material = pilot_layout._basis(root)
        g.require(g.recheck_build(build) == material['initial_build_id'], 'pilot_initial_build_changed')
        if (Path(root)/INDEX).exists():
            return current(root, material)
        archived = _archive(root, build)
        value = dict(schema='radik.pilot_installation_index.v01',
            genesis_ref=g.reference(g.GENESIS, g.canonical(material)), initial_build=archived, decisions=[])
        g.exclusive(root, INDEX, g.canonical(value))
        return current(root, material)


def policy_approval(maximum, expires_at, *, reduced=False, counted=None):
    if reduced:
        return f'REDUCE LIFETIME LIMIT TO {maximum} AT {counted} CHARGED WITH {maximum-counted} REMAINING UNTIL {expires_at}'
    return 'APPROVE LIMIT '+str(maximum)+' UNTIL '+str(expires_at)


def approve_change(root, build, *, approval, maximum=None, expires_at=None):
    """Deliberate CLI owner decision, never a session/request-side fallback."""
    with g.setup_lock(root), administrative_lock(root) as descriptor:
        material = json.loads(g.read(root, g.GENESIS))
        before = current(root, material)
        from config import pilot_layout
        from app import pilot_state
        with pilot_layout.entered(build, root, administrative_lock_fd=descriptor):
            _selected, ledger, tasks = pilot_state.snapshot(root)
            grants = pilot_state._json(root,pilot_state.INDEX)[1] if (Path(root)/pilot_state.INDEX).exists() else dict(
                schema='radik.normal_grant_index.v02',grants=[])
            operation_index = pilot_state.validate_operations(root,ledger,_selected,grants,None)
            closed_unknown = None
            if (maximum is None and expires_at is None and build.identity != before['build']['build_id']
                    and ledger.get('active_attempt_id') is not None
                    and g.exhibition_policy(_selected['policy'])):
                from app.station_unknown import find_closed
                closed_unknown = find_closed(root,ledger,tasks)
        ledger_bytes, task_bytes = g.read(root,g.LEDGER), g.read(root,g.TASKS)
        g.require(ledger_bytes == g.canonical(ledger) and task_bytes == g.canonical(tasks),
            'pilot_installation_checked_preimage_changed')
        operation_bytes = g.read(root,pilot_state.OPERATIONS) if (Path(root)/pilot_state.OPERATIONS).exists() else g.canonical(operation_index)
        g.require(operation_bytes == g.canonical(operation_index), 'pilot_installation_operation_preimage_changed')
        g.require(ledger.get('genesis_ref') == before['index']['genesis_ref']
            and (ledger.get('active_attempt_id') is None or
                 (closed_unknown and closed_unknown['attempt_id'] == ledger['active_attempt_id']))
            and tasks.get('active_task_id') is None
            and not (Path(root)/'state/normal_session_active.json').exists(),
            'pilot_installation_change_requires_closed_idle_state')
        now, identity = int(time.time()), g.recheck_build(build)
        g.require(now >= before['approved_at'], 'pilot_installation_clock_rollback')
        sequence = len(before['index']['decisions'])+1
        g.require(sequence <= 32, 'pilot_installation_decision_bound')
        if identity != before['build']['build_id']:
            g.require(maximum is None and expires_at is None and approval == 'APPROVE BUILD '+identity,
                'pilot_installation_build_consent_required')
            selected_build, policy_ref, kind = _archive(root, build), before['policy_ref'], 'BUILD'
        else:
            old = _json(root, before['policy_ref'])
            counted=len(ledger['attempts'])
            g.require(not g.personal_policy(old),'personal_use_home_owner_controls')
            reduced=type(maximum) is int and maximum<old['max_cumulative_attempts']
            exhibition=g.exhibition_policy(old)
            g.require(not exhibition or (type(maximum) is int and maximum<=g.EXHIBITION_LIMIT),'exhibition_new_policy_limit')
            g.require(not reduced or (exhibition and maximum==g.EXHIBITION_LIMIT and
                json.loads(build.review_bytes).get('station_schedule_profile')=='radik.exhibition.8h.v01'),'exhibition_reduction_target')
            g.require(type(maximum) is int and maximum>=counted
                and type(expires_at) is int and approval == policy_approval(maximum, expires_at, reduced=reduced, counted=counted),
                'pilot_installation_policy_consent_required')
            policy_schema=g.EXHIBITION_REDUCTION if reduced else (g.EXHIBITION_CHANGE if exhibition else 'radik.mac_pilot.owner_policy.v02')
            policy = dict(old, schema=policy_schema, approved_at=now,
                max_session_attempts=maximum if g.exhibition_policy(old) else 9,
                expires_at=expires_at, max_cumulative_attempts=maximum,
                predecessor_policy_ref=before['policy_ref'], owner_decision='EXPLICIT_LOCAL_POLICY_CHANGE')
            g.validate_policy(policy, installation_id=material['installation_id'],
                build_id=material['initial_build_id'], now=now, require_current=True)
            name = BASE+'policies/'+str(sequence)+'.json'
            body = g.canonical(policy);g.exclusive(root, name, body)
            selected_build = {key:before['build'][key] for key in ('build_id','manifest_ref','review_ref')}
            policy_ref, kind = g.reference(name, body), 'POLICY'
        decision = dict(schema='radik.pilot_installation_decision.v01', genesis_ref=before['index']['genesis_ref'],
            sequence=sequence, kind=kind, previous_ref=before['last_decision_ref'], approved_at=now,
            build=selected_build, policy_ref=policy_ref, owner_decision=approval,
            counted=len(ledger['attempts']), ledger_head=ledger['ledger_sha256'],
            task_state_sha256=g.digest(task_bytes), operation_count=len(operation_index['operations']),
            operation_prefix_sha256=g.digest(operation_bytes))
        name = BASE+'decisions/'+str(sequence)+'.json';body = g.canonical(decision)
        g.exclusive(root, name, body)
        updated = dict(before['index'], decisions=before['index']['decisions']+[g.reference(name,body)])
        g.require(g.read(root,g.LEDGER) == ledger_bytes and g.read(root,g.TASKS) == task_bytes,
            'pilot_installation_state_changed_before_commit')
        current_operations = g.read(root,pilot_state.OPERATIONS) if (Path(root)/pilot_state.OPERATIONS).exists() else g.canonical(operation_index)
        g.require(current_operations == operation_bytes, 'pilot_installation_operation_preimage_changed')
        _replace(root, INDEX, updated)
        return current(root, material)
