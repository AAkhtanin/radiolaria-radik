"""Process-local portable code/data realms; facts, never session permission.

The trusted installed entry admits its own exact build before APP imports.
An independent empty data root is initialized by pilot_genesis. Runtime consumers
may map the closed logical runtime/ namespace to that checked code root, while
state/workspace remain in the installation's owned data root. No owner-project
fallback, environment override, basename identity or serialized live context.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
import os
from pathlib import Path
import threading

from . import pilot_genesis as genesis

_KEY = object()
_ACTIVE = ContextVar('radik_owned_pilot_layout', default=None)


@dataclass(frozen=True)
class Layout:
    code_root: Path
    data_root: Path
    installation_id: str
    genesis_bytes: bytes
    build: genesis.BuildBinding
    process_id: int
    thread_id: int
    key: object
    mode: str
    administrative_lock_fd: int | None


def _basis(data_root):
    intent_raw = genesis.read(data_root, genesis.INTENT)
    intent = json.loads(intent_raw)
    initial, expected_commit = genesis._initial_values(intent)
    actual = json.loads(genesis.read(data_root, genesis.COMMIT))
    genesis.require(actual == expected_commit, 'pilot_layout_genesis_commit_changed')
    info = Path(data_root).stat()
    genesis.require(intent['root_anchor'] == dict(device=info.st_dev, inode=info.st_ino, uid=info.st_uid),
                    'pilot_data_root_binding_changed')
    raw = genesis.read(data_root, genesis.GENESIS)
    genesis.require(raw == genesis.canonical(initial[genesis.GENESIS]), 'pilot_layout_genesis_changed')
    # The initial policy is a sealed consent record, not a current decision.
    genesis.require(genesis.read(data_root, genesis.POLICY) == genesis.canonical(initial[genesis.POLICY]),
                    'pilot_layout_initial_policy_changed')
    return raw, initial[genesis.GENESIS]


def current(project=None):
    value = _ACTIVE.get()
    if value is None:
        return None
    genesis.require(type(value) is Layout and value.key is _KEY
                    and value.process_id == os.getpid() and value.thread_id == threading.get_ident()
                    and (project is None or Path(project) == value.data_root), 'pilot_layout_origin')
    genesis.require(Path(__file__).absolute() == value.code_root / 'config/pilot_layout.py',
                    'pilot_layout_loaded_origin')
    raw, material = _basis(value.data_root)
    genesis.require(raw == value.genesis_bytes and material['installation_id'] == value.installation_id,
                    'pilot_layout_installation_changed')
    genesis.require(value.mode in ('RUNTIME', 'MATERIAL_ADMIN')
        and (value.administrative_lock_fd is None if value.mode == 'RUNTIME'
            else type(value.administrative_lock_fd) is int), 'pilot_layout_mode')
    _approved_build(value.data_root, value.build, material,
        administrative_lock_fd=value.administrative_lock_fd)
    if value.mode == 'RUNTIME':
        from .pilot_reconciliation import require_normal_entry
        require_normal_entry(value.data_root)
    return value


def task_store_version(project):
    """Storage format follows the checked creation policy, independent of a live grant."""
    value = current(project)
    if value is None:
        return genesis.LEGACY_TASKS
    ref = json.loads(value.genesis_bytes)['policy_ref']
    raw = genesis.read(value.data_root, genesis.POLICY)
    genesis.require(genesis.reference(genesis.POLICY, raw) == ref, 'pilot_initial_store_policy_changed')
    return genesis.task_store_version(json.loads(raw))


def _approved_build(data_root, build, material, *, administrative_lock_fd=None):
    """Historical build approval is distinct from current source-byte use."""
    genesis.build_facts(build)
    from . import pilot_installation
    if administrative_lock_fd is not None:
        pilot_installation.assert_administrative_lock(data_root,administrative_lock_fd)
    if (Path(data_root) / pilot_installation.INDEX).exists():
        selected = pilot_installation.current(data_root, material)
        if administrative_lock_fd is None:
            genesis.require(selected['build']['build_id'] == build.identity
                and genesis.read(data_root, selected['build']['manifest_ref']['path']) == build.manifest_bytes
                and genesis.read(data_root, selected['build']['review_ref']['path']) == build.review_bytes,
                'pilot_layout_build_not_current')
    else:
        # Read-only foundation controls may inspect genesis before the product
        # installer archives its initial approved build. Runtime refuses this.
        genesis.require(material['initial_build_id'] == build.identity,
                        'pilot_layout_update_requires_approved_build_lineage')


def read(project, relative, *, cap=None):
    """Closed two-realm locator. AUTH private storage has its own existing reader."""
    value = current(project)
    genesis.require(value is not None, 'pilot_layout_required')
    from app.station_history_dispatch import observed_file
    return observed_file(project,relative,cap,_realm_read(value,relative,cap))


def _realm_read(value,relative,cap):
    parts = genesis._parts(relative)
    if parts[0] == 'runtime':
        genesis.require(len(parts) > 1, 'pilot_layout_code_file')
        name = '/'.join(parts[1:])
        expected = json.loads(value.build.manifest_bytes)['pins'].get(name)
        for encoded in (value.build.manifest_ref_bytes, value.build.review_ref_bytes):
            ref = json.loads(encoded)
            if name == ref['path']:
                expected = ref['sha256']
        genesis.require(expected is not None, 'pilot_layout_unadmitted_code_file')
        raw = genesis.read(value.code_root, name, cap)
        genesis.require(genesis.digest(raw) == expected, 'pilot_layout_code_bytes_changed')
        return raw
    genesis.require(parts[0] in ('state', 'workspace', 'review'), 'pilot_layout_data_realm')
    return genesis.read(value.data_root, relative, cap)


def path(project, relative):
    """Origin locator only; actual readers still open and verify exact bytes."""
    value = current(project)
    genesis.require(value is not None, 'pilot_layout_required')
    parts = genesis._parts(relative)
    code = parts[0] == 'runtime'
    if code:
        genesis.require(len(parts) > 1, 'pilot_layout_code_file')
        root, names = value.code_root, parts[1:]
        permitted = set(json.loads(value.build.manifest_bytes)['pins'])
        permitted.update(json.loads(item)['path'] for item in
                         (value.build.manifest_ref_bytes, value.build.review_ref_bytes))
        genesis.require('/'.join(names) in permitted, 'pilot_layout_unadmitted_code_file')
    else:
        genesis.require(parts[0] in ('state', 'workspace', 'review'), 'pilot_layout_data_realm')
        root, names = value.data_root, parts
    result = root
    for item in names:
        result /= item
        genesis.require(not result.is_symlink(), 'pilot_layout_path_symlink')
    genesis.require(result.resolve(strict=False).is_relative_to(root), 'pilot_layout_path_escape')
    return result


@contextmanager
def entered(build, data_root, *, administrative_lock_fd=None):
    """A fresh process source realm, without any operation/Model/Root authority."""
    genesis.require(_ACTIVE.get() is None, 'pilot_layout_nested')
    genesis.recheck_build(build)
    code_root, data_root = build.code_root, Path(data_root)
    genesis.require(Path(__file__).absolute() == code_root / 'config/pilot_layout.py',
                    'pilot_layout_loaded_origin')
    raw, material = _basis(data_root)
    _approved_build(data_root, build, material, administrative_lock_fd=administrative_lock_fd)
    value = Layout(code_root, data_root, material['installation_id'], raw, build,
                   os.getpid(), threading.get_ident(), _KEY,
                   'RUNTIME' if administrative_lock_fd is None else 'MATERIAL_ADMIN', administrative_lock_fd)
    token = _ACTIVE.set(value)
    try:
        current(data_root)
        yield value
        current(data_root)
    finally:
        _ACTIVE.reset(token)
