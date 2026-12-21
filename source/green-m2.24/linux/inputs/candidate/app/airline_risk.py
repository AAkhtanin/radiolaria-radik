"""Ex ante owner losses. Ratios at the boundary, normalized integers only at finite GT."""
from fractions import Fraction as F
from . import risk_engine as re
from .public_documents import require, digest, shape

Q=10**9
pair=re.ratio
PURPOSE='green.personal.use.1'


def number(x):
    require(type(x) is list and len(x)==2 and all(type(k) is int for k in x)
            and 0<=x[0]<=x[1]<=10**12 and x[1]>0,'probability_ratio')
    return F(*x)


def metrics(rows,alpha,weight,complete):
    a,w=number(alpha),number(weight)
    require(0<a<1 and type(complete) is bool and type(rows) is list and 1<=len(rows)<=8,'bounds')
    dist={}
    unknown=False
    for row in rows:
        require(type(row) is list and len(row)==2,'atom')
        loss=number(row[0])
        if row[1] is None:
            unknown=True
        else:
            dist[loss]=dist.get(loss,F(0))+number(row[1])
    require(sum(dist.values())<=1 and (unknown or not complete or sum(dist.values())==1),'mass')
    worst=max(number(r[0]) for r in rows)
    if unknown or not complete:
        return dict(status='MISSING_MASS' if complete else 'INCOMPLETE_SUPPORT',maximum=pair(worst) if complete else None,
                    E=None,J=None,CVaR=None,atoms=None)
    z=re.metrics(dist,a,w)
    z['maximum']=pair(z['maximum'])
    for atom in z['atoms']:
        atom['loss']=pair(atom['loss'])
    return dict(status='KNOWN',**z)


def measure(src):
    shape(src,'trial pieces standard extra subject profile')
    s,e=src['standard'],src['extra']
    v=src['pieces']
    require(type(v) is list and len(v)==2 and all(type(x) is int and 0<x<1000 for x in [s,e,*v])
        and s<e and src['profile']=='clearance-v1','trial')
    return dict(source=digest(src),required=sum(v),good=s<sum(v)<=e)


def source(rule,k):
    return dict(trial=k,pieces=rule['trials'][k],standard=rule['standard'],extra=rule['extra'],
        subject=rule['subject'],profile=rule['profile'])


def context(s,signer):
    return digest(dict(writer=signer,scenario=s,units='work_start',limit=4,menu=['a','b'],
        peer_actions='PASS_OR_EXIT',learner=s['client']['risk']['rule']['subject'],purpose=PURPOSE))


def fold(rule,records):
    require(rule['prior']==[1,19] and type(records) is list and len(records)<=2,'prior')
    seen={}
    for r in records:
        shape(r,'trial occurrence measurement result receipt')
        k=r['trial']
        require(type(k) is str and k in rule['trials'],'trial_id')
        src=source(rule,k)
        require(r['occurrence']==digest([rule['subject'],rule['profile'],src])
            and type(r['measurement']) is dict and digest(r['measurement'])==digest(measure(src))
            and type(r['result']) is str and r['result'] and type(r['receipt']) is str and r['receipt'],'occurrence')
        require(k not in seen or seen[k]==r,'equivocation')
        seen[k]=r
    require(len({r['result'] for r in seen.values()})==len(seen),'same_result')
    good=sum(int(r['measurement']['good']) for r in seen.values())
    adverse=len(seen)-good
    x,y=rule['prior']
    return dict(good=good,adverse=adverse,occurrences=sorted(r['occurrence'] for r in seen.values()),
                copies=len(records)-len(seen),probability=pair(F(x+adverse,x+y+len(seen))))


def validate_reading(s,limit,card,case,body,tick):
    policy=s['client']['risk']['rule']
    shape(body,'writer case context scope at until standing records mask sequence descent valid_to')
    require(limit==4 and body['writer']==card['signer'] and body['case']==case
            and body['context']==context(s,card['signer']),'history_context')
    require(body['scope']==PURPOSE,'history_scope')
    require(all(type(n) is int for n in (body['at'],body['until'],body['valid_to'],tick))
            and body['at']<=tick<body['until']==policy['until'],'history_expired')
    require(body['standing']=='CURRENT','history_withdrawn')
    require(type(body['records']) is list and type(body['mask']) is list
            and len(body['records'])==len(body['mask'])<=2
            and all(type(r) is dict and type(r.get('trial')) is str for r in body['records'])
            and [r['trial'] for r in body['records']]==body['mask'],'history_required')
    return fold(policy,body['records'])


def apply(table,pk,law):
    rule=law['rule']
    require(rule['states']=={'good':1,'adverse':0} and rule['earliest']<=pk['tick']<rule['until']
        and rule['scope']=='personal_use_only' and rule['basis']=='normalized_owner_utility','risk_source')
    reading=pk['terms']['client'].get('reading')
    require(bool(reading)==law['history'],'missing_history')
    summary=fold(rule,reading['document']['value']['records'] if reading else [])
    return assess(table,law,summary,digest(reading),True)


def assess(table,law,summary,identity,complete):
    rule=law['rule']
    p=None if summary['probability'] is None else number(summary['probability'])
    name=law['profile']
    require(name in ('MEAN','WORST','MIX') and (name=='MIX' or number(law['weight'])==0),'risk_profile')
    raw={}
    stats={}
    effective={}
    for k,v in table['values'].items():
        if k=='OUT':
            u=[F(0),F(0)]
        else:
            calc=table['calculations'][k]
            w=F(calc['price_weight'],Q)
            u=[w*F(calc['client_margin'],Q)+(1-w)*F(calc['seat'],Q)*rule['states'][j] for j in ('good','adverse')]
        raw[k]=[[pair(x),pair(F(v[1],Q)),pair(F(v[2],Q))] for x in u]
        stats[k]=[]
        effective[k]=[]
        for i in range(3):
            rows=[[pair(1-number(r[i])),None if prob is None else pair(prob)] for r,prob in zip(raw[k],(None if p is None else 1-p,p),strict=True)]
            m=metrics(rows,law['alpha'],law['weight'],complete)
            loss=m[{'MEAN':'E','MIX':'J','WORST':'maximum'}[name]]
            stats[k].append(m)
            effective[k].append(None if loss is None else pair(1-number(loss)))
        if k!='OUT':
            table['values'][k]=[None if x is None else round(number(x)*Q) for x in effective[k]]
    table['risk']=dict(profile=name,alpha=law['alpha'],weight=law['weight'],summary=summary,
         law=digest(rule),source=identity,order=['good','adverse'],raw=raw,losses=stats,effective=effective)
    return table


def minimax(report):
    # The legal destinations are fixed before learning the state.
    t=report['evidence']
    data=t['risk']
    certificates={}
    for k,m in report['deviations'].items():
        certificates[k]={}
        for i,r in enumerate(t['roles']):
            moves=m['owners'][r]
            losses={a:data['losses'][x['to']][i]['maximum'] for a,x in moves['legal'].items()}
            if None in losses.values():
                certificates[k][r]=dict(worst=losses,minimax=None,actions=[],complete=False)
                continue
            floor=min(map(number,losses.values()))
            certificates[k][r]=dict(worst=losses,minimax=pair(floor) if not moves['omitted'] and not t['unresolved'] else None,
                actions=sorted(a for a,v in losses.items() if number(v)==floor),complete=not moves['omitted'] and not t['unresolved'])
    report['minimax']=certificates
    report['coverage'].update(risk_H7=data['losses']['OUT'][0]['status'],history_H9='CHECKED_SEQUENCE' if data['source']!=digest(None) else 'PRIOR_ONLY')
    return report


def consumed(report,key,owner):
    t=report['evidence']
    if 'risk' not in t:
        return None
    i=t['roles'].index(owner)
    r=t['risk']
    legal=report['deviations'][key]['owners'][owner]['legal']
    base=number(r['effective'][key][i])
    return dict(profile=r['profile'],alpha=r['alpha'],weight=r['weight'],summary=r['summary'],law=r['law'],
        evidence=r['source'],minimax=report['minimax'][key][owner],
        options={k:dict(statistics=r['losses'][k][i],effective=v[i],Q9=t['values'][k][i]) for k,v in r['effective'].items()},
        exact_changes={a:pair(number(r['effective'][m['to']][i])-base) for a,m in legal.items()})
