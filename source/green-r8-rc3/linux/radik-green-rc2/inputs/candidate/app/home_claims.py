"""Versioned personal Home evidence selections and one in-operation semantic correction."""
import json

from config import pilot_genesis as g
from .contracts import canonical, digest, require
from . import home_routing


VERSION = 'green.home.architect_sources.v01'
CORRECTED = 'green.home.architect_correction.v01'
MISSING = 'home_architect_required_source_unselected'


def catalog(material, spec):
    require(spec.topic == 'local_informational' and home_routing.source_choice_schema(material, spec),
            'home_architect_scope')
    turn_sha = spec.criterion.removeprefix(home_routing.CRITERION + ' Source ')
    spans = material['predecessor']['orchestrator']['evidence_requests']
    out = {}
    for row in material['sources']:
        field = 'turn_context' if row['sha256'] == turn_sha else 'source_' + str(1 + sum(k != 'turn_context' for k in out))
        selected = [s for s in spans if s['source_ref'] == row['source_ref']]
        require(selected and all(s in material['available_exact_spans'] for s in selected), 'home_architect_predecessor')
        out[field] = dict(source_ref=row['source_ref'], revision=row['revision'], sha256=row['sha256'],
                          fragments=[dict(fragment_id='fragment:' + digest(s), start=s['start'], end=s['end']) for s in selected])
    return out


def schema(catalogue, kinds):
    fields = {}
    for name, row in catalogue.items():
        item = dict(type='object', additionalProperties=False, required=['fragment_id','kind'], properties={
            'fragment_id': {'enum':[f['fragment_id'] for f in row['fragments']]},
            'kind': {'enum':['condition'] if name == 'turn_context' else list(kinds)}})
        fields[name] = {'anyOf':[{'type':'array','minItems':1,'maxItems':8,'items':item}, {'type':'null'}],
            'description': ('Select the Home fragment establishing question provenance and conversation context.'
                            if name == 'turn_context' else 'Select the admitted evidence for this source.') +
                           ' An accepted answer covers this source. Return null to explicitly report missing grounding.'}
    # The issuer and the transport reader rebuild this schema on opposite sides
    # of canonical JSON serialization. Arrays must have the same order on both.
    return dict(type='object', properties=fields, required=sorted(fields), additionalProperties=False)


def project(selections, material):
    by_source = {s['source_ref']:s for s in material['sources']}
    claims = []
    for name, row in material['home_claim_sources'].items():
        require(selections[name] is not None, MISSING)
        by_id = {fragment['fragment_id']:fragment for fragment in row['fragments']}
        raw = by_source[row['source_ref']]['text'].encode()
        for chosen in selections[name]:
            fragment = by_id[chosen['fragment_id']]
            start, end = fragment['start'], fragment['end']
            claims.append(dict(source_ref=row['source_ref'], sha256=row['sha256'], revision=row['revision'],
                               start=start, end=end, quote=raw[start:end].decode(), kind=chosen['kind']))
    return claims


def wire_refusal(material, value, schema):
    """Classify only a missing selection in an otherwise valid literal model reply."""
    from jsonschema import Draft202012Validator
    if not isinstance(value,dict) or not isinstance(value.get('claims'),dict):
        return None
    fields = material['home_claim_sources']
    missing = [name for name in fields if value['claims'].get(name) is None]
    if not missing:
        return None
    diagnostic = dict(value,claims={**{name:None for name in missing}, **value['claims']})
    if not Draft202012Validator(schema).is_valid(diagnostic):
        return None
    return [dict(field=name, source_ref=fields[name]['source_ref'], revision=fields[name]['revision'],
                 sha256=fields[name]['sha256']) for name in missing]


def verify_feedback(feedback, material):
    fields = material['home_claim_sources']
    home = fields['turn_context']['source_ref']
    turn = json.loads(next(s['text'] for s in material['sources'] if s['source_ref']==home))['turn_id']
    require(isinstance(feedback,dict) and set(feedback)=={'turn','task','source_scope_sha256','round','attempt',
            'refusal','missing','reason'} and feedback['reason']==MISSING and feedback['task']==material['task_id']
            and feedback['turn']==turn and feedback['source_scope_sha256']==material['source_scope_sha256']
            and bool(feedback['missing']) and all(m == dict(field=m['field'], **{k:fields[m['field']][k]
                for k in ('source_ref','sha256','revision')}) for m in feedback['missing']),
            'home_correction_context')


def capture(preview, controller, binding, error):
    """Read the genuine, finalized transport receipts for this exact task and refused Architect."""
    from . import home_owner_work
    run = controller.role_run
    request = run.pending if run else None
    if not request or request.role != 'architect' or str(error) not in (MISSING,'plan_completed_proposal_schema_invalid'):
        return None
    material = json.loads(request.context)
    if material['version'] not in (VERSION, CORRECTED):
        return None
    held = home_owner_work.ACTIVE.get()
    require(held and held[0]==preview.project and held[1]['role_case'] is None, 'home_correction_owner')
    ledger = preview.client.budget.snapshot()
    attempts = [a for a in ledger['attempts'] if a['round_binding']==binding]
    require(ledger['active_attempt_id'] is None and [a['role'] for a in attempts]==['orchestrator','architect']
            and attempts[0]['outcome']=='COMPLETED', 'home_correction_terminal_pair')
    attempt = attempts[1]
    aid = attempt['attempt_id']
    suffix = aid.split(':')[1]+'.json'
    prefix = preview.client.observation_directory+'/'
    refs = {r['path']:r for r in preview.client._evidence_refs}
    transport_ref = refs[prefix+'result_'+suffix]
    result = json.loads(g.checked_bytes(preview.project,transport_ref))
    literal_ref = refs[prefix+'public_output_'+suffix]
    literal = json.loads(g.checked_bytes(preview.project,literal_ref))
    require(result['public_output_ref']==literal_ref and result['terminal_observed'] is True and
            result['http_response']['status']==200 and result['http_retries']==0 and
            result['outcome']==attempt['outcome']==('COMPLETED' if str(error)==MISSING else 'FAILED')
            and result['context_sha256']==attempt['context_sha256']==literal['context_sha256']==digest(request.context.encode())
            and result['reservation_id']==literal['reservation_id']==aid and result['response_id']==literal['response_id']
            and result['role']==literal['role']=='architect' and literal['schema_sha256']==digest(request.schema_bytes)
            and digest(result['request_body'])==literal['wire_body_sha256']==digest(request.body)
            and literal['text_sha256']==digest(literal['text'].encode()), 'home_correction_transport')
    missing = wire_refusal(material,json.loads(literal['text']),json.loads(request.schema_bytes))
    if not missing:
        return None
    turn = held[1]['turn']
    task = run.spec.task_id
    evidence = dict(reason=MISSING, turn=turn, task=task, round=binding['round_id'], attempt=aid,
        operation=attempt['owner_operation_id'], missing=missing, source_scope_sha256=material['source_scope_sha256'],
        orchestrator=run.station_role_evidence('orchestrator'), transport=transport_ref, response=literal_ref,
        decision=held[1]['decision']['id'], submission=json.loads(preview.submission_refs[task]))
    require(evidence['operation']==held[1]['operation']==preview.operation['owner_operation_id'],
            'home_correction_operation')
    ref = preview.emit('preview_home_claim_refusal',evidence)
    return dict(reason=MISSING, turn=turn, task=task, round=binding['round_id'], attempt=aid, missing=missing,
                source_scope_sha256=evidence['source_scope_sha256'], refusal=ref)


def correction_ready(preview, task, feedback):
    """Require the same live submission, exact receipt bytes and closed first round."""
    from . import home_owner_work
    from .pilot_station_evidence import read_witness
    row = preview.store.state['tasks'][task]
    held = home_owner_work.ACTIVE.get()
    require(held and held[0]==preview.project and held[1]['role_case'] is None, 'home_correction_owner')
    starts=[h['operation_round'] for h in row['history'] if h['kind']=='ROUND_STARTED']
    require(len(starts)==1 and row['status']=='FAILED' and not row['results'] and
        row['history'][-1]['kind']=='ROUND_STOPPED_WITHOUT_RETRY' and
        starts[0]['round_id']==feedback['round'] and starts[0]['normal_round_scope']['history_ordinal']==1,
        'home_correction_round')
    ref=feedback['refusal']
    expected='review/pilot_sessions/'+preview.operation['owner_operation_id'].replace('-','')+'/child_evidence/'
    require(ref['path']==expected+'preview_home_claim_refusal_'+ref['sha256']+'.json','home_correction_refusal_locator')
    body=read_witness(ref,lambda name:g.read(preview.project,name))
    require(all(body[key]==feedback[key] for key in ('reason','turn','task','round','attempt','missing','source_scope_sha256'))
            and body['turn']==held[1]['turn'] and body['decision']==held[1]['decision']['id'] and
            body['operation']==held[1]['operation']==preview.operation['owner_operation_id']
            and body['submission']==json.loads(preview.submission_refs[task]),'home_correction_original_submission')
    raw=json.loads(g.checked_bytes(preview.project,body['transport']))
    literal=json.loads(g.checked_bytes(preview.project,body['response']))
    require(raw['public_output_ref']==body['response'] and raw['reservation_id']==literal['reservation_id']==body['attempt']
            and raw['terminal_observed'] is True and raw['http_response']['status']==200,'home_correction_changed')
    ledger=preview.client.budget.snapshot()
    require(not ledger['active_attempt_id'] and ledger['attempts'][-1]['attempt_id']==body['attempt'] and
            ledger['attempts'][-1]['round_binding']==starts[0], 'home_correction_ledger')
    home_owner_work.check(preview.project,held[1],reserved=True)
    d=held[1]['decision']
    return len(ledger['attempts'])+3<=d['start_count']+d['limit']
