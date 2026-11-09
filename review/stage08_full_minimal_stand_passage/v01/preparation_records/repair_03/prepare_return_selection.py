"""Prepare exact Stage08 SOURCE payload records; never import or run the app.

This stdlib-only helper is a packaging preparation tool, not an acceptance
decision or publisher. Its exact source and invocation require independent
review. The supplied candidate commit must also be independently read back.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = PROJECT/'review/stage08_full_minimal_stand_passage'
ROOTBASE = BASE/'v01'
CANDIDATE = BASE/'candidate_checkout'
CBASE = CANDIDATE/'review/stage08_full_minimal_stand_passage/v01'
REPORT_ROOT = Path('/Users/admin/Downloads/Radik/stage08_source_01')
ORIGINAL_INSTRUCTION = Path('/Users/admin/Downloads/RADIK_STAGE08_FULL_MINIMAL_STAND_START_RU.md')
PUBLISHER = PROJECT/'review/package_direct_plan_return.py'
PREVIOUS_REVIEW = ROOTBASE/'readiness_02/final_return_independent_review.json'
PREVIOUS_NAME = 'RADIK_RETURN_20261023T164801.044581Z.tar.gz'
PREVIOUS_SHA256 = '668e230f65f37ffb3688f6c950ccf8c87e1893dc1e06f19932cca99dbfd30d75'
REVIEWER = '/root/stage07_recovery_reviewer'
MAX_FILES, MAX_FILE, MAX_TOTAL, MAX_FIELDS = 4096, 67108864, 536870912, 20000
PUBLIC_KEYS = {'subject', 'nonce', 'stderr', 'stdout'}
OMIT_NAMES = {'return_selection_repair_03.json', 'public_field_inventory_repair_03.json', 'return_packaging_review_repair_03.json',
    'return_selection.json', 'public_field_inventory.json', 'return_packaging_review.json',
    'return_selection_readiness_02.json', 'public_field_inventory_readiness_02.json', 'return_packaging_review_readiness_02.json',
    'packaging_plan_draft.json', 'packaging_public_fields_draft.json'}


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    path = Path(path)
    root = PROJECT if path.is_relative_to(PROJECT) else REPORT_ROOT
    require(path.is_absolute() and (path.is_relative_to(root) or path == ORIGINAL_INSTRUCTION),
        'stage08_selection_read_scope')
    require(not {'..', '.git', '.codex', '.aws', 'private', '.venv', '.venv-plan'}.intersection(path.parts),
        'stage08_selection_private_path')
    for node in (path, *path.parents):
        require(not node.is_symlink(), 'stage08_selection_symlink')
        if node == root:
            break
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= MAX_FILE,
        'stage08_selection_regular_file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(opened.st_size + 1)
        after = os.fstat(stream.fileno())
    identity = lambda info: (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
        info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(after) and len(raw) == before.st_size,
        'stage08_selection_read_changed')
    return raw


def reference(path, raw=None):
    path = Path(path)
    raw = read(path) if raw is None else raw
    name = str(path.relative_to(PROJECT)) if path.is_relative_to(PROJECT) else str(path)
    return dict(path=name, sha256=digest(raw), size_bytes=len(raw))


def exact(ref):
    path = Path(ref['path'])
    path = path if path.is_absolute() else PROJECT/path
    raw = read(path)
    require(reference(path, raw) == {key: ref[key] for key in ('path', 'sha256', 'size_bytes')},
        'stage08_selection_reference_changed')
    return path, raw


def write(path, value):
    require(path.parent == CBASE and not path.exists() and not path.is_symlink(),
        'stage08_selection_output_must_be_absent')
    raw = canonical(value) + b'\n'
    require(len(raw) <= MAX_FILE, 'stage08_selection_output_bound')
    with path.open('xb') as stream:
        require(stream.write(raw) == len(raw), 'stage08_selection_short_write')
        stream.flush(); os.fsync(stream.fileno())
    require(read(path) == raw, 'stage08_selection_output_readback')
    return reference(path, raw)


def publisher_constants(raw):
    wanted = {'FORBIDDEN', 'FORBIDDEN_PREFIXES', 'SECRET_KEYS'}
    values = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in wanted:
                    require(target.id not in values, 'stage08_selection_duplicate_publisher_constant')
                    values[target.id] = ast.literal_eval(node.value)
    require(set(values) == wanted and type(values['FORBIDDEN']) is set
        and type(values['FORBIDDEN_PREFIXES']) is tuple and type(values['SECRET_KEYS']) is set,
        'stage08_selection_publisher_constants')
    return values


def main():
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--commit', required=True)
    parser.add_argument('--report-name', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.commit), 'stage08_selection_commit_shape')
    require(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,120}\.(md|txt)', args.report_name),
        'stage08_selection_report_filename')
    selection_path, inventory_path = CBASE/'return_selection_repair_03.json', CBASE/'public_field_inventory_repair_03.json'
    require(all(not path.exists() and not path.is_symlink() for path in (selection_path, inventory_path)),
        'stage08_selection_existing_output')
    publisher_raw = read(PUBLISHER)
    publisher_ref = reference(PUBLISHER, publisher_raw)
    constants = publisher_constants(publisher_raw)
    forbidden = constants['FORBIDDEN'] | {'.DS_Store', 'bytecode_absent', 'tmp', 'temp'}
    selected, excluded = {}, []
    def excluded_path(path):
        parts = path.relative_to(PROJECT).parts
        return any(part in forbidden or part.startswith(constants['FORBIDDEN_PREFIXES'])
            or part.endswith(('.sqlite', '.sqlite3', '.db', '.wal', '.shm', '.log', '.whl', '.pyc', '.lock', '.pending'))
            for part in parts)
    def omit(path):
        return (path.parent in (CBASE, ROOTBASE) and path.name in OMIT_NAMES
            or path.is_relative_to(CBASE/'check_runs')
            or path.is_relative_to(CBASE/'preparation_records')
            or path.is_relative_to(CANDIDATE/'review/stage08_full_minimal_stand_passage/isolated'))
    def add(path, group):
        path = Path(path)
        if excluded_path(path) or omit(path):
            excluded.append(dict(path=str(path.relative_to(PROJECT)), reason='EXPLICIT_SELECTOR_EXCLUSION'))
            return
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and not path.is_symlink(), 'stage08_selection_nonregular_input')
        selected.setdefault(path, set()).add(group)
    def tree(folder, group):
        require(folder.is_dir() and not folder.is_symlink(), 'stage08_selection_tree_scope')
        for current, directories, files in os.walk(folder, followlinks=False):
            current = Path(current)
            admitted = []
            for name in sorted(directories):
                path = current/name
                if path.is_symlink() or excluded_path(path) or omit(path):
                    excluded.append(dict(path=str(path.relative_to(PROJECT)), reason='EXCLUDED_DIRECTORY_NOT_DESCENDED'))
                else:
                    require(stat.S_ISDIR(path.lstat().st_mode), 'stage08_selection_directory_changed')
                    admitted.append(name)
            directories[:] = admitted
            for name in sorted(files):
                path = current/name
                if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
                    excluded.append(dict(path=str(path.relative_to(PROJECT)), reason='NONREGULAR_TRANSIENT_NOT_SELECTED'))
                else:
                    add(path, group)

    profile_raw = read(CBASE/'profile_manifest_successor_03.json')
    profile = json.loads(profile_raw)
    profile_ref = reference(CBASE/'profile_manifest_successor_03.json', profile_raw)
    review_path, review_raw = exact(profile['source_review_ref'])
    source_review = json.loads(review_raw)
    require(source_review.get('reviewer') == REVIEWER and source_review.get('author') != REVIEWER
        and source_review.get('status') == 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION',
        'stage08_selection_final_independent_source_review')
    status_raw = read(CBASE/'source_status.json')
    status = json.loads(status_raw)
    require(status.get('independent_reviewer') == REVIEWER and status.get('owner_ready') is True
        and status.get('owner_actual_executed') is True
        and status.get('owner_actual_successor_executed') is False and status.get('FULL_MINIMAL_STAND') is False
        and status.get('source_review_ref') == profile['source_review_ref'], 'stage08_selection_source_status')
    for key in ('source_review_ref', 'focused_results_review_ref', 'source_inventory_ref',
            'owner_admission_ref', 'command_review_ref', 'failed_owner_actual_ref',
            'failed_owner_reservation_ref', 'process_closure_review_ref'):
        require(type(status.get(key)) is dict, 'stage08_selection_final_status_reference:'+key)
        path, _ = exact(status[key]); add(path, 'FINAL_SOURCE_BASIS')
    require(status.get('local_candidate_commit') in (None, args.commit), 'stage08_selection_status_commit')
    for relative, pin in profile['pins'].items():
        path = PROJECT/relative
        require(digest(read(path)) == pin, 'stage08_selection_current_code_pin_changed')
        add(path, 'CURRENT_MANIFEST_CODE_PIN')
    for folder, group in ((CANDIDATE/'app', 'CANDIDATE_APPLICATION_SOURCE'),
            (CANDIDATE/'config', 'CANDIDATE_CONFIG_SOURCE'), (CBASE, 'STAGE08_METADATA_NATIVE_AND_REVIEW'),
            (ROOTBASE, 'PRIMARY_CHECK_HISTORY_ACCOUNTING_PRESERVATION'),
            (BASE/'isolated', 'PRIMARY_FOCUSED_SOURCE_COMMAND_EVIDENCE')):
        tree(folder, group)
    for path, group in ((CANDIDATE/'README.md', 'CANDIDATE_NAVIGATION'),
            (CANDIDATE/'radik', 'CANDIDATE_LAUNCHER'), (BASE/'prepare_baseline.py', 'PREPARATION_SOURCE'),
            (Path(__file__).absolute(), 'PACKAGING_PREPARATION_SOURCE'),
            (PUBLISHER, 'UNCHANGED_PUBLISHER'), (PREVIOUS_REVIEW, 'PRIOR_STAGE08_SOURCE_RETURN_REVIEW')):
        add(path, group)
    for name in ('README.md', 'READ_RADIK_STAGE08.xml', 'AUDIT_LOG.md', 'ACCEPTANCE_MATRIX.md'):
        require(CBASE/name in selected, 'stage08_selection_final_dossier_missing')

    previous = json.loads(read(PREVIOUS_REVIEW))
    require(previous.get('reviewer') == REVIEWER
        and previous.get('status') == 'STAGE08_READINESS_SOURCE_READY_LOCAL_RETURN_DELIVERED_AND_VERIFIED',
        'stage08_selection_prior_review')
    prior_ref = previous['local_archive_ref']
    require(Path(prior_ref['path']).name == PREVIOUS_NAME and prior_ref['sha256'] == PREVIOUS_SHA256,
        'stage08_selection_prior_archive_identity')
    _, prior_raw = exact(prior_ref)
    require(digest(prior_raw) == PREVIOUS_SHA256, 'stage08_selection_prior_archive_changed')
    del prior_raw
    instruction = REPORT_ROOT/ORIGINAL_INSTRUCTION.name
    instruction_raw = read(instruction)
    require(instruction_raw == read(ORIGINAL_INSTRUCTION), 'stage08_selection_instruction_copy_changed')
    report = REPORT_ROOT/args.report_name
    require(report != instruction, 'stage08_selection_report_is_instruction')
    request = REPORT_ROOT/'REPAIR_REQUEST_03_RU.md'
    request_raw = read(request)
    require(digest(request_raw) == '4e6545f417d11301a2e11659d389cbedb6fe4e67b78dadb70eb8f55a58af7b77',
        'stage08_readiness_instruction_changed')
    external = [(instruction, instruction_raw), (request, request_raw), (report, read(report))]

    files, fields, unknown, total = [], [], [], 0
    counts = {key: 0 for key in sorted(PUBLIC_KEYS)}
    def scan(value, ref, path=(), depth=0, jsonl=False):
        require(depth <= 96, 'stage08_selection_json_depth')
        if type(value) is list:
            for index, child in enumerate(value):scan(child, ref, path+(index,), depth+1, jsonl)
        elif type(value) is dict:
            for key, child in value.items():
                pointer = '/'+'/'.join(str(part).replace('~', '~0').replace('/', '~1') for part in path+(key,))
                if key in constants['SECRET_KEYS'] or key == 'stdout':
                    if key not in PUBLIC_KEYS or jsonl or not ref['path'].startswith(str(BASE.relative_to(PROJECT))+'/'):
                        unknown.append(dict(file_ref=ref, json_pointer=pointer, key=key))
                    else:
                        fields.append(dict(file_ref=ref, json_pointer=pointer,
                            kind='INDEPENDENTLY_REVIEWED_PUBLIC_STAGE08_EVIDENCE',
                            value_sha256=digest(canonical(child)), containing_object_sha256=digest(canonical(value))))
                        counts[key] += 1
                        require(len(fields) <= MAX_FIELDS, 'stage08_selection_public_fields_bound')
                scan(child, ref, path+(key,), depth+1, jsonl)
    def select(path, data, *, groups, external_report=False):
        nonlocal total
        ref = reference(path, data)
        archive_path = 'owner/'+path.name if external_report else 'reviewed_basis/'+ref['path']
        row = dict(ref, archive_path=archive_path, groups=groups)
        if external_report:row['external_owner_report'] = True
        files.append(row); total += len(data)
        require(len(files) <= MAX_FILES and total <= MAX_TOTAL, 'stage08_selection_payload_bound')
        if path.suffix == '.json':scan(json.loads(data), ref)
        elif path.suffix == '.jsonl':
            for ordinal, line in enumerate(data.splitlines()):
                if line.strip():scan(json.loads(line), ref, path=('line', ordinal), jsonl=True)
    for path, groups in sorted(selected.items(), key=lambda item: str(item[0])):
        select(path, read(path), groups=sorted(groups))
    for path, data in external:select(path, data, groups=['EXTERNAL_OWNER_REPORT'], external_report=True)
    require(not unknown, 'stage08_selection_unapproved_reserved_fields:'+json.dumps(unknown, sort_keys=True))
    require(len({row['archive_path'] for row in files}) == len(files), 'stage08_selection_archive_collision')
    budget_ref = reference(ROOTBASE/'engineering_budget.json')
    selection = dict(schema='radik.stage08.final_return_selection.v01', publication='LOCAL_ONLY', files=files,
        basis=dict(stage='Stage08_SOURCE_FAILED_OWNER_REPAIR_03', candidate_commit=args.commit,
            commit_binding='Explicit reviewed --commit; independent reviewer verifies Git HEAD and selected bytes before publication.',
            native_reference_commit='800f38c3407b3f4ec93dc943c977ffeecb614881',
            profile_ref=profile_ref, source_status_ref=reference(CBASE/'source_status.json', status_raw),
            source_review_ref=profile['source_review_ref'], independent_reviewer=REVIEWER,
            command_review_ref=status['command_review_ref'], engineering_budget_ref=budget_ref,
            owner_actual_executed=True, owner_actual_successor_executed=False, FULL_MINIMAL_STAND=False, production_SAVE_calls=0,
            scope='Reviewed finite Stage08 SOURCE preparation and bounded seam evidence; owner actual acceptance remains pending.',
            historical_source_preimages='Only selected existing bytes are included; historical hash inventories do not imply absent preimages.',
            packaging_accounting='SEPARATE_MEASURED_PREPARATION'),
        prior_archives=[dict(name=PREVIOUS_NAME, sha256=PREVIOUS_SHA256, size_bytes=prior_ref['size_bytes'],
            verification='Rehashed exact existing local archive against accepted Stage08 SOURCE final review; archive binary not included.',
            review_ref=reference(PREVIOUS_REVIEW))],
        selected_file_count=len(files), selected_total_bytes=total, exclusions=excluded,
        candidate_duplicate_evidence_included=False, application_imports=0, publisher_imports=0,
        packaging_performed=False, preparation_elapsed_ns=time.monotonic_ns()-started)
    selection_raw = canonical(selection)+b'\n'
    inventory = dict(schema='radik.stage08.exact_public_fields.v01', publisher_ref=publisher_ref,
        adapter_ref=reference(CBASE/'build_return.py'), selection_ref=reference(selection_path, selection_raw),
        entries=fields, exception_counts=[dict(field_name=key, count=counts[key]) for key in sorted(counts)],
        source_author_acceptance=False,
        independent_field_review_required=True, application_imports=0, publisher_imports=0,
        packaging_performed=False, elapsed_wall_ns=time.monotonic_ns()-started)
    # Re-read every selected file and the final basis before publishing either
    # preparation document. No application or publisher code is imported.
    for row in files:exact(row)
    exact(profile_ref); exact(reference(CBASE/'source_status.json', status_raw)); exact(budget_ref)
    selection_ref = write(selection_path, selection)
    inventory_ref = write(inventory_path, inventory)
    print(json.dumps(dict(selection_ref=selection_ref, public_field_inventory_ref=inventory_ref,
        selected_files=len(files), selected_bytes=total, public_fields=len(fields),
        elapsed_wall_ns=time.monotonic_ns()-started, packaging_performed=False), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
