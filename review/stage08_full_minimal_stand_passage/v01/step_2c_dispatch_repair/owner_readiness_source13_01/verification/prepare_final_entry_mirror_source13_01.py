"""Project reviewed isolated metadata and exact public bodies for the final installed-binding control.

This is a finite adaptation of the accepted Hop6 mirror preparation. It writes
only a manifest and location projections. Runtime construction and source/I/O
admission remain separate, independently reviewed steps.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import time

ROOT = Path('/Users/admin/Projects/RadiolariaRadik')
PREFIX = 'review/stage08_full_minimal_stand_passage'
CANDIDATE = PREFIX+'/candidate_checkout'
BASE = CANDIDATE+'/'+PREFIX+'/v01'
Q = ROOT/PREFIX/'v01/step_2c_dispatch_repair/owner_readiness_source13_01'
OUTPUT = None
DESTINATION = None
CASE = None
CASE_SCOPES = {
    'FINAL_BINDINGS': ('final_entry_mirror_48_01', 'SOURCE13_OWNER_FINAL_BINDINGS_01'),
}
REVIEWER = '/root/step2a_recovery_reviewer'
OPERATION = 'ca402276-577f-4ec9-abff-7ebe0af3f4ca'
FORBIDDEN = frozenset(('private', 'local_operator_private', '.aws', '.codex', '.git',
                       'Arena', 'arena', '__pycache__', 'credentials.json', 'tokens.json'))


def require(value, code):
    if not value:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def relative(value):
    require(type(value) is str and value and not Path(value).is_absolute()
            and str(Path(value)) == value and '..' not in Path(value).parts
            and not set(Path(value).parts) & FORBIDDEN, 'mirror_owned_relative_path')
    return value


def exact(reference):
    require(type(reference) is dict and set(reference) == {'path', 'sha256', 'size_bytes'},
            'mirror_exact_reference_shape')
    path = ROOT/relative(reference['path'])
    require(path.resolve(strict=True) == path and not path.is_symlink(), 'mirror_source_alias')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == reference['size_bytes'] and before.st_size <= 64*1024*1024,
                'mirror_regular_source')
        data = stream.read(before.st_size+1)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                             info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    require(identity(before) == identity(after) and len(data) == before.st_size
            and digest(data) == reference['sha256'], 'mirror_source_changed')
    return data


def document(reference):
    return json.loads(exact(reference))


def prepare(inputs, grant_ref):
    """Preserve exact inherited bodies; replace only explicitly admitted inputs."""
    prior = document(inputs['prior_mirror_manifest_ref'])
    source = document(inputs['source_proposal_ref'])
    snapshot = document(inputs['actual_state_snapshot_ref'])
    require(prior['schema'] == 'radik.step2c.owner_prepare_mirror.v01'
        and len(prior['files']) == 7552 and source['source_generation'] == 48
        and len(source['pins']) == 267 and len(source['native_files']) == 96,
        'mirror_source_basis')
    original_source = document(inputs['algorithm_basis_ref'])
    delta = document(inputs['binding_proposal_ref'])
    prospective = dict(original_source['pins'])
    sealed_before = {}
    for row in delta['files']:
        require(row['logical_path'] in original_source['pins']
            and digest(exact(row['before_ref'])) == original_source['pins'][row['logical_path']],
            'mirror_binding_preimage')
        prospective[row['logical_path']] = row['after_ref']['sha256']
        sealed_before[(row['logical_path'], row['before_ref']['sha256'])] = row['before_ref']
        require(exact(row['after_ref']) == exact(dict(row['after_ref'], path=row['logical_path'])),
            'mirror_reviewed_installed_binding')
    require(source['pins'] == prospective, 'mirror_exact_algorithm_plus_binding')
    source_refs = {}
    for name, pin in source['pins'].items():
        raw = (ROOT / relative(name)).read_bytes()
        reference = dict(path=name, sha256=digest(raw), size_bytes=len(raw))
        require(reference['sha256'] == pin, 'mirror_current_source_pin')
        exact(reference)
        source_refs[name] = reference
    state = {row['current_ref']['path']: row for row in snapshot['files']}
    require(len(state) == len(snapshot['files']) == 199, 'mirror_actual_state_set')
    for row in state.values():
        require(exact(row['current_ref']) == exact(row['snapshot_ref']), 'mirror_protected_state')
    files = {}
    for old in prior['files']:
        name = relative(old['destination_rel'])
        require(name not in files, 'mirror_duplicate_inherited_destination')
        reference = old['source_ref']
        kind = old['kind']
        if name in source_refs:
            reference, kind = source_refs[name], 'EXACT_FINAL_SOURCE_BODY'
        elif name in state:
            reference, kind = state[name]['snapshot_ref'], 'EXACT_ACTUAL_POSTFAILURE_SNAPSHOT'
        elif (reference['path'], reference['sha256']) in sealed_before:
            reference = sealed_before[(reference['path'], reference['sha256'])]
            kind = 'EXACT_RETAINED_PREBINDING_BODY'
        exact(reference)
        files[name] = dict(destination_rel=name, source_ref=reference, kind=kind)
    def add(name, reference, kind, replace=False):
        relative(name);exact(reference)
        if name in files and not replace:
            require(files[name]['source_ref']['sha256'] == reference['sha256']
                and files[name]['source_ref']['size_bytes'] == reference['size_bytes'],
                'mirror_addition_conflict')
        files[name] = dict(destination_rel=name, source_ref=reference, kind=kind)
    for row in state.values():
        add(row['current_ref']['path'], row['snapshot_ref'], 'EXACT_ACTUAL_PUBLIC_STATE', True)
        add(row['snapshot_ref']['path'], row['snapshot_ref'], 'EXACT_ACTUAL_STATE_SNAPSHOT')
    inventory = document(source['source_inventory_ref'])
    for row in inventory['files']:
        path = Path(row['path'])
        if path.is_relative_to(ROOT):
            name = str(path.relative_to(ROOT))
            add(name, {**{k:row[k] for k in ('sha256','size_bytes')}, 'path':name},
                'EXACT_REVIEWED_INVENTORY_BODY', name in source_refs)
    actual = inputs['actual_metadata_refs']
    require(type(actual) is dict and len(actual) == 13, 'mirror_final_actual_metadata_set')
    staged = {}
    for name, reference in actual.items():
        require(reference['path'] == name, 'mirror_exact_metadata_path')
        staged[name] = document(reference)
        add(name, reference, 'EXACT_FINAL_METADATA', True)
    profile_ref, admission_ref = inputs['profile_ref'], inputs['admission_ref']
    profile, admission = staged[profile_ref['path']], staged[admission_ref['path']]
    require(profile['pins'] == source['pins'] and admission['owner_operation_id'] == OPERATION
        and admission['profile_ref'] == profile_ref and admission['baseline_console_count'] == 83
        and admission['baseline_unknown_count'] == 10
        and admission['ack_selected_attempt_id'] == 'radik-call:74f19cc2f0aa45628a40de309df82062'
        and admission['ack_mode'] == 'EXPLICIT_SELECTED_UNKNOWN_V02'
        and admission['ack_receipt_ref'] is None
        and admission['status'] == 'SOURCE_ADMITTED_FOR_EXPLICIT_OWNER_COMMAND',
        'mirror_prospective_entry_scope')
    for reference in staged[admission['return_review_ref']['path']]['metadata_refs']:
        add(reference['path'], reference, 'EXACT_REVIEWED_RETURN_METADATA',
            reference['path'] in actual)
    for domain in ('source_basis', 'historical_source_basis'):
        for reference in staged[admission['ack_proposal_ref']['path']][domain]['source_files'].values():
            if 'size_bytes' not in reference:
                raw=(ROOT/relative(reference['path'])).read_bytes()
                reference=dict(reference,size_bytes=len(raw))
            add(reference['path'], reference, 'EXACT_ACK_SOURCE_PROOF')
    environment=[]
    for row in prior['original_environment_read_refs']:
        path=Path(row['path']);name=str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else None
        reference=source_refs.get(name)
        environment.append(dict(reference,path=str(ROOT/name)) if reference else copy.deepcopy(row))
    for item in prior['historical_profile_reads']:
        for reference in item['read_refs']:exact(reference)
    writes, projected = {}, {}
    mirror = ROOT/DESTINATION

    def rewrite(value):
        if type(value) is list:
            return [rewrite(item) for item in value]
        if type(value) is dict:
            if set(value) in ({'path', 'sha256'}, {'path', 'sha256', 'size_bytes'}) and value['path'] in projected:
                return {key: projected[value['path']][key] for key in value}
            return {key: rewrite(item) for key, item in value.items()}
        return value

    def output(name, value, label, *, annotate=True):
        relative(name)
        value = copy.deepcopy(value)
        if annotate:
            value['fixture_projection'] = dict(classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY',
                case=CASE, production_owner_execution=False,
                fixture_admission_template_ref=inputs['admission_template_physical_ref'])
        path = OUTPUT/(label+'.json')
        require(path not in writes, 'mirror_unique_projection')
        data = encode(value)
        writes[path] = data
        reference = dict(path=str(path.relative_to(ROOT)), sha256=digest(data), size_bytes=len(data))
        projected[name] = dict(reference, path=name)
        files[name] = dict(destination_rel=name, source_ref=reference, kind='PROJECTED_METADATA')
        return projected[name]

    inventory = document(source['source_inventory_ref'])
    for row in inventory['files']:
        path = Path(row['path'])
        if path.is_relative_to(ROOT):
            name = str(path.relative_to(ROOT))
            require(name in files and files[name]['source_ref']['sha256'] == row['sha256']
                    and files[name]['source_ref']['size_bytes'] == row['size_bytes'],
                    'mirror_inventory_body')
            row['path'] = str(mirror/name)
    inventory['directory_paths'] = [str(mirror/Path(name).relative_to(ROOT))
        if Path(name).is_relative_to(ROOT) else name for name in inventory['directory_paths']]
    output(profile['source_inventory_ref']['path'], inventory, '01_source_inventory')
    output(profile['auth_source_review_ref']['path'], rewrite(staged[profile['auth_source_review_ref']['path']]), '02_auth_review')
    only = rewrite(staged[profile['auth_only_review_ref']['path']])
    only['project_root'], only['source_root'] = str(mirror), str(mirror/CANDIDATE)
    output(profile['auth_only_review_ref']['path'], only, '03_auth_only_review')
    output(profile['source_review_ref']['path'], rewrite(staged[profile['source_review_ref']['path']]), '04_source_review')
    output(profile['source_admission_ref']['path'], rewrite(staged[profile['source_admission_ref']['path']]), '05_source_admission')
    current_profile = rewrite(profile)
    current_profile['state_root'] = str(mirror)
    projected_profile = output(profile_ref['path'], current_profile, '06_profile')
    proposal_ref = admission['ack_proposal_ref']
    original_proposal = staged[proposal_ref['path']]
    historical_profile = document(inputs['historical_profile20_ref'])
    require(inputs['historical_profile20_ref']['path'] == BASE + '/profile_manifest_successor_20.json'
        and len(historical_profile['pins']) == 266, 'mirror_historical20_profile')
    for domain in ('source_basis', 'historical_source_basis'):
        source_files = original_proposal[domain]['source_files']
        expected_pins = source['pins'] if domain == 'source_basis' else historical_profile['pins']
        require(set(source_files) == set(expected_pins), 'mirror_ACK_exact_source_set')
        for name, material in source_files.items():
            require(set(material) == {'path', 'sha256'} and material['path'] in files
                    and material['sha256'] == expected_pins[name]
                    and files[material['path']]['source_ref']['sha256'] == material['sha256'],
                    'mirror_ACK_retained_body_required')
            exact(files[material['path']]['source_ref'])
    ack_proposal = rewrite(original_proposal)
    projected_ack = output(proposal_ref['path'], ack_proposal, '07_ACK_proposal', annotate=False)
    ack_review = rewrite(staged[admission['ack_review_ref']['path']])
    ack_review['proposal_sha256'] = projected_ack['sha256']
    output(admission['ack_review_ref']['path'], ack_review, '08_ACK_review', annotate=False)
    output(admission['return_review_ref']['path'], rewrite(staged[admission['return_review_ref']['path']]), '09_return_review')
    aa = rewrite(admission)
    aa['ack_consent'] = projected_ack['sha256']
    aa['fixture_projection'] = dict(classification='SYNTHETIC_OWNER_PREPARE_NO_AUTHORITY',
        case=CASE, production_owner_execution=False,
        fixture_admission_template_ref=inputs['admission_template_physical_ref'])
    command = rewrite(staged[admission['command_review_ref']['path']])
    command['ack_consent'] = projected_ack['sha256']
    command['owner_admission_binding_sha256'] = digest(canonical({key: value
        for key, value in aa.items() if key != 'command_review_ref'}))
    aa['command_review_ref'] = output(admission['command_review_ref']['path'], command, '10_command_review')
    projected_admission = output(admission_ref['path'], aa, '11_admission')
    require(len(projected) == 11 and len(files) <= 8192, 'mirror_finite_projection')
    for name, pin in source['pins'].items():
        require(files[name]['source_ref']['sha256'] == pin, 'mirror_final_code_pins')
    require('state/console_continuations/74f19cc2f0aa45628a40de309df82062.json' not in files,
            'mirror_new_ACK_absent')
    result = dict(prior, schema='radik.stage08.owner_prepare_mirror.v01', case=CASE, variant=CASE, source_generation=48,
        destination_root=DESTINATION, files=[files[name] for name in sorted(files)],
        source_pins=source['pins'], admission_ref=projected_admission, profile_ref=projected_profile,
        current_source_proposal_ref=inputs['source_proposal_ref'],
        source_contract_scope='HISTORICAL_HOP6_SOURCE_CONTRACT_ONLY_NOT_CURRENT_AUTHORITY',
        fixture_admission_template_ref=inputs['admission_template_physical_ref'],
        production_admission_ref=admission_ref, actual_metadata_refs=actual,
        original_environment_read_refs=environment,
        historical_profile_reads=prior['historical_profile_reads'],
        actual_state_snapshot_ref=inputs['actual_state_snapshot_ref'],
        reload_source_grant_ref=inputs.get('reload_source_grant_ref'),
        projection_review_ref=grant_ref, projected_current_metadata=projected,
        metadata_projection_policy='Exact Source13 algorithms plus successor21 bindings and actual83 state; only isolated locations and causal metadata hashes are projected. Historical receipts and outcomes are unchanged.',
        inherited_metadata_fields_scope='HISTORICAL_BASE_FIELDS_NOT_CURRENT21_AUTHORITY',
        authority_issued=False, application_imports=0)
    writes[OUTPUT/'mirror_manifest.json'] = encode(result)
    return writes


def main():
    global OUTPUT, DESTINATION, CASE
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    path = ROOT/relative(args.grant)
    data = path.read_bytes()
    require(path.parent == Q and digest(data) == args.sha256, 'mirror_grant_pin')
    grant = json.loads(data)
    require(grant.get('status') == 'SOURCE_ACCEPTED_FOR_ONE_SOURCE13_FINAL_BINDING_MIRROR_PREPARATION'
            and grant.get('reviewer') == REVIEWER and grant.get('author') != REVIEWER
            and grant.get('application_execution_allowed') is False, 'mirror_grant_scope')
    require(exact(grant['helper_ref']) == Path(__file__).read_bytes(), 'mirror_helper_pin')
    CASE = grant.get('case')
    require(CASE in CASE_SCOPES, 'mirror_finite_case')
    output_name, fixture_name = CASE_SCOPES[CASE]
    OUTPUT = Q/output_name
    DESTINATION = PREFIX+'/v01/step_2c_dispatch_repair/owner_readiness_source13_01/controls/ENTRY_01/'+CASE+'/owned_simulated_project'
    require(grant.get('write_scope') == str(OUTPUT.relative_to(ROOT))
            and grant.get('destination_root') == DESTINATION, 'mirror_exact_case_scope')
    grant_ref = dict(path=args.grant, sha256=digest(data), size_bytes=len(data))
    writes = prepare(document(grant['inputs_ref']), grant_ref)
    require(not OUTPUT.exists() and not OUTPUT.is_symlink(), 'mirror_output_unused')
    OUTPUT.mkdir()
    for output, body in writes.items():
        require(output.parent == OUTPUT, 'mirror_output_scope')
        with output.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        require(output.read_bytes() == body, 'mirror_output_readback')
    manifest_path = OUTPUT/'mirror_manifest.json'
    body = manifest_path.read_bytes()
    print(json.dumps(dict(status='FINAL_MIRROR_DATA_PREPARED', case=CASE,
        manifest_ref=dict(path=str(manifest_path.relative_to(ROOT)), sha256=digest(body), size_bytes=len(body)),
        measured_ns=time.monotonic_ns()-started, application_imports=0,
        production_owner_admission=False), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
