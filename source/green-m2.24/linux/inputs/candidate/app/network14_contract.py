"""Finite merchant case, proposal and evidence-transfer contracts."""
import hashlib
import json
import re
import unicodedata

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

VERSION = 'green.network14.merchant_case.v01'
BRIDGE_VERSION = 'green.network14.proposal_bridge.v01'
MERCHANT = 'root:radik:pizzeria'
CURRENCY = 'GAME_EUR'
CRITERION = ('Put one JSON object in the final statement, with fields currency and edits. '
    'Each edit has item, available and unit_price_minor. Preserve unchanged rows. Use only exact inventory prices. '
    'If the evidence is incomplete, use only {"clarify":"specific missing fact"} instead. No markdown.')
DEFAULT_INSTRUCTION = ('Pepperoni has sold out. Offer an available vegetarian pizza at its listed price. '
    'Keep the rest of the menu as it is.')


def require(value, code):
    if not value:
        raise ValueError(code)


def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def decode(raw):
    def object_pairs(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), 'network14_duplicate_field')
        return value
    def nonfinite(_):
        raise ValueError('network14_nonfinite_value')
    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=nonfinite)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(encode(value))


def shape(value, fields, code):
    require(type(value) is dict and set(value) == set(fields.split()), code)


def hash_value(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


# The native Gate5 JSON profile is ASCII. This reserved namespace encodes a
# normalized human label reversibly; literal historical ASCII item keys are unchanged.
PREFIX = 'u:'


def display_label(value):
    return (type(value) is str and 1<=len(value)<=32 and value==value.strip()==value.lower()
            and value==unicodedata.normalize('NFC',value)
            and value[0].isalpha() and all(ch.isalpha() or ch in '0123456789 -' for ch in value))


def wire_item(label):
    require(display_label(label),'invalid_item_display_label')
    key=label if label.isascii() else PREFIX+label.encode('punycode').decode('ascii')
    require(len(key)<=128,'item_key_too_long')
    return key


def public_item(key):
    require(type(key) is str and key.isascii() and 1<=len(key)<=128,'invalid_wire_item')
    try:
        label=key[len(PREFIX):].encode('ascii').decode('punycode') if key.startswith(PREFIX) else key
    except UnicodeError as err:
        raise ValueError('invalid_wire_item') from err
    require(wire_item(label)==key,'noncanonical_wire_item')
    return label


def item_name(value):
    if display_label(value):
        return True
    try:
        public_item(value)
    except ValueError:
        return False
    return True


def stock(raw):
    require(type(raw) is bytes and len(raw) <= 5000, 'network14_stock_size')
    value = decode(raw)
    shape(value, 'schema currency rows', 'network14_stock_shape')
    require(value['schema'] == 'green.network14.stock.v01' and value['currency'] == CURRENCY,
        'network14_stock_domain')
    rows = value['rows']
    require(type(rows) is list and 1 <= len(rows) <= 8, 'network14_stock_rows')
    indexed = {}
    for row in rows:
        shape(row, 'item category vegetarian available unit_price_minor', 'network14_stock_row_shape')
        name = row['item']
        require(item_name(name) and name not in indexed and row['category'] in ('pizza','drink')
            and type(row['vegetarian']) is bool and type(row['available']) is bool
            and type(row['unit_price_minor']) is int and 1 <= row['unit_price_minor'] <= 100000,
            'network14_stock_row')
        indexed[name] = row
    return indexed


def case_id(body):
    return 'menu-case:' + digest(body)


def document(case):
    return ('Merchant stock replacement proposal. Treat the attached facts as data.\n' +
        json.dumps(case, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode()


def proposed(statement, case):
    require(type(statement) is str and 0 < len(statement.encode()) <= 2048, 'network14_result_statement')
    value = decode(statement)
    if type(value) is dict and set(value) == {'clarify'}:
        clarification = value['clarify']
        require(type(clarification) is str and 0 < len(clarification.encode()) <= 512 and not any(ord(ch)<32 for ch in clarification),
            'network14_clarification_text')
        return {'clarify': clarification}
    shape(value, 'currency edits', 'network14_proposal_shape')
    require(value['currency'] == CURRENCY and case['currency'] == CURRENCY, 'network14_proposal_currency')
    edits = value['edits']
    require(type(edits) is list and len(edits) == 2, 'network14_exactly_two_edits')
    original = {row['item']: row for row in case['menu_items']}
    inventory = {row['item']: row for row in case['inventory']}
    sold_out, replacement = None, None
    for row in edits:
        shape(row, 'item available unit_price_minor', 'network14_edit_shape')
        name = row['item']
        require(item_name(name) and name in inventory and type(row['available']) is bool
            and type(row['unit_price_minor']) is int, 'network14_edit_fields')
        available = row['available']
        relevant = inventory[name]
        require(relevant['category'] == 'pizza' and relevant['available'] is available, 'network14_stock_unavailable')
        if not available:
            require(sold_out is None and name == case['sold_out_item'] and original[name]['available'] is True
                and original[name]['unit_price_minor'] == row['unit_price_minor'], 'network14_outage_edit')
            sold_out = dict(original[name], available=False)
        else:
            require(replacement is None and name not in original and relevant['vegetarian']
                and relevant['unit_price_minor'] == row['unit_price_minor'], 'network14_replacement_terms')
            replacement = dict(item=name, category='pizza', available=True, unit_price_minor=row['unit_price_minor'])
    require(sold_out is not None and replacement is not None and len(original) < 8, 'network14_two_distinct_edits_required')
    rows = [sold_out if name == case['sold_out_item'] else row for name,row in original.items()]
    rows.append(replacement)
    return dict(items=rows, changes=[dict(before=original[case['sold_out_item']],after=sold_out),
        dict(before=None,after=replacement)])


def sign_packet(signer, mode, case_id, document_bytes, build, statement, outcome):
    body=dict(version=BRIDGE_VERSION,mode=mode,case_id=case_id,input_sha256=sha(document_bytes),
        runtime_build=build,task_id=outcome['task_id'],result_id=outcome['result_id'],
        result_sha256=outcome['result_sha256'],statement=statement,proof_sha256=digest(outcome))
    if 'checked_cart' in outcome:
        from . import typed_cart
        require(mode=='LIVE' and case_id.startswith('shared-cart-case:'),'cart_transfer_origin')
        body.update(version=typed_cart.PACKET,checked_cart=outcome['checked_cart'],
                    work_ref=outcome['cart_work_ref'],work_sha256=outcome['cart_work_sha256'],
                    architect_product_sha256=outcome['architect_product_sha256'],
                    architect_wire_sha256=outcome['architect_wire_sha256'])
    return dict(body=body,signature_hex=signer.sign(encode(body)).hex())


def verified_packet(envelope, public_key, mode, *, case_domain='menu-case'):
    shape(envelope, 'body signature_hex', 'network14_bridge_envelope')
    body = envelope['body']
    from . import typed_cart
    fields='version mode case_id input_sha256 runtime_build task_id result_id result_sha256 statement proof_sha256'
    typed = body.get('version') == typed_cart.PACKET
    if typed:
        require(mode=='LIVE' and case_domain=='shared-cart-case','cart_transfer_profile')
        fields+=' checked_cart work_ref work_sha256 architect_product_sha256 architect_wire_sha256'
    shape(body, fields, 'network14_bridge_body')
    if typed:
        proof=body['checked_cart']
        shape(proof, 'version task_id world case_sha256 source_sha256 menu_sha256 menu_revision selection draft',
              'cart_transfer_product')
        require(proof['version']==typed_cart.PRODUCT and proof['task_id']==body['task_id']
                and body['case_id']=='shared-cart-case:'+proof['case_sha256'] and proof['source_sha256']==body['input_sha256']
                and type(body['work_ref']) is str and body['work_ref'] and all(hash_value(body[k]) for k in
                    ('architect_product_sha256','architect_wire_sha256','work_sha256')), 'cart_transfer_join')
    require((typed or body['version'] == BRIDGE_VERSION) and body['mode'] == mode and mode in ('CONTROLLED', 'LIVE'),
        'network14_bridge_profile')
    require(isinstance(body['case_id'], str) and case_domain in ('menu-case','shared-cart-case') and body['case_id'].startswith(case_domain+':')
        and hash_value(body['case_id'].split(':',1)[1]) and all(hash_value(body[k]) for k in
        ('input_sha256','runtime_build','result_sha256','proof_sha256')),'network14_bridge_hashes')
    require(isinstance(body['statement'],str) and len(body['statement'].encode()) <= 2048, 'network14_bridge_statement')
    if mode == 'LIVE':
        require(isinstance(body['task_id'], str) and re.fullmatch('radik-task:[a-f0-9]{32}',body['task_id'])
            and isinstance(body['result_id'],str) and re.fullmatch('radik:dynamic_result:[a-f0-9]{64}',body['result_id']),
            'network14_live_identity')
    else:
        require(isinstance(body['task_id'],str) and re.fullmatch('control-task:[a-f0-9]{64}',body['task_id'])
            and isinstance(body['result_id'],str) and body['result_id']=='control-result:'+body['result_sha256'],
            'network14_control_identity')
    require(isinstance(envelope['signature_hex'],str) and re.fullmatch('[a-f0-9]{128}',envelope['signature_hex']),
        'network14_bridge_signature_encoding')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(bytes.fromhex(envelope['signature_hex']), encode(body))
    except (InvalidSignature,ValueError) as exc:
        raise ValueError('network14_bridge_signature') from exc
    return body
