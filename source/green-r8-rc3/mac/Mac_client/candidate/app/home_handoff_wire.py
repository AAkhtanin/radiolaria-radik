"""Portable verification of one exact owner choice. No catalogue-derived authority."""
from . import home_pickup_wire as bag, home_public_terms as public, public_documents as p
from .home_domain_package import integer
from .kitchen_stock import BAG

ADDRESS = 'handoff.receiver.v01'
APPROVAL = 'handoff.approval.v01'
RECEIPT = 'handoff.disposition.v01'
QUERY = 'handoff.query.v01'
RULE = 'owner.exact_terms.v01'
BASE = 'owner installation build issued until '
PROFILES = {
    ADDRESS: ('address_handoff', 'current_owner receipt_only'),
    APPROVAL: ('approve_handoff', 'current_purchaser exact_quote explicit_seller own_kitchen within_limit'),
    RECEIPT: ('decide_handoff', 'current_service original_quote signed_approval explicit_choice'),
}
STATUS = {'RELEASE': 'RELEASED', 'REFUSE': 'REFUSED'}


def reviewed(card, purpose, record):
    m = bag.reviewed(card, purpose, record)
    subject, validators = PROFILES[purpose]
    root = record['review']
    data = root['input']
    report = data['root_review_packet']
    claims = report['synthesis_proposal']['normalized_claims']
    p.require(len(claims) == 1 and claims[0]['subject'] == claims[0]['predicate'] == subject
              and claims[0]['claim_id'] == 'candidate:' + p.digest(m)
              and bag.same(claims[0]['object_or_value'], m)
              and sorted(report['required_validator_ids']) == sorted(validators.split())
              and data['post_vv_bundle']['post_vv_passed'] is True
              and data['permission_state']['permission_ref'] is None
              and data['decision_input_id'] == root['result']['decision_input_id']
              and root['result']['effect_requested'] is False, 'public_handoff_review')
    return m


def receiver(value):
    p.shape(value, 'card address')
    m = reviewed(value['card'], ADDRESS, value['address'])
    p.shape(m, BASE + 'signer profile')
    p.require(m['signer'] == value['card']['signer'] and m['profile'] == BAG['version']
              and m['until'] <= m['issued'] + 3600, 'public_handoff_address')
    return m


def quote(v):
    p.shape(v, 'listing data response rule read')
    p.digest_format(v['read'])
    ad = p.advertisement(v['listing'], current=False)
    seller = ad['endpoint']
    data, span, rule = v['data'], v['response'], v['rule']
    p.shape(data, 'card request')
    p.shape(span, 'operation request reply signer started_ns ended_ns')
    p.shape(rule, 'profile seller document ceiling_minor')
    buyer = data['card']
    p.require(type(span['started_ns']) is type(span['ended_ns']) is int
              and span['started_ns'] <= span['ended_ns'], 'public_document_origin')
    result = public.reply(seller, 'DOMAIN_QUOTE', data, span)
    at = span['ended_ns'] // 10**9
    verdict = public.first_read(v['listing'], buyer, data['request'], result, at, live=False)
    doc = result['document']['value']
    terms = doc['terms']
    p.require(verdict['reason'] == 'PUBLIC_INFORMATION_ONLY' and verdict['action'] is False
              and result['credential'] is None and seller['signer'] != buyer['signer']
              and doc['schema'] == public.PURPOSE and rule['profile'] == RULE and rule['seller'] == verdict['seller']
              and rule['document'] == verdict['document'] and doc['available'] >= 1
              and doc['product'] == BAG['product'] and terms['unit'] == BAG['unit']
              and type(terms['quantity']) is int and terms['quantity'] == 1
              and terms['currency'] == 'GAME_EUR' and terms['delivery'] == 'local_pickup'
              and terms['price_minor'] <= integer(rule['ceiling_minor'], 1, 100000),
              'public_handoff_terms')
    return result, doc, seller, buyer


def fields(v, lot):
    result, doc, seller, buyer = quote(v['quote'])
    p.require(bag.same(v['receiver']['card'], buyer), 'public_handoff_address')
    rule = v['quote']['rule']
    return dict(lot=bag.batch(lot), recipient=buyer['signer'], buyer=buyer['signer'], seller=seller['signer'],
                product=doc['product'], item=doc['item'], quantity=1, unit=doc['terms']['unit'],
                document=p.digest(result['document']), terms=doc['terms'], rule=p.digest(rule),
                ceiling_minor=rule['ceiling_minor'], quote=p.digest(v['quote']), receiver=p.digest(v['receiver']))


def approval(packet):
    p.shape(packet, 'quote receiver approval')
    address = receiver(packet['receiver'])
    m = reviewed(packet['receiver']['card'], APPROVAL, packet['approval'])
    detail = fields(packet, m['lot'])
    p.shape(m, BASE + ' '.join(detail))
    q = packet['quote']
    p.require(bag.same({k: m[k] for k in detail}, detail)
              and all(m[k] == address[k] for k in ('owner', 'installation', 'build'))
              and max(address['issued'], q['response']['ended_ns'] // 10**9) <= m['issued']
              and m['until'] <= min(address['until'], q['listing']['value']['until']),
              'public_handoff_approval')
    return m, detail


def choice(value, reason):
    p.require(value in ('RELEASE', 'REFUSE') and type(reason) is str
              and (reason or value == 'RELEASE'), 'public_handoff_choice')
    if reason:
        bag.text(reason, 360)
    return dict(choice=value, reason=reason)


def decision(packet, receipt):
    grant, detail = approval(packet)
    seller = packet['quote']['listing']['value']['endpoint']
    m = reviewed(seller, RECEIPT, receipt)
    expected = bag.handoff_fields(packet, detail)
    p.shape(m, BASE + 'choice reason ' + ' '.join(expected))
    choice(m['choice'], m['reason'])
    p.require(bag.same({k: m[k] for k in expected}, expected)
              and m['installation'] != grant['installation']
              and grant['issued'] <= m['issued'] < m['until'] <= grant['until'], 'public_handoff_decision')
    return m


def query(data, listing):
    p.shape(data, 'card request')
    cmd = p.verify(data['card'], QUERY, data['request'])
    p.shape(cmd, 'target listing action approval packet nonce')
    p.digest_format(cmd['nonce'])
    p.digest_format(cmd['approval'])
    p.require(cmd['listing'] == p.digest(listing) and cmd['target'] == listing['value']['endpoint']['signer']
              and cmd['target'] != data['card']['signer'], 'public_handoff_target')
    packet = cmd['packet']
    if cmd['action'] == 'PRESENT':
        p.require(packet and bag.same(packet['receiver']['card'], data['card'])
                  and bag.same(packet['quote']['listing'], listing)
                  and cmd['approval'] == p.digest(packet['approval']), 'public_handoff_target')
    else:
        p.require(cmd['action'] == 'CHECK' and packet is None, 'public_handoff_target')
    return cmd


def reply(packet, data, proof):
    q = packet['quote']
    seller = q['listing']['value']['endpoint']
    cmd = query(data, q['listing'])
    p.require(cmd['approval'] == p.digest(packet['approval'])
              and bag.same(data['card'], packet['receiver']['card'])
              and (cmd['packet'] is None or bag.same(cmd['packet'], packet)), 'public_handoff_target')
    result = public.reply(seller, 'DOMAIN_HANDOFF', data, proof)
    p.shape(result, 'status receipt')
    if result['receipt'] is None:
        p.require(result['status'] in ('PENDING', 'UNKNOWN', 'REJECTED'), 'public_handoff_decision')
    else:
        m = decision(packet, result['receipt'])
        p.require(result['status'] == STATUS[m['choice']], 'public_handoff_decision')
    return result
