"""Closed structural predicates for a genuinely new v06 console ledger.

These are material validators, not current operation/round/Root permissions.
The ordinary consumers must also join the real owned genesis, settings, durable
round/task history and current owner policy under the existing transaction lock.
Legacy v01-v05 are deliberately outside this predicate's domain.
"""
import hashlib
import json
import re

VERSION = 'radik.console_turn_ledger.v06'
ROLES = ('orchestrator', 'architect', 'critic')
TERMINAL = ('COMPLETED', 'FAILED', 'DENIED', 'CANCELLED', 'TIMED_OUT')


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def is_hash(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


# A local terminal disposition is different from a provider terminal event.
NOT_SENT_REASONS = frozenset(('station_not_sent_model_unavailable', 'station_not_sent_permission',
    'station_not_sent_catalog_unavailable', 'station_not_sent_catalog_expired', 'station_not_sent_scope_changed'))


def station_prewrite_receipt(attempt, role, context_sha, wire_sha, reason):
    schema='green.field.request_not_sent.v01' if reason=='field_not_sent_owner_permission' else 'radik.station.request_not_sent.v01'
    return dict(schema=schema, reservation_id=attempt, role=role,
        context_sha256=context_sha, wire_body_sha256=wire_sha, reason=reason,
        dispatch_may_have_started=False, terminal_observed=False, client_http_closed=True,
        deadline_watchdog_finished=True)


HOME_DENIALS = ('home_not_sent_revoked','home_not_sent_stopped')


def home_prewrite_receipt(attempt,role,context_sha,wire_sha,reason,proof):
    return dict(schema='green.home.request_not_sent.v01',reservation_id=attempt,role=role,
                context_sha256=context_sha,wire_body_sha256=wire_sha,reason=reason,fence=proof,
                dispatch_may_have_started=False,terminal_observed=False,client_http_closed=True,
                deadline_watchdog_finished=True)


def checked_prewrite(row):
    t = row['telemetry']
    ref, reason = t['not_sent_ref'], t.get('not_sent_reason')
    wire = t.get('wire_body_sha256')
    mode=row['round_binding']['normal_round_scope']['mode']
    home=reason in HOME_DENIALS
    applicable=(home and mode in ('COLD','HOME_COMPARISON_D1','HOME_COMPARISON_T1') or mode=='STATION_SHIFT_INVESTIGATION_V02' and reason in NOT_SENT_REASONS
                or mode=='COLD' and reason=='field_not_sent_owner_permission')
    require(row['outcome'] == 'FAILED' and applicable and is_hash(wire) and t.get('response_id') == 'UNKNOWN'
        and t.get('terminal_observed') is False and t.get('dispatch_may_have_started') is False
        and type(ref) is dict and set(ref) == {'path','size_bytes','sha256'} and type(ref['path']) is str
        and re.fullmatch(r'review/direct_plan_passage/transport_observations/[0-9]+/not_sent_'
            + re.escape(row['attempt_id'].split(':')[-1]) + r'\.json', ref['path']),
        'station_not_sent_evidence')
    if home:
        proof=t.get('home_fence')
        pending={k:v for k,v in row.items() if k not in ('finished_at','telemetry')}
        pending['outcome']='PENDING'
        require(type(proof) is dict and proof.get('schema')=='green.home.write_fence.v01'
            and proof['operation']==row['owner_operation_id'] and proof['attempt']==row['attempt_id']
            and proof['wire_sha256']==wire and proof['pending_sha256']==digest(pending)
            and proof['disposition']==reason and is_hash(proof['stop_sha256']) and is_hash(proof['approval_sha256'])
            and is_hash(proof['branch']['case']) and is_hash(proof['branch']['work'])
            and type(proof['pid']) is int and proof['pid']>1,'home_prewrite_binding')
        body=home_prewrite_receipt(row['attempt_id'],row['role'],row['context_sha256'],wire,reason,proof)
    else:
        body = station_prewrite_receipt(row['attempt_id'], row['role'], row['context_sha256'], wire, reason)
    raw = canonical(body) + b'\n'
    require(ref['sha256'] == digest(raw) and type(ref['size_bytes']) is int and ref['size_bytes'] == len(raw),
        'station_not_sent_evidence')
    return body


def validate_rows(ledger, *, genesis_ref, installation_id, maximum, settings, exhibition=False, personal=False, acknowledged=(), comparison=False, local_direct=None):
    """Validate every actual row; there is no fabricated three-attempt prefix."""
    require(type(ledger) is dict and set(ledger) == {'version', 'scope', 'installation_id',
            'genesis_ref', 'attempts', 'active_attempt_id', 'ledger_sha256'}
            and ledger['version'] == VERSION and ledger['scope'] == 'console'
            and ledger['installation_id'] == installation_id and ledger['genesis_ref'] == genesis_ref
            and type(ledger['attempts']) is list
            and ((maximum is None and not exhibition) if personal is True else
                 (type(maximum) is int and 3 <= maximum <= (666 if exhibition else 90)
                  and len(ledger['attempts']) <= maximum))
            and ledger['ledger_sha256'] == digest({k: v for k, v in ledger.items() if k != 'ledger_sha256'}),
            'pilot_ledger_header')
    require(type(settings) is dict and settings
            and all(is_hash(key) and type(value) is dict for key, value in settings.items()),
            'pilot_ledger_settings_domain')
    fields = {'attempt_id', 'role', 'context_sha256', 'purpose', 'started_at', 'requested_model',
              'requested_effort', 'requested_service_tier', 'outcome', 'usage', 'served_model',
              'owner_operation_id', 'run_id', 'round_binding', 'round_index',
              'previous_attempt_sha256', 'settings_sha256'}
    previous, last_round = None, None
    ids, rounds, outstanding = set(), {}, []
    for row in ledger['attempts']:
        require(type(row) is dict, 'pilot_ledger_attempt')
        terminal = row.get('outcome') != 'PENDING'
        require(set(row) == fields | ({'finished_at', 'telemetry'} if terminal else set())
                and type(row['attempt_id']) is str and re.fullmatch('radik-call:[0-9a-f]{32}', row['attempt_id'])
                and row['attempt_id'] not in ids and row['role'] in ROLES
                and is_hash(row['context_sha256']) and type(row['purpose']) is str
                and 0 < len(row['purpose']) <= 256 and type(row['started_at']) is int and row['started_at'] >= 0
                and row['previous_attempt_sha256'] == previous
                and row['served_model'] == 'UNKNOWN' and row['outcome'] in ('PENDING', 'UNKNOWN', *TERMINAL)
                and type(row['owner_operation_id']) is str
                and re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', row['owner_operation_id'])
                and type(row['run_id']) is str and row['run_id'] == row['owner_operation_id'].replace('-', '')[:12],
                'pilot_ledger_attempt')
        binding = row['round_binding']
        require(type(binding) is dict and set(binding) == {'task_id', 'round_id', 'profile',
                'task_spec_sha256', 'dependencies_sha256', 'max_attempts', 'normal_round_scope'}
                and type(binding['task_id']) is str and re.fullmatch('radik-task:[0-9a-f]{32}', binding['task_id'])
                and type(binding['round_id']) is str and re.fullmatch('task-round:[0-9a-f]{32}', binding['round_id'])
                and binding['profile'] in ('compare', 'explain', 'verify')
                and is_hash(binding['task_spec_sha256']) and is_hash(binding['dependencies_sha256'])
                and type(binding['max_attempts']) is int and binding['max_attempts'] in (1, 2, 3)
                and type(binding['normal_round_scope']) is dict
                and (binding['max_attempts']==2)==(binding['normal_round_scope'].get('mode')=='BANK_MERCHANT_FEE_PREVIEW_V02')
                and (binding['max_attempts'] == 1) ==
                    ((comparison and binding['normal_round_scope'].get('mode')=='HOME_COMPARISON_D1') or
                     binding['normal_round_scope'].get('mode') == 'CONNECTED_STATION_BALANCE_V01' or
                     (local_direct is not None and row['settings_sha256'] == local_direct
                      and binding['normal_round_scope'].get('mode') == 'LOCAL_PREFERENCE_DIRECT_V01'
                      and row['purpose'] == 'LOCAL_INTERPRET_ONCE' and
                      settings.get(local_direct, {}).get('schema') == 'green.local.direct.1')),
                'pilot_ledger_round_material')
        require(comparison==(binding['normal_round_scope'].get('mode') in
                ('HOME_COMPARISON_D1','HOME_COMPARISON_T1')),'comparison_ledger_profile')
        rid = binding['round_id']
        require(rid not in rounds or rid == last_round, 'pilot_ledger_interleaved_round')
        prior = rounds.setdefault(rid, [])
        require(type(row['round_index']) is int and row['round_index'] == len(prior) < binding['max_attempts']
                and row['role'] == ROLES[len(prior)]
                and (not prior or prior[-1]['outcome'] == 'COMPLETED')
                and (not prior or prior[0]['round_binding'] == binding)
                and (not prior or all(row[key] == prior[0][key] for key in
                    ('owner_operation_id', 'run_id', 'settings_sha256'))), 'pilot_ledger_role_order')
        selected = settings.get(row['settings_sha256'])
        require(selected is not None and row['requested_model'] == selected.get('model')
                and row['requested_effort'] == selected.get('effort')
                and row['requested_service_tier'] is None, 'pilot_ledger_attempt_settings')
        if terminal:
            require(type(row['finished_at']) is int and row['finished_at'] >= row['started_at']
                    and type(row['telemetry']) is dict, 'pilot_ledger_terminal')
            if 'not_sent_ref' in row['telemetry']:
                checked_prewrite(row)
            else:
                require(row['outcome'] == 'UNKNOWN' or row['telemetry'].get('terminal_observed') is True
                        or (row['telemetry'].get('own_process_finished') is True
                            and row['telemetry'].get('turn_not_started') is True), 'budget_terminal_evidence')
        if row['outcome']=='PENDING' or row['outcome']=='UNKNOWN' and row['attempt_id'] not in acknowledged:
            outstanding.append(row['attempt_id'])
        # Only independently checked local dispositions may release occupancy.
        require(not outstanding or row is ledger['attempts'][-1], 'pilot_ledger_unresolved_predecessor')
        ids.add(row['attempt_id'])
        prior.append(row)
        previous, last_round = digest(row), rid
    require(set(acknowledged) <= {r['attempt_id'] for r in ledger['attempts'] if r['outcome']=='UNKNOWN'},
            'pilot_ledger_disposition_scope')
    require(outstanding == ([] if ledger['active_attempt_id'] is None else [ledger['active_attempt_id']]),
            'pilot_ledger_active_or_unknown')
    return ledger


def reservation_limits(ledger, *, cumulative_limit, session_operation_id, session_counted, role, binding, session_limit=9, exhibition=False, personal=False):
    """Called by the real locked transaction before its durable append, not POST."""
    require(ledger['active_attempt_id'] is None, 'budget_active_or_unknown_call')
    require((cumulative_limit is None and not exhibition) if personal is True else
            type(cumulative_limit) is int and 3 <= cumulative_limit <= (666 if exhibition else 90)
            and len(ledger['attempts']) < cumulative_limit, 'pilot_cumulative_budget_exhausted')
    require(type(session_counted) is int and 0 <= session_counted <= len(ledger['attempts']),
            'pilot_session_budget_binding')
    suffix = ledger['attempts'][session_counted:]
    require(all(row['owner_operation_id'] == session_operation_id for row in suffix),
            'pilot_session_budget_foreign_suffix')
    require(session_limit == (cumulative_limit if exhibition else 9) and len(suffix) < session_limit, 'pilot_session_budget_exhausted')
    current = [row for row in suffix if row['round_binding']['round_id'] == binding['round_id']]
    require(len(current) < binding['max_attempts'] and role == ROLES[len(current)]
            and all(row['outcome'] == 'COMPLETED' for row in current), 'budget_task_round_dependencies')
    return len(current)
