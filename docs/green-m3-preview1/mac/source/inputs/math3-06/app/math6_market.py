"""M6 lab. Compute only on admitted projections."""
from copy import deepcopy
from time import perf_counter_ns as now
from . import finite_gt as gt, m6_game as game, math3_join as join, risk_engine as risk
from .public_documents import digest, require


def replace(model,x):
    t=deepcopy(model)
    t['banks']['X']['serves']['Rye']=x
    return t


def support(model,evidence,budget):
    require(model['banks']['X']['serves']['Rye'] is None and
            all(type(x) is bool for x in evidence),'projection')
    sets=[{(0,),(1,)}]+[{(int(x),)} for x in evidence]
    status=join.set_report([('serves',)]*len(sets),sets,budget=budget)
    if status['status']!='checked':
        return dict(status='SEARCH',check=status)
    if not status['exists']:
        return dict(status='CONFLICT',check=status)
    rows={}
    for bit in sorted(set.intersection(*sets)):
        w=gt.transfer(replace(model,bool(bit[0])))
        g,t=w['baseline'],w['shared']
        rows[str(bit[0])]=dict(choice=g['choice'],front=g['front'],agreement=g['agreement'],
            ir=t['comparison']['ir'],g4=t['comparison']['tied_leaders'],
            stable=sorted(k for k,v in t['deviations'].items() if v['stability']=='STABLE'),
            available=sorted(k for k,v in g['options'].items() if v['state']=='AVAILABLE'))
    candidates=set(game.evaluate(model)['options'])
    events={}
    for key in next(iter(rows.values())):
        family=[{'REFUSE' if k=='OUT' else k for k in v[key]} for v in rows.values()]
        possible=set.union(*family)
        events[key]=dict(necessary=sorted(set.intersection(*family)),possible=sorted(possible),
                         impossible=sorted(candidates-possible))
    return dict(status='COMPLETE',worlds=rows,classifications=events,check=status)


def compact(work):
    rows=work['rows']
    return dict(case=work['case'],task=work['task'],program=digest(work['program']),
        summary=work['summary'],used={k:[x['producer_actor_id']+'/'+x['output_field'].lstrip('/')
        for x in r['consumed_fields'] if x['disposition']=='USED'] for k,r in rows.items()},
        registration=work['registration'],events=len(work['events']),steps=sorted(rows),
        attempts=len(work['attempts']),charge=digest(work['accounting']))

def allowed(model,profile,basis):
    try:
        return risk.forecast(model,profile,dict(current=True,allowed=True),basis)
    except ValueError as e:
        if str(e)!='ambiguous_fallback' or model['banks']['X']['serves']['Rye'] is not True:
            raise
        return dict(status='OUTSIDE_PROFILE',reason=str(e),selected=[])


def inspect(node,c,base,answers,limit):
    from . import m6_work
    g=node.check(c)
    view=support(base,answers,limit)
    if view['status']!='COMPLETE':
        return dict(view=view),None
    model=replace(base,answers[0] if answers else None)
    pk=dict(case=c,owner=node.h.domains.owner(),intent=digest([g,'advice']),until=g['until'],
            revision=1+len(answers),model=model)
    start=now()
    work=m6_work.run(node.h.domains.build,lambda:node.check(c),pk)
    info=dict(view=view,planning=compact(work),game=work['result'],elapsed_ns=now()-start)
    if answers:
        comparison=gt.transfer(model)
        require(comparison['baseline']==info['game'],'baseline')
        info['strong']=comparison['shared']
    return info,pk


def assess(packet,profile):
    pk=dict(packet,profile=profile)
    pk.update(mode='ADVISORY',conditions=dict(current=True,allowed=True),
              anchor=digest(pk),answer=None,paid=0,policy=None)
    prediction=allowed(pk['model'],profile,pk['anchor'])
    menu={}
    for q in profile['questions']:
        bid=dict(question=q,case=pk['case'],until=pk['until'],basis=pk['anchor'])
        menu[q['name']]=dict(bid,work='research:'+digest(bid))
    pk['menu']=menu
    return prediction,pk


def work_for(node,c,packet,pred):
    from . import risk_work
    require(pred['status']=='DECIDED' and len(pred['selected'])==1,'decision')
    start=now()
    work=risk_work.run(node.h.domains.build,lambda:node.check(c),packet)
    require(pred==work['result'],'forecast_binding')
    return dict(compact(work),elapsed_ns=now()-start)
