"""Insurance review of a synthetic Water shipment. Pure evidence only."""
from . import finite_gt as gt
from .public_documents import digest, shape, require
SCOPE='green.water.coverage.1'
ROUTES=('coverage',)
FIELDS='issuer purpose policy edition shipment revision claimant amount currency'
QUERY='shipment policy purpose revision edition nonce'

def evaluate(step,case,source):
    if step=='coverage':
        shape(source,FIELDS+' start until decision query')
        target=case['target']
        shape(target,FIELDS)
        require(case['bound_query']==source['query'],'coverage_query')
        failures=[k for k in FIELDS.split() if type(source[k])!=type(target[k]) or source[k]!=target[k]]
        if not (type(source['start']) is type(source['until']) is int and source['start']<=case['tick']<source['until']):
            failures.append('period')
        if source['decision']!='APPROVED':failures.append('decision')
        return dict(basis=digest(case),source=digest(source),failed=failures,decision=source['decision'])
    require(step=='readiness' and source['basis']==digest(case),'coverage_input')
    values={gt.OUT:[0,0],'FILE':[1,2]}
    if not source['failed']:values['READY']=[6,3]
    elif source['decision']!='DENIED':values['CORRECT']=[2,1]
    table=dict(values=values,outside=values[gt.OUT],roles=['applicant','insurer'],unresolved=[],epsilon=[0,0])
    return dict(check=source,result=dict(table=table,comparison=gt.compare(table),issues_policy=False))
