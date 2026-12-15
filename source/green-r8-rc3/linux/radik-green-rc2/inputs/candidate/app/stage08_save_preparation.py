"""One owned SAVE material derivation; current authority is never a saved PASS.

Full history/native computation precedes the short peer lease. Subsequent
consumers use held checked values, not a second mutable-filesystem history pass.
Selected current files and live policy/peer/owner/effect gates remain fresh.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import dataclasses
import enum
import json
import os
from pathlib import Path
import stat
import sys
import threading
import time
import types

from .contracts import canonical, digest, require

_ACTIVE = ContextVar('radik_owned_SAVE_preparation', default=None)


def _function(value):
    """Bind exact callback code, globals/closures using the existing owned guard."""
    from .prepared_dispatch import _function as binding
    # The accepted finite registry treatment avoids snapshotting all sys.modules
    # when an exact guard uses sys.modules. Our own module/parent join is also
    # anchored separately below; ordinary unrelated imports are not proof data.
    return binding(value, historical=True)


def _callback_shape(value):
    """Diagnostic callback storage is not itself an immutable proof input.

    Exact code/closure identities remain bound; actual selected data is checked
    independently after the callback, which receives no prepared consumer view.
    """
    if type(value) is types.MethodType:
        return value.__self__, _callback_shape(value.__func__)
    if type(value) in (types.BuiltinFunctionType, types.BuiltinMethodType):
        return value, getattr(value, '__self__', None)
    require(type(value) is types.FunctionType, 'stage08_prepared_callback_type')
    return (value, value.__code__, id(value.__globals__), value.__globals__,
        id(value.__defaults__), value.__defaults__, id(value.__kwdefaults__), value.__kwdefaults__,
        tuple((cell, id(cell.cell_contents), type(cell.cell_contents), cell.cell_contents)
            for cell in value.__closure__ or ()))


def _read(path, *, project, cap=32*1024*1024):
    path = Path(path)
    project = Path(project)
    require(project.is_absolute() and project.resolve(strict=True) == project
        and path.is_relative_to(project) and path != project and path.resolve(strict=True) == path,
        'stage08_prepared_owned_file')
    directory = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    root_stat = os.fstat(directory)
    try:
        for part in path.relative_to(project).parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory); directory = child
        before = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            'stage08_prepared_file_bound')
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            opened = os.fstat(stream.fileno()); raw = stream.read(cap + 1); after = os.fstat(stream.fileno())
        named = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
        stamp = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink,
            row.st_size, row.st_mtime_ns, row.st_ctime_ns)
        require(stamp(before) == stamp(opened) == stamp(after) == stamp(named)
            and len(raw) == before.st_size, 'stage08_prepared_read_changed')
        current_root = project.lstat()
        require(stat.S_ISDIR(current_root.st_mode)
            and (current_root.st_dev, current_root.st_ino) == (root_stat.st_dev, root_stat.st_ino)
            and project.resolve(strict=True) == project, 'stage08_prepared_root_changed')
    finally:os.close(directory)
    return raw


def _graph_guard(roots, opaque=(), live_capabilities=()):
    """Own exact mutable edges once; guards neither serialize nor revalidate Work."""
    from hedgehog.kernel import effect_firewall_v01 as firewall
    rows, seen, opaque = [], set(), tuple(opaque)
    live_capabilities = tuple(live_capabilities)
    def atom(value):
        if value is None or type(value) in (str, bytes, bool, int, float):
            return 'VALUE', type(value), value
        return 'IDENTITY', type(value), value
    def same(value, expected):
        return type(value) is expected[1] and (value == expected[2]
            if expected[0] == 'VALUE' else value is expected[2])
    def visit(value):
        if value is None or type(value) in (str, bytes, bool, int, float):return
        if any(value is item for item in opaque):return
        if type(value) is object or isinstance(value, enum.Enum):return
        if isinstance(value, Path):
            require(type(value) is type(Path()), 'stage08_prepared_path_type')
            return
        if type(value) in (types.FunctionType, types.MethodType):
            rows.append(('FUNCTION', value, _callback_shape(value)))
            return
        if id(value) in seen:return
        seen.add(id(value))
        if type(value) in (dict, types.MappingProxyType):
            keys = tuple(value)
            require(all(type(key) in (str, int, tuple) for key in keys), 'stage08_prepared_mapping_key')
            entries = tuple((key, atom(value[key])) for key in keys)
            rows.append(('MAP', value, type(value), keys, entries))
            for key, _expected in entries:visit(key);visit(value[key])
        elif type(value) in (list, tuple):
            rows.append(('SEQUENCE', value, type(value), tuple(atom(item) for item in value)))
            for item in value:visit(item)
        elif type(value) in (set, frozenset):
            require(all(type(item) in (str, int, bytes) for item in value), 'stage08_prepared_set')
            rows.append(('SET', value, type(value), frozenset(value)))
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            cls = type(value)
            names = tuple(field.name for field in dataclasses.fields(cls))
            require(cls.__getattribute__ is object.__getattribute__, 'stage08_prepared_record_access')
            if cls is firewall.AdmittedCapabilityV01:
                # The public validator owns provenance/callable/code validation.
                # A fresh effect admission's owner/observer follow the genuine
                # native lifecycle; completed informational admissions stay idle.
                snapshot = firewall.snapshot_admitted_capability_v01(value)
                origin = value._origin
                live = any(value is item for item in live_capabilities)
                require(live or any(origin.owner is item for item in opaque)
                    and origin.start_observer is None, 'stage08_prepared_completed_capability_owner')
                rows.append(('CAPABILITY', value, snapshot, origin, live, origin.owner))
                visit(snapshot)
                names = tuple(name for name in names if name != '_origin')
            fields = tuple((name, atom(object.__getattribute__(value, name))) for name in names)
            layout = tuple((base, name, vars(base)[name]) for base in cls.__mro__
                for name in names if name in vars(base))
            rows.append(('RECORD', value, cls, cls.__mro__, names, fields, layout))
            for name in names:visit(object.__getattribute__(value, name))
        else:
            raise ValueError('stage08_prepared_unsupported_material')
    for root in roots:visit(root)
    origin = os.getpid(), threading.get_ident()
    def check():
        require(origin == (os.getpid(), threading.get_ident()), 'stage08_prepared_origin')
        for row in rows:
            kind, value = row[:2]
            if kind == 'FUNCTION':
                require(_callback_shape(value) == row[2], 'stage08_prepared_callback_changed')
            elif kind == 'CAPABILITY':
                require(value._origin is row[3]
                    and firewall.snapshot_admitted_capability_v01(value) == row[2]
                    and (row[4] or value._origin.owner is row[5]
                        and value._origin.start_observer is None),
                    'stage08_prepared_capability_changed')
            elif kind == 'MAP':
                require(type(value) is row[2] and tuple(value) == row[3]
                    and all(same(value[key], expected) for key, expected in row[4]),
                    'stage08_prepared_material_changed')
            elif kind == 'SEQUENCE':
                require(type(value) is row[2] and len(value) == len(row[3])
                    and all(same(item, expected) for item, expected in zip(value, row[3])),
                    'stage08_prepared_material_changed')
            elif kind == 'SET':
                require(type(value) is row[2] and frozenset(value) == row[3], 'stage08_prepared_material_changed')
            else:
                cls = row[2]
                require(type(value) is cls and cls.__mro__ == row[3]
                    and tuple(field.name for field in dataclasses.fields(cls)
                        if cls is not firewall.AdmittedCapabilityV01 or field.name != '_origin') == row[4]
                    and cls.__getattribute__ is object.__getattribute__
                    and tuple((base, name, vars(base)[name]) for base in cls.__mro__
                        for name in row[4] if name in vars(base)) == row[6]
                    and all(same(object.__getattribute__(value, name), expected) for name, expected in row[5]),
                    'stage08_prepared_material_changed')
    return check, len(rows)


_HOST_VIEWS = ('owning_root_id', 'registry', 'admitted_catalogue', 'current_sources',
    'state_revision', 'catalogue_membership_history', 'completed_work', 'work_attempts',
    'pure_guest_evidence', 'unresolved_starts')


def _host_material(host):
    # Existing public completed-material views; no private native layout is an
    # application cache ABI. This is not the newly created consequential Host.
    return tuple(getattr(host, name) for name in _HOST_VIEWS)


def _same_view(value, expected):
    if type(value) is not type(expected):
        return False
    if value is None or type(value) in (str, int, bool, bytes, float):
        return value == expected
    if type(value) is tuple:
        # Public Host getters return new tuple wrappers around their actual
        # retained objects. Compare those edges, not dataclass value equality.
        return len(value) == len(expected) and all(_same_view(a, b) for a, b in zip(value, expected))
    return value is expected


def _computational_material(session, controller):
    """Actual inputs to the genuine derivation, before any diagnostic callback."""
    store = session.store
    return (session.context, session.scope, session.operation, session.controllers,
        store.state, controller.spec, controller.initial_sources, controller.initial_policy,
        controller._default_policy, controller.family, controller.candidate, controller.program,
        controller.results, controller.common, controller.accepted, controller.accepted.plain,
        controller.final_root, controller.control_source, controller.control_bundle,
        controller.source_reader, controller._policy_reader, controller.source_transition, controller.source_transition_store,
        session.composition.program, session.composition.results, session.composition.common,
        session.composition.bindings, session.composition.baseline, session.final,
        session.archive_result['final'], session.archive_result['common'],
        session.archive_task['permission'], session.archive_task['need'],
        session.archive_task['host'].pure_guest_evidence, session.archive_binding,
        session.retained, session.peer_material)


def _acquisition_identities(session, controller, intake):
    """Live origins cannot be replaced during the first checked derivation."""
    return (session.store, session.context, session.controllers, controller, intake,
        session.composition, session.archive_task, session.archive_result, session.peer,
        session.peer_material, session.scope, session.operation, session.project,
        session.primary, session.operation_id, controller.accepted, controller.family,
        controller.host, controller.source_reader, controller.spec, controller._policy_reader,
        controller.source_transition, controller.source_transition_store,
        session.composition.host, session.archive_task['host'])


def _acquire_code_files(project, manifest):
    """Enroll only bytes matching the already admitted pins and inventory sizes."""
    reference = manifest['source_inventory_ref']
    raw = _read(project/reference['path'], project=project)
    require(digest(raw) == reference['sha256'] and len(raw) == reference['size_bytes'],
        'stage08_prepared_inventory_not_admitted')
    inventory = json.loads(raw)
    rows = {row['path']:row for row in inventory['files']}
    require(len(rows) == len(inventory['files']), 'stage08_prepared_inventory_duplicate')
    files = []
    for name, expected in sorted(manifest['pins'].items()):
        path = project/name
        row = rows.get(str(path))
        require(type(row) is dict and row['sha256'] == expected,
            'stage08_prepared_code_inventory_join')
        raw = _read(path, project=project)
        require(len(raw) == row['size_bytes'] and digest(raw) == expected,
            'stage08_prepared_code_not_admitted')
        files.append((path, raw))
    return tuple(files)


def _capture_derivation_files(*, project, paths, recorded, sources, registry, input_directory,
        task_path, task_bytes, result_path, result_ref, document_bytes, accepted_bytes,
        revision_path, archive_binding):
    """Reconcile first capture with checked values, never a later-file baseline.

    Source/result references come from the genuine derivation. Revision rows are
    separately checked current data: only selected rows describe this action;
    unselected inventory rows confer no authority. Typed successor bytes come
    from actual validated reads recorded in that derivation.
    """
    expected = dict(recorded)
    require(set(registry) == {row['source_ref'] for row in sources}
        and document_bytes == accepted_bytes, 'stage08_prepared_derivation_join')
    for row in sources:
        raw = row['text'].encode('utf-8')
        require(digest(raw) == row['sha256'], 'stage08_prepared_source_derivation_hash')
        path = input_directory/registry[row['source_ref']]
        require(path not in expected or expected[path] == raw, 'stage08_prepared_recorded_source_changed')
        expected[path] = raw
    require(task_path not in expected or expected[task_path] == task_bytes,
        'stage08_prepared_recorded_task_changed')
    expected[task_path] = task_bytes
    expected_archive = Path(archive_binding['path'])
    files = []
    for path in sorted(paths):
        raw = _read(path, project=project)
        if path in expected:
            require(raw == expected[path], 'stage08_prepared_acquisition_changed')
        if path == result_path:
            require(digest(raw) == result_ref['sha256']
                and canonical(json.loads(raw)) == document_bytes,
                'stage08_prepared_result_acquisition_changed')
        if path == revision_path:
            index = json.loads(raw)
            require(type(index) is dict and len(index) <= 64
                and all(type(row) is dict and set(row) == {'revision', 'sha256'}
                    and type(row['revision']) is int and row['revision'] >= 1
                    and type(row['sha256']) is str and len(row['sha256']) == 64
                    for row in index.values()), 'stage08_prepared_current_revision_shape')
            require(all(index.get(row['source_ref']) == dict(revision=row['revision'], sha256=row['sha256'])
                for row in sources), 'stage08_prepared_revision_acquisition_changed')
        if path == expected_archive:
            require(digest(raw) == archive_binding['sha256'], 'stage08_prepared_archive_acquisition_changed')
        files.append((path, raw))
    require({task_path, result_path, revision_path, expected_archive}.issubset(paths)
        and all(input_directory/name in paths for name in registry.values()),
        'stage08_prepared_acquisition_incomplete')
    return tuple(files)


class _PreparedSave:
    def __init__(self, session):
        require(_predicates() == _ANCHOR, 'stage08_prepared_guard_implementation_changed')
        from config import stage08_profile
        from .stage08_session import Stage08Session
        from .dynamic_native import DynamicDocumentController
        from .task_store import TaskStore
        from .intake import ApprovedSourceStore
        from .stage08_effect import validate_final
        from .prepared_dispatch import _ValidatedReads, _read_observers
        require(type(session) is Stage08Session and type(session.store) is TaskStore,
            'stage08_prepared_session_type')
        controller = session.controller()
        require(type(controller) is DynamicDocumentController, 'stage08_prepared_controller_type')
        require(session.primary == controller.spec.task_id
            and session.store.state['selected_task_id'] == session.primary,
            'stage08_prepared_selected_task')
        reader = controller.source_reader
        code = next(item for item in TaskStore.source_reader.__code__.co_consts
            if type(item) is types.CodeType and item.co_name == 'read')
        require(type(reader) is types.FunctionType and reader.__code__ == code
            and reader.__globals__ is TaskStore.source_reader.__globals__
            and reader.__defaults__ is None and reader.__kwdefaults__ is None,
            'stage08_prepared_source_reader')
        cells = dict(zip(reader.__code__.co_freevars, (cell.cell_contents for cell in reader.__closure__ or ())))
        require(set(cells) == {'self', 'spec', 'registry', 'intake'} and cells['self'] is session.store
            and cells['spec'] is controller.spec and type(cells['intake']) is ApprovedSourceStore,
            'stage08_prepared_source_reader')
        self.session, self.controller, self.intake = session, controller, cells['intake']
        self.origin = os.getpid(), threading.get_ident()
        self.closed, self.final_guard = False, None
        self.effect = self.effect_guard = None
        self.started_ns = time.monotonic_ns()
        self.observation=dict(schema='radik.stage08.prepared_material_costs.v02',
            phase='BEFORE_FRESH_PEER',started_ns=self.started_ns,refresh_returned_ns=None,
            phases={name:dict(guard_calls=0,guard_completed=0,guard_wall_ns=0,guard_cpu_ns=0,
                graph_calls=0,graph_completed=0,current_read_calls=0,current_reads=0,current_bytes=0,
                code_read_calls=0,code_reads=0,code_bytes=0,stable_read_calls=0,stable_reads=0,stable_bytes=0)for name in('BEFORE_FRESH_PEER','AFTER_FRESH_PEER')})
        session._save_preparation_observation=self.observation
        store = session.store
        self.acquisition_identities = _acquisition_identities(session, controller, self.intake)
        from . import source_successor
        from hedgehog import work_execution_host_v01 as hosts
        self.host_type = hosts.RootWorkExecutionHostV01
        self.host_properties = tuple((name, vars(self.host_type)[name]) for name in _HOST_VIEWS)
        self.host_property_bindings = tuple(_function(descriptor.fget)
            for _name, descriptor in self.host_properties)
        self.archive_constants = session.archive_result['label'], session.archive_task['document']
        self.composition_constants = session.composition.root_id, session.composition.valid_to
        require(session.peer.material is session.peer_material, 'stage08_prepared_peer_material')
        self.peer_locations = session.peer.recipient, session.peer.recipient.store
        self.peer_callbacks = tuple((value, name, _callback_shape(getattr(value, name))) for value, names in
            ((session.peer, ('current', 'current_use', 'current_valid_until', 'informational_current', 'refresh_for_save', '_pump')),
             (session.peer.recipient, ('check', 'current_pointer', 'status', 'io')),
             (session.peer.recipient.store, ('conflicts',))) for name in names)
        self.reader_locations = (self.intake.project, self.intake.directory, self.intake.state,
            self.intake.dynamic, store.project, store.state_path)
        self.callbacks = (reader, controller.current_policy, controller.clock,
            session.composition.current_reader, session.archive_task['current'], session.emit, session.put)
        self.callback_bindings = tuple(_callback_shape(fn) for fn in self.callbacks)
        self.live_methods = tuple((value, name, _callback_shape(getattr(value, name)))
            for value, names in ((session, ('controller', 'current_documents', 'input_bindings',
                'validate_final', '_authorize_save', 'save_once', 'put', 'emit')),
                (controller, ('current', 'current_policy', 'now')),
                (store, ('result', 'spec', 'source_reader', '_validate', '_validate_full', '_path')),
                (self.intake, ('read',)), (session.composition, ('validate',))) for name in names)
        from . import dynamic_semantics, owner_scenario, stage08_composition, native_document, native_authority
        from . import pure_capability_work
        self.predicates = (Stage08Session.current_documents, Stage08Session.input_bindings,
            Stage08Session.validate_final, Stage08Session._authorize_save, Stage08Session.save_once,
            DynamicDocumentController.current, DynamicDocumentController.current_policy,
            dynamic_semantics.validate_current_family, owner_scenario._checked_result,
            TaskStore.result, TaskStore.spec, TaskStore.source_reader, TaskStore._validate,
            ApprovedSourceStore.read, stage08_composition.CurrentComposition.validate,
            pure_capability_work.pure.validate_pure_guest_evidence_v01,
            pure_capability_work.work.validate_work_continuation_outcome_v01,
            stage08_composition.work.validate_work_program_result_v01,
            native_authority.root_plain, native_authority.root_review,
            native_authority.validate_save_inputs, native_authority.execute_save,
            native_document.CurrentDocumentSource.current, stage08_profile.require_eligible,
            stage08_profile.stable_dependency_refs, stage08_profile.partitioned_dependencies,
            stage08_profile._derived_action_dependencies, stage08_profile.action_dependency_refs,
            stage08_profile._dependency_reference, _read_observers,
            source_successor.read, source_successor.validate,
            *(getattr(value, name) for value, name, _shape in self.peer_callbacks))
        self.predicate_bindings = tuple(_function(fn) for fn in self.predicates)
        self.function_slots = tuple((sys.modules[fn.__module__], fn.__name__, fn)
            for fn in self.predicates if '.' not in fn.__qualname__)
        module_names = {fn.__module__ for fn in self.predicates} | {__name__,
            'app.stage08_session', 'app.stage08_effect', 'app.prepared_dispatch',
            'config.stage08_profile'}
        module_names.update(name.rpartition('.')[0] for name in tuple(module_names) if '.' in name)
        self.modules = tuple((name, sys.modules[name]) for name in sorted(module_names))
        self.method_slots = tuple((cls, name, getattr(cls, name)) for cls, names in (
            (Stage08Session, ('current_documents', 'input_bindings', 'validate_final', '_authorize_save', 'save_once', 'put')),
            (DynamicDocumentController, ('current', 'current_policy', 'now')),
            (TaskStore, ('result', 'spec', 'source_reader', '_validate', '_validate_full', '_path')),
            (ApprovedSourceStore, ('read',)),
            (stage08_composition.CurrentComposition, ('validate',)),
            (native_document.CurrentDocumentSource, ('current', 'sample', 'read_current_v01', '_snapshot_current')),
        ) for name in names)
        self._check_implementations()
        task_bytes = canonical(store.state)
        result_ref = json.loads(canonical(store.state['tasks'][session.primary]['results'][-1]))
        self.registry = dict(cells['registry'])
        selected = stage08_profile.selected(session.project)
        require(selected is not None, 'stage08_prepared_selected_source_required')
        selected_manifest = selected['manifest']
        derivation_hosts = (controller.host, session.archive_task['host'], session.composition.host)
        require(all(type(value) is DynamicDocumentController for value in session.controllers.values()),
            'stage08_prepared_controller_registry')
        opaque = (session, controller, store, self.intake, *derivation_hosts,
            *session.controllers.values(), session.composition.current_reader, session.archive_task['current'])
        before_material = _computational_material(session, controller)
        before_host_views = tuple(tuple(getattr(host, name) for name in _HOST_VIEWS
            if name not in ('current_sources', 'state_revision')) for host in derivation_hosts)
        before_guard, _before_rows = _graph_guard((before_material, before_host_views,
            cells['registry'], self.intake.registry), opaque)
        self.acquisition_graph_rows = _before_rows
        recorder = _ValidatedReads(session.project)
        require(all(var.get() is None for var in recorder.observers), 'stage08_prepared_outer_reader_scope')
        self.read_observers = recorder.observers
        tokens = [(var, var.set(recorder)) for var in recorder.observers]
        try:
            output = session.composition.validate()
            self.output_bytes = canonical(output)
            document = session.current_documents()
            self.document_bytes = canonical(document)
            bindings = session.input_bindings(informational=True)
            self.binding_bytes = canonical(bindings)
            sources = controller.source_reader()
            self.sources_bytes = canonical(sources)
            require(output['input_bindings'] == {key: {name: row[name] for name in ('result_id', 'sha256')}
                for key, row in bindings.items()}, 'stage08_prepared_current_consumption')
            require(session.final is not None and session.final.material.get('purpose') == 'INFORMATIONAL_COMPOSITION',
                'stage08_prepared_informational_predecessor')
            validate_final(session.final, operation_id=session.operation_id, root_id=session.scope['save_root_id'],
                now=int(time.time()), max_bytes=262144, informational=True)
            require(all(session.final.material[name] == output[name] for name in output)
                and session.final.material['sources'] == document['sources']
                and document['sources'] == [{name:row[name] for name in ('source_ref', 'revision', 'sha256')}
                    for row in sources], 'stage08_prepared_informational_derivation_join')
            stage08_profile.require_eligible(session.project)
            from . import source_successor
            transition_records, _latest = source_successor.read(store)
            if controller.source_transition is not None:
                require(controller.source_transition_store is store, 'stage08_prepared_transition_store')
                _tip, transition = source_successor.validate(store, controller.source_transition, sources,
                    statuses=('ACCEPTED',))
                require(transition['task_id'] == session.primary
                    and transition['result_ref'] in store.state['tasks'][session.primary]['results'],
                    'stage08_prepared_transition_result_join')
            before_guard()
            require(_same_view(_computational_material(session, controller), before_material),
                'stage08_prepared_derivation_material_changed')
        finally:
            for var, token in reversed(tokens):var.reset(token)
        # These owned immutable bytes are the checked historical input view.
        # No later history consumer rereads a mutable path through this proof.
        self.held_history = recorder.finish()
        self.informational = session.final
        policy = controller.current_policy()
        require(policy == controller.initial_policy and policy['save_allowed'] is False
            and int(time.time()) < policy['valid_to'], 'stage08_prepared_initial_policy_changed')
        self.policy_bytes = canonical(policy)
        before_guard()
        require(_same_view(_computational_material(session, controller), before_material)
            and all(host is expected for host, expected in zip(
                (controller.host, session.archive_task['host'], session.composition.host), derivation_hosts))
            and all(_same_view(tuple(getattr(host, name) for name in _HOST_VIEWS
                    if name not in ('current_sources', 'state_revision')), expected)
                for host, expected in zip(derivation_hosts, before_host_views)),
            'stage08_prepared_derivation_material_changed')
        self._check_implementations()
        self.valid_to = min(document['valid_to'], session.composition.valid_to,
            self.informational.valid_to, controller.family.scope['valid_to'], controller.initial_policy['valid_to'])
        paths = {store.state_path, self.intake.state,
            store.project/'output'/result_ref['filename'], session.project/'state/console_model_turns.json',
            session.project/'state/task_model_settings.json', session.project/'config/console_model_policy.json',
            session.project/'state/normal_grant_index.json',
            session.project/'state/normal_session_active.json'}
        for filename in self.registry.values():paths.add(self.intake.directory/filename)
        archive_path = Path(session.archive_binding['path'])
        paths.add(archive_path)
        compact = session.context.owner_admission['owner_operation_id'].replace('-', '')
        paths.add(session.project/'state/stage08_operations'/(compact + '.json'))
        paths.add(session.project/session.context.admission_ref['path'])
        for row in stage08_profile.action_dependency_refs(session.context.owner_admission,
                session.context.selected['manifest']):
            paths.add(session.project/row['path'])
        normal = session.project/'state/normal_operations'/(session.operation_id+'.json')
        paths.add(normal)
        successor_index = session.project/source_successor.INDEX
        recorded = dict(self.held_history)
        successor_present = successor_index in recorded
        if successor_present:paths.add(successor_index)
        for reference in transition_records:
            path = session.project/reference['path']
            require(path in recorded and digest(recorded[path]) == reference['sha256'],
                'stage08_prepared_transition_read_missing')
            paths.add(path)
        # Code/predicate changes invalidate this material, even when runtime
        # objects happen to compare equal. Actual loaded callbacks stay admitted.
        self.code_files = _acquire_code_files(session.project, selected_manifest)
        # Stable implementation/history bytes were admitted at OWNER entry.
        # Acquire them against those exact refs; never treat a later arbitrary
        # read as proof of a prior derivation. They are rechecked at source-use
        # boundaries, not repeatedly opened by pure material getters.
        stable=[]
        for reference in stage08_profile.stable_dependency_refs(session.context.owner_admission,selected_manifest):
            path=session.project/reference['path'];raw=_read(path,project=session.project)
            require(len(raw)==reference['size_bytes']and digest(raw)==reference['sha256'],
                'stage08_prepared_stable_dependency_acquisition')
            stable.append((path,raw))
        self.stable_files=tuple(stable)
        self.current_files = _capture_derivation_files(project=session.project, paths=paths,
            recorded=recorded, sources=json.loads(self.sources_bytes), registry=self.registry,
            input_directory=self.intake.directory, task_path=store.state_path, task_bytes=task_bytes,
            result_path=store.project/'output'/result_ref['filename'], result_ref=result_ref,
            document_bytes=self.document_bytes, accepted_bytes=canonical(controller.accepted.plain),
            revision_path=self.intake.state, archive_binding=session.archive_binding)
        self.absent = (self.intake.state.with_suffix('.new'),
            store.project/'state/dynamic_tasks.pending', normal.with_suffix('.json.closed'),
            session.project/(source_successor.INDEX + '.pending'))
        if not successor_present:self.absent += (successor_index,)
        require(all(not path.exists() and not path.is_symlink() for path in self.absent),
            'stage08_prepared_partial_or_closed')
        before_guard()
        require(_same_view(_computational_material(session, controller), before_material)
            and all(host is expected for host, expected in zip(
                (controller.host, session.archive_task['host'], session.composition.host), derivation_hosts))
            and all(_same_view(tuple(getattr(host, name) for name in _HOST_VIEWS
                    if name not in ('current_sources', 'state_revision')), expected)
                for host, expected in zip(derivation_hosts, before_host_views)),
            'stage08_prepared_derivation_material_changed')
        self._check_implementations()
        document_host, archive_host, composition_host = controller.host, session.archive_task['host'], session.composition.host
        self.hosts = (document_host, archive_host, composition_host)
        from hedgehog import work_execution_host_v01 as hosts
        require(all(type(host) is hosts.RootWorkExecutionHostV01 and not host.unresolved_starts
            for host in self.hosts), 'stage08_prepared_completed_Host_required')
        self.host_values = tuple(_host_material(host) for host in self.hosts)
        values = (session.context, session.scope, session.operation, session.controllers,
            store.state, controller.spec, session.peer_material,
            controller.initial_sources, controller.initial_policy, controller._default_policy,
            controller.family, controller.candidate, controller.program, controller.results,
            controller.common, controller.accepted.plain, controller.final_root,
            controller.control_source, controller.control_bundle,
            controller.source_transition, controller.source_transition_store,
            session.composition.program, session.composition.results, session.composition.common,
            session.composition.bindings, session.composition.baseline, self.informational,
            session.archive_result['final'], session.archive_result['common'], session.archive_task['permission'],
            session.archive_task['host'].pure_guest_evidence, session.archive_binding,
            session.retained, self.host_values, self.registry, self.intake.registry)
        require(all(type(value) is DynamicDocumentController for value in session.controllers.values()),
            'stage08_prepared_controller_registry')
        opaque = (session, controller, store, self.intake, *self.hosts, *session.controllers.values(),
            session.composition.current_reader, session.archive_task['current'])
        self.material_guard, self.graph_rows = _graph_guard(values, opaque)
        self.identities = (session.store, session.controllers, controller.accepted, controller.family,
            controller.host, controller.source_reader, session.composition, session.archive_task,
            session.archive_result, session.peer, session.peer_material, controller.elapsed_owner_context,
            session.scope, session.operation, store.state, controller.spec, controller.initial_sources,
            controller.initial_policy, controller._default_policy, controller.program, controller.results,
            controller.common, controller.control_source, controller.control_bundle, controller.final_root,
            session.composition.program, session.composition.results, session.composition.common,
            session.composition.bindings, session.composition.baseline, self.intake.registry,
            session.context, session.project, session.primary, session.operation_id, session.retained,
            controller._policy_reader, session.archive_binding,
            session.archive_task['host'], session.composition.host,
            session.archive_result['final'], session.archive_result['common'], session.archive_task['permission'],
            session.archive_task['need'], session.archive_task['source_binding'], session.archive_task['common'],
            controller.source_transition, controller.source_transition_store)
        self.prepared_at_ns = time.monotonic_ns()
        stage08_profile.require_eligible(session.project)
        self.source_boundary()

    def check(self):
        counters=self.observation['phases'][self.observation['phase']]
        counters['guard_calls']+=1
        wall,cpu=time.monotonic_ns(),time.process_time_ns()
        try:
            self._check()
            counters['guard_completed']+=1
        except BaseException:
            # Refusal permanently invalidates this one-call derivation. A caller
            # cannot catch it, restore an old value and reactivate the proof.
            self.closed = True
            raise
        finally:
            counters['guard_wall_ns']+=time.monotonic_ns()-wall
            counters['guard_cpu_ns']+=time.process_time_ns()-cpu

    def _check(self):
        require(_predicates() == _ANCHOR, 'stage08_prepared_guard_implementation_changed')
        from config import stage08_profile
        from .prepared_dispatch import _read_observers
        s, c = self.session, self.controller
        observed_readers = _read_observers()
        require(len(observed_readers) == len(self.read_observers)
            and all(value is expected and value.get() is None
                for value, expected in zip(observed_readers, self.read_observers)),
            'stage08_prepared_reader_observer_changed')
        observed = (s.store, s.controllers, c.accepted, c.family, c.host, c.source_reader, s.composition,
            s.archive_task, s.archive_result, s.peer, s.peer_material, c.elapsed_owner_context,
            s.scope, s.operation, s.store.state, c.spec, c.initial_sources, c.initial_policy,
            c._default_policy, c.program, c.results, c.common, c.control_source, c.control_bundle,
            c.final_root, s.composition.program, s.composition.results, s.composition.common,
            s.composition.bindings, s.composition.baseline, self.intake.registry,
            s.context, s.project, s.primary, s.operation_id, s.retained, c._policy_reader, s.archive_binding,
            s.archive_task['host'], s.composition.host, s.archive_result['final'], s.archive_result['common'],
            s.archive_task['permission'], s.archive_task['need'], s.archive_task['source_binding'], s.archive_task['common'],
            c.source_transition, c.source_transition_store)
        require(not self.closed and self.origin == (os.getpid(), threading.get_ident())
            and len(observed) == len(self.identities)
            and all(value is expected for value, expected in zip(observed, self.identities))
            and s.controller() is c and stage08_profile.current(s.project) is s.context,
            'stage08_prepared_live_identity')
        require((s.archive_result['label'], s.archive_task['document']) == self.archive_constants
            and (s.composition.root_id, s.composition.valid_to) == self.composition_constants
            and s.peer.material is s.peer_material
            and s.peer.recipient is self.peer_locations[0]
            and s.peer.recipient.store is self.peer_locations[1]
            and all(_callback_shape(getattr(value, name)) == shape for value, name, shape in self.peer_callbacks),
            'stage08_prepared_live_consumer_changed')
        self._check_implementations()
        counters=self.observation['phases'][self.observation['phase']]
        counters['graph_calls']+=1
        self.material_guard()
        counters['graph_completed']+=1
        require(all(vars(type(self.hosts[0])).get(name) is descriptor
                for name, descriptor in self.host_properties)
            and all(_same_view(_host_material(host), expected)
                for host, expected in zip(self.hosts, self.host_values)),
            'stage08_prepared_Host_changed')
        for path, raw in self.current_files:
            counters['current_read_calls']+=1
            observed_bytes=_read(path, project=s.project)
            counters['current_reads']+=1;counters['current_bytes']+=len(observed_bytes)
            require(observed_bytes == raw, 'stage08_prepared_current_dependency_changed')
        require(all(not path.exists() and not path.is_symlink() for path in self.absent),
            'stage08_prepared_partial_or_closed')
        require(int(time.time()) < self.valid_to, 'stage08_prepared_material_expired')
        if self.final_guard is not None:self.final_guard()
        if self.effect_guard is not None:
            effect = self.effect
            require(all(value is expected for value, expected in zip(
                (effect.reader, effect.validator, effect.source_reader, effect.consent_reader,
                    effect.sink, effect.source, effect._admitted_save), self.effect_identities)),
                'stage08_prepared_effect_callback_changed')
            require(effect.project == s.project and effect.output == self.effect_output
                and effect.isolated is self.effect_isolated
                and effect.scope is self.effect_scope and effect.scope_ref is self.effect_scope_ref
                and effect.scope_raw is self.effect_scope_raw
                and tuple(getattr(effect, name) for name in self.effect_baseline_fields) == self.effect_baseline_values
                and effect.quota is self.quota
                and all(_callback_shape(getattr(effect, name)) == shape
                    for name, shape in self.effect_methods), 'stage08_prepared_effect_changed')
            if self.quota is not None:
                require(tuple(getattr(self.quota, name) for name in self.quota_locations) == self.quota_expected_locations
                    and all(_callback_shape(getattr(self.quota, name)) == shape
                        for name, shape in self.quota_methods), 'stage08_prepared_quota_changed')
                self.quota_guard()
            require(tuple(_callback_shape(getattr(effect.source, name)) for name in
                ('source_reader', 'policy_reader', 'clock', 'current', 'sample',
                 'read_current_v01', '_snapshot_current')) == self.effect_source_bindings
                and effect.source.task_id == self.effect_source_task,
                'stage08_prepared_effect_source_changed')
            self.effect_guard()
            require(self.pending is not None or effect.pending is None,
                'stage08_prepared_pending_changed')
            if self.pending is not None:
                require(effect.pending is self.pending and effect.pending['job'] is self.pending_job
                    and effect.pending['effect_host'] is self.pending_host
                    and all(effect.pending[name] is expected for name, expected in self.pending_roots),
                    'stage08_prepared_pending_changed')
                self.pending_guard()

    def _check_implementations(self):
        s, c = self.session, self.controller
        require(_same_view(_acquisition_identities(s, c, self.intake), self.acquisition_identities),
            'stage08_prepared_acquisition_origin_changed')
        require(self.host_type.__getattribute__ is object.__getattribute__
            and all(vars(self.host_type).get(name) is descriptor for name, descriptor in self.host_properties)
            and tuple(_function(descriptor.fget) for _name, descriptor in self.host_properties)
                == self.host_property_bindings, 'stage08_prepared_Host_reader_changed')
        require((self.intake.project, self.intake.directory, self.intake.state, self.intake.dynamic,
            s.store.project, s.store.state_path) == self.reader_locations,
            'stage08_prepared_reader_location_changed')
        require(all(getattr(cls, name) is method for cls, name, method in self.method_slots),
            'stage08_prepared_predicate_changed')
        require(all(sys.modules.get(name) is module and ('.' not in name
            or getattr(sys.modules.get(name.rpartition('.')[0]), name.rpartition('.')[2], None) is module)
            for name, module in self.modules)
            and all(getattr(module, name, None) is fn for module, name, fn in self.function_slots),
            'stage08_prepared_import_changed')
        callbacks = (c.source_reader, c.current_policy, c.clock, s.composition.current_reader,
            s.archive_task['current'], s.emit, s.put)
        require(tuple(_callback_shape(fn) for fn in callbacks) == self.callback_bindings
            and all(_callback_shape(getattr(value, name)) == shape for value, name, shape in self.live_methods)
            and all(_callback_shape(getattr(value, name)) == shape for value, name, shape in self.peer_callbacks),
            'stage08_prepared_callback_changed')
        require(tuple(_function(fn) for fn in self.predicates) == self.predicate_bindings,
            'stage08_prepared_predicate_changed')

    def source_boundary(self):
        """Read exact executable files at grant/dispatch/execution, not getters.

        Nested consumers use admitted loaded callbacks and held checked material.
        They never import or consume a mutable historical body through this view.
        A callback inherits no proof. Live callback locations and selected current
        data are checked on every re-entry; these explicit use boundaries also
        reject changed on-disk executable dependencies.
        """
        self.check()
        for path, raw in self.code_files:
            counters=self.observation['phases'][self.observation['phase']]
            counters['code_read_calls']+=1
            observed_bytes=_read(path, project=self.session.project)
            counters['code_reads']+=1;counters['code_bytes']+=len(observed_bytes)
            require(observed_bytes == raw, 'stage08_prepared_executable_changed')
        for path,raw in self.stable_files:
            counters=self.observation['phases'][self.observation['phase']]
            counters['stable_read_calls']+=1
            observed_bytes=_read(path,project=self.session.project)
            counters['stable_reads']+=1;counters['stable_bytes']+=len(observed_bytes)
            require(observed_bytes==raw,'stage08_prepared_stable_dependency_changed')
        self.check()

    def bind_effect(self, effect):
        from .stage08_effect import Stage08Effect
        self.check()
        require(self.effect is None and type(effect) is Stage08Effect
            and effect.project == self.session.project, 'stage08_prepared_effect_identity')
        self.effect_identities = (effect.reader, effect.validator, effect.source_reader,
            effect.consent_reader, effect.sink, effect.source, effect._admitted_save)
        from .native_document import CurrentDocumentSource
        require(type(effect.source) is CurrentDocumentSource,
            'stage08_prepared_effect_source_type')
        self.effect_source_bindings = tuple(_callback_shape(getattr(effect.source, name)) for name in
            ('source_reader', 'policy_reader', 'clock', 'current', 'sample',
             'read_current_v01', '_snapshot_current'))
        self.effect_source_task = effect.source.task_id
        self.effect_output, self.effect_isolated = effect.output, effect.isolated
        self.effect_scope, self.effect_scope_ref, self.effect_scope_raw = effect.scope, effect.scope_ref, effect.scope_raw
        self.effect_baseline_fields = ('_prepared_informational', '_prepared_result_id', '_prepared_material_sha256',
            '_prepared_inputs', '_content_sha256', 'elapsed_authorization', 'started', 'deadline')
        self.effect_baseline_values = tuple(getattr(effect, name) for name in self.effect_baseline_fields)
        require(effect.quota is None, 'stage08_prepared_quota_already_created')
        self.quota = None
        self.pending = None
        self.effect_methods = tuple((name, _callback_shape(getattr(effect, name))) for name in
            ('_current_result', '_policy', '_policy_for', '_grant', '_dispatch', '_verify_receipt', 'save'))
        self.effect_guard, _count = _graph_guard((effect.scope, effect.scope_ref, effect.scope_raw,
            effect.consent_reader, effect._admitted_save), opaque=(self, self.session),
            live_capabilities=(effect._admitted_save,))
        self.effect = effect

    def sources(self):
        self.check()
        if self.controller._policy_reader is None:
            policy = self.controller.current_policy()
        else:
            with self.callback():policy = self.controller.current_policy()
        require(canonical(policy) == self.policy_bytes and policy['save_allowed'] is False
            and int(time.time()) < policy['valid_to'], 'stage08_prepared_policy_changed')
        self.check()  # A policy callback cannot silently mutate selected bytes.
        result = json.loads(self.sources_bytes)
        now = int(time.time())
        for row in result:row['observed_at'] = now
        return tuple(result)

    def document(self):
        self.sources()
        return json.loads(self.document_bytes)

    def bindings(self, *, informational=False):
        self.sources()
        with self.callback():
            if informational:self.session.peer.informational_current()
            else:self.session.peer.current()
        self.check()  # Peer pumping and evidence callbacks are explicit boundaries.
        return json.loads(self.binding_bytes)

    def output(self):
        self.check()
        return json.loads(self.output_bytes)

    def mark_peer_refresh(self):
        # Observation only: never a permission, clock cutoff or reuse flag.
        self.observation['refresh_returned_ns']=time.monotonic_ns()
        now=int(time.time());end=self.session.peer_use['current_valid_to']
        self.observation.update(refresh_returned_utc=now,issuer_valid_until=end,
            remaining_at_refresh_return_seconds=end-now)
        self.observation['phase']='AFTER_FRESH_PEER'

    def current_values(self):
        """One coherent material projection after one explicit external boundary.

        The callback owns no derivation. Its exit checks the exact r2 graph,
        current selected bytes and implementation again. No further callback,
        filesystem read or write occurs while assembling these detached values.
        These values are not authority; bind_final and native use boundaries
        independently revalidate current permissions, sources and expiry.
        """
        with self.callback():
            policy=self.controller.current_policy()
            peer_use=self.session.peer.current_use()
        require(canonical(policy)==self.policy_bytes and policy['save_allowed']is False
            and int(time.time())<min(policy['valid_to'],self.valid_to,peer_use['current_valid_to']),
            'stage08_prepared_current_projection_expired')
        return dict(output=json.loads(self.output_bytes),document=json.loads(self.document_bytes),
            bindings=json.loads(self.binding_bytes),peer_use=peer_use,
            validity=min(self.valid_to,peer_use['current_valid_to']))

    def bind_final(self, result):
        from .stage08_effect import validate_final
        self.check()
        s = self.session
        require(result is s.final and result.material['predecessor_result_id'] == self.informational.result_id
            and result.material['predecessor_material_sha256'] == digest(self.informational.material),
            'stage08_prepared_final_predecessor')
        output = json.loads(self.output_bytes)
        require(all(result.material[key] == output[key] for key in output), 'stage08_prepared_final_output')
        final_guard,_count=_graph_guard((result,))
        with self.callback():current_peer = s.peer.current_use()
        final_guard()
        require(result.material['peer_current_use'] == current_peer, 'stage08_prepared_fresh_peer_binding')
        validate_final(result, operation_id=s.operation_id, root_id=s.scope['save_root_id'],
            now=int(time.time()), max_bytes=262144)
        self.final_guard, _count = _graph_guard((result,))
        self.final_result = result

    def validate_final(self, result):
        self.check()
        s = self.session
        if result is self.informational:
            require(s.final is result and self.final_guard is None, 'stage08_prepared_predecessor_phase')
            return result
        require(self.final_guard is not None and result is self.final_result is s.final,
            'stage08_prepared_final_identity')
        with self.callback():
            peer_use = s.peer.current_use()
        peer_end=peer_use['current_valid_to']
        require(result.material['peer_current_use'] == peer_use
            and int(time.time()) < min(self.valid_to, result.valid_to, peer_end),
            'stage08_final_fresh_authorization')
        return result

    @contextmanager
    def callback(self):
        """No independent consumer inherits this prepared view across a callback."""
        self.check()
        token = _ACTIVE.set(None)
        primary = None
        try:yield
        except BaseException as error:
            primary = error
            raise
        finally:
            _ACTIVE.reset(token)
            if primary is None:self.check()
            else:
                try:self.check()
                except BaseException:
                    # The original callback failure remains primary. The scope
                    # closes on unwind; it can never authorize another use.
                    self.closed = True
                finally:self.closed = True

    def close(self):
        self.observation.update(closed_ns=time.monotonic_ns(),
            graph_rows=getattr(self,'graph_rows',None),
            acquisition_graph_rows=getattr(self,'acquisition_graph_rows',None),
            held_history_bytes=sum(len(raw)for _path,raw in getattr(self,'held_history',())),
            current_distinct_paths=len(getattr(self,'current_files',())),
            code_distinct_paths=len(getattr(self,'code_files',())),
            stable_distinct_paths=len(getattr(self,'stable_files',())),
            timings_are_inclusive_and_not_additive=True)
        self.closed = True
        self.held_history = ()


def active(session):
    value = _ACTIVE.get()
    return value if type(value) is _PreparedSave and value.session is session and not value.closed else None


def effect_boundary(effect):
    """A current effect cannot borrow another Session's prepared material."""
    value = _ACTIVE.get()
    if value is None:
        return
    require(type(value) is _PreparedSave and value.effect is effect,
        'stage08_prepared_effect_identity')
    value.source_boundary()


def execution_boundary(job):
    """The ordinary native executor retains exact current source admission."""
    value = _ACTIVE.get()
    if value is None:
        return
    require(type(value) is _PreparedSave and value.effect is not None
        and value.effect.pending is not None and value.effect.pending['job'] is job,
        'stage08_prepared_execution_identity')
    value.source_boundary()
    effect, result = value.effect, value.final_result
    from . import native_authority as authority
    expected = dict(content=result.content, result_ref=result.result_id,
        source_scope_sha256=digest(result.material['sources']), target=effect.scope['target'])
    pending = effect.pending
    step = pending['prepared']['corridor_step']
    require(set(job) in (set(('inputs', 'sources', 'consent_ref', 'expires', 'current',
                'directory', 'directory_identity', 'root_id', 'definition', 'packet_id')),
            set(('inputs', 'sources', 'consent_ref', 'expires', 'current',
                'directory', 'directory_identity', 'root_id', 'definition', 'packet_id', 'readback')))
        and job['inputs'] == expected and job['sources'] == result.material['sources']
        and job['consent_ref'] == 'permission:stage08:' + effect.scope_ref['sha256']
        and _callback_shape(job['current']) == _callback_shape(effect.source.current)
        and job['directory'] == job['directory_identity'] == effect.output
        and effect.output == effect.project/effect.scope['output_directory']
        and job['root_id'] == result.root_id and job['definition'] is effect._admitted_save.definition
        and job['packet_id'] == step.packet_id
        and job['expires'] == step.expires_at_utc == value.pending_expiry and job['expires'] <= result.valid_to
        and pending['prepared']['inputs'] == authority.records({key:
            ('REFERENCE' if key == 'result_ref' else 'TEXT', item) for key, item in expected.items()}),
        'stage08_prepared_execution_job_changed')


def pending_boundary(effect):
    """Hold genuine installed packet material before the evidence callback."""
    value = _ACTIVE.get()
    if value is None:
        return
    from hedgehog import work_execution_host_v01 as hosts
    require(type(value) is _PreparedSave and value.effect is effect and value.pending is None,
        'stage08_prepared_pending_identity')
    pending = effect.pending
    host, job = pending['effect_host'], pending['job']
    require(type(host) is hosts.RootWorkExecutionHostV01 and host.owning_root_id == effect._result.root_id,
        'stage08_prepared_pending_Host')
    entries = [entry for entry in host.registry.action_packet_lifecycle_entries
        if entry.root_bound_genesis.packet_identity.packet_id == job['packet_id']]
    require(len(entries) == 1, 'stage08_prepared_pending_packet')
    expiry = entries[0].root_bound_genesis.canonical_projection.temporal_authority.expires_at_utc
    require(job['expires'] == pending['prepared']['corridor_step'].expires_at_utc == expiry,
        'stage08_prepared_pending_expiry')
    value.pending, value.pending_job, value.pending_host = pending, job, host
    value.pending_expiry = expiry
    value.pending_roots = tuple((name, pending[name]) for name in ('prepared', 'review', 'dependency'))
    value.pending_guard, _count = _graph_guard(tuple(item for _name, item in value.pending_roots))
    value.check()


def quota_boundary(effect):
    """Bind the one genuinely constructed quota; its state is always read fresh."""
    value = _ACTIVE.get()
    if value is None:
        return
    from .save_quota import SingleSaveQuota
    require(type(value) is _PreparedSave and value.effect is effect and value.quota is None
        and type(effect.quota) is SingleSaveQuota
        and effect.quota.directory == effect.project/effect.scope['quota_directory']
        and effect.quota.state() == 'GRANTED', 'stage08_prepared_quota_identity')
    value.quota = effect.quota
    value.quota_locations = ('directory', 'directory_identity', 'path', 'lock_path')
    value.quota_expected_locations = tuple(getattr(value.quota, name) for name in value.quota_locations)
    value.quota_methods = tuple((name, _callback_shape(getattr(value.quota, name))) for name in
        ('state', '_run', '_lock', '_read', '_append', '_sync_directory', 'clock'))
    value.quota_guard, _count = _graph_guard((value.quota.grant,))
    value.check()


@contextmanager
def prepared_save(session):
    require(_ACTIVE.get() is None, 'stage08_prepared_reentrant')
    value = _PreparedSave(session)
    token = _ACTIVE.set(value)
    try:yield value
    finally:
        value.close()
        _ACTIVE.reset(token)


def _predicates(*, initializing_module=None):
    """Narrow loaded-implementation anchor, following prepared_dispatch.

    The anchor is produced only by pinned module initialization. No caller can
    enroll another implementation, and nested getters do not rehash source.
    """
    functions = (_function, _callback_shape, _read, _graph_guard, _host_material,
        _same_view, _computational_material, _acquisition_identities, _acquire_code_files, _capture_derivation_files,
        _predicates, active, effect_boundary, execution_boundary,
        quota_boundary, pending_boundary, prepared_save, prepared_save.__wrapped__,
        _PreparedSave.__init__, _PreparedSave.check, _PreparedSave._check, _PreparedSave._check_implementations,
        _PreparedSave.source_boundary, _PreparedSave.bind_effect, _PreparedSave.sources,
        _PreparedSave.document, _PreparedSave.bindings, _PreparedSave.output,
        _PreparedSave.bind_final, _PreparedSave.validate_final,
        _PreparedSave.mark_peer_refresh, _PreparedSave.current_values,
        _PreparedSave.callback, _PreparedSave.callback.__wrapped__, _PreparedSave.close)
    module, parent = sys.modules.get(__name__), sys.modules.get(__package__)
    member = vars(parent).get('stage08_save_preparation') if type(parent) is types.ModuleType else None
    if initializing_module is not None:
        require(module is initializing_module and vars(module) is globals()
            and type(parent) is types.ModuleType, 'stage08_prepared_import_origin')
        if member is None:
            require(getattr(module.__spec__, '_initializing', False) is True, 'stage08_prepared_import_origin')
            member = module
    return (tuple(_function(fn) for fn in functions),
        (module, parent, member, os.open, os.fdopen, os.fstat, os.stat, os.getpid,
            os.close, Path.resolve, Path.is_symlink, stat.S_ISREG, stat.S_ISDIR,
            time.time, time.monotonic_ns, threading.get_ident, canonical, digest,
            require, json.loads, _ACTIVE))


_ANCHOR = _predicates(initializing_module=sys.modules[__name__])
