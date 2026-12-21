"""Typed O/A/Work/C proposal chain for finite informational task profiles.

Only the configured transport can emit receipts. Native Work is bound between
Architect and Critic, and no proposal restores permission or performs an effect.
"""
from dataclasses import asdict, dataclass
import json
import re

from .contracts import canonical, digest, require
from .proposal import ProposalObservation
from . import typed_cart, home_claims, supplier_author_product
from .task_spec import TaskSpec, require_route

CONTEXT_VERSION = 'radik.dynamic.role_context.v01'
PIPELINE_VERSION = 'radik.dynamic.pipeline.v01'
ROLE_VERSIONS = {role: 'radik.dynamic.role.' + role + '.v01'
    for role in ('orchestrator', 'architect', 'critic')}
CRITIC_CONTEXT_VERSIONS = ('radik.dynamic.critic_context.v02', 'radik.dynamic.critic_delta_context.v02')
CRITIC_PROPOSAL_VERSION = 'radik.dynamic.role.critic.v02'
CRITIC_ASSESSMENT_VERSION = 'radik.dynamic.critic_assessment.v02'
CRITIC_SUBJECT_VERSION = 'radik.dynamic.critic_subject.v02'
CRITIC_TERMINAL_VERSION = 'radik.dynamic.critic_terminal_evidence.v02'
CRITIC_TERMINAL_FIELDS = ('value', 'outcome', 'context_sha256', 'response_id', 'reservation_id',
    'requested_model', 'requested_effort', 'requested_service_tier',
    'wire_body_sha256', 'transport_version', 'catalog_receipt_sha256')
HOST_CONTEXT_VERSION = 'radik.dynamic.role_context.v03'
HOST_CRITIC_CONTEXT_VERSION = 'radik.dynamic.critic_context.v03'
HOST_BINDING_VERSION = 'radik.dynamic.host_binding.v01'
HOST_CRITIC_ASSESSMENT_VERSION = 'radik.dynamic.critic_assessment.v03'
STATION_ARCHITECT_CONTEXT = 'radik.station.architect_fragments.v01'
STATION_ARCHITECT_V2 = 'radik.station.architect_fragments.v02'
STATION_ORCHESTRATOR_V3 = 'radik.station.orchestrator_evidence.v03'
STATION_ARCHITECT_V3 = 'radik.station.architect_fragments.v03'
STATION_CRITIC_V3 = 'radik.station.critic_claims.v03'
STATION_EVIDENCE_CONTEXTS = (STATION_ORCHESTRATOR_V3, STATION_ARCHITECT_V3, STATION_CRITIC_V3)
STATION_ARCHITECT_CONTEXTS = (STATION_ARCHITECT_CONTEXT, STATION_ARCHITECT_V2, STATION_ARCHITECT_V3)
STATION_CRITIC_CONTEXT = 'radik.station.critic_claims.v01'
STATION_CRITIC_V2 = 'radik.station.critic_claims.v02'
STATION_CRITIC_CONTEXTS = (STATION_CRITIC_CONTEXT, STATION_CRITIC_V2, STATION_CRITIC_V3)
FILE_TOPIC = 'green_file_investigation_v01'
FILE_ARCHITECT_CONTEXT = 'radik.green.file_architect.v01'
FILE_ARCHITECT_CORRECTION_CONTEXT = 'radik.green.file_architect_correction.v01'
FILE_ARCHITECT_CONTEXTS = (FILE_ARCHITECT_CONTEXT, FILE_ARCHITECT_CORRECTION_CONTEXT)
FILE_CRITIC_CONTEXT = 'radik.green.file_critic.v01'
HOST_CRITIC_VERSIONS = (HOST_CRITIC_CONTEXT_VERSION, FILE_CRITIC_CONTEXT) + STATION_CRITIC_CONTEXTS
CART_ARCHITECT_CONTEXT = 'radik.green.cart_architect_correction.v01'
HOST_CONTEXT_VERSIONS = (HOST_CONTEXT_VERSION, STATION_ORCHESTRATOR_V3, CART_ARCHITECT_CONTEXT, home_claims.VERSION, home_claims.CORRECTED) + FILE_ARCHITECT_CONTEXTS + STATION_ARCHITECT_CONTEXTS + HOST_CRITIC_VERSIONS
DYNAMIC_CONTEXT_VERSIONS = (CONTEXT_VERSION, 'radik.dynamic.role_context.v02') + CRITIC_CONTEXT_VERSIONS + HOST_CONTEXT_VERSIONS
CRITIC_CHECKS = ('source_binding', 'candidate_binding', 'profile_contract',
    'native_work_binding', 'uncertainty')
CLAIM_KINDS = ('support', 'contradiction', 'condition', 'exception', 'unknown')
ROUTES = ('short', 'decomposed', 'nested')
MAX_PRODUCT_BYTES = 16384
PRODUCT_LIMITS = {'max_serialized_utf8_bytes': MAX_PRODUCT_BYTES,
    'max_canonical_utf8_bytes': MAX_PRODUCT_BYTES, 'max_claims': 8,
    'max_uncertainty_chars': 280, 'max_uncertainty_utf8_bytes': 512,
    'max_statement_chars': 2048, 'max_statement_utf8_bytes': 2048,
    'max_quote_utf8_bytes': 2048,
    'instruction': 'Fit the entire JSON response, including keys, escaping and whitespace, within 16384 UTF-8 bytes. '
        'Individual field ceilings do not increase this joint limit. Select shorter exact spans when needed.'}
# The station Critic writes directly to the final case record, after native Work.
# Its commentary shares the wire product budget and never becomes a BSEP item.
STATION_CRITIC_LIMITS = {k: v for k, v in PRODUCT_LIMITS.items()
    if k not in ('max_uncertainty_chars', 'max_uncertainty_utf8_bytes')}


def available_exact_spans(sources):
    """Offer a finite partition into UTF-8 aligned byte ranges of at most 2KiB."""
    result = []
    for source in sources:
        raw = source['text'].encode('utf-8')
        start = 0
        while start < len(raw):
            end = min(start + 2048, len(raw))
            while end > start:
                try:
                    raw[start:end].decode('utf-8', errors='strict')
                    break
                except UnicodeDecodeError:
                    end -= 1
            require(start < end, 'dynamic_role_span_boundary')
            result.append(dict(source_ref=source['source_ref'], revision=source['revision'],
                sha256=source['sha256'], start=start, end=end))
            start = end
    return result


def station_fragments(material):
    """Name only exact UTF-8 fragments selected by the admitted predecessor."""
    offered = material['available_exact_spans']
    selected = material['predecessor']['orchestrator']['evidence_requests']
    if material['version'] == STATION_ARCHITECT_V3:
        from .bsep_station import selected_spans
        require(type(selected) is list and selected_spans(material['sources'][0], offered, selected) == selected,
                'station_architect_fragment_predecessor')
    else:
        require(type(selected) is list and 0 < len(selected) <= 8 and
                len({canonical(row) for row in selected}) == len(selected) and
                {canonical(row) for row in selected} <= {canonical(item) for item in offered},
                'station_architect_fragment_predecessor')
    return [dict(id='fragment:'+digest(row), **row) for row in selected]


def file_fragments(material):
    from .green_file_material import fragments
    selected = material['predecessor']['orchestrator']['evidence_requests']
    return [f for f in fragments(material['sources']) if any(
        f['source_ref']==s['source_ref'] and f['revision']==s['revision'] and f['sha256']==s['sha256']
        and s['start']<=f['start']<f['end']<=s['end'] for s in selected)]


def _copy(value):
    return json.loads(canonical(value))


def source_scope(sources):
    require(type(sources) in (list, tuple) and 1 <= len(sources) <= 4, 'dynamic_role_sources')
    result = []
    for row in sources:
        require(type(row) is dict and set(row) == {'source_ref', 'revision', 'sha256', 'text', 'observed_at'},
            'dynamic_role_source_shape')
        require(type(row['source_ref']) is str and type(row['revision']) is int and row['revision'] >= 1
            and type(row['text']) is str and 0 < len(row['text'].encode('utf-8')) <= 16384
            and '\x00' not in row['text'] and type(row['observed_at']) is int and row['observed_at'] >= 0
            and type(row['sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['sha256']) is not None
            and digest(row['text'].encode('utf-8')) == row['sha256'], 'dynamic_role_source_binding')
        result.append({key: row[key] for key in ('source_ref', 'revision', 'sha256')})
    require(len({row['source_ref'] for row in result}) == len(result), 'dynamic_role_source_duplicate')
    return sorted(result, key=lambda row: row['source_ref'])


def _object(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties),
        'additionalProperties': False}


def _string(maximum):
    return {'type': 'string', 'minLength': 1, 'maxLength': maximum}


def _context(value, role):
    if type(value) is str:
        value = json.loads(value)
    version = value.get('version') if type(value) is dict else None
    if version in STATION_EVIDENCE_CONTEXTS:
        from .pilot_station_evidence import EXHIBIT_CAPTURE
        require(version == dict(zip(('orchestrator','architect','critic'), STATION_EVIDENCE_CONTEXTS)).get(role)
                and value.get('topic') == 'station_shift_investigation_v02' and len(value.get('sources',())) == 1
                and json.loads(value['sources'][0]['text']).get('schema') == EXHIBIT_CAPTURE, 'station_role_evidence_scope')
    critic_v2 = version in CRITIC_CONTEXT_VERSIONS + HOST_CRITIC_VERSIONS
    if version in STATION_CRITIC_CONTEXTS:
        require(role == 'critic' and value.get('topic') == 'station_shift_investigation_v02',
                'station_critic_claim_scope')
    typed = version in ('radik.dynamic.role_context.v02', CRITIC_CONTEXT_VERSIONS[1]) + HOST_CONTEXT_VERSIONS
    extra = ({'source_successor'} if typed else set()) | ({'subject'} if critic_v2 else set())
    if value.get('topic')=='bank_merchant_fee_preview_v02':
        from .bank_tariff_case import wire
        wire(value.get('bank_author'),role)
        extra.add('bank_author')
    if version in (*FILE_ARCHITECT_CONTEXTS, FILE_CRITIC_CONTEXT):
        require(value.get('topic')==FILE_TOPIC and role==('architect' if version in FILE_ARCHITECT_CONTEXTS else 'critic'),
                'green_file_role_scope')
        if role=='architect':extra.add('admitted_fragments')
        if version==FILE_ARCHITECT_CORRECTION_CONTEXT:extra.add('correction')
    if version in (home_claims.VERSION, home_claims.CORRECTED):
        require(role == 'architect', 'home_architect_role')
        extra.add('home_claim_sources')
        if version == home_claims.CORRECTED:
            extra.add('correction')
    if version == CART_ARCHITECT_CONTEXT:
        require(role == 'architect' and value.get('topic') in ('local_informational', typed_cart.TOPIC), 'cart_correction_role_scope')
        extra.add('correction')
    if version in STATION_ARCHITECT_CONTEXTS:
        require(role == 'architect' and value.get('topic') == 'station_shift_investigation_v02',
                'station_architect_fragment_scope')
        extra.add('admitted_fragments')
    require(type(value) is dict and set(value) == extra | {'version', 'role', 'task_id', 'topic', 'task',
        'sources', 'policy', 'source_scope_sha256', 'available_exact_spans', 'span_unit', 'product_limits', 'intake',
        'predecessor', 'candidate', 'work'}
        and version in DYNAMIC_CONTEXT_VERSIONS and (not critic_v2 or role == 'critic')
        and value['role'] == role, 'dynamic_role_context')
    spec = TaskSpec.from_plain(value['task'])
    require(value['task_id'] == spec.task_id and value['topic'] == spec.topic
        and {row['source_ref'] for row in source_scope(value['sources'])} == set(spec.source_ids)
        and value['source_scope_sha256'] == digest(source_scope(value['sources'])),
        'dynamic_role_context_binding')
    limits = {} if version in STATION_EVIDENCE_CONTEXTS else STATION_CRITIC_LIMITS if version == STATION_CRITIC_V2 else PRODUCT_LIMITS
    if (spec.topic == typed_cart.TOPIC and version in HOST_CONTEXT_VERSIONS
            or supplier_author_product.scope(value) is not None):
        limits = {k:v for k,v in PRODUCT_LIMITS.items() if k!='instruction'}
    require(value['span_unit'] == 'UTF8_BYTE_OFFSETS' and value['available_exact_spans']
        == available_exact_spans(value['sources']) and value['product_limits'] == limits,
        'dynamic_role_available_spans')
    intake = value['intake']
    require(type(intake) is dict and set(intake) == {'intake_root_ref', 'intake_root_sha256',
        'task_spec_sha256', 'current_source_scope_sha256'} and type(intake['intake_root_ref']) is str
        and 0 < len(intake['intake_root_ref']) <= 256
        and all(type(intake[key]) is str and re.fullmatch('[0-9a-f]{64}',intake[key]) is not None
            for key in ('intake_root_sha256','task_spec_sha256','current_source_scope_sha256'))
        and intake['task_spec_sha256'] == digest(spec.plain())
        and intake['current_source_scope_sha256'] == value['source_scope_sha256'], 'dynamic_role_intake_context')
    policy = value['policy']
    require(type(policy) is dict and set(policy) == {'save_allowed', 'consent_ref', 'valid_to',
        'revision', 'workspace_ref'} and policy['save_allowed'] is False
        and (policy['consent_ref'] is None if typed else type(policy['consent_ref']) is str) and type(policy['valid_to']) is int
        and type(policy['revision']) is int and policy['revision'] >= 1
        and type(policy['workspace_ref']) is str, 'dynamic_role_no_effect_policy')
    if typed and value['source_successor'] is not None:
        transition=value['source_successor']
        require(type(transition) is dict and set(transition)=={'staged_ref','prior_result_id','prior_root_sha256',
            'route','retained_claims','changed_sources','contract'}
            and transition['route'] in ROUTES and type(transition['retained_claims']) is list
            and transition['contract']=='PRESERVE_EXACT_UNCHANGED_BRANCH_CLAIMS_OR_REQUIRE_NEW_INTAKE',
            'dynamic_role_source_successor_context')
        require_route(spec, transition['route'])
    if role == 'orchestrator':
        require(value['predecessor'] is None and value['candidate'] is None and value['work'] is None,
            'dynamic_role_initial_context')
    else:
        prior = value['predecessor']
        require(type(prior) is dict and set(prior) == {'family_ref', 'projection', 'orchestrator_sha256', 'orchestrator'}
            and type(prior['family_ref']) is str and type(prior['projection']) is dict
            and type(prior['orchestrator']) is dict and digest(prior['orchestrator']) == prior['orchestrator_sha256']
            and type(prior['orchestrator_sha256']) is str
            and re.fullmatch('[0-9a-f]{64}', prior['orchestrator_sha256']) is not None,
            'dynamic_role_family_context')
        require_route(spec, prior['projection'].get('route'))
        require((value['candidate'] is None and value['work'] is None) if role == 'architect'
            else type(value['candidate']) is dict and type(value['work']) is dict,
            'dynamic_role_downstream_context')
    if version in (home_claims.VERSION, home_claims.CORRECTED):
        require(value['home_claim_sources'] == home_claims.catalog(value, spec), 'home_architect_source_binding')
        if version == home_claims.CORRECTED:
            home_claims.verify_feedback(value['correction'], value)
    if version in STATION_ARCHITECT_CONTEXTS:
        require(canonical(value['admitted_fragments']) == canonical(station_fragments(value)),
                'station_architect_fragment_binding')
    if version in FILE_ARCHITECT_CONTEXTS:
        require(value['admitted_fragments']==file_fragments(value), 'green_file_fragment_predecessor')
    if version == FILE_ARCHITECT_CORRECTION_CONTEXT:
        from .green_quote_correction import wire
        wire(value['correction'], spec.task_id, value['source_scope_sha256'])
    if version == CART_ARCHITECT_CONTEXT:
        from .shared_cart_correction import wire
        wire(value['correction'], spec.task_id, value['source_scope_sha256'])
    if critic_v2:
        require(value['subject'] == critic_subject(spec, value['candidate'], value['work'], value['sources']),
            'dynamic_critic_context_subject')
    return value, spec


def critic_subject(spec, candidate, work, sources):
    return dict(version=CRITIC_SUBJECT_VERSION, task_id=spec.task_id,
        candidate_sha256=digest(candidate), work_sha256=digest(work),
        source_scope_sha256=digest(source_scope(sources)))


def closed_role_schema(role, context):
    """Rebuild the only permitted dynamic schema from the exact bounded context."""
    require(role in ROLE_VERSIONS, 'dynamic_role_name')
    material, spec = _context(context, role)
    if material['version'] in STATION_EVIDENCE_CONTEXTS:
        from . import bsep_station
        return bsep_station.schema(role, material, spec)
    if spec.topic == typed_cart.TOPIC and material['version'] in HOST_CONTEXT_VERSIONS:
        return typed_cart.schema(role,material,CRITIC_CHECKS,CLAIM_KINDS)
    supplier_scope = supplier_author_product.scope(material)
    if supplier_scope is not None:
        return supplier_author_product.schema(material, supplier_scope, CLAIM_KINDS)
    critic_v2 = material['version'] in CRITIC_CONTEXT_VERSIONS
    common = {'version': {'const': CRITIC_PROPOSAL_VERSION if critic_v2 else ROLE_VERSIONS[role]}, 'task_id': {'const': spec.task_id},
        'profile': {'const': spec.profile}, 'criterion': {'const': spec.criterion}}
    route_schema = {'enum': list(ROUTES)} if spec.required_route is None else {'const': spec.required_route}
    if role in ('orchestrator', 'architect'):
        common['source_scope_sha256'] = {'const': material['source_scope_sha256']}
        span = {'source_ref': {'enum': list(spec.source_ids)}, 'revision': {'type': 'integer', 'minimum': 1},
            'sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
            'start': {'type': 'integer', 'minimum': 0, 'maximum': 16384},
            'end': {'type': 'integer', 'minimum': 1, 'maximum': 16384}}
        from .station_shift_domain import TOPIC as SHIFT_TOPIC, CHECKS
        if spec.topic == SHIFT_TOPIC:
            field = 'station_needs' if role == 'orchestrator' else 'station_checks'
            common[field] = {'type': 'array', 'maxItems': len(CHECKS), 'uniqueItems': True,
                'items': {'enum': list(CHECKS)}, 'description': 'Select useful observed checks. Empty defers. P2 is a separate loop. Distinct physical P1 origins are needed for P1 corroboration. Select the complete window in the source spans.'}
        if spec.topic == FILE_TOPIC:
            from . import green_quote
            quote = green_quote.is_quote(material['sources'])
            if role=='orchestrator':
                common['file_operation']=({'enum':['assess_quote','defer'],
                    'description':'Choose whether the question and available records support an informational quote, including a conditional quote. Select the relevant offered source spans.'}
                    if quote else {'enum':['aggregate_units','defer'],
                    'description':'Choose whether the task and evidence justify adding usable inventory in pieces. Select the relevant source spans.'})
            else:
                ids=[f['fragment_id'] for f in file_fragments(material)]
                require(ids,'green_file_no_projected_fragments')
                common['file_check']={'enum':['check_stock_quote' if quote else 'reconcile_units','defer'],
                    'description':'Request reconciliation only if the selected records answer the question.'}
                common['selection']=_object({'left':{'enum':ids,'description':'Direct piece contribution.'},
                    'right':{'enum':ids,'description':'Independent second stock record.'},
                    'packing':{'enum':[None,*ids],'description':'Select the matching unit conversion when needed, otherwise null.'}})
                if quote:
                    common['selection']=_object({
                        name:{'enum':[None,*[f['fragment_id'] for f in file_fragments(material) if f['record']['type']==kind]],
                              'description':description}
                        for name,kind,description in zip(('left','right','packing'),green_quote.KINDS,
                             ('Current menu evidence, if available.', 'Relevant kitchen availability observation, if available.',
                              'Relevant recipe evidence, if available.'),strict=True)})
        if role == 'orchestrator':
            from .home_routing import source_choice_schema
            home_schema = source_choice_schema(material, spec)
            if home_schema is not None:
                common['home_source'] = home_schema
                from . import route_pair_wire, preference_roles as pref
                request=route_pair_wire.source(material)
                if request and request['schema']==pref.DIRECT:
                    common['preference_return']=pref.schema(request,_object,lambda values:dict(type='string',enum=values))
            from .pilot_station_evidence import CONNECTED_TOPIC
            if spec.topic == CONNECTED_TOPIC:
                route_schema = {'const': 'short'}
                common['station_check'] = {'enum': ['interval_balance', 'defer'],
                    'description': 'Use interval_balance when the window and question justify checking flow and inventory. Include every available span of the sole station source for this check. Otherwise defer and state what remains open.'}
            common.update(route=route_schema, evidence_requests={'type': 'array',
                'minItems': len(spec.source_ids), 'maxItems': 8,
                'items': {'enum': material['available_exact_spans']}}, uncertainty=_string(280))
        else:
            if material['version'] in FILE_ARCHITECT_CONTEXTS:
                span = {'fragment_id': {'enum': [f['fragment_id'] for f in material['admitted_fragments']]},
                        'kind': {'enum': list(CLAIM_KINDS)}}
            elif material['version'] in STATION_ARCHITECT_CONTEXTS:
                span = {'fragment_id': {'enum': [r['id'] for r in material['admitted_fragments']],
                    'description': 'Choose one admitted fragment by its exact ID. The host supplies its quote and byte offsets.'},
                    'kind': {'enum': list(CLAIM_KINDS)}}
            else:
                span.update(quote=_string(2048), kind={'enum': list(CLAIM_KINDS)})
            common.update(claims={'type': 'array', 'minItems': 1, 'maxItems': 8, 'items': _object(span)},
                statement=_string(2048), uncertainty=_string(280),
                program=_object({'route': route_schema, 'optional_exceptions': {'type': 'boolean'}}))
    else:
        if material['work'] and 'local_training_intents' in material['work']:
            from .station_shift_grant import MOCK_ACTIONS
            require(spec.topic=='station_shift_investigation_v02' and set(material['work']['local_training_intents'])==set(MOCK_ACTIONS),
                    'station_training_proposal_profile')
            common['station_action']={'enum':list(MOCK_ACTIONS),'description':'Propose a local training response to the measured evidence. Use monitor for insufficient evidence. A local policy can permit a reversible simulated P1 pause only on a current site alarm or a corroborated operating condition. The proposal grants no permission.'}
        if not critic_v2:
            common.update(candidate_sha256={'const': digest(material['candidate'])},
                work_sha256={'const': digest(material['work'])})
        common.update(verdict={'enum': ['ACCEPT', 'REVISE']},
            checks={'type': 'array', 'minItems': len(CRITIC_CHECKS), 'maxItems': len(CRITIC_CHECKS),
                'items': _object({'name': {'enum': list(CRITIC_CHECKS)}, 'passed': {'type': 'boolean'}})},
            supporting_claims={'type': 'array', 'minItems': 0, 'maxItems': 8,
                'uniqueItems': True, 'items': {'type': 'integer', 'minimum': 0, 'maximum': 7}},
            uncertainty=_string(280))
        if material['version'] == STATION_CRITIC_V2:
            common['uncertainty'] = {'type': 'string', 'minLength': 1}
        if material['version'] in (*STATION_CRITIC_CONTEXTS, FILE_CRITIC_CONTEXT):
            count = len(material['candidate']['claims'])
            require(1 <= count <= 8, 'station_critic_claim_count')
            common['supporting_claims'].update(maxItems=count,
                description='Indexes of the accepted candidate claims, starting at zero. Use [] for none.')
            common['supporting_claims']['items']['maximum'] = count - 1
    if spec.topic=='bank_merchant_fee_preview_v02':
        require(role in ('orchestrator','architect'),'bank_only_author_roles')
        common['wat']={'type':'string','minLength':1,'maxLength':4096,
            'description':'Write the complete ASCII WebAssembly text module implementing WHAT and HOW. Return the source itself in this field. Numeric local indexes only. For a correction, use the prior exam diagnostic.'}
    if material['version'] in (home_claims.VERSION, home_claims.CORRECTED):
        common['claims'] = home_claims.schema(material['home_claim_sources'], CLAIM_KINDS)
    transition=material.get('source_successor')
    if transition is not None:
        if role=='orchestrator':common['route']={'const':transition['route']}
        elif role=='architect':common['program']['properties']['route']={'const':transition['route']}
    if material['version'] in HOST_CONTEXT_VERSIONS:
        for key in ('version', 'task_id', 'profile', 'criterion', 'source_scope_sha256',
                'candidate_sha256', 'work_sha256'):
            common.pop(key, None)
    return _object(common)


def validate_product(role, value, context):
    """Validate source spans and predecessor reads beyond JSON schema shape."""
    from jsonschema import Draft202012Validator
    material, spec = _context(context, role)
    if material['version'] in HOST_CONTEXT_VERSIONS:
        return _semantic_product(role, value, material, spec)
    schema = closed_role_schema(role, material)
    require(type(value) is dict and len(canonical(value)) <= MAX_PRODUCT_BYTES,
        'dynamic_role_product_total_byte_budget')
    require(not list(Draft202012Validator(schema).iter_errors(value)), 'dynamic_role_product_schema')
    text_keys = ('uncertainty',) + (('statement',) if role == 'architect' else ())
    for key in text_keys:
        require(len(value[key].encode('utf-8')) <= (2048 if key == 'statement' else 512)
            and bool(value[key].strip()) and '\x00' not in value[key], 'dynamic_role_product_text_budget')
    if role in ('orchestrator', 'architect'):
        sources = {row['source_ref']: row for row in material['sources']}
        spans = value['evidence_requests' if role == 'orchestrator' else 'claims']
        require(len({canonical(row) for row in spans}) == len(spans), 'dynamic_role_duplicate_span')
        for span in spans:
            row = sources[span['source_ref']]
            raw = row['text'].encode('utf-8')
            require(span['revision'] == row['revision'] and span['sha256'] == row['sha256']
                and 0 <= span['start'] < span['end'] <= len(raw), 'dynamic_role_exact_source_span')
            try:
                quote = raw[span['start']:span['end']].decode('utf-8', errors='strict')
            except UnicodeDecodeError:
                raise ValueError('dynamic_role_span_boundary') from None
            if role == 'architect':
                require(span['quote'] == quote
                    and len(span['quote'].encode('utf-8')) <= 2048, 'dynamic_role_exact_quote')
                require(any(prior['source_ref'] == span['source_ref'] and prior['start'] <= span['start']
                    and span['end'] <= prior['end'] for prior in material['predecessor']['orchestrator']['evidence_requests']),
                    'dynamic_role_architect_projected_span')
        require({span['source_ref'] for span in spans} == set(spec.source_ids),
            'dynamic_role_all_sources_read')
        if role == 'architect':
            require(value['program']['route'] == material['predecessor']['projection']['route'],
                'dynamic_role_route_binding')
    else:
        _validate_critic_checks(value, material)
    transition=material.get('source_successor')
    if transition is not None and role=='architect':
        changed=set(transition['changed_sources'])
        require([claim for claim in value['claims'] if claim['source_ref'] not in changed]==transition['retained_claims'],
            'dynamic_role_retained_claims_changed')
    return _copy(value)


def _validate_critic_checks(value, material):
    require(tuple(check['name'] for check in value['checks']) == CRITIC_CHECKS
        and all(index < len(material['candidate']['claims']) for index in value['supporting_claims']),
        'dynamic_role_critic_reads')
    require(value['verdict'] != 'ACCEPT' or all(check['passed'] for check in value['checks']),
        'dynamic_role_critic_acceptance')


def _legacy_material(role, material):
    """Exact old native semantic input, never an edited model observation."""
    result = _copy(material)
    if result['version'] in (*STATION_ARCHITECT_CONTEXTS, *FILE_ARCHITECT_CONTEXTS):
        del result['admitted_fragments']
    if result['version'] in (home_claims.VERSION, home_claims.CORRECTED):
        del result['home_claim_sources']
    if result['version'] in (FILE_ARCHITECT_CORRECTION_CONTEXT, CART_ARCHITECT_CONTEXT, home_claims.CORRECTED):
        del result['correction']
    result['version'] = CRITIC_CONTEXT_VERSIONS[1] if role == 'critic' else 'radik.dynamic.role_context.v02'
    return result


def _semantic_product(role, value, material, spec):
    from jsonschema import Draft202012Validator
    # Host-owned fields never appear on the new wire. Native semantic input keeps
    # its established contract; provenance explicitly names host materialization.
    product = dict(version=CRITIC_PROPOSAL_VERSION if role == 'critic' else ROLE_VERSIONS[role],
        task_id=spec.task_id, profile=spec.profile, criterion=spec.criterion)
    if role != 'critic':
        product['source_scope_sha256'] = material['source_scope_sha256']
    if material['version'] in STATION_EVIDENCE_CONTEXTS:
        from . import bsep_station
        return dict(product, **bsep_station.project(role, value, material, spec))
    require(type(value) is dict and len(canonical(value)) <= MAX_PRODUCT_BYTES
        and not list(Draft202012Validator(closed_role_schema(role, material)).iter_errors(value)),
        'dynamic_role_semantic_body_schema')
    if spec.topic == typed_cart.TOPIC:
        projected = typed_cart.project(role, value, material, CRITIC_CHECKS)
        selected = projected.pop('cart', None)
        product.update(projected)
        legacy = _legacy_material(role, material)
        legacy['product_limits'] = PRODUCT_LIMITS
        product = validate_product(role, product, legacy)
        if role == 'architect':
            product['cart'] = selected
        return product
    product.update(_copy(value))
    if material['version'] in (home_claims.VERSION, home_claims.CORRECTED):
        product['claims'] = home_claims.project(value['claims'], material)
        typed_scope = supplier_author_product.scope(material)
        if typed_scope is not None:
            field = supplier_author_product.return_field(typed_scope[0])
            artifact = product.pop(field)
            legacy = _legacy_material(role, material)
            legacy['product_limits'] = PRODUCT_LIMITS
            product = validate_product(role, product, legacy)
            product[field] = artifact
            require(len(canonical(product)) <= MAX_PRODUCT_BYTES, 'supplier_author_product_budget')
            return product
    if material['version'] == STATION_CRITIC_V2:
        require(bool(value['uncertainty'].strip()) and '\x00' not in value['uncertainty'],
                'dynamic_role_product_text_budget')
        _validate_critic_checks(value, material)
        return product
    if material['version'] in (*STATION_ARCHITECT_CONTEXTS, *FILE_ARCHITECT_CONTEXTS):
        file_mode = material['version'] in FILE_ARCHITECT_CONTEXTS
        id_key = 'fragment_id' if file_mode else 'id'
        by_id = {row[id_key]: row for row in material['admitted_fragments']}
        sources = {s['source_ref']: s['text'].encode('utf-8') for s in material['sources']}
        claims = []
        if material['version'] in (STATION_ARCHITECT_CONTEXT, *FILE_ARCHITECT_CONTEXTS):
            # These two profiles require distinct fragment IDs.
            require(len({r['fragment_id'] for r in value['claims']}) == len(value['claims']),
                    'station_architect_duplicate_fragment')
        # V2 coalesces identical typed selections in first-appearance order.
        # V1's stricter predicate above has already rejected every repeated ID.
        # The original wire list stays intact for both versions.
        seen = set()
        for selected in value['claims']:
            identity = selected['fragment_id'], selected['kind']
            if identity in seen:
                continue
            seen.add(identity)
            row = by_id[selected['fragment_id']]
            span = {k:row[k] for k in ('source_ref','revision','sha256','start','end')}
            raw = sources[row['source_ref']][row['start']:row['end']]
            claims.append(dict(**span, quote=raw.decode('utf-8'), kind=selected['kind']))
        if file_mode and value['file_check'] in ('reconcile_units','check_stock_quote'):
            selected = set(value['selection'].values())-{None}
            require(selected <= {c['fragment_id'] for c in value['claims']},'green_file_selection_unclaimed')
        product['claims'] = claims
        require(len(canonical(product)) <= MAX_PRODUCT_BYTES, 'station_architect_materialized_claim_budget')
    return validate_product(role, product, _legacy_material(role, material))


def _host_binding(request, observation, wire_profile):
    """Called only after live request/receipt origin checks; data is replay-only."""
    material, spec = _context(request.context, request.role)
    require(material['version'] in HOST_CONTEXT_VERSIONS, 'dynamic_host_context_version')
    product = validate_product(request.role, observation.value, material)
    binding = dict(version=HOST_BINDING_VERSION, role=request.role,
        stage=('orchestrator', 'architect', 'critic').index(request.role),
        task_spec_sha256=digest(spec.plain()), source_scope_sha256=material['source_scope_sha256'],
        predecessor_sha256=digest(material['predecessor']),
        request=dict(context=request.context, wire_profile=_copy(wire_profile),
            schema_sha256=digest(request.schema_bytes), body_sha256=digest(request.body)),
        observation=critic_terminal_evidence(observation), product_sha256=digest(product))
    validate_host_binding(binding, product=product)
    return binding


def validate_host_binding(binding, *, product=None):
    """Verify a historical data join. This never restores live request authority."""
    from .openai_plan_transport import build_request_body, TRANSPORT_VERSION
    require(type(binding) is dict and set(binding) == {'version', 'role', 'stage',
        'task_spec_sha256', 'source_scope_sha256', 'predecessor_sha256', 'request',
        'observation', 'product_sha256'} and binding['version'] == HOST_BINDING_VERSION
        and binding['role'] in ROLE_VERSIONS
        and binding['stage'] == ('orchestrator', 'architect', 'critic').index(binding['role']),
        'dynamic_host_binding_shape')
    role, request = binding['role'], binding['request']
    require(type(request) is dict and set(request) == {'context', 'wire_profile',
        'schema_sha256', 'body_sha256'}, 'dynamic_host_request_shape')
    context, spec = _context(request['context'], role)
    require(context['version'] in HOST_CONTEXT_VERSIONS
        and (context['version'] in HOST_CRITIC_VERSIONS) == (role == 'critic')
        and binding['task_spec_sha256'] == digest(spec.plain())
        and binding['source_scope_sha256'] == context['source_scope_sha256']
        and binding['predecessor_sha256'] == digest(context['predecessor']),
        'dynamic_host_binding_context')
    schema = closed_role_schema(role, context)
    body = build_request_body(role=role, context=request['context'], output_schema=schema,
        profile=request['wire_profile'])
    require(request['schema_sha256'] == digest(schema) and request['body_sha256'] == digest(body),
        'dynamic_host_binding_request')
    observation = binding['observation']
    require(type(observation) is dict and set(observation) == set(CRITIC_TERMINAL_FIELDS)
            | {'version', 'full_observation_sha256'}
        and observation['version'] == CRITIC_TERMINAL_VERSION
        and observation['outcome'] == 'COMPLETED' and observation['transport_version'] == TRANSPORT_VERSION
        and observation['context_sha256'] == digest(request['context'].encode('utf-8'))
        and observation['wire_body_sha256'] == digest(body)
        and observation['requested_model'] == request['wire_profile']['model']
        and observation['requested_effort'] == request['wire_profile']['effort']
        and observation['requested_service_tier'] == request['wire_profile']['service_tier']
        and all(type(observation[k]) is str and re.fullmatch('[0-9a-f]{64}', observation[k])
            for k in ('full_observation_sha256', 'catalog_receipt_sha256'))
        and all(type(observation[k]) is str and bool(observation[k]) for k in ('reservation_id', 'response_id')),
        'dynamic_host_binding_receipt')
    actual = validate_product(role, observation['value'], context)
    require(binding['product_sha256'] == digest(actual)
        and (product is None or canonical(actual) == canonical(product)), 'dynamic_host_binding_product')
    return actual


def host_provenance(binding):
    product = validate_host_binding(binding)
    observation = binding['observation']
    spec = TaskSpec.from_plain(json.loads(binding['request']['context'])['task'])
    return dict(producer_kind='HOST_BOUND_' + binding['role'].upper() + '_EMITTED',
        role=binding['role'], task_id=spec.task_id, context_sha256=observation['context_sha256'],
        response_id=observation['response_id'], reservation_id=observation['reservation_id'],
        wire_body_sha256=observation['wire_body_sha256'],
        observation_sha256=observation['full_observation_sha256'], product_sha256=digest(product),
        binding=_copy(binding))


def _compact_host_provenance(provenance):
    # The reconstructable binding is stored once in pipeline provenance. The
    # Root assessment names its exact identity instead of expanding that tree.
    return dict({k:v for k,v in provenance.items() if k != 'binding'},
        binding_sha256=digest(provenance['binding']))


def _host_critic_request(request, wire_profile):
    return dict(role='critic', context_sha256=digest(request.context.encode('utf-8')),
        wire_profile=_copy(wire_profile), schema_sha256=digest(request.schema_bytes),
        body_sha256=digest(request.body))


@dataclass(frozen=True)
class DynamicRoleRequest:
    _run: object
    role: str
    context: str
    schema_bytes: bytes
    body: bytes
    _issue_key: object

    def validate(self, *, sender, role, context, output_schema, body):
        return self._run.validate_request(self, sender=sender, role=role, context=context,
            output_schema=output_schema, body=body)

    def emit(self, *, sender, observation, body):
        return self._run.emit(self, sender=sender, observation=observation, body=body)


class DynamicRoleRun:
    """One source-bound proposal round; native execution remains in its controller."""
    def __init__(self, controller, spec, sources):
        from .openai_plan_transport import OpenAIPlanTransport
        from .dynamic_native import DynamicDocumentController
        require(type(controller) is DynamicDocumentController and type(spec) is TaskSpec
            and isinstance(controller.client, OpenAIPlanTransport),
            'dynamic_role_owned_transport')
        self.controller, self.spec, self.sender = controller, spec, controller.client
        self._wire_profile = canonical(self.sender.request_profile())
        self._intake = canonical(controller.intake_context())
        self._quote_correction = getattr(controller,'quote_correction',None)
        self._cart_correction = getattr(controller, 'cart_correction', None)
        self.sources, self.policy = _copy(sources), _copy(controller.current_policy())
        require({row['source_ref'] for row in source_scope(self.sources)} == set(spec.source_ids),
            'dynamic_role_task_sources')
        self.started_at = self.last_time = controller.now()
        self.stage, self.pending, self.family = 0, None, None
        self._family_identity, self._work, self._work_plain = None, None, None
        self._products, self._receipts, self._requests, self._provenance = {}, {}, {}, {}
        self._issue_key = object()
        self._bindings = {}
        self._critic_subject = self._critic_assessment = None
        self._critic_assessment_used = False

    @property
    def candidate(self):
        require('architect' in self._products, 'dynamic_role_candidate_missing')
        return json.loads(self._products['architect'])

    @property
    def critic(self):
        require(self.stage == 3, 'dynamic_role_critic_missing')
        require(self._critic_assessment is not None, 'dynamic_critic_assessment_missing')
        return json.loads(self._critic_assessment)

    @property
    def provenance(self):
        return _copy(dict(version=PIPELINE_VERSION, **self._provenance))

    def current(self):
        now = self.controller.now()
        require(type(now) is int and self.last_time <= now < self.controller.role_deadline(self.started_at),
            'dynamic_role_time')
        self.last_time = now
        require(canonical(self.controller.intake_context()) == self._intake,'dynamic_role_intake_changed')
        require(canonical(self.sender.request_profile()) == self._wire_profile,
            'dynamic_role_model_settings_changed')
        current = self.controller.source_reader()
        require(source_scope(current) == source_scope(self.sources)
            and {row['source_ref']: row['text'] for row in current}
                == {row['source_ref']: row['text'] for row in self.sources}, 'dynamic_role_current_sources')
        require(self.controller.current_policy() == self.policy, 'dynamic_role_current_policy')
        for role, (observation, frozen) in self._receipts.items():
            request = self._requests[role]
            require(type(request) is DynamicRoleRequest and request._run is self
                and request._issue_key is self._issue_key and request.role == role,
                'dynamic_role_consumed_request_origin')
            require(canonical(asdict(observation)) == frozen
                and self.sender._emitted_for(self._requests[role], observation, self._requests[role].body),
                'dynamic_role_receipt_origin')
            if role in self._products:
                if role in self._bindings:
                    binding = _host_binding(self._requests[role], observation, json.loads(self._wire_profile))
                    require(canonical(binding) == self._bindings[role]
                        and canonical(validate_host_binding(binding)) == self._products[role]
                        and host_provenance(binding) == self._provenance[role], 'dynamic_role_product_mutated')
                else:
                    require(canonical(observation.value) == self._products[role], 'dynamic_role_product_mutated')
        if self.stage > 0:
            from .dynamic_semantics import validate_current_family
            require(self.family is self._family_identity and self.family is not None,
                'dynamic_role_family_identity')
            validate_current_family(self.family, current, policy=self.policy, now=now)
            require(self.family.scope['task'] == self.spec.plain()
                and self.family.scope['root_id'] == self.controller.root_id
                and self.family.product == json.loads(self._products['orchestrator'])
                and self.family.provenance == self._provenance['orchestrator'],
                'dynamic_role_family_predecessor')
        if self._work is not None:
            self._work.validate(self.spec, self.candidate, self.family)
            require(canonical(self._work.plain()) == self._work_plain, 'dynamic_role_work_mutated')
        return now

    def expected(self, role):
        require(self.stage < 3 and role == ('orchestrator', 'architect', 'critic')[self.stage],
            'dynamic_role_stage_order')
        predecessor = None if role == 'orchestrator' else dict(family_ref=self.family.family_ref,
            projection=_copy(self.family.projection), orchestrator_sha256=digest(self._products['orchestrator']),
            orchestrator=json.loads(self._products['orchestrator']))
        if role == 'critic':
            require(self._work is not None and self._work_plain is not None, 'dynamic_role_actual_work_required')
        context = dict(version=CONTEXT_VERSION, role=role, task_id=self.spec.task_id, topic=self.spec.topic,
            task=self.spec.plain(), sources=self.sources, policy=self.policy,
            source_scope_sha256=digest(source_scope(self.sources)),
            available_exact_spans=available_exact_spans(self.sources), span_unit='UTF8_BYTE_OFFSETS',
            product_limits=PRODUCT_LIMITS, intake=json.loads(self._intake), predecessor=predecessor,
            candidate=self.candidate if role == 'critic' else None,
            work=json.loads(self._work_plain) if role == 'critic' else None)
        if self.controller.informational_delta:
            context.update(version='radik.dynamic.role_context.v02',source_successor=self.controller.source_successor_context())
        from .pilot_station_evidence import CONNECTED_TOPIC
        from .station_shift_domain import TOPIC as SHIFT_TOPIC
        host_context = self.controller.informational_delta or self.spec.topic in (CONNECTED_TOPIC, SHIFT_TOPIC, FILE_TOPIC)
        if host_context:
            context.update(version=HOST_CONTEXT_VERSION, source_successor=self.controller.source_successor_context())
        if self.spec.topic=='bank_merchant_fee_preview_v02':
            context['bank_author']=self.controller.bank_author()
        if self.spec.topic == SHIFT_TOPIC and len(self.sources) == 1:
            from .pilot_station_evidence import EXHIBIT_CAPTURE
            if json.loads(self.sources[0]['text']).get('schema') == EXHIBIT_CAPTURE:
                context.update(version=STATION_EVIDENCE_CONTEXTS[self.stage], product_limits={})
                if role == 'architect':
                    context.update(admitted_fragments=station_fragments(context))
        if self.spec.topic==FILE_TOPIC:
            if role=='architect':
                context.update(version=FILE_ARCHITECT_CONTEXT,admitted_fragments=file_fragments(context))
                if self._quote_correction is not None:
                    require(self._quote_correction==self.controller.quote_correction,'green_file_correction_changed')
                    context.update(version=FILE_ARCHITECT_CORRECTION_CONTEXT,
                                   correction=json.loads(self._quote_correction))
                    _context(context,role)
            elif role=='critic':
                context['version']=FILE_CRITIC_CONTEXT
        if role == 'architect' and host_context and self.spec.topic == 'local_informational':
            from .home_routing import source_choice_schema
            if source_choice_schema(context, self.spec) is not None:
                context.update(version=home_claims.VERSION, home_claim_sources=home_claims.catalog(context, self.spec))
                correction = getattr(self.controller, 'home_correction', None)
                if correction is not None:
                    context.update(version=home_claims.CORRECTED, correction=json.loads(correction))
        if role == 'architect' and self._cart_correction is not None:
            require(host_context and self._cart_correction == self.controller.cart_correction,
                    'cart_correction_live_context_changed')
            context.update(version=CART_ARCHITECT_CONTEXT, correction=json.loads(self._cart_correction))
        if role == 'critic':
            if context['version'] not in (*STATION_CRITIC_CONTEXTS, FILE_CRITIC_CONTEXT):
                context['version'] = HOST_CRITIC_CONTEXT_VERSION if host_context else CRITIC_CONTEXT_VERSIONS[0]
            context['subject'] = critic_subject(self.spec, self.candidate, json.loads(self._work_plain), self.sources)
        if self.spec.topic == typed_cart.TOPIC or supplier_author_product.scope(context) is not None:
            context['product_limits'] = {k:v for k,v in PRODUCT_LIMITS.items() if k!='instruction'}
        if context['version'] not in STATION_EVIDENCE_CONTEXTS:
            require(len(canonical(context)) <= 131072, 'dynamic_role_context_budget')
        return canonical(context).decode('utf-8'), closed_role_schema(role, context)

    def issue(self, role):
        from .openai_plan_transport import build_request_body
        require(self.pending is None, 'dynamic_role_pending')
        self.current()
        context, schema = self.expected(role)
        request = DynamicRoleRequest(self, role, context, canonical(schema),
            build_request_body(role=role, context=context, output_schema=schema,
                profile=json.loads(self._wire_profile)), self._issue_key)
        if role == 'critic':
            require(self._critic_subject is None, 'dynamic_critic_subject_already_issued')
            # Necessary serialized fields must fit the existing result cap
            # before spending a Critic reservation; no context is dropped.
            minimum = dict(subject=json.loads(context)['subject'], request=dict(role='critic',
                context=context, wire_profile=json.loads(self._wire_profile),
                schema_sha256=digest(request.schema_bytes), body_sha256=digest(request.body)))
            if json.loads(context)['version'] != STATION_CRITIC_V3:
                require(len(canonical(minimum)) + len(self._work_plain) + len(self._products['architect'])
                    + len(canonical(self._provenance)) <= 131072, 'dynamic_critic_persistence_minimum_budget')
            self._critic_subject = canonical(json.loads(context)['subject'])
        self.pending = request
        return request

    def validate_request(self, request, *, sender, role, context, output_schema, body):
        from .openai_plan_transport import build_request_body
        from .task_spec import meaning_key
        require(type(request) is DynamicRoleRequest and request is self.pending
            and request._run is self and request._issue_key is self._issue_key and sender is self.sender,
            'dynamic_role_request_origin')
        self.current()
        expected_context, expected_schema = self.expected(role)
        require(request.role == role and request.context == context == expected_context
            and canonical(output_schema) == request.schema_bytes == canonical(expected_schema),
            'dynamic_role_exact_context_schema')
        require(type(body) is bytes and body == request.body == build_request_body(role=role,
            context=expected_context, output_schema=expected_schema,
            profile=json.loads(self._wire_profile)), 'dynamic_role_exact_body')
        guard = {'pipeline_version': PIPELINE_VERSION, 'stage': self.stage, 'role': role,
            'task_id': self.spec.task_id, 'profile': self.spec.profile,
            'task_spec_sha256': digest(self.spec.plain()),
            'dependencies_sha256': digest(dict(meaning_key=meaning_key(self.spec,self.sources),
                sources=source_scope(self.sources))),
            'predecessor_origin': 'NONE_INITIAL' if self.stage == 0 else 'TRANSPORT_EMITTED',
            'family_ref': None if self.family is None else self.family.family_ref,
            'body_sha256': digest(body)}
        # Called by the issued request at reservation, POST and emission.
        self.sender.budget.validate_task_request(guard)
        self.controller.validate_source_transition_dispatch()
        return guard

    def emit(self, request, *, sender, observation, body):
        self.validate_request(request, sender=sender, role=request.role, context=request.context,
            output_schema=json.loads(request.schema_bytes), body=body)
        require(sender._emitted_for(request, observation, body) and type(observation) is ProposalObservation
            and observation.outcome == 'COMPLETED' and request.role not in self._receipts
            and observation.context_sha256 == digest(request.context.encode('utf-8'))
            and observation.wire_body_sha256 == digest(body), 'dynamic_role_transport_emission')
        self._receipts[request.role] = (observation, canonical(asdict(observation)))
        self._requests[request.role] = request

    def _consumption_origin(self, request):
        require(type(request) is DynamicRoleRequest and request is self.pending
            and request.role in self._receipts, 'dynamic_role_receipt_missing')
        require(request._run is self and request._issue_key is self._issue_key
            and self._requests.get(request.role) is request and type(self.stage) is int
            and 0 <= self.stage < 3 and request.role == ('orchestrator', 'architect', 'critic')[self.stage],
            'dynamic_role_consumption_request_origin')

    def consume(self, request, observation):
        self._consumption_origin(request)
        actual, frozen = self._receipts[request.role]
        require(observation is actual and canonical(asdict(observation)) == frozen,
            'dynamic_role_observation_replaced')
        self.current()
        # Recheck after current source/policy readers: callbacks cannot replace
        # the sealed pending object or alter its stage between check and use.
        self._consumption_origin(request)
        product = validate_product(request.role, observation.value, request.context)
        provenance = dict(producer_kind='DIRECT_PLAN_' + request.role.upper() + '_EMITTED',
            role=request.role, task_id=self.spec.task_id, context_sha256=observation.context_sha256,
            response_id=observation.response_id, reservation_id=observation.reservation_id,
            wire_body_sha256=observation.wire_body_sha256, observation_sha256=digest(frozen),
            product_sha256=digest(product))
        if json.loads(request.context)['version'] in HOST_CONTEXT_VERSIONS:
            binding = _host_binding(request, observation, json.loads(self._wire_profile))
            self._bindings[request.role] = canonical(binding)
            provenance = host_provenance(binding)
        if request.role == 'orchestrator':
            from .dynamic_semantics import build_source_family
            self.family = build_source_family(self.spec, product, provenance, self.sources,
                policy=self.policy, now=self.controller.now(), root_id=self.controller.root_id)
            self._family_identity = self.family
            self.controller.events.append({'stage': 'PRE_ARCHITECT_BSEP',
                'family_ref': self.family.family_ref, 'native_sha256': self.family.native_sha})
        if request.role == 'critic':
            # The raw semantic product remains the transport's exact model value.
            # Host correlation comes only from the sealed issued subject/receipt.
            require(self._critic_subject is not None and self._critic_assessment is None,
                'dynamic_critic_assessment_origin')
            host = request.role in self._bindings
            assessment = dict(version=HOST_CRITIC_ASSESSMENT_VERSION if host else CRITIC_ASSESSMENT_VERSION,
                producer_kind='HOST_VALIDATED_CRITIC_SUBJECT', subject=json.loads(self._critic_subject),
                request=_host_critic_request(request, json.loads(self._wire_profile)) if host else dict(role='critic',
                    context=request.context, wire_profile=json.loads(self._wire_profile),
                    schema_sha256=digest(request.schema_bytes), body_sha256=digest(request.body)),
                observation=critic_terminal_evidence(observation),
                provenance=_compact_host_provenance(provenance) if host else provenance)
            assessment['assessment_sha256'] = digest(assessment)
            validate_critic_assessment(assessment, self.spec, self.candidate,
                json.loads(self._work_plain), self.sources, provenance)
            self._critic_assessment = canonical(assessment)
        self._products[request.role], self._provenance[request.role] = canonical(product), provenance
        self.controller.events.append({'stage': 'DYNAMIC_SEMANTIC_ROLE', 'role': request.role,
            'task_id': self.spec.task_id, 'product_sha256': digest(product), 'observation': asdict(observation)})
        self.pending, self.stage = None, self.stage + 1
        self.controller.emit('DYNAMIC_ROLE_CONSUMED', role=request.role,
            reservation_id=observation.reservation_id, product_sha256=digest(product))
        if request.role == 'orchestrator' and self.controller.on_event is not None:
            # The original historical row above stays unique. Notify only after
            # successful consumption; all values are detached scalar facts.
            self.controller.on_event(dict(stage='PRE_ARCHITECT_BSEP', task_id=self.spec.task_id,
                family_ref=self.family.family_ref, native_sha256=self.family.native_sha))
        return product


    def station_proposal(self):
        from .pilot_station_evidence import CONNECTED_TOPIC
        require(self.spec.topic == CONNECTED_TOPIC and self.pending is None and self.stage == 1,
            'station_role_predecessor')
        return self.station_role_evidence('orchestrator')

    def station_role_evidence(self, role):
        self.current()
        binding = json.loads(self._bindings[role])
        receipt, _ = self._receipts[role]
        attempt = receipt.reservation_id.removeprefix('radik-call:')
        by_path = {ref['path']: ref for ref in self.sender._evidence_refs}
        folder = self.sender.observation_directory + '/'
        public = by_path.get(folder + 'public_output_' + attempt + '.json')
        result = by_path.get(folder + 'result_' + attempt + '.json')
        require(public is not None and result is not None, 'station_public_response_ref')
        return dict(host_binding=binding, public_response_ref=dict(public), transport_result_ref=dict(result))

    def accept_critic_assessment(self, assessment, projection):
        require(self.stage == 3 and self.pending is None and self._critic_assessment is not None
            and not self._critic_assessment_used and canonical(assessment) == self._critic_assessment,
            'dynamic_critic_assessment_live_origin_or_replay')
        self.current()
        require(projection is self._work and self.controller.role_run is self,
            'dynamic_critic_assessment_projection_origin')
        projection.validate(self.spec, self.candidate, self.family)
        request = self._requests['critic']
        observation, frozen = self._receipts['critic']
        require(request._run is self and request._issue_key is self._issue_key
            and self.sender._emitted_for(request, observation, request.body)
            and canonical(asdict(observation)) == frozen
            and (assessment['request'] == _host_critic_request(request, json.loads(self._wire_profile))
                if assessment['version'] == HOST_CRITIC_ASSESSMENT_VERSION else assessment['request']['context'] == request.context)
            and assessment['request']['body_sha256'] == digest(request.body)
            and canonical(assessment['observation']) == canonical(critic_terminal_evidence(observation))
            and canonical(assessment['subject']) == self._critic_subject,
            'dynamic_critic_assessment_request_receipt')
        validate_critic_assessment(assessment, self.spec, self.candidate,
            projection.plain(), self.sources, self._provenance['critic'])
        semantic = json.loads(self._products['critic'])
        from .station_shift_domain import TOPIC as shift_topic
        if self.spec.topic==FILE_TOPIC and semantic['verdict']=='REVISE':
            from .green_file_case import FileProjection
            require(type(projection) is FileProjection and projection.run is self, 'green_file_objection_origin')
        elif (getattr(self.controller, 'cart_first_pass', False) and semantic['verdict'] == 'REVISE'
                and semantic['uncertainty'].strip() and any(not item['passed'] for item in semantic['checks'])):
            from .shared_cart_correction import ReviseCart
            self._critic_assessment_used = True
            raise ReviseCart(self, projection)
        elif self.spec.topic==shift_topic and semantic['verdict']=='REVISE':
            from .station_shift_case import ShiftProjection
            require(type(projection) is ShiftProjection and projection.run is self, 'station_shift_objection_origin')
        else:
            require(semantic['verdict']=='ACCEPT' and all(row['passed'] for row in semantic['checks']),
                    'dynamic_critic_refused')
        self._critic_assessment_used = True
        return _copy(assessment)

    def bind_native_work(self, projection):
        from .station_shift_domain import TOPIC as SHIFT_TOPIC
        from .dynamic_native import NativeWorkProjection
        if self.spec.topic == FILE_TOPIC:
            from .green_file_case import FileProjection
            valid=type(projection) is FileProjection and projection.run is self
        elif self.spec.topic == SHIFT_TOPIC:
            from .station_shift_case import ShiftProjection
            valid=type(projection) is ShiftProjection and projection.run is self
        else:
            valid=type(projection) is NativeWorkProjection
        require(self.stage==2 and self.pending is None and self._work is None and valid,
                'dynamic_role_native_work_origin')
        self.current()
        projection.validate(self.spec, self.candidate, self.family)
        plain = projection.plain()
        station_evidence = json.loads(self._requests['architect'].context)['version'] == STATION_ARCHITECT_V3
        require(type(plain) is dict and (station_evidence or len(canonical(plain)) <= 49152),
                'dynamic_role_native_work_budget')
        self._work, self._work_plain = projection, canonical(plain)


def critic_terminal_evidence(observation):
    """Bounded typed projection; full receipt/accounting stays in transport evidence."""
    require(type(observation) is ProposalObservation, 'dynamic_critic_terminal_origin')
    full = asdict(observation)
    return dict(version=CRITIC_TERMINAL_VERSION, full_observation_sha256=digest(full),
        **{key: full[key] for key in CRITIC_TERMINAL_FIELDS})


def validate_critic_assessment(value, spec, candidate, work, sources, provenance):
    """Validate projected v02 historical data; no full receipt or live authority is restored."""
    from .openai_plan_transport import build_request_body, TRANSPORT_VERSION
    if type(value) is dict and value.get('version') == HOST_CRITIC_ASSESSMENT_VERSION:
        return _validate_host_critic(value, spec, candidate, work, sources, provenance)
    require(type(value) is dict and set(value) == {'version', 'producer_kind', 'subject',
        'request', 'observation', 'provenance', 'assessment_sha256'}
        and value['version'] == CRITIC_ASSESSMENT_VERSION
        and value['producer_kind'] == 'HOST_VALIDATED_CRITIC_SUBJECT',
        'dynamic_critic_assessment_shape')
    require(value['subject'] == critic_subject(spec, candidate, work, sources),
        'dynamic_critic_assessment_subject')
    request = value['request']
    require(type(request) is dict and set(request) == {'role', 'context', 'wire_profile',
        'schema_sha256', 'body_sha256'} and request['role'] == 'critic',
        'dynamic_critic_assessment_request_shape')
    context, actual_spec = _context(request['context'], 'critic')
    require(context['version'] in CRITIC_CONTEXT_VERSIONS and actual_spec == spec
        and canonical(context['candidate']) == canonical(candidate)
        and canonical(context['work']) == canonical(work)
        and source_scope(context['sources']) == source_scope(sources)
        and context['subject'] == value['subject'], 'dynamic_critic_assessment_context')
    schema = closed_role_schema('critic', context)
    body = build_request_body(role='critic', context=request['context'],
        output_schema=schema, profile=request['wire_profile'])
    require(request['schema_sha256'] == digest(schema) and request['body_sha256'] == digest(body),
        'dynamic_critic_assessment_body')
    observation = value['observation']
    require(type(observation) is dict and set(observation) == set(CRITIC_TERMINAL_FIELDS) | {'version', 'full_observation_sha256'}
        and observation['version'] == CRITIC_TERMINAL_VERSION
        and type(observation['full_observation_sha256']) is str
        and re.fullmatch('[0-9a-f]{64}', observation['full_observation_sha256']) is not None
        and observation['outcome'] == 'COMPLETED' and observation['transport_version'] == TRANSPORT_VERSION
        and observation['context_sha256'] == digest(request['context'].encode('utf-8'))
        and observation['wire_body_sha256'] == request['body_sha256']
        and observation['requested_model'] == request['wire_profile']['model']
        and observation['requested_effort'] == request['wire_profile']['effort']
        and observation['requested_service_tier'] == request['wire_profile']['service_tier']
        and type(observation['catalog_receipt_sha256']) is str
        and re.fullmatch('[0-9a-f]{64}', observation['catalog_receipt_sha256']) is not None
        and type(observation['response_id']) is str and bool(observation['response_id'])
        and type(observation['reservation_id']) is str and bool(observation['reservation_id']),
        'dynamic_critic_assessment_terminal')
    semantic = validate_product('critic', observation['value'], context)
    expected = dict(producer_kind='DIRECT_PLAN_CRITIC_EMITTED', role='critic', task_id=spec.task_id,
        context_sha256=observation['context_sha256'], response_id=observation['response_id'],
        reservation_id=observation['reservation_id'], wire_body_sha256=observation['wire_body_sha256'],
        observation_sha256=observation['full_observation_sha256'], product_sha256=digest(semantic))
    require(value['provenance'] == provenance == expected, 'dynamic_critic_assessment_provenance')
    require(value['assessment_sha256'] == digest({key: item for key, item in value.items()
        if key != 'assessment_sha256'}), 'dynamic_critic_assessment_identity')
    return _copy(value)


def _validate_host_critic(value, spec, candidate, work, sources, provenance):
    require(set(value) == {'version', 'producer_kind', 'subject', 'request', 'observation',
        'provenance', 'assessment_sha256'}
        and value['producer_kind'] == 'HOST_VALIDATED_CRITIC_SUBJECT', 'dynamic_critic_assessment_shape')
    require(type(provenance) is dict and provenance.get('producer_kind') == 'HOST_BOUND_CRITIC_EMITTED'
        and _compact_host_provenance(provenance) == value['provenance'], 'dynamic_critic_assessment_provenance')
    binding = provenance['binding']
    validate_host_binding(binding)
    require(provenance == host_provenance(binding), 'dynamic_critic_assessment_provenance')
    context, actual_spec = _context(binding['request']['context'], 'critic')
    require(actual_spec == spec and context['candidate'] == candidate and context['work'] == work
        and source_scope(context['sources']) == source_scope(sources)
        and context['subject'] == value['subject'] == critic_subject(spec, candidate, work, sources),
        'dynamic_critic_assessment_context')
    expected_request = dict(role='critic', context_sha256=digest(binding['request']['context'].encode('utf-8')),
        **{k:v for k,v in binding['request'].items() if k != 'context'})
    require(value['request'] == expected_request and value['observation'] == binding['observation'], 'dynamic_critic_assessment_request_receipt')
    require(value['assessment_sha256'] == digest({k:v for k,v in value.items() if k != 'assessment_sha256'}),
        'dynamic_critic_assessment_identity')
    return _copy(value)
