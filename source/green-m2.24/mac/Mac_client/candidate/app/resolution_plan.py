"""Admissible next reviews on the original operation. No economic preference inferred."""
from . import home_continuation as hc
from .public_documents import digest, require


def plan(actor,wire,assessment,phase,choice):
    r=actor.read(actor.role,'h11_finding',assessment['receipt'])
    data=assessment['material']
    ctx=r['context']
    require(phase in ('QUEUED','OUTSTANDING','HELD') and ctx['role']==actor.role and
            ctx['route']=='veto' and ctx['reference']==digest(wire) and actor.now()<r['until'] and
            r['permission'] is False and r['material']==digest(data) and
            r['root']==digest(assessment['root']) and data['native']==digest(assessment['proof']) and
            data['case']['context']==ctx and data['report']==assessment['proof']['result'] and
            r['selection']==data['report']['result']['selection'],'other_plan')
    allowed=['WAIT']
    if phase!='QUEUED':
        allowed.append('CHECK_ORIGINAL')
    if phase=='HELD':
        allowed.append('REVIEW_RELEASE')
    if r['selection']=='ORDINARY_GUARDS':
        allowed.append('REVIEW_CAPTURE' if phase=='HELD' else 'REVIEW_DEBIT')
    require(choice in allowed,'excluded_by_plan')
    decision=dict(operation=wire['value']['operation'],phase=phase,allowed=allowed,
                  used=digest(assessment['receipt']),choice=choice,authority=False,utility='UNESTABLISHED')
    root=hc.check_root(ctx['owner'],decision,dict(original=ctx['reference']==digest(wire),
        legal=choice in allowed,no_issue=not decision['authority']))
    return dict(decision=decision,root=root,record=actor.sign('review_menu',decision=decision,root=digest(root)))
