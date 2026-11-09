"""Exact source/resource/input preparation; no candidate imports or activation."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = ROOT/'review/stage08_full_minimal_stand_passage/candidate_checkout'
BASE = CANDIDATE/'review/stage08_full_minimal_stand_passage/v01'
SITE = ROOT/'.venv-plan/lib/python3.14/site-packages'
PLATFORM = Path('/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14')


def reference(path):
    raw = path.read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))


def main():
    started = time.monotonic_ns()
    assert len(sys.argv) == 2 and sys.argv[1].isdigit()
    ordinal = sys.argv[1]
    selected = {}
    def add(path, classification):
        path = Path(path)
        assert path.is_file() and not path.is_symlink()
        selected[str(path)] = dict(reference(path), classification=classification)
    old = json.loads((ROOT/'review/stage07_pure_capability_passage/v01/source_manifest_PROBE_05.json').read_bytes())
    for row in old['files']:
        if row['classification'] in ('platform', 'dependency', 'dependency_metadata', 'dependency_lock'):
            add(row['path'], row['classification'])
    for path in (SITE/'jwt').rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts:add(path, 'dependency')
    for folder in (CANDIDATE/'app', CANDIDATE/'config', CANDIDATE/'review/transport'):
        for path in folder.rglob('*.py'):
            if '__pycache__' not in path.parts:add(path, 'candidate')
    for path in BASE.glob('*.py'):add(path, 'engineering_source')
    for path in (BASE/'native_runtime').rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts:add(path, 'selected_native')
    active_path = ROOT/'review/stage05_qualified_experience_passage/v09/integration/ordinary_profile_manifest.json'
    active = json.loads(active_path.read_bytes())
    for path in active['pins']:add(ROOT/path, 'historical_or_public_dependency')
    historical = json.loads((ROOT/active['historical_source_inventory_ref']['path']).read_bytes())
    for ref in historical['files'].values():add(ROOT/ref['path'], 'historical_source_preimage')
    for name in ('app/native_report_observer.py', 'review/package_direct_plan_return.py',
            'review/transport/radik_local_operator.py',
            'review/stage05_qualified_experience_passage/v09/integration/supervisor_timing.py',
            'review/g2e_successor_passage/proposals/g2e_no_effects_v30_witness_repair/proof_reports.py',
            'review/g2e_successor_passage/proposals/g2e_no_effects_v18_report_availability_repair/proof_consumers.py',
            'review/g2e_successor_passage/proposals/g2e_no_effects_v23_observable_e_early_checkpoint/consumer_types.json'):
        add(ROOT/name, 'accepted_dependency')
    # Public state is read-only engineering input. Private AUTH/token and local
    # operator directories are excluded before descent.
    blocked = {'private', 'local_operator', 'local_operator_private', '__pycache__'}
    for path in (ROOT/'state').rglob('*'):
        if blocked.intersection(path.relative_to(ROOT/'state').parts):continue
        if path.is_file() and not path.is_symlink() and path.suffix in ('.json', '.jsonl', '.lock'):
            add(path, 'read_only_live_state')
    for name in ('config/console_model_policy.json', 'config/model_policy.json', 'config/task_model_policy.json',
            'config/normal_session_policy.json', 'review/direct_plan_passage/owner_start.lock',
            'workspace/owner_documents/state/dynamic_tasks.json'):
        add(ROOT/name, 'read_only_live_state')
    for path in (ROOT/'workspace/owner_documents/state').rglob('*'):
        if path.is_file() and not path.is_symlink() and path.suffix in ('.json', '.jsonl'):
            add(path, 'read_only_live_state')
    for path in (BASE/'preserved_state').glob('*'):add(path, 'preserved_public_state')
    for path in (ROOT/'review/stage08_full_minimal_stand_passage/v01').glob('*.json'):
        add(path, 'preparation_record')
    directories = set()
    for value in selected.values():
        path = Path(value['path'])
        if path.suffix == '.py':ast.parse(path.read_bytes(), filename=str(path))
        for parent in path.parents:
            directories.add(str(parent))
            if parent in (ROOT, PLATFORM):break
    for path in SITE.glob('*.pth'):raise ValueError('stage08_unreviewed_site_pth')
    native_root = BASE/'native_runtime'
    absent = [SITE/'sitecustomize.py', SITE/'usercustomize.py', native_root/'sitecustomize.py',
        native_root/'usercustomize.py', CANDIDATE/'sitecustomize.py', CANDIDATE/'usercustomize.py',
        CANDIDATE/'config/worker_bootstrap/usercustomize.py']
    assert all(not p.exists() and not p.is_symlink() for p in absent)
    input_rows = [selected[name] for name in sorted(selected)
        if selected[name]['classification'] in ('read_only_live_state', 'preparation_record')]
    rows = [selected[name] for name in sorted(selected)
        if selected[name]['classification'] not in ('read_only_live_state', 'preparation_record')]
    files = dict(schema='radik.stage08.source_inventory.v01', files=rows,
        directory_paths=sorted(directories), native_reference_commit='800f38c3407b3f4ec93dc943c977ffeecb614881',
        application_imports=0, measured_preparation_ns=time.monotonic_ns()-started)
    def write(name, value):
        path = BASE/name
        with path.open('x') as stream:json.dump(value, stream, sort_keys=True, indent=2);stream.write('\n')
        return reference(path)
    inventory_ref = write('source_inventory_' + ordinal + '.json', files)
    input_ref = write('preflight_inputs_' + ordinal + '.json', dict(schema='radik.stage08.one_time_preflight_inputs.v01',
        files=input_rows, currentness_reused_as_immutable_source=False))
    peer_rows = [row for row in rows if row['classification'] in ('candidate', 'selected_native', 'platform',
        'dependency', 'dependency_metadata', 'dependency_lock')]
    worker = dict(schema='radik.stage08.worker_source_manifest.v01', environment_root=str(ROOT),
        candidate_root=str(CANDIDATE), reference_root=str(native_root), site_root=str(SITE), files=rows,
        peer_read_paths=[row['path'] for row in peer_rows], directory_paths=sorted(directories),
        import_paths=[str(CANDIDATE), str(native_root), str(SITE), str(PLATFORM/'lib/python3.14'),
            str(PLATFORM/'lib/python3.14/lib-dynload')],
        worker_import_paths=[str(CANDIDATE/'config/worker_bootstrap'), str(native_root), str(SITE)],
        startup_absent_paths=[str(path) for path in absent], startup_pth_files=[],
        wasmtime_library_ref=selected[str(SITE/'wasmtime/darwin-aarch64/_libwasmtime.dylib')],
        wasmtime_metadata_ref=selected[str(SITE/'wasmtime-48.0.0.dist-info/METADATA')],
        dependency_lock_ref=selected[str(ROOT/'config/requirements-plan-base.txt')],
        native_reference_commit='800f38c3407b3f4ec93dc943c977ffeecb614881')
    worker_ref = write('worker_manifest_' + ordinal + '.json', worker)
    pins = {str(Path(name).relative_to(ROOT)): row['sha256'] for name, row in selected.items()
        if Path(name).is_relative_to(ROOT) and row['classification'] not in
        ('read_only_live_state', 'preparation_record', 'platform', 'dependency', 'dependency_metadata', 'historical_source_preimage')}
    materialized = json.loads((BASE/'native_materialization.json').read_bytes())
    native = {logical: row['materialized_ref'] for logical,row in materialized['files'].items()}
    def relative(ref):return dict(ref, path=str(Path(ref['path']).relative_to(ROOT)))
    proposal = dict(schema='radik.stage08.source_proposal.v01', author='/root',
        implementers=['/root', '/root/stage08_effect_author', '/root/stage08_route_author'],
        reviewer='/root/stage07_recovery_reviewer', status='CANDIDATE_REQUIRES_INDEPENDENT_REVIEW',
        pins=pins, native_files=native, native_root=materialized['native_root'],
        source_inventory_ref=relative(inventory_ref), worker_manifest_ref=relative(worker_ref),
        preflight_inputs_ref=relative(input_ref),
        historical_source_inventory_ref=active['historical_source_inventory_ref'],
        active_manifest_ref=relative(reference(active_path)),
        measured_preparation_ns=time.monotonic_ns()-started,
        SOURCE_owner_actual=False, model_calls=0, AUTH_calls=0, native_calls=0)
    output = write('source_proposal_' + ordinal + '.json', proposal)
    print(json.dumps(dict(proposal_ref=output, files=len(rows), pins=len(pins),
        native_files=len(native), measured_ns=proposal['measured_preparation_ns'])))


if __name__ == '__main__':main()
