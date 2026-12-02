"""Fresh-process native afterimage loader; reference bytes are never rewritten."""
import hashlib
import importlib.abc
import importlib.util
from importlib.machinery import ModuleSpec
import sys
import json
from pathlib import Path
import types
import os
import threading
from contextvars import ContextVar

from .application_profile_gate import select, _read, _path, require

_DATA_IMPORT_KEY = object()
_DATA_IMPORT_ORIGIN = ContextVar('radik_pilot_historical_native_import', default=None)


class _Loader(importlib.abc.Loader):
    def __init__(self, path, raw, finder=None):
        self.path,self.raw=path,raw
        self.finder = finder
        self.executed_module = None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        require(self.executed_module is None or self.executed_module is module,
            'native_profile_loader_module_replacement')
        if self.executed_module is None:
            self.executed_module = module
        module.__file__=str(self.path)
        exec(compile(self.raw,str(self.path),'exec',dont_inherit=True),module.__dict__)


class _NamespaceLoader(importlib.abc.Loader):
    """Origin enrollment for an admitted namespace, not executable authority."""
    def __init__(self,path,finder):
        self.path,self.finder,self.executed_module=path,finder,None

    def create_module(self,spec):return None

    def exec_module(self,module):
        require(self.executed_module is None or self.executed_module is module,
            'native_profile_loader_module_replacement')
        if self.executed_module is None:self.executed_module=module
        module.__file__=None


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, project, rows, namespace_root=None):
        self.project,self.rows=project,rows
        self.namespace_root = namespace_root or 'review/g2e_successor_passage/proposals/g2e_no_effects_v28_ordinary_entry_owner_scenario/native_runtime'
        self.executed_loaders = {}

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] not in ('hedgehog','demo'):
            return None
        logical=fullname.replace('.','/')
        candidates=(logical+'.py',logical+'/__init__.py')
        names=[name for name in candidates if name in self.rows]
        if not names and any(name.startswith(logical+'/')for name in self.rows):
            require(fullname not in self.executed_loaders, 'native_profile_module_reimport_requires_fresh_process')
            source=self.project/self.namespace_root/logical
            loader=_NamespaceLoader(source,self);self.executed_loaders[fullname]=loader
            spec=ModuleSpec(fullname,loader=loader,is_package=True)
            spec.submodule_search_locations=[str(source)]
            return spec
        require(len(names)==1,'native_profile_import_not_admitted')
        name=names[0]
        reference=self.rows[name]
        raw=_read(self.project,reference['path'])
        require(hashlib.sha256(raw).hexdigest()==reference['sha256'],'native_profile_source_changed')
        source=_path(self.project,reference['path'])
        require(fullname not in self.executed_loaders, 'native_profile_module_reimport_requires_fresh_process')
        loader = _Loader(source, raw, self)
        self.executed_loaders[fullname] = loader
        return importlib.util.spec_from_file_location(fullname,source,
            loader=loader,submodule_search_locations=[str(source.parent)] if name.endswith('/__init__.py') else None)


def ensure_pilot_data_native(project):
    """Admit exact native code for historical validation, never a live profile.

    STATUS and administrative history use the same persisted-result validator.
    Their MATERIAL_ADMIN layout still cannot enter a runtime Session or issue
    MODEL/HTTP/effect authority. No stored Root/Host is restored by this loader.
    """
    from . import pilot_layout, pilot_genesis as g
    value = pilot_layout.current(project)
    require(value is not None and value.mode in ('RUNTIME', 'MATERIAL_ADMIN'), 'pilot_data_native_layout')
    g.build_facts(value.build)
    pins = json.loads(value.build.manifest_bytes)['pins']
    prefix = 'review/stage08_full_minimal_stand_passage/v01/native_runtime/'
    rows = {name[len(prefix):]:dict(path='runtime/'+name, sha256=pin)
        for name,pin in pins.items() if name.startswith(prefix)}
    modules = {name:ref for name,ref in rows.items()
        if name.startswith(('hedgehog/','demo/')) and name.endswith('.py')}
    from .pilot_profile import verify_native_inventory
    verify_native_inventory(json.loads(value.build.review_bytes), rows, modules)
    namespace = value.code_root / prefix.rstrip('/')
    loaded = False
    for name,module in tuple(sys.modules.items()):
        if name.split('.')[0] not in ('hedgehog','demo'):
            continue
        loaded = True
        require(type(module) is types.ModuleType, 'pilot_data_native_module_type')
        if '.' in name:
            parent,slot = name.rsplit('.',1)
            require(getattr(sys.modules.get(parent),slot,None) is module, 'pilot_data_native_parent_binding')
        logical = name.replace('.','/')
        candidates = [path for path in (logical+'.py',logical+'/__init__.py') if path in modules]
        if not candidates:
            require(getattr(module,'__file__',None) is None
                and list(module.__spec__.submodule_search_locations or [])==[str(namespace/logical)],
                'pilot_data_native_namespace_origin')
            loader=module.__loader__
            require(type(loader) is _NamespaceLoader and module.__spec__.loader is loader
                and loader.executed_module is module and loader.path==namespace/logical
                and type(loader.finder) is _Finder and loader.finder in sys.meta_path
                and loader.finder.executed_loaders.get(name) is loader
                and loader.finder.project==project and loader.finder.rows==modules
                and loader.finder.namespace_root==str(namespace), 'pilot_data_native_namespace_binding')
        else:
            require(len(candidates)==1 and getattr(module,'__file__',None)==str(namespace/candidates[0])
                and module.__spec__.origin==str(namespace/candidates[0]), 'pilot_data_native_module_origin')
            loader = module.__loader__
            require(type(loader) is _Loader and module.__spec__.loader is loader
                and loader.executed_module is module
                and type(loader.finder) is _Finder and loader.finder in sys.meta_path
                and loader.finder.executed_loaders.get(name) is loader
                and loader.finder.project == project and loader.finder.rows == modules
                and loader.finder.namespace_root == str(namespace)
                and loader.path==namespace/candidates[0]
                and hashlib.sha256(loader.raw).hexdigest()==modules[candidates[0]]['sha256'],
                'pilot_data_native_held_source_binding')
    if not loaded:
        # Admission before the first native import. Subsequent DATA validations
        # use exact already-loaded source bytes; they cache no current permission.
        g.recheck_build(value.build)
        for name,ref in rows.items():
            require(hashlib.sha256(pilot_layout.read(project,ref['path'])).hexdigest()==ref['sha256'],
                'pilot_data_native_source_changed')
        require(_DATA_IMPORT_ORIGIN.get() is None, 'pilot_data_native_import_reentry')
        finder = _Finder(project,modules,str(namespace))
        sys.meta_path.insert(0,finder)
        _DATA_IMPORT_ORIGIN.set((_DATA_IMPORT_KEY,value.build,Path(project),os.getpid(),
            threading.get_ident(),finder,False))
    return None


def install(project):
    selected=select(project)
    require(selected is not None,'native_profile_not_selected')
    preloaded = any(name.split('.')[0] in ('hedgehog','demo') for name in sys.modules)
    data_finder = None
    if preloaded:
        # Only a private same-process DATA import may precede live pilot entry.
        # This consumes an import-domain transition, never a Session/AUTH grant.
        require(selected.get('pilot') is True, 'native_profile_requires_fresh_process')
        from . import pilot_layout
        value = pilot_layout.current(project)
        origin = _DATA_IMPORT_ORIGIN.get()
        require(type(origin) is tuple and len(origin)==7 and origin[0] is _DATA_IMPORT_KEY
            and origin[1] is value.build and origin[2]==Path(project)
            and origin[3:5]==(os.getpid(),threading.get_ident()) and origin[6] is False,
            'native_profile_requires_fresh_process')
        # A failed adoption cannot be reset or retried after a binding mismatch.
        _DATA_IMPORT_ORIGIN.set(origin[:6]+(True,))
        require(type(origin[5]) is _Finder and origin[5] in sys.meta_path,
            'native_profile_requires_fresh_process')
        for name,module in tuple(sys.modules.items()):
            if name.split('.')[0] in ('hedgehog','demo'):
                require(getattr(getattr(module,'__loader__',None),'finder',None) is origin[5],
                    'pilot_runtime_data_import_origin')
        ensure_pilot_data_native(project)
        data_finder = origin[5]
    rows=selected['manifest']['native_files']
    stage08 = selected.get('stage08') is True
    require(type(rows) is dict and 77 <= len(rows) <= 128,'native_profile_finite_map')
    modules={logical:reference for logical,reference in rows.items()
        if logical.startswith(('hedgehog/','demo/')) and logical.endswith('.py')}
    require(43 <= len(modules) <= 96,'native_profile_module_map')
    pilot = selected.get('pilot') is True
    namespace_root = selected['manifest'].get('native_root') if stage08 or pilot else None
    if pilot:
        from .pilot_profile import verify_native_inventory
        expected = verify_native_inventory(selected['source_review'], rows, modules)
        require(namespace_root == 'runtime/review/stage08_full_minimal_stand_passage/v01/native_runtime'
            and (len(rows),len(modules)) == expected == (selected['manifest']['native_file_count'],
                selected['manifest']['native_module_count']),
            'pilot_native_exact_map')
    if stage08:
        require(type(namespace_root) is str and namespace_root.startswith(
            'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01/')
            and namespace_root.endswith('/native_runtime')
            and len(rows) == selected['manifest']['native_file_count'] == 96
            and len(modules) == selected['manifest']['native_module_count'] == 62, 'stage08_native_exact_map')
    for logical,reference in rows.items():
        require(type(logical) is str and not logical.startswith('/') and '..' not in logical.split('/')
            and selected['manifest']['pins'].get(reference['path'])==reference['sha256'],
            'native_profile_review_binding')
        if stage08 or pilot:
            require(reference['path'] == namespace_root + '/' + logical, 'stage08_native_materialized_origin')
        require(hashlib.sha256(_read(project,reference['path'])).hexdigest()==reference['sha256'],
            'native_profile_source_changed')
    if pilot:
        from config import pilot_layout
        namespace_root = str(pilot_layout.current(project).code_root /
            'review/stage08_full_minimal_stand_passage/v01/native_runtime')
    if data_finder is not None:
        require(data_finder.project==project and data_finder.rows==modules
            and data_finder.namespace_root==namespace_root, 'pilot_runtime_data_import_binding_changed')
        return data_finder
    finder=_Finder(project,modules,namespace_root)
    sys.meta_path.insert(0,finder)
    return finder
