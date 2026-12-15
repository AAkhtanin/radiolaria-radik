"""One recorded decision about one released bag. This view grants no permission."""
from . import home_handoff_wire as handoff, home_pickup_wire as pickup, public_documents as p
from .kitchen_stock import BAG_SHA

PROFILE = 'green.handoff.local_disposition.v01'
ERROR = 'public_handoff_window'


def limited(packet):
    return packet['handoff']['statement']['purpose'] == handoff.RECEIPT


def propose(packet, join, permit, seen):
    """Build the small candidate that the cook's existing Root and receipt will bind."""
    order = packet['order']
    q = order['quote']
    bundle = q['response']['reply']['value']['result']
    spans = [q['listing']['value'], bundle['offer']['value'], bundle['document']['value']]
    for source in (order['receiver']['address'], order['approval'], packet['handoff'], permit):
        spans.append(source['statement']['value']['material'])
    starts = [v['issued'] for v in spans] + [join['value']['at'], seen['value']['at']]
    ends = [v['until'] for v in spans] + [q['data']['request']['value']['until']]
    # The packet covers the complete signed quote, address, approval and disposition,
    # including their material, Root claims, installation, build and signer pins.
    return dict(profile=PROFILE, start_s=max(starts), until_s=min(ends),
                dependencies_sha256=p.digest(dict(packet=p.digest(packet), register=p.digest(join),
                                                  permit=p.digest(permit), observation=p.digest(seen))))


def kitchen(card, record, purpose, subject, validators, permission):
    material = pickup.reviewed(card, purpose, record)
    review = record['review']
    data = review['input']
    report = data['root_review_packet']
    claims = report['synthesis_proposal']['normalized_claims']
    needed = permission is not None
    p.require(len(claims) == 1 and claims[0]['subject'] == claims[0]['predicate'] == subject
              and claims[0]['claim_id'] == 'candidate:' + p.digest(material)
              and pickup.same(claims[0]['object_or_value'], material)
              and sorted(report['required_validator_ids']) == sorted(validators.split())
              and data['post_vv_bundle']['post_vv_passed'] is True
              and data['decision_input_id'] == review['result']['decision_input_id']
              and review['result']['effect_requested'] is False
              and pickup.same(data['permission_state'], dict(permission_ref=permission,
                              permission_required=needed, permission_scope_valid=True,
                              user_permission_present=needed)), ERROR)
    return material


def intersection(spans, observations, at):
    """A sweep of half-open intervals at integer-second precision."""
    left, right = spans[0]
    for start, end in spans:
        p.require(type(start) is type(end) is int and start < end, ERROR)
        if start > left:
            left = start
        if end < right:
            right = end
    for point in observations:
        p.require(type(point) is int, ERROR)
        if point > left:
            left = point
    p.require(type(at) is int and left <= at < right, ERROR)
    return left, right


def verify(owner, packet, join, permit, seen, request, receipt):
    """Reopen original signed inputs independently of propose(), including on a cold read."""
    order = packet['order']
    q = order['quote']
    # decision rechecks the public request and signed response, exact buyer rule,
    # item, unit, quantity, price ceiling and every upstream Root statement.
    release = handoff.decision(order, packet['handoff'])
    approval = order['approval']['statement']['value']['material']
    address = order['receiver']['address']['statement']['value']['material']
    ad = q['listing']['value']
    bundle = q['response']['reply']['value']['result']
    offer, terms = bundle['offer']['value'], bundle['document']['value']
    card = order['receiver']['card']
    reg = p.verify(card, 'pickup.join.v01', join)
    observed = p.verify(card, pickup.OBSERVE, seen)
    grant = kitchen(card, permit, pickup.PERMIT, 'authorize_inspection',
                    'local_owner verified_transfer both_choices', None)
    token = p.digest(permit)
    result = kitchen(card, receipt, pickup.RECEIPT, 'decide_pickup',
                     'verified_handoff current_cook recorded_observation explicit_choice',
                     'owner:pickup:' + token)
    p.shape(owner, 'owner installation build')
    p.shape(request, 'id permit observation choice reason')
    p.shape(reg, 'id anchor packet at')
    p.shape(observed, 'id permit at text nonce')
    p.require(all(pickup.same({k: m[k] for k in owner}, owner)
                  for m in (address, approval, grant, result)), ERROR)
    key = pickup.decision_id(release)
    anchor = dict(buyer=card['signer'], seller=ad['endpoint']['signer'], rule=q['rule'])
    p.require(release['choice'] == 'RELEASE' and release['seller'] == terms['issuer'] == anchor['seller']
              and release['buyer'] == release['recipient'] == grant['cook'] == result['cook'] == card['signer']
              and release['transfer'] == result['transfer'] and release['lot'] == result['lot']
              and result['profile'] == BAG_SHA and reg['anchor'] == p.digest(anchor)
              and key == reg['id'] == grant['id'] == observed['id'] == request['id'] == result['id']
              and reg['packet'] == grant['packet'] == result['packet'] == p.digest(packet)
              and token == observed['permit'] == request['permit']
              and request['observation'] == result['observation'] == p.digest(seen)
              and result['input'] == p.digest(request) and grant['allow'] == pickup.ACTIONS
              and result['choice'] == request['choice'] in pickup.ACTIONS
              and result['reason'] == request['reason'], ERROR)
    spans = [(v['issued'], v['until']) for v in (ad, terms, offer, address, approval, release, grant)]
    p.require(q['data']['request']['value']['until'] == offer['until']
              and q['response']['ended_ns'] // 10**9 <= approval['issued']
              and release['issued'] <= reg['at'] <= grant['issued'] <= observed['at']
              and result['until'] <= grant['until'] <= release['until'], ERROR)
    start, until = intersection(spans, [reg['at'], observed['at']], result['issued'])
    binding = dict(packet=result['packet'], register=p.digest(join),
                   permit=request['permit'], observation=request['observation'])
    expected = dict(profile=PROFILE, start_s=start, until_s=until, dependencies_sha256=p.digest(binding))
    # Existing receipts predate this field. Never re-sign them or report a derived
    # interval as a signed one. New decisions must pass the signed-field check below.
    signed = 'window' in result
    if signed:
        p.require(pickup.same(result['window'], expected), ERROR)
    return dict(expected, at_s=result['issued'], signed=signed, historical=True, action=False)
