"""Independently admitted SOURCE-only shared-command and fresh-authority control.

Only the two exact stdlib config modules execute. Application sources are parsed
as syntax; test handlers and authority-shaped records are explicitly synthetic.
No application import, child, model, AUTH, native Work, E, SAVE or publisher runs.
"""
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import types

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
BASE = PROJECT/'review/stage08_full_minimal_stand_passage'


def require(value, code):
    if not value:
        raise ValueError(code)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def exact(ref):
    path = Path(ref['path'])
    path = path if path.is_absolute() else PROJECT/path
    require(path.resolve(strict=True) == path and not path.is_symlink(), 'command_control_source_path')
    value = path.read_bytes()
    require(len(value) == ref['size_bytes'] and hashlib.sha256(value).hexdigest() == ref['sha256'],
        'command_control_source_changed')
    return path, value


def check(commands, regular):
    calls = []
    handlers = {name: (lambda action: lambda **parameters: calls.append((action, parameters)))(name)
        for name in commands.PARAMETERS}
    consent = 'a'*64
    exam = commands.Dispatcher(handlers, save_consent=consent)
    ordinary = commands.Dispatcher(handlers, save_consent=consent)
    inputs = commands.exam_inputs(save_consent=consent)
    for item in inputs:
        exam.dispatch(item)
    commands.verify_exam(exam)
    first = list(calls); calls.clear()
    for item in inputs:
        ordinary.dispatch(json.dumps(item))
    require(calls == first and ordinary.history == exam.history
        and all(ordinary.handlers[name] is exam.handlers[name] for name in handlers),
        'command_control_shared_handlers_and_parameters')
    reordered = commands.Dispatcher(handlers, save_consent=consent)
    reordered_inputs = list(inputs)
    peer, archive = (next(i for i, value in enumerate(inputs) if value['action'] == name)
        for name in ('peer-current', 'archive-label'))
    reordered_inputs[peer], reordered_inputs[archive] = reordered_inputs[archive], reordered_inputs[peer]
    for item in reordered_inputs:
        reordered.dispatch(json.dumps(item))
    negatives = []
    def refuse(label, callback, expected):
        before = len(calls)
        try:
            callback()
        except ValueError as error:
            require(error.args == (expected,), 'command_control_wrong_refusal')
            require(len(calls) == before, 'command_control_refusal_mutated')
            negatives.append(dict(case=label, reason=expected, handler_calls=0))
        else:
            raise ValueError('command_control_missing_refusal')
    refuse('exam_sequence_is_external', lambda: commands.verify_exam(reordered), 'stage08_exam_sequence_incomplete')
    fresh = commands.Dispatcher(handlers, save_consent=consent)
    refuse('prerequisite_before_mutation', lambda: fresh.dispatch(inputs[1]), 'stage08_command_prerequisite')
    refuse('unknown_field', lambda: fresh.dispatch(dict(inputs[0], authority=True)), 'stage08_command_shape')
    refuse('unadmitted_logical_source', lambda: fresh.dispatch(dict(action='create-primary',
        parameters={'sources':'unadmitted'})), 'stage08_command_parameters')
    fresh.dispatch(inputs[0])
    refuse('one_shot_mutation', lambda: fresh.dispatch(inputs[0]), 'stage08_command_already_completed')
    early = commands.Dispatcher(handlers, save_consent=consent)
    early.dispatch({'action':'exit', 'parameters':{}})
    refuse('early_exit_is_not_exam_completion', lambda: commands.verify_exam(early), 'stage08_exam_sequence_incomplete')

    objects, byte_sources = {}, {}
    def ref(path, value):
        data = raw(value)
        result = dict(path=path, sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
        objects[path] = (copy.deepcopy(value), result)
        return result
    def reader(reference):
        value, expected = objects[reference['path']]
        require(reference == expected, 'synthetic_reference_changed')
        return copy.deepcopy(value)
    compact = '12ab34cd56ef47898abc123456789abc'
    operation = '12ab34cd-56ef-4789-8abc-123456789abc'
    profile = ref('synthetic/profile.json', {'scope':'SYNTHETIC_NO_AUTHORITY'})
    ledger = ref('synthetic/accepted_ledger.json', {'attempts':[
        {'owner_operation_id':'historical', 'run_id':'historical'} for _ in range(60)]})
    accepted = ref('synthetic/accepted.json', dict(schema='radik.stage08.actual_acceptance.v01',
        status='ACCEPTED_FINITE_FULL_MINIMAL_STAND', reviewer=regular.REVIEWER, author='synthetic_author',
        FULL_MINIMAL_STAND=True, all_applicable_criteria_passed=True, profile_ref=profile,
        owner_operation_id='71a8e4d5-a6b2-478e-94b5-7d9c103f0821', final_console_ledger_ref=ledger))
    scope = dict(schema='radik.stage08.single_save_scope.v01', mode='OWNER_STAGE08_REGULAR',
        operation_id=compact, root_id='root:stage08:regular:'+compact,
        output_directory='workspace/stage08_'+compact+'/output', target='accepted_live_'+compact[:12]+'.txt',
        quota_directory='state/stage08_save_operations/'+compact, material_type='text/plain; charset=utf-8',
        max_bytes=262144, adapter_id='mock_adapter:radik_owned_output', validity_seconds=100,
        maximum_dispatch_attempts=1, overwrite=False, automatic_retry=False)
    scope_ref = ref('state/stage08_regular_scopes/'+compact+'.json', scope)
    catalog = dict(schema='radik.stage08.logical_input_catalog.v01', operation_id=compact)
    for name, fields in (('comparison', ('left', 'right', 'updated_left')),
            ('archive-desk', ('document',)), ('archive-shelf', ('document',))):
        catalog[name] = {}
        for field in fields:
            path = 'review/stage08_full_minimal_stand_passage/v01/regular_inputs/'+compact+'/'+name+'_'+field+'.txt'
            data = b'SYNTHETIC SOURCE-ONLY DOCUMENT\n'
            byte_sources[path] = data
            catalog[name][field] = dict(path=path, sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    for name in ('comparison', 'archive-desk'):
        catalog[name].update(goal='Synthetic bounded task.', criterion='Synthetic bounded condition.')
    catalog['rowan-support'] = dict(producer_input=dict(revisions=[dict(revision=i, document='Synthetic peer document.')
        for i in (1,2)]), recipient_input=dict(base_price=20, support_calls=2))
    catalog_ref = ref('state/stage08_regular_catalogs/'+compact+'.json', catalog)
    admission = dict(schema='radik.stage08.regular_admission.v01', status='READY_FOR_ONE_FINITE_REGULAR_OPERATION',
        session_mode='INTERACTIVE',
        source_preparation_executes_owner=False, automatic_retry=False, max_model_attempts=9,
        max_E=1, max_successful_SAVE=1, owner_operation_id=operation, run_id=compact[:12],
        issued_at=900, expires_at=2000, limits=dict(operation_seconds=100, native_seconds=80, model_seconds=60, cleanup_seconds=30),
        profile_ref=profile, actual_acceptance_ref=accepted, baseline_console_ledger_ref=ledger,
        baseline_console_count=60, workspace='workspace/stage08_'+compact,
        reservation='state/stage08_operations/'+compact+'.json', peer_directory='workspace/stage08_'+compact+'/peer',
        evidence_directory='review/stage08_full_minimal_stand_passage/v01/regular_actual/'+compact,
        terminal_directory='review/stage08_full_minimal_stand_passage/v01/regular_terminal_runs/'+compact,
        save_scope_ref=scope_ref, save_root_id=scope['root_id'], save_consent=scope_ref['sha256'], input_catalog_ref=catalog_ref)
    command_review = dict(schema='radik.stage08.regular_command_review.v01', reviewer=regular.REVIEWER,
        author='synthetic_author', status='STAGE08_REGULAR_COMMAND_SOURCE_READY', owner_operation_id=operation,
        profile_ref=profile, actual_acceptance_ref=accepted, owner_admission_binding_sha256=regular.digest(admission))
    admission['command_review_ref'] = ref('synthetic/regular_review.json', command_review)
    admission_ref = ref('state/stage08_regular_admissions/'+compact+'.json', admission)
    validate = lambda value=admission, now=1000: regular.validate(value, admission_ref,
        read_ref=reader, read_bytes=lambda name: byte_sources[name], now=now)
    binding = validate()
    require(binding['compact_id'] == compact and binding['session_mode'] == 'INTERACTIVE', 'command_control_fresh_gate')
    refuse('expired_regular_admission', lambda: validate(now=2000), 'stage08_regular_admission_expired')
    refuse('exam_admission_not_regular', lambda: validate(dict(admission, schema='radik.stage08.owner_admission.v01')),
        'stage08_regular_admission_required')
    refuse('draft_regular_admission', lambda: validate(dict(admission, status='DRAFT')),
        'stage08_regular_admission_required')
    refuse('exam_identity_not_fresh', lambda: validate(dict(admission,
        owner_operation_id='71a8e4d5-a6b2-478e-94b5-7d9c103f0821', run_id='71a8e4d5a6b2')), 'stage08_regular_fresh_identity')
    objects[accepted['path']][0]['FULL_MINIMAL_STAND'] = False
    refuse('actual_acceptance_required', lambda: validate(), 'stage08_regular_actual_acceptance_required')
    objects[accepted['path']][0]['FULL_MINIMAL_STAND'] = True
    objects[accepted['path']][0].pop('author')
    refuse('actual_acceptance_missing_author', lambda: validate(), 'stage08_regular_actual_acceptance_required')
    objects[accepted['path']][0]['author'] = 'synthetic_author'
    objects[admission['command_review_ref']['path']][0].pop('author')
    refuse('regular_review_missing_author', lambda: validate(), 'stage08_regular_independent_command_review')
    objects[admission['command_review_ref']['path']][0]['author'] = 'synthetic_author'
    objects[scope_ref['path']][0]['operation_id'] = regular.EXAM_ID
    refuse('exam_scope_cannot_be_reused', lambda: validate(), 'stage08_regular_fresh_SAVE_scope')
    objects[scope_ref['path']][0]['operation_id'] = compact
    byte_sources[next(iter(byte_sources))] += b'changed'
    refuse('raw_logical_source_changed', lambda: validate(), 'stage08_regular_logical_source_changed')
    return dict(status='PASS_SHARED_COMMANDS_AND_FRESH_REGULAR_AUTHORITY_CONTROL',
        test_handlers='SYNTHETIC_RECORDING_HANDLERS_NO_APPLICATION_CALLS',
        authority_records='SYNTHETIC_IN_MEMORY_SHAPES_NEVER_ISSUED',
        shared_action_count=len(inputs), exact_handler_identity=True, exact_parameters_equal=True,
        independent_peer_archive_order_accepted=True, early_exit_not_exam_completion=True,
        negative_controls=negatives, app_imports=0, AUTH_model_Work_E_SAVE_calls=0,
        owner_or_regular_operation_created=False, production_state_writes=False)


def main():
    started = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--grant', required=True); parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    grant_path = PROJECT/args.grant
    encoded = grant_path.read_bytes()
    require(hashlib.sha256(encoded).hexdigest() == args.sha256, 'command_control_grant_changed')
    grant = json.loads(encoded)
    require(grant.get('reviewer') == '/root/stage07_recovery_reviewer' and grant.get('author') != grant['reviewer']
        and grant.get('status') == 'SOURCE_ACCEPTED_FOR_SHARED_STAGE08_COMMAND_CONTROL'
        and grant.get('AUTH_model_Work_E_SAVE_owner_actual_allowed') is False,
        'command_control_independent_grant')
    sources = {name: exact(ref) for name, ref in grant['source_refs'].items()}
    reads = {str(grant_path), *(str(exact(ref)[0]) for ref in grant['read_refs'])}
    reads.update(str(path) for path, _ in sources.values())
    require(str(Path(__file__).resolve()) in reads, 'command_control_helper_pin')
    require(not any(name == 'app' or name.startswith(('app.', 'hedgehog.')) for name in sys.modules),
        'command_control_application_import_present')
    output = PROJECT/grant['evidence_directory']
    require(output.parent == BASE/'isolated' and output.name.startswith('COMMANDS_') and not output.exists(),
        'command_control_fresh_output')
    def audit(event, values):
        if event == 'open':
            path, mode, flags = values
            require(type(path) is not int, 'command_control_fd_open')
            path = Path(path).absolute()
            writing = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            require(path.resolve().is_relative_to(output) or not writing and str(path) in reads,
                'command_control_IO_scope')
        elif event == 'os.mkdir':
            require(Path(values[0]).resolve().is_relative_to(output), 'command_control_write_scope')
        elif event.startswith(('socket.', 'subprocess.')) or event in ('os.system', 'os.fork', 'os.exec', 'os.posix_spawn'):
            raise ValueError('command_control_execution_refused')
        elif event in ('os.remove', 'os.rmdir', 'os.rename', 'os.link', 'os.symlink', 'os.chmod', 'os.utime', 'os.truncate'):
            raise ValueError('command_control_mutation_refused')
    sys.addaudithook(audit)
    modules = {}
    for name in ('commands', 'regular'):
        path, source = sources[name]
        module = types.ModuleType('stage08_source_control_'+name); module.__file__ = str(path)
        exec(compile(source, str(path), 'exec'), module.__dict__)
        modules[name] = module
    for name in ('session', 'entry', 'launch', 'regular_terminal'):
        ast.parse(sources[name][1], filename=str(sources[name][0]))
    result = check(modules['commands'], modules['regular'])
    require(not any(name == 'app' or name.startswith(('app.', 'hedgehog.')) for name in sys.modules),
        'command_control_application_import_present')
    result.update(elapsed_ns=time.monotonic_ns()-started, source_refs=grant['source_refs'],
        static_application_sources_parsed=True, complete_interactive_session_executed=False)
    output.mkdir(mode=0o700)
    data = raw(result)+b'\n'
    with (output/'result.json').open('xb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(dict(status=result['status'], result_ref=dict(path=str((output/'result.json').relative_to(PROJECT)),
        sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data)))), flush=True)


if __name__ == '__main__':
    main()
