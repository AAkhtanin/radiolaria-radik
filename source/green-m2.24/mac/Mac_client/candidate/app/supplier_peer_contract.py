"""Public identity, addressing and receipt shapes of the mushroom delivery package."""
import hashlib
import json
import re

CONTRACT = 'mushroom_stock_delivery'
PACKAGE = '1ee87c78550fe8636731d4b20b6fded7c1120bd92e7bc3e7fab8c4cac3ac03ef'
ARCHIVE = '06d37f54f9f400923b96d1bbc52d2379ce49ae635b6a17a23b06e77296158b2b'
BASIS = '21e9049d641dcd580471accd2df7e995175dc8f3dc889d06fe2727b6261caf06'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def implementation(roster):
    value = roster['implementation']
    fields = 'contract contract_version package archive_sha256 handler_sha256 basis_sha256 publisher version'
    require(type(value) is dict and set(value)==set(fields.split()) and value['contract']==CONTRACT
            and value['contract_version']=='green.stock.delivery.v01' and value['package']==roster['package']
            and value['package']!=PACKAGE, 'supplier_implementation')
    for key in ('package','archive_sha256','handler_sha256','basis_sha256'):
        require(type(value[key]) is str and re.fullmatch('[a-f0-9]{64}',value[key]), 'supplier_implementation_digest')
    for key in ('publisher','version'):
        require(type(value[key]) is str and 0<len(value[key])<=128 and value[key].isprintable(), 'supplier_implementation_label')
    return value


def delivery_material(roster):
    if roster['package']==PACKAGE:
        require('implementation' not in roster,'supplier_legacy_implementation')
        return dict(basis_sha256=BASIS)
    info=implementation(roster)
    return dict(package_sha256=info['package'],handler_sha256=info['handler_sha256'],
                archive_sha256=info['archive_sha256'],basis_sha256=info['basis_sha256'])


def address(roster):
    require(roster['contract'] == CONTRACT, 'supplier_contract')
    delivery_material(roster)
    supplier, kitchen = (roster['peers'][key] for key in ('provider', 'station'))
    require(supplier['root'] != kitchen['root'] and supplier['installation'] != kitchen['installation'],
            'supplier_distinct_owners')
    return dict(delivery_id=digest(dict(contract=CONTRACT, enrollment=digest(roster), shipment=1)),
                supplier_root=supplier['root'], supplier_installation=supplier['installation'],
                kitchen_root=kitchen['root'], kitchen_installation=kitchen['installation'])


def delivery_value(roster, value):
    expected = dict(**address(roster), ingredient='mushrooms', unit='portion', quantity=2,
                    schema='green.stock.delivery.v01', **delivery_material(roster))
    require(type(value) is dict and set(value) == set(expected) | {'issue_decision'}
            and all(value[key] == v for key, v in expected.items()) and type(value['quantity']) is int
            and isinstance(value['issue_decision'], str) and 0 < len(value['issue_decision']) <= 256,
            'supplier_original_delivery')
    return value


def receipt_value(roster, body):
    require(type(body) is dict and set(body) == set('version operation state event_id input_sha256 kitchen_installation kitchen_root recipe_sha256 ingredient unit portions received reserved available reason sequence'.split()), 'stock_receipt_shape')
    here = roster['peers']['station']
    require(body['version']=='green.kitchen_stock.receipt.v01' and body['kitchen_root']==here['root']
            and body['kitchen_installation']==here['installation'] and body['ingredient']=='mushrooms'
            and body['unit']=='portion' and isinstance(body['event_id'], str) and 0<len(body['event_id'])<=160
            and all(isinstance(body[k],str) and re.fullmatch('[a-f0-9]{64}',body[k]) for k in ('recipe_sha256','input_sha256')),
            'stock_receipt_origin')
    require(all(type(body[k]) is int and 0<=body[k]<=2**53-1 for k in ('received','reserved','available','sequence','portions'))
            and body['sequence']>0 and body['portions']>0 and body['received']==body['reserved']+body['available'], 'stock_receipt_balance')
    choices = {('ACCEPT_DELIVERY','DELIVERY_ACCEPTED',None), ('RESERVE_ORDER','RESERVED',None),
               ('RESERVE_ORDER','REFUSED','insufficient_mushroom_portions')}
    require((body['operation'],body['state'],body['reason']) in choices, 'stock_receipt_state')
    return body
