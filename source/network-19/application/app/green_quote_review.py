"""Project the exact verified pricing input into the quote Critic subject."""
import json
import re

from . import green_quote as quote
from .contracts import digest, require

PROJECTION = 'radik.green.stock_quote_measurements.v02'
CORRECTION_PROJECTION = 'radik.green.stock_quote_measurements.v03'
WITNESS = 'radik.green.stock_quote_witness.v02'
FIELDS = {'version','task','root_return','value','unit','counts','cells','menu_confirmation'}
PROOF_FIELDS = {'status','scope','task','world','issuer','publisher_root','publisher_key_id',
    'menu_revision','currency','mushroom','lemonade','menu_body_sha256','roster_sha256',
    'original_evidence_sha256','confirmed_evidence_sha256','confirmation_receipt_sha256',
    'verified_at','valid_to','priced_at','pricing_invocation_id','pricing_result_id'}


def project(tree, legacy):
    """Called after native receipt replay, with the same frozen Work material."""
    from .green_quote_peer import checked_confirmation

    task = tree['task']
    pricing = tree['nodes'][tree['root_cell']]['work']['price_stock_quote']
    invocation = pricing['invocation']
    argument, = invocation['inputs']
    material = json.loads(argument['value'])
    tick = material['as_of']
    require(invocation['task_id'] == task and argument['parameter_name'] == 'material'
        and argument['value_type'] == 'TEXT' and material['operation'] == 'price_stock_quote'
        and tree['value']['as_of'] == tick and material['menu'] == tree['selected'].get('menu'),
        'green_quote_critic_pricing_binding')
    reply = tree['menu_confirmation']
    proof = current = None
    if material['menu'] is not None:
        original = quote.verify_fragment(material['menu'],'quote_menu')
        request = quote.confirmation_request(task, original, tree['basis']['valid_to'])
        current = checked_confirmation(reply, request, original)
        if current is not None:
            pointer = reply['proof']['evidence']['record']['descriptor']['value']
            proof = dict(status='VERIFIED_FOR_PRICING' if current['observed_at']<=tick<current['valid_to']
                else 'OUTSIDE_CONFIRMED_INTERVAL', scope='AS_OF_PRICING_ONLY', task=task,
                world=current['world'], issuer=current['issuer'], publisher_root=pointer['publisher_root_id'],
                publisher_key_id=pointer['publisher_key_id'], menu_revision=current['revision'],
                currency=current['currency'], mushroom=current['mushroom'], lemonade=current['lemonade'],
                menu_body_sha256=current['body_sha256'], roster_sha256=current['roster_sha256'],
                original_evidence_sha256=original['evidence_sha256'],
                confirmed_evidence_sha256=current['evidence_sha256'], confirmation_receipt_sha256=digest(reply),
                verified_at=current['observed_at'], valid_to=current['valid_to'], priced_at=tick,
                pricing_invocation_id=invocation['invocation_id'], pricing_result_id=pricing['result']['result_id'])
    else:
        require(reply is None, 'green_quote_critic_unselected_confirmation')
    require(material['current_menu'] == current, 'green_quote_critic_priced_offer_changed')
    result=dict(legacy, version=PROJECTION, menu_confirmation=proof)
    if 'renewed_kitchen_evidence' in tree:
        from .green_quote_correction import renewed_kitchen
        effective=renewed_kitchen(tree['selected'],reply,tree['renewed_kitchen_evidence'],tree['basis'])
        records=[effective[k]['record'] for k in ('stock','recipe') if k in effective]
        require(proof is not None and records and material['stock']==records[0],'quote_correction_critic_kitchen_join')
        result.update(version=CORRECTION_PROJECTION,kitchen_confirmation=dict(
            scope='AS_OF_STOCK_AND_RECIPE_ONLY',world=proof['world'],at=tick,
            receipt_sha256=digest(tree['renewed_kitchen_evidence']),records=records))
    return result


def check_wire(work, task, records):
    """Check the bounded public projection, whose origin is the sealed FileProjection."""
    newer=work['version']==CORRECTION_PROJECTION
    require(set(work)==(FIELDS|{'kitchen_confirmation'} if newer else FIELDS)
        and work['version'] in (PROJECTION,CORRECTION_PROJECTION) and work['task']==task,
        'green_quote_critic_measurement_version')
    value = work['value']
    proof = work['menu_confirmation']
    if newer:
        stock=work['kitchen_confirmation']
        require(set(stock)=={'scope','world','at','receipt_sha256','records'}
            and stock['scope']=='AS_OF_STOCK_AND_RECIPE_ONLY' and proof is not None and stock['world']==proof['world']
            and stock['at']==value['as_of'] and re.fullmatch('[a-f0-9]{64}',stock['receipt_sha256'])
            and 1<=len(stock['records'])<=2
            and [quote.record(r)['type'] for r in stock['records']]==list(quote.KINDS[1:len(stock['records'])+1])
            and all(r['world']==stock['world'] and r['observed_at']<=stock['at']<r['valid_to'] for r in stock['records']),
            'quote_correction_critic_kitchen_scope')
    if proof is not None:
        require(type(proof) is dict and set(proof)==PROOF_FIELDS and proof['task']==task
            and proof['scope']=='AS_OF_PRICING_ONLY' and proof['publisher_root']=='root:radik:pizzeria'
            and all(type(proof[k]) is str and 0<len(proof[k])<=256
                    for k in ('publisher_key_id','pricing_invocation_id','pricing_result_id'))
            and all(re.fullmatch('[0-9a-f]{64}',proof[k]) for k in
                ('original_evidence_sha256','confirmed_evidence_sha256','confirmation_receipt_sha256'))
            and proof['original_evidence_sha256']!=proof['confirmed_evidence_sha256']
            and all(type(proof[k]) is int for k in ('verified_at','valid_to','priced_at'))
            and proof['verified_at']<proof['valid_to'] and proof['priced_at']==value['as_of'],
            'green_quote_critic_confirmation_shape')
        originals = [r for r in records if r['type']=='quote_menu'
                     and r['evidence_sha256']==proof['original_evidence_sha256']]
        require(len(originals)==1, 'green_quote_critic_original_menu')
        original, = originals
        expected = dict(world=original['world'], issuer=original['issuer'], menu_revision=original['revision'],
            currency=original['currency'], mushroom=original['mushroom'], lemonade=original['lemonade'],
            menu_body_sha256=original['body_sha256'], roster_sha256=original['roster_sha256'])
        require(all(proof[k]==v for k,v in expected.items()) and original['captured_at']<=proof['verified_at'],
            'green_quote_critic_unchanged_terms')
        verified = proof['verified_at']<=proof['priced_at']<proof['valid_to']
        require(proof['status']==('VERIFIED_FOR_PRICING' if verified else 'OUTSIDE_CONFIRMED_INTERVAL'),
            'green_quote_critic_confirmation_interval')
        if verified:
            require(value['menu_revision']==proof['menu_revision'] and 'CURRENT_MENU' not in value['missing'],
                'green_quote_critic_menu_value')
            return
    require('CURRENT_MENU' in value['missing'] and all(value[k] is None for k in
        ('menu_revision','affordable_pizzas','conditional_total_minor','confirmed_pizzas','total_minor','remaining_minor')),
        'green_quote_critic_requires_current_menu')
