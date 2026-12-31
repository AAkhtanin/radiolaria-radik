"""Owned normal-operation journals; historical recovery authority is never renewed.

Readers are bounded and do not call source admission, construct a store, or reserve
a model turn. Only the trusted owner entry mutates the preserving transition and
operation pointer. A command grant is durable before TaskStore and provider use.
"""
from contextvars import ContextVar
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import threading
import types

VERSION = 'radik.console_turn_ledger.v05'
POLICY = 'config/normal_session_policy.json'
PASSAGE = 'review/normal_session_g2e_passage'
PROPOSAL = PASSAGE + '/normal_transition_proposal.json'
REVIEW = PASSAGE + '/normal_transition_review.json'
TRANSITION = 'state/normal_session_transition.json'
COMMITTED = 'state/normal_session_committed.json'
ACTIVE = 'state/normal_session_active.json'
LEDGER = 'state/console_model_turns.json'
TASKS = 'workspace/owner_documents/state/dynamic_tasks.json'
SETTINGS = 'state/task_model_settings.json'
ROUND_VERSION = 'radik.normal_round_binding.v01'
MODES = {'COLD': 3, 'MEMORY_ONLY': 0, 'NATIVE_CONTINUE': 0}
UUID = re.compile('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
_NORMAL_HISTORY_READ_OBSERVER = ContextVar('radik_normal_history_reads', default=None)



_PREPARED_READ_OBSERVER = ContextVar('radik_prepared_app_normal_session_py', default=None)
_HISTORY_PHASE = ContextVar('radik_checked_normal_history_phase', default=None)
_HISTORICAL_MEMBERS = ContextVar('radik_historical_member_candidates', default=None)
# Independent isolated-source projection may name exact read-only location
# adapters. Production has no callback enrollment by caller flag or hash.
_HISTORY_PROFILE_ADAPTERS = ()


def _member_validators():
    from . import console_continuation
    from . import normal_profile, source_admission, stage05_disposition, stage05_disposition_successor
    return {'ack_receipt': console_continuation._stage08_receipt_full, 'initial': _initial_full, 'operation': _validate_operation_full,
        'profile': normal_profile._profile_full, 'round_basis': _historical_round_basis_full,
        'receipt_chain': _historical_receipt_chain_full, 'prefix_heads': _historical_prefix_heads_full,
        'disposition': stage05_disposition._context_full,
        'disposition_successor': stage05_disposition_successor._context_full,
        'source_basis': source_admission._historical_source_basis_full,
        'structural_history_snapshot': _structural_history_snapshot_full}


def _active_historical_members(project=None):
    value = _HISTORICAL_MEMBERS.get()
    if value is None:return None
    code = next(item for item in _make_historical_members.__code__.co_consts
        if type(item) is types.CodeType and item.co_name == 'check')
    require(type(value) is tuple and len(value) == 8 and type(value[4]) is types.FunctionType
        and value[4].__code__ is code and value[4].__globals__ is globals(),
        'normal_history_member_origin')
    cells = dict(zip(value[4].__code__.co_freevars,
        (cell.cell_contents for cell in value[4].__closure__ or ())))
    require(cells.get('capability') is value and cells.get('live') is True
        and value[1] == (os.getpid(), threading.get_ident(), value[0])
        and (project is None or value[0] == Path(project).resolve(strict=True)),
        'normal_history_member_origin')
    return value


def _make_historical_members(project):
    """Candidate material only: each current phase must independently rejoin it."""
    root = Path(project).resolve(strict=True)
    origin = os.getpid(), threading.get_ident(), root
    members = {}
    qualified = None
    live = True
    expected = None
    by_kind = {}
    counts = dict(lookups=0, hits=0, issuer_calls=0, issuances=0, changed_members=0,
        phase_seals=0, phase_seal_reads=0, phase_seal_wall_ns=0, phase_seal_cpu_ns=0,
        qualification_builds=0, qualification_rejoins=0,
        invoke_wall_ns=0, invoke_cpu_ns=0, rejoin_wall_ns=0, rejoin_cpu_ns=0)

    def check():
        require(live and _HISTORICAL_MEMBERS.get() is capability
            and origin == (os.getpid(), threading.get_ident(), root), 'normal_history_member_origin')
        require(expected is not None and all(fn.__code__ is code and fn.__closure__ is closure
            and fn.__defaults__ is defaults and fn.__kwdefaults__ is keywords
            for fn,code,closure,defaults,keywords in expected), 'normal_history_member_predicate_changed')

    def qualification(modules):
        nonlocal qualified
        check()
        if qualified is not None:
            sources, ignored, predicates = qualified
            try:
                _phase_check_predicates(predicates, modules)
                unchanged = all(_phase_read_file(path) == raw for path,raw in sources)
                _phase_check_predicates(predicates, modules)
            except (OSError, ValueError):
                unchanged = False
            if unchanged:
                counts['qualification_rejoins'] += 1
                return sources, ignored, predicates
            # Old material is no proof for a changed implementation. The full
            # existing qualification/fallback determines the refusal semantics.
            members.clear();qualified = None
        sources, ignored = _phase_qualified_functions(modules)
        qualified = sources, ignored, _phase_predicates(modules, ignored)
        counts['qualification_builds'] += 1
        return qualified

    def invoke(kind, args, phase):
        started, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            check()
            require(phase is _active_history_phase(root), 'normal_history_member_origin')
            phase[10](full=True)
            validators = _member_validators()
            require(kind in validators, 'normal_history_phase_result_kind')
            key = kind, _phase_plain(args)
            counts['lookups'] += 1
            row = by_kind.setdefault(kind, dict(lookups=0, hits=0, issuer_calls=0, issuances=0, changed_members=0))
            row['lookups'] += 1
            saved = members.get(key)
            if saved is not None:
                material, reads, presences = saved
                join, join_cpu = time.perf_counter_ns(), time.process_time_ns()
                try:unchanged = phase[12]('REJOIN', reads, presences)
                finally:
                    counts['rejoin_wall_ns'] += time.perf_counter_ns()-join
                    counts['rejoin_cpu_ns'] += time.process_time_ns()-join_cpu
                if unchanged:
                    phase[12]('REPLAY', reads, presences)
                    phase[10](full=True);check()
                    require(_phase_plain(args) == key[1], 'normal_history_phase_material_changed')
                    counts['hits'] += 1;row['hits'] += 1
                    return _phase_copy(material)
                counts['changed_members'] += 1;row['changed_members'] += 1
                del members[key]
            # Only this real validator invocation can issue a reusable member.
            # There is no caller-provided proof or publish-result operation.
            ticket = phase[12]('BEGIN', (), ())
            try:
                counts['issuer_calls'] += 1;row['issuer_calls'] += 1
                result = validators[kind](root, *args)
                phase[10](full=True);check()
                require(_phase_plain(args) == key[1], 'normal_history_phase_material_changed')
                material = _phase_plain(result)
            except BaseException:
                phase[12]('ABORT', ticket, ())
                raise
            reads, presences = phase[12]('END', ticket, ())
            members[key] = material, reads, presences
            counts['issuances'] += 1;row['issuances'] += 1
            return _phase_copy(material)
        finally:
            counts['invoke_wall_ns'] += time.perf_counter_ns()-started
            counts['invoke_cpu_ns'] += time.process_time_ns()-cpu

    def close():
        nonlocal live, qualified
        members.clear();qualified = None;live = False

    def snapshot():
        return dict(schema='radik.historical_member_reuse.v01', counts=dict(counts),
            by_kind={key:dict(value) for key,value in by_kind.items()},
            current_authority_cached=False, retained_candidates=len(members),
            timings_inclusive_not_additive=True, closed=not live)

    def note_seal(wall, cpu, reads):
        counts['phase_seals'] += 1
        counts['phase_seal_reads'] += reads
        counts['phase_seal_wall_ns'] += wall;counts['phase_seal_cpu_ns'] += cpu

    capability = root, origin, qualification, invoke, check, close, snapshot, note_seal
    expected = tuple((fn,fn.__code__,fn.__closure__,fn.__defaults__,fn.__kwdefaults__)
        for fn in capability[2:])
    return capability


@contextmanager
def _historical_member_scope(project):
    """Owned material lifetime, explicitly not a read-only workflow scope."""
    prior = _active_historical_members(project)
    if prior is not None:
        prior[4]();yield prior[6];return
    value = _make_historical_members(project)
    token = _HISTORICAL_MEMBERS.set(value)
    try:yield value[6]
    finally:
        value[5]()
        _HISTORICAL_MEMBERS.reset(token)


def _historical_member_snapshot(project):
    value = _active_historical_members(project)
    return {} if value is None else value[6]()


def _history_member_observe(project, relative, value, presence):
    """Qualified reader notification, including genuine prepared observers."""
    phase = _active_history_phase()
    if phase is not None:phase[11](project, relative, value, presence)


def _phase_plain(value):
    """Immutable, type-preserving material; never a caller's claimed digest."""
    if type(value) in (str, bytes, int, bool, float, type(None)):
        return type(value), value
    if type(value) is dict:
        return dict, tuple((_phase_plain(k), _phase_plain(v)) for k, v in value.items())
    if type(value) in (list, tuple):
        return type(value), tuple(_phase_plain(v) for v in value)
    raise ValueError('normal_history_phase_unsupported_material')


def _phase_copy(material):
    kind, value = material
    if kind is dict:
        return {_phase_copy(k): _phase_copy(v) for k, v in value}
    if kind in (list, tuple):
        return kind(_phase_copy(v) for v in value)
    return value


def _phase_closure_material(value):
    try:
        return 'plain', _phase_plain(value)
    except ValueError:
        if value is Path:
            module = sys.modules.get('pathlib')
            require(Path.__module__ == 'pathlib' and type(module) is types.ModuleType
                and getattr(module, 'Path', None) is Path,
                'normal_history_phase_unsupported_material')
            return 'path_constructor', Path, Path.__mro__, module, module.Path
        if isinstance(value, Path):
            return 'path', type(value), str(value)
        if type(value) in (set, frozenset):
            return type(value), frozenset(_phase_plain(item) for item in value)
        if type(value) is re.Pattern:
            return 'pattern', value, value.pattern, value.flags
        if type(value) is ContextVar:
            return 'contextvar', value
        if type(value) is types.ModuleType:
            return 'module', value, value.__name__, sys.modules.get(value.__name__)
        if type(value) is types.FunctionType:
            return ('function', value, value.__code__, value.__globals__,
                _phase_plain(value.__defaults__), _phase_plain(value.__kwdefaults__), value.__closure__)
        raise ValueError('normal_history_phase_unsupported_material')


def _phase_codes(code):
    result = {code.co_qualname: code}
    for item in code.co_consts:
        if type(item) is types.CodeType:
            result.update(_phase_codes(item))
    return result


def _phase_qualified_functions(modules):
    """Qualify actual code against exact source; only declared adapters differ."""
    sources, code_maps, ignored = {}, {}, {}
    adapter_rows = {(item[0], item[1]): item for item in _HISTORY_PROFILE_ADAPTERS}
    names = {item.__name__ for item in (sys.modules[__name__], *modules[:-1])}
    for module in (sys.modules[__name__], *modules[:-1]):
        module_path = Path(module.__file__)
        module_raw = sources.get(module_path)
        if module_raw is None:module_raw = module_path.read_bytes()
        module_code = compile(module_raw, str(module_path), 'exec')
        module_codes = _phase_codes(module_code)
        source_slots = {item.co_name for item in module_code.co_consts
            if type(item) is types.CodeType and item.co_flags & 2
            and item.co_name != '<lambda>'}
        sources[module_path] = module_raw
        code_maps[module_path] = module_codes
        for name in source_slots:
            function = vars(module).get(name)
            if (type(function) is not types.FunctionType
                    or function.__module__ != module.__name__
                    and (module.__name__, name) not in adapter_rows):
                raise ValueError('normal_history_phase_unsupported_callback')
        for class_code in module_code.co_consts:
            if type(class_code) is not types.CodeType or class_code.co_flags & 2:
                continue
            klass = vars(module).get(class_code.co_name)
            if type(klass) is not type:
                continue
            for method_code in class_code.co_consts:
                if type(method_code) is not types.CodeType or not method_code.co_flags & 2:
                    continue
                method = vars(klass).get(method_code.co_name)
                if method is None and method_code.co_name == '__annotate__':
                    # Python 3.14 stores its source-compiled lazy annotation
                    # helper under this slot; qualify it without evaluating it.
                    method = vars(klass).get('__annotate_func__')
                if type(method) in (staticmethod, classmethod):method = method.__func__
                functions = ((method.fget, method.fset, method.fdel)
                    if type(method) is property else (method,))
                actual = tuple(fn for fn in functions if fn is not None)
                declared = tuple(item for item in class_code.co_consts
                    if type(item) is types.CodeType and item.co_name == method_code.co_name)
                if (not any(type(fn) is types.FunctionType and fn.__code__ == method_code for fn in actual)
                        or not all(type(fn) is types.FunctionType and fn.__code__ in declared
                            and fn.__module__ == module.__name__ for fn in actual)):
                    raise ValueError('normal_history_phase_unsupported_callback')
        for name, function in tuple(vars(module).items()):
            if name.startswith('__') or type(function) is not types.FunctionType:
                continue
            descriptor = adapter_rows.get((module.__name__, name))
            owner = sys.modules.get(function.__module__)
            if descriptor is None and type(owner) is not types.ModuleType:
                raise ValueError('normal_history_phase_unsupported_callback')
            checked = function
            if descriptor is None and function.__module__ not in names:
                continue  # Imported constructors are not validation issuers.
            if descriptor is None and hasattr(function, '__wrapped__'):
                wrapped = function.__wrapped__
                if (type(wrapped) is not types.FunctionType
                        or wrapped.__name__ != function.__name__
                        or function.__code__ is not contextmanager(wrapped).__code__
                        or dict(zip(function.__code__.co_freevars,
                            (cell.cell_contents for cell in function.__closure__ or ()))).get('func') is not wrapped):
                    raise ValueError('normal_history_phase_unsupported_callback')
                checked = wrapped
            if descriptor is not None:
                _module, _name, path_, pin, size, qualname, ignored_names = descriptor
                path = Path(path_)
                require(path.is_absolute() and path.resolve(strict=True) == path,
                    'normal_history_phase_adapter_origin')
                raw = path.read_bytes()
                require(len(raw) == size and hashlib.sha256(raw).hexdigest() == pin
                    and function.__code__.co_qualname == qualname,
                    'normal_history_phase_adapter_changed')
                # This one list receives the existing nonsemantic observation.
                require(ignored_names in ((), ('observations',)),
                    'normal_history_phase_adapter_scope')
                ignored[function] = ignored_names
                closure = dict(zip(function.__code__.co_freevars,
                    (cell.cell_contents for cell in function.__closure__ or ())))
                originals = [closure[key] for key in ('original', 'original_environment') if key in closure]
                require(len(originals) == 1 and type(originals[0]) is types.FunctionType
                    and originals[0].__globals__ is vars(module)
                    and originals[0].__module__ == module.__name__,
                    'normal_history_phase_adapter_scope')
                original_path = Path(module.__file__)
                original_raw = sources.get(original_path)
                if original_raw is None:original_raw = original_path.read_bytes()
                original_codes = code_maps.get(original_path)
                if original_codes is None:
                    original_codes = _phase_codes(compile(original_raw, str(original_path), 'exec'))
                    code_maps[original_path] = original_codes
                require(original_codes.get(originals[0].__code__.co_qualname) == originals[0].__code__,
                    'normal_history_phase_adapter_changed')
                sources[original_path] = original_raw
            else:
                if function.__module__ not in names:
                    raise ValueError('normal_history_phase_unsupported_callback')
                path = Path(owner.__file__)
                raw = sources.get(path)
                if raw is None:raw = path.read_bytes()
            sources[path] = raw
            codes = code_maps.get(path)
            if codes is None:
                codes = _phase_codes(compile(raw, str(path), 'exec'));code_maps[path] = codes
            if codes.get(checked.__code__.co_qualname) != checked.__code__:
                raise ValueError('normal_history_phase_unsupported_callback')
    # The ACK raw domain already checks its private reader machinery, but the
    # newly retained receipt result must additionally come from source-owned
    # semantic issuers, not a foreign function snapshotted at scope entry.
    console = modules[-1]
    console_path = Path(console.__file__)
    console_raw = console_path.read_bytes()
    console_codes = _phase_codes(compile(console_raw, str(console_path), 'exec'))
    console_names = ('_stage08_receipt', '_stage08_receipt_full', '_stage08_approval',
        '_stage08_proposal', '_stage08_reference', '_stage08_allowance_shape',
        '_stage08_source_basis', '_stage08_source_basis_full', '_stage08_bound_reviewer',
        '_stage08_read', '_stage08_read_full', 'canonical', 'digest', 'require')
    for name in console_names:
        function = vars(console).get(name)
        keywords = ({'current': False} if name in ('_stage08_approval', '_stage08_source_basis',
            '_stage08_source_basis_full') else {'_notify': True} if name == '_stage08_read_full' else None)
        require(type(function) is types.FunctionType
            and function.__module__ == console.__name__ and function.__globals__ is vars(console)
            and function.__qualname__ == name and console_codes.get(name) == function.__code__
            and function.__defaults__ is None and _phase_plain(function.__kwdefaults__) == _phase_plain(keywords)
            and function.__closure__ is None, 'normal_history_phase_unsupported_callback')
    sources[console_path] = console_raw
    return tuple(sources.items()), ignored


def _phase_modules():
    from . import console_continuation, normal_profile, stage05_disposition, stage05_disposition_successor
    from . import source_admission
    from config import application_profile_gate, stage08_profile
    from review.transport import model_scope
    return (normal_profile, stage05_disposition, stage05_disposition_successor,
        application_profile_gate, stage08_profile, model_scope, source_admission,
        console_continuation)


def _phase_observers(modules):
    profile, _old, _next, gate, stage08, scope, source, _continuation = modules
    return (scope._PREPARED_READ_OBSERVER, _PREPARED_READ_OBSERVER,
        source._PREPARED_READ_OBSERVER, gate._PREPARED_READ_OBSERVER,
        stage08._PREPARED_READ_OBSERVER)


def _phase_primitives():
    values = (Path.__new__, Path.__init__, Path.exists, Path.stat, Path.lstat, Path.is_absolute, Path.resolve,
        Path.is_symlink, Path.read_bytes, Path.open, Path.__truediv__, Path.__str__,
        Path.__fspath__, Path.parts, Path.anchor, Path.parent, Path.parents, Path.parents.fget,
        os.stat, os.lstat, os.open, os.fstat, os.fdopen, stat.S_ISREG,
        ContextVar.get, ContextVar.set, ContextVar.reset, compile)
    return tuple((value, getattr(value, '__code__', None),
        _phase_plain(getattr(value, '__defaults__', None)),
        _phase_plain(getattr(value, '__kwdefaults__', None))) for value in values)


def _phase_class_material(modules):
    rows = []
    for module in (sys.modules[__name__], *modules[:-1]):
        for name, klass in tuple(vars(module).items()):
            if type(klass) is not type or klass.__module__ != module.__name__:
                continue
            methods = []
            for key, descriptor in tuple(vars(klass).items()):
                if type(descriptor) in (staticmethod, classmethod):functions = (descriptor.__func__,)
                elif type(descriptor) is property:functions = (descriptor.fget, descriptor.fset, descriptor.fdel)
                elif type(descriptor) is types.FunctionType:functions = (descriptor,)
                else:continue
                methods.append((key, descriptor, tuple((fn, fn.__code__, fn.__globals__,
                    _phase_plain(fn.__defaults__), _phase_plain(fn.__kwdefaults__), fn.__closure__)
                    for fn in functions if fn is not None)))
            rows.append((module, name, klass, klass.__mro__, tuple(methods)))
    return tuple(rows)


def _phase_predicates(modules, ignored=None):
    """Exact finite reached namespaces, independent of a returned validation result."""
    rows, constants, adapter_globals = [], [], []
    ignored = {} if ignored is None else ignored
    for module in (sys.modules[__name__], *modules[:-1]):
        namespace = vars(module)
        for name, value in tuple(namespace.items()):
            if name.startswith('__'):
                continue
            if type(value) is types.FunctionType:
                if (value.__module__ not in {item.__name__ for item in (sys.modules[__name__], *modules[:-1])}
                        and value not in ignored):
                    continue
                rows.append((namespace, name, value, value.__code__, value.__globals__,
                    _phase_plain(value.__defaults__), _phase_plain(value.__kwdefaults__),
                    value.__closure__, tuple((key, cell.cell_contents,
                        None if key in ignored.get(value, ()) else _phase_closure_material(cell.cell_contents))
                        for key, cell in zip(value.__code__.co_freevars, value.__closure__ or ()))))
                if value in ignored:
                    for key in value.__code__.co_names:
                        if key in value.__globals__:
                            adapter_globals.append((value.__globals__, key,
                                _phase_closure_material(value.__globals__[key])))
            elif (type(value) in (str, bytes, int, bool, float, type(None), dict, list, tuple,
                    set, frozenset, types.ModuleType, re.Pattern, ContextVar) or isinstance(value, Path)):
                try: constants.append((namespace, name, _phase_closure_material(value)))
                except ValueError: pass
        if module is modules[4]:
            active = namespace.get('_ACTIVE')
            constants.append((namespace, '_ACTIVE_MODE', (active, getattr(active, 'mode', None))))
    imports = tuple((module.__name__, module, sys.modules.get(module.__name__),
        sys.modules.get(module.__name__.rpartition('.')[0]), module.__name__.rpartition('.')[2])
        for module in (sys.modules[__name__], *modules))
    return (tuple(rows), tuple(constants), _HistoricalHeadMaterial._predicate_binding(),
        (sys.modules, imports), tuple(adapter_globals), _phase_primitives(), _phase_class_material(modules))


def _phase_check_predicates(expected, modules):
    rows, constants, historical, imports, adapter_globals, primitives, classes = expected
    require(_phase_primitives() == primitives, 'normal_history_phase_predicate_changed')
    require(_phase_class_material(modules) == classes, 'normal_history_phase_predicate_changed')
    mapping, import_rows = imports
    require(sys.modules is mapping, 'normal_history_phase_predicate_changed')
    for name, module, prior, parent, child in import_rows:
        require(sys.modules.get(name) is module is prior
            and (parent is None or getattr(parent, child, None) is module),
            'normal_history_phase_predicate_changed')
    for namespace, name, function, code, globals_, defaults, keywords, closure, cells in rows:
        require(namespace.get(name) is function and function.__code__ is code
            and function.__globals__ is globals_ and function.__closure__ is closure
            and _phase_plain(function.__defaults__) == defaults
            and _phase_plain(function.__kwdefaults__) == keywords
            and all(cell.cell_contents is value and
                (material is None or _phase_closure_material(cell.cell_contents) == material)
                for cell, (_key, value, material) in zip(closure or (), cells)),
            'normal_history_phase_predicate_changed')
    for namespace, name, value in constants:
        if name == '_ACTIVE_MODE':
            active = namespace.get('_ACTIVE')
            require(active is value[0] and getattr(active, 'mode', None) == value[1],
                'normal_history_phase_predicate_changed')
        else:
            require(name in namespace and _phase_closure_material(namespace[name]) == value,
                'normal_history_phase_predicate_changed')
    for namespace, name, value in adapter_globals:
        require(name in namespace and _phase_closure_material(namespace[name]) == value,
            'normal_history_phase_predicate_changed')
    require(_HistoricalHeadMaterial._predicate_binding() == historical,
        'normal_history_phase_predicate_changed')


def _active_history_phase(project=None):
    phase = _HISTORY_PHASE.get()
    if phase is None:
        return None
    code = next(value for value in _make_history_phase.__code__.co_consts
        if type(value) is types.CodeType and value.co_name == 'check')
    require(type(phase) is tuple and len(phase) == 13
        and type(phase[10]) is types.FunctionType and phase[10].__code__ is code
        and phase[10].__globals__ is globals(), 'normal_history_phase_origin')
    cells = dict(zip(phase[10].__code__.co_freevars,
        (cell.cell_contents for cell in phase[10].__closure__ or ())))
    require(cells.get('capability') is phase and cells.get('live') is True
        and phase[1] == (os.getpid(), threading.get_ident(), phase[0])
        and (project is None or phase[0] == Path(project).resolve(strict=True)),
        'normal_history_phase_origin')
    return phase


def _prepared_observer_binding(observer, observers, *, qualify=False):
    from . import prepared_dispatch
    klass = prepared_dispatch._ValidatedReads
    require(type(observer) is klass and not observer.closed
        and observer.origin == (os.getpid(), threading.get_ident())
        and observer.observers == observers
        and all(item.get() is observer for item in observers)
        and type(observer.rows) is dict and type(observer.presences) is dict
        and set(vars(observer)) == {'project','origin','observers','rows','presences','closed'},
        'normal_history_phase_observer')
    names = ('__init__', '_observe_read', '_observe_presence', 'finish')
    rows = tuple((name, getattr(klass, name), getattr(klass, name).__code__,
        getattr(klass, name).__globals__, getattr(klass, name).__defaults__,
        getattr(klass, name).__kwdefaults__) for name in names)
    require(all(type(fn) is types.FunctionType and globals_ is vars(prepared_dispatch)
        and fn.__module__ == prepared_dispatch.__name__ for _name, fn, _code, globals_, _d, _k in rows),
        'normal_history_phase_observer')
    if qualify:
        path = Path(prepared_dispatch.__file__)
        codes = _phase_codes(compile(path.read_bytes(), str(path), 'exec'))
        if not all(codes.get(fn.__code__.co_qualname) == fn.__code__ for _name,fn,*_rest in rows):
            raise ValueError('normal_history_phase_unsupported_callback')
    return (klass, rows, prepared_dispatch._read_observers,
        prepared_dispatch._read_observers.__code__, prepared_dispatch._predicates())


def _phase_read_file(path):
    """An exact physical close of an already enrolled absolute owned path."""
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
        'normal_history_phase_dependency_changed')
    parent = Path(path.anchor)
    for part in path.parts[1:]:
        parent /= part
        require(not parent.is_symlink(), 'normal_history_phase_dependency_changed')
    before = path.stat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(64 * 1024 * 1024 + 1)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
        info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        and before.st_size <= 64 * 1024 * 1024 and len(raw) == before.st_size
        and identity(before) == identity(opened) == identity(after),
        'normal_history_phase_dependency_changed')
    return raw


def _make_history_phase(project, modules, observers, inherited):
    """Issue one in-process proof from genuine validators and recorded reads only."""
    root = Path(project).resolve(strict=True)
    origin = os.getpid(), threading.get_ident(), root
    members = _active_historical_members(root)
    if members is None:
        source_rows, ignored = _phase_qualified_functions(modules)
        predicates = _phase_predicates(modules, ignored)
    else:
        source_rows, ignored, predicates = members[2](modules)
    cache, raw_rows, presence_rows = {}, {}, {}
    captures, joined_raw, joined_presence = [], {}, {}
    owned_observer = inherited is None
    live = True
    suspended = False
    busy = False
    expected = None
    observer_binding = None if inherited is None else _prepared_observer_binding(inherited, observers, qualify=True)
    continuation = modules[-1]
    ack_observer = continuation._HISTORICAL_MEMBER_READ_OBSERVER
    ack_resolver = continuation._HISTORICAL_MEMBER_RESOLVER

    class Recorder:
        def _observe_read(self, project, relative, raw):
            check()
            require(type(raw) is bytes and Path(project).is_absolute()
                and type(relative) is str and not Path(relative).is_absolute()
                and '..' not in Path(relative).parts, 'normal_history_phase_read_origin')
            key = str(Path(project)), relative
            prior = raw_rows.get(key)
            require(prior is None or prior == raw, 'normal_history_phase_dependency_changed')
            raw_rows[key] = raw
            capture(project, relative, raw, False)

        def _observe_presence(self, project, relative, present):
            check()
            require(type(present) is bool, 'normal_history_phase_presence')
            key = str(Path(project)), relative
            require(key not in presence_rows or presence_rows[key] is present,
                'normal_history_phase_dependency_changed')
            presence_rows[key] = present
            capture(project, relative, present, True)

    observer = Recorder() if owned_observer else inherited

    def check(*, full=False):
        require(live and not suspended and _HISTORY_PHASE.get() is capability
            and origin == (os.getpid(), threading.get_ident(), root)
            and _phase_observers(modules) == observers
            and continuation._HISTORICAL_MEMBER_READ_OBSERVER is ack_observer
            and ack_observer.get() is _history_member_observe
            and continuation._HISTORICAL_MEMBER_RESOLVER is ack_resolver
            and ack_resolver.get() is _phase_result
            and all(item.get() is observer for item in observers),
            'normal_history_phase_origin')
        require(expected is not None and all(fn.__code__ is code and fn.__closure__ is closure
            and fn.__defaults__ is defaults and fn.__kwdefaults__ is keywords
            for fn, code, closure, defaults, keywords in expected), 'normal_history_phase_predicate_changed')
        if owned_observer:
            require(type(observer) is Recorder and not vars(observer)
                and observer._observe_read.__func__ is Recorder._observe_read
                and observer._observe_presence.__func__ is Recorder._observe_presence,
                'normal_history_phase_observer')
        if full:
            _phase_check_predicates(predicates, modules)
            if observer_binding is not None:
                require(_prepared_observer_binding(observer, observers) == observer_binding,
                    'normal_history_phase_observer')

    def absorb():
        if not owned_observer:
            for path, raw in observer.rows.items():
                key = str(path.parent), path.name
                prior = raw_rows.get(key)
                require(prior is None or prior == raw, 'normal_history_phase_dependency_changed')
                raw_rows[key] = raw
            for path, present in observer.presences.items():
                key = str(path.parent), path.name
                require(key not in presence_rows or presence_rows[key] is present,
                    'normal_history_phase_dependency_changed')
                presence_rows[key] = present

    def capture(project_, relative, value, presence_):
        check()
        require(type(presence_) is bool and type(relative) is str
            and Path(project_).is_absolute() and not Path(relative).is_absolute()
            and '..' not in Path(relative).parts
            and (type(value) is bool if presence_ else type(value) is bytes),
            'normal_history_phase_read_origin')
        key = str(Path(project_)), relative
        for _ticket, reads, presences in captures:
            target = presences if presence_ else reads
            require(key not in target or target[key] == value, 'normal_history_phase_dependency_changed')
            target[key] = value

    def replay(rows, presences):
        # Nested hits enroll their whole closure in every enclosing member even
        # when the external recorder already owns the bytes and needs no call.
        for (project_, relative), raw in rows:capture(project_, relative, raw, False)
        for (project_, relative), present in presences:capture(project_, relative, present, True)
        if owned_observer:
            for key,raw in rows:
                require(key not in raw_rows or raw_rows[key] == raw, 'normal_history_phase_dependency_changed')
                raw_rows[key] = raw
            for key,present in presences:
                require(key not in presence_rows or presence_rows[key] is present, 'normal_history_phase_dependency_changed')
                presence_rows[key] = present
            return
        for (project_, relative), raw in rows:
            if observer.rows.get(Path(project_) / relative) != raw:
                observer._observe_read(Path(project_), relative, raw)
        for (project_, relative), present in presences:
            if observer.presences.get(Path(project_) / relative) is not present:
                observer._observe_presence(Path(project_), relative, present)
        absorb()

    def replay_issued_member(rows, presences):
        # Only closure-private tuples issued by a genuine member validator enter
        # here. Their origin/key normalization was checked during capture; a
        # replay is not another physical observation or caller-provided proof.
        check()
        require(type(rows) is tuple and type(presences) is tuple,
            'normal_history_phase_read_origin')
        for batch, presence_ in ((rows, False), (presences, True)):
            for item in batch:
                require(type(item) is tuple and len(item) == 2,
                    'normal_history_phase_read_origin')
                key, value = item
                require(type(key) is tuple and len(key) == 2
                    and type(key[0]) is str and type(key[1]) is str
                    and (type(value) is bool if presence_ else type(value) is bytes),
                    'normal_history_phase_read_origin')
        # Propagate every transitive dependency even when the external recorder
        # already owns it. Each enclosing genuine issuer gets its own closure.
        for _ticket, captured, absent in captures:
            for batch, target in ((rows, captured), (presences, absent)):
                for key, value in batch:
                    require(key not in target or target[key] == value,
                        'normal_history_phase_dependency_changed')
                    target[key] = value
        if owned_observer:
            for batch, target in ((rows, raw_rows), (presences, presence_rows)):
                for key, value in batch:
                    require(key not in target or target[key] == value,
                        'normal_history_phase_dependency_changed')
                    target[key] = value
        else:
            # Fresh notifications keep the original qualified observer path and
            # per-notification origin checks. Already-owned rows need no call.
            for (project_, relative), raw in rows:
                if observer.rows.get(Path(project_) / relative) != raw:
                    check()
                    observer._observe_read(Path(project_), relative, raw)
                    check()
            for (project_, relative), present in presences:
                if observer.presences.get(Path(project_) / relative) is not present:
                    check()
                    observer._observe_presence(Path(project_), relative, present)
                    check()
            # Full phase-result issuance and final physical seal still absorb
            # the entire inherited union. This hit issues no new full result.
        check()

    def member(action, reads, presences):
        # The genuine member invoker checks the full graph before/after its
        # operation; only a physical rejoin introduces another callback boundary.
        check()
        require(_active_historical_members(root) is members and members is not None,
            'normal_history_member_origin')
        members[4]()
        if action == 'BEGIN':
            ticket = object();captures.append((ticket, {}, {}));return ticket
        if action in ('END', 'ABORT'):
            require(captures and captures[-1][0] is reads, 'normal_history_member_capture')
            _ticket, captured, absent = captures.pop()
            return tuple(captured.items()), tuple(absent.items())
        if action == 'REPLAY':
            replay_issued_member(reads, presences);return None
        require(action == 'REJOIN', 'normal_history_member_capture')
        unchanged = True
        for key, raw in reads:
            if key not in joined_raw:
                try:joined_raw[key] = _phase_read_file(Path(key[0])/key[1])
                except (OSError, ValueError):unchanged = False;break
            if joined_raw[key] != raw:unchanged = False;break
        if unchanged:
            for key, present in presences:
                if key not in joined_presence:
                    target = Path(key[0])/key[1]
                    try:
                        valid = target.is_absolute() and all(not item.is_symlink() for item in (target,*target.parents))
                        if not valid:unchanged = False;break
                        joined_presence[key] = target.exists()
                    except OSError:unchanged = False;break
                if joined_presence[key] is not present:unchanged = False;break
        check(full=True)
        return unchanged

    def invoke(kind, args):
        check()
        from . import normal_profile, source_admission
        validators = dict(_member_validators(), history=_validate_history_full,
            historical_ledger=_historical_ledger_full)
        if members is not None and kind in _member_validators():
            return members[3](kind, args, capability)
        check(full=True)
        require(kind in validators, 'normal_history_phase_result_kind')
        key = kind, _phase_plain(args)
        value = cache.get(key)
        if value is not None:
            result, reads, presences = value
            replay(reads, presences)
            check(full=True)
            require(_phase_plain(args) == key[1], 'normal_history_phase_material_changed')
            return _phase_copy(result)
        result = validators[kind](root, *args)
        check(full=True)
        require(_phase_plain(args) == key[1], 'normal_history_phase_material_changed')
        absorb()
        # Private immutable issuance follows the genuine validator. A mutable
        # returned dictionary is a copy and cannot alter the stored conclusion.
        material = _phase_plain(result)
        cache[key] = material, tuple(raw_rows.items()), tuple(presence_rows.items())
        return _phase_copy(material)

    def presence(project_, relative, present):
        if busy or suspended:
            return
        check()
        observer._observe_presence(project_, relative, present)

    def seal():
        nonlocal busy
        started, cpu = time.perf_counter_ns(), time.process_time_ns()
        check(full=True)
        absorb()
        tokens = [(item, item.set(None)) for item in observers]
        busy = True
        try:
            from .console_continuation import _request_ack_uncached
            with _request_ack_uncached():
                for (project_, relative), expected_raw in tuple(raw_rows.items()):
                    require(_phase_read_file(Path(project_) / relative) == expected_raw,
                        'normal_history_phase_dependency_changed')
                for (project_, relative), present in tuple(presence_rows.items()):
                    if not owned_observer:
                        # The genuine inherited recorder preserves absolute
                        # origins; an optional target's parent need not exist.
                        target = Path(project_) / relative
                        require(type(present) is bool and target.is_absolute()
                            and all(not node.is_symlink() for node in (target, *target.parents)),
                            'normal_history_phase_dependency_changed')
                        require(target.exists() is present,
                            'normal_history_phase_dependency_changed')
                        continue
                    require(_path(Path(project_), relative).exists() is present,
                        'normal_history_phase_dependency_changed')
        finally:
            busy = False
            for item, token in reversed(tokens): item.reset(token)
            if members is not None:
                members[7](time.perf_counter_ns()-started, time.process_time_ns()-cpu, len(raw_rows))
        check(full=True)

    def clear():
        cache.clear(); raw_rows.clear(); presence_rows.clear()
        captures.clear(); joined_raw.clear(); joined_presence.clear()

    def suspend():
        nonlocal suspended
        seal(); clear(); suspended = True

    def resume():
        nonlocal suspended
        clear(); suspended = False

    def close():
        nonlocal live
        clear(); live = False

    capability = (root, origin, observer, owned_observer, invoke, presence,
        seal, suspend, resume, close, check, capture, member)
    expected = tuple((fn, fn.__code__, fn.__closure__, fn.__defaults__, fn.__kwdefaults__)
        for fn in (*capability[4:], Recorder._observe_read, Recorder._observe_presence, replay_issued_member))
    for path, body in source_rows:
        raw_rows[(str(path.parent), path.name)] = body
    return capability


@contextmanager
def _checked_history_phase(project):
    """Finite read-only semantic lifetime; writes must cross _history_change."""
    from config.pilot_layout import current as pilot_layout
    if pilot_layout(project) is not None:
        # v06 performs its own full bounded reads; no legacy historical proof is reused.
        yield
        return
    from .console_continuation import _checked_history_reads, _checked_history_deferred
    with _checked_history_reads(project):
        active = _active_history_phase(project)
        if active is not None:
            require(active[0] == Path(project).resolve(strict=True), 'normal_history_phase_origin')
            active[10](full=True)
            yield
            return
        modules = _phase_modules()
        observers = _phase_observers(modules)
        values = tuple(item.get() for item in observers)
        ack_observer = modules[-1]._HISTORICAL_MEMBER_READ_OBSERVER
        ack_resolver = modules[-1]._HISTORICAL_MEMBER_RESOLVER
        if ack_observer.get() is not None or ack_resolver.get() is not None:
            yield
            return
        inherited = None
        if any(value is not None for value in values):
            from .prepared_dispatch import _ValidatedReads
            first = values[0]
            if (type(first) is not _ValidatedReads or any(value is not first for value in values)
                    or not hasattr(first, 'presences')):
                yield
                return
            inherited = first
        if not _checked_history_deferred(project):
            yield
            return
        try:
            phase = _make_history_phase(project, modules, observers, inherited)
        except ValueError as error:
            if error.args not in (('normal_history_phase_unsupported_material',),
                    ('normal_history_phase_unsupported_callback',)):
                raise
            yield
            return
        token = _HISTORY_PHASE.set(phase)
        tokens = [(item, item.set(phase[2])) for item in observers] if inherited is None else []
        ack_token = ack_observer.set(_history_member_observe)
        resolver_token = ack_resolver.set(_phase_result)
        try:
            yield
            phase[6]()
        finally:
            phase[9]()
            ack_resolver.reset(resolver_token)
            ack_observer.reset(ack_token)
            for item, previous in reversed(tokens): item.reset(previous)
            _HISTORY_PHASE.reset(token)


@contextmanager
def _history_change(project):
    """Never let a read-only preimage certify a mutation or its postimage."""
    phase = _active_history_phase(project)
    if phase is None:
        yield
        return
    require(phase[0] == Path(project).resolve(strict=True), 'normal_history_phase_origin')
    phase[7]()
    modules = _phase_modules()
    tokens = [(item, item.set(None)) for item in _phase_observers(modules)] if phase[3] else []
    ack = modules[-1]._HISTORICAL_MEMBER_READ_OBSERVER
    ack_token = ack.set(None)
    resolver = modules[-1]._HISTORICAL_MEMBER_RESOLVER
    resolver_token = resolver.set(None)
    token = _HISTORY_PHASE.set(None)
    try:
        yield
    finally:
        _HISTORY_PHASE.reset(token)
        resolver.reset(resolver_token)
        ack.reset(ack_token)
        for item, previous in reversed(tokens): item.reset(previous)
        phase[8]()


def _phase_result(project, kind, args):
    active = _active_history_phase(project)
    if active is None:
        return False, None
    require(active[0] == Path(project).resolve(strict=True), 'normal_history_phase_origin')
    return True, active[4](kind, args)


def _history_phase_predicate_binding():
    """Executable dependency rows for the existing prepared-current capsule."""
    from . import normal_profile, source_admission
    functions = (_member_validators, _active_historical_members, _make_historical_members,
        _historical_member_scope, _historical_member_scope.__wrapped__, _historical_member_snapshot, _history_member_observe,
        _historical_round_basis_full, _historical_receipt_chain_full, _historical_prefix_heads_full,
        _structural_history_snapshot_full, _validate_history_full,
        _phase_plain, _phase_copy, _phase_closure_material, _phase_codes,
        _phase_qualified_functions, _phase_modules, _phase_observers, _phase_primitives,
        _phase_class_material,
        _phase_predicates, _phase_check_predicates, _active_history_phase,
        _prepared_observer_binding, _phase_read_file, _make_history_phase,
        _checked_history_phase, _checked_history_phase.__wrapped__,
        _history_change, _history_change.__wrapped__, _phase_result,
        _history_phase_predicate_binding, _initial_full, _validate_operation_full,
        _historical_ledger_full, normal_profile._profile_full,
        source_admission._historical_source_basis_full)
    return (tuple((function, function.__code__, function.__defaults__,
        function.__kwdefaults__, function.__closure__) for function in functions),
        _HISTORY_PHASE, _HISTORICAL_MEMBERS, _HISTORY_PROFILE_ADAPTERS)

def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def _hash(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _identity(operation, run):
    require(type(operation) is str and UUID.fullmatch(operation) is not None
        and type(run) is str and re.fullmatch('[0-9a-f]{12}', run), 'normal_operation_identity')


def _path(project, relative):
    require(type(relative) is str and relative and '\\' not in relative
        and not relative.startswith('/') and all(p not in ('', '.', '..') for p in relative.split('/')),
        'normal_owned_path')
    root = Path(project).resolve(strict=True)
    path = root
    for part in relative.split('/'):
        path = path / part
        require(not path.is_symlink(), 'normal_owned_symlink')
    require(path.resolve().is_relative_to(root), 'normal_owned_path')
    phase = _active_history_phase()
    if phase is not None:
        phase[5](project, relative, path.exists())
    return path


def _read(project, relative, cap=32 * 1024 * 1024):
    path = _path(project, relative)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= cap,
            'normal_regular_bound')
        raw = stream.read(cap + 1)
    require(len(raw) <= cap, 'normal_regular_bound')
    observer = _NORMAL_HISTORY_READ_OBSERVER.get()
    if observer is not None:
        observer._observe_read(_read, (project, relative, cap), raw)
    prepared_observer = _PREPARED_READ_OBSERVER.get()
    if prepared_observer is not None:
        prepared_observer._observe_read(project, relative, raw)
    return raw


def _json(project, relative):
    raw = _read(project, relative)
    value = json.loads(raw)
    return raw, value


def _ref(reference):
    require(type(reference) is dict and set(reference) in ({'path','sha256'},{'path','sha256','size_bytes'})
        and ('size_bytes'not in reference or type(reference['size_bytes'])is int and 0<=reference['size_bytes']<=32*1024*1024)
        and _hash(reference['sha256']) and type(reference['path']) is str,
        'normal_reference')
    return reference


def _reference(project, reference):
    _ref(reference)
    raw = _read(project, reference['path'])
    require(digest(raw) == reference['sha256']and('size_bytes'not in reference or len(raw)==reference['size_bytes']), 'normal_reference_changed')
    value = json.loads(raw)
    return value


def _sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _exclusive(project, relative, value):
    with _history_change(project):
        return _exclusive_full(project, relative, value)


def _exclusive_full(project, relative, value):
    path = _path(project, relative)
    parent_existed=path.parent.exists()
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not parent_existed:_sync(path.parent.parent)
    # A visible partial or prior receipt is a refusal, never a repair/regrant.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    raw = canonical(value)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _sync(path.parent)
    require(_read(project, relative) == raw, 'normal_write_readback')
    return {'path': relative, 'sha256': digest(raw)}


def _replace(project, relative, value):
    with _history_change(project):
        return _replace_full(project, relative, value)


def _replace_full(project, relative, value):
    path = _path(project, relative)
    pending = relative + '.pending'
    _exclusive(project, pending, value)
    os.replace(_path(project, pending), path)
    _sync(path.parent)
    require(_read(project, relative) == canonical(value), 'normal_write_readback')


def _owner_lock(project, fd):
    from review.transport.model_scope import OWNER_LOCK_PATH
    require(type(fd) is int and fd >= 0, 'normal_owner_lock')
    info, target = os.fstat(fd), _path(project, OWNER_LOCK_PATH).stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
        and stat.S_IMODE(info.st_mode) == 0o600
        and (info.st_dev, info.st_ino) == (target.st_dev, target.st_ino), 'normal_owner_lock')
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def policy(project):
    raw, value = _json(project, POLICY)
    expected = dict(schema='radik.normal_session_policy.v01', scope='console',
        authority='EXPLICIT_OWNER_OPERATION_AND_USER_COMMAND', lifetime_task_quota=None,
        modes=MODES, max_active_requests=1, max_console_attempts=1000000,
        automatic_retries=0, native_u2_max_revisions=2, native_work_max_model_calls=0,
        native_e_max_provider_calls=0, request_deadline_seconds=600,
        reuse_window_seconds=7200, informational_horizon_seconds=10800,
        historical_task_policy='IMMUTABLE_LEGACY_MEANINGS_ONLY')
    require(type(value) is dict and value == expected
        and all(type(value[key]) is int for key in ('max_active_requests', 'max_console_attempts',
            'automatic_retries', 'native_u2_max_revisions', 'native_work_max_model_calls',
            'native_e_max_provider_calls', 'request_deadline_seconds', 'reuse_window_seconds',
            'informational_horizon_seconds')) and all(type(n) is int for n in value['modes'].values()),
        'normal_policy_shape')
    return raw, value


def approval(project):
    raw, proposal = _json(project, PROPOSAL)
    review_raw, review = _json(project, REVIEW)
    require(type(proposal) is dict and set(proposal) == {'schema', 'before_ledger_ref',
        'task_state_ref', 'normal_policy_ref', 'source_review_ref', 'source_identity_sha256',
        'auth_source_identity_sha256', 'source_admission_ref'}
        and proposal['schema'] == 'radik.normal_session_transition_proposal.v01'
        and all(_hash(proposal[key]) for key in ('source_identity_sha256', 'auth_source_identity_sha256')),
        'normal_transition_proposal')
    require(review.get('reviewer') == '/root/semantic_continuation_reviewer'
        and review.get('status') == 'ACCEPTED_FOR_FUTURE_NORMAL_SESSION_TRANSITION'
        and review.get('proposal_sha256') == digest(raw)
        and all(review.get(key) == proposal[key] for key in
            ('source_identity_sha256', 'auth_source_identity_sha256')), 'normal_transition_review')
    before = _reference(project, proposal['before_ledger_ref'])
    tasks = _reference(project, proposal['task_state_ref'])
    source = _reference(project, proposal['source_review_ref'])
    _reference(project, proposal['source_admission_ref'])
    policy_raw, _ = policy(project)
    require(proposal['normal_policy_ref'] == {'path': POLICY, 'sha256': digest(policy_raw)}
        and all(proposal[key]['path'].startswith(PASSAGE+'/') for key in
            ('before_ledger_ref','task_state_ref','source_review_ref','source_admission_ref'))
        and source.get('reviewer') == '/root/semantic_continuation_reviewer'
        and digest(source['pins']) == proposal['source_identity_sha256']
        and source.get('auth_source_identity_sha256') == proposal['auth_source_identity_sha256']
        and before.get('version') == 'radik.console_turn_ledger.v04'
        and before.get('active_attempt_id') is None and tasks.get('active_task_id') is None,
        'normal_transition_basis')
    return raw, proposal, review_raw, before, tasks


def _initial(project):
    reused, result = _phase_result(project, 'initial', ())
    return result if reused else _initial_full(project)


def _initial_full(project):
    proposal_raw, proposal, review_raw, before, _tasks = approval(project)
    raw, transition = _json(project, TRANSITION)
    require(type(transition) is dict and set(transition) == {'schema', 'proposal_ref', 'review_ref'}
        and transition['schema'] == 'radik.normal_session_transition.v01'
        and transition['proposal_ref'] == {'path': PROPOSAL, 'sha256': digest(proposal_raw)}
        and transition['review_ref'] == {'path': REVIEW, 'sha256': digest(review_raw)},
        'normal_transition_binding')
    reference = {'path': TRANSITION, 'sha256': digest(raw)}
    initial = dict(before, version=VERSION, normal_policy_transition_ref=reference)
    initial['ledger_sha256'] = digest({k: v for k, v in initial.items() if k != 'ledger_sha256'})
    return reference, initial, before, proposal


def historical_ledger(project, ledger):
    reused, result = _phase_result(project, 'historical_ledger', (ledger,))
    return result if reused else _historical_ledger_full(project, ledger)


def _historical_ledger_full(project, ledger):
    """Validate the v05 transition and project old headers, without recursive I/O."""
    require(type(ledger) is dict and ledger.get('version') == VERSION, 'normal_ledger_version')
    reference, initial, before, _proposal = _initial(project)
    _raw, commit = _json(project, COMMITTED)
    require(commit == dict(schema='radik.normal_session_commit.v01', transition_ref=reference,
        before_ledger_sha256=digest(canonical(before)), before_head=before['ledger_sha256'],
        initial_ledger_sha256=digest(canonical(initial)), initial_head=initial['ledger_sha256']),
        'normal_transition_commit')
    require(set(ledger) == set(initial) and ledger['normal_policy_transition_ref'] == reference
        and ledger['ledger_sha256'] == digest({k: v for k, v in ledger.items() if k != 'ledger_sha256'})
        and ledger['attempts'][:len(before['attempts'])] == before['attempts']
        and all(ledger[k] == initial[k] for k in initial
            if k not in ('attempts', 'active_attempt_id', 'ledger_sha256', 'console_continuation_chain')),
        'normal_historical_prefix')
    if ledger['console_continuation_chain'] != initial['console_continuation_chain']:
        from .console_continuation import validate_stage08_v05_suffix
        validate_stage08_v05_suffix(project, ledger, initial)
    view = {k: v for k, v in ledger.items() if k != 'normal_policy_transition_ref'}
    view['version'] = before['version']
    view['ledger_sha256'] = digest({k: v for k, v in view.items() if k != 'ledger_sha256'})
    return view


def require_historical_head(project, ledger, counted, recorded_head):
    """Match one exact validated receipt-chain prefix to a recorded old head."""
    historical_ledger(project, ledger)
    _reference, initial, _before, _proposal = _initial(project)
    require(type(counted) is int and 0 <= counted <= len(ledger['attempts'])
        and _hash(recorded_head), 'normal_historical_head_shape')
    refs = ledger['console_continuation_chain'];minimum = len(initial['console_continuation_chain'])
    matches = 0
    for length in range(minimum, len(refs)+1):
        # Every candidate chain is a prefix of the already validated v05 chain.
        # A later ACK cannot describe a head before its exact attempt prefix.
        if length > minimum:
            from .console_continuation import _stage08_receipt
            context = _stage08_receipt(project, refs[length-1])
            if len(context['before']['attempts']) > counted:continue
        prefix = dict(ledger, attempts=ledger['attempts'][:counted], active_attempt_id=None,
            console_continuation_chain=refs[:length])
        matches += recorded_head == digest({key:value for key,value in prefix.items() if key != 'ledger_sha256'})
    require(matches == 1, 'normal_historical_head_changed')
    return True


def _historical_receipt_chain_full(project, references):
    from .console_continuation import _stage08_receipt
    _reference_, initial, _before, _proposal = _initial(project)
    minimum = len(initial['console_continuation_chain'])
    require(references[:minimum] == initial['console_continuation_chain'],
        'normal_historical_prefix')
    counts = tuple(len(_stage08_receipt(project, item)['before']['attempts'])
        for item in references[minimum:])
    return minimum, counts


def _historical_prefix_heads_full(project, header, attempts, references, minimum, receipt_counts, counted):
    # Pure candidate construction only. Range, validated chain and unique match
    # remain the responsibility of the current historical-head validator.
    heads = []
    for length in range(minimum, len(references)+1):
        if length > minimum and receipt_counts[length-minimum-1] > counted:
            continue
        prefix = dict(header, attempts=attempts, active_attempt_id=None,
            console_continuation_chain=references[:length])
        heads.append(digest(prefix))
    return tuple(heads)


class _HistoricalHeadMaterial:
    """One caller-owned historical snapshot; never current operation authority.

    Genuine validators create the material while both raw readers record their
    complete transitive dependencies. Pure prefix comparisons may then share it
    until a callback boundary. Every recorded raw dependency is reread before
    that boundary or successful scope exit. No state survives the caller.
    """
    def __init__(self, project, ledger, task_state):
        self.project = Path(project).resolve(strict=True)
        self.ledger, self.task_state = ledger, task_state
        self.origin = (os.getpid(), threading.get_ident(), str(self.project))
        self.inputs = (canonical(ledger), canonical(task_state))
        self.predicates = self._predicate_binding()
        self.records, self.heads = {}, {}
        self.minimum = None
        self.receipt_counts = ()
        self._prepared_guard = None
        self.capturing = False
        self.closed = False

    @staticmethod
    def _predicate_binding():
        from . import console_continuation as continuation, normal_profile
        from .stage05_disposition import validate_round as disposition
        from .stage05_disposition_successor import validate_round as successor
        functions = (_HistoricalHeadMaterial.__enter__, _HistoricalHeadMaterial.__exit__,
            _HistoricalHeadMaterial._predicate_binding, _HistoricalHeadMaterial._check,
            _HistoricalHeadMaterial._observe_read, _HistoricalHeadMaterial._prepare,
            _HistoricalHeadMaterial._rejoin_prepared,
            _HistoricalHeadMaterial.require_head, _HistoricalHeadMaterial.barrier,
            _HistoricalHeadMaterial._discard, _read, _path, _json, _ref, _reference, _initial, approval, policy,
            _initial_full, _historical_ledger_full, _validate_operation_full,
            _phase_result, _active_history_phase, _history_phase_predicate_binding,
            canonical, digest, require, _hash, historical_ledger, require_historical_head, validate_operation,
            validate_round, normal_profile.validate_operation, normal_profile.profile,
            normal_profile._profile_full, normal_profile.reconcile_index,
            disposition, successor, continuation._stage08_read, continuation._stage08_read_full,
            continuation._request_ack_read_scope, continuation._request_ack_uncached,
            continuation._request_ack_read_predicate_binding, continuation._checked_history_reads,
            continuation._CheckedHistoryReads.__init__, continuation._CheckedHistoryReads.__enter__,
            continuation._CheckedHistoryReads.__exit__, continuation._checked_history_deferred,
            *continuation._REQUEST_ACK_READ_DOMAIN,
            continuation._make_request_ack_read_domain, continuation._stage08_reference,
            continuation._stage08_source_basis, continuation._stage08_source_basis_full,
            continuation._stage08_bound_reviewer, continuation._stage08_proposal,
            continuation._stage08_approval, continuation._stage08_receipt, continuation._stage08_receipt_full,
            continuation._stage08_allowance_shape, continuation.validate_stage08_v05_suffix,
            continuation.canonical, continuation.digest, continuation.require)
        constants = (VERSION, POLICY, PASSAGE, MODES, PROPOSAL, REVIEW, TRANSITION, COMMITTED,
            os.O_RDONLY, os.O_NOFOLLOW, os.O_NONBLOCK,
            continuation.STAGE08_PROPOSAL_VERSION, continuation.STAGE08_RECEIPT_VERSION,
            continuation.STAGE08_ALLOWANCE_VERSION, continuation.STAGE08_REVIEWER,
            continuation.STAGE08_SELECTED, continuation.STAGE08_SCOPE, continuation.MAX_RECEIPTS,
            continuation.STAGE08_BOUND_PROPOSAL_VERSION, continuation.STAGE08_BOUND_RECEIPT_VERSION,
            continuation.STAGE08_BOUND_REVIEWER, continuation.STAGE08_SOURCE_BASIS_VERSION,
            continuation.STAGE08_CURRENT_BOUND_PROFILE, continuation.STAGE08_SUCCESSOR_BOUND_PROFILE,
            continuation.STAGE08_OWNER_SOURCE13_BOUND_PROFILE, continuation.STAGE08_OWNER22_BOUND_PROFILE,
            continuation.STAGE08_CURRENT_BOUND_REVIEWER)
        primitives = (json.loads, json.dumps, hashlib.sha256, os.open, os.fstat, os.fdopen,
            continuation.io.open, type(continuation._STAGE08_SHA256_PATTERN).fullmatch,
            os.getpid, threading.get_ident,
            Path.resolve, Path.is_symlink, Path.is_relative_to, Path.__truediv__,
            re.fullmatch, stat.S_ISREG)
        bindings = tuple((function, getattr(function, '__code__', None),
            canonical(getattr(function, '__defaults__', None)),
            canonical(getattr(function, '__kwdefaults__', None))) for function in (*functions, *primitives))
        return (bindings, canonical(constants), _NORMAL_HISTORY_READ_OBSERVER,
            continuation._NORMAL_HISTORY_READ_OBSERVER, continuation._HISTORICAL_MEMBER_READ_OBSERVER, continuation._HISTORICAL_MEMBER_RESOLVER, continuation._CHECKED_HISTORY_READS, continuation._REQUEST_ACK_READ_DOMAIN,
            continuation._REQUEST_ACK_READ_ANCHOR,
            (id(continuation.io), continuation.io),
            (id(continuation._STAGE08_SHA256_PATTERN), continuation._STAGE08_SHA256_PATTERN),
            continuation._request_ack_read_predicate_binding(), _history_phase_predicate_binding())

    def _check(self):
        require(type(self) is _HistoricalHeadMaterial and not self.closed and self.origin == (os.getpid(), threading.get_ident(), str(self.project))
            and self.project.resolve(strict=True) == self.project, 'normal_history_scope_origin')
        require(self.predicates == self._predicate_binding(), 'normal_history_scope_predicate_changed')
        require(self.inputs == (canonical(self.ledger), canonical(self.task_state)),
            'normal_history_scope_material_changed')
        guard = self._prepared_guard
        require(self.minimum is None or guard is not None, 'normal_history_scope_material_changed')
        if guard is not None:
            factory_code = _HistoricalHeadMaterial._prepare.__code__
            expected_code = next(value for value in factory_code.co_consts
                if type(value) is type(factory_code) and value.co_name == 'guard')
            require(type(guard) is type(_HistoricalHeadMaterial._prepare)
                and guard.__code__ is expected_code and guard.__globals__ is globals()
                and guard.__defaults__ is None and guard.__kwdefaults__ is None
                and guard.__code__.co_freevars == ('material', 'owner', 'pending')
                and type(guard.__closure__) is tuple and len(guard.__closure__) == 3
                and guard.__closure__[1].cell_contents is self,
                'normal_history_scope_material_changed')
            guard('CHECK')

    def _rejoin_prepared(self):
        from . import console_continuation as continuation
        from .console_continuation import _stage08_read, _request_ack_uncached, _checked_history_deferred
        if (self.capturing or _NORMAL_HISTORY_READ_OBSERVER.get() is not None
                or continuation._NORMAL_HISTORY_READ_OBSERVER.get() is not None):
            return False
        # Standalone callers retain the original full preparation path. Reuse
        # relies on the established enclosing physical closure before return.
        if not _checked_history_deferred(self.project):
            return False
        phase = _active_history_phase(self.project)
        if phase is not None:
            phase[10](full=True)
            self._check()
            return True
        changed = False
        try:
            for (reader, args), raw in self.records.items():
                if reader is _stage08_read:
                    observed = reader(*args)
                else:
                    with _request_ack_uncached():
                        observed = reader(*args)
                if observed != raw:
                    changed = True
                    break
        except (OSError, ValueError):
            # A lost raw proof is not a new semantic refusal. The caller runs
            # the original validator at the same historical-head position.
            changed = True
        self._check()
        return not changed

    def _observe_read(self, reader, args, raw):
        require(self.capturing and not self.closed
            and self.origin == (os.getpid(), threading.get_ident(), str(self.project)) and type(raw) is bytes,
            'normal_history_scope_observation')
        from .console_continuation import _stage08_read
        require(reader in (_read, _stage08_read) and Path(args[0]) == self.project,
            'normal_history_scope_reader')
        key = (reader, tuple(str(value) if isinstance(value, Path) else value for value in args))
        prior = self.records.get(key)
        require(prior is None or prior == raw, 'normal_history_scope_dependency_changed')
        self.records[key] = raw

    def _prepare(self):
        self._check()
        from . import console_continuation as continuation
        require(not self.capturing and not self.records
            and _NORMAL_HISTORY_READ_OBSERVER.get() is None
            and continuation._NORMAL_HISTORY_READ_OBSERVER.get() is None,
            'normal_history_scope_nested')
        observers = (_NORMAL_HISTORY_READ_OBSERVER, continuation._NORMAL_HISTORY_READ_OBSERVER)
        tokens = [[observer, None, observer.get()] for observer in observers]
        primary = None
        cleanup_errors = []
        try:
            self.capturing = True
            for record in tokens:
                record[1] = record[0].set(self)
            historical_ledger(self.project, self.ledger)
            references = self.ledger['console_continuation_chain']
            reused, material = _phase_result(self.project, 'receipt_chain', (references,))
            self.minimum, self.receipt_counts = (material if reused
                else _historical_receipt_chain_full(self.project, references))
            # The seal is issued here only after genuine full preparation.
            # A callback has no standalone factory that can bless altered fields.
            owner = self
            material = (self.minimum, self.receipt_counts, tuple(self.records.items()))
            pending = False
            def guard(action):
                nonlocal pending
                require(type(owner.minimum) is int and type(owner.receipt_counts) is tuple
                    and all(type(value) is int for value in owner.receipt_counts)
                    and type(owner.records) is dict and type(pending) is bool
                    and material == (owner.minimum, owner.receipt_counts, tuple(owner.records.items())),
                    'normal_history_scope_material_changed')
                require(action in ('CHECK', 'BARRIER', 'REJOINED'), 'normal_history_scope_material_changed')
                if action == 'BARRIER':pending = True
                elif action == 'REJOINED':pending = False
                return pending
            self._prepared_guard = guard
        except BaseException as error:
            primary = error
            raise
        finally:
            self.capturing = False
            for observer, token, previous in reversed(tokens):
                try:
                    if token is not None:
                        observer.reset(token)
                    elif observer.get() is self:
                        observer.set(previous)
                except BaseException as secondary:
                    cleanup_errors.append(secondary)
                    try:
                        if observer.get() is self:
                            observer.set(previous)
                    except BaseException as fallback:
                        cleanup_errors.append(fallback)
            if cleanup_errors:
                if primary is None:
                    raise cleanup_errors[0]
                try:
                    primary.normal_history_secondary_cleanup = tuple(
                        type(error).__name__ for error in cleanup_errors)
                except BaseException:
                    pass
        self._check()

    def require_head(self, counted, recorded_head):
        try:
            self._check()
            if self.minimum is None:
                self._prepare()
            elif self._prepared_guard('CHECK'):
                if not self._rejoin_prepared():
                    self._discard()
                    self._prepare()
                else:
                    self._prepared_guard('REJOINED')
            require(type(counted) is int and 0 <= counted <= len(self.ledger['attempts'])
                and _hash(recorded_head), 'normal_historical_head_shape')
            if counted not in self.heads:
                header = {key:value for key,value in self.ledger.items()
                    if key not in ('ledger_sha256', 'attempts', 'active_attempt_id', 'console_continuation_chain')}
                args = (header, self.ledger['attempts'][:counted], self.ledger['console_continuation_chain'],
                    self.minimum, self.receipt_counts, counted)
                reused, material = _phase_result(self.project, 'prefix_heads', args)
                self.heads[counted] = material if reused else _historical_prefix_heads_full(self.project, *args)
            require(self.heads[counted].count(recorded_head) == 1, 'normal_historical_head_changed')
            return True
        except BaseException:
            self._discard(close=True)
            raise

    def barrier(self):
        """Fresh bytes before any callback or returning a historical conclusion."""
        completed = False
        try:
            self._check()
            require(not self.capturing, 'normal_history_scope_nested')
            from .console_continuation import _request_ack_uncached
            from .console_continuation import _stage08_read, _checked_history_deferred
            deferred = _checked_history_deferred(self.project)
            phase = _active_history_phase(self.project)
            if phase is not None: phase[10](full=True)
            for (reader, args), raw in (() if phase is not None else self.records.items()):
                if reader is _stage08_read and deferred:
                    # This is captured immutable history, not current authority.
                    # The enclosing read-only call rechecks the entire exact
                    # closure physically before any conclusion can escape.
                    require(reader(*args) == raw, 'normal_history_scope_dependency_changed')
                else:
                    with _request_ack_uncached():
                        require(reader(*args) == raw, 'normal_history_scope_dependency_changed')
            self._check()
            completed = True
        except BaseException:
            self._discard(close=True)
            raise
        finally:
            if completed and deferred and self.minimum is not None:
                # The next head must rejoin the unchanged captured closure after
                # the intervening validator. Mutable head results never cross it.
                self.heads.clear()
                self._prepared_guard('BARRIER')
            else:
                self._discard()

    def _discard(self, *, close=False):
        self.records.clear()
        self.heads.clear()
        self.minimum = None
        self.receipt_counts = ()
        self._prepared_guard = None
        if close:
            self.capturing = False
            self.closed = True
            self.ledger = self.task_state = None
            self.inputs = self.predicates = None

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, error_type, error, traceback):
        try:
            if error is None:
                self.barrier()
        finally:
            self._discard(close=True)
        return False


def apply_transition(project, *, owner_lock_fd, source_identity_sha256, auth_source_identity_sha256):
    """Future source/result-admitted owner entry only; no ledger reset or ACK."""
    _owner_lock(project, owner_lock_fd)
    raw, ledger = _json(project, LEDGER)
    if ledger.get('version') == VERSION:
        historical_ledger(project, ledger)
        return ledger['normal_policy_transition_ref']
    proposal_raw, proposal, review_raw, before, tasks = approval(project)
    require(proposal['source_identity_sha256'] == source_identity_sha256
        and proposal['auth_source_identity_sha256'] == auth_source_identity_sha256
        and raw == canonical(before) and _read(project, TASKS) == canonical(tasks),
        'normal_transition_current_predecessor')
    require(not _path(project, COMMITTED).exists() and not _path(project, TRANSITION).exists(),
        'normal_transition_incomplete_or_repeated')
    transition = dict(schema='radik.normal_session_transition.v01',
        proposal_ref={'path': PROPOSAL, 'sha256': digest(proposal_raw)},
        review_ref={'path': REVIEW, 'sha256': digest(review_raw)})
    reference = _exclusive(project, TRANSITION, transition)
    initial = dict(before, version=VERSION, normal_policy_transition_ref=reference)
    initial['ledger_sha256'] = digest({k: v for k, v in initial.items() if k != 'ledger_sha256'})
    _replace(project, LEDGER, initial)
    _exclusive(project, COMMITTED, dict(schema='radik.normal_session_commit.v01', transition_ref=reference,
        before_ledger_sha256=digest(raw), before_head=before['ledger_sha256'],
        initial_ledger_sha256=digest(canonical(initial)), initial_head=initial['ledger_sha256']))
    historical_ledger(project, initial)
    return reference


def _operation_path(operation):
    return 'state/normal_operations/' + operation.replace('-', '') + '.json'


def _round_path(round_id):
    return 'state/normal_rounds/' + round_id.split(':')[-1] + '.json'


def _closed(reference):
    return reference['path'] + '.closed'


def validate_operation(project, reference):
    from config.pilot_layout import current as pilot_layout
    if pilot_layout(project) is not None:
        from . import pilot_state
        selected, ledger, _tasks = pilot_state.snapshot(project)
        return pilot_state.operation_material(project, reference, ledger, selected)
    reused, result = _phase_result(project, 'operation', (reference,))
    return result if reused else _validate_operation_full(project, reference)


def _validate_operation_full(project, reference):
    value = _reference(project, reference)
    if type(value) is dict and value.get('schema') == 'radik.normal_operation.v02':
        from .normal_profile import validate_operation as validate_profile_operation
        return validate_profile_operation(project, reference, value)
    require(type(value) is dict and set(value) == {'schema', 'owner_operation_id', 'run_id',
        'transition_ref', 'source_review_ref', 'source_admission_ref', 'source_identity_sha256',
        'auth_source_identity_sha256', 'settings_sha256', 'ledger_head', 'counted', 'task_state_sha256',
        'opened_at'} and value['schema'] == 'radik.normal_operation.v01', 'normal_operation_shape')
    _identity(value['owner_operation_id'], value['run_id'])
    require(reference['path'] == _operation_path(value['owner_operation_id'])
        and all(_hash(value[key]) for key in ('source_identity_sha256', 'auth_source_identity_sha256',
            'settings_sha256', 'ledger_head', 'task_state_sha256'))
        and type(value['counted']) is int and value['counted'] >= 3
        and type(value['opened_at']) is int and value['opened_at'] >= 0, 'normal_operation_shape')
    _ref(value['transition_ref'])
    transition_ref, _initial_ledger, _before, _proposal = _initial(project)
    source = _reference(project, value['source_review_ref'])
    _reference(project, value['source_admission_ref'])
    require(value['transition_ref']==transition_ref
        and value['source_review_ref']['path'].startswith('review/')
        and value['source_review_ref']['path'].endswith('/runtime_source_review.json')
        and value['source_admission_ref']['path'].startswith('review/')
        and value['source_admission_ref']['path'].endswith('/current_source_admission.json')
        and source.get('reviewer') == '/root/semantic_continuation_reviewer'
        and source.get('status')=='SOURCE_ACCEPTED_FOR_BOUNDED_LIVE_TRANSITION'
        and digest(source['pins']) == value['source_identity_sha256']
        and source.get('auth_source_identity_sha256') == value['auth_source_identity_sha256'],
        'normal_operation_source_basis')
    return value


def _close_operation(project, reference, ledger, disposition):
    value = validate_operation(project, reference)
    require(disposition in ('EXITED', 'FAILED_OR_UNKNOWN', 'RESTART_ABANDONED'), 'normal_operation_close')
    return _exclusive(project, _closed(reference), dict(schema='radik.normal_operation_close.v01',
        operation_ref=reference, owner_operation_id=value['owner_operation_id'], run_id=value['run_id'],
        disposition=disposition, final_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        active_attempt_id=ledger['active_attempt_id']))


def open_operation(project, *, owner_lock_fd, owner_operation_id, run_id, source_review_ref,
                   source_admission_ref, source_identity_sha256, auth_source_identity_sha256, profile_ref=None, opened_at=None):
    _owner_lock(project, owner_lock_fd)
    _identity(owner_operation_id, run_id)
    _raw, ledger = _json(project, LEDGER)
    historical_ledger(project, ledger)
    require(ledger['active_attempt_id'] is None, 'normal_active_or_unknown')
    from .stage05_disposition import require_operation
    require_operation(project, ledger, owner_operation_id=owner_operation_id, run_id=run_id,
        source_identity_sha256=source_identity_sha256, auth_source_identity_sha256=auth_source_identity_sha256,
        profile_ref=profile_ref)
    from .stage05_disposition_successor import require_operation as require_successor_operation
    require_successor_operation(project, ledger, owner_operation_id=owner_operation_id, run_id=run_id,
        source_identity_sha256=source_identity_sha256, auth_source_identity_sha256=auth_source_identity_sha256,
        profile_ref=profile_ref)
    require(all(row.get('owner_operation_id') != owner_operation_id and row.get('run_id') != run_id
        for row in ledger['attempts']), 'normal_operation_replay')
    if _path(project, ACTIVE).exists():
        require(profile_ref is None, 'normal_profile_unrelated_active_operation')
        _raw, active = _json(project, ACTIVE)
        old = validate_operation(project, active['operation_ref'])
        require(old['owner_operation_id'] != owner_operation_id and old['run_id'] != run_id,
            'normal_operation_replay')
        require(not _path(project, _closed(active['operation_ref'])).exists(), 'normal_operation_incomplete')
        _close_operation(project, active['operation_ref'], ledger, 'RESTART_ABANDONED')
        _path(project, ACTIVE).unlink()
        _sync(_path(project, ACTIVE).parent)
    _raw, settings = _json(project, SETTINGS)
    tasks_raw, tasks = _json(project, TASKS)
    require(tasks['active_task_id'] is None or tasks['tasks'][tasks['active_task_id']]['status'] == 'RUNNING',
        'normal_task_state')
    value = dict(schema='radik.normal_operation.v01', owner_operation_id=owner_operation_id, run_id=run_id,
        transition_ref=ledger['normal_policy_transition_ref'], source_review_ref=_ref(source_review_ref),
        source_admission_ref=_ref(source_admission_ref), source_identity_sha256=source_identity_sha256,
        auth_source_identity_sha256=auth_source_identity_sha256, settings_sha256=settings['current_sha256'],
        ledger_head=ledger['ledger_sha256'], counted=len(ledger['attempts']), task_state_sha256=digest(tasks_raw),
        opened_at=int(time.time()) if opened_at is None else opened_at)
    require(type(value['opened_at'])is int and 0<=int(time.time())-value['opened_at']<7800,
        'normal_operation_original_clock')
    if profile_ref is not None:
        from .normal_profile import current
        selected = current(project)
        require(selected is not None and selected[0] == profile_ref, 'normal_profile_not_active')
        value.update(schema='radik.normal_operation.v02', profile_ref=profile_ref)
    reference = _exclusive(project, _operation_path(owner_operation_id), value)
    validate_operation(project, reference)
    _exclusive(project, ACTIVE, dict(schema='radik.normal_active_operation.v01', operation_ref=reference))
    return reference


def close_operation(project, *, owner_lock_fd, operation_ref, failed=False):
    from config.pilot_layout import current as pilot_layout
    if pilot_layout(project) is not None:
        from . import pilot_sessions
        live, admitted_ref, _active, _ledger = pilot_sessions._closing_owner(project)
        require(admitted_ref == operation_ref and live.descriptor == owner_lock_fd,
            'pilot_normal_close_origin')
        return pilot_sessions.close_operation(project, failed=failed)
    _owner_lock(project, owner_lock_fd)
    _raw, active = _json(project, ACTIVE)
    require(type(active) is dict and active.get('operation_ref') == operation_ref
        and active.get('schema') == 'radik.normal_active_operation.v01'
        and set(active) in ({'schema','operation_ref'},{'schema','operation_ref','round_ref'}),
        'normal_operation_not_current')
    _raw, ledger = _json(project, LEDGER)
    historical_ledger(project, ledger)
    reference = _close_operation(project, operation_ref, ledger,
        'FAILED_OR_UNKNOWN' if failed or ledger['active_attempt_id'] is not None else 'EXITED')
    _path(project, ACTIVE).unlink()
    _sync(_path(project, ACTIVE).parent)
    return reference


def _active_operation(project, reference):
    from config.pilot_layout import current as pilot_layout
    if pilot_layout(project) is not None:
        from . import pilot_sessions
        live = pilot_sessions.current(project)
        require(live is not None and json.loads(live[0].operation_ref_bytes) == reference,
            'pilot_normal_operation_not_live')
        return live[1]
    value = validate_operation(project, reference)
    _raw, active = _json(project, ACTIVE)
    require(type(active) is dict and active.get('schema') == 'radik.normal_active_operation.v01'
        and active.get('operation_ref') == reference
        and set(active) in ({'schema', 'operation_ref'}, {'schema', 'operation_ref', 'round_ref'})
        and not _path(project, _closed(reference)).exists(), 'normal_operation_not_current')
    return value


def validate_round_shape(binding):
    if type(binding.get('normal_round_scope')) is dict and binding['normal_round_scope'].get('schema') == 'radik.normal_round_binding.v03':
        from .pilot_state import round_shape
        return round_shape(binding)
    proof = binding.get('normal_round_scope')
    if type(proof) is dict and proof.get('schema') == 'radik.normal_round_binding.v02':
        from .normal_profile import validate_round_shape as validate_profile_round
        return validate_profile_round(binding)
    require(type(proof) is dict and set(proof) == {'schema', 'grant_ref', 'operation_ref', 'mode',
        'owner_operation_id', 'run_id', 'history_ordinal'} and proof['schema'] == ROUND_VERSION
        and proof['mode'] in MODES and binding['max_attempts'] == MODES[proof['mode']]
        and type(proof['history_ordinal']) is int and proof['history_ordinal'] >= 1,
        'normal_round_shape')
    _identity(proof['owner_operation_id'], proof['run_id'])
    _ref(proof['grant_ref'])
    _ref(proof['operation_ref'])
    require(proof['grant_ref']['path'] == _round_path(binding['round_id']), 'normal_round_shape')
    return proof


def prepare_round(project, ledger, binding, *, operation_ref, mode, source_successor_ref=None):
    """Persist a new command grant; never reuse or repair an old round ID."""
    from config.pilot_layout import current as pilot_layout
    if pilot_layout(project) is not None:
        from .pilot_sessions import prepare_round as pilot_prepare
        return pilot_prepare(project, ledger, binding, operation_ref=operation_ref,
            mode=mode, source_successor_ref=source_successor_ref)
    historical_ledger(project, ledger)
    operation = _active_operation(project, operation_ref)
    from . import normal_profile
    profile = operation.get('profile_ref')
    modes = normal_profile.MODES if profile is not None else MODES
    require(mode in modes and type(binding['max_attempts']) is int
        and binding['max_attempts'] == modes[mode] and ledger['active_attempt_id'] is None,
        'normal_round_mode')
    _raw, tasks = _json(project, TASKS)
    require(tasks['active_task_id'] is None and binding['task_id'] in tasks['tasks'], 'normal_round_task')
    row = tasks['tasks'][binding['task_id']]
    ordinal = sum(event['kind'] == 'ROUND_STARTED' for event in row['history']) + 1
    require(binding['task_spec_sha256'] == digest(row['spec']), 'normal_round_task')
    from .stage05_disposition import prepare_round as prepare_stage05_round
    prepare_stage05_round(project, ledger, binding, operation=operation, mode=mode)
    from .stage05_disposition_successor import prepare_round as prepare_successor_round
    prepare_successor_round(project, ledger, binding, operation=operation, mode=mode)
    # The active journal contains one grant at a time, including a zero-call grant.
    active_raw, active = _json(project, ACTIVE)
    require(set(active) == {'schema', 'operation_ref'}, 'normal_round_already_active')
    _raw, settings = _json(project, SETTINGS)
    value = dict(schema='radik.normal_round_grant.v01', operation_ref=operation_ref,
        owner_operation_id=operation['owner_operation_id'], run_id=operation['run_id'], mode=mode,
        round_binding=dict(binding), history_ordinal=ordinal, before_history_sha256=digest(row['history']),
        before_task_sequence=tasks['sequence'], ledger_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        settings_sha256=settings['current_sha256'], issued_at=int(time.time()))
    if profile is not None:
        require(normal_profile.current(project)[0] == profile, 'normal_profile_not_active')
        value.update(schema='radik.normal_round_grant.v02', profile_ref=profile,
            source_successor_ref=source_successor_ref)
        require((source_successor_ref is not None) == (mode == 'INFORMATIONAL_DELTA'),
            'normal_profile_delta_successor_required')
    else:
        require(source_successor_ref is None, 'normal_legacy_successor_forbidden')
    grant_ref = (normal_profile.register_grant(project, _round_path(binding['round_id']), value)
        if profile is not None else _exclusive(project, _round_path(binding['round_id']), value))
    proof = dict(schema=ROUND_VERSION, grant_ref=grant_ref, operation_ref=operation_ref, mode=mode,
        owner_operation_id=operation['owner_operation_id'], run_id=operation['run_id'], history_ordinal=ordinal)
    if profile is not None:
        proof.update(schema=normal_profile.ROUND_VERSION, profile_ref=profile,
            source_successor_ref=source_successor_ref)
    result = dict(binding, normal_round_scope=proof)
    validate_round_shape(result)
    _replace(project, ACTIVE, dict(active, round_ref=grant_ref))
    return result


def _historical_round_basis_full(project, binding):
    proof = validate_round_shape(binding)
    grant = _reference(project, proof['grant_ref'])
    operation = validate_operation(project, proof['operation_ref'])
    typed = proof['schema'] == 'radik.normal_round_binding.v02'
    extra = {'profile_ref', 'source_successor_ref'} if typed else set()
    require(type(grant) is dict and set(grant) == extra | {'schema', 'operation_ref', 'owner_operation_id', 'run_id',
        'mode', 'round_binding', 'history_ordinal', 'before_history_sha256', 'before_task_sequence',
        'ledger_head', 'counted', 'settings_sha256', 'issued_at'}
        and grant['schema'] == ('radik.normal_round_grant.v02' if typed else 'radik.normal_round_grant.v01')
        and grant['round_binding'] == {k: v for k, v in binding.items() if k != 'normal_round_scope'}
        and all(grant[key] == proof[key] for key in
            ('operation_ref', 'owner_operation_id', 'run_id', 'mode', 'history_ordinal'))
        and all(operation[key] == proof[key] for key in ('owner_operation_id', 'run_id'))
        and all(_hash(grant[key]) for key in ('before_history_sha256', 'ledger_head', 'settings_sha256'))
        and type(grant['before_task_sequence']) is int and grant['before_task_sequence'] >= 0
        and type(grant['counted']) is int and grant['counted'] >= operation['counted']
        and type(grant['issued_at']) is int and grant['issued_at'] >= operation['opened_at'],
        'normal_round_grant_binding')
    if typed:
        require(operation.get('profile_ref') == proof['profile_ref'] == grant['profile_ref']
            and proof['source_successor_ref'] == grant['source_successor_ref'], 'normal_profile_round_basis')
    return proof, grant, operation, typed


def validate_round(project, binding, *, task_state=None, before_begin=False, current=False,
                   for_dispatch=False):
    if type(binding.get('normal_round_scope')) is dict and binding['normal_round_scope'].get('schema') == 'radik.normal_round_binding.v03':
        from . import pilot_state, pilot_sessions
        require(not for_dispatch or current, 'pilot_dispatch_requires_current_round')
        if current:
            return pilot_sessions.validate_current_round(project, binding, task_state=task_state,
                before_begin=before_begin, for_dispatch=for_dispatch)
        selected, ledger, actual_tasks = pilot_state.snapshot(project)
        return pilot_state.round_material(project, binding, ledger,
            actual_tasks if task_state is None else task_state, selected, before_begin=before_begin)
    reused, basis = _phase_result(project, 'round_basis', (binding,))
    proof, grant, operation, typed = basis if reused else _historical_round_basis_full(project, binding)
    if typed:
        from .normal_profile import index
        require(proof['grant_ref'] in index(project), 'normal_profile_unindexed_grant')
        if proof['source_successor_ref'] is not None:
            successor = _reference(project, proof['source_successor_ref'])
            require(successor['status'] == 'STAGED' and successor['task_id'] == binding['task_id']
                and successor['task_spec_sha256'] == binding['task_spec_sha256']
                and digest(successor['base']['new_dependencies']) == binding['dependencies_sha256'],
                'normal_profile_source_successor_binding')
    if task_state is None:
        _raw, task_state = _json(project, TASKS)
    row = task_state['tasks'][binding['task_id']]
    starts = [e for e in row['history'] if e['kind'] == 'ROUND_STARTED']
    if before_begin:
        require(len(starts) + 1 == proof['history_ordinal']
            and digest(row['history']) == grant['before_history_sha256']
            and task_state['sequence'] == grant['before_task_sequence'], 'normal_round_history_binding')
    else:
        matches = [e for e in starts if e.get('operation_round') == binding]
        require(len(matches) == 1 and starts.index(matches[0]) + 1 == proof['history_ordinal']
            and matches[0]['sequence'] == grant['before_task_sequence'] + 1
            and digest([e for e in row['history'] if e['sequence'] < matches[0]['sequence']])
                == grant['before_history_sha256'], 'normal_round_history_binding')
    require(digest(row['spec']) == binding['task_spec_sha256'], 'normal_round_task')
    if current:
        if typed:
            from .normal_profile import current as selected_profile
            require(selected_profile(project)[0] == proof['profile_ref'], 'normal_profile_not_active')
        active = _active_operation(project, proof['operation_ref'])
        _raw, pointer = _json(project, ACTIVE)
        require(pointer == dict(schema='radik.normal_active_operation.v01', operation_ref=proof['operation_ref'],
            round_ref=proof['grant_ref']) and not _path(project, _closed(proof['grant_ref'])).exists(),
            'normal_round_not_current')
        _raw, settings = _json(project, SETTINGS)
        require(settings['current_sha256'] == grant['settings_sha256'], 'normal_round_settings_changed')
    if for_dispatch:
        require(current and not before_begin and task_state['active_task_id']==binding['task_id']
            and row['status']=='RUNNING'
            and not any(e['kind'] in ('ROUND_ACCEPTED','ROUND_STOPPED_WITHOUT_RETRY',
                'PROCESS_RESTART_INTERRUPTED','ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE','CANCELLED')
                for e in row['history'] if e['sequence']>matches[0]['sequence']),
            'normal_round_dispatch_closed')
    from .stage05_disposition import validate_round as validate_stage05_round
    validate_stage05_round(project, binding, operation=operation, task_state=task_state,
        before_begin=before_begin, current=current)
    from .stage05_disposition_successor import validate_round as validate_successor_round
    validate_successor_round(project, binding, operation=operation, task_state=task_state,
        before_begin=before_begin, current=current)
    return grant


def validate_history(project, ledger, task_state):
    if ledger.get('version') == 'radik.console_turn_ledger.v06':
        from . import pilot_state, pilot_ledger, station_unknown
        from config.pilot_genesis import exhibition_policy, personal_policy
        selected = pilot_state.basis(project)
        chosen = pilot_state.settings()
        from . import route_pair_account
        paired=route_pair_account.enabled(selected['layout'].build)
        pilot_ledger.validate_rows(ledger, comparison=paired, genesis_ref=selected['genesis_ref'],
            installation_id=selected['layout'].installation_id,
            personal=personal_policy(selected['policy']), exhibition=exhibition_policy(selected['policy']), maximum=selected['policy']['max_cumulative_attempts'],
            settings={chosen['settings_sha256']: chosen},acknowledged=station_unknown.acknowledged(project,ledger))
        from .station_history_dispatch import validated
        if paired:
            route_pair_account.history(project,ledger)
        return validated(project, ledger, task_state, selected)
    with _checked_history_phase(project):
        reused, result = _phase_result(project, 'structural_history_snapshot', (ledger, task_state))
        if reused: return result
        return _validate_history_full(project, ledger, task_state)


def _structural_history_snapshot_full(project, ledger, task_state):
    # Genuine issuance for the exact supplied ledger/task snapshot only. The
    # member key includes every field; its own raw/presence closure is freshly
    # rejoined in each phase and physically closed before escape. This result
    # does not establish that the inputs are current disk state or permission.
    # Changed inputs/dependencies run the original validator from its entry.
    return _validate_history_full(project, ledger, task_state)


def _validate_history_full(project, ledger, task_state):
    """Reconcile every normal durable slot with counted requests, including zero-call slots."""
    if ledger.get('version') != VERSION:
        require(not any('normal_round_scope' in e.get('operation_round', {})
            for row in task_state['tasks'].values() for e in row['history']), 'normal_round_requires_transition')
        return {}
    historical_ledger(project, ledger)
    _transition_ref,_initial_ledger,before,_proposal=_initial(project)
    with _HistoricalHeadMaterial(project, ledger, task_state) as heads:
        rounds = {}
        for task_id, row in task_state['tasks'].items():
            for event in row['history']:
                binding = event.get('operation_round', {})
                if 'normal_round_scope' not in binding:
                    continue
                require(event['kind'] == 'ROUND_STARTED' and binding['task_id'] == task_id
                    and binding['round_id'] not in rounds, 'normal_round_history_binding')
                heads.barrier()
                grant = validate_round(project, binding, task_state=task_state)
                require(grant['operation_ref'] == binding['normal_round_scope']['operation_ref'], 'normal_round_history_binding')
                rounds[binding['round_id']] = binding
                operation=validate_operation(project,grant['operation_ref'])
                heads.require_head(operation['counted'],operation['ledger_head'])
        for index,row in enumerate(ledger['attempts'][3:],3):
            binding = row['round_binding']
            require(index<len(before['attempts']) or 'normal_round_scope' in binding,
                'normal_request_scope_required')
            if 'normal_round_scope' in binding:
                proof = binding['normal_round_scope']
                require(rounds.get(binding['round_id']) == binding
                    and row['owner_operation_id'] == proof['owner_operation_id'] and row['run_id'] == proof['run_id']
                    and binding['max_attempts'] == 3, 'normal_request_history_binding')
                grant=_reference(project,proof['grant_ref'])
                first=next(i for i,item in enumerate(ledger['attempts'])
                    if item.get('round_binding',{}).get('round_id')==binding['round_id'])
                require(first==grant['counted'] and grant['settings_sha256']==row['settings_sha256'],
                    'normal_request_start_binding')
                heads.require_head(first,grant['ledger_head'])
        from .normal_profile import reconcile_index
        indexed = reconcile_index(project, ledger, task_state, rounds, _historical_heads=heads)
        # Return all durable slots; nonstarted slots have no synthetic TaskStore start.
        for round_id, item in indexed.items():
            rounds.setdefault(round_id, item['binding'])
        return rounds


def finish_round(project, ledger, binding):
    if type(binding.get('normal_round_scope')) is dict and binding['normal_round_scope'].get('schema') == 'radik.normal_round_binding.v03':
        from .pilot_sessions import finish_round as pilot_finish
        return pilot_finish(project, binding)
    grant = validate_round(project, binding, current=True)
    proof = binding['normal_round_scope']
    reference = _exclusive(project, _closed(proof['grant_ref']), dict(schema='radik.normal_round_close.v01',
        grant_ref=proof['grant_ref'], final_head=ledger['ledger_sha256'], counted=len(ledger['attempts']),
        active_attempt_id=ledger['active_attempt_id'], automatic_retry=False))
    _replace(project, ACTIVE, dict(schema='radik.normal_active_operation.v01', operation_ref=grant['operation_ref']))
    return reference


def status(project, ledger):
    if ledger.get('version') != VERSION:
        require(not _path(project,TRANSITION).exists() and not _path(project,COMMITTED).exists()
            and not _path(project,ACTIVE).exists(),'normal_transition_incomplete_or_repeated')
        return dict(normal_session_state='NOT_ACTIVATED')
    historical_ledger(project, ledger)
    if not _path(project, ACTIVE).exists():
        return dict(normal_session_state='IDLE', normal_policy_path=POLICY,
            normal_policy_transition_ref=ledger['normal_policy_transition_ref'])
    _raw, active = _json(project, ACTIVE)
    operation = validate_operation(project, active['operation_ref'])
    require(active.get('schema') == 'radik.normal_active_operation.v01'
        and set(active) in ({'schema', 'operation_ref'}, {'schema', 'operation_ref', 'round_ref'}),
        'normal_operation_not_current')
    require(not _path(project,_closed(active['operation_ref'])).exists(),'normal_operation_incomplete')
    return dict(normal_session_state='ROUND_ACTIVE' if 'round_ref' in active else 'OPERATION_ACTIVE',
        normal_policy_path=POLICY, normal_policy_transition_ref=ledger['normal_policy_transition_ref'],
        normal_operation_ref=active['operation_ref'], normal_owner_operation_id=operation['owner_operation_id'],
        normal_run_id=operation['run_id'], normal_round_ref=active.get('round_ref'))


def public_evidence_paths(project, ledger, owner_operation_id, run_id):
    """Select only the requested operation's finite journal and historical anchors."""
    _identity(owner_operation_id,run_id)
    if ledger.get('version')!=VERSION:return []
    historical_ledger(project,ledger)
    _raw,tasks=_json(project,TASKS)
    validate_history(project,ledger,tasks)
    operation_path=_operation_path(owner_operation_id)
    raw=_read(project,operation_path)
    reference={'path':operation_path,'sha256':digest(raw)}
    value=validate_operation(project,reference)
    require(value['run_id']==run_id,'normal_operation_identity')
    paths={POLICY,PROPOSAL,REVIEW,TRANSITION,COMMITTED,LEDGER,TASKS,SETTINGS,operation_path}
    for field in ('before_ledger_ref','task_state_ref','source_review_ref','source_admission_ref'):
        paths.add(_initial(project)[3][field]['path'])
    paths.update((value['source_review_ref']['path'],value['source_admission_ref']['path']))
    if value.get('profile_ref') is not None:
        from .normal_profile import INDEX, index, profile
        paths.add(value['profile_ref']['path'])
        selected=profile(project,value['profile_ref'])
        paths.add(selected['historical_source_inventory_ref']['path'])
        paths.add(INDEX)
        successor_ids=set()
        for grant_ref in index(project):
            grant=_reference(project,grant_ref)
            if grant['operation_ref'].get('path')!=operation_path:continue
            paths.add(grant_ref['path'])
            if _path(project,_closed(grant_ref)).exists():paths.add(_closed(grant_ref))
            staged=grant.get('source_successor_ref')
            if staged is not None:
                successor_ids.add(_reference(project,staged)['successor_id'])
        if successor_ids:
            from types import SimpleNamespace
            from .source_successor import INDEX as successor_index,read as read_successors
            records,_latest=read_successors(SimpleNamespace(project=_path(project,TASKS).parent.parent,state=tasks))
            paths.add(successor_index)
            for successor_ref in records:
                if _reference(project,successor_ref)['successor_id'] in successor_ids:paths.add(successor_ref['path'])
    if _path(project,_closed(reference)).exists():paths.add(_closed(reference))
    if _path(project,ACTIVE).exists():paths.add(ACTIVE)
    for row in tasks['tasks'].values():
        for event in row['history']:
            proof=event.get('operation_round',{}).get('normal_round_scope')
            if proof is None or proof['owner_operation_id']!=owner_operation_id or proof['run_id']!=run_id:continue
            paths.add(proof['grant_ref']['path'])
            if _path(project,_closed(proof['grant_ref'])).exists():paths.add(_closed(proof['grant_ref']))
    return sorted(paths)
