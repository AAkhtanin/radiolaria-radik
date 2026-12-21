"""Source-bound product returned by the Architect on a Home supplier author task."""
import json
from . import home_claims, home_routing, public_documents as documents, supplier_package as package
from . import home_domain_package as domain
from . import home_design_spec as design
from . import estimate_roles as estimates, preference_roles as preferences
from .contracts import canonical, digest, require


PROFILE = 'green.home_supplier_authoring.v02'
WIRE_COMPAT_PROFILE = 'green.home_supplier_authoring.v03'
PROVIDER_STRICT_PROFILES = (PROFILE, WIRE_COMPAT_PROFILE)
GENERAL_TRANSPORT_PROFILE = 'green.home_supplier_authoring.v04'
DOMAIN_PROFILE = 'green.home_domain_authoring.v01'
GENERIC_PROFILES = (GENERAL_TRANSPORT_PROFILE, DOMAIN_PROFILE, design.PROFILE, *estimates.PROFILES, preferences.MIXED, preferences.TRIO)
TYPED_PROFILES = (*PROVIDER_STRICT_PROFILES, *GENERIC_PROFILES)
RETURN = 'supplier_return'


def domain_context(goal):
    """Only the two reviewed informational forms extend the domain envelope."""
    intent=home_routing.intent(goal)
    if intent=='clarify':
        return dict(status='HOME_MESSAGE',intent_resolution='information')
    if intent=='lookup':
        return dict(status='HOME_MESSAGE')
    return {}


def scope(material):
    """Only the Home-created Work envelope can select the structured supplier profile."""
    if (material.get('version') not in (home_claims.VERSION, home_claims.CORRECTED)
            or material.get('role') != 'architect' or material.get('topic') != 'local_informational'):
        return None
    task = material['task']
    prefix = home_routing.CRITERION + ' Source '
    if task['profile'] != 'explain' or not task['criterion'].startswith(prefix):
        return None
    source_hash = task['criterion'][len(prefix):]
    envelopes = [row for row in material['sources'] if row['sha256'] == source_hash]
    if len(envelopes) != 1:
        return None
    envelope = envelopes[0]
    message = json.loads(envelope['text'])
    req = message.get('author_work') if isinstance(message, dict) else None
    if not isinstance(req, dict) or req.get('schema') not in TYPED_PROFILES:
        return None
    if req['schema'] in (design.PROFILE,*estimates.PROFILES, preferences.MIXED, preferences.TRIO):
        documents.shape(message,'schema text turn_id current_attachment_count author_work')
        documents.shape(req,'schema turn binding specification work')
        require(len(material['sources'])==1 and message['schema']==home_routing.VERSION and
                message['text']==task['goal']==(design.GOAL if req['schema']==design.PROFILE else estimates.goal(req)) and type(message['current_attachment_count']) is int
                and message['current_attachment_count']==0 and message['turn_id']==req['turn']
                and envelope['text'].encode()==documents.raw(message)
                and digest(envelope['text'].encode())==source_hash and
                req['work']==documents.digest({k:v for k,v in req.items() if k!='work'}),'design_source')
        return req,None
    extra=domain_context(task['goal']) if req['schema']==DOMAIN_PROFILE else {}
    require(message.keys() == {'schema', 'text', 'turn_id', 'current_attachment_count', 'author_work', *extra}
            and all(message[k]==v for k,v in extra.items())
            and message['schema'] == home_routing.VERSION and message['text'] == task['goal']
            and type(message['current_attachment_count']) is int and message['current_attachment_count'] == 1
            and req.get('turn') == message['turn_id']
            and envelope['text'].encode('utf-8') == documents.raw(message)
            and digest(envelope['text'].encode('utf-8')) == source_hash, 'supplier_work_envelope_binding')
    fields='schema owner installation turn parent_task parent_receipt source what how revision previous_return feedback work'
    successor=req['schema']==DOMAIN_PROFILE and 'previous_stop' in req
    if successor:
        documents.digest_format(req['previous_stop'])
    documents.shape(req, fields+(' previous_stop' if successor else ''))
    if req['schema']==DOMAIN_PROFILE:
        contract=domain.RELATION
        fmt=domain.FORMAT
        output=domain.TYPES[domain.RELATION][1]
    else:
        contract,fmt,output=package.CONTRACT,package.FORMAT,package.VERSION
    require(req['work'] == documents.digest({k: v for k, v in req.items() if k != 'work'})
            and req['how']['contract'] == contract and req['how']['format'] == fmt
            and req['what']['document'] == output, 'supplier_work_identity')
    stocks = [row for row in material['sources'] if row['source_ref'] != envelope['source_ref']]
    require(len(stocks) == 1 and stocks[0]['sha256'] == req['source']['sha256'], 'supplier_work_stock_source')
    stock = stocks[0]['text']
    raw = stock.encode('utf-8')
    require(len(raw) == req['source']['size_bytes'] and 0 < len(raw) <= package.LIMITS[2]
            and digest(raw) == req['source']['sha256'], 'supplier_work_stock_bytes')
    return req, stock


def _object(properties):
    return dict(type='object', properties=properties, required=sorted(properties), additionalProperties=False)


def _strings(choices):
    return dict(type='string', enum=list(choices))


def schema(material, scope_value, kinds):
    req, stock = scope_value
    if req['schema'] in (preferences.MIXED,preferences.TRIO):
        artifact=preferences.schema(req,_object,_strings)
    elif req['schema'] in estimates.PROFILES:
        artifact=estimates.schema(req,_object,_strings)
    elif req['schema']==design.PROFILE:
        artifact=design.wire_schema(req)
    elif req['schema']==DOMAIN_PROFILE:
        domain.owner_inventory(stock.encode('utf-8'))
        artifact=_object(dict(work=_strings([req['work']]),source_sha256=_strings([req['source']['sha256']]),
                              package_json=dict(type='string',minLength=1,maxLength=4096,pattern=r'\S')))
    else:
        artifact=supplier_schema(req,stock)
    claims = {}
    for name, source in material['home_claim_sources'].items():
        claim = _object(dict(fragment_id=_strings([f['fragment_id'] for f in source['fragments']]),
                             kind=_strings(['condition'] if name == 'turn_context' else kinds)))
        claims[name] = dict(type='array', minItems=1, maxItems=8, items=claim)
    route = material['predecessor']['projection']['route']
    return _object(dict(claims=_object(claims), statement=dict(type='string', pattern=r'\S', maxLength=2048),
                        uncertainty=dict(type='string', pattern=r'\S', maxLength=280),
                        program=_object(dict(route=_strings([route]), optional_exceptions=dict(type='boolean'))),
                        **{return_field(req):artifact}))


def return_field(req):
    if req['schema'] in (preferences.MIXED,preferences.TRIO):
        return preferences.field(req)
    if req['schema'] in estimates.PROFILES:
        return estimates.field(req)
    return 'design_return' if req['schema']==design.PROFILE else RETURN


def supplier_schema(req,stock):
    inventory = package.json_body(stock.encode('utf-8'))
    require(isinstance(inventory, dict) and len(inventory) == 1, 'supplier_catalogue')
    collection, rows = next(iter(inventory.items()))
    require(package.FIELD.fullmatch(collection) and isinstance(rows, list)
            and len(rows) <= 128 and all(isinstance(row, dict) for row in rows), 'supplier_rows')
    field = dict(type='string', pattern='^' + package.FIELD.pattern + '$')
    if rows:
        quantities = [key for key in sorted(rows[0]) if package.FIELD.fullmatch(key)
                      and all(type(row.get(key)) is int and 0 <= row[key] <= 1000 for row in rows)]
        require(quantities, 'supplier_record_mapping')
        field = _strings(quantities)
    label = dict(type='string', pattern='^' + package.LABEL.pattern + '$')
    description = _object(dict(publisher=label, version=label, collection=_strings([collection]), portions=field))
    return _object(dict(work=_strings([req['work']]), description=description, stock=_strings([stock]),
                        handler_sql=dict(type='string', minLength=1, maxLength=package.LIMITS[1], pattern=r'\S')))


def provider_schema(node):
    """Project string restrictions only. Host application and exam receive the original schema."""
    result = dict(node)
    if node['type'] == 'object':
        result['properties'] = {key:provider_schema(sub) for key, sub in node['properties'].items()}
    elif node['type'] == 'array':
        result['items'] = provider_schema(node['items'])
    elif node['type'] == 'string':
        result.pop('minLength', None)
        result.pop('maxLength', None)
        if 'pattern' in result:
            # All allowed label/SQL/text/field patterns imply that the text contains a non-space.
            result['pattern'] = r'\S'
    return result


def format_for(schema, profile):
    require(profile in PROVIDER_STRICT_PROFILES, 'supplier_author_wire_version')
    if profile == PROFILE:
        return dict(format=dict(type='json_schema', name='green_supplier_author_v2', strict=True, schema=schema))
    return dict(format=dict(type='json_schema', name='green_supplier_author_v3', strict=True, schema=provider_schema(schema)))


def submission(value):
    documents.shape(value, 'work description stock handler_sql')
    documents.shape(value['description'], 'publisher version collection portions')
    require(all(type(value[k]) is str for k in ('work', 'stock', 'handler_sql'))
            and all(type(s) is str for s in value['description'].values()), 'supplier_source_field_type')
    return dict(work=value['work'], files={'description.json': canonical(value['description']).decode('utf-8'),
                                         'stock.json': value['stock'], 'handler.sql': value['handler_sql']})
