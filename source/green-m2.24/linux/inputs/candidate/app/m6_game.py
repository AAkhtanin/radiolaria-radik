"""Integer preferences over posted choices. No settlement or approval."""
from .public_documents import require

OUT = 'REFUSE'


def number(value):
    require(type(value) is int and 0 <= value <= 10**7, 'm6_cent_amount')
    return value


def best(options, score):
    high = max(map(score, options))
    return sorted(k for k in options if score(k) == high)


def frontier(payoffs):
    def dominates(a, b):
        return a != b and all(x >= y for x, y in zip(a, b, strict=True))
    return sorted(k for k, v in payoffs.items() if not any(dominates(w, v) for w in payoffs.values()))


def gains(players, options):
    moves = {}
    for here, item in options.items():
        moves[here] = []
        for i, actor in enumerate(players):
            possible = (list(options) if not i else {here, OUT} if actor in item['parties'] else {here})
            def gain(k):
                return options[k]['u'][i] - item['u'][i]
            top = best(possible, gain)
            moves[here].append([gain(top[0]), top])
    return moves


def evaluate(model):
    mills, banks = model['mills'], model['banks']
    people = model['actors']
    require(len(people) == len(set(people)) == 5 and set(people[1:]) == set(mills) | set(banks)
            and len(mills) == len(banks) == 2, 'm6_game_roles')
    sunk, cap = number(model['search']), number(model['budget'])
    if model['value'] is not None:
        number(model['value'])
    outside = [-sunk] + [0] * (len(people) - 1)
    options = {OUT: dict(state='AVAILABLE', parties=[], price=0, fee=0, gross=0, paid=sunk,
                         reasons=[], ir=True, u=outside)}
    for s in sorted(mills):
        sell = mills[s]
        for b in sorted(banks):
            bank = banks[b]
            price = number(sell['price'])
            fee = bank.get('fee')
            gross = None if fee is None else price + number(fee)
            paid = None if gross is None else gross + sunk
            item = options[s+'+'+b] = dict(price=price, fee=fee, gross=gross, paid=paid,
                                           parties=[s,b], u=None, ir=None, reasons=[])
            if not bank['visible']:
                item.update(state='HIDDEN', reasons=['OUTSIDE_SCOPE'])
                continue
            issues = list(sell['excluded'])
            if model['obligation']:
                issues.append('OUTSTANDING_OBLIGATION')
            coverage = bank.get('serves', {}).get(s)
            ready = [sell.get('ready'), bank.get('ready')]
            require(all(v is None or type(v) is bool for v in [coverage]+ready), 'm6_flag')
            if issues:
                state = 'HARD_EXCLUSION'
            elif coverage is False:
                state = 'INCOMPATIBLE'
            elif False in ready:
                state = 'POSTED_REFUSAL'
            elif None in [coverage, fee]+ready:
                state = 'UNRESOLVED'
            elif paid > cap:
                state = 'OVER_BUDGET'
            else:
                state = 'AVAILABLE'
            item.update(state=state, reasons=issues or ([state] if state != 'AVAILABLE' else []))
            if state != 'AVAILABLE':
                continue
            if None in (model['value'], sell.get('expense'), bank.get('expense')):
                item['reasons'].append('UNKNOWN_PREFERENCES')
                continue
            u = {people[0]:model['value']-paid, s:price-number(sell['expense']), b:fee-number(bank['expense'])}
            item['u'] = [u.get(name, 0) for name in people]
            item['ir'] = all(x >= y for x, y in zip(item['u'], outside, strict=True))
    live = {k:v for k,v in options.items() if v['state']=='AVAILABLE'}
    unknown = any(x['u'] is None for x in live.values())
    missing = any(x['state']=='UNRESOLVED' for x in options.values())
    result = dict(options=options, actors=people, cost=sunk, choice=[], least=None, agreement=None,
                  front=None, moves=None, status='UNKNOWN_PREFERENCES' if unknown else 'INCOMPLETE' if missing else 'EVALUATED')
    if unknown:
        return result
    rational = [k for k,v in live.items() if v['ir']]
    deals = [k for k in rational if k != OUT]
    result.update(least=best(deals, lambda k:-live[k]['paid']) if deals else [],
                  agreement=best(rational, lambda k:sum(live[k]['u'])),
                  front=frontier({k:v['u'] for k,v in live.items()}), moves=gains(people, live))
    if not missing:
        result['choice'] = best(rational, lambda k:live[k]['u'][0])
        if result['choice'] == [OUT]:
            result['status'] = 'WALK_AWAY' if len(live)>1 else 'NO_DEAL'
    return result


def comparison(previous, result):
    if not previous:
        return None
    before, after = previous['options'], result['options']
    deltas = []
    for a in previous['choice']:
        for b in result['choice']:
            delta = [y-x for x,y in zip(before[a]['u'], after[b]['u'], strict=True)]
            deltas.append(dict(old=a, new=b, utility_change=delta, sum_change=sum(delta),
                price_change=after[b]['price']-before[a]['price'], fee_change=after[b]['fee']-before[a]['fee'],
                information_change=result['cost']-previous['cost']))
    return deltas
