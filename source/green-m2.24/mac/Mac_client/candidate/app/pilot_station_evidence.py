"""Strict station capture and durable result replay; no live rights are restored."""
from decimal import Decimal
import json
import re

from config import pilot_layout, pilot_profile
from .contracts import digest, require

FORM = 'station_balance'
TOPIC = 'local_station_balance'
MODE = 'LOCAL_STATION_BALANCE_V01'
RESULT = 'radik.pilot.station_balance_result.v01'
CONNECTED_FORM = 'station_investigation'
CONNECTED_TOPIC = 'connected_station_balance_v01'
CONNECTED_MODE = 'CONNECTED_STATION_BALANCE_V01'
from .station_shift_domain import TOPIC as SHIFT_TOPIC, MODE as SHIFT_MODE
STATION_MODES = {MODE: TOPIC, CONNECTED_MODE: CONNECTED_TOPIC, SHIFT_MODE: SHIFT_TOPIC}
CAPTURE = 'radik.station.observed_window.v01'
CHANNELS = ('suction', 'discharge', 'endPressure', 'flowIn', 'flowOut', 'checkFlow',
    'inventory', 'speed', 'power', 'bearingTemp', 'vibA', 'vibB', 'vibCheck', 'fluidTemp', 'p2Flow', 'p2Vib')
UNITS = dict(zip(CHANNELS, ('bar','bar','bar','kg/s','kg/s','kg/s','kg','rpm','kW','°C',
    'mm/s','mm/s','mm/s','°C','kg/s','mm/s'),strict=True))


EXHIBIT_CAPTURE = 'radik.station.observed_window.v02'
EXHIBIT_CHANNELS = CHANNELS + ('driveCommand', 'driveState', 'siteAlarm', 'outletSpot')
EXHIBIT_UNITS = dict(UNITS, driveCommand='state', driveState='state', siteAlarm='state', outletSpot='kg/s')


def approved(project, *, connected=False):
    layout = pilot_layout.current(project)
    if layout is None:
        return False
    review = json.loads(layout.build.review_bytes)
    return review.get('station_scope') == pilot_profile.STATION_SCOPE and (
        not connected or review.get('station_connected_scope') == CONNECTED_MODE)


def _pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'station_duplicate_json_key')
        result[key] = value
    return result


def capture_material(sources):
    require(len(sources) == 1, 'station_exactly_one_window')
    row, = sources
    raw = row['raw'] if 'raw' in row else row['text'].encode('utf-8')
    require(type(raw) is bytes and len(raw) <= 16384 and digest(raw) == row['sha256'], 'station_capture_bytes')
    value = json.loads(raw, parse_float=Decimal, object_pairs_hook=_pairs)
    require(type(value) is dict and set(value) == {'schema', 'data_origin', 'shift_id', 'rows'}
        and value['schema'] in (CAPTURE, EXHIBIT_CAPTURE) and value['data_origin'] == 'synthetic_training_bench'
        and type(value['rows']) is list and 2 <= len(value['rows']) <= 6, 'station_capture_schema')
    exhibition = value['schema'] == EXHIBIT_CAPTURE
    channels = EXHIBIT_CHANNELS if exhibition else CHANNELS
    units = EXHIBIT_UNITS if exhibition else UNITS
    preceding, acquired = None, None
    for tick in value['rows']:
        require(type(tick) is dict and set(tick) == {'tick', 'scenario_seconds', 'acquired_at', 'operational_context',
            'observations'} and type(tick['tick']) is int and tick['tick'] >= 1
            and tick['scenario_seconds'] == 10*tick['tick']
            and (preceding is None or tick['tick'] == preceding+1)
            and type(tick['acquired_at']) is int and (acquired is None or tick['acquired_at'] >= acquired),
            'station_capture_timeline')
        preceding, acquired = tick['tick'], tick['acquired_at']
        context = tick['operational_context']
        require(type(context) is dict and set(context) in ([{'operating_record','inventory_window_seconds'},{'operating_record','inventory_window_seconds','coverage_gap'}] if exhibition else [{'operating_record','inventory_window_seconds'}])
            and ('coverage_gap' not in context or context['coverage_gap'] is True)
            and context['inventory_window_seconds'] == 10
            and context['operating_record'] in ('scheduled load transition', 'steady load requested'),
            'station_capture_operational_context')
        require(type(tick['observations']) is list and all(type(item) is dict and set(item) ==
            {'channel', 'unit', 'value', 'sequence', 'origin', 'quality', 'acquired_at'}
            for item in tick['observations'])
            and tuple(item['channel'] for item in tick['observations']) == channels, 'station_capture_channels')
        for item in tick['observations']:
            numeric = item['value']
            require(type(numeric) in (int, Decimal) and Decimal(numeric).is_finite()
                and 0 <= numeric <= 1000000 and Decimal(numeric)*1000 == int(Decimal(numeric)*1000)
                and item['unit'] == units[item['channel']] and (item['unit'] != 'state' or numeric in (0, 1))
                and type(item['origin']) is str and item['origin'] in ('bench-'+item['channel'],
                    'bench-flowOut' if item['channel']=='checkFlow' else
                    'bench-vibA' if item['channel']=='vibB' else 'bench-'+item['channel'])
                and type(item['sequence']) is int and 0 <= item['sequence'] <= preceding
                and item['quality'] in ('current','stale','previous','awaiting')
                and (item['quality']=='current') == (item['sequence']==preceding)
                and (item['quality']=='awaiting') == (item['sequence']==0)
                and (item['acquired_at'] is None if item['sequence']==0 else
                    type(item['acquired_at']) is int and 0 < item['acquired_at'] <= acquired)
                and (item['quality'] != 'current' or item['acquired_at'] == acquired),
                'station_capture_public_observation')
    return value


def parse_capture(sources):
    from hedgehog.kernel import station_domain_v01 as domain

    value = capture_material(sources)
    by_tick = {}
    for tick in value['rows'][-2:]:
        preceding, acquired = tick['tick'], tick['acquired_at']
        selected = {}
        for item in tick['observations']:
            if item['channel'] not in domain.CHANNELS:
                continue
            numeric = item['value']
            milli = Decimal(numeric)*1000
            require(milli == int(milli), 'station_capture_precision')
            selected[item['channel']] = domain.Reading(item['channel'], preceding, item['sequence'],
                item['acquired_at'], item['origin'], item['quality'], item['unit'], int(milli))
        by_tick[preceding] = selected
    prior, current = by_tick[preceding-1], by_tick[preceding]
    window = domain.Window(value['shift_id'], preceding, acquired, prior['inventory'],
        current['inventory'], current['flowIn'], current['flowOut'], current['checkFlow'])
    domain.validate_window(window)
    return window


def statement(record):
    residual = record['result']['value']
    outcome = {
        'WITHIN_SYNTHETIC_BALANCE_BAND': 'Within the training balance band.',
        'CORROBORATED_INTERVAL_IMBALANCE': 'An independent outlet reading corroborates the interval imbalance. Cause and location remain open.',
        'UNRESOLVED_INTERVAL_IMBALANCE': 'The interval imbalance remains unresolved. An independent outlet measurement is needed.',
    }[record['conclusion']]
    return f"Shift window {record['window']['tick']}: residual {Decimal(residual)/10000:.3f} kg/s. {outcome}"


class StationWorkRefusal(ValueError):
    pass


def validate_proposal(value, spec, window_sha256, *, read, attempts=None):
    from .dynamic_roles import validate_host_binding

    require(type(value) is dict and set(value) == {'host_binding', 'public_response_ref', 'transport_result_ref'}, 'station_role_shape')
    binding, ref = value['host_binding'], value['public_response_ref']
    product = validate_host_binding(binding)
    request = binding['request']
    context = json.loads(request['context'])
    receipt = binding['observation']
    require(binding['role'] == 'orchestrator' and context['task'] == spec
        and spec['topic'] == CONNECTED_TOPIC and len(context['sources']) == 1
        and context['sources'][0]['sha256'] == window_sha256, 'station_role_scope')
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}
        and type(ref['path']) is str and re.fullmatch(
            r'review/direct_plan_passage/transport_observations/[0-9]+/public_output_[a-f0-9]{32}\.json', ref['path'])
        and ref['path'].endswith('/public_output_' + receipt['reservation_id'].removeprefix('radik-call:') + '.json'),
        'station_role_response_path')
    raw = read(ref['path'])
    require(len(raw) == ref['size_bytes'] and digest(raw) == ref['sha256'], 'station_role_response_bytes')
    public = json.loads(raw, object_pairs_hook=_pairs)
    text = public['text']
    require(public['schema'] == 'radik.plan.public_model_text.v01'
        and public['classification'] == 'UNACCEPTED_MODEL_OUTPUT_NOT_AUTHORITY'
        and all(public[key] == receipt[key] for key in
            ('reservation_id', 'response_id', 'context_sha256', 'wire_body_sha256'))
        and public['role'] == 'orchestrator' and public['schema_sha256'] == request['schema_sha256']
        and digest(text.encode('utf-8')) == public['text_sha256']
        and len(text.encode('utf-8')) == public['text_size_bytes']
        and json.loads(text, object_pairs_hook=_pairs) == receipt['value'], 'station_role_public_join')
    end = value['transport_result_ref']
    require(type(end) is dict and set(end) == set(ref)
        and end['path'] == ref['path'].replace('/public_output_', '/result_'), 'station_role_transport_path')
    raw = read(end['path'])
    require(len(raw) == end['size_bytes'] and digest(raw) == end['sha256'], 'station_role_transport_bytes')
    transport = json.loads(raw, object_pairs_hook=_pairs)
    full = transport['proposal_observation']
    require(transport['schema'] == 'radik.direct_plan_role_observation.v01'
        and transport['outcome'] == 'COMPLETED' and transport['terminal_observed'] is True
        and transport['dispatch_may_have_started'] is True
        and transport['public_output_ref'] == ref and transport['role'] == 'orchestrator'
        and transport['context_sha256'] == receipt['context_sha256']
        and transport['reservation_id'] == receipt['reservation_id']
        and all(full[key] == expected for key, expected in receipt.items()
            if key not in ('version','full_observation_sha256'))
        and digest(full) == receipt['full_observation_sha256'],
        'station_role_transport_receipt_join')
    if product['station_check'] != 'interval_balance':
        raise StationWorkRefusal('station_check_not_proposed')
    if product['evidence_requests'] != context['available_exact_spans']:
        raise StationWorkRefusal('station_check_evidence_incomplete')
    if attempts is not None:
        require(len(attempts) == 1 and attempts[0]['role'] == 'orchestrator'
            and attempts[0]['outcome'] == 'COMPLETED'
            and attempts[0]['attempt_id'] == receipt['reservation_id']
            and attempts[0]['context_sha256'] == receipt['context_sha256'], 'station_role_budget_join')
    return dict(public_response=text, accepted_fields=product,
        response_id=receipt['response_id'], reservation_id=receipt['reservation_id'])


def read_witness(ref, read):
    raw = read(ref['path'])
    require(len(raw) == ref['size_bytes'] and digest(raw) == ref['sha256'], 'station_witness_bytes')
    wrapper = json.loads(raw)
    require(type(wrapper) is dict and set(wrapper) == {'body', 'classification', 'type'}
        and wrapper['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and wrapper['type'] == 'builtins.dict',
        'station_witness_type')
    return wrapper['body']


def validate_result(value, *, task_id, read, task, round_binding, attempts=()):
    if round_binding['normal_round_scope']['mode'] == SHIFT_MODE:
        from .station_shift_case import verify_result
        return verify_result(value,task_id=task_id,read=read,task=task,round_binding=round_binding,attempts=attempts)
    from hedgehog.kernel import station_runtime_v01 as station, work_composition_v01 as work

    require(type(value) is dict and set(value) == {'version', 'task_id', 'goal', 'criterion', 'accepted_at',
        'valid_to', 'result_id', 'content', 'station', 'proof_ref'} and value['version'] == RESULT
        and value['task_id'] == task_id and task['spec']['topic'] == STATION_MODES.get(round_binding['normal_round_scope']['mode'])
        and all(value[name] == task['spec'][name] for name in ('goal', 'criterion')), 'station_result_binding')
    ref = value['proof_ref']
    operation = round_binding['normal_round_scope']['owner_operation_id']
    require(type(ref) is dict and set(ref) == {'path', 'sha256', 'size_bytes'}
        and ref['path'].startswith('review/pilot_sessions/'+operation.replace('-', '')+'/child_evidence/preview_station_witness_'),
        'station_result_ref')
    witness = read_witness(ref, read)
    record = witness['native_record']
    require(witness['operation'] == operation and witness['task_id'] == task_id and record['task_id'] == task_id
        and all(record[name] == value[name] for name in ('goal', 'criterion'))
        and witness['sources'] == task['origin_dependencies']['sources']
        and digest(task['origin_dependencies']) == round_binding['dependencies_sha256'],
        'station_witness_scope')
    expected, = witness['sources']
    window = parse_capture([dict(raw=witness['held_text'].encode('utf-8'), sha256=expected['sha256'])])
    require(station._wire(window) == record['window'] and record['supplement'] is None,
        'station_witness_captured_window')
    if task['spec']['topic'] == CONNECTED_TOPIC:
        proposal = witness['connected_proposal']
        validate_proposal(proposal, task['spec'], expected['sha256'], read=read, attempts=attempts)
        payload = witness['semantic']['payload']
        bsep = witness['g2c']['bsep_packet']
        request = witness['request']
        context = json.loads(proposal['host_binding']['request']['context'])
        require(type(request) is dict and set(request) == {'identity','shift','window','revision','kind',
            'observation_sha256','intake_root','round_id'} and request['shift']==window.shift_id
            and request['window']=='W'+str(window.tick) and type(request['revision']) is int and request['revision']>=1
            and request['observation_sha256']==expected['sha256'] and request['round_id']==round_binding['round_id']
            and request['intake_root']==context['intake']['intake_root_ref'] and request['kind'] in ('AUTOMATIC','MANUAL')
            and re.fullmatch('[0-9a-f]{64}', request['identity']) is not None
            and payload['request_sha256']==digest(request), 'station_retained_request_join')
        require(payload['sources'] == witness['sources']
            and payload['proposal_sha256'] == digest(proposal)
            and bsep['packet_id'] == witness['program']['candidate']['bsep_ref']
            and any(fact['text'] == 'The checked station proposal requests interval_balance.'
                for fact in bsep['observed_semantic_facts']), 'station_connected_work_join')
    station.replay((record,), expected_sha256=(witness['native_sha256'],))
    require(work.validate_retained_station_work_review_v01(witness,
        code_sha256=digest(read('runtime/app/pilot_station.py'))), 'station_witness_retained_work')
    invocation, result, consume = witness['invocation'], witness['result'], witness['consumed']
    require(result['result_id'] == value['result_id'] and result['invocation_id'] == invocation['invocation_id']
        and invocation['task_id'] == task_id and invocation['owning_root_id'] == record['root_id']
        and result['outcome'] == 'SUCCEEDED' and len(result['output']) == len(invocation['inputs']) == 1
        and invocation['inputs'][0]['value'] == result['output'][0]['value'] == record['result']['value']
        and consume['source_artifact_id'] == witness['review_result_id']
        and consume['output_field'] == '/result/value' and consume['disposition'] == 'USED'
        and value['content'] == statement(record)
        and value['station'] == public_summary(record) and value['valid_to'] == record['policy']['valid_to']
        and record['observed_at'] <= value['accepted_at'] < value['valid_to'],
        'station_witness_consumer_join')
    return value


def public_summary(record):
    return dict(shift=record['window']['shift_id'], model_tick=record['window']['tick'],
        acquired_at=record['window']['acquired_at'], conclusion=record['conclusion'],
        residual=record['result']['value'], native_cells=record['dispatched_cells'], native_work=record['native_work'],
        provider_attempts=record['provider_calls'])
