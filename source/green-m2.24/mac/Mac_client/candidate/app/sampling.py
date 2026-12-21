"""A finite exact sampling domain. Selection has no numerical oracle."""
from fractions import Fraction
from .public_documents import require, digest, raw


def ratio(x):
    return [x.numerator,x.denominator]


def checked(c):
    require(raw(c)==raw(dict(signal='sin_squared',pi_multiple=8,domain='[0,1)',grid='(k+s)/n',
        n=8,weights='equal',metric='absolute_mean_error',tolerance=[1,100],
        arithmetic='exact rational turns',schema='brightness.v01')),'unsupported_contract')
    return c


def method(contract,phase):
    checked(contract)
    t=Fraction(*phase)
    require(0<=t<1 and (4*t).denominator==1 and raw(phase)==raw(ratio(t)),'unsupported_phase')
    return dict(contract=contract,phase=phase)


def plan(goal,exclusions):
    """Input is a local set of exact method fingerprints. No ranking by issuer or identity."""
    require(goal['priority']=='first_eligible_untested' and goal['mode'] in ('explore','replicate'),'policy')
    omitted=set(exclusions) if goal['mode']=='explore' else set()
    available=[method(goal['contract'],s) for s in goal['phases']]
    remaining=[m for m in available if digest(m) not in omitted]
    require(remaining,'no_candidate')
    return dict(method=remaining[0],eligible=[m['phase'] for m in remaining],excluded=sorted(omitted))


def measure(m):
    c=checked(m['contract'])
    s=Fraction(*m['phase'])
    xs=[(k+s)/c['n'] for k in range(c['n'])]
    # One period of sin squared is pi. Index in quarters of that period.
    quarters=[(4*c['pi_multiple']*x)%4 for x in xs]
    require(all(x.denominator==1 for x in quarters),'non_special_angle')
    ys=[Fraction((0,1,2,1)[int(q)],2) for q in quarters]
    return dict(x=list(map(ratio,xs)),residues=[ratio(q/4) for q in quarters],
                observations=list(map(ratio,ys)),mean=ratio(sum(ys)/len(ys)))


def score(contract,observed):
    c=checked(contract)
    # The cosine term integrates to zero over an integer number of cycles.
    frequency=c['pi_multiple']
    require(frequency>0 and frequency%1==0 and c['domain']=='[0,1)','integral_domain')
    target=Fraction(1,2)
    error=abs(Fraction(*observed['mean'])-target)
    return dict(criterion=c['metric'],integral=ratio(target),error=ratio(error),
                within=error<=Fraction(*c['tolerance']))


def obstruction(m):
    c=m['contract']
    step=Fraction(c['pi_multiple'],c['n'])
    origin=step*Fraction(*m['phase'])
    return dict(period='pi',step=ratio(step),origin=ratio(origin),remainder=ratio(origin%1),
        cause='constant residue modulo the squared sine period',more_time_changes_math=False)


def prove(record,contract):
    """Check a claimed historical zero grid by congruence. Never call the trial or scorer."""
    require(record['status']=='FINAL' and record['supersedes'] is None and record['correction'] is None
            and record['withdrawn'] is False,'inactive_observation')
    require(record['hypothesis']=='absolute error at most tolerance'
            and record['reason']=='MATHEMATICAL_COUNTEREXAMPLE','not_a_proof')
    m=record['method']
    require(raw(m)==raw(method(contract,m['phase'])),'different_method')
    n=contract['n']
    step=Fraction(contract['pi_multiple'],n)
    offset=step*Fraction(*m['phase'])
    require(step.denominator==offset.denominator==1 and raw(record['argument'])==raw(obstruction(m)),
            'congruence_not_established')
    obs=record['observed']
    require(len(obs['x'])==n and all(raw(x)==raw(ratio((k+Fraction(*m['phase']))/n))
            for k,x in enumerate(obs['x'])),'grid_mismatch')
    # All arguments are integer multiples of pi by the two congruences.
    z=[0,1]
    require(raw(obs)==raw(dict(x=obs['x'],residues=[z]*n,observations=[z]*n,mean=z)),
            'wrong_observation')
    require(raw(record['score'])==raw(dict(criterion=contract['metric'],integral=[1,2],
            error=[1,2],within=False)) and Fraction(*contract['tolerance'])<Fraction(1,2),'wrong_score')
    return digest(m)
