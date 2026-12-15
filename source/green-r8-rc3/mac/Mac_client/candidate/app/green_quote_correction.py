"""Durable continuation of an authenticated, source-bound quote objection."""

import json
import re

from config import pilot_genesis as g, pilot_layout
from .contracts import canonical, digest, require

MODE = 'GREEN_QUOTE_CORRECTION_V01'
SCHEMA = 'green.quote_correction.v01'
CHECKS = frozenset(('native_work_binding', 'uncertainty'))
ROLES = ('orchestrator', 'architect', 'critic')


def enabled(project):
    layout = pilot_layout.current(project)
    return layout is not None and json.loads(layout.build.review_bytes).get('green_quote_correction') == MODE


def name(task, round_id):
    require(re.fullmatch('radik-task:[a-f0-9]{32}', task) and
            re.fullmatch('task-round:[a-f0-9]{32}', round_id), 'quote_correction_identity')
    return 'workspace/owner_documents/state/quote_corrections/' + task[11:] + '/' + round_id[11:] + '.json'


def derive(refusal, ref, binding, row, ledger, read, prior):
    from . import dynamic_roles, green_file_case, green_quote, green_quote_work
    from .pilot_station_evidence import read_witness
    from .station_shift_case import checked_terminal_role
    from .task_spec import TaskSpec

    rid, task = binding['round_id'], binding['task_id']
    authority = binding['normal_round_scope']
    op = authority['owner_operation_id']
    require(ref['path'] == 'review/pilot_sessions/' + op.replace('-', '') +
            '/child_evidence/preview_file_refusal_' + ref['sha256'] + '.json', 'quote_correction_refusal_location')
    require(read_witness(ref, read) == refusal and refusal['status'] == 'GREEN_FILE_PROPOSAL_REFUSED'
            and (refusal['task_id'], refusal['round'], refusal['operation'], refusal['reason']) ==
            (task, rid, op, 'green_file_critic_requested_revision'), 'quote_correction_prior_refusal')
    attempts = [a for a in ledger['attempts'] if a['round_binding'] == binding]
    require(len(attempts) == len(refusal['roles']) == 3 and
            all(a['outcome'] == 'COMPLETED' and a['owner_operation_id'] == op for a in attempts),
            'quote_correction_terminal_chain')
    spec = TaskSpec.from_plain(row['spec'])
    (o, oc, _), (a, ac, _), (critic, cc, _) = [
        checked_terminal_role(role, kind, spec.plain(), read, attempt)
        for role, kind, attempt in zip(refusal['roles'], ROLES, attempts, strict=True)]
    sources, tree = cc['sources'], refusal['tree']
    require(oc['sources'] == ac['sources'] == sources and green_quote.is_quote(sources)
            and dynamic_roles.source_scope(sources) == row['origin_dependencies']['sources']
            and oc['intake'] == ac['intake'] == cc['intake']
            and ac['predecessor'] == cc['predecessor'] and ac['predecessor']['orchestrator'] == o
            and ac['predecessor']['family_ref'] == tree['basis']['family_ref']
            and ac['predecessor']['projection']['bsep_binding']['source_packet_id'] == tree['basis']['bsep']
            and cc['candidate'] == a and cc['work'] == green_file_case.projection(tree, quote_evidence=True)
            and critic['verdict'] == 'REVISE' and ac.get('correction') == prior
            and tree['basis'].get('correction_round')==(prior['predecessor_round'] if prior else None), 'quote_correction_semantic_binding')
    green_quote_work.verify_tree(tree, sources, o, a, spec, green_file_case.root_id(task))
    failed = sorted(c['name'] for c in critic['checks'] if not c['passed'])
    proof = cc['work']['menu_confirmation']
    if not failed or not set(failed) <= CHECKS or proof is None or proof['status'] != 'VERIFIED_FOR_PRICING':
        return None
    value = tree['value']
    edges = [{'return_id': e['return_id'], 'consumed_sha256': e['consumed_sha256']}
             for e in tree['events'] if e['kind'] == 'PARENT_CONSUMED']
    evidence = dict(pricing=proof, amount_minor=value['conditional_total_minor'],
                    stock=tree['selected'].get('stock', {}).get('record'),
                    recipe=tree['selected'].get('recipe', {}).get('record'), child_consumptions=edges)
    fresh=cc['work'].get('kitchen_confirmation')
    if fresh:
        by_kind={record['type']:record for record in fresh['records']}
        evidence.update(stock=by_kind.get('quote_stock'),recipe=by_kind.get('quote_recipe'))
    facts = dict(failed=failed, menu=proof['menu_body_sha256'],
                 observations=[{k: v for k, v in (evidence[n] or {}).items()
                                if k not in ('captured_at', 'observed_at', 'valid_to', 'evidence_sha256')}
                               for n in ('stock', 'recipe')],
                 measured={k: v for k, v in value.items()
                           if k not in ('as_of', 'recipe_return', 'recipe_return_sha256')})
    return dict(schema=SCHEMA, task=task, world=proof['world'], predecessor_round=rid,
                predecessor_ordinal=authority['history_ordinal'], source_scope_sha256=cc['source_scope_sha256'],
                refusal_ref=ref, critic_subject_sha256=digest(cc['subject']), previous_candidate_sha256=digest(a),
                failed_checks=failed, objection=critic['uncertainty'], evidence=evidence,
                unresolved_sha256=digest(facts),
                instructional_scope='CORRECT_QUOTE_ONLY_PRICE_AS_OF_STOCK_OBSERVED_NO_RESERVATION')


def wire(correction, task, source_scope_sha256):
    require(type(correction) is dict and set(correction) == {
        'schema', 'task', 'world', 'predecessor_round', 'predecessor_ordinal', 'source_scope_sha256',
        'refusal_ref', 'critic_subject_sha256', 'previous_candidate_sha256', 'failed_checks', 'objection',
        'evidence', 'unresolved_sha256', 'instructional_scope'
    } and correction['schema'] == SCHEMA and correction['task'] == task
        and correction['source_scope_sha256'] == source_scope_sha256, 'quote_correction_wire_identity')
    pricing = correction['evidence']['pricing']
    require(pricing['task'] == task and pricing['world'] == correction['world']
            and pricing['scope'] == 'AS_OF_PRICING_ONLY' and pricing['status'] == 'VERIFIED_FOR_PRICING'
            and pricing['verified_at'] <= pricing['priced_at'] < pricing['valid_to']
            and bool(correction['failed_checks']) and set(correction['failed_checks']) <= CHECKS,
            'quote_correction_wire_evidence')


def disposition(prior, value):
    return ('WAITING_FOR_PROGRESS' if prior and prior['unresolved_sha256'] == value['unresolved_sha256']
            else 'CORRECTION_READY')


def checkpoint(preview, binding, refusal, ledger, prior):
    task, rid = binding['task_id'], binding['round_id']
    read = lambda path: pilot_layout.read(preview.project, path)
    evidence = {k: v for k, v in refusal.items() if k != 'proof_ref'}
    value = derive(evidence, refusal['proof_ref'], binding, preview.store.state['tasks'][task], ledger, read, prior)
    if value is None:
        return 'WAITING_FOR_EVIDENCE'
    state = disposition(prior, value)
    raw = canonical(dict(status=state, correction=value, submission_ref=json.loads(preview.submission_refs[task])))
    locator = name(task, rid)
    try:
        g.exclusive(preview.project, locator, raw)
    except FileExistsError:
        require(g.read(preview.project, locator) == raw, 'quote_correction_conflicting_duplicate')
    return state


def from_starts(read, row, starts, ledger):
    from .pilot_station_evidence import read_witness
    require(bool(starts), 'quote_correction_requires_predecessor')
    prior = None
    for binding in starts:
        data = json.loads(read(name(binding['task_id'], binding['round_id'])))
        require(set(data) == {'status', 'correction', 'submission_ref'}, 'quote_correction_checkpoint_shape')
        value = data['correction']
        ref = value['refusal_ref']
        require(derive(read_witness(ref, read), ref, binding, row, ledger, read, prior) == value,
                'quote_correction_reconstructed_evidence')
        require(data['status'] == disposition(prior, value), 'quote_correction_progress_disposition')
        prior = value
    return data, prior


def predecessor(read, row, binding, ledger):
    ordinal = binding['normal_round_scope']['history_ordinal']
    starts = [e['operation_round'] for e in row['history'] if e['kind'] == 'ROUND_STARTED']
    require(1 < ordinal <= len(starts) and starts[ordinal - 1] == binding, 'quote_correction_successor_ordinal')
    return from_starts(read, row, starts[:ordinal - 1], ledger)


def pending(preview, task):
    from .pilot_station_evidence import read_witness
    read = lambda path: pilot_layout.read(preview.project, path)
    state = preview.store.state
    require(enabled(preview.project) and state['active_task_id'] is None and task in state['tasks'],
            'quote_correction_session_scope')
    row = state['tasks'][task]
    closing = {'FAILED':'ROUND_STOPPED_WITHOUT_RETRY','INTERRUPTED':'PROCESS_RESTART_INTERRUPTED'}
    require(row['status'] in closing and row['history'][-1]['kind'] == closing[row['status']]
            and not row['results'], 'quote_correction_not_pending')
    ledger = preview.client.budget.snapshot()
    require(ledger['active_attempt_id'] is None and preview.client.budget._task_round is None,
            'quote_correction_uncertain_or_active_round')
    starts = [e['operation_round'] for e in row['history'] if e['kind'] == 'ROUND_STARTED']
    require(0 < len(starts) < 10, 'quote_correction_finite_rounds')
    try:
        data, value = from_starts(read, row, starts, ledger)
    except FileNotFoundError as error:
        raise ValueError('quote_correction_no_authenticated_refusal') from error
    require(data['status'] == 'CORRECTION_READY', 'quote_correction_waiting_for_progress')
    ref = data['submission_ref']
    submission = read_witness(ref, read)
    op = starts[0]['normal_round_scope']['owner_operation_id']
    require(ref['path'] == 'review/pilot_sessions/' + op.replace('-', '') +
            '/child_evidence/preview_submission_' + ref['sha256'] + '.json'
            and submission['task_id'] == task and submission['owner_operation_id'] == op
            and submission['spec_sha256'] == digest(row['spec']), 'quote_correction_original_submission')
    return data, value, submission


def refresh_paths(correction):
    if correction is None:
        from . import green_quote
        return green_quote.REFRESH_REQUEST, green_quote.REFRESH_RESULT
    key = correction['predecessor_round'].split(':', 1)[1]
    require(re.fullmatch('[0-9a-f]{32}', key), 'quote_correction_refresh_locator')
    return 'state/green_quote_refresh_request_' + key + '.json', 'state/green_quote_refresh_result_' + key + '.json'


def renewed_kitchen(selected, menu_reply, kitchen, basis):
    """Authorize only the newly signed same-world evidence selected by this Architect."""
    from . import green_quote as quote, green_quote_peer as peer
    proof=menu_reply['proof']
    config=proof['config']
    original=selected['menu']['record']
    require(digest(config)==original['roster_sha256'],'quote_correction_kitchen_roster')
    require(set(kitchen)=={'request','envelopes','records'},'quote_correction_kitchen_shape')
    records=peer.verify_kitchen(kitchen['request'],kitchen['envelopes'],config)
    request=kitchen['request']['value']
    require(records==kitchen['records'] and basis['valid_from']<=request['issued_at']<basis['valid_to']
            and all(row['world']==original['world'] and basis['valid_from']<=row['captured_at']<basis['valid_to']
                    for row in records),'quote_correction_fresh_kitchen_join')
    effective=dict(selected)
    rows={row['type']:row for row in records}
    for kind in ('stock','recipe'):
        if kind not in selected:
            continue
        original_record=selected[kind]['record']
        row=rows['quote_'+kind]
        require(row['world']==original_record['world'] and row['evidence_sha256']!=original_record['evidence_sha256']
                and row['observed_at']>=original_record['observed_at'],'quote_correction_kitchen_observation')
        data=quote.document(row)
        span=dict(source_ref='quote-kitchen-current:'+row['evidence_sha256'],revision=1,
                  sha256=digest(data),start=0,end=len(data))
        effective[kind]=dict(span,quote=data.decode(),record=row,fragment_id='fragment:'+digest(span))
    return effective
