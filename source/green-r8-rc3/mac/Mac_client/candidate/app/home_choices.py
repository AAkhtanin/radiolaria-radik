"""An explicit kitchen rule and a local comparison of signed public reads.

These records describe observations. They are never inputs to approval,
reservation, payment or transfer. A separate, scoped issuer statement
can qualify a seller for this comparison only.
"""
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import home_domain_package as pkg, home_domain_wire as wire
from . import home_public_terms as terms, public_documents as p

NS = 10**9


def policy(v):
    qualified = type(v) is dict and 'supplier' in v
    p.shape(v, 'ceiling_minor min_seconds' + (' supplier' if qualified else ''))
    result = dict(profile='green.kitchen_comparison.v01', product='Wheat flour', unit='1 kg bag',
                quantity=1, currency='GAME_EUR', delivery='local_pickup', basis=terms.ALL_IN,
                criterion='LOWEST_COST', ceiling_minor=pkg.integer(v['ceiling_minor'], 1, 100000),
                min_seconds=pkg.integer(v['min_seconds'], 0, 3600))
    if qualified:
        required = v['supplier']
        p.shape(required, 'issuer attribute')
        subject = {k: result[k] for k in ('product', 'unit', 'quantity', 'ceiling_minor', 'currency', 'delivery')}
        terms.rule(dict(subject, profile='green.read_policy.v01', **required))
        result.update(profile='green.kitchen_comparison.v02', supplier=required)
    return result


def head(db, before=None):
    row = db.execute("""SELECT id FROM discovery WHERE json_extract(body,'$.kind')='KITCHEN'
                       AND (? IS NULL OR rowid<?) ORDER BY rowid DESC LIMIT 1""", (before, before)).fetchone()
    return row[0] if row else None


def binding(discovery, spec):
    """Freeze the last explicit rule locally before sending a flour query."""
    if spec.get('reading') != 'PUBLIC_ONLY' or spec['words'] != ['flour']:
        return {}
    with discovery.d.db() as db:
        current = head(db)
    if not current:
        return {}
    rule = discovery.get(current, 'KITCHEN')
    return dict(kitchen=rule['id'], kitchen_sha256=p.digest(rule))


def reasons(rule, doc, now):
    """Evaluate all constraints without converting absent costs to numbers."""
    out = []
    contract = doc.get('terms') or {}
    if doc.get('product') != rule['product']:
        out.append('PRODUCT_MISMATCH')
    for field in ('unit', 'quantity', 'currency', 'delivery'):
        if p.raw(contract.get(field)) != p.raw(rule[field]):
            out.append(field.upper() + '_MISMATCH')
    if doc.get('schema') != terms.ALL_IN_PURPOSE or contract.get('basis') != rule['basis']:
        out.append('ALL_IN_NOT_CONFIRMED')
    price = contract.get('price_minor')
    if type(price) is not int or not 1 <= price <= 100000:
        out.append('PRICE_UNAVAILABLE')
    elif price > rule['ceiling_minor']:
        out.append('ABOVE_LIMIT')
    if type(doc.get('available')) is not int or doc['available'] < rule['quantity']:
        out.append('INSUFFICIENT_STOCK')
    if not doc['issued'] * NS <= now < doc['until'] * NS:
        out.append('OUTSIDE_VALIDITY')
    elif doc['until'] * NS - now < rule['min_seconds'] * NS:
        out.append('TOO_LITTLE_TIME')
    return out


def rank(candidates):
    eligible = [r for r in candidates if not r['reasons']]
    if not eligible:
        return 'NO_ELIGIBLE', []
    least = min(r['price_minor'] for r in eligible)
    lowest = sorted(r['seller'] for r in eligible if r['price_minor'] == least)
    return ('LOWEST_COST' if len(lowest) == 1 else 'TIE'), lowest


def order(*stamps):
    p.require(all(type(t) is int and t > 0 for t in stamps) and list(stamps) == sorted(stamps),
              'public_choice_time')


def received(db, search, before=None):
    # Use the durable log, never the rolling UI window. Do not silently omit
    # an already received answer from this search or ignore a changed listing.
    p.require(not db.execute("""SELECT 1 FROM discovery WHERE json_extract(body,'$.kind')='STALE'
              AND json_extract(body,'$.search')=? AND (? IS NULL OR rowid<?) LIMIT 1""", (search, before, before)).fetchone(), 'public_choice_stale')
    return [r[0] for r in db.execute("""SELECT r.id FROM discovery r JOIN discovery o
      ON o.id=json_extract(r.body,'$.opened') WHERE json_extract(r.body,'$.kind')='READ'
      AND json_extract(o.body,'$.search')=? AND (? IS NULL OR r.rowid<?) ORDER BY r.id LIMIT 33""", (search, before, before))]


def evidence(discovery, query, read_id):
    # history reopens and verifies both signed directory results, the exact
    # visitor question, seller reply, offer, document and saved verdict.
    h = discovery.history(read_id)
    start, end = h['opened'], h['read']
    p.require(start['route'] == 'DIRECTORY' and start.get('reading') == 'PUBLIC_ONLY',
              'public_choice_origin')
    visitor = start['data']['card']
    span = end['proof']
    bundle = span['reply']['value']['result']
    doc = bundle['document']['value']
    confirm = start['confirmed']
    verdict = end['verdict']
    p.require(start['search'] == query['id'] and start['scope'] == query['scope']
              and start['directory'] == query['directory']
              and visitor['certificate'] == p.certificate_for(discovery.d.home.folder / 'domain-visitor')
              and len({visitor['signer'], doc['issuer'], query['directory']['signer']}) == 3
              and verdict['reason'] == 'PUBLIC_INFORMATION_ONLY' and verdict['signature'] == 'VERIFIED'
              and verdict['action'] is False and verdict['admitted'] is False and verdict['applicable'] is None
              and bundle['credential'] is None and verdict['seller'] == doc['issuer']
              and verdict['document'] == p.digest(bundle['document']), 'public_choice_origin')
    order(query['at_ns'], confirm['started_ns'], confirm['ended_ns'], start['at_ns'],
          span['started_ns'], span['ended_ns'], end['at_ns'])
    offer = bundle['offer']
    p.require(type(offer['value']['until']) is int and doc['issued'] * NS <= span['started_ns']
              and span['ended_ns'] < doc['until'] * NS, 'public_choice_time')
    row = dict(seller=doc['issuer'], owner=doc['owner'], listing=doc['listing'], revision=doc['revision'],
               schema=doc['schema'], document=verdict['document'], package=doc['package'], inventory=doc['inventory'],
               product=doc['product'], item=doc['item'], available=doc['available'], terms=doc['terms'],
               price_minor=doc['terms']['price_minor'], issued=doc['issued'], until=doc['until'])
    observation = dict(read=end['id'], opened=start['id'], quote=p.digest(offer), case=start['case'],
                       history_sha256=p.digest(h), reply_sha256=p.digest(span['reply']),
                       buyer=visitor['signer'], at_ns=end['at_ns'])
    return row, observation, start, end



def supplier(rule, query, row, seen, statement, now, failures):
    """Check a v01 seller attribute countersigned for this exact public read."""
    if statement is None:
        failures.append('SUPPLIER_UNCONFIRMED')
        return None
    required = rule['policy']['supplier']
    p.shape(statement, 'value signature')
    v, signature = statement['value'], statement['signature']
    p.shape(v, 'schema rule search read quote document credential')
    att = terms.attribute(v['credential'], row['seller'], now // NS)
    p.require(att['issuer'] == required['issuer'], 'public_choice_untrusted_issuer')
    expected = dict(schema='green.kitchen_attribute_binding.v01', rule=rule['id'], search=query['id'],
                    read=seen['read'], quote=seen['quote'], document=row['document'], credential=v['credential'])
    p.require(p.raw(v) == p.raw(expected) and att['issued'] >= seen['at_ns'] // NS,
              'public_choice_attribute_binding')
    p.require(type(signature) is str and re.fullmatch('[0-9a-f]{128}', signature),
              'public_choice_signature')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(required['issuer'])).verify(
            bytes.fromhex(signature), p.raw(expected))
    except InvalidSignature as exc:
        raise ValueError('public_choice_signature') from exc
    if att['attribute'] != required['attribute']:
        failures.append('SUPPLIER_ATTRIBUTE_MISMATCH')
    if att['until'] * NS - now < rule['policy']['min_seconds'] * NS:
        failures.append('SUPPLIER_TOO_LITTLE_TIME')
    return dict(issuer=att['issuer'], subject=att['subject'], attribute=att['attribute'],
                issued=att['issued'], until=att['until'], sha256=p.digest(statement))


def compare(discovery, v):
    return _comparison(discovery, v, None)


def reopen(discovery, report_id):
    """Recheck an observation against its original journal prefix. Never restore a lease."""
    saved = discovery.get(report_id, 'COMPARISON')
    args = dict(rule=saved['rule'], search=saved['search'], reads=saved.get('submitted', saved['reads']))
    if 'statements' in saved:
        args['statements'] = saved['statements']
    return _comparison(discovery, args, saved)


def _comparison(discovery, v, saved):
    from .home_discovery import key
    p.require(type(v) is dict and 'rule' in v, 'public_choice_rule')
    rule = discovery.get(v['rule'], 'KITCHEN')
    chosen = rule['policy']
    qualified = 'supplier' in chosen
    p.shape(v, 'rule search reads' + (' statements' if qualified else ''))
    requested = dict(ceiling_minor=chosen['ceiling_minor'], min_seconds=chosen['min_seconds'])
    if qualified:
        requested['supplier'] = chosen['supplier']
    expected = policy(requested)
    ids = v['reads']
    p.require(type(ids) is list and 2 <= len(ids) <= 32, 'public_choice_reads')
    unique = list(dict.fromkeys(wire.identifier(r) for r in ids))
    ids = sorted(unique)
    query = discovery.get(v['search'], 'SEARCH')
    spec = discovery.spec(query)
    grant = (discovery.get(query['scope'], 'SOURCE') if saved else discovery.source(query['scope'], 'SEARCH'))
    p.require(p.raw(chosen) == p.raw(expected) and spec == discovery.reading(['flour'])
              and query.get('kitchen') == rule['id'] and query.get('kitchen_sha256') == p.digest(rule)
              and (saved or binding(discovery, spec).get('kitchen_sha256') == p.digest(rule))
              and grant['action'] == 'SEARCH' and query['directory'] == grant['card']
              and not terms.search(grant['card'], [], grant['proof'], live=False), 'public_choice_rule')
    proof = query['proof']
    order(rule['at_ns'], grant['proof']['started_ns'], grant['proof']['ended_ns'], grant['at_ns'],
          proof['started_ns'], proof['ended_ns'], query['at_ns'])
    ads = terms.search(grant['card'], query['words'], proof, live=False)
    p.require(query['matches'] == [p.digest(a) for a in ads], 'public_choice_reads')
    dependencies = [rule, query, grant]
    by_seller, inputs = {}, []
    last = None
    for read_id in unique if qualified else ids:
        row, observation, start, end = evidence(discovery, query, read_id)
        dependencies.extend([start, end])
        confirmed = start['confirmed']
        observation['seller'] = row['seller']
        inputs.append(observation)
        if last is None or confirmed['ended_ns'] > last['ended_ns']:
            last = confirmed
        prior = by_seller.setdefault(row['seller'], row)
        p.require(p.raw(prior) == p.raw(row), 'public_choice_conflict')
    p.require(len(by_seller) >= 2, 'public_choice_two_sellers')
    visible = {p.digest(a) for a in terms.search(grant['card'], query['words'], last, live=False)}
    statements = v.get('statements', {})
    p.require(type(statements) is dict and set(statements) <= set(ids)
              and all(type(x) is dict for x in statements.values()), 'public_choice_statements')
    with discovery.d.db() as db:
        before = None
        if saved:
            before, = db.execute('SELECT rowid FROM discovery WHERE id=?', (saved['id'],)).fetchone()
        else:
            db.execute('BEGIN IMMEDIATE')
        p.require(head(db, before) == rule['id'] and received(db, query['id'], before) == ids,
                  'public_choice_reads')
        for event in dependencies:
            current = db.execute('SELECT body FROM discovery WHERE id=? AND (? IS NULL OR rowid<?)',
                                 (event['id'], before, before)).fetchone()
            p.require(current and current[0] == p.raw(event), 'public_choice_changed')
        p.require(discovery.d.owner() == rule['owner']
                  and (saved or discovery.source(grant['id'], 'SEARCH') == grant), 'public_directory_scope')
        now = saved['checked_ns'] if saved else time.time_ns()
        until = grant['until'] if saved else min(grant['until'], discovery.d.lease())
        p.require(max(i['at_ns'] for i in inputs) <= now < until * NS, 'public_choice_time')
        candidates = []
        for seller, row in by_seller.items() if qualified else sorted(by_seller.items()):
            observations = [i for i in inputs if i['seller'] == seller]
            seen = observations[0]
            failures = reasons(chosen, row, now)
            if row['listing'] not in visible:
                failures.append('NO_LONGER_LISTED')
            item = dict(row, read=seen['read'], quote=seen['quote'], reasons=failures)
            if qualified:
                # Repeated delivery of one ID is harmless. A second, distinct
                # read must not replace the original seller assessment.
                p.require(len(observations) == 1, 'public_choice_multiple_supplier_reads')
                item['supplier'] = supplier(rule, query, row, seen, statements.get(seen['read']), now, failures)
            candidates.append(item)
        status, lowest = rank(candidates)
        report = dict(kind='COMPARISON', id=saved['id'] if saved else key(), owner=rule['owner'],
            at_ns=saved['at_ns'] if saved else time.time_ns(),
            historical=True, rule=rule['id'], rule_sha256=p.digest(rule),
            search=query['id'], search_sha256=p.digest(query), directory=grant['card']['signer'],
            scope=grant['id'], scope_sha256=p.digest(grant), reads=ids, inputs=inputs, checked_ns=now,
            candidates=candidates, status=status, lowest=lowest, action=False, admitted=False,
            coverage='AMONG_OFFERS_RECEIVED', listed=len(ads), authority='PUBLIC_INFORMATION_ONLY')
        if qualified:
            report.update(submitted=v['reads'], required=chosen['supplier'], statements=statements)
        order(now, report['at_ns'])
        if saved:
            p.require(p.raw(saved) == p.raw(report), 'public_choice_history')
        else:
            db.execute('INSERT INTO discovery VALUES(?,?)', (report['id'], p.raw(report)))
    return report
