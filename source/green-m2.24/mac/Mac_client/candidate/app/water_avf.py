"""Water filter reconciliation. All quantities and pressure arithmetic are exact.
Review credits, utility points and registry ticks are distinct units. The single
mapping into pressure points is specified in POLICY.md. No provider or I/O.
"""
from fractions import Fraction as F
from . import risk_engine, finite_gt as gt
from .public_documents import require, digest, raw

SCOPE='green.water.1'
ROUTES=('ledger','audit')
PROFILE='receipt-count-v1'
READY='INVOICE_REVIEW'
PARTIAL='DOCUMENT_REVIEW'
OUT=gt.OUT


def context(case,authority):
    return digest([SCOPE,PROFILE,authority,case['vendor'],case['sku'],case['policy'],case['registry']])


def vendor(case):
    row=case['declaration']
    return (row['vendor']==case['vendor'] and row['sku']==case['sku'] and row['standing']=='APPROVED'
            and row['at']<=case['tick']<row['until'] and row['registry']==case['registry'])


def agreement(case):
    order,invoice=case['order'],case['invoice']
    return (order['shipment']==invoice['shipment']==case['shipment']
            and order['vendor']==invoice['vendor']==case['vendor']
            and order['sku']==invoice['sku']==case['sku']
            and order['units']==invoice['units'] and order['units']*order['unit_price']==invoice['amount'])


def compare(case,quantity):
    """Finite advice for document preparation. Accounts and procurement are modeled interests."""
    ready=quantity==case['order']['units']
    approved=vendor(case)
    agrees=agreement(case)
    values={OUT:[0,0]}
    if approved and agrees:
        values[PARTIAL]=[2,1]
        if ready:
            values[READY]=[case['value'],4]
    if approved and not ready:
        values['CORRECTION_REQUEST']=[1,1]
    table=dict(roles=['accounts','procurement'],values=values,outside=values[OUT],unresolved=[],epsilon=[0,0])
    report=gt.compare(table)
    return dict(table=table,comparison=report,matched=agrees,approved=approved,
        received=quantity,invoice='READY_FOR_REVIEW' if report['selection']==READY else 'HELD',
        shipment='HELD',release=False,other_vendor='OUT_OF_SCOPE')


def warning(q,case):
    """A live same-issuer, same-version contradiction in the nominated registry."""
    m=q['mirror']
    if m is None:
        return 'UNKNOWN_SCREEN'
    return ('CONTRADICTORY_COPY' if m['issuer']==q['issuer'] and m['shipment']==case['shipment']
            and m['revision']==q['revision'] and m['at']<=case['tick']<m['until']
            and m['units']!=case['receipt']['units'] else None)


def screen(case,name,q,free):
    receipt=case['receipt']
    reasons=[]
    mask=lambda cond,why: reasons.append(why) if cond else None
    mask(q['field']!='received_units' or q['shipment']!=case['shipment'],'OTHER_CRITERION')
    mask(not vendor(case) or not agreement(case) or not case['policy']['read_only'],'POLICY_HOLD')
    mask(q['fields']!=['shipment','revision','field','route','nonce'],'DISCLOSURE')
    mask(receipt['shipment']!=case['shipment'] or not receipt['at']<=case['tick']<receipt['until']
         or q['revision']!=receipt['revision'] or not q['at']<=case['tick']<q['until'],'NOT_CURRENT')
    mask(q['issuer']!=case['registry'] or q['quality'] not in (1,2),'AUTHORITY')
    mask(q['origin'] in (case['invoice']['origin'],receipt['origin']),'DEPENDENT')
    mask(receipt['units']==case['order']['units'],'NO_CONFLICT')
    mask(q['fee']+2>min(free,case['cap']),'LIMIT')
    alert=warning(q,case)
    mask(alert is not None,alert)
    return reasons


USES={'strategic':'product_gain','outcome':'resolved','alignment':'decision'}


def priors(records,ctx,route,tick,uses=None):
    """One row per distinct delivery. Input records are reconstructed from signed Home turns."""
    grouped={}
    excluded=[]
    for r in records:
        if r['route']!=route or r['context']!=ctx or r['standing']!='CURRENT' or not r['at']<tick<r['until']:
            excluded.append([r['origin'],'INAPPLICABLE'])
            continue
        if uses is None:
            require(r['forecast'] and r['observed'] and r['origin'] and r['decision'] in ('ACCEPT','DECLINE'),
                    'damaged_history')
        else:
            # Only retained fields cross the ranking boundary. Provenance is checked by Home.
            require(uses and r['origin'] and all(USES[k] in r for k in uses),'damaged_history')
        if r['origin'] in grouped:
            require(raw(grouped[r['origin']])==raw(r),'ambiguous_origin')
            excluded.append([r['origin'],'DUPLICATE'])
        grouped[r['origin']]=r
    rows=list(grouped.values())
    count=len(rows)
    use=count>=2
    def mean(channel,predicate):
        if uses is not None and channel not in uses:
            return None
        return risk_engine.ratio(F(sum(1 if predicate(r) else -1 for r in rows),count)) if use else None
    return dict(count=count,origins=sorted(grouped),excluded=excluded,
        strategic=mean('strategic',lambda r:r['product_gain']>0),outcome=mean('outcome',lambda r:r['resolved']),
        alignment=mean('alignment',lambda r:r['decision']=='ACCEPT'),cap=3,
        scope=ctx,status='USABLE' if use else 'INSUFFICIENT_INDEPENDENT_OCCURRENCES')


def review_cost(case,cache):
    """A currently matching vendor review replaces full credential inspection with one recheck."""
    key=digest([PROFILE,case['policy'],case['declaration'],case['vendor'],case['sku'],case['registry']])
    return dict(key=key,reused=vendor(case) and key in cache,credits=2 if vendor(case) and key in cache else 3)


def score(case,route,q,prior,cost,*,dispersion=True):
    p=risk_engine.fraction(q['p'])
    require(p is not None and 0<=p<=1,'probability')
    delta=case['value']-2
    pressure={'expected':p*delta,'cost':-q['fee']-3-q['delay'],
        'risk':-(1-p)*case['loss'],'age':-F(case['tick']-q['at'],4),'authority':q['quality'],
        'conflict':min(2,abs(case['order']['units']-case['receipt']['units'])),
        'reuse':3-cost['credits']}
    if dispersion:
        pressure['uncertainty']=-4*p*(1-p)
    for key in ('strategic','outcome','alignment'):
        if prior[key] is not None:
            pressure[key]=F(*prior[key])
    return dict(points={k:risk_engine.ratio(F(v)) for k,v in pressure.items()},
        loss=risk_engine.ratio(-sum(pressure.values())),fee=q['fee'],check=cost['credits'],
        charge=q['fee']+cost['credits'],p=q['p'],profile=PROFILE,
        event='Independent revision confirms ordered units by the horizon',state='OUTCOME_PENDING',
        horizon=case['receipt']['until'],prior=prior,recheck=cost)


def rank(rows,basis):
    keys={k:[k] for k in rows}
    return risk_engine.rank(rows,keys,basis,'loss')


def forecast(case,authority,records,cache,free,reserve,uses=None,*,variant='11'):
    require(variant in ('11','10','01','00'),'study_variant')
    ctx=context(case,authority)
    costs=review_cost(case,cache)
    report=compare(case,case['receipt']['units'])
    basis=digest([case,ctx,records,cache,free,reserve])
    if uses is not None:
        basis=digest([basis,PROFILE,uses])
    if variant!='11':
        basis=digest([basis,'green.water.study.1',variant])
    rows={'stop':dict(loss=[0,1])}
    masked={}
    unknown={}
    for name in ROUTES:
        q=case['quotes'][name]
        reasons=screen(case,name,q,free)
        if q['fee']+costs['credits']>min(free,case['cap']) and 'LIMIT' not in reasons:
            reasons.append('LIMIT')
        if reasons:
            masked[name]=reasons
        elif risk_engine.fraction(q['p']) is None:
            unknown[name]='MISSING_FORECAST'
        else:
            history=priors(records,ctx,name,case['tick'],uses)
            rows[name]=score(case,name,q,history,costs,dispersion=variant[0]=='1')
    result=dict(basis=basis,context=ctx,partial=report,masked=masked,unknown=unknown,rows=rows,
                eligible=sorted(rows),selected=None,reserve=reserve,explore=False)
    if variant!='11':
        result['variant']=variant
    if unknown:
        return dict(result,status='UNKNOWN')
    base,original=rank(rows,basis)
    result.update(baseline=base,ordinary=original)
    if len(base)!=1:
        return dict(result,status='TIE',top=base)
    # A separate research credit can only break a strict gap smaller than two points.
    # No eligibility, no forecast, no useful offer, no discretionary dispatch.
    top,final=base,original
    if (variant[1]=='1' and reserve==1 and base==['ledger'] and 'audit' in rows and rows['audit']['prior']['count']==0
            and F(*rows['audit']['loss'])<0):
        alternative=dict(rows['audit'],loss=risk_engine.ratio(F(*rows['audit']['loss'])-2))
        top,final=rank(dict(rows,audit=alternative),basis)
        result['research_loss']=alternative['loss']
        result['explore']=top==['audit']
    result.update(top=top,ranking=final)
    if len(top)!=1:
        return dict(result,status='TIE')
    return dict(result,status='STOP' if top==['stop'] else 'OFFER',selected=top[0])
