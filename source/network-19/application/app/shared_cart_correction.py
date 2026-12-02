"""One corrective Explain round with a retained, authenticated rejection."""
import json
import re

from config import pilot_genesis as g, pilot_layout
from .contracts import canonical, digest, require
from .game_role_budget import ROLES, cart_input

READY = 'SHARED_CART_REVISION_READY'
SCHEMA = 'green.shared_cart_correction.v01'


class ReviseCart(Exception):
    def __init__(self, run, projection):
        super().__init__('shared_cart_critic_requested_revision')
        self.roles = [run.station_role_evidence(role) for role in ROLES]
        self.work = projection.plain()
        self.actual_work = run.controller._work_receipt()
        self.root_id = run.controller.root_id


def checkpoint_path(task):
    require(re.fullmatch('radik-task:[a-f0-9]{32}', task), 'cart_correction_task_identity')
    return 'workspace/owner_documents/state/cart_corrections/' + task[11:] + '.json'


def starts(row):
    return [e['operation_round'] for e in row['history'] if e['kind'] == 'ROUND_STARTED']


def wire(value, task, source_scope):
    require(type(value) is dict and set(value) == {
        'schema', 'task', 'source_scope_sha256', 'case_sha256', 'predecessor_round', 'refusal_sha256',
        'critic_subject_sha256', 'previous_candidate_sha256', 'previous_work_sha256', 'failed_checks', 'objection'
    } and value['schema'] == SCHEMA and value['task'] == task
        and value['source_scope_sha256'] == source_scope
        and re.fullmatch('task-round:[a-f0-9]{32}', value['predecessor_round'])
        and all(re.fullmatch('[a-f0-9]{64}', value[k]) for k in ('case_sha256', 'refusal_sha256',
            'critic_subject_sha256', 'previous_candidate_sha256', 'previous_work_sha256')),
        'cart_correction_wire_identity')
    from .dynamic_roles import CRITIC_CHECKS
    names = value['failed_checks']
    require(type(names) is list and bool(names) and names == sorted(set(names))
        and set(names) <= set(CRITIC_CHECKS) and type(value['objection']) is str
        and 0 < len(value['objection'].strip()) <= 280 and len(value['objection'].encode()) <= 512,
        'cart_correction_actionable_feedback')


def derive(project, row, binding, ledger, record):
    from . import dynamic_roles, dynamic_native
    from .pilot_station_evidence import read_witness
    from .station_shift_case import checked_terminal_role
    from .task_spec import TaskSpec

    def read(path):
        return pilot_layout.read(project, path)

    require(set(record) == {'refusal_ref', 'submission_ref'}, 'cart_correction_checkpoint_shape')
    ref, sub = record['refusal_ref'], record['submission_ref']
    task, rid, op = binding['task_id'], binding['round_id'], binding['normal_round_scope']['owner_operation_id']
    head = 'review/pilot_sessions/' + op.replace('-', '') + '/child_evidence/'
    require(ref['path'] == head + 'preview_cart_refusal_' + ref['sha256'] + '.json'
        and sub['path'] == head + 'preview_submission_' + sub['sha256'] + '.json'
        and binding['normal_round_scope']['history_ordinal'] == 1
        and binding['normal_round_scope']['mode'] == 'COLD', 'cart_correction_predecessor_origin')
    body, submission = read_witness(ref, read), read_witness(sub, read)
    require(set(body) == {'task', 'round', 'operation', 'roles', 'work', 'actual_work', 'root_id'}
        and (body['task'], body['round'], body['operation']) == (task, rid, op)
        and submission['task_id'] == task and submission['owner_operation_id'] == op
        and submission['spec_sha256'] == digest(row['spec']), 'cart_correction_witness_join')
    attempts = [a for a in ledger['attempts'] if a['round_binding'] == binding]
    require(len(attempts) == len(body['roles']) == len(ROLES)
        and all(a['owner_operation_id'] == op for a in attempts), 'cart_correction_terminal_chain')
    spec = TaskSpec.from_plain(row['spec'])
    (o, oc, _), (a, ac, _), (critic, cc, _) = [
        checked_terminal_role(proof, role, spec.plain(), read, attempt)
        for proof, role, attempt in zip(body['roles'], ROLES, attempts, strict=True)]
    for evidence, role, attempt in zip(body['roles'], ROLES, attempts, strict=True):
        transport_ref = evidence['transport_result_ref']
        raw = read(transport_ref['path'])
        require(len(raw) == transport_ref['size_bytes'] and digest(raw) == transport_ref['sha256'],
                'cart_correction_predecessor_transport_bytes')
        observed = json.loads(raw)
        request = evidence['host_binding']['request']
        body_wire = observed['request_body']
        message, = body_wire['input']
        part, = message['content']
        require(digest(canonical(body_wire)) == request['body_sha256'] == observed['wire']['body_sha256']
            and part['text'] == request['context'] and message['role'] == 'user'
            and observed['role'] == role and observed['reservation_id'] == attempt['attempt_id']
            and observed['context_sha256'] == attempt['context_sha256']
            and observed['terminal_observed'] is True and observed['http_response']['status'] == 200
            and observed['http_retries'] == 0
            and any(x['point'] in ('FIRST_SEND_RETURN', 'REQUEST_RETURN') for x in observed['send_timing']['points']),
            'cart_correction_predecessor_exact_wire')
    sources = cc['sources']
    approval = cart_input(project, spec.goal, spec.profile, spec.criterion,
                          [v['text'].encode() for v in sources], current=False)
    require(approval is not None and spec.topic == 'local_informational'
        and spec.predecessor_task_id is spec.supplied_candidate is None and len(sources) == 1
        and oc['sources'] == ac['sources'] == sources
        and dynamic_roles.source_scope(sources) == row['origin_dependencies']['sources']
        and [{k: v[k] for k in ('source_ref', 'sha256')} for v in sources]
            == [{k: v[k] for k in ('source_ref', 'sha256')} for v in submission['sources']]
        and oc['intake'] == ac['intake'] == cc['intake']
        and ac['version'] == dynamic_roles.HOST_CONTEXT_VERSION
        and ac['predecessor'] == cc['predecessor'] and ac['predecessor']['orchestrator'] == o
        and cc['candidate'] == a and cc['work'] == body['work']
        and body['work']['family_ref'] == cc['predecessor']['family_ref']
        and body['work']['provider_calls'] == body['work']['effects'] == 0
        and body['work']['native_revision'] == 0 and critic['verdict'] == 'REVISE',
        'cart_correction_exact_rejected_proposal')
    work = dict(actual_work=body['actual_work'], root_context=dict(root_id=body['root_id']),
                work=body['work'], business=body['work']['business'])
    dynamic_native._historical_work(work, spec, a, sources)
    value = dict(schema=SCHEMA, task=task, source_scope_sha256=cc['source_scope_sha256'],
        case_sha256=digest(approval['case']), predecessor_round=rid, refusal_sha256=ref['sha256'],
        critic_subject_sha256=digest(cc['subject']), previous_candidate_sha256=digest(a),
        previous_work_sha256=digest(body['work']), failed_checks=sorted(
            c['name'] for c in critic['checks'] if not c['passed']), objection=critic['uncertainty'])
    wire(value, task, cc['source_scope_sha256'])
    return value, submission


def retain(preview, task, binding, refusal):
    body = dict(task=task, round=binding['round_id'], operation=preview.operation['owner_operation_id'],
                roles=refusal.roles, work=refusal.work, actual_work=refusal.actual_work, root_id=refusal.root_id)
    record = dict(refusal_ref=preview.emit('preview_cart_refusal', body),
                  submission_ref=json.loads(preview.submission_refs[task]))
    derived, _ = derive(preview.project, preview.store.state['tasks'][task], binding,
                       preview.client.budget.snapshot(), record)
    g.exclusive(preview.project, checkpoint_path(task), canonical(record))
    return dict(status=READY, task_id=task, round=binding['round_id'], proof_ref=record['refusal_ref'],
                feedback=derived['objection'], failed_checks=derived['failed_checks'])


def recorded(project, row, binding, ledger):
    history = row['history']
    positions = [index for index, event in enumerate(history) if event['kind'] == 'ROUND_STARTED']
    require(bool(positions) and history[positions[0]].get('operation_round') == binding
            and positions[0] + 1 < len(history)
            and history[positions[0] + 1]['kind'] == 'ROUND_STOPPED_WITHOUT_RETRY',
            'cart_correction_predecessor_not_retired')
    record = json.loads(pilot_layout.read(project, checkpoint_path(binding['task_id'])))
    value, submission = derive(project, row, binding, ledger, record)
    return record, value, submission


def pending(preview, task):
    state = preview.store.state
    require(state['active_task_id'] is None and task in state['tasks'], 'cart_correction_active_task')
    row = state['tasks'][task]
    rounds = starts(row)
    require(row['status'] == 'FAILED' and not row['results'] and len(rounds) == 1,
            'cart_correction_not_pending')
    ledger = preview.client.budget.snapshot()
    require(ledger['active_attempt_id'] is None and preview.client.budget._task_round is None,
            'cart_correction_active_or_uncertain')
    return recorded(preview.project, row, rounds[0], ledger)
