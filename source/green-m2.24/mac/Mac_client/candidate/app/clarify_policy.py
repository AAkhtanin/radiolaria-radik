"""One-case interpretation. Loss units never convert into model or message costs."""
from fractions import Fraction as F
from . import risk_engine as risk
from .public_documents import digest, require

PROFILE = 'home.question.language.2'
LIMITS = dict(internal=2, edge=1, owner=2)
RULES = dict(E='Minimize average loss only',
             J='Minimize 75% average loss plus 25% of average loss within the worst tenth')
H = sorted(RULES)
# A preference for one consequence does not identify a blend weight.
PRECISE = dict(E=['E'], J=['J'])
PAIR = dict(average=H, protection=H, equal=H)
CONTEXT = dict(partial=H, **PAIR)
EXITS = ['refuse','unsure','silence','constraint']
MENUS = dict(label=dict(red=H,blue=H), vague=CONTEXT,
             comparison=dict(**PRECISE,**CONTEXT), definition=dict(**PRECISE,equal=H),
             rules_only=PRECISE, empty={})
UNIT = 'GAME_EUR cents equivalent, no posting'


def regret(rows, hypotheses):
    require(hypotheses and set(hypotheses)<=set(H) and rows,'no_loss_domain')
    costs = {h:risk.index(rows,h) for h in hypotheses}
    best = {h:min(costs[h].values()) for h in costs}
    return min(max(costs[h][a]-best[h] for h in costs) for a in rows)


def grade(rows):
    before=regret(rows,H)
    scores={}
    for name,branches in MENUS.items():
        after={y:regret(rows,h) for y,h in branches.items()}
        scores[name]=dict(branches=branches,remaining={k:risk.ratio(v) for k,v in after.items()},
                          conditional=risk.ratio(before-max(after.values())) if after else None)
    return dict(regret=risk.ratio(before),questions=scores,unconditional=[0,1],
                exits=EXITS,measure='conditional on listed substantive replies, no response probabilities')


def display(q):
    if q.denominator==1:
        return str(q.numerator)
    if (100*q).denominator==1:
        return '%d.%02d'%divmod(int(100*q),100)
    return str(q)


def compare(market, anchor):
    profile=market['profile']
    require(profile['unit']==UNIT and profile['tail_weight']==[1,4] and profile['alpha']==[9,10]
            and market['memory']['eligible']==[] and 'objective' not in profile,'unsupported_contract')
    both={h:risk.forecast(market['model'],dict(profile,objective=h),
              dict(current=True,allowed=True),anchor) for h in H}
    if any(v['status']!='DECIDED' for v in both.values()):
        return dict(state='NO_UNIQUE_COMPARISON',projections=both)
    e,j=both['E'],both['J']
    require(e['rows']==j['rows'],'different_loss_spaces')
    rows=e['rows']
    report=grade(rows)
    if e['selected']==j['selected']:
        return dict(state='COMMON_PRELIMINARY_ONLY',common=e['selected'],projections=both,grade=report)
    a,b=(rows[x['selected'][0]] for x in (e,j))
    mean=F(*b['E'])-F(*a['E'])
    tail=F(*a['CVaR'])-F(*b['CVaR'])
    require(mean>0 and tail>0,'ordering')
    return dict(state='DISTINCT',projections=both,grade=report,
                delta=dict(mean=risk.ratio(mean),tail=risk.ratio(tail),crossing=risk.ratio(mean/(mean+tail))),
                costs={h:rows[v['selected'][0]] for h,v in both.items()})


def question(comparison, prior):
    require(comparison['state']=='DISTINCT','no_comparison')
    d=comparison['delta']
    delta=[display(F(*d[k])) for k in ('mean','tail')]
    # A restricted forced binary vote is a diagnostic only. An incomplete
    # statement unlocks the narrower explicit definition, never another vote.
    eligible=['definition','vague','label','empty'] if prior else ['comparison','vague','label','empty']
    grades=comparison['grade']['questions']
    chosen=max((k for k in eligible if grades[k]['conditional'] is not None),
               key=lambda k:F(*grades[k]['conditional']))
    require(chosen in ('definition','comparison'),'not_actionable')
    meaning=dict(version=PROFILE,menu=chosen,definitions=RULES,branches=MENUS[chosen],
                 costs=comparison['costs'],exceptions=EXITS,unit=UNIT,
                 purpose='one purchase comparison only',refines=prior)
    lead=('For this purchase, do you want the defined 75/25 rule or average alone?' if prior else
          'For this purchase, which matters more, '+delta[0]+' lower average loss or '+delta[1]+
          ' lower average loss within the worst ten cases in a hundred?')
    return dict(meaning=meaning,text=lead+' '+RULES['E']+'. Or '+RULES['J']+'. Training cents, including each inquiry fee once. '
                'A plan preference alone sets no weight. You can choose an explicit rule, '
                'say equal, give another requirement, say unsure or decline. No purchase or inquiry will be sent.')


def semantic(job, question, market):
    return digest(dict(schema=PROFILE,case=job['id'],principal=job['principal'],
        original=job['turn'],revision=question['revision'],to=question['target'],
        sender=question['from_job'],edge=question['edge'],meaning=question['meaning'],
        source=market,policy=job['limits'],until=job['until'],permitted='COMPARE_ONLY'))


def debit(counts, limits, edge, owner=False):
    """Central allocation only. No outstanding sub-budgets to oversubscribe."""
    next_counts=dict(counts,edges=dict(counts['edges']))
    if owner:
        require(counts['owner']<limits['owner'],'owner_budget')
        next_counts['owner']+=1
    else:
        require(counts['edges'].get(edge,0)<limits['edge'],'edge_budget')
        require(counts['internal']<limits['internal'],'internal_budget')
        next_counts['internal']+=1
        next_counts['edges'][edge]=counts['edges'].get(edge,0)+1
    return next_counts
