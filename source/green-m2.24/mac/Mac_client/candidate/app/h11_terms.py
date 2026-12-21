"""Advisory feasibility for current local documents. No spending or policy transition."""
from .public_documents import digest, shape, require

SCOPE='green.h11.readiness.1'
ROUTES=('refund','veto','vendor')
FIELDS='vendor sku registry revision purpose'


def evaluate(step,case,source):
    if step=='readiness':
        require(source['basis']==digest(case) and source['route']==case['route'],'wrong_finding')
        name=source['route']
        lawful=not source['failed']
        candidate={'refund':'PREPARE_ONLY','veto':'ORDINARY_GUARDS','vendor':'ELIGIBLE_FOR_REVIEW'}[name]
        fallback={'refund':'HOLD','veto':'STATUS_ONLY','vendor':'HOLD'}[name]
        eligible=[fallback]+([candidate] if lawful else [])
        if name=='veto' and not lawful:
            require(source['failed']==['stopped'],'invalid_veto')
        return dict(check=source,result=dict(eligible=eligible,excluded={} if lawful else {candidate:source['failed']},
            disagreement=fallback,selection=candidate if lawful else fallback,utility=None,
            rule='CURRENT_EVIDENCE_FEASIBILITY_ONLY',creates_permission=False))
    require(step in ROUTES and case['route']==step,'review_route')
    failed=[]
    if step=='vendor':
        shape(source,FIELDS+' standing at until query')
        target=case['target']
        shape(target,FIELDS)
        require(case['query']==source['query'],'wrong_inquiry')
        failed=[k for k in FIELDS.split() if type(target[k])!=type(source[k]) or target[k]!=source[k]]
        if not (type(source['at']) is type(source['until']) is int and source['at']<=case['tick']<source['until']):
            failed.append('period')
        if source['standing']!='APPROVED':
            failed.append('standing')
    elif step=='refund':
        shape(source,'original claim')
        if not source['original'] or source['original']!=source['claim']:
            failed.append('disputed_basis')
    else:
        shape(source,'veto')
        if source['veto'] is not None:
            failed.append('stopped')
    return dict(basis=digest(case),route=step,source=digest(source),failed=failed)
