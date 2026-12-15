"""Bind the published worker observer to this pilot's reviewed local installation."""
from pathlib import Path
import sys

from config import pilot_dependencies as deps, pilot_genesis as g, pilot_layout
from config import stage07_io as io
from review.transport.dependency_surface import site_directory, verify_wheel_surface
from .stage08_worker_route import WorkerRoute

NATIVE = 'review/stage08_full_minimal_stand_passage/v01/native_runtime'
OBSERVER = 'config/worker_bootstrap/sitecustomize.py'
IO = 'config/stage07_io.py'


def worker_route(project, folder, task_id, operation_id, emit, *, bank_workers=None):
    layout=pilot_layout.current(project)
    g.require(layout is not None and layout.mode=='RUNTIME','local_growth_worker_layout')
    return build_worker_route(layout.build,folder,task_id,operation_id,emit,bank_workers=bank_workers)


def build_worker_route(build,folder,task_id,operation_id,emit,*,bank_workers):
    manifest,_=g.build_facts(build)
    g.recheck_build(build)
    profile,runtime=deps.verify_base(build)
    environment=build.code_root/deps.ENVIRONMENT
    installed=verify_wheel_surface(environment,deps.wheel_rows(build,profile))
    site=site_directory(environment)
    base=Path(runtime['base_prefix'])
    rows={str(base/key):dict(value,path=str(base/key)) for key,value in profile['runtime_files'].items()}
    for name in (OBSERVER,IO,*(key for key in manifest['pins'] if key.startswith(NATIVE+'/'))):
        path=build.code_root/name
        record=io.reference(path)
        g.require(record['sha256']==manifest['pins'][name],'local_growth_worker_code_pin')
        rows[str(path)]=record
    for name,pin in installed.items():
        path=site/name
        record=io.reference(path)
        g.require(record['sha256']==pin,'local_growth_worker_dependency_pin')
        rows[str(path)]=record
    library=next(value for path,value in rows.items() if path.endswith('/wasmtime/darwin-aarch64/_libwasmtime.dylib'))
    metadata=next(value for path,value in rows.items() if path.endswith('/wasmtime-48.0.0.dist-info/METADATA'))
    native=build.code_root/NATIVE
    roots=(base,build.code_root,site)
    directories=sorted({str(parent) for name in rows for parent in Path(name).parents
        if any(parent.is_relative_to(root) for root in roots)})
    path=folder/('worker_manifest_'+task_id.split(':')[-1]+'.json')
    ref=io.save(path,dict(schema='radik.pilot.local_growth_worker_manifest.v01',
        files=list(rows.values()),reference_root=str(native),candidate_root=str(build.code_root),site_root=str(site),
        worker_import_paths=[str((build.code_root/OBSERVER).parent),str(native),str(site)],
        startup_absent_paths=[str(site/'sitecustomize.py'),str(site/'usercustomize.py'),
                              str(native/'sitecustomize.py'),str(native/'usercustomize.py')],
        peer_read_paths=sorted(rows),directory_paths=directories,wasmtime_library_ref=library,
        wasmtime_metadata_ref=metadata,interpreter=sys.executable))
    return WorkerRoute(bank_workers=bank_workers, folder=folder/('worker_'+task_id.split(':')[-1]),manifest_ref=ref,operation_id=operation_id,
        deadline_ns=None,evidence_sink=emit,span_id='local_growth_'+task_id.split(':')[-1])
