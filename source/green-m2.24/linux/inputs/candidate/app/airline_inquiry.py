"""A one-slot optional assessment before a finite advice report. No permission is created."""
from fractions import Fraction as F
from . import airline_risk as risk, risk_engine as research
from .public_documents import digest, require, shape

OPS = ('fit', 'transfer')
ratio = research.ratio
PROFILE = 'green.airline.exposure.1'


def rank(policy, prior, benefit, tick, basis):
    """Expose the maximum expected soft loss to inspection. No raw probe values here."""
    shape(policy, 'schema from until slots authorized delay_loss delay_probability minimum')
    require(policy['schema']==PROFILE and type(policy['slots']) is int and policy['slots'] in (0,1)
        and type(tick) is int and 0<=benefit<=1, 'inquiry_profile')
    floor=risk.number(policy['minimum'])
    names=policy['authorized']
    require(type(names) is list and set(names)<=set(OPS) and len(set(names))==len(names),'eligibility')
    opportunities={'fit':risk.number(prior)*benefit,
                   'transfer':risk.number(policy['delay_loss'])*risk.number(policy['delay_probability'])}
    blocked={}
    for op in OPS:
        if op not in names: blocked[op]='not_allowed'
        elif not policy['from']<=tick<policy['until']: blocked[op]='expired'
        elif policy['slots']==0: blocked[op]='no_slot'
    scores={k:v for k,v in opportunities.items() if k not in blocked}
    scores['stop']=floor
    rows={k:dict(residual=ratio(1-v)) for k,v in scores.items()}
    best,report=research.rank(rows,{k:[k] for k in sorted(rows)},basis,'residual')
    chosen=best[0] if len(best)==1 and 'stop' not in best else None
    return dict(schema=PROFILE,prior=prior,hard_exclusions=blocked,units='normalized_client_utility',
        objective='expected_exposure_inspected',eligible={k:ratio(x) for k,x in scores.items()},
        slot_cap=policy['slots'],top=best,selected=chosen,owner_permission=False,ranking=report)


def allocate(pk, screen):
    t=pk['terms']
    client=t['client']['facts']
    law=client.get('risk',{})
    if 'investigate' not in law: return None
    require(pk['revision']==1 and pk['scope']=='green.preparation.2' and
        pk['ids']==['a','b'] and law['history'] and law['profile']=='MIX','inquiry_context')
    require(not screen['blocked'] and not screen['unresolved'] and
        set(screen['values'])=={'OUT','a','b'} and screen['calculations']['b']['seat']==risk.Q,
        'no_eligible_offer')
    prior=screen['risk']['summary']['probability']
    return rank(law['investigate'],prior,F(risk.Q-client['weight'],risk.Q),pk['tick'],digest(pk))


def source(pk, op):
    t=pk['terms']
    if op=='fit':
        data=t['client']['facts']['personal_fit']
    else:
        require(op=='transfer','unknown_inspection')
        data=t['airline']['facts']['connection']
    return dict(subject='b',check=op,packet=digest(pk),data=data)


def inspect(op, data):
    shape(data,'subject check packet data')
    require(op==data['check'] and data['subject']=='b','check_target')
    v=data['data']
    require(all(type(x) is int and 0<=x<=1440 for x in v.values()),'measurement')
    if op=='fit':
        shape(v,'span clearance standard extra')
        require(v['standard']<v['extra'],'bounds')
        value=v['span']+v['clearance']
        good=v['standard']<value<=v['extra']
    else:
        require(op=='transfer','unknown_inspection')
        shape(v,'arrival onward minimum')
        require(v['arrival']<=v['onward'],'schedule')
        value=v['onward']-v['arrival']-v['minimum']
        good=value>=0
    return dict(op=op,source=digest(data),value=value,good=good)


def confirm(op, data, result):
    # Verify the witness with the inverse relation. No unchosen probe is evaluated.
    v=data['data']
    shape(result,'op source value good')
    x=result['value']
    require(type(x) is int and type(result['good']) is bool and result['source']==digest(data)
        and result['op']==data['check']==op and data['subject']=='b','inspection_origin')
    if op=='fit':
        valid=x-v['clearance']==v['span'] and result['good']==(x in range(v['standard']+1,v['extra']+1))
    else:
        valid=op=='transfer' and x+v['minimum']+v['arrival']==v['onward'] and result['good']==(x>=0)
    require(valid,'inspection_value')
    return result


def condition(table,pk,allocation,observed):
    """Condition the current offer only. Previous empirical counts stay immutable."""
    law=pk['terms']['client']['facts']['risk']
    spec=law['investigate']
    op=allocation['selected']
    require((observed is None)==(op is None),'missing_or_extra_probe')
    if op:
        confirm(op,source(pk,op),observed)
    r=table['risk']
    prior=risk.number(r['summary']['probability'])
    delay=risk.number(spec['delay_probability'])
    loss=risk.number(spec['delay_loss'])
    require(prior==risk.number(allocation['prior']),'history_binding')
    if op=='fit': prior=F(int(not observed['good']))
    if op=='transfer': delay=F(int(not observed['good']))
    states=[]
    for idx,mass in enumerate((1-prior,prior)):
        utility=risk.number(r['raw']['b'][idx][0])
        for late,weight in enumerate((1-delay,delay)):
            if mass*weight:
                states.append([ratio(1-utility+late*loss),ratio(mass*weight)])
    current=risk.metrics(states,r['alpha'],r['weight'],True)
    u=1-risk.number(current['J'])
    r['losses']['b'][0]=current
    r['effective']['b'][0]=ratio(u)
    table['values']['b'][0]=round(u*risk.Q)
    r['inquiry']=dict(allocation=allocation,measurement=observed,conditional_adverse=ratio(prior),
        conditional_delay=ratio(delay),joint_b_client_loss=states,conditional_value=ratio(u),
        prior_update=False,physical_outcome='UNKNOWN')
    return table
