"""Read-only v06 genesis, policy and ordinary-history material joins.

Historical records describe performed work. None of these readers issues a live
operation, native Root/Host or model-dispatch permission. The session factory,
held owner lock, current source/grant checks and real transaction remain separate.
"""
import json
import os
import re
import stat
import time

from config import pilot_genesis as genesis, pilot_layout as layout, pilot_installation
from . import pilot_ledger, station_unknown, station_history_dispatch

require, canonical, digest = genesis.require, genesis.canonical, genesis.digest
LEDGER, TASKS = genesis.LEDGER, genesis.TASKS
ACTIVE = 'state/normal_session_active.json'
INDEX = 'state/normal_grant_index.json'
OPERATIONS = 'state/normal_operation_index.json'
MODES = {'HOME_COMPARISON_D1':1,'HOME_COMPARISON_T1':3,'COLD': 3, 'MEMORY_ONLY': 0, 'NATIVE_CONTINUE': 0, 'LOCAL_AFFINE_GROWTH_V01': 0, 'LOCAL_STATION_BALANCE_V01': 0,
    'CONNECTED_STATION_BALANCE_V01': 1, 'STATION_SHIFT_INVESTIGATION_V02': 3, 'GREEN_FILE_WORK_V01': 3, 'BANK_MERCHANT_FEE_PREVIEW_V02': 2}


def _json(project, name):
    raw = layout.read(project, name)
    value = json.loads(raw)
    require(raw == canonical(value), 'pilot_state_canonical_bytes')
    return raw, value


def reference(project, ref):
    require(type(ref) is dict and set(ref) in ({'path', 'sha256'}, {'path', 'sha256', 'size_bytes'})
            and pilot_ledger.is_hash(ref['sha256']), 'pilot_state_reference')
    raw, value = _json(project, ref['path'])
    require(digest(raw) == ref['sha256'] and ('size_bytes' not in ref or len(raw) == ref['size_bytes']),
            'pilot_state_reference_changed')
    return value


def directory(project, name, *, personal=False):
    """Enumerate a held owned directory, including unexpected partial writes."""
    try:
        with genesis._parent(project, name) as (parent, leaf):
            fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                observed = os.fstat(fd)
                require(stat.S_ISDIR(observed.st_mode) and observed.st_uid == os.getuid(),
                        'pilot_history_directory_owner')
                names = os.listdir(fd)
                require(personal or len(names) <= 4096, 'pilot_history_directory_bound')
                for item in names:
                    info = os.stat(item, dir_fd=fd, follow_symlinks=False)
                    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                            and info.st_uid == os.getuid(), 'pilot_history_file_origin')
                named = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                require((observed.st_dev, observed.st_ino) == (named.st_dev, named.st_ino),
                        'pilot_history_directory_changed')
                return station_history_dispatch.observed_directory(project,name,set(names))
            finally:
                os.close(fd)
    except FileNotFoundError:
        return station_history_dispatch.observed_directory(project,name,set())


def _close_head(ledger, count, active):
    require(type(count) is int and 0 <= count <= len(ledger['attempts']), 'pilot_history_close_count')
    rows = ledger['attempts'][:count]
    require(active is None or rows and rows[-1]['attempt_id'] == active
            and rows[-1]['outcome'] in ('PENDING', 'UNKNOWN'), 'pilot_history_close_active')
    value = dict(ledger, attempts=rows, active_attempt_id=active)
    return digest({k: v for k, v in value.items() if k != 'ledger_sha256'})


def basis(project, *, require_current=False):
    current = layout.current(project)
    require(current is not None, 'pilot_layout_required')
    build_id = current.build.identity
    genesis.build_facts(current.build)
    raw, material = _json(project, genesis.GENESIS)
    manifest_ref = json.loads(current.build.manifest_ref_bytes)
    selected_profile = dict(manifest_ref, path='runtime/' + manifest_ref['path'])
    builds = {build_id: dict(build_id=build_id, manifest_ref=selected_profile,
        source_identity_sha256=digest({'runtime/' + name: value
            for name, value in json.loads(current.build.manifest_bytes)['pins'].items()}))}
    policy_ref, policies = material['policy_ref'], {material['policy_ref']['path']: material['policy_ref']}
    decision_ref = None
    selections = {None: dict(build=builds[build_id], policy_ref=policy_ref, decision_ref=None,
        approved_at=material['created_at'], counted=0, next_counted=None, operation_count=0,
        operation_prefix_sha256=digest(dict(schema='radik.pilot_operation_index.v01',operations=[])),
        next_operation_count=None, next_approved_at=None)}
    if (current.data_root / pilot_installation.INDEX).exists():
        approved = pilot_installation.current(project, material)
        require(current.mode == 'MATERIAL_ADMIN' or approved['build']['build_id'] == build_id,
                'pilot_current_build_not_approved')
        build_id = approved['build']['build_id']
        builds, policies, policy_ref = approved['builds'], approved['policies'], approved['policy_ref']
        selected_profile = approved['build']['manifest_ref']
        decision_ref, selections = approved['last_decision_ref'], approved['selections']
    policy = reference(project, policy_ref)
    genesis.validate_policy(policy, installation_id=current.installation_id, build_id=material['initial_build_id'],
                            now=int(time.time()), require_current=require_current)
    return dict(layout=current, genesis_ref=genesis.reference(genesis.GENESIS, raw),
                genesis=material, policy_ref=policy_ref, policy=policy,
                builds=builds, policies=policies, profile_ref=selected_profile,
                installation_decision_ref=decision_ref, selections=selections,
                build_id=build_id, source_identity_sha256=builds[build_id]['source_identity_sha256'])


def settings():
    """The first pilot retains the existing fixed reviewed model/effort profile."""
    value = dict(schema='radik.pilot_model_settings.v01', model='gpt-6.1-sol', effort='high',
                 service_tier='default')
    return dict(value, settings_sha256=digest(value))


def _prefix(ledger, count):
    require(type(count) is int and 0 <= count <= len(ledger['attempts']), 'pilot_history_prefix')
    before = dict(ledger, attempts=ledger['attempts'][:count], active_attempt_id=None)
    before['ledger_sha256'] = digest({k: v for k, v in before.items() if k != 'ledger_sha256'})
    return before['ledger_sha256']


def input_scope(operation_id, session_limit=9, *, exhibition=False):
    """Finite factory output under installation consent; not an external grant."""
    return dict(schema='radik.exhibition.input_scope.v01' if exhibition else 'radik.local_preview.input_scope.v01',
        profile='LOCAL_INTERACTIVE_PREVIEW_V01', operation_id=operation_id.replace('-', ''),
        source_root='workspace/local_preview_materials', profiles=['compare', 'explain', 'verify'],
        max_sources=4, max_source_bytes=16384, max_goal_bytes=2048,
        max_criterion_bytes=2048, max_candidate_bytes=4096,
        maximum_model_attempts=session_limit, maximum_task_model_attempts=3,
        E_allowed=False, SAVE_allowed=False, automatic_retry=False,
        source_identity='PATH_AND_EXACT_UTF8_HASH_V01', submission_required=True)


def profile_reference(selected):
    return dict(selected['profile_ref'])


def operation_material(project, ref, ledger, selected):
    value = reference(project, ref)
    admitted_build = selected['builds'].get(value.get('build_id')) if type(value) is dict else None
    require(type(value) is dict and set(value) == {'schema', 'owner_operation_id', 'run_id',
            'genesis_ref', 'policy_ref', 'build_id', 'source_identity_sha256', 'settings_sha256',
            'ledger_head', 'counted', 'task_state_sha256', 'opened_at', 'max_model_attempts',
            'profile_ref', 'input_scope_ref', 'installation_decision_ref'}
            and value['schema'] == 'radik.normal_operation.v03'
            and type(value['owner_operation_id']) is str
            and re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', value['owner_operation_id'])
            and value['run_id'] == value['owner_operation_id'].replace('-', '')[:12]
            and ref['path'] == 'state/normal_operations/' + value['owner_operation_id'].replace('-', '') + '.json'
            and value['genesis_ref'] == selected['genesis_ref'] and admitted_build is not None
            and selected['policies'].get(value['policy_ref']['path']) == value['policy_ref']
            and value['source_identity_sha256'] == admitted_build['source_identity_sha256']
            and value['settings_sha256'] == settings()['settings_sha256']
            and value['profile_ref'] == admitted_build['manifest_ref']
            and value['ledger_head'] == _prefix(ledger, value['counted'])
            and pilot_ledger.is_hash(value['task_state_sha256'])
            and type(value['opened_at']) is int and value['opened_at'] >= selected['genesis']['created_at']
            and type(value['max_model_attempts']) is int,
            'pilot_operation_material')
    decision = value['installation_decision_ref']
    selected_head = selected['selections'].get(None if decision is None else decision.get('sha256'))
    require(selected_head is not None and selected_head['decision_ref'] == decision
        and value['build_id'] == selected_head['build']['build_id']
        and value['policy_ref'] == selected_head['policy_ref']
        and value['opened_at'] >= selected_head['approved_at']
        and (selected_head['next_approved_at'] is None or value['opened_at'] <= selected_head['next_approved_at'])
        and value['counted'] >= selected_head['counted'], 'pilot_operation_decision_head')
    policy = reference(project, value['policy_ref'])
    genesis.validate_policy(policy, installation_id=selected['layout'].installation_id,
        build_id=selected['genesis']['initial_build_id'], now=value['opened_at'], require_current=True)
    require(value['max_model_attempts'] == policy['max_session_attempts'], 'pilot_operation_session_policy')
    scope = input_scope(value['owner_operation_id'], policy['max_session_attempts'], exhibition=genesis.exhibition_policy(policy))
    name = 'state/stage08_preview_scopes/' + value['owner_operation_id'].replace('-', '') + '.json'
    require(value['input_scope_ref'] == genesis.reference(name, canonical(scope))
            and reference(project, value['input_scope_ref']) == scope,
            'pilot_operation_input_scope_changed')
    return value


def round_shape(binding):
    require(type(binding) is dict and set(binding) == {'task_id', 'round_id', 'profile',
            'task_spec_sha256', 'dependencies_sha256', 'max_attempts', 'normal_round_scope'}
            and type(binding['task_id']) is str and re.fullmatch('radik-task:[0-9a-f]{32}', binding['task_id'])
            and type(binding['round_id']) is str and re.fullmatch('task-round:[0-9a-f]{32}', binding['round_id'])
            and binding['profile'] in ('compare', 'explain', 'verify')
            and pilot_ledger.is_hash(binding['task_spec_sha256']) and pilot_ledger.is_hash(binding['dependencies_sha256']),
            'pilot_round_binding')
    proof = binding['normal_round_scope']
    require(type(proof) is dict and set(proof) == {'schema', 'grant_ref', 'operation_ref', 'mode',
            'owner_operation_id', 'run_id', 'history_ordinal'}
            and proof['schema'] == 'radik.normal_round_binding.v03' and proof['mode'] in MODES
            and type(binding['max_attempts']) is int and binding['max_attempts'] == MODES[proof['mode']]
            and type(proof['history_ordinal']) is int and proof['history_ordinal'] >= 1
            and proof['grant_ref']['path'] == 'state/normal_rounds/' + binding['round_id'].removeprefix('task-round:') + '.json',
            'pilot_round_proof')
    return proof


def round_material(project, binding, ledger, task_state, selected, *, before_begin=False,
                   historical_unstarted=False):
    proof = round_shape(binding)
    from . import route_pair_account as paired
    require((proof['mode'] in paired.MODES.values())==paired.enabled(selected['layout'].build),'comparison_scope')
    grant = reference(project, proof['grant_ref'])
    operation = operation_material(project, proof['operation_ref'], ledger, selected)
    require(type(grant) is dict and set(grant) == {'schema', 'operation_ref', 'owner_operation_id',
            'run_id', 'mode', 'round_binding', 'history_ordinal', 'before_history_sha256',
            'before_task_sequence', 'ledger_head', 'counted', 'settings_sha256', 'issued_at'}
            and grant['schema'] == 'radik.normal_round_grant.v03'
            and grant['round_binding'] == {k: v for k, v in binding.items() if k != 'normal_round_scope'}
            and all(grant[key] == proof[key] for key in
                    ('operation_ref', 'owner_operation_id', 'run_id', 'mode', 'history_ordinal'))
            and all(operation[key] == proof[key] for key in ('owner_operation_id', 'run_id'))
            and grant['counted'] >= operation['counted']
            and grant['ledger_head'] == _prefix(ledger, grant['counted'])
            and grant['settings_sha256'] == operation['settings_sha256']
            and pilot_ledger.is_hash(grant['before_history_sha256'])
            and type(grant['before_task_sequence']) is int and grant['before_task_sequence'] >= 0
            and type(grant['issued_at']) is int and grant['issued_at'] >= operation['opened_at'],
            'pilot_round_grant_material')
    task = task_state['tasks'][binding['task_id']]
    require(digest(task['spec']) == binding['task_spec_sha256'], 'pilot_round_task_changed')
    require((proof['mode']=='BANK_MERCHANT_FEE_PREVIEW_V02')==(task['spec']['topic']=='bank_merchant_fee_preview_v02'),'bank_history_mode')
    require((proof['mode']=='LOCAL_AFFINE_GROWTH_V01')==(task['spec']['topic']=='local_affine_growth'),
        'pilot_growth_round_profile')
    require((proof['mode']=='GREEN_FILE_WORK_V01')==(task['spec']['topic']=='green_file_investigation_v01'),
            'green_file_round_profile')
    from .pilot_station_evidence import STATION_MODES
    require(STATION_MODES.get(proof['mode']) ==
        (task['spec']['topic'] if task['spec']['topic'] in STATION_MODES.values() else None),
        'station_round_profile')
    starts = [event for event in task['history'] if event['kind'] == 'ROUND_STARTED']
    if historical_unstarted:
        require(not any(event.get('operation_round') == binding for event in starts)
                and task_state['sequence'] >= grant['before_task_sequence']
                and digest([event for event in task['history'] if event['sequence'] <= grant['before_task_sequence']])
                    == grant['before_history_sha256']
                and sum(event['sequence'] <= grant['before_task_sequence'] for event in starts) + 1
                    == proof['history_ordinal'], 'pilot_round_unstarted_history')
    elif before_begin:
        require(len(starts) + 1 == proof['history_ordinal']
                and digest(task['history']) == grant['before_history_sha256']
                and task_state['sequence'] == grant['before_task_sequence'], 'pilot_round_before_begin')
    else:
        matches = [event for event in starts if event.get('operation_round') == binding]
        require(len(matches) == 1 and starts.index(matches[0]) + 1 == proof['history_ordinal']
                and matches[0]['sequence'] == grant['before_task_sequence'] + 1
                and digest([event for event in task['history'] if event['sequence'] < matches[0]['sequence']])
                    == grant['before_history_sha256'], 'pilot_round_history_changed')
    return grant


def terminal_round(task_state, binding):
    history = task_state['tasks'][binding['task_id']]['history']
    starts = [event['sequence'] for event in history if event.get('operation_round') == binding]
    if len(starts) != 1:
        return False
    begin = starts[0]
    next_start = min((event['sequence'] for event in history
        if event['kind'] == 'ROUND_STARTED' and event['sequence'] > begin), default=None)
    return any(event['kind'] in ('ROUND_ACCEPTED', 'ROUND_STOPPED_WITHOUT_RETRY',
        'PROCESS_RESTART_INTERRUPTED', 'ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE')
        and event['sequence'] > begin and (next_start is None or event['sequence'] < next_start)
        for event in history)


def validate_memory_result(project, task_state, task_id, accepted):
    """Fresh exact reads retain the original complete predicate/refusal order."""
    task=task_state['tasks'][task_id]
    require(type(accepted)is dict and accepted.get('task_id')==task_id
        and accepted.get('task')==task['spec'],'pilot_memory_result_task')
    origin=accepted.get('semantic_pipeline',{}).get('memory_origin')
    require(type(origin)is dict and type(origin.get('selection_origin'))is dict,'pilot_memory_result_origin_required')
    from config.native_profile_loader import ensure_pilot_data_native
    ensure_pilot_data_native(project)
    from . import memory, dynamic_native
    sources={}
    for descriptor in accepted['sources']:
        body=layout.read(project,'workspace/owner_documents/input/'+task_state['sources'][descriptor['source_ref']]['filename'])
        require(digest(body)==descriptor['sha256'],'pilot_memory_result_source_bytes')
        accepted['actual_work']['material_context']['source_observed_at'][descriptor['source_ref']]
        body.decode('utf-8')
        sources[descriptor['source_ref']]=body
    parts=_memory_result_prefix(task_state,task_id,accepted,sources)
    raw=layout.read(project,'workspace/owner_documents/output/'+parts[-1]['filename'])
    return _memory_result_lineage(task_state,task_id,accepted,parts,raw)


def validate_memory_result_material(task_state, task_id, accepted, source_bodies, prior_raw):
    """Pure full DATA proof over checked held bytes, never current permission."""
    return _memory_result_lineage(task_state,task_id,accepted,
        _memory_result_prefix(task_state,task_id,accepted,source_bodies),prior_raw)


def _memory_result_prefix(task_state, task_id, accepted, source_bodies):
    """Pure complete historical DATA proof; raw witnesses confer no permission."""
    from .task_spec import TaskSpec, meaning_key
    task = task_state['tasks'][task_id]
    require(type(accepted) is dict and accepted.get('task_id') == task_id
        and accepted.get('task') == task['spec'], 'pilot_memory_result_task')
    origin = accepted.get('semantic_pipeline', {}).get('memory_origin')
    require(type(origin) is dict and type(origin.get('selection_origin')) is dict,
        'pilot_memory_result_origin_required')
    # Keep the complete existing Work/Root/material/time validator. Lineage
    # alone is not acceptance, and historical replay creates no permission.
    from .memory import validate_memory_origin
    from .dynamic_native import validate_persisted_dynamic_result
    sources = []
    for descriptor in accepted['sources']:
        registry = task_state['sources'][descriptor['source_ref']]
        body = source_bodies[descriptor['source_ref']]
        require(digest(body) == descriptor['sha256'], 'pilot_memory_result_source_bytes')
        observed = accepted['actual_work']['material_context']['source_observed_at'][descriptor['source_ref']]
        sources.append(dict(descriptor, text=body.decode('utf-8'), observed_at=observed))
    require(validate_persisted_dynamic_result(accepted, sources) == accepted,
        'pilot_memory_complete_result_validation')
    checked = validate_memory_origin(origin['selection_origin'])
    prior_id = origin.get('prior_task_id')
    require(prior_id != task_id and prior_id in task_state['tasks'], 'pilot_memory_prior_task')
    prior_task = task_state['tasks'][prior_id]
    refs = [ref for ref in prior_task['results'] if ref['result_id'] == origin.get('result_id')]
    require(len(refs) == 1, 'pilot_memory_prior_result')
    ref = refs[0]
    return task, origin, checked, prior_id, prior_task, ref


def _memory_result_lineage(task_state, task_id, accepted, parts, prior_raw):
    from .task_spec import TaskSpec, meaning_key
    task, origin, checked, prior_id, prior_task, ref = parts
    raw, prior = prior_raw, json.loads(prior_raw)
    require(raw == canonical(prior), 'pilot_state_canonical_bytes')
    require(digest(raw) == ref['sha256'] and prior.get('task_id') == prior_id
        and prior.get('task') == prior_task['spec'] and prior.get('result_id') == ref['result_id'],
        'pilot_memory_prior_result_bytes')
    require(all(origin.get(k) == checked[v] for k, v in (
        ('record_id', 'record_id'), ('payload_sha256', 'payload_sha256'), ('descent_id', 'descent_id'),
        ('root_decision_id', 'descent_root_decision_id'), ('result_id', 'result_id'),
        ('accepted_at', 'historical_accepted_at'), ('historical_valid_to', 'historical_valid_to')))
        and checked['result_sha256'] == prior['result_sha256']
        and checked['candidate_sha256'] == digest(prior['proposal'])
        and checked['source_scope_sha256'] == digest(prior['sources'])
        and origin['meaning_key'] == meaning_key(TaskSpec.from_plain(task['spec']), accepted['sources'])
        == meaning_key(TaskSpec.from_plain(prior_task['spec']), prior['sources'])
        and accepted['business'] == prior['business']
        and accepted['accepted_at'] == origin['accepted_at'] == prior['accepted_at'] == ref['accepted_at']
        and accepted['valid_to'] <= origin['valid_to'] <= checked['record_clocks']['valid_to']
        and origin['valid_to'] <= prior['valid_to'] == ref['valid_to']
        and accepted['root']['result']['decision_id'] != prior['root']['result']['decision_id'],
        'pilot_memory_result_lineage_changed')
    return checked


def validate_history(project, ledger, task_state, selected):
    """No legacy prefix, ACK, synthetic attempt or borrowed exam prerequisite."""
    from .pilot_station_evidence import STATION_MODES
    # Share genuine TaskStore predicates without invoking its constructor,
    # recovery, interrupt handling, mkdir or write branches.
    from .task_store import _validate_task_rows, _validate_task_selection
    _validate_task_rows(task_state, genesis.task_store_version(selected['policy']))
    _validate_task_selection(task_state)
    from config import pilot_reconciliation
    administrative = pilot_reconciliation.history_material(project,ledger,task_state,selected)
    station_history_dispatch.observed_admin(administrative)
    for approved in selected['selections'].values():
        if approved['decision_ref'] is not None:
            count=approved['counted']
            heads={_prefix(ledger,count)}
            # A reviewed upgrade may have been signed after an exhibition operation
            # closed UNKNOWN, before the owner separately disposed of its local slot.
            if count and ledger['attempts'][count-1]['outcome']=='UNKNOWN':
                heads.add(_close_head(ledger,count,ledger['attempts'][count-1]['attempt_id']))
            require(approved['ledger_head'] in heads,
                    'pilot_history_decision_preimage')
    started, sequences = {}, set()
    for task_id, task in task_state['tasks'].items():
        previous_sequence = 0
        pending_round, accepted_count = None, 0
        for event in task['history']:
            require(type(event) is dict and {'sequence', 'at', 'kind'} <= set(event)
                <= {'sequence', 'at', 'kind', 'operation_round'}
                and type(event['sequence']) is int
                and previous_sequence < event['sequence'] <= task_state['sequence']
                and event['sequence'] not in sequences and type(event['at']) is int
                and event['at'] >= 0 and type(event['kind']) is str,
                'pilot_history_task_event')
            previous_sequence = event['sequence']
            sequences.add(previous_sequence)
            if event['kind'] == 'ROUND_STARTED':
                require('operation_round' in event and pending_round is None,
                        'pilot_history_unbound_or_overlapping_start')
                pending_round = event['operation_round']
            elif event['kind'] in ('ROUND_ACCEPTED', 'ROUND_STOPPED_WITHOUT_RETRY',
                    'PROCESS_RESTART_INTERRUPTED', 'ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE'):
                require(pending_round is not None, 'pilot_history_terminal_without_bound_start')
                if event['kind'] in ('ROUND_ACCEPTED', 'ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE'):
                    accepted_count += 1
                pending_round = None
            if 'operation_round' not in event:
                continue
            binding = event['operation_round']
            require(event['kind'] == 'ROUND_STARTED' and binding['task_id'] == task_id
                    and binding['round_id'] not in started, 'pilot_history_round_event')
            round_material(project, binding, ledger, task_state, selected)
            started[binding['round_id']] = binding
        require(accepted_count == len(task['results'])
            and (pending_round is None or task_state['active_task_id'] == task_id
                and task['status'] == 'RUNNING'), 'pilot_history_result_or_active_round')
    first = {}
    for index, row in enumerate(ledger['attempts']):
        binding = row['round_binding']
        rid = binding['round_id']
        require(started.get(rid) == binding, 'pilot_history_request_without_task_start')
        grant = reference(project, binding['normal_round_scope']['grant_ref'])
        proof = binding['normal_round_scope']
        operation = operation_material(project, proof['operation_ref'], ledger, selected)
        policy = reference(project, operation['policy_ref'])
        decision = operation['installation_decision_ref']
        window = selected['selections'][None if decision is None else decision['sha256']]
        require(row['owner_operation_id'] == proof['owner_operation_id'] and row['run_id'] == proof['run_id']
                and first.setdefault(rid, index) == grant['counted']
                and row['settings_sha256'] == grant['settings_sha256'], 'pilot_history_request_binding')
        require(operation['counted'] <= index < operation['counted'] + operation['max_model_attempts'],
                'pilot_history_session_allowance')
        require((genesis.personal_policy(policy) or index < policy['max_cumulative_attempts'])
            and policy['approved_at'] <= operation['opened_at'] <= row['started_at']
            and (genesis.personal_policy(policy) or row['started_at'] < policy['expires_at'])
            and (window['next_approved_at'] is None or row['started_at'] <= window['next_approved_at'])
            and (window['next_counted'] is None or index < window['next_counted']),
            'pilot_history_request_policy_interval')
    for binding in started.values():
        row = task_state['tasks'][binding['task_id']]
        beginning = next(event for event in row['history'] if event.get('operation_round') == binding)
        # A later task round must not make an earlier failed round look accepted.
        subsequent = [event['sequence'] for event in row['history']
            if event['kind'] == 'ROUND_STARTED' and event['sequence'] > beginning['sequence']]
        end = min(subsequent) if subsequent else None
        accepted = any(event['kind'] == 'ROUND_ACCEPTED' and event['sequence'] > beginning['sequence']
            and (end is None or event['sequence'] < end) for event in row['history'])
        if accepted:
            requests = [request for request in ledger['attempts']
                if request['round_binding']['round_id'] == binding['round_id']]
            bank_round=binding['normal_round_scope']['mode']=='BANK_MERCHANT_FEE_PREVIEW_V02'
            require((1<=len(requests)<=binding['max_attempts'] if bank_round else len(requests)==binding['max_attempts'])
                    and all(request['outcome'] == 'COMPLETED' for request in requests),
                    'pilot_history_accepted_without_completed_requests')
            mode=binding['normal_round_scope']['mode']
            if mode in ('HOME_COMPARISON_D1','HOME_COMPARISON_T1','MEMORY_ONLY','LOCAL_AFFINE_GROWTH_V01','GREEN_FILE_WORK_V01','BANK_MERCHANT_FEE_PREVIEW_V02',*STATION_MODES):
                terminal_sequence = next(event['sequence'] for event in row['history']
                    if event['kind'] == 'ROUND_ACCEPTED' and event['sequence'] > beginning['sequence']
                    and (end is None or event['sequence'] < end))
                result_index = sum(event['kind'] in ('ROUND_ACCEPTED', 'ACCEPTED_RESULT_RETAINED_WITH_LATE_FAILURE')
                    and event['sequence'] < terminal_sequence for event in row['history'])
                ref = row['results'][result_index]
                raw, result = _json(project, 'workspace/owner_documents/output/' + ref['filename'])
                require(digest(raw) == ref['sha256'], 'pilot_memory_registered_result_bytes')
                if mode in ('HOME_COMPARISON_D1','HOME_COMPARISON_T1'):
                    from .route_pair_result import verify
                    verify(result,binding,requests)
                elif mode=='MEMORY_ONLY':
                    validate_memory_result(project, task_state, binding['task_id'], result)
                elif bank_round:
                    from config.native_profile_loader import ensure_pilot_data_native
                    ensure_pilot_data_native(project)
                    from .bank_tariff_case import validate_result
                    validate_result(result,read=lambda name:layout.read(project,name),tasks=task_state['tasks'],
                                    binding=binding,ledger=ledger)
                elif mode=='GREEN_FILE_WORK_V01':
                    from config.native_profile_loader import ensure_pilot_data_native
                    ensure_pilot_data_native(project)
                    from .green_file_case import validate_result
                    validate_result(result, read=lambda name:layout.read(project,name),
                                    tasks=task_state['tasks'], binding=binding, ledger=ledger)
                else:
                    if mode in STATION_MODES:
                        from config.native_profile_loader import ensure_pilot_data_native
                        ensure_pilot_data_native(project)
                        from .pilot_station_evidence import validate_result
                    else:
                        from .pilot_growth_evidence import validate_result
                    from config import pilot_layout
                    options = {'attempts': requests} if mode in STATION_MODES else {}
                    validate_result(result,task_id=binding['task_id'],read=lambda name:pilot_layout.read(project,name),
                        task=row,round_binding=binding,**options)
    path = selected['layout'].data_root / INDEX
    if not station_history_dispatch.present(path):
        require(not started and not ledger['attempts'], 'pilot_history_grant_index_missing')
        registry = dict(schema='radik.normal_grant_index.v02', grants=[])
    else:
        _raw, registry = _json(project, INDEX)
    require(type(registry) is dict and set(registry) == {'schema', 'grants'}
            and registry['schema'] == 'radik.normal_grant_index.v02'
            and type(registry['grants']) is list and (genesis.personal_policy(selected['policy']) or len(registry['grants']) <= 1024)
            and len({ref['path'] for ref in registry['grants']}) == len(registry['grants']),
            'pilot_history_grant_index')
    registered = {ref['path']: ref for ref in registry['grants']}
    actual = directory(project, 'state/normal_rounds', personal=genesis.personal_policy(selected['policy']))
    round_bases = {name.rsplit('/', 1)[-1] for name in registered}
    require(round_bases
            == {name for name in actual if name.endswith('.json')}
            and all(name in round_bases or name.endswith('.closed')
                and name.removesuffix('.closed') in round_bases for name in actual),
            'pilot_history_grant_directory_incomplete')
    require(all(registered.get(binding['normal_round_scope']['grant_ref']['path'])
                == binding['normal_round_scope']['grant_ref'] for binding in started.values()),
            'pilot_history_unregistered_round')
    active_path = selected['layout'].data_root / ACTIVE
    active = _json(project, ACTIVE)[1] if station_history_dispatch.present(active_path) else None
    for ref in registry['grants']:
        value = reference(project, ref)
        require(value.get('schema') == 'radik.normal_round_grant.v03'
                and ref['path'] == 'state/normal_rounds/' + value['round_binding']['round_id'].removeprefix('task-round:') + '.json',
                'pilot_history_foreign_grant')
        binding = value['round_binding']
        rid = binding['round_id']
        proof = dict(schema='radik.normal_round_binding.v03', grant_ref=ref,
            operation_ref=value['operation_ref'], mode=value['mode'],
            owner_operation_id=value['owner_operation_id'], run_id=value['run_id'],
            history_ordinal=value['history_ordinal'])
        reconstructed = dict(binding, normal_round_scope=proof)
        if rid in started:
            require(started[rid] == reconstructed, 'pilot_history_index_binding_changed')
        else:
            # This is historical grant material, not resurrection of an unused
            # permission. A producer crash or an uncommitted current slot must
            # be reconciled by the live session/close owner before another use.
            round_material(project, reconstructed, ledger, task_state, selected, historical_unstarted=True)
            require(not any(request['round_binding']['round_id'] == rid for request in ledger['attempts']),
                    'pilot_history_unstarted_request')
        close_name = ref['path'] + '.closed'
        if close_name.rsplit('/', 1)[-1] in actual:
            _close_raw, closed = _json(project, close_name)
            administrative_close = closed.get('schema') == pilot_reconciliation.ROUND_CLOSE
            if administrative_close:
                require(administrative is not None and closed == administrative['round_close'],
                    'pilot_history_administrative_round_close')
            aborted = closed.get('schema') == 'radik.normal_round_abort.v02'
            fields = {'schema', 'grant_ref', 'final_head', 'counted', 'active_attempt_id', 'automatic_retry'}
            require(set(closed) == fields | ({'disposition'} if aborted else {'administrative_decision_ref'} if administrative_close else set())
                and closed['schema'] in ('radik.normal_round_abort.v02', 'radik.normal_round_close.v02',pilot_reconciliation.ROUND_CLOSE)
                and closed['grant_ref'] == ref and closed['automatic_retry'] is False
                and value['counted'] <= closed['counted']
                and closed['final_head'] == _close_head(ledger, closed['counted'], closed['active_attempt_id']),
                'pilot_history_round_close')
            requests = [request for request in ledger['attempts']
                if request['round_binding']['round_id'] == rid]
            require((not aborted or closed['disposition'] == 'ABORTED_BEFORE_START'
                    and rid not in started and not requests)
                and closed['counted'] == value['counted'] + len(requests)
                and all(index < closed['counted'] for index, request in enumerate(ledger['attempts'])
                    if request['round_binding']['round_id'] == rid), 'pilot_history_round_close_requests')
            if not aborted:
                require(rid in started, 'pilot_history_closed_round_not_started')
                require(terminal_round(task_state, reconstructed),
                        'pilot_history_round_close_before_terminal_task')
        else:
            require(type(active) is dict and active.get('round_ref') == ref,
                    'pilot_history_unclosed_inactive_round')
    validate_operations(project, ledger, selected, registry, active)
    return started


def validate_operations(project, ledger, selected, registry, active):
    """Exact directory/index closure; historical records issue no live rights."""
    from config import pilot_reconciliation
    names = directory(project, 'state/normal_operations', personal=genesis.personal_policy(selected['policy']))
    input_names = directory(project, 'state/stage08_preview_scopes', personal=genesis.personal_policy(selected['policy']))
    path = selected['layout'].data_root / OPERATIONS
    if station_history_dispatch.present(path):
        _raw, index = _json(project, OPERATIONS)
    else:
        require(not names and not input_names and not registry['grants'] and not ledger['attempts'] and active is None,
                'pilot_history_operation_index_missing')
        index = dict(schema='radik.pilot_operation_index.v01',operations=[])
        _operation_prefixes(selected,index)
        return index
    require(type(index) is dict and set(index) == {'schema', 'operations'}
        and index['schema'] == 'radik.pilot_operation_index.v01'
        and type(index['operations']) is list and (genesis.personal_policy(selected['policy']) or len(index['operations']) <= 1024),
        'pilot_history_operation_index')
    refs = index['operations']
    _operation_prefixes(selected,index)
    bases = {ref['path'].rsplit('/', 1)[-1] for ref in refs}
    require(len({ref['path'] for ref in refs}) == len(refs)
        and bases
            == {name for name in names if name.endswith('.json')}
        and all(name in bases or name.endswith('.started') and name.removesuffix('.started') in bases
            or name.endswith('.closed') and name.removesuffix('.closed') in bases for name in names),
        'pilot_history_operation_directory_incomplete')
    require(input_names == bases, 'pilot_history_input_scope_directory_incomplete')
    registered = {ref['path']: ref for ref in refs}
    for ref in registry['grants']:
        grant = reference(project, ref)
        require(registered.get(grant['operation_ref']['path']) == grant['operation_ref'],
                'pilot_history_round_operation_unregistered')
    previous_count = 0
    for ordinal, ref in enumerate(refs):
        operation = operation_material(project, ref, ledger, selected)
        decision = operation['installation_decision_ref']
        window = selected['selections'][None if decision is None else decision['sha256']]
        require(ordinal >= window['operation_count']
            and (window['next_operation_count'] is None or ordinal < window['next_operation_count']),
            'pilot_history_operation_decision_membership')
        require(operation['counted'] == previous_count, 'pilot_history_operation_predecessor')
        used = [row for row in ledger['attempts'] if row['owner_operation_id'] == operation['owner_operation_id']]
        start_name, close_name = ref['path'] + '.started', ref['path'] + '.closed'
        if start_name.rsplit('/', 1)[-1] in names:
            _raw, claim = _json(project, start_name)
            require(type(claim) is dict and set(claim) == {'schema', 'operation_ref', 'child_pid', 'automatic_retry'}
                and claim['schema'] == 'radik.pilot_child_claim.v01' and claim['operation_ref'] == ref
                and type(claim['child_pid']) is int and claim['child_pid'] > 0
                and claim['automatic_retry'] is False, 'pilot_history_child_claim')
        else:
            require(not used and not any(reference(project, grant)['operation_ref'] == ref
                for grant in registry['grants']), 'pilot_history_work_without_child_claim')
        if close_name.rsplit('/', 1)[-1] in names:
            _raw, closed = _json(project, close_name)
            administrative_close = closed.get('schema') == pilot_reconciliation.OP_CLOSE
            if administrative_close:
                _task_raw, current_tasks = _json(project,TASKS)
                administrative = pilot_reconciliation.history_material(project,ledger,current_tasks,selected)
                require(administrative is not None and closed == administrative['operation_close']
                    and closed['disposition']=='FAILED_OR_UNKNOWN', 'pilot_history_administrative_operation_close')
            require(type(closed) is dict and set(closed) == ({'administrative_decision_ref'} if administrative_close else set()) | {'schema', 'operation_ref', 'disposition',
                'final_head', 'counted', 'active_attempt_id', 'automatic_retry'}
                and closed['schema'] in ('radik.normal_operation_close.v02',pilot_reconciliation.OP_CLOSE)
                and closed['operation_ref'] == ref and closed['automatic_retry'] is False
                and closed['disposition'] in ('EXITED', 'FAILED_OR_UNKNOWN')
                and closed['counted'] == operation['counted'] + len(used)
                and closed['final_head'] == _close_head(ledger, closed['counted'], closed['active_attempt_id'])
                and (closed['disposition'] != 'EXITED' or closed['active_attempt_id'] is None),
                'pilot_history_operation_close')
            previous_count = closed['counted']
        else:
            require(ordinal == len(refs)-1 and type(active) is dict
                and active.get('schema') == 'radik.normal_active_operation.v02'
                and active.get('operation_ref') == ref, 'pilot_history_unclosed_inactive_operation')
            previous_count = len(ledger['attempts'])
    require(previous_count == len(ledger['attempts'])
        and all(registered.get(row['round_binding']['normal_round_scope']['operation_ref']['path'])
            == row['round_binding']['normal_round_scope']['operation_ref'] for row in ledger['attempts']),
        'pilot_history_operation_requests')
    return index


def _operation_prefixes(selected,index):
    for decision in selected['selections'].values():
        count = decision['operation_count']
        require(count <= len(index['operations']) and digest(dict(index,operations=index['operations'][:count]))
            == decision['operation_prefix_sha256'], 'pilot_history_decision_operation_prefix')


def snapshot(project, *, require_current=False):
    """Exact current data, not cached permission; no mutation or external I/O."""
    selected = basis(project, require_current=require_current)
    _raw, ledger = _json(project, LEDGER)
    kind=json.loads(selected['layout'].build.review_bytes).get('shared_account')
    if kind in ('green.operation.bridge.1','green.mixed.home.1'):
        if kind=='green.mixed.home.1':
            from . import mixed_account as operation_bridge
        else:
            from . import operation_bridge
        _raw, tasks = _json(project, TASKS)
        operation_bridge.validate(project, selected, ledger, tasks)
        return selected, ledger, tasks
    chosen = settings()
    pilot_ledger.validate_rows(ledger, comparison=kind=='green.route.comparison.1', genesis_ref=selected['genesis_ref'],
        installation_id=selected['layout'].installation_id,
        personal=genesis.personal_policy(selected['policy']), exhibition=genesis.exhibition_policy(selected['policy']), maximum=selected['policy']['max_cumulative_attempts'], acknowledged=station_unknown.acknowledged(project,ledger), settings={chosen['settings_sha256']: chosen})
    _raw, tasks = _json(project, TASKS)
    station_history_dispatch.validated(project, ledger, tasks, selected)
    if kind=='green.route.comparison.1':
        from . import route_pair_account
        route_pair_account.history(project,ledger)
    return selected, ledger, tasks


def validate_material(project, ledger):
    """The real transaction supplies its postimage; do not reread it as preimage."""
    selected = basis(project)
    kind=json.loads(selected['layout'].build.review_bytes).get('shared_account')
    if kind in ('green.operation.bridge.1','green.mixed.home.1'):
        if kind=='green.mixed.home.1':
            from . import mixed_account as operation_bridge
        else:
            from . import operation_bridge
        _raw, tasks = _json(project, TASKS)
        operation_bridge.validate(project, selected, ledger, tasks)
        return ledger
    chosen = settings()
    pilot_ledger.validate_rows(ledger, comparison=kind=='green.route.comparison.1', genesis_ref=selected['genesis_ref'],
        installation_id=selected['layout'].installation_id,
        personal=genesis.personal_policy(selected['policy']), exhibition=genesis.exhibition_policy(selected['policy']), maximum=selected['policy']['max_cumulative_attempts'], acknowledged=station_unknown.acknowledged(project,ledger), settings={chosen['settings_sha256']: chosen})
    _raw, tasks = _json(project, TASKS)
    station_history_dispatch.validated(project, ledger, tasks, selected)
    if kind=='green.route.comparison.1':
        from . import route_pair_account
        route_pair_account.history(project,ledger)
    return ledger


def _operation_remaining(project, ledger):
    # The unchanged transport asks whether, at this instant, another role may
    # run within the current operation. This is not a session quota. No live
    # child means zero capacity. The locked reservation still checks all grants.
    # The close receipt reads the budget after unlinking ACTIVE but before
    # releasing the process context. A finished operation has no capacity.
    if not os.path.lexists(os.path.join(project, ACTIVE)):
        return 0
    from . import pilot_sessions, home_owner_work
    live = pilot_sessions.current(project)
    if live is None:
        return 0
    _, operation = live
    used = len(ledger['attempts']) - operation['counted']
    require(0 <= used <= operation['max_model_attempts'], 'pilot_operation_count')
    remaining = operation['max_model_attempts'] - used
    run = home_owner_work.ACTIVE.get()
    if run is not None:
        held, material = run
        require(project == held and material['operation'] == operation['owner_operation_id'],
                'home_work_other_operation')
        decision = material['decision']
        if decision['limit'] is not None:
            outstanding = decision['limit'] - (len(ledger['attempts']) - decision['start_count'])
            remaining = min(remaining, max(0, outstanding))
    return remaining


def read_state(project):
    """Public finite-selector facts; current source/session/grant checks are separate."""
    selected, ledger, tasks = snapshot(project)
    maximum = selected['policy']['max_cumulative_attempts']
    unknown = [row['attempt_id'] for row in ledger['attempts'] if row['outcome'] == 'UNKNOWN']
    released=[a for a in unknown if a!=ledger['active_attempt_id']]
    return dict(scope='console', state='IDLE' if ledger['active_attempt_id'] is None else 'ACTIVE_OR_UNKNOWN',
        counted=len(ledger['attempts']), maximum=maximum, remaining_attempts=(
            _operation_remaining(project,ledger) if genesis.personal_policy(selected['policy'])
            else maximum-len(ledger['attempts'])),
        active_attempt_id=ledger['active_attempt_id'], unknown_attempt_ids=unknown,
        unacknowledged_unknown_attempt_ids=[a for a in unknown if a not in released], acknowledged_remote_unknown_attempt_ids=released,
        ledger_path=LEDGER, ledger_sha256=digest(canonical(ledger)), ledger_canonical_sha256=ledger['ledger_sha256'],
        model_settings=settings(), installation_id=selected['layout'].installation_id,
        policy_path=selected['policy_ref']['path'], policy_sha256=selected['policy_ref']['sha256'],
        source_identity_sha256=selected['source_identity_sha256'],
        application_profile_ref=profile_reference(selected),
        current_source_admission_sha256=json.loads(selected['layout'].build.review_ref_bytes)['sha256'],
        application_profile='RADIK_MAC_PILOT_V01', legacy_exam_counted=0, legacy_console_counted=0,
        cumulative_counted=len(ledger['attempts']), TaskStore_sequence=tasks['sequence'],
        execution_permission=False)
