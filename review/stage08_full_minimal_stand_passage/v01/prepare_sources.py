"""Materialize an exact admitted source union without importing any application."""
import hashlib
import json
from pathlib import Path
import time

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = PROJECT/'review/stage08_full_minimal_stand_passage/candidate_checkout'
BASE = CANDIDATE/'review/stage08_full_minimal_stand_passage/v01'
ADDITIONS = ('demo/run_action_packet_portability_v01.py',
    'hedgehog/capability_memory_binding_v01.py', 'hedgehog/external_drs/__init__.py',
    'hedgehog/external_drs/gate5_body_profile_v01.py',
    'hedgehog/external_drs/gate5_contracts_v01.py',
    'hedgehog/external_drs/gate5_exchange_v01.py',
    'hedgehog/external_drs/gate5_lifecycle_v01.py',
    'hedgehog/external_drs/gate5_native_v01.py')


def ref(path):
    raw = path.read_bytes()
    return dict(path=str(path.relative_to(PROJECT)), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))


def write_once(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    assert not path.is_symlink()
    if path.exists():
        assert path.read_bytes() == raw
    else:
        with path.open('xb') as stream:stream.write(raw)


def main():
    started = time.monotonic_ns()
    old = json.loads((PROJECT/'review/stage05_qualified_experience_passage/v09/integration/ordinary_profile_manifest.json').read_bytes())
    selected = dict(old['native_files'])
    assert len(selected) == 88
    for logical in ADDITIONS:
        assert logical not in selected
        selected[logical] = ref(PROJECT/'source/reference'/logical)
    assert len(selected) == 96
    rows = {}
    for logical, reference in sorted(selected.items()):
        raw = (PROJECT/reference['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == reference['sha256']
        destination = BASE/'native_runtime'/logical
        write_once(destination, raw)
        rows[logical] = dict(origin_ref=reference, materialized_ref=ref(destination), body_modified=False)
    for name in ('console_model_turns.json', 'model_turns.json', 'application_profile.json'):
        write_once(BASE/'preserved_state'/name, (PROJECT/'state'/name).read_bytes())
    record = dict(schema='radik.stage08.native_materialization.v01',
        native_root=str((BASE/'native_runtime').relative_to(PROJECT)),
        reference_commit='800f38c3407b3f4ec93dc943c977ffeecb614881',
        accepted_predecessor_manifest_ref=ref(PROJECT/'review/stage05_qualified_experience_passage/v09/integration/ordinary_profile_manifest.json'),
        files=rows, file_count=len(rows), python_module_count=sum(p.endswith('.py') for p in rows),
        immutable_native_bodies=True, source_reference_modified=False,
        application_imports=0, execution_calls=0, elapsed_ns=time.monotonic_ns()-started)
    write_once(BASE/'native_materialization.json', json.dumps(record, sort_keys=True, indent=2).encode()+b'\n')
    print(json.dumps(dict(file_count=len(rows), modules=record['python_module_count'], elapsed_ns=record['elapsed_ns'])))


if __name__ == '__main__':main()
