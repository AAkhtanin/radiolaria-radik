"""A bounded expected-loss model for one all-in pickup. No monetary effects."""
from fractions import Fraction
from .public_documents import digest, require

SIGNALS=('DRY','WET')
NONE='skip'


def eligible(model,conditions):
    lots={}
    if not conditions['allowed']:
        return []
    for event in conditions['observations']:
        require(event['context']==conditions['context'] and event['context']['seller']==model['target']
                and event['context']['package']==model['packing'] and event['lot']!=model['lot']
                and event['reported'] in SIGNALS and digest(event) in conditions['opened'],'unbound_history')
        key=(event['context']['seller'],event['lot'])
        require(lots.setdefault(key,event)==event and event['transfer'] and event['receipt']
                and event['accepted'] and event['observation'],'conflicting_history')
    return list(lots.values())


def ratio(x):
    return [x.numerator,x.denominator]


def forecast(model,profile,conditions,anchor):
    sample=eligible(model,conditions)
    w=sum(r['reported']=='WET' for r in sample)
    a,b=profile['alpha'],profile['beta']
    p=Fraction(a+w,a+b+len(sample))
    offers=model['offers']
    first,backup=model['target'],model['fallback']
    cost=lambda seller: offers[seller]['price']+profile['sunk']
    possible=lambda seller: offers[seller]['qualified'] and cost(seller)<=model['budget']
    rows={}
    def option(key,acts,risk,question=NONE,fee=0):
        rows[key]=dict(acts=acts,loss=ratio(risk),question=question,fee=fee)
    if conditions['current'] and possible(backup):
        option('fallback',dict(NONE=backup),Fraction(cost(backup)))
        if possible(first):
            on_time=(1-p)*cost(first)+p*cost(backup)
            option('direct',dict(NONE=first),on_time+p*profile['delay'])
            q,=profile['questions']
            if profile['slots'] and q['cost']<=profile['research_cap']:
                option('inspect',dict(DRY=first,WET=backup),on_time+q['cost'],q['name'],q['cost'])
    losses={k:Fraction(*r['loss']) for k,r in rows.items()}
    best=sorted(k for k,v in losses.items() if v==min(losses.values()))
    status='NO_ACTION' if not best else 'DECIDED' if len(best)==1 else 'TIE'
    return dict(anchor=anchor,status=status,prior=[a,b],n=len(sample),w=w,p=ratio(p),rows=rows,
                selected=best if status=='DECIDED' else [],minimizers=best,events=[digest(e) for e in sample])
