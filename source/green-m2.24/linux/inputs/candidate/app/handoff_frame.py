"""Closed wire profile shared by owner, buyer and directory. No authority or state."""
import re
import time
from app import public_documents as p

MODE = 'green-handoff/1'
OP = 'DOMAIN_HANDOFF'
BAG = 'lot recipient seller buyer product item quantity unit document terms rule ceiling_minor quote receiver'


def check(ok):
    p.require(ok, 'public_handoff_binding')


def reviewed(card, purpose, record, fields):
    """Join a signed statement to the exact review. Action policy stays with Home."""
    p.shape(record, 'statement review')
    statement = p.verify(card, 'handoff.' + purpose + '.v01', record['statement'])
    p.shape(statement, 'material decision root_sha256')
    m, review = statement['material'], record['review']
    p.shape(m, 'owner installation build issued until ' + fields)
    p.digest_format(m['build'])
    for key in ('owner', 'installation'):
        p.label(m[key], 128)
    check(type(m['issued']) is type(m['until']) is int and m['issued'] < m['until'])
    p.shape(review, 'kernel input result')
    p.shape(review['kernel'], 'kernel_id kernel_version transition_registry precedence_order llm_dependency_allowed effect_access')
    req, res = review['input'], review['result']
    p.shape(req, 'decision_input_id transaction_id target_root_id root_review_packet post_vv_bundle '
                 'gt_advisory policy_state permission_state temporal_state conflict_state prior_root_state')
    p.shape(res, 'decision_id decision_input_id transaction_id target_root_id decision reason_code '
                 'selected_candidate_id transition_decision hard_failure_reasons missing_evidence_refs conflict_set_ids '
                 'prior_decision_id root_commit_created permission_created final_output_created effect_requested')
    check(statement['root_sha256'] == p.digest(review) and res['decision_id'] == statement['decision']
          and res['decision_input_id'] == req['decision_input_id'] and res['decision'] == 'ACCEPT'
          and res['permission_created'] is False and res['effect_requested'] is False
          and res['target_root_id'] == req['target_root_id'] == 'root:green:installation:' + m['installation']
          and res['transaction_id'] == req['transaction_id'] == 'transaction:' + p.digest(m)
          and res['selected_candidate_id'] == 'candidate:' + p.digest(m))
    return m


def bag(m, seller, buyer):
    check(m['buyer'] == m['recipient'] == buyer and m['seller'] == seller
          and re.fullmatch('[A-Z0-9][A-Z0-9_-]{1,31}', m['lot'])
          and m['product'] == 'Wheat flour' and m['unit'] == '1 kg bag'
          and type(m['quantity']) is int and m['quantity'] == 1)
    p.label(m['item'], 40)
    for k in ('document', 'rule', 'quote', 'receiver'):
        p.digest_format(m[k])
    price = m['terms']['price_minor']
    check(type(price) is type(m['ceiling_minor']) is int and 1 <= price <= m['ceiling_minor'] <= 100000
          and p.raw(m['terms']) == p.raw(dict(unit=m['unit'], quantity=1, price_minor=price,
                                              currency='GAME_EUR', delivery='local_pickup')))


def reply(card, msg, signed):
    body = p.verify(card, 'reply.' + msg['operation'], signed)
    p.shape(body, 'nonce request_sha256 received_ns finished_ns result')
    check(body['nonce'] == msg['nonce'] and body['request_sha256'] == p.digest(msg)
          and type(body['received_ns']) is type(body['finished_ns']) is int
          and body['received_ns'] <= body['finished_ns'])
    return body['result']


def presentation(query, buyer, seller):
    packet = query['packet']
    p.shape(packet, 'quote receiver approval')
    q, receiver = packet['quote'], packet['receiver']
    p.shape(q, 'listing data response rule read')
    p.digest_format(q['read'])
    ad = p.advertisement(q['listing'])
    check(p.digest(q['listing']) == query['listing'] and ad['endpoint'] == seller
          and ad['capability'] == p.DOMAIN_CAPABILITY and ad['descriptor']['reserve'] is None
          and query['approval'] == p.digest(packet['approval']))
    m = reviewed(buyer, 'approval', packet['approval'], BAG)
    bag(m, seller['signer'], buyer['signer'])
    p.shape(receiver, 'card address')
    check(receiver['card'] == buyer)
    addr = reviewed(receiver['card'], 'receiver', receiver['address'], 'signer profile')
    check(addr['profile'] == 'green.kitchen.bag.v01' and addr['signer'] == receiver['card']['signer'] == m['buyer']
          and all(addr[k] == m[k] for k in ('installation', 'owner', 'build')) and m['receiver'] == p.digest(receiver)
          and addr['issued'] <= m['issued'] <= time.time() < m['until'] <= min(addr['until'], ad['until']))
    check(m['quote'] == p.digest(q) and m['rule'] == p.digest(q['rule'])
          and p.raw(q['rule']) == p.raw(dict(profile='owner.exact_terms.v01', seller=m['seller'],
                                             document=m['document'], ceiling_minor=m['ceiling_minor'])))
    span = q['response']
    p.shape(span, 'operation signer started_ns ended_ns request reply')
    p.shape(q['data'], 'card request')
    visitor = q['data']['card']
    ask = p.verify(visitor, 'domain.ask', q['data']['request'])
    p.shape(ask, 'case target listing quantity until')
    check(visitor == buyer and ask['target'] == m['seller'] and ask['listing'] == query['listing']
          and type(ask['quantity']) is int and ask['quantity'] == 1 and ask['until'] == ad['until']
          and re.fullmatch('[a-f0-9]{32}', ask['case']))
    msg = span['request']
    p.shape(msg, 'version operation nonce data')
    p.digest_format(msg['nonce'])
    check(msg['version'] == p.VERSION and msg['operation'] == span['operation'] == 'DOMAIN_QUOTE'
          and msg['data'] == q['data'] and span['signer'] == m['seller']
          and type(span['started_ns']) is type(span['ended_ns']) is int
          and span['started_ns'] <= span['ended_ns'] < (m['issued'] + 1) * 10**9)
    result = reply(seller, msg, span['reply'])
    p.shape(result, 'offer document credential')
    doc = p.verify(seller, 'domain.public_terms.v01', result['document'])
    offer = p.verify(seller, 'domain.offer', result['offer'])
    p.shape(doc, 'schema issuer listing revision owner package inventory product item available terms issued until')
    p.shape(offer, 'case request_sha256 visitor issuer listing package_sha256 owner_data_sha256 issued until result_type document')
    p.shape(offer['document'], 'item label available eligible')
    check(result['credential'] is None and p.digest(result['document']) == m['document']
          and doc['listing'] == offer['listing'] == query['listing'] and doc['issuer'] == offer['issuer'] == m['seller']
          and offer['case'] == ask['case'] and offer['request_sha256'] == p.digest(q['data']['request'])
          and offer['visitor'] == m['buyer'] and doc['until'] == offer['until'] == ad['until']
          and type(doc['available']) is int and doc['available'] >= 1
          and all(doc[k] == m[k] for k in ('product', 'item', 'terms')))


def question(data, seller, listing=None):
    p.shape(data, 'card request')
    buyer = data['card']
    q = p.verify(buyer, 'handoff.query.v01', data['request'])
    p.shape(q, 'target listing action approval packet nonce')
    for k in ('approval', 'listing', 'nonce'):
        p.digest_format(q[k])
    check(seller['port'] == 38565 and buyer['signer'] != q['target'] == seller['signer'])
    if listing is not None:
        check(p.advertisement(listing)['endpoint'] == seller and q['listing'] == p.digest(listing))
    if q['action'] == 'PRESENT':
        presentation(q, buyer, seller)
    else:
        check(q['action'] == 'CHECK' and q['packet'] is None)


def answer(data, seller, result):
    p.shape(result, 'status receipt')
    status = result['status']
    if status in ('PENDING', 'UNKNOWN', 'REJECTED'):
        check(result['receipt'] is None)
        return
    check(status in ('RELEASED', 'REFUSED'))
    m = reviewed(seller, 'disposition', result['receipt'], BAG + ' approval transfer choice reason')
    bag(m, seller['signer'], data['card']['signer'])
    check(m['approval'] == data['request']['value']['approval']
          and m['transfer'] == p.digest({k: m[k] for k in ('seller', 'lot', 'recipient', 'approval')}))
    check((m['choice'], status) in (('RELEASE', 'RELEASED'), ('REFUSE', 'REFUSED')))
    if status == 'REFUSED' or m['reason'] != '':
        check(p.label(m['reason'], 360) == m['reason'])
