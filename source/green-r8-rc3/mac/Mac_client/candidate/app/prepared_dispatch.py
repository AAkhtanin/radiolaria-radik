"""Private first-role dispatch preparation; no reusable current authorization.

The expensive historical/source proof is consumed before connecting. The final
corridor reads current files and protected AUTH again and compares the exact
issued request and its live reader graph. Other role shapes keep the full path.
No proof is serialized, accepted from callers, or restored in another process.
"""
import dataclasses
import json
import os
from pathlib import Path
import stat
import sys
import threading
import time
import types

from .contracts import canonical, digest, require


def _code(factory, name):
    return next(value for value in factory.__code__.co_consts
                if type(value) is types.CodeType and value.co_name == name)


def _cells(function):
    return dict(zip(function.__code__.co_freevars,
                    (cell.cell_contents for cell in function.__closure__ or ())))


def _plain_binding(value, seen):
    """Snapshot plain mutable bindings; opaque live objects have separate checks."""
    if value is None or type(value) in (str, bytes, int, float, bool):
        return type(value), value
    if id(value) in seen:
        return type(value), id(value)
    seen = seen | {id(value)}
    if type(value) in (tuple, list):
        return type(value), tuple(_plain_binding(v, seen) for v in value)
    if type(value) is dict:
        return dict, tuple((_plain_binding(k, seen), _plain_binding(v, seen)) for k, v in value.items())
    if type(value) in (set, frozenset):
        return type(value), frozenset(_plain_binding(v, seen) for v in value)
    if type(value) is types.FunctionType:
        return value, value.__code__, _plain_binding(value.__defaults__, seen), _plain_binding(value.__kwdefaults__, seen)
    if type(value) is types.MethodType:
        return value.__self__, _plain_binding(value.__func__, seen)
    if isinstance(value, Path):
        return type(value), str(value)
    return type(value), id(value)


def _historical_import_registry(*, initializing_module=None):
    """Only the historical corridor's exact imports, never the whole registry."""
    names = ('sys', 'pathlib', 'app', 'config', 'review', 'review.transport',
        'app.normal_session', 'app.normal_profile', 'app.stage05_disposition',
        'app.stage05_disposition_successor', 'app.source_admission',
        'app.console_continuation', 'app.prepared_dispatch',
        'config.application_profile_gate', 'config.stage08_profile',
        'review.transport.model_scope')
    rows = []
    for name in names:
        module = sys.modules.get(name)
        parent_name, _, child = name.rpartition('.')
        parent = sys.modules.get(parent_name) if parent_name else None
        member = vars(parent).get(child) if type(parent) is types.ModuleType else None
        if initializing_module is not None and name == __name__:
            require(module is initializing_module and type(module) is types.ModuleType
                and vars(module) is globals() and type(parent) is types.ModuleType,
                'prepared_dispatch_import_origin')
            if member is None:
                require(getattr(module.__spec__, '_initializing', False) is True,
                    'prepared_dispatch_import_origin')
                member = module
            else:
                require(member is module, 'prepared_dispatch_import_origin')
        rows.append((name, type(module), module, type(parent), parent, type(member), member))
    # Retain the mapping itself after its identity key: no ABA/id-only proof,
    # and unchanged mapping contents are never traversed by this comparison.
    return type(sys.modules), id(sys.modules), sys.modules, tuple(rows)


def _historical_module_member(module, name, *, initializing_module=None):
    if module is sys and name == 'modules':
        return _historical_import_registry(initializing_module=initializing_module)
    return _plain_binding(vars(module)[name], set())


def _function(function, *, historical=False, initializing_module=None):
    if type(function) is types.MethodType:
        return (function.__self__, _function(function.__func__, historical=historical, initializing_module=initializing_module))
    if type(function) in (types.BuiltinFunctionType, types.BuiltinMethodType):
        return (function, getattr(function, '__self__', None))
    require(type(function) is types.FunctionType, 'prepared_dispatch_reader_type')
    names = set(function.__code__.co_names)
    for code in function.__code__.co_consts:
        if type(code) is types.CodeType:
            names.update(code.co_names)
    # Prepared-domain self references are bound by the explicit predicate list.
    names.discard('_ANCHOR')
    globals_rows = []
    for name in sorted(names):
        present = name in function.__globals__
        value = function.__globals__.get(name)
        row = (name, present, _plain_binding(value, set()))
        if type(value) is types.ModuleType:
            row += (tuple((n, _historical_module_member(value, n, initializing_module=initializing_module) if historical
                    else _plain_binding(vars(value)[n], set())) for n in sorted(names)
                if n in vars(value)),)
        globals_rows.append(row)
    return (function, function.__code__, tuple(globals_rows),
            _plain_binding(function.__defaults__, set()), _plain_binding(function.__kwdefaults__, set()),
            tuple((cell, _plain_binding(cell.cell_contents, set())) for cell in function.__closure__ or ()))


def _read(path, *, absent=False):
    path = Path(path)
    require(path.is_absolute() and all(not p.is_symlink() for p in (path, *path.parents)),
            'prepared_dispatch_owned_file')
    if absent:
        require(not path.exists(), 'prepared_dispatch_closed_or_pending')
        return None
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= 64 * 1024 * 1024, 'prepared_dispatch_file_bound')
        raw = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and (before.st_dev, before.st_ino, before.st_size,
        before.st_mtime_ns, before.st_ctime_ns) == (after.st_dev, after.st_ino,
        after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'prepared_dispatch_read_changed')
    return raw


def _reader_parts(run):
    from .task_store import TaskStore
    from .runtime import _information_policy_reader
    from .dynamic_native import DynamicDocumentController
    controller = run.controller
    reader = controller.source_reader
    require(type(reader) is types.FunctionType
        and reader.__code__ is _code(TaskStore.source_reader, 'read'),
        'prepared_dispatch_source_reader')
    cells = _cells(reader)
    store, spec, intake, registry = (cells[k] for k in ('self', 'spec', 'intake', 'registry'))
    require(type(store) is TaskStore and spec is run.spec and store.project == controller.project,
        'prepared_dispatch_source_reader')
    policy = controller._policy_reader
    if policy is not None:
        require(type(policy) is types.FunctionType
            and policy.__code__ is _code(_information_policy_reader, 'read'),
            'prepared_dispatch_policy_reader')
        policy_cells = _cells(policy)
        require(policy_cells['workspace'] == controller.project, 'prepared_dispatch_policy_reader')
    else:
        policy_cells = None
    require(type(controller.clock) is types.FunctionType
        and controller.clock.__code__ is _code(DynamicDocumentController.__init__, '<lambda>'),
        'prepared_dispatch_clock_reader')
    return store, intake, registry, policy_cells


def eligible(request, sender):
    from .dynamic_roles import DynamicRoleRequest
    from .plan_auth import PlanAuth
    from .console_continuation import _checked_history_deferred
    if not _checked_history_deferred(sender.project):
        return False
    if type(request) is not DynamicRoleRequest or type(sender.auth) is not PlanAuth:
        return False
    from config import stage08_profile
    context = stage08_profile.current(sender.project)
    if context is not None and (context.mode != 'OWNER'
            or context.owner_admission.get('session_mode', 'EXAM_INPUT') != 'EXAM_INPUT'):
        return False
    controller = sender.auth.refresh_controller
    if sender.auth.clock is not time.time or (controller is not None
            and controller.clock is not time.monotonic_ns):
        return False
    run = request._run
    if run.stage != 0 or request.role != 'orchestrator' or run.controller.source_transition is not None:
        return False
    try:
        _reader_parts(run)
    except (ValueError, KeyError, StopIteration):
        return False
    return sender.budget._normal_operation is not None


def _graph(request, sender):
    """Finite current first-role graph; no arbitrary repr/properties/callbacks."""
    run, controller, budget = request._run, request._run.controller, sender.budget
    store, intake, registry, policy_cells = _reader_parts(run)
    plain = dict(role=request.role, context=request.context, schema=request.schema_bytes.hex(),
        body=request.body.hex(), spec=dataclasses.asdict(run.spec), sources=run.sources,
        policy=run.policy, wire_profile=run._wire_profile.hex(), intake=run._intake.hex(),
        initial_sources=controller.initial_sources, initial_policy=controller.initial_policy,
        default_policy=controller._default_policy, store_state=store.state,
        registry=registry, intake_registry=intake.registry, policy_cells=(None if policy_cells is None
            else dict(policy_cells, workspace=str(policy_cells['workspace']))),
        budget_policy=budget.policy, round=budget._task_round, operation=budget._normal_operation,
        console_operation=budget._console_operation, transition=budget._task_transition,
        stage=run.stage, started=run.started_at,
        informational=controller.informational_delta, deadline=controller.operation_deadline,
        root_id=controller.root_id, controller_project=str(Path(controller.project)),
        store_project=str(Path(store.project)), store_state_path=str(Path(store.state_path)),
        intake_project=str(Path(intake.project)), intake_directory=str(Path(intake.directory)),
        intake_state=str(Path(intake.state)), intake_dynamic=intake.dynamic,
        sender_project=str(Path(sender.project)), budget_path=str(Path(budget.path)),
        budget_policy_path=str(Path(budget.policy_path)))
    from .plan_auth import _PrivateStore
    require(type(sender.auth.store) is _PrivateStore
        and sender.auth.store.root == sender.project
        and sender.auth.store.read.__func__ is _PrivateStore.read
        and sender.auth.store.locked.__func__ is _PrivateStore.locked,
        'prepared_dispatch_auth_store')
    identities = (request, run, sender, controller, budget, run.spec, run.pending, run._issue_key,
        request._issue_key, controller.intake_review, run.family, run._work,
        controller.source_transition, controller.elapsed_owner_context,
        _function(controller.source_reader), _function(controller.clock),
        None if controller._policy_reader is None else _function(controller._policy_reader),
        store, _function(store.clock), intake, intake.project, intake.directory, intake.state,
        _function(sender.auth.access_for_dispatch), sender.auth.store, sender.auth.store.root,
        _function(sender.auth.clock), _function(sender.auth.store.read),
        _function(sender.auth.store.locked), type(sender.auth.store),
        _refresh_material(sender.auth.refresh_controller), _function(sender.source_validator),
        _function(sender.catalog_validator), _function(sender.admission_validator),
        None if sender.owner_event_sink is None else _function(sender.owner_event_sink))
    require(run.pending is request and run.stage == 0 and run.family is None and run._work is None
        and not run._receipts and not run._products and not run._requests,
        'prepared_dispatch_first_role')
    # Root receipt bytes are checked, not reconstituted as live authority.
    from . import native_authority
    plain['intake_review'] = native_authority.root_plain(controller.intake_review)
    return identities, canonical(plain)


def _refresh_material(controller):
    if controller is None:
        return None
    from config.stage08_refresh import RefreshController
    require(type(controller) is RefreshController, 'prepared_dispatch_refresh_controller')
    # last_observed_ns advances during a genuine fresh clock check. Everything
    # granting scope or recording a failure remains exact; the ledger is reread.
    return (controller, _function(controller.clock), _function(controller.guard),
        _function(controller.assert_for_dispatch),
        canonical(dict(policy=controller.policy, policy_ref=controller.policy_ref,
            project=str(controller.project), started=controller.started_ns,
            deadline=controller.deadline_ns, mode=controller.mode,
            authorization_phase=controller.authorization_phase,
            prefix_attempts=controller.prefix_attempts, prefix_debited_ns=controller.prefix_debited_ns,
            ledger_path=controller.ledger_path, record_directory=controller.record_directory,
            active=controller.active, failed=controller.failed, entry_ref=controller.entry_ref,
            boot_identity=controller.boot_identity)),
        getattr(controller, '_dispatch_context', None), getattr(controller, '_dispatch_admission', None))


def _context_material(context):
    return (context._key, context.project, context.lock_fd, context.started_ns,
        context.deadline_ns, context.started_utc, context.run_binding, context.mode,
        context.evidence_directory, canonical(dict(selected=context.selected,
        admission=context.owner_admission, admission_ref=context.admission_ref,
        ack=context.ack_receipt_ref, refresh_consent=context.refresh_consent)))


def _read_observers():
    from review.transport import model_scope
    from . import normal_session, source_admission
    from config import application_profile_gate, stage08_profile
    return tuple(module._PREPARED_READ_OBSERVER for module in
        (model_scope, normal_session, source_admission, application_profile_gate, stage08_profile))


class _ValidatedReads:
    """Exact observations made by genuine readers during one full validation."""
    def __init__(self, project):
        self.project = project
        self.origin = (os.getpid(), threading.get_ident())
        self.observers = _read_observers()
        self.rows = {}
        self.presences = {}
        self.closed = False

    def _observe_read(self, project, relative, raw):
        require(type(self) is _ValidatedReads and not self.closed
            and all(observer.get() is self for observer in self.observers)
            and self.origin == (os.getpid(), threading.get_ident())
            and Path(project).is_absolute() and type(relative) is str
            and not Path(relative).is_absolute() and '..' not in Path(relative).parts
            and type(raw) is bytes,
            'prepared_dispatch_read_origin')
        # The genuine reader has already checked this owned origin. Retain its
        # exact absolute path, including a separately admitted historical root;
        # never project those bytes onto the current task's root or permission.
        path = Path(project) / relative
        prior = self.rows.get(path)
        require(prior is None or prior == raw, 'prepared_dispatch_validation_read_changed')
        self.rows[path] = raw
        # A genuinely issued historical member captures its own transitive
        # reads even when this outer recorder has already observed the path.
        from .normal_session import _history_member_observe
        _history_member_observe(project, relative, raw, False)

    def _observe_presence(self, project, relative, present):
        """Record a genuine historical existence branch for final current use."""
        require(type(self) is _ValidatedReads and not self.closed
            and all(observer.get() is self for observer in self.observers)
            and self.origin == (os.getpid(), threading.get_ident())
            and Path(project).is_absolute() and type(relative) is str
            and not Path(relative).is_absolute() and '..' not in Path(relative).parts
            and type(present) is bool,
            'prepared_dispatch_read_origin')
        path = Path(project) / relative
        require(path not in self.presences or self.presences[path] is present,
            'prepared_dispatch_validation_read_changed')
        self.presences[path] = present
        from .normal_session import _history_member_observe
        _history_member_observe(project, relative, present, True)

    def finish(self):
        require(not self.closed and self.origin == (os.getpid(), threading.get_ident())
            and self.observers == _read_observers()
            and all(observer.get() is None for observer in self.observers),
            'prepared_dispatch_read_origin')
        self.closed = True
        return tuple(sorted(self.rows.items()))


def _check_observed_presence(rows):
    for path, present in rows:
        require(type(present) is bool and path.is_absolute()
            and all(not node.is_symlink() for node in (path, *path.parents)),
            'prepared_dispatch_owned_file')
        require(path.exists() is present, 'prepared_dispatch_current_presence_changed')


def _predicates(*, initializing_module=None):
    """Bind the reviewed local entrypoints and primitive IO used in this corridor."""
    from . import dynamic_roles, dynamic_native, task_store, intake, runtime, budget, plan_auth, native_authority
    from config import stage08_profile, stage08_refresh
    from . import normal_session, normal_profile, task_budget, stage05_disposition, stage05_disposition_successor
    # Complete mandatory historical membership before immutable enrollment.
    from . import source_admission, console_continuation
    from config import application_profile_gate
    from review.transport import model_scope
    functions = (eligible, _reader_parts, _graph, _read, _cells, _function, _plain_binding, _code, _context_material, _refresh_material, _predicates,
        _PreparedFirstRole.__init__, _PreparedFirstRole.check,
        _read_observers, _ValidatedReads.__init__, _ValidatedReads._observe_read,
        _ValidatedReads._observe_presence, _ValidatedReads.finish, _check_observed_presence,
        model_scope.read_public, model_scope.owned, model_scope._observe_prepared_read,
        normal_session._read, normal_session._path, normal_session._history_member_observe, source_admission.read,
        application_profile_gate._read, application_profile_gate._path,
        stage08_profile.read, stage08_profile.owned,
        dynamic_roles.DynamicRoleRun.validate_request, dynamic_roles.DynamicRoleRun.current,
        dynamic_roles.DynamicRoleRun._consumption_origin, dynamic_roles.DynamicRoleRun.consume,
        dynamic_roles.DynamicRoleRun.emit,
        dynamic_roles.DynamicRoleRun.expected, dynamic_roles._context, dynamic_roles.closed_role_schema,
        dynamic_roles._copy, dynamic_roles.source_scope, dynamic_roles.available_exact_spans,
        dynamic_roles.critic_subject, dynamic_roles._legacy_material, dynamic_roles._semantic_product, dynamic_roles.validate_product,
        dynamic_roles._host_binding, dynamic_roles.validate_host_binding, dynamic_roles.host_provenance,
        dynamic_roles.home_claims.catalog, dynamic_roles.home_claims.schema, dynamic_roles.home_claims.project,
        dynamic_roles.home_claims.verify_feedback, dynamic_roles.home_claims.home_routing.source_choice_schema,
        dynamic_roles._compact_host_provenance, dynamic_roles._host_critic_request,
        dynamic_roles.critic_terminal_evidence, dynamic_native.DynamicDocumentController.now,
        dynamic_native.DynamicDocumentController.intake_context,
        dynamic_native.DynamicDocumentController.role_deadline,
        dynamic_native.DynamicDocumentController.current_policy, native_authority.root_plain,
        task_store.TaskStore.source_reader, task_store.TaskStore._path,
        intake.ApprovedSourceStore.read, runtime._information_policy_reader,
        budget.TurnBudget.validate_task_request,
        normal_session.validate_round, normal_session._active_operation, normal_session.validate_operation,
        normal_profile.current, normal_profile.index, task_budget.read_state, task_budget._read_state_full,
        task_budget.validate_ledger, task_store.TaskStore._validate, task_store.TaskStore._validate_full,
        stage05_disposition.validate_round, stage05_disposition_successor.validate_round,
        stage08_profile.selected, stage08_profile.require_eligible,
        plan_auth.PlanAuth.access_for_plan,
        plan_auth.PlanAuth.access_for_dispatch, plan_auth.PlanAuth._access_for_plan,
        stage08_refresh.RefreshController.assert_for_dispatch,
        stage08_refresh.RefreshController._assert_refresh_state,
        stage08_refresh.RefreshController._now, stage08_refresh.RefreshController._ledger,
        plan_auth.PlanAuth._record, plan_auth.PlanAuth._registration,
        plan_auth.PlanAuth._host_record, plan_auth.PlanAuth._check_registration,
        plan_auth._PrivateStore.read, plan_auth._PrivateStore.locked,
        plan_auth._PrivateStore.locked.__wrapped__,
        stage08_profile.current, stage08_profile._lock, stage08_profile.current_owner_use,
        stage08_profile.action_dependency_refs, stage08_profile._derived_action_dependencies,
        stage08_profile._dependency_reference)
    historical_binding = normal_session._history_phase_predicate_binding()
    history_functions = (_historical_import_registry, _historical_module_member,
        *(row[0] for row in historical_binding[0]))
    return (tuple(_function(fn) for fn in functions)
        + tuple(_function(fn, historical=True, initializing_module=initializing_module) for fn in history_functions)), (
        os.open, os.fstat, os.fdopen, stat.S_ISREG, Path.is_symlink, Path.exists,
        time.time, time.monotonic_ns, canonical, digest, require, json.loads,
        plan_auth.REQUESTED_SCOPES, stage08_profile._KEY,
        _read_observers(), threading.get_ident, os.getpid, historical_binding)


class _PreparedFirstRole:
    def __init__(self, request, sender, body, grant, historical_barrier):
        from . import normal_session, normal_profile, task_budget
        from config import stage08_profile
        require(eligible(request, sender), 'prepared_dispatch_not_eligible')
        self.request, self.sender, self.body, self.grant = request, sender, body, grant
        from .console_continuation import _CHECKED_HISTORY_READS, _checked_history_deferred
        require(_checked_history_deferred(sender.project)
            and _CHECKED_HISTORY_READS.get()[2] is historical_barrier,
            'prepared_dispatch_history_scope')
        self.historical_barrier = historical_barrier
        self.pid = os.getpid()
        self.used = False
        require(_predicates() == _ANCHOR, 'prepared_dispatch_predicate_changed')
        self.predicates = _ANCHOR
        self.graph = _graph(request, sender)
        self.catalog = canonical(sender._catalog)
        self.auth_identity = (grant.access_token, grant.connection_id, grant.scopes, grant.expires_at)
        run, controller, budget = request._run, request._run.controller, sender.budget
        project = sender.project
        store, intake, registry, _ = _reader_parts(run)
        proof = budget._task_round['normal_round_scope']
        relative = {normal_session.LEDGER, normal_session.TASKS, normal_session.ACTIVE,
            normal_session.SETTINGS, normal_profile.INDEX, task_budget.POLICY,
            normal_session.POLICY, 'config/console_model_policy.json',
            proof['operation_ref']['path'], proof['grant_ref']['path']}
        paths = {project / name for name in relative}
        paths |= {intake.state, controller.project/'state/owned_effect_policy.json'}
        paths |= {intake.directory/name for name in registry.values()}
        absent = {project / normal_session._closed(proof['operation_ref']),
            project / normal_session._closed(proof['grant_ref']),
            project/(normal_profile.INDEX+'.pending'), store.state_path.with_suffix('.pending'),
            intake.state.with_suffix('.new'), budget.path.with_suffix('.pending')}
        activation_path = project / normal_profile.ACTIVATION
        if activation_path.exists():
            paths.add(activation_path)
        else:
            absent.add(activation_path)
        self.context = stage08_profile.current(project)
        self.context_bytes = None
        source_pins = dict(sender._diagnostic_source_pins)
        require(source_pins, 'prepared_dispatch_source_pins')
        paths.update(project/name for name in source_pins)
        if self.context is not None:
            context = self.context
            self.context_bytes = _context_material(context)
            source_pins.update(context.selected['manifest']['pins'])
            # Flat rereads of exact admitted application bytes, not another
            # inventory walk, import, reconstruction or history validation.
            paths.update(project/name for name in context.selected['manifest']['pins'])
            paths.add(project/context.selected['profile_ref']['path'])
            paths.add(project/context.admission_ref['path'])
            paths.add(project/stage08_profile.RESERVATION)
            paths.add(project/context.owner_admission['refresh_policy_ref']['path'])
            for reference in context.selected['manifest'].values():
                if type(reference) is dict and {'path','sha256'} <= set(reference):
                    paths.add(project/reference['path'])
            for reference in stage08_profile.action_dependency_refs(context.owner_admission, context.selected['manifest']):
                paths.add(project/reference['path'])
        self.files = tuple((path, _read(path)) for path in sorted(paths))
        raw_files = dict(self.files)
        for name, expected in source_pins.items():
            require(digest(raw_files[project/name]) == expected, 'prepared_dispatch_admitted_source_changed')
        if self.context is not None:
            admitted_refs = [self.context.selected['profile_ref'], self.context.admission_ref,
                *stage08_profile.action_dependency_refs(self.context.owner_admission, self.context.selected['manifest'])]
            admitted_refs += [value for value in self.context.selected['manifest'].values()
                if type(value) is dict and {'path','sha256'} <= set(value)]
            for reference in admitted_refs:
                raw = raw_files[project/reference['path']]
                require(digest(raw) == reference['sha256'] and
                    ('size_bytes' not in reference or len(raw) == reference['size_bytes']),
                    'prepared_dispatch_admitted_source_changed')
        self.absent = tuple(sorted(absent))
        for path in self.absent:
            _read(path, absent=True)
        ledger = json.loads(dict(self.files)[project/normal_session.LEDGER])
        row = ledger['attempts'][-1]
        require(ledger['active_attempt_id'] == row['attempt_id'] and row['outcome'] == 'PENDING'
            and row['role'] == request.role and row['context_sha256'] == digest(request.context.encode())
            and row['round_binding'] == budget._task_round
            and all(row[k] == budget._console_operation[k] for k in ('owner_operation_id','run_id')),
            'prepared_dispatch_reservation_binding')
        self.reservation_id = row['attempt_id']
        # Validate the real request AGAINST this exact captured current input,
        # not against an earlier observation subsequently replaced by a race.
        observers = _read_observers()
        require(all(observer.get() is None for observer in observers),
            'prepared_dispatch_read_scope_nested')
        observed = _ValidatedReads(project)
        tokens = []
        try:
            for observer in observers:
                tokens.append((observer, observer.set(observed)))
            request.validate(sender=sender, role=request.role, context=request.context,
                output_schema=json.loads(request.schema_bytes), body=body)
            require(all(observer.get() is observed for observer in observers),
                'prepared_dispatch_read_observer_changed')
        finally:
            for observer, token in reversed(tokens):
                observer.reset(token)
        self.validation_reads = observed.finish()
        self.validation_presence = tuple(sorted(observed.presences.items()))
        files = dict(self.files)
        for path, raw in self.validation_reads:
            require(path not in files or files[path] == raw,
                'prepared_dispatch_validation_read_changed')
            files[path] = raw
        self.files = tuple(sorted(files.items()))
        historical_barrier()
        require(_predicates() == self.predicates and _graph(request, sender) == self.graph,
            'prepared_dispatch_graph_changed')
        for path, expected in self.files:
            require(_read(path) == expected, 'prepared_dispatch_current_file_changed')
        for path in self.absent:
            _read(path, absent=True)
        _check_observed_presence(self.validation_presence)
        self.minimum_time = run.last_time
        self.valid_to = min(controller.role_deadline(run.started_at), run.policy['valid_to'])
        require(type(body) is bytes and body == request.body, 'prepared_dispatch_body_changed')

    def check(self):
        """Fresh local use after TLS. No history/source traversal or AUTH HTTP."""
        from config import stage08_profile
        require(not self.used and os.getpid() == self.pid and _predicates() == self.predicates,
            'prepared_dispatch_predicate_changed')
        require(_graph(self.request, self.sender) == self.graph, 'prepared_dispatch_graph_changed')
        require(self.sender._reserved_role_requests.get(id(self.request)) is self.request,
            'prepared_dispatch_reservation_binding')
        require(self.body == self.request.body and canonical(self.sender._catalog) == self.catalog,
            'prepared_dispatch_body_or_catalog_changed')
        context = stage08_profile.current(self.sender.project)
        require(context is self.context, 'prepared_dispatch_context_changed')
        if context is not None:
            stage08_profile._lock(self.sender.project, context.lock_fd)
            require(_context_material(context) == self.context_bytes,
                'prepared_dispatch_context_changed')
            require(context.deadline_ns is None or time.monotonic_ns() < context.deadline_ns,
                'stage08_current_owner_context_required')
        now = int(time.time())
        require(self.request._run.last_time == self.minimum_time
            and self.minimum_time <= now < self.valid_to, 'dynamic_role_time')
        from .openai_plan_transport import CATALOG_TTL_SECONDS
        require(0 <= now - self.sender._catalog['observed_at'] < CATALOG_TTL_SECONDS,
            'plan_catalog_preflight_required')
        current = self.sender.auth.access_for_dispatch()
        require((current.access_token, current.connection_id, current.scopes, current.expires_at)
                == self.auth_identity and current.expires_at > int(time.time()) + 30,
                'prepared_dispatch_grant_changed')
        # The captured historical closure is re-read once, without replaying
        # its validators. This also catches a connect-time dependency mutation.
        self.historical_barrier()
        for path, expected in self.files:
            require(_read(path) == expected, 'prepared_dispatch_current_file_changed')
        for path in self.absent:
            _read(path, absent=True)
        _check_observed_presence(self.validation_presence)
        require(_predicates() == self.predicates and _graph(self.request, self.sender) == self.graph,
            'prepared_dispatch_graph_changed')
        now = int(time.time())
        require(self.minimum_time <= now < self.valid_to, 'dynamic_role_time')
        require(0 <= now - self.sender._catalog['observed_at'] < CATALOG_TTL_SECONDS,
            'plan_catalog_preflight_required')
        if context is not None:
            require(context.deadline_ns is None or time.monotonic_ns() < context.deadline_ns,
                'stage08_current_owner_context_required')
        self.request._run.last_time = now
        self.used = True
        return current


# Only pinned module initialization constructs the expected own-parent join.
# Every runtime comparison uses the default actual-membership path.
_ANCHOR = _predicates(initializing_module=sys.modules[__name__])
