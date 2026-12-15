"""Closed customer product, public source binding and Responses representation."""
import json
from .contracts import canonical, digest, require

PREVIOUS_VERSION = 'green.shared_cart_author.v02'
VERSION = 'green.shared_cart_author.v03'
VERSIONS = (PREVIOUS_VERSION, VERSION)
PRODUCT = 'green.customer.cart_selection.v01'
TOPIC = PRODUCT
PACKET = 'green.customer.cart_transfer.v02'
CASE_FIELDS = {'version','world','body_sha256','revision','currency','items','question'}
CRITERION = 'Signed menu availability and the customer budget.'
LIMIT = 6


def case_from_text(text):
    from . import shared_cart_author
    value = json.loads(text)
    require(value.get('version') in VERSIONS and shared_cart_author.document(value) == text.encode(),
            'cart_source_exact_document')
    return value


def obj(props):
    return dict(type='object', properties=props, required=list(props), additionalProperties=False)


def choice(kind, values):
    return dict(type=kind, enum=list(values))


def schema(role, context, checks, kinds):
    case = case_from_text(context['sources'][0]['text'])
    require(context['topic'] == TOPIC and context['task']['goal'] == case['question']
            and len(context['sources']) == len(context['available_exact_spans']) == 1, 'cart_role_input')
    route = choice('string', ['short'])
    index = choice('integer', [0])
    current = case['version'] == VERSION
    text = dict(type='string', pattern=r'\S') if current else dict(type='string')
    single = {'minItems': 1, 'maxItems': 1} if current else {}
    if role == 'orchestrator':
        return obj(dict(route=route, evidence_requests=dict(type='array',items=index,**single), uncertainty=text))
    if role == 'critic':
        return obj(dict(verdict=choice('string',['ACCEPT','REVISE']), checks=obj({k:dict(type='boolean') for k in checks}),
                        supporting_claims=dict(type='array',items=index,**({'maxItems':1} if current else {})), uncertainty=text))
    require(role == 'architect', 'cart_role')
    available = [r['item'] for r in case['items'] if r['available']]
    branches = [obj(dict(clarification=text))]
    if available:
        line = obj(dict(item=choice('string', available), quantity=choice('integer',range(1,LIMIT+1))))
        branches.append(obj(dict(selection=dict(type='array',items=line))))
    return obj(dict(claims=dict(type='array',items=obj(dict(span=index,kind=choice('string',kinds))),**single),
                    cart=dict(anyOf=branches), statement=text, uncertainty=text,
                    program=obj(dict(route=route,optional_exceptions=dict(type='boolean')))))


def quantities(product, case):
    require(type(product) is dict, 'cart_product_object')
    if set(product) == {'clarification'}:
        question = product['clarification']
        require(type(question) is str and question.strip() and len(question.encode()) <= 512
                and not any(ord(c)<32 for c in question), 'cart_clarification_text')
        return None
    require(set(product) == {'selection'} and type(product['selection']) is list, 'cart_selection_required')
    allowed = {r['item'] for r in case['items'] if r['available']}
    lines = product['selection']
    require(1 <= len(lines) <= len(allowed), 'cart_selection_size')
    selected = {}
    for line in lines:
        require(type(line) is dict and set(line)=={'item','quantity'} and type(line['item']) is str
                and line['item'] in allowed and line['item'] not in selected and type(line['quantity']) is int
                and 1 <= line['quantity'] <= LIMIT, 'cart_selection_line')
        selected[line['item']] = line['quantity']
    return selected


def project(role, value, context, checks):
    """Map only a checked model choice to its exact offered span."""
    result = dict(value)
    span, = context['available_exact_spans']
    if role == 'orchestrator':
        require(result['evidence_requests'] == [0], 'cart_evidence_selection')
        result['evidence_requests'] = [span]
    elif role == 'architect':
        claim, = result['claims']
        require(claim['span'] == 0 and context['predecessor']['orchestrator']['evidence_requests']==[span],
                'cart_projected_evidence')
        source, = context['sources']
        case = case_from_text(source['text'])
        quantities(result['cart'],case)
        result['claims'] = [dict(span, quote=source['text'], kind=claim['kind'])]
    else:
        result['checks'] = [dict(name=k, passed=value['checks'][k]) for k in checks]
    return result


def format_for(role, schema):
    return dict(format=dict(type='json_schema',name='green_cart_'+role+'_v1',strict=True,schema=schema))


def checked_product(task, candidate, sources):
    from .game_menu_work import compute_catalogue
    source, = sources
    case = case_from_text(source['text'])
    require(task['topic']==TOPIC and task['goal']==case['question'] and source['sha256']==digest(source['text'].encode())
            and task['source_ids']==[source['source_ref']], 'cart_work_source')
    selection = candidate['cart']
    amounts = quantities(selection,case)
    draft = None
    if amounts is not None:
        offer = compute_catalogue('catalogue_offer',dict(items=case['items'],revision=case['revision'],
                    currency=case['currency'],bank_root='root:radik:game_bank'))
        draft = compute_catalogue('catalogue_draft',dict(offer=offer,quantities=amounts,body_sha256=case['body_sha256']))
    return dict(version=PRODUCT,task_id=task['task_id'],world=case['world'],case_sha256=digest(case),
                source_sha256=source['sha256'],menu_sha256=case['body_sha256'],menu_revision=case['revision'],
                selection=selection,draft=draft)


def require_spend(cart):
    require(cart['currency']=='GAME_EUR' and cart['source_revision']==3 and cart['total_minor']==2210
            and [(r['item'],r['quantity'],r['unit_price_minor']) for r in cart['lines']]
            == [('lemonade',3,250),('mushroom',1,1460)], 'shared_live_cart_outside_decision')
