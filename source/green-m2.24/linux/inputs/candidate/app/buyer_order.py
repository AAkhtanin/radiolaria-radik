"""Ordinal recommendations for a single next step. No application permissions."""
from .public_documents import digest,require,shape

SCOPE='green.training.ordinal.1'
VERSION='walker.h11.training_buyer.1'
TRANSCRIPT='69e0bd8d5a342f8f039b98906757d957e9bcbfff26524c0e4552027b4ed4ccf2'
ROUTES=('refund','recovery','stop','supplier')


def feasible(route,f):
    allowed=['WAIT']
    excluded={}
    def test(candidate,**criteria):
        reasons=[k for k,v in criteria.items() if not v]
        if reasons:
            excluded[candidate]=reasons
        else:
            allowed.append(candidate)
    if route=='refund':
        shape(f,'disputed full price')
        require(type(f['price']) is int and f['price']>=0,'price')
        test('PREPARE',undisputed=not f['disputed'],complete=f['full'])
    elif route=='recovery':
        shape(f,'unknown read')
        test('CHECK_ORIGINAL',outstanding=f['unknown'],consent=f['read'])
        excluded['RESEND']=['already_released']
    elif route=='stop':
        shape(f,'transmitted held stopped read unneeded')
        test('CHECK_ORIGINAL',handed_off=f['transmitted'],unresolved=not f['held'],consent=f['read'])
        test('REVIEW_RELEASE',confirmed=f['held'],unused=f['unneeded'])
        # New issue is not a decision for a transferred obligation.
        excluded['NEW_ISSUE']=(['stop'] if f['stopped'] else [])+['outside_status_scope']
    else:
        require(route=='supplier','unknown_topic')
        shape(f,'inspect valid equal minimal consent room')
        test('REUSE',consent=f['inspect'],applicable=f['valid'])
        test('MINIMAL',consent=f['consent'],fields=f['minimal'],remaining=f['room'])
    return dict(allowed=allowed,excluded=excluded)


def choose(route,f,menu,applicable):
    legal=menu['allowed']
    edges=[]
    if len(legal)==1:
        state='CONSTRAINT'
        selected='WAIT'
    else:
        state='UNESTABLISHED'
        selected=None
        if applicable:
            if route=='refund' and f['price']==0:
                edges=[['PREPARE','WAIT']]
            if route=='recovery':
                edges=[['CHECK_ORIGINAL','WAIT']]
            if route=='stop' and f['stopped']:
                edges=[[legal[1],'WAIT']]
            if route=='supplier':
                if 'REUSE' in legal and 'MINIMAL' in legal and f['equal']:
                    edges=[['REUSE','MINIMAL'],['REUSE','WAIT']]
                elif 'REUSE' not in legal and 'MINIMAL' in legal:
                    edges=[['MINIMAL','WAIT']]
        if edges:
            require(all(x in legal and y in legal for x,y in edges),'illegal_order')
            best=set(legal)-{y for _,y in edges}
            require(len(best)==1,'not_identified')
            selected,=best
            state='PREFERENCE'
    return dict(status=state,selection=selected,order=edges,outside='WAIT',creates_permission=False)


def evaluate(step,case,source):
    name=case['route']
    if step=='readiness':
        require(source['route']==name and source['basis']==digest(case),'other_finding')
        return dict(check=source,result=choose(name,source['facts'],source['menu'],case['applicable']))
    require(step==name and name in ROUTES,'route')
    return dict(route=name,basis=digest(case),facts=source,menu=feasible(name,source))
