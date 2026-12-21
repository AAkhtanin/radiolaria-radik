"""One consumed personal decision, up to three permission-bound public reads."""
import secrets
import threading
import time
from . import home_owner_work as work, home_terms_logic as logic, home_terms_wire as wire, public_documents as p

READING='READING_TERMS'
DENIED='TERMS_PERMISSION_REQUIRED'


def current(home,job):
    turn=home.turn(job['turn'])
    owner=home.domains.owner()
    subject=job['subject']
    route=job['source_decision']
    p.require(subject['owner']==owner['owner']==turn['owner'] and
              subject['installation']==owner['installation'] and
              subject['conversation']==turn['conversation']==home.setting('conversation') and
              subject['turn']==job['turn'] and subject['decision']==job['decision'] and
              subject['actor']==job['actor']=='personal' and not job.get('parent') and
              route['choice']=='service_terms' and route['task']==job['task'] and
              job['id']==p.digest(dict(turn=job['turn'],actor='personal')),'terms_scope_changed')
    p.digest_format(job['receipt_sha256'])
    return turn


def commit(home,job,**updates):
    """Never replace a later revision or an intervening stop."""
    after=dict(job,**updates)
    with home.db() as db:
        changed=db.execute('UPDATE jobs SET body=? WHERE id=? AND body=?',
                           (p.raw(after),job['id'],p.raw(job)))
        p.require(changed.rowcount==1,'terms_superseded')
    job.update(updates)


def guard(home,owner,job):
    p.require(home.prior_job(job['turn'],'personal')==job and job['state']==READING,'terms_superseded')
    found=current(home,job)
    lookup=job['contracts']['lookup']
    if not (owner.held and lookup and home.lookup_policy==lookup and
            home.setting('directory')==job['contracts']['directory'] and
            lookup['directory']==home.setting('directory')['signer'] and lookup['until']>time.time()):
        raise PermissionError('terms_current_permission')
    auth=owner.held[0]
    if (auth['id']!=job['decision'] or auth['installation']!=job['subject']['installation']
            or auth['build']!=home.domains.owner()['build']):
        raise PermissionError('terms_current_permission')
    try:
        work.check(owner.project,dict(decision=auth),reserved=True)
    except (OSError,ValueError) as error:
        raise PermissionError('terms_current_permission') from error
    return found


def binding(job,sources,nonce):
    return p.digest(dict(subject=job['subject'],decision=job['source_decision'],operation=job['operation'],
                         review=job['review'],receipt=job['receipt_sha256'],sources=sources,nonce=nonce))


def document(span,card,operation):
    req=span['request']
    v=p.verify(card,'reply.'+operation,span['reply'])
    p.require(span['signer']==card['signer'] and span['operation']==req['operation']==operation and
              req['version']==p.VERSION and v['request_sha256']==p.digest(req) and
              v['nonce']==req['nonce'],'terms_saved_exchange')
    return v['result']


def compare(job,contracts,text,answers):
    """Validate the exact saved exchanges again before any further local use."""
    c=contracts
    p.require(binding(job,c['sources'],c['nonce'])==c['case'] and
              c['search']['request']['data']==dict(terms=[wire.TAG]) and
              c['lookup']['directory']==c['directory']['signer'],'terms_case')
    matches=wire.select(document(c['search'],c['directory'],'DOMAIN_SEARCH'),text,current=False)
    links={}
    docs=[]
    for role in logic.ROLES:
        ad=matches[role]
        v=ad['value']
        card=v['endpoint']
        span=c['reads'][role]
        data=span['request']['data']
        p.require(c['visitor']==data['card']['signer'] and
                  v['issued']<=span['started_ns']/10**9<=span['ended_ns']/10**9<v['until'],
                  'terms_snapshot')
        result=document(span,card,wire.READ)
        doc=wire.consume(result,data,ad,role,c['case'],current=False)
        docs.append(doc)
        links[role]=dict(case=c['case'],owner=v['owner'],signer=card['signer'],listing=p.digest(ad),
                         revision=doc['revision'],document=p.digest(doc),request=p.digest(data['request']),
                         offer=p.digest(result['offer']))
    return logic.compare(*docs,answers,links)


def save_comparison(home,job,c,text,answers):
    result=compare(job,c,text,answers)
    state='TERMS_FACT_REQUIRED' if result['questions'] else 'TERMS_REVIEWED'
    entry=dict(result=result,observed_ns=time.time_ns(),previous=p.digest(c['versions']))
    from . import home_design
    appended=c['versions']+[entry]
    updated=dict(c,versions=appended,version=p.digest(appended))
    try:
        decision=home_design.offer(job,updated,result,home.domains.owner()['build'])
    except ValueError:
        decision=dict(status='UNCONFIRMED')
    commit(home,job,state=state,contracts=updated,design_offer=decision,ended_ns=time.time_ns())


def answer(home,value):
    """The owner annotates a recorded comparison locally, without any service access."""
    p.shape(value,'turn version meaning amount')
    job=home.prior_job(value['turn'],'personal')
    p.require(job and job['state']=='TERMS_FACT_REQUIRED','terms_no_open_question')
    turn=current(home,job)
    c=job['contracts']
    p.require(p.digest(c['versions'])==value['version'],'terms_superseded')
    latest=c['versions'][-1]['result']
    checked=compare(job,c,turn['text'],latest['answers'])
    p.require(p.raw(checked)==p.raw(latest) and
              any(q['field']['meaning']==value['meaning'] for q in checked['questions']),'terms_question')
    answers={**checked['answers'],value['meaning']:value['amount']}
    save_comparison(home,job,c,turn['text'],answers)


def collect(home,owner,job):
    # Keep the consent lock for one send and its durable receipt only.
    stage='directory'
    try:
        c=job['contracts']
        with home.lookup_lock,work.locked(owner.project,job['decision']):
            text=guard(home,owner,job)['text']
            result,search=home.directory('DOMAIN_SEARCH',dict(terms=[wire.TAG]))
            c=dict(c,search=search)
            commit(home,job,contracts=c)
            matches=wire.select(result,text)
        card=home.domains.card()
        for stage in logic.ROLES:
            ad=matches[stage]
            data=wire.query(home.folder/'domain-visitor',card,ad,stage,c['case'])
            with home.lookup_lock,work.locked(owner.project,job['decision']):
                guard(home,owner,job)
                issuer=wire.listing(ad,stage)['endpoint']
                result,span=p.request(issuer,wire.READ,data)
                wire.consume(result,data,ad,stage,c['case'])
                c=dict(c,visitor=card['signer'],reads={**c['reads'],stage:span})
                commit(home,job,contracts=c)
        for role in logic.ROLES:
            wire.listing(matches[role],role)
        save_comparison(home,job,c,text,{})
    except Exception as error:
        detail=str(error)
        reason=detail if (isinstance(error,(PermissionError,ValueError)) and
                           detail.startswith(('terms_','public_')) and detail.replace('_','').isalnum()
                           and len(detail)<=96) else type(error).__name__
        if reason=='terms_superseded':
            return
        state=DENIED if isinstance(error,PermissionError) or reason=='public_read_not_granted' else 'TERMS_UNCONFIRMED'
        commit(home,job,state=state,reason=reason,failed_stage=stage,ended_ns=time.time_ns())


def start(conversation,app,job,accepted_sources):
    home=app.home
    current(home,job)
    nonce=secrets.token_hex(32)
    c=dict(nonce=nonce,case=binding(job,accepted_sources,nonce),sources=accepted_sources,
           directory=home.setting('directory'),lookup=home.lookup_policy,reads={},versions=[])
    conversation.store(READING,contracts=c)
    reader=threading.Thread(target=collect,args=(home,conversation.owner,job),name='home-terms')
    conversation.readers=[r for r in conversation.readers if r.is_alive()]+[reader]
    reader.start()
