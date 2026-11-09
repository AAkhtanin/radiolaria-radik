"""Build an isolated-only exact source inventory without application imports.

The reviewed delta and public-state snapshot are inputs. This writes no owner
admission, source conclusion, production state or candidate configuration.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import time

ROOT = Path('/Users/admin/Projects/RadiolariaRadik')
Q = ROOT/'review/stage08_full_minimal_stand_passage/v01/step_2c_dispatch_repair/owner_readiness_source13_01'
BASE = ROOT/'review/stage08_full_minimal_stand_passage/candidate_checkout/review/stage08_full_minimal_stand_passage/v01'
OUTPUT = None
REVIEWER = '/root/step2a_recovery_reviewer'


def require(value, code):
    if not value:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def raw(path):
    require(path.is_absolute() and path.resolve(strict=True) == path
            and path.is_file() and not path.is_symlink(), 'inventory_regular_path')
    return path.read_bytes()


def ref(path):
    data = raw(path)
    return dict(path=str(path.relative_to(ROOT)), sha256=digest(data), size_bytes=len(data))


def exact(reference):
    path = Path(reference['path'])
    path = path if path.is_absolute() else ROOT/path
    data = raw(path)
    require(digest(data) == reference['sha256'] and len(data) == reference['size_bytes'],
            'inventory_exact_reference')
    return data


def put(name, value):
    path = OUTPUT/name
    data = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(raw(path) == data, 'inventory_output_readback')
    return ref(path)


def main():
    global OUTPUT
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--review', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    review_path = ROOT/args.review
    require(review_path.parent == Q, 'inventory_review_path')
    review_raw = raw(review_path)
    require(digest(review_raw) == args.sha256, 'inventory_review_hash')
    review = json.loads(review_raw)
    require(review.get('status') == 'SOURCE_ACCEPTED_FOR_ONE_PROVISIONAL_INVENTORY'
            and review.get('reviewer') == REVIEWER and review.get('author') != REVIEWER
            and review.get('production_owner_admission_allowed') is False,
            'inventory_independent_scope')
    require(exact(review['helper_ref']) == raw(Path(__file__)), 'inventory_helper_pin')
    generation = review['source_generation']
    require(type(generation) is int and generation == 48, 'inventory_generation')
    OUTPUT = Q/f'provisional_source_{generation}'
    require(review['write_scope'] == str(OUTPUT.relative_to(ROOT)) and not OUTPUT.exists()
            and not OUTPUT.is_symlink(), 'inventory_fresh_output_scope')
    baseline = json.loads(exact(review['baseline_proposal_ref']))
    require(baseline['source_generation'] == 47 and len(baseline['pins']) == 266
            and len(baseline['native_files']) == 96, 'inventory_source47_basis')
    delta = json.loads(exact(review['delta_ref']))
    lineage = json.loads(exact(delta['source_lineage_review_ref']))
    binding = json.loads(exact(review['binding_source_review_ref']))
    require(lineage.get('reviewer') == REVIEWER and binding.get('reviewer') == REVIEWER,
        'inventory_independent_lineage_binding')
    require(set(delta['pins']) == set(baseline['pins']) | set(delta['new_source_paths']),
        'inventory_declared_source_domain')
    changes = {row['candidate_ref']['path']: row for row in delta['files']}
    require(len(changes) == len(delta['files']) and set(changes) <= set(delta['pins']) and len(delta['pins']) == 267
            and set(delta['pins']) - set(baseline['pins']) == {
                'review/stage08_full_minimal_stand_passage/candidate_checkout/app/prepared_dispatch.py'},
            'inventory_finite_reviewed_delta')
    for name, row in changes.items():
        if name in baseline['pins']:
            before = exact(row['source47_ref'])
            require(digest(before) == baseline['pins'][name], 'inventory_source47_preimage')
        else:
            require(row['source47_ref'] is None, 'inventory_new_source_declared')
        exact(row['prepared_body_ref'])
        after = exact(row['candidate_ref'])
        require(raw(ROOT/name) == after, 'inventory_installed_delta')
        if name.endswith('.py'):
            ast.parse(after, filename=name)
    snapshot = json.loads(exact(review['state_snapshot_ref']))
    state = {}
    for row in snapshot['files']:
        require(exact(row['current_ref']) == exact(row['snapshot_ref']), 'inventory_protected_state')
        state[row['current_ref']['path']] = row['current_ref']
    require(len(state) == len(snapshot['files']), 'inventory_unique_state')

    def refreshed(rows, public_state=False):
        result = []
        for row in rows:
            path = Path(row['path'])
            require(path.is_absolute(), 'inventory_absolute_member')
            data = raw(path)
            relative = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else None
            expected = (changes[relative]['candidate_ref'] if relative in changes else
                        state[relative] if public_state and relative in state else row)
            require(digest(data) == expected['sha256'] and len(data) == expected['size_bytes'],
                    'inventory_undeclared_dependency_change')
            result.append(dict(row, sha256=digest(data), size_bytes=len(data)))
        return result

    inventory = json.loads(exact(baseline['source_inventory_ref']))
    worker = json.loads(exact(baseline['worker_manifest_ref']))
    inputs = json.loads(exact(baseline['preflight_inputs_ref']))
    inventory = dict(inventory, files=refreshed(inventory['files']))
    worker = dict(worker, files=refreshed(worker['files']))
    for name in sorted(set(delta['pins']) - set(baseline['pins'])):
        row = changes[name]['candidate_ref']
        addition = dict(row, path=str(ROOT/name), classification='candidate')
        for target in (inventory, worker):
            require(not any(item['path'] == addition['path'] for item in target['files']),
                'inventory_new_source_duplicate')
            require(str((ROOT/name).parent) in target['directory_paths'], 'inventory_new_source_directory')
            target['files'].append(addition)
    refreshed_inputs = refreshed(inputs['files'], public_state=True)
    input_paths = {row['path'] for row in refreshed_inputs}
    for relative, reference in sorted(state.items()):
        absolute = str(ROOT/relative)
        if absolute not in input_paths:
            refreshed_inputs.append(dict(reference, path=absolute, classification='read_only_live_state'))
            input_paths.add(absolute)
    inputs = dict(inputs, files=refreshed_inputs)
    for name in worker['startup_absent_paths']:
        path = Path(name)
        require(not path.exists() and not path.is_symlink(), 'inventory_startup_absence')
    pins = {}
    for name, old_hash in delta['pins'].items():
        data = raw(ROOT/name)
        expected = changes[name]['candidate_ref']['sha256'] if name in changes else old_hash
        require(digest(data) == expected, 'inventory_source_pin')
        require(expected == delta['pins'][name], 'inventory_exact_final_pin')
        pins[name] = expected
    for reference in baseline['native_files'].values():
        exact(reference)
    exact(baseline['native_observer_type_inventory_ref'])
    exact(baseline['candidate_native_adaptation_ref'])
    OUTPUT.mkdir(exist_ok=True)
    require(OUTPUT.resolve(strict=True) == OUTPUT and not OUTPUT.is_symlink(), 'inventory_output_directory')
    inventory['measured_preparation_ns'] = time.monotonic_ns()-started
    ir = put(f'source_inventory_{generation}.json', inventory)
    wr = put(f'worker_manifest_{generation}.json', worker)
    pr = put(f'preflight_inputs_{generation}.json', inputs)
    proposal = dict(baseline, status='ISOLATED_SOURCE_REQUIRES_INDEPENDENT_REVIEW',
        pins=pins, source_inventory_ref=ir, worker_manifest_ref=wr, preflight_inputs_ref=pr,
        baseline_source_generation=47, baseline_source_proposal_ref=review['baseline_proposal_ref'],
        source_generation=generation, reviewed_integration_delta_ref=review['delta_ref'],
        integration_source_review_ref=ref(review_path), author='/root', reviewer=REVIEWER,
        implementers=['/root', '/root/step2a_route_recovery', '/root/step2a_package_recovery'],
        repair_scope='Accepted Source13 algorithm lineage plus independently reviewed successor21 identity bindings. Original Source47 inventory/runtime/native issuer retained; exact changed code and one added prepared_dispatch module declared. No owner execution or performance claim.',
        algorithm_source_ref=delta['source13_ref'], source_lineage_review_ref=delta['source_lineage_review_ref'],
        binding_source_review_ref=review['binding_source_review_ref'],
        native_adaptation_changed_in_this_hop=False, native_adaptation_files_changed_this_hop=[],
        native_nominal_reissued=False, SOURCE_owner_actual=False, model_calls=0, AUTH_calls=0, native_calls=0,
        measured_preparation_ns=time.monotonic_ns()-started)
    out = put(f'source_proposal_{generation}.json', proposal)
    print(json.dumps(dict(status='PROVISIONAL_INVENTORY_PREPARED', proposal_ref=out,
        pins=len(pins), native_files=96, public_state_files=len(state),
        application_imports=0, production_owner_admission=False,
        elapsed_ns=time.monotonic_ns()-started), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
