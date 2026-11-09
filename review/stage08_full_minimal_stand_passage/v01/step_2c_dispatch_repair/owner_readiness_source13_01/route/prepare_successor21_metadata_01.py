"""Prepare one Source48 successor21 data bundle; never execute the owner command.

Exact independent SOURCE/AUTH cards admit source only. Isolated and final runtime
readiness is reviewed separately. Historical signed material is copied unchanged.
"""
import argparse
import hashlib
import json
import os
import shlex
from pathlib import Path
import sys
import time

ROOT=Path('/Users/admin/Projects/RadiolariaRadik')
PREFIX='review/stage08_full_minimal_stand_passage'
CANDIDATE=PREFIX+'/candidate_checkout'
BASE=CANDIDATE+'/'+PREFIX+'/v01'
Q=ROOT/PREFIX/'v01/step_2c_dispatch_repair/owner_readiness_source13_01'
REVIEWER='/root/step2a_recovery_reviewer'
FINAL_REVIEWER='/root/step2a_recovery_reviewer'
FINAL_AUTHOR='/root'
OPERATION='ca402276-577f-4ec9-abff-7ebe0af3f4ca'
PREDECESSOR='c0dbc946-ae2d-4e21-94e1-06b422f15d0e'
SELECTED='radik-call:74f19cc2f0aa45628a40de309df82062'


def require(condition, code):
    if not condition:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def owned(relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(part not in ('', '.', '..', 'private', '.aws', '.codex', 'Arena')
            for part in relative.split('/')), 'hop7_metadata_path')
    path = ROOT
    for part in relative.split('/'):
        path /= part
        require(not path.is_symlink(), 'hop7_metadata_symlink')
    return path


def reference(path):
    raw = path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)), sha256=sha(raw), size_bytes=len(raw))


def exact(ref):
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}, 'hop7_metadata_reference')
    path = owned(ref['path']);raw = path.read_bytes()
    require(len(raw) == ref['size_bytes'] and sha(raw) == ref['sha256'], 'hop7_metadata_changed')
    return raw


def document(ref):
    return json.loads(exact(ref))


def baseline(inputs, name):
    relative = BASE + '/' + name
    ref = inputs['baseline_refs'][relative]
    require(ref['path'] == relative, 'hop7_metadata_baseline_reference')
    return document(ref)

class Staging:
    def __init__(self, inputs):
        self.inputs = inputs
        self.source = document(inputs['source_proposal_ref'])
        self.generation = self.source['source_generation']
        require(type(self.generation) is int and self.generation == 48
            and len(self.source['pins']) == 267, 'hop7_metadata_source_generation')
        self.generation_directory = Q / 'source48'
        self.source_review_name = 'source_review_step2b_' + str(self.generation) + '.json'
        self.auth_review_name = 'auth_source_review_step2b_' + str(self.generation) + '.json'
        self.folder = owned(inputs['output_directory'])
        require(self.folder == self.generation_directory / 'metadata_01', 'hop7_metadata_staging_scope')
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.writes = []
        self.created = {}
        self.created_targets = []

    def path(self, name):
        require(type(name) is str and '/' not in name and name.endswith('.json'), 'hop7_metadata_name')
        return self.folder / name

    def checked(self, name):
        ref = self.created.get(name, self.inputs.get('staged_input_refs', {}).get(name))
        require(type(ref) is dict and ref['path'] == str(self.path(name).relative_to(ROOT)),
            'hop7_metadata_stage_input_binding')
        exact(ref)
        return ref

    def read(self, name):
        return document(self.checked(name))

    def logical_ref(self, name, *, public=False):
        ref = self.checked(name)
        return dict(ref, path=(PREFIX + '/v01/' if public else BASE + '/') + name)

    def write_raw(self, name, raw, *, public=False):
        path = self.path(name)
        require(not path.exists() and not path.is_symlink(), 'hop7_metadata_output_used')
        with path.open('xb') as stream:
            self.created_targets.append(str(path.relative_to(ROOT)))
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        require(path.read_bytes() == raw, 'hop7_metadata_readback')
        self.created[name] = reference(path)
        row = dict(output_ref=self.created[name], logical_ref=self.logical_ref(name, public=public))
        self.writes.append(row)
        return row['logical_ref']

    def put(self, name, value, *, public=False):
        return self.write_raw(name, json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False).encode()+b'\n', public=public)

    def import_review(self, key, name, status):
        value = document(self.inputs[key])
        require(value.get('reviewer') == REVIEWER and value.get('author') != REVIEWER
            and value.get('status') == status
            and value.get('isolated_control_metadata_only') is not True
            and value.get('isolated_only') is not True
            and value.get('review_scope') == 'SOURCE_ONLY', 'hop7_metadata_independent_review')
        return self.write_raw(name, exact(self.inputs[key]))


def source(stage):
    inputs = stage.inputs;source = stage.source
    for name, pin in source['pins'].items():
        require(sha(owned(name).read_bytes()) == pin, 'hop7_metadata_source_pin')
    sr = stage.import_review('source_review_ref', stage.source_review_name, 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION')
    ar = stage.import_review('auth_source_review_ref', stage.auth_review_name, 'SOURCE_ACCEPTED_FOR_OWNER_AUTH_PREFLIGHT')
    ao = stage.import_review('auth_only_source_review_ref', 'auth_only_source_review_21.json', 'ACCEPTED_AUTH_ONLY_NO_EXAM')
    runtime = stage.read(stage.source_review_name);auth = stage.read(stage.auth_review_name)
    require(runtime['pins'] == runtime['code_pins'] == source['pins']
        and all(source['pins'].get(name) == pin for name, pin in auth['pins'].items()), 'hop7_metadata_source_reviews')
    sa = stage.put('source_admission_successor_21.json', dict(schema='radik.stage08.source_admission.v01',
        source_review_ref=sr, owner_execution_allowed=False, production_SAVE_allowed=False, status='SOURCE_ONLY', author='/root'))
    prior = baseline(stage.inputs, 'profile_manifest_successor_20.json')
    profile = dict(prior, pins=source['pins'], auth_pins=auth['pins'], auth_source_identity_sha256=sha(canonical(auth['pins'])),
        source_review_ref=sr, auth_source_review_ref=ar, source_admission_ref=sa, auth_only_review_ref=ao,
        refresh_policy_ref=stage.logical_ref('refresh_policy_successor_21.json'), native_files=source['native_files'],
        native_root=source['native_root'], source_inventory_ref=source['source_inventory_ref'],
        worker_manifest_ref=source['worker_manifest_ref'], historical_source_inventory_ref=source['historical_source_inventory_ref'],
        native_observer_type_inventory_ref=source['native_observer_type_inventory_ref'])
    stage.put('profile_manifest_successor_21.json', profile)


def admission(stage, rows, snapshots, ledger):
    compact = OPERATION.replace('-', '');old = PREDECESSOR.replace('-', '')
    prior = baseline(stage.inputs, 'owner_admission_successor_20.json')
    profile = stage.read('profile_manifest_successor_21.json')
    ack_ref = stage.logical_ref('console_ACK_proposal_21.json')
    ack_value = document(stage.inputs['ack_review_ref'])
    require(set(ack_value) == {'schema', 'scope', 'status', 'reviewer', 'author', 'proposal_sha256',
            'source_identity_sha256', 'auth_source_identity_sha256', 'entry_authorizes_model_or_effect'}
        and ack_value['schema'] == 'radik.stage08.console_continuation_review.v02'
        and ack_value['scope'] == 'SELECTED_LOCAL_UNKNOWN_AND_FRESH_STAGE08_OPERATION_ONLY'
        and ack_value['status'] == 'SOURCE_ACCEPTED_FOR_EXPLICIT_STAGE08_ACK_AND_NEW_FINITE_OPERATION'
        and ack_value['reviewer'] == REVIEWER and ack_value['author'] != REVIEWER
        and ack_value['proposal_sha256'] == ack_ref['sha256']
        and ack_value['source_identity_sha256'] == sha(canonical(profile['pins']))
        and ack_value['auth_source_identity_sha256'] == sha(canonical(profile['auth_pins']))
        and ack_value['entry_authorizes_model_or_effect'] is False, 'step2a_ACK_independent_exact_review')
    ack_review = stage.write_raw('console_ACK_review_21.json', exact(stage.inputs['ack_review_ref']))
    require(stage.read('console_ACK_review_21.json')['proposal_sha256'] == ack_ref['sha256'], 'hop7_metadata_ACK_review')
    guards = {item['path']:item for item in prior['preserved_guard_refs']}
    for row in rows:guards[row['snapshot_ref']['path']] = row['snapshot_ref']
    for relative in ('owner_admission_successor_20.json', 'profile_manifest_successor_20.json',
            'owner_command_review_successor_20.json', 'owner_return_review_successor_20.json'):
        item = stage.inputs['baseline_refs'][BASE + '/' + relative]
        exact(item);guards[item['path']] = item
    scope = stage.logical_ref('save_scope_successor_21.json', public=True)
    refresh = stage.logical_ref('refresh_policy_successor_21.json')
    output = dict(prior, owner_operation_id=OPERATION, run_id=compact[:12], status='CANDIDATE_AWAITING_FINAL_COMMAND_REVIEW',
        profile_ref=stage.logical_ref('profile_manifest_successor_21.json'), auth_only_review_ref=profile['auth_only_review_ref'],
        save_scope_ref=scope, save_consent=scope['sha256'], save_root_id='root:radik:stage08:' + compact,
        refresh_policy_ref=refresh, refresh_consent=refresh['sha256'], worker_manifest_ref=profile['worker_manifest_ref'],
        preserved_guard_refs=list(guards.values()), evidence_directory=PREFIX + '/v01/owner_actual/' + compact,
        terminal_directory=PREFIX + '/v01/owner_terminal_runs/' + compact, peer_directory='workspace/stage08_' + compact + '/peer',
        baseline_console_ledger_ref=snapshots['state/console_model_turns.json'], baseline_task_state_ref=snapshots['workspace/owner_documents/state/dynamic_tasks.json'],
        baseline_console_count=len(ledger['attempts']), baseline_unknown_count=sum(row['outcome'] == 'UNKNOWN' for row in ledger['attempts']),
        predecessor_operation_id=PREDECESSOR, predecessor_reservation_ref=reference(ROOT / 'state/stage08_operations' / (old + '.json')),
        predecessor_normal_closed_ref=reference(ROOT / 'state/normal_operations' / (old + '.json.closed')),
        predecessor_receipt_ref=reference(ROOT / PREFIX / 'v01/owner_terminal_runs' / old / 'receipt.json'),
        ack_mode='EXPLICIT_SELECTED_UNKNOWN_V02', ack_selected_attempt_id=SELECTED, ack_proposal_ref=ack_ref,
        ack_review_ref=ack_review, ack_consent=ack_ref['sha256'], ack_receipt_ref=None,
        command_review_ref=None, return_review_ref=None,
        conditions=['Explicit owner AUTH precedes selected UNKNOWN acknowledgement and any owner reservation.',
            'The exact durable acknowledgement may be verified on the same unused admission after interruption; it is never reapplied.',
            'All 83 prior rows, ten UNKNOWN, the complete seven-receipt ACK chain and closed successor20 remain immutable.',
            'This permits one fresh operation with at most nine role attempts, one E and one no-overwrite SAVE.',
            'ELAPSED_ONLY, current authority and the reviewed external wait policy remain effective.',
            'No live controller is restored from historical JSON; SOURCE controls do not constitute Stage08 actual acceptance.'])
    output.pop('ack_origin_owner_operation_id', None);output.pop('ack_origin_run_id', None)
    stage.put('owner_admission_candidate_21.json', output)


def preserved(inputs):
    for name, item in inputs['baseline_refs'].items():
        require(item['path'] == name and name.startswith(BASE + '/'), 'step2a_baseline_reference')
        exact(item)
    snapshot = document(inputs['actual_snapshot_ref'])
    require(snapshot['schema'] == 'radik.stage08.step2b.public_state_snapshot.v01'
        and type(inputs['public_snapshot_file_count']) is int and inputs['public_snapshot_file_count'] > 0
        and len(snapshot['files']) == inputs['public_snapshot_file_count'] and snapshot['old_state_restored'] is False,
        'step2a_actual_snapshot')
    rows = snapshot['files'];selected = {}
    for row in rows:
        require(exact(row['current_ref']) == exact(row['snapshot_ref']), 'step2a_protected_state_changed')
        require(row['current_ref']['path'] not in selected, 'step2a_snapshot_duplicate')
        selected[row['current_ref']['path']] = row['snapshot_ref']
    ledger = document(selected['state/console_model_turns.json'])
    tasks = document(selected['workspace/owner_documents/state/dynamic_tasks.json'])
    require(ledger['version'] == 'radik.console_turn_ledger.v05' and len(ledger['attempts']) == 83
        and sum(row['outcome'] == 'UNKNOWN' for row in ledger['attempts']) == 10
        and ledger['active_attempt_id'] == SELECTED and len(ledger['console_continuation_chain']) == 7
        and tasks['sequence'] == 154 and len(tasks['tasks']) == 27 and len(tasks['sources']) == 42
        and tasks['active_task_id'] is None, 'step2b_exact_actual83_state')
    compact = OPERATION.replace('-', '')
    for name in ('state/stage08_operations/' + compact + '.json',
            'state/stage08_refresh_operations/' + compact + '.json',
            'state/stage08_refresh_operations/' + compact, 'state/normal_operations/' + compact + '.json',
            'state/stage08_save_operations/' + compact, 'workspace/stage08_' + compact,
            PREFIX + '/v01/owner_terminal_runs/' + compact, PREFIX + '/v01/owner_actual/' + compact,
            'state/console_continuations/' + SELECTED.split(':')[1] + '.json'):
        path = owned(name)
        require(not path.exists() and not path.is_symlink(), 'step2a_production_successor_unused')
    return rows, selected, ledger, tasks


def scopes(stage):
    old = PREDECESSOR.replace('-', '');new = OPERATION.replace('-', '')
    refresh = baseline(stage.inputs, 'refresh_policy_successor_20.json')
    require(refresh['owner_operation_id'] == PREDECESSOR
        and refresh['ledger_path'] == 'state/stage08_refresh_operations/' + old + '.json'
        and refresh['maximum_refresh_attempts'] == 2 and refresh['maximum_refresh_seconds'] == 60
        and refresh['operation_seconds'] is None, 'step2a_prior_refresh_scope')
    stage.put('refresh_policy_successor_21.json', dict(refresh, owner_operation_id=OPERATION,
        ledger_path='state/stage08_refresh_operations/' + new + '.json'))
    save = baseline(stage.inputs, 'save_scope_successor_20.json')
    require(save['operation_id'] == old and save['root_id'] == 'root:radik:stage08:' + old
        and save['output_directory'] == 'workspace/stage08_' + old + '/output'
        and save['quota_directory'] == 'state/stage08_save_operations/' + old
        and save['target'] == 'accepted_live_' + old[:12] + '.txt'
        and save['maximum_dispatch_attempts'] == 1 and save['overwrite'] is False,
        'step2a_prior_SAVE_scope')
    stage.put('save_scope_successor_21.json', dict(save, operation_id=new,
        root_id='root:radik:stage08:' + new, output_directory='workspace/stage08_' + new + '/output',
        quota_directory='state/stage08_save_operations/' + new,
        target='accepted_live_' + new[:12] + '.txt'), public=True)


def ack(stage, snapshots, ledger):
    inputs = stage.inputs;source = stage.source
    original = document(inputs['historical_source47_preimages_ref'])
    require(original['source_generation'] == 47 and original['restored_over_live_state'] is False,
        'step2a_historical_preimage_scope')
    old_files = {row['current_ref']['path']: dict(path=row['sealed_ref']['path'],
        sha256=row['sealed_ref']['sha256']) for row in original['files']}
    old_profile = baseline(inputs, 'profile_manifest_successor_20.json')
    require(set(old_files) == set(old_profile['pins']) and all(old_files[name]['sha256'] == pin
        for name, pin in old_profile['pins'].items()), 'step2a_historical_source_exact')
    for row in original['files']:
        exact(row['sealed_ref'])
    for key in ('source_review_ref', 'auth_source_review_ref'):
        require(inputs['baseline_refs'].get(old_profile[key]['path']) == old_profile[key],
            'step2a_historical_review_input')
        exact(old_profile[key])
    files = {};sealed = Q / 'source48/sealed_source'
    require(not sealed.exists() and not sealed.is_symlink(), 'step2a_sealed_source_unused')
    for name, pin in source['pins'].items():
        raw = owned(name).read_bytes();require(sha(raw) == pin, 'step2a_current_source_changed')
        target = sealed / name;target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stage.created_targets.append(str(target.relative_to(ROOT)))
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        require(target.read_bytes() == raw, 'step2a_sealed_source_readback')
        files[name] = dict(path=str(target.relative_to(ROOT)), sha256=pin)
    old = PREDECESSOR.replace('-', '')
    transport = 'review/direct_plan_passage/transport_observations/1793810295703669000/'
    suffix = SELECTED.split(':')[1]
    names = [transport + 'result_' + suffix + '.json', transport + 'reserved_' + suffix + '.json',
        PREFIX + '/v01/owner_terminal_runs/' + old + '/receipt.json',
        'state/stage08_operations/' + old + '.json', 'state/normal_operations/' + old + '.json.closed']
    actual = {name: inputs['actual_refs'][name] for name in names}
    for name, item in actual.items():
        require(item['path'] == name, 'step2a_actual_reference_path');exact(item)
    historical_reviewer = document(inputs['baseline_refs'][old_profile['source_review_ref']['path']])['reviewer']
    require(historical_reviewer == document(inputs['baseline_refs'][old_profile['auth_source_review_ref']['path']])['reviewer'],
        'step2a_historical_reviewers_match')
    historical = dict(schema='radik.stage08.continuation_source_basis.v02', reviewer=historical_reviewer,
        profile_ref=inputs['baseline_refs'][BASE + '/profile_manifest_successor_20.json'],
        runtime_review_ref=old_profile['source_review_ref'], owner_review_ref=old_profile['auth_source_review_ref'],
        source_files=old_files)
    current = dict(schema='radik.stage08.continuation_source_basis.v02', reviewer=REVIEWER,
        profile_ref=stage.logical_ref('profile_manifest_successor_21.json'),
        runtime_review_ref=stage.logical_ref(stage.source_review_name),
        owner_review_ref=stage.logical_ref(stage.auth_review_name), source_files=files)
    allowance = dict(schema='radik.stage08.console_operation_allowance.v01', owner_operation_id=OPERATION,
        run_id=OPERATION.replace('-', '')[:12], profile_ref=current['profile_ref'], task_policy='FRESH_STAGE08_TASKS_ONLY',
        max_fresh_tasks=2, max_provider_reservations=9, native_work_provider_calls=0, native_E_provider_calls=0,
        automatic_retry=False)
    proposal = dict(schema='radik.console_local_continuation_proposal.v04',
        scope='SELECTED_LOCAL_UNKNOWN_AND_FRESH_STAGE08_OPERATION_ONLY', selected_attempt_id=SELECTED,
        before_ledger_ref=snapshots['state/console_model_turns.json'],
        before_task_state_ref=snapshots['workspace/owner_documents/state/dynamic_tasks.json'],
        baseline_count=83, baseline_unknown_count=10, transport_result_ref=actual[names[0]],
        transport_reserved_ref=actual[names[1]], owner_receipt_ref=actual[names[2]],
        owner_reservation_ref=actual[names[3]], normal_closed_ref=actual[names[4]],
        previous_receipt_refs=ledger['console_continuation_chain'],
        actual_evidence_pins={name:item['sha256'] for name, item in actual.items()},
        historical_source_basis=historical, source_basis=current,
        receipt_path='state/console_continuations/' + suffix + '.json', operation_allowance=allowance,
        automatic_retry=False, entry_authorizes_model_or_effect=False)
    stage.put('console_ACK_proposal_21.json', proposal)




INSTALL_NAMES = ('source_review_step2b_48.json', 'auth_source_review_step2b_48.json',
    'auth_only_source_review_21.json', 'source_admission_successor_21.json',
    'profile_manifest_successor_21.json', 'refresh_policy_successor_21.json',
    'save_scope_successor_21.json', 'console_ACK_proposal_21.json', 'console_ACK_review_21.json',
    'owner_return_review_successor_21.json', 'owner_command_review_successor_21.json',
    'owner_admission_successor_21.json')


def accepted_controls(stage):
    # This engineering gate admits exact data installation before a fresh final
    # isolated entry check. It does not claim a new full owner/dynamic run.
    review = document(stage.inputs['actual_acceptance_ref'])
    require(review.get('schema') == 'radik.stage08.step2b.owner_binding_install_review.v01'
        and review.get('status') == 'ACCEPTED_FOR_FINAL_ISOLATED_ENTRY'
        and review.get('reviewer') == FINAL_REVIEWER and review.get('author') != FINAL_REVIEWER
        and review.get('record_author') == FINAL_REVIEWER
        and review.get('source_proposal_ref') == stage.inputs['source_proposal_ref']
        and review.get('pins') == stage.source['pins'] and review.get('source_generation') == 48
        and review.get('admission_ref') == stage.logical_ref('owner_admission_successor_21.json')
        and all(review.get(key) is True for key in ('accepted_source13_algorithm_preserved',
            'current83_baseline_verified', 'historical_seven_ACK_chain_preserved',
            'affected_binding_source_reviewed', 'prior_controls_applicability_verified'))
        and review.get('final_isolated_entry_pending') is True
        and review.get('owner_actual_performed') is False and review.get('production_ACK_applied') is False
        and review.get('Stage08_accepted') is False, 'step2b_exact_binding_install_review_required')


def bind_return(stage):
    review = document(stage.inputs['return_review_ref'])
    require(review.get('schema') == 'radik.stage08.owner_return_review.v01'
        and review.get('operation_id') == OPERATION and review.get('approved_invocation_count') == 1
        and review.get('code_source_pins') == stage.source['pins'], 'hop7_final_RETURN_binding')
    target = stage.import_review('return_review_ref', 'owner_return_review_successor_21.json',
        'SOURCE_ACCEPTED_FOR_ONE_STAGE08_OWNER_RETURN')
    value = stage.read('owner_admission_candidate_21.json')
    require(value['owner_operation_id'] == OPERATION and value['command_review_ref'] is None
        and value['return_review_ref'] is None, 'hop7_final_admission_draft')
    stage.put('owner_admission_final_candidate_21.json', dict(value, return_review_ref=target,
        status='SOURCE_ADMITTED_FOR_EXPLICIT_OWNER_COMMAND'))


def bind_command(stage):
    review = document(stage.inputs['command_review_ref'])
    value = stage.read('owner_admission_final_candidate_21.json')
    binding = {key:item for key,item in value.items() if key != 'command_review_ref'}
    require(review.get('schema') == 'radik.stage08.owner_command_review.v02'
        and review.get('owner_operation_id') == OPERATION and 'operation_id' not in review
        and review.get('admission_path') == BASE + '/owner_admission_successor_21.json'
        and review.get('owner_admission_binding_sha256') == sha(canonical(binding))
        and value['command_review_ref'] is None, 'hop7_final_command_binding')
    profile = stage.read('profile_manifest_successor_21.json')
    for key in ('profile_ref', 'return_review_ref', 'save_scope_ref', 'save_consent',
            'refresh_policy_ref', 'refresh_consent', 'limits', 'max_model_attempts', 'max_E',
            'max_successful_SAVE', 'ack_mode', 'ack_receipt_ref', 'ack_proposal_ref', 'ack_review_ref',
            'ack_selected_attempt_id', 'ack_consent', 'baseline_task_state_ref',
            'predecessor_normal_closed_ref', 'baseline_unknown_count',
            'ack_origin_owner_operation_id', 'ack_origin_run_id'):
        require(review.get(key) == value.get(key), 'hop7_final_command_field_' + key)
    require(review.get('source_review_ref') == profile['source_review_ref']
        and review.get('auth_source_review_ref') == profile['auth_source_review_ref'],
        'hop7_final_command_source_reviews')
    require(review.get('automatic_retry') is False
        and review.get('AUTH_refresh_allowed') == dict(policy_ref=value['refresh_policy_ref'],
            maximum_refresh_attempts=2, maximum_refresh_seconds=60,
            within_existing_operation_deadline=False, operation_clock_mode='ELAPSED_ONLY',
            before_owner_reservation=True, shared_parent_child_allowance=True),
        'hop7_final_command_refresh_binding')
    target = stage.import_review('command_review_ref', 'owner_command_review_successor_21.json',
        'STAGE08_OWNER_COMMAND_SOURCE_READY')
    stage.put('owner_admission_successor_21.json', dict(value, command_review_ref=target))


def install_plan(stage):
    rows = [dict(source_ref=stage.checked(name), destination=BASE + '/' + name)
        for name in INSTALL_NAMES]
    rows.append(dict(source_ref=stage.checked('save_scope_successor_21.json'),
        destination=PREFIX + '/v01/save_scope_successor_21.json'))
    require(len({row['destination'] for row in rows}) == 13, 'hop7_final_install_set')
    admission = stage.read('owner_admission_successor_21.json')
    logical = {row['destination']:dict(row['source_ref'], path=row['destination']) for row in rows}
    for key in ('profile_ref', 'auth_only_review_ref', 'save_scope_ref', 'refresh_policy_ref',
            'ack_proposal_ref', 'ack_review_ref', 'command_review_ref', 'return_review_ref'):
        require(logical.get(admission[key]['path']) == admission[key], 'hop7_final_install_dependency_' + key)
    return rows


def current_source(stage):
    for relative, expected in stage.source['pins'].items():
        require(sha(owned(relative).read_bytes()) == expected, 'hop7_final_current_source_changed')


def install(stage):
    current_source(stage)
    rows = install_plan(stage)
    review = document(stage.inputs['install_review_ref'])
    require(review.get('schema') == 'radik.stage08.step2a.metadata_install_review.v01'
        and review.get('status') == 'APPROVED_EXACT_FINAL_METADATA_INSTALLATION'
        and review.get('reviewer') == FINAL_REVIEWER and review.get('author') != FINAL_REVIEWER
        and review.get('record_author') == FINAL_REVIEWER and review.get('rows') == rows
        and review.get('actual_acceptance_ref') == stage.inputs['actual_acceptance_ref']
        and review.get('source_proposal_ref') == stage.inputs['source_proposal_ref'],
        'hop7_final_install_independent_review')
    for row in rows:
        path = owned(row['destination'])
        require(not path.exists() and not path.is_symlink(), 'hop7_final_install_target_used')
        exact(row['source_ref'])
    stage.put('installation_start.json', dict(status='STARTED', rows=rows,
        review_ref=stage.inputs['install_review_ref'], production_execution=False))
    written = [];attempted = []
    try:
        for row in rows:
            path = owned(row['destination']);raw = exact(row['source_ref'])
            path.parent.mkdir(parents=True, exist_ok=True)
            attempt = dict(destination=row['destination'], created=False, readback_confirmed=False,
                expected_ref=dict(row['source_ref'], path=row['destination']))
            attempted.append(attempt)
            with path.open('xb') as stream:
                attempt['created'] = True
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
            require(path.read_bytes() == raw, 'hop7_final_install_readback')
            written.append(reference(path));attempt['readback_confirmed'] = True
        stage.put('installation_complete.json', dict(status='COMPLETE', installed_refs=written,
            production_execution=False, production_ACK_applied=False))
    except BaseException as error:
        partial = dict(status='FAILED_NO_AUTOMATIC_RETRY', installed_refs=written,
            attempted_targets=attempted, error_class=type(error).__name__, production_execution=False)
        try:
            stage.put('installation_partial.json', partial)
        except BaseException as diagnostic_error:
            # The reviewed outer runner retains stderr if the owned diagnostic
            # path cannot be written. Never replace the original write failure.
            partial['secondary_diagnostics'] = [dict(stage='PARTIAL_RECORD_WRITE',
                error_class=type(diagnostic_error).__name__)]
            partial['primary_failure_preserved'] = True
            try:
                print(json.dumps(partial, sort_keys=True), file=sys.stderr, flush=True)
            except BaseException:
                pass
        raise


def command_data(stage):
    current_source(stage)
    admission_ref = stage.logical_ref('owner_admission_successor_21.json')
    admission = stage.read('owner_admission_successor_21.json')
    python = str(ROOT / '.venv-plan/bin/python')
    auth = [python, '-I', '-S', '-B', str(ROOT / CANDIDATE / 'config/plan_auth_only.py'),
        '--review-sha256', admission['auth_only_review_ref']['sha256'], '--recover-auth',
        '--owner-admission', admission_ref['path'], '--owner-admission-sha256', admission_ref['sha256']]
    owner = [python, '-I', '-S', '-B', str(ROOT / BASE / 'owner_terminal.py'),
        '--admission', admission_ref['path'], '--sha256', admission_ref['sha256'],
        '--save-consent', admission['save_consent'], '--refresh-consent', admission['refresh_consent'],
        '--ack-unknown', SELECTED, '--ack-consent', admission['ack_consent']]
    stage.put('owner_command_data.json', dict(schema='radik.stage08.step2b.owner_command_data.v01',
        cwd=str(ROOT), auth_argv=auth, owner_argv=owner, shell_operator='&&',
        command='cd ' + shlex.quote(str(ROOT)) + ' && ' + shlex.join(auth) + ' && ' + shlex.join(owner),
        source_proposal_ref=stage.inputs['source_proposal_ref'], admission_ref=admission_ref,
        owner_command_executed=False, independent_final_readback_required=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', required=True);parser.add_argument('--sha256', required=True)
    parser.add_argument('--phase', choices=('prepare', 'admission', 'bind', 'install'), required=True)
    args = parser.parse_args();path = owned(args.inputs);raw = path.read_bytes()
    require(path.parent == Q / 'route' and sha(raw) == args.sha256, 'step2a_metadata_exact_inputs')
    inputs = json.loads(raw)
    require(inputs['schema'] == 'radik.stage08.step2b.metadata_inputs.v01'
        and inputs['phase'] == args.phase
        and inputs['author'] == (FINAL_AUTHOR if args.phase == 'install' else '/root')
        and inputs['production_actions_allowed'] is False, 'step2a_metadata_scope')
    rows, snapshots, ledger, tasks = preserved(inputs)
    started = time.monotonic_ns();cpu = time.process_time_ns();stage = Staging(inputs)
    try:
        if args.phase == 'prepare':
            scopes(stage);source(stage);ack(stage, snapshots, ledger)
        elif args.phase == 'admission':
            admission(stage, rows, snapshots, ledger)
        elif args.phase == 'bind':
            # SOURCE-only command/RETURN cards bind prospective bytes; no readiness or installation.
            current_source(stage);bind_return(stage);bind_command(stage)
            stage.put('installation_plan.json', dict(rows=install_plan(stage),
                owner_command_ready=False, production_metadata_installed=False))
        else:
            accepted_controls(stage);install(stage);command_data(stage)
        preserved(inputs)
        result = dict(schema='radik.stage08.step2b.metadata_result.v01', status='COMPLETE_DATA_ONLY',
            author=inputs['author'], phase=args.phase, source_generation=48,
            input_ref=reference(path), outputs=stage.writes, current_source_pins=stage.source['pins'],
            production_actions=False, owner_command_issued=False,
            production_metadata_installed=args.phase == 'install',
            final_handoff_requires_independent_post_install_readback=True,
            elapsed_ns=time.monotonic_ns()-started, cpu_ns=time.process_time_ns()-cpu)
        stage.put('metadata_' + args.phase + '_result.json', result)
        print(json.dumps(result, sort_keys=True))
    except BaseException as error:
        partial = dict(schema='radik.stage08.step2b.metadata_partial.v01', status='FAILED_NO_AUTOMATIC_RETRY',
            phase=args.phase, error_class=type(error).__name__, created_targets=stage.created_targets,
            verified_outputs=stage.writes, production_actions=False)
        partial_path = stage.folder / ('metadata_' + args.phase + '_partial.json')
        try:
            with partial_path.open('xb') as stream:
                stream.write(canonical(partial) + b'\n');stream.flush();os.fsync(stream.fileno())
        except BaseException as secondary:
            try:error.step2a_partial_persistence_error_class = type(secondary).__name__
            except BaseException:pass
            try:
                print(json.dumps(dict(primary_error_class=type(error).__name__,
                    secondary_persistence_error_class=type(secondary).__name__,
                    partial_progress=partial), sort_keys=True), file=sys.stderr)
            except BaseException:pass
        raise



if __name__ == '__main__':
    raise SystemExit(main())
