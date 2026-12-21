"""Bounded advisory research. All arithmetic before the AVF order embedding is rational."""
from fractions import Fraction as Q
from itertools import product

from hedgehog import avf_v02 as avf
from . import m6_game
from .public_documents import digest, require

OUT = m6_game.OUT
DIRECT = 'processor'
NONE = 'skip'
STATES = ('willing','unwilling')
SIGNALS = ('CLEAR','ALERT')


def fraction(x):
    if (isinstance(x,list) and len(x)==2 and all(type(t) is int for t in x)
            and 0<=x[0]<=x[1] and x[1]>0):
        return Q(*x)
    return None


def ratio(q):
    return [q.numerator,q.denominator]


def index(rows, objective):
    return {k:Q(*v[objective]) for k,v in rows.items()}


def best(scores):
    return sorted(k for k,v in scores.items() if v==min(scores.values()))


def metrics(distribution, alpha, weight):
    """Cut just the required probability mass from the worst atoms."""
    total = sum(distribution.values())
    require(total==1 and 0<alpha<1,'invalid_distribution')
    mean = sum(x*p for x,p in distribution.items())
    remaining = 1-alpha
    tail = Q(0)
    atoms = []
    for loss,p in sorted(distribution.items(),reverse=True):
        take = min(remaining,p)
        atoms.append(dict(loss=loss,mass=ratio(p),tail=ratio(take)))
        tail += loss*take
        remaining -= take
    tail /= 1-alpha
    return dict(E=ratio(mean),maximum=max(distribution),CVaR=ratio(tail),
                J=ratio((1-weight)*mean+weight*tail),atoms=atoms)


def gated(model, profile, questions, conditions):
    if not conditions['current']:
        return 'EXPIRED'
    if not conditions['allowed']:
        return 'NO_PERMISSION'
    if model['obligation']:
        return 'EXISTING_NEED'
    s = profile['candidate']['mill']
    b = profile['candidate']['bank']
    if model['banks'][b].get('serves',{}).get(s) is not True:
        return 'UNSUPPORTED_PAIR'
    if any(q['cost']>profile['research_cap'] for q in questions):
        return 'RESOURCE_LIMIT'
    return None


def rank(rows, choices, basis, objective):
    """AVF v0.2 has a unit interval input. Embed distinct exact ranks as dyadic scores."""
    scores = {name:Q(*rows[opts[0]][objective]) for name,opts in choices.items()}
    levels = sorted(set(scores.values()))
    vectors = [avf.AVFCandidateV02(k,'Compare information policy '+k,
        source_drs_record_refs=(basis,),base_viability_score=1/(2**levels.index(x))) for k,x in scores.items()]
    vectors.append(avf.AVFCandidateV02('expired_reuse','Ineligible prior answer',
        base_viability_score=1.0,ttl_valid=False,old_receipt_as_permission=True))
    evaluated = avf.evaluate_avf_candidates_v02(avf.AVFEvaluationInputV02(
        'inquiry:'+digest([basis,objective]),tuple(vectors)))
    top = sorted(r.candidate_id for r in evaluated.ranked_candidates
                 if not r.hard_mask_applied and r.final_avf_score==evaluated.top_candidate_score)
    require(top==best(scores) and evaluated.hard_masked_count==1 and evaluated.advisory_only
            and evaluated.top_ranked_candidate_not_permission,'rank_binding')
    report = dict(evaluation=evaluated.evaluation_id,masked=evaluated.hard_masked_count,
                  advisory=evaluated.advisory_only,permission=False,
                  ordering=[dict(id=r.candidate_id,position=r.rank,masked=r.hard_mask_applied,
                                 reasons=list(r.hard_mask_reasons),score=ratio(Q(r.final_avf_score)))
                            for r in evaluated.ranked_candidates])
    return top,report


def forecast(model,profile,conditions,basis):
    questions = profile['questions']
    mask = gated(model,profile,questions,conditions)
    if mask:
        return dict(status=mask,selected=[])
    prior = [fraction(profile[k]) for k in ('favorable','adverse')]
    if None in prior or sum(prior)!=1:
        return dict(status='UNRANKED',reason='MISSING_PRIOR' if None in prior else 'CONTRADICTORY_PRIOR',
                    selected=[],probability_interval=[[0,1],[1,1]])
    alpha,weight = fraction(profile['alpha']),fraction(profile['tail_weight'])
    require(alpha and alpha<1 and weight is not None and profile['slots']==1,'profile')
    game = m6_game.evaluate(model)
    focus = profile['candidate']
    pair = focus['mill']+'+'+focus['bank']
    terms = {k:v['paid'] for k,v in game['options'].items()
             if k!=OUT and v['state']=='AVAILABLE' and v['ir'] is True}
    safe = {k:x for k,x in terms.items() if game['options'][k]['parties'][1]!=focus['bank']}
    if game['status']!='EVALUATED' or pair not in terms or not safe:
        return dict(status='NO_APPLICABLE_PORTFOLIO',selected=[])
    fallback = best(safe)
    require(len(fallback)==1 and set(terms)==set(safe)|{pair},'ambiguous_fallback')
    sunk = game['cost']
    outside = model['value']+sunk
    late = safe[fallback[0]]+m6_game.number(profile['late_penalty'])
    options = sorted(terms)+[OUT]
    def loss(act,bad):
        if act==OUT:
            return outside
        return late if bad and act==pair else terms[act]
    rows = {}
    groups = {}
    for q in [dict(name=NONE,cost=0)]+questions:
        name = q['name']
        cost = m6_game.number(q['cost'])
        groups[name] = []
        labels = ('NONE',) if name==NONE else SIGNALS
        alarms = [fraction(q['alert_given_'+k]) for k in ('favorable','adverse')] if name!=NONE else [0,0]
        require(None not in alarms,'missing_likelihood')
        for moves in product(options,repeat=len(labels)):
            if name==DIRECT and moves[1]==pair:
                continue
            kg = name+'/'+'/'.join(moves)
            dist = {}
            for i,p in enumerate(prior):
                for j,act in enumerate(moves):
                    mass = p*(alarms[i] if j else 1-alarms[i])
                    if mass:
                        x = loss(act,i==1)+cost
                        dist[x] = dist.get(x,Q(0))+mass
            rows[kg] = dict(question=name,fee=cost,acts=dict(zip(labels,moves)),
                            **metrics(dist,alpha,weight))
            groups[name].append(kg)
    assessments = {}
    priority = [q['name'] for q in questions]
    for measure in ('E','J'):
        scores = index(rows,measure)
        leaders = {k:best({key:scores[key] for key in names}) for k,names in groups.items()}
        top, report = rank(rows,leaders,basis,measure)
        cut = {}
        for name in priority:
            others = {k:x for k,x in scores.items() if rows[k]['question']!=name}
            key = leaders[name][0]
            fee = min(others.values())-scores[key]+rows[key]['fee']
            cut[name] = dict(indifference=ratio(fee),net=ratio(fee-rows[key]['fee']),against=best(others))
        baseline = priority[0]
        assessments[measure] = dict(best=leaders,top=top,thresholds=cut,rank=report,baseline=baseline,
            baseline_regret=ratio(scores[leaders[baseline][0]]-min(scores.values())))
    actual = assessments[profile['objective']]
    winners = actual['top']
    selected = actual['best'][winners[0]] if len(winners)==1 else []
    status = 'DECIDED' if len(selected)==1 else 'TIE'
    return dict(status=status,selected=selected,options=terms,focus=pair,fallback=fallback[0],outside=outside,
                before=actual['best'][NONE],assessments=assessments,rows=rows,
                no_signal=NONE,objective=profile['objective'])


def inspect(model,profile,conditions,basis,patch):
    """Noncurrent, labeled sensitivity. No write, owner decision or allocation."""
    import copy
    m,p,c = map(copy.deepcopy,(model,profile,conditions))
    for k,v in patch.items():
        if k=='compatible':
            m['banks'][p['candidate']['bank']]['serves'][p['candidate']['mill']]=v
        elif k=='allow':
            c['allowed']=v
        elif k=='expired':
            c['current']=not v
        elif k=='prior_need':
            m['obligation']=v
        elif k=='direct_cost':
            next(q for q in p['questions'] if q['name']==DIRECT)['cost']=v
        else:
            require(k in ('adverse','favorable','late_penalty'),'outside_sensitivity')
            p[k]=v
    return forecast(m,p,c,digest([basis,patch]))
