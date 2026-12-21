"""Green pickup planning. Signed documentary scope and independent result check."""
from . import home_handoff_window as window, home_pickup_wire as wire, public_documents as p
from .kitchen_stock import BAG
from .public_documents import digest, require, shape

VERSION = 'green.pickup.whole_lot.v01'
SCALE = 'UTC_SECONDS_HALF_OPEN'
MILL, KITCHEN = ROLES = ('mill', 'kitchen')
SUBJECTS = {MILL:'mill_issue', KITCHEN:'kitchen_representative'}
INTENT, RETURN, RECEIPT = 'plan.intent.v01', 'plan.availability.v01', 'plan.finding.v01'
CHECKS = {INTENT:('plan_whole_lot','current_owner explicit_need trusted_roles'),
          RETURN:('report_own_availability','current_owner own_resource exact_request'),
          RECEIPT:('record_pickup_feasibility','current_owner two_sources actual_consumption independently_checked')}
BASE = 'owner installation build issued until profile signer role '
TERMS = 'lot product quantity unit site'
SCHEDULE = TERMS+' opens closes revision applicable_from'
PURPOSE = 'EARLIEST_WHOLE_LOT_NO_HOLD'
GOAL = 'Find the earliest continuous time for the entire lot at one site. No booking or transfer.'


def same(a,b):
    return p.raw(a)==p.raw(b)


def positive(value):
    require(type(value) is int and value>0,'planning_positive_integer')
    return value


def terms(v):
    wire.batch(v['lot'])
    wire.text(v['site'])
    positive(v['quantity'])
    require(v['product']==BAG['product'] and v['unit']==BAG['unit'],'planning_unit_or_product')


def validate_need(v):
    shape(v,TERMS+' duration earliest deadline scale purpose')
    terms(v)
    require(v['scale']==SCALE and v['purpose']==PURPOSE and positive(v['duration'])
            and positive(v['earliest'])<positive(v['deadline']),'planning_need')
    return v


def validate_schedule(v):
    shape(v,SCHEDULE)
    terms(v)
    require(positive(v['revision']) and positive(v['opens'])<positive(v['closes'])
            and positive(v['applicable_from']),'planning_schedule')


def peers(roster):
    shape(roster,'mill kitchen')
    for role in ROLES:
        a=roster[role]
        shape(a,'actor card role subject')
        wire.identity(a['actor'])
        p.endpoint(a['card'])
        require(a['role']==role and a['subject']==SUBJECTS[role],'planning_owner_role')
    for key in ('installation','owner'):
        require(roster[MILL]['actor'][key]!=roster[KITCHEN]['actor'][key],'planning_duplicate_owner')
    require(roster[MILL]['card']['signer']!=roster[KITCHEN]['card']['signer'],'planning_duplicate_key')


def material(record, kind, roster, role):
    actor=roster[role]
    value=window.kitchen(actor['card'],record,kind,*CHECKS[kind],None)
    require(value['signer']==actor['card']['signer'] and value['role']==role
            and value['profile']==VERSION and all(value[k]==v for k,v in actor['actor'].items()),
            'planning_wrong_principal')
    return value


def intent(request, roster, at):
    peers(roster)
    value=material(request,INTENT,roster,KITCHEN)
    shape(value,BASE+'case need participants')
    p.digest_format(value['case'])
    require(value['participants']==digest(roster),'planning_wrong_participants')
    require(value['issued']<=at<value['until'],'planning_intent_expired')
    validate_need(value['need'])
    return value


def resolve(request, documents, roster, at):
    """Validate against the kitchen's own anchored request and actor roster."""
    v=intent(request,roster,at)
    require(type(documents) is list and len(documents)<=2,'planning_arity')
    require(len(documents)==2,'planning_missing')
    by_role={}
    for doc in documents:
        role=doc['statement']['value']['material']['role']
        require(role in ROLES,'planning_unexpected_role')
        reply=material(doc,RETURN,roster,role)
        shape(reply,BASE+'case request subject schedule scale')
        require(role not in by_role,'planning_duplicate_source')
        require(reply['case']==v['case'] and reply['request']==digest(request),'planning_foreign_return')
        require(reply['subject']==SUBJECTS[role] and reply['scale']==SCALE,'planning_resource')
        data=reply['schedule']
        validate_schedule(data)
        require(v['issued']<=reply['issued']<=at<reply['until']<=v['until']
                and data['applicable_from']<=at,'planning_inactive_basis')
        for key in ('lot','site','product','unit'):
            require(v['need'][key]==data[key],'planning_wrong_'+key)
        by_role[role]=dict(document=digest(doc),revision=data['revision'],opens=data['opens'],
                           closes=data['closes'],quantity=data['quantity'])
    for source in by_role.values():
        require(source['quantity']==v['need']['quantity'],'planning_partial_lot')
    return v,by_role


def independently_check(request, documents, roster, at, answer):
    """Every earliest feasible integer start is one of the lower bounds."""
    task,source=resolve(request,documents,roster,at)
    goal=task['need']
    lower=[goal['earliest'],at]+[source[r]['opens'] for r in ROLES]
    upper=[goal['deadline']]+[source[r]['closes'] for r in ROLES]
    valid=[]
    for start in sorted(set(lower)):
        end=start+goal['duration']
        if all(left<=start for left in lower) and all(end<=right for right in upper):
            valid.append((start,end))
    if not valid:
        require(same(answer,dict(status='NO_WINDOW')),'planning_spurious_solution')
    else:
        require(answer.get('status')!='NO_WINDOW','planning_false_negative')
        shape(answer,'status start end')
        start,end=answer['start'],answer['end']
        require(type(start) is type(end) is int and all(start>=left for left in lower)
                and all(end<=right for right in upper),'planning_outside_common_bounds')
        require(answer['status']=='POSSIBLE' and end-start==goal['duration'],'planning_wrong_duration')
        require((start,end)==valid[0],'planning_not_earliest')
    return source
