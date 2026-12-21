"""Finite preparation advice. Exact integer units, no execution rights."""
from math import prod
from .public_documents import require

OUT='OUT'
Q=10**9


def relation(values, keys):
    dominated={}
    for b in keys:
        for a in keys:
            diff=[x-y for x,y in zip(values[a],values[b],strict=True)]
            if min(diff)>=0 and max(diff)>0:
                dominated.setdefault(b,{})[a]=diff
    return dict(universe=sorted(keys),dominated_by=dominated,front=sorted(set(keys)-set(dominated)))


def compare(table):
    players=table['roles']
    d=table['outside']
    values=table['values']
    require(len(set(players))==len(players)==len(d)==len(table['epsilon']) and 1<=len(d)<=5,'players')
    require(OUT in values and values[OUT]==d and len(values)<=9,'outside')
    require(all(type(e) is int and 0<=e<=5*Q for e in table['epsilon']),'epsilon')
    require(all(len(v)==len(d) and all(t is None or type(t) is int and -4*Q<=t<=Q for t in v)
                for v in values.values()),'utility_range')
    feasible=sorted(set(values)-{OUT})
    known={k for k,v in values.items() if None not in v}
    missing=sorted(set(values)-known)
    gains={k:[x-y for x,y in zip(values[k],d,strict=True)] for k in known if None not in d}
    ir=sorted(k for k in feasible if k in gains and min(gains[k])>=0)
    full=relation(values,known)
    deals=relation(values,ir)
    products={k:str(prod(max(1,g) for g in gains[k])) for k in ir}
    require(all(len(n)<=80 for n in products.values()),'product_limit')
    order=sorted(deals['front'],key=lambda k:(-int(products[k]),k))
    leaders=[k for k in order if products[k]==products[order[0]]]
    if missing or table['unresolved']:
        status='NEEDS_MORE_EVIDENCE'
    elif not feasible:
        status='NO_DEAL_NO_FEASIBLE'
    elif not ir:
        status='NO_DEAL_BELOW_DISAGREEMENT'
    elif not any(max(gains[k]) for k in ir):
        status='NO_DEAL_ALL_ZERO_GAIN'
    else:
        status='RECOMMENDATION'
    best=leaders[0] if status=='RECOMMENDATION' else None
    return dict(feasible=feasible,missing=missing,status=status,gains=gains,ir=ir,
        vetoes={k:[players[i] for i,x in enumerate(v) if x<0] for k,v in gains.items() if min(v)<0},
        feasible_known=full,rational_deals=deals,fronts_complete=not missing and not table['unresolved'],
        rule='G4-floor-v1',factor_floor_fp=1,exponents=[1]*len(d),products=products,ranking=order,
        tied_leaders=leaders,selection=best,weak_ir=best is not None and min(gains[best])==0,
        tie_policy='ASCENDING_ID_DISPLAY_ONLY',creates_permission=False)


def test_profile(table, profile, outcome, domain, transition, omitted):
    """Check the exact action tuple, including profiles with the same payoff."""
    result={}
    values=table['values']
    require(transition(profile)==outcome,'joint_outcome')
    for i,role in enumerate(table['roles']):
        base=values[outcome][i]
        available=domain[i]
        require(profile[i] in available and len(available)==len(set(available))<=10,'own_action')
        checked=[]
        excluded=[]
        moves={}
        absent=[]
        for a in sorted(available):
            if a in omitted.get(role,[]):
                require(a!=profile[i],'keep_required')
                absent.append(a)
                continue
            target=profile.copy()
            target[i]=a
            dst=transition(target)
            checked.append(a)
            if dst is None:
                excluded.append(a)
                continue
            after=values[dst][i]
            delta=None if base is None or after is None else after-base
            moves[a]=dict(to=dst,profile=target,delta=delta)
        known=[v['delta'] for v in moves.values() if v['delta'] is not None]
        bound=max(known,default=None)
        threshold=table['epsilon'][i]
        complete=not absent and len(known)==len(moves) and not table['unresolved']
        verdict='EXCESS' if bound is not None and bound>threshold else 'WITHIN' if complete else 'UNKNOWN'
        result[role]=dict(legal=moves,incompatible=excluded,omitted=absent,checked=len(checked),domain=len(available),
            cardinality=len(moves) if not absent else None,complete=complete,epsilon=threshold,
            max_gain=bound,bound='EXACT' if complete else 'LOWER' if known else 'UNAVAILABLE',
            maximizing=[k for k,v in moves.items() if bound is not None and v['delta']==bound],
            verdict=verdict)
    verdicts={x['verdict'] for x in result.values()}
    return dict(profile=profile,outcome=outcome,owners=result,
        stability='DISPROVED' if 'EXCESS' in verdicts else 'UNESTABLISHED' if 'UNKNOWN' in verdicts else 'STABLE')


def solve(table,profiles,domain,transition,omissions=None):
    r=compare(table)
    deviations={k:test_profile(table,p,k,domain,transition,(omissions or {}).get(k,{})) for k,p in profiles.items()}
    require(set(profiles)==set(table['values']),'candidate_coverage')
    gaps={}
    if r['fronts_complete']:
        for k,v in table['values'].items():
            gaps[k]=[max(w[i] for w in table['values'].values())-u for i,u in enumerate(v)]
    return dict(comparison=r,deviations=deviations,joint_opportunity=gaps or None,
        coverage=dict(post_outcome_regret='UNAVAILABLE',risk_H7='NOT_EVALUATED',history_H9='COLD_ONLY',
          feedback='UNESTABLISHED',H10='UNSUPPORTED',H11='PARTIAL',transaction='INAPPLICABLE'),
        evidence=table,advisory=True)


def transfer(model):
    """Reuse M6 posted eligibility. Re-express its posted options as a selector and peer opt-outs."""
    from . import m6_game
    baseline=m6_game.evaluate(model)
    actors=baseline['actors']
    valid={k:q for k,q in baseline['options'].items() if q['state']=='AVAILABLE'}
    require(baseline['status']=='EVALUATED','posted_market')
    values={OUT if k==m6_game.OUT else k:q['u'] for k,q in valid.items()}
    table=dict(roles=actors,values=values,outside=values[OUT],epsilon=[0]*len(actors),unresolved=[])
    profiles={k:[k]+['POST']*(len(actors)-1) for k in values}
    def outcome(s):
        if s[0]==OUT:
            return OUT
        for actor,action in zip(actors[1:],s[1:],strict=True):
            if action=='EXIT':
                return OUT if actor in valid[s[0]]['parties'] else None
        return s[0]
    result=solve(table,profiles,[sorted(values)]+[['POST','EXIT']]*(len(actors)-1),outcome)
    return dict(baseline=baseline,shared=result,
        buyer=m6_game.best(values,lambda k:values[k][0]),sum_best=m6_game.best(values,lambda k:sum(values[k])))
