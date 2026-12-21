"""Disclosed training contract for an informational preparation. No hold capability."""
from . import finite_gt as gt, airline_risk as risk
from .public_documents import require, digest
from . import airline_inquiry as inquiry

ROLES=['client','airline','bank']
SCOPE='green.preparation.2'
Q=gt.Q


def actions(role,mode,ids):
    return sorted(ids)+['EXIT'] if role=='client' or mode=='MATCH' else ['PASS','EXIT']


def terms(role, facts, mode, epsilon, until):
    return dict(role=role,goal={'client':'Compare itinerary','airline':'Compare revenue','bank':'Check training ceiling'}[role],
        facts=facts,units='normalized_Q9',disagreement=0,epsilon=epsilon,scope=SCOPE,until=until,
        preference={'client':'MARGIN_AND_SEAT','airline':'REVENUE','bank':'HEADROOM'}[role],mode=mode)


def half_even(n,d):
    a,b=divmod(n,d)
    return a+int(2*b>d or (2*b==d and a%2==1))


def prior_screen(pk):
    src=pk['terms']
    c,s,b=[src[k]['facts'] for k in ROLES]
    mode=src['client']['mode']
    offers=s['offers']
    require(mode in ('OPEN','MATCH') and 1<=len(offers)<=6 and set(offers).isdisjoint({'PASS','EXIT',gt.OUT}),'menu')
    require(len(set(pk['ids']))==len(pk['ids']) and set(pk['ids'])<=offers.keys(),'window')
    require(all(x['mode']==mode and x['role']==k and x['scope']==SCOPE and
        x['actions']==actions(k,mode,offers) for k,x in src.items()),'declarations')
    require(all(type(t) is int and 0<=t<=1000 for t in (c['cap'],b['cap'])),'caps')
    require(c['weight'] is None or type(c['weight']) is int and 0<=c['weight']<=Q,'weight')
    outside=[src[r]['disagreement'] for r in ROLES]
    values={gt.OUT:outside}
    blocked={}
    unresolved=[]
    calculations={}
    for key,item in offers.items():
        p=item['amount']
        require(type(p) is int and 0<=p<=1000 and type(item['extra']) is bool,'money')
        checks=dict(proposed=key in pk['ids'],route=item['route']==c['route'],currency=item['currency']==c['currency']==b['currency'],
            carrier=item['issuer']==c['carrier']==s['carrier'],within_client=p<=c['cap'],within_bank=p<=b['cap'],
            baggage=item['bag'] if c['bag'] else True,
            connection=(None if item['overnight'] is None else not item['overnight']) if c['no_overnight'] else True,
            available=item['available'],effective=item['from']<=pk['tick']<item['until'])
        require(all(z is None or type(z) is bool for z in checks.values()),'condition')
        faults=sorted(k for k,v in checks.items() if v is False)
        gaps=sorted(k for k,v in checks.items() if v is None)
        if faults or gaps:
            blocked[key]=dict(failed=faults,unknown=gaps)
            if not faults:
                unresolved.append(key)
            continue
        weight=c['weight']
        margin=half_even((c['cap']-p)*Q,100)
        seat=Q*int(item['extra'])
        u=None if weight is None else half_even(weight*margin+(Q-weight)*seat,Q)
        values[key]=[u,half_even(p*Q,1000),half_even((b['cap']-p)*Q,1000)]
        calculations[key]=dict(client_margin=margin,seat=seat,price_weight=weight,amount=p)
    table=dict(roles=ROLES,values=values,outside=outside,mode=mode,epsilon=[src[r]['epsilon'] for r in ROLES],
        blocked=blocked,unresolved=sorted(unresolved),calculations=calculations,packet=digest(pk),
        basis=pk['basis'],revision=pk['revision'],prior=pk['prior'],consequence='OUT_NO_PREPARATION_FOR_ANY_OWNER')
    if 'risk' in c and c['weight'] is None:
        return table
    return risk.apply(table,pk,c['risk']) if 'risk' in c else table


def allocation(pk):
    law=pk['terms']['client']['facts'].get('risk',{})
    return inquiry.allocate(pk,prior_screen(pk)) if 'investigate' in law else None


def screen(pk,measurement=None):
    t=prior_screen(pk)
    plan=inquiry.allocate(pk,t)
    if plan is not None:
        return inquiry.condition(t,pk,plan,measurement)
    require(measurement is None,'unsolicited_measurement')
    return t


def structure(t):
    deals=sorted(set(t['values'])-{gt.OUT})
    mode=t['mode']
    domains=[actions(r,mode,deals) for r in ROLES]
    profiles={k:([k,'PASS','PASS'] if mode=='OPEN' else [k]*3) for k in deals}
    profiles[gt.OUT]=['EXIT']*3
    def transition(joint):
        if 'EXIT' in joint:
            return gt.OUT
        if mode=='OPEN' or len(set(joint))==1:
            return joint[0]
        return None
    return profiles,domains,transition


def advise(t,omitted=None):
    report=gt.solve(t,*structure(t),omissions=omitted)
    return risk.minimax(report) if 'risk' in t else report


def after_choice(report,choices):
    t=report['evidence']
    key=report['comparison']['selection']
    profiles,domains,transition=structure(t)
    realised=[a if choices[r]=='PREPARE_ONLY' else 'EXIT' for a,r in zip(profiles[key],ROLES,strict=True)]
    return gt.test_profile(t,realised,transition(realised),domains,transition,{})
