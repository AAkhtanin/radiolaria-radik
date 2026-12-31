"""Read fixed lots from a signed Green directory response. No network or state."""
import re

from . import public_documents as p, home_public_terms as terms

ROUTE = 38565  # Logical publisher route in the shared directory, never a dial target.


def query(words, quantity):
    p.require(type(quantity) is int and 1 <= quantity <= 1440, 'public_search_quantity')
    p.require(type(words) is list and len(words) <= 8
              and all(p.words(p.label(t, 64)) == [t] for t in words), 'public_lookup_terms')
    return dict(terms=list(words), quantity=quantity)


def route_card(card):
    """Derive a separate card to be signed by this seller when publishing."""
    p.endpoint(card)
    return dict(card, port=ROUTE)


def verified_route(card, signed, *, live=True):
    """Join a signed listing to an independently admitted seller identity."""
    ad = p.advertisement(signed, current=live)
    p.require(ad['endpoint'] == route_card(card) and ad['owner'] == card['signer']
              and ad['capability'] == p.DOMAIN_CAPABILITY and ad['descriptor']['reserve'] is None,
              'public_seller_route')
    return ad


def read(card, words, quantity, span, *, live=True):
    """Verify the original request, directory signature, resolver records and each row."""
    data = query(words, quantity)
    request = span['request']
    p.shape(request, 'version operation nonce data')
    p.digest_format(request['nonce'])
    # Numeric equality alone would accept 24.0 in place of 24.
    p.require(p.raw(request['data']) == p.raw(data), 'public_document_origin')
    result = terms.reply(card, 'DOMAIN_SEARCH', data, span)
    reply = span['reply']['value']
    p.shape(reply, 'nonce request_sha256 received_ns finished_ns result')
    p.require(type(reply['received_ns']) is type(reply['finished_ns']) is int
              and 0 < reply['received_ns'] <= reply['finished_ns'], 'public_document_time')
    p.shape(result, 'advertisements resolution')
    rows, resolution = result['advertisements'], result['resolution']
    p.shape(resolution, 'records query report_sha256')
    p.digest_format(resolution['report_sha256'])
    p.require(type(resolution['query']) is str and re.fullmatch('query:public_service:[0-9a-f]{32}', resolution['query'])
              and type(rows) is list and len(rows) <= 32
              and resolution['records'] == ['offer:' + p.digest(row) for row in rows],
              'public_directory_candidates')
    seen = {card['signer']}
    for row in rows:
        ad = p.advertisement(row, current=live)
        ident = ad['endpoint']['signer']
        p.require(ad['capability'] == p.DOMAIN_CAPABILITY and ident not in seen
                  and set(words).intersection(ad['terms']), 'public_directory_candidates')
        seen.add(ident)
        d = ad['descriptor']
        p.require(ad['endpoint']['port'] == ROUTE and d['reserve'] is None
                  and d['default'] == quantity and (quantity == 1 or d['minimum'] == d['maximum'] == quantity),
                  'public_fixed_offer')
    return rows
