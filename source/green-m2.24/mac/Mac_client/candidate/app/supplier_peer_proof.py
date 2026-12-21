"""Verify a signed delivery against a separately retained, owner-enrolled roster."""
from . import supplier_peer_contract as stock
from .home_peer.protocol import verify, verify_saved


def verify_original(roster, envelope):
    value=stock.delivery_value(roster,verify(roster,'provider','STOCK_DELIVERY',envelope))
    fields='delivery_id supplier_root supplier_installation kitchen_root kitchen_installation ingredient unit quantity'
    summary=dict(**{key:value[key] for key in fields.split()},document_sha256=stock.digest(envelope))
    if roster['package']!=stock.PACKAGE:
        summary.update(stock.delivery_material(roster))
    return summary


def verify_exchange(roster, saved, kitchen_installation):
    document=verify_saved(roster,saved)
    expected=stock.address(roster)
    req=saved['request']['value']
    stock.require(kitchen_installation==expected['kitchen_installation']
                  and req['schema']=='green.home.peer_question.v01' and req['source']==expected['kitchen_root']
                  and req['target']==expected['supplier_root'] and req['quantity']==2 and type(req['quantity']) is int
                  and req['contract']==stock.CONTRACT and req['until']==roster['until']
                  and req['question_sha256']==stock.digest(dict(message=req['message'],quantity=2,contract=stock.CONTRACT)),
                  'supplier_addressed_question')
    query=saved['discovery']['value']
    locator=query['locator']['value']
    provider=roster['peers']['provider']
    stock.require(query['record']=='locator:'+stock.digest(query['locator']) and locator==dict(contract=stock.CONTRACT,
                  root=provider['root'],port=provider['port'],until=roster['until'],package=roster['package']),
                  'supplier_original_locator')
    stock.require(document['basis']==[dict(name='Supplier portion catalogue',sha256=stock.delivery_material(roster)['basis_sha256'])],'supplier_original_basis')
    return verify_original(roster,document['delivery'])


def verify_receipt(roster,envelope,kitchen_installation):
    stock.require(roster['peers']['station']['installation']==kitchen_installation,'stock_receipt_kitchen')
    return stock.receipt_value(roster,verify(roster,'station','KITCHEN_STOCK_RECEIPT',envelope))


OUTCOME='green.supplier.read-outcome.v1'
REFUSALS=('pair_other_request','peer_read_not_allowed','supplier_delivery_not_issued')


def verify_outcome(roster, saved, installation, question, origin):
    """Verify a negative read, never a release or a credit. No live authority is restored."""
    stock.require(set(saved)=={'request','discovery','refusal','outcome'},'supplier_stop_shape')
    req=verify(roster,'station','CASE_QUESTION',saved['request'])
    station=roster['peers']['station']
    provider=roster['peers']['provider']
    expected=dict(**question,contract=stock.CONTRACT,source=station['root'],
                  target=provider['root'],until=roster['until'])
    stock.require(roster['contract']==stock.CONTRACT and station['installation']==installation
                  and stock.digest(req)==stock.digest(expected) and req['quantity']==2,'supplier_stop_request')
    result=verify(roster,'station','READ_RESULT_V1',saved['outcome'])
    common=dict(schema=OUTCOME,request=stock.digest(saved['request']),build=origin)
    if saved['refusal'] is None:
        state,reason='NOT_SENT','peer_directory_unavailable'
        stock.require(saved['discovery'] is None,'supplier_stop_no_dispatch')
    else:
        state='REFUSED'
        found=verify(roster,'directory','DISCOVERED',saved['discovery'])
        locator=verify(roster,'provider','CASE_LOCATOR',found['locator'])
        stock.require(found['query']==dict(contract=stock.CONTRACT,id=req['id'])
                      and found['record']=='locator:'+stock.digest(found['locator'])
                      and locator==dict(contract=stock.CONTRACT,root=provider['root'],port=provider['port'],
                                       until=roster['until'],package=roster['package']),'supplier_stop_locator')
        rejected=verify(roster,'provider','READ_REFUSED_V1',saved['refusal'])
        reason=rejected['reason']
        stock.require(reason in REFUSALS and rejected==dict(**common,state=state,reason=reason),
                      'supplier_stop_provider')
    stock.require(result==dict(**common,state=state,reason=reason,refusal=stock.digest(saved['refusal']),
                                discovery=stock.digest(saved['discovery'])),'supplier_stop_outcome')
    return dict(state=state,reason=reason)
