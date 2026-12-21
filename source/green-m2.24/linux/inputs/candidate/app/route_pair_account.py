"""No separate budget. A sealed itinerary restricts the installation transaction."""
import json
import time
from config import pilot_genesis as g, pilot_layout
from .contracts import require, digest
from . import route_pair_wire as wire, preference_roles as pref

VERSION='green.route.comparison.1'
LIMITS=dict(tasks=14,operations=28,external=56,D=1,T=3)
MODES=dict(D='HOME_COMPARISON_D1',T='HOME_COMPARISON_T1')
SCHEMA=dict(D=pref.DIRECT,T=pref.TRIO)
ROLES=('orchestrator','architect','critic')
PATH='state/comparison/'


def enabled(build):
    return json.loads(build.review_bytes).get('shared_account')==VERSION


def registry(build):
    _,r=g.build_facts(build)
    require(enabled(build) and r['comparison_limits']==LIMITS and 'mixed_limits' not in r
            and r['execution_scope']=='home.question.language.2' and r['r10_profile']=='language'
            and r['preference_installation']==dict(schema='green.home.conversation.v02',build=build.identity)
            and r['field_owner_advice']=='green.field_owner_advice.v1'
            and r['review_decision_sha256'] and not r['model_or_effect_execution_allowed']
            and 'local_rounds' not in r,'pair_source_admission')


def active(project):
    layout=pilot_layout.current(project)
    return bool(layout and enabled(layout.build))


def read(project,name):
    return json.loads(g.read(project,PATH+name+'.json'))


def write(project,name,value):
    g.exclusive(project,PATH+name+'.json',g.canonical(value))


def itinerary(schedule):
    require(type(schedule) is list and len(schedule)==14,'pair_batch_size')
    result=[]
    for item in schedule:
        require(type(item) is dict and set(item)=={'text','order'}
                and item['order'] in (['D','T'],['T','D']),'pair_shape')
        phrase=item['text']
        require(type(phrase) is str and phrase.isascii() and phrase.isprintable()
                and phrase==phrase.strip() and 1<=len(phrase)<=128,'pair_phrase')
        result.extend((r,phrase) for r in item['order'])
    require(sum(s['order'][0]=='D' for s in schedule)==7,'pair_balance')
    return result


def runtime(project,build):
    registry(build)
    try:
        release=read(project,'technical')
    except FileNotFoundError:
        raise ValueError('pair_technical_release_required') from None
    r=json.loads(build.review_bytes)
    require(release['status']=='ACCEPTED_COMPARISON_EFFECTIVE_BOUNDARY' and release['build']==build.identity
        and release['decision']==r['review_decision_sha256'] and release['reviewer']==r['reviewer']
        and release['seal']==g.digest(build.review_bytes) and release['scope']==VERSION and release['limits']==LIMITS
        and release['issued']<=time.time()<release['until']<=release['issued']+28800,'pair_technical_boundary')


def plan(project):
    schedule=read(project,'schedule')
    entries=read(project,'cases')
    require(read(project,'technical')['schedule']==digest(schedule) and len(entries)==28
            and len({e['turn'] for e in entries})==28 and len({e['case'] for e in entries})==28
            and [(e['route'],e['text']) for e in entries]==itinerary(schedule),'pair_plan_changed')
    return entries


def bound_route(entries,job,spec):
    matches=[entry for entry in entries if entry['turn']==job['turn'] and entry['case']==job['id']]
    require(len(matches)==1 and matches[0]['head']==job['head']
        and matches[0]['question']==job['pending']['present>owner']['id']
        and spec==pref.question(matches[0]['text'],'comparison'),'pair_prior_question')
    return matches[0]['route']


def expected(project,mat):
    record=read(project,'owner')
    entries=plan(project)
    require(record['cases']==digest(entries) and record['decision']==mat['decision'],'pair_scope_changed')
    item,=[e for e in entries if e['turn']==mat['turn']]
    u=mat['design']['utterance']
    require(item['case']==mat['branch']['case'] and item['head']==u['head'] and item['question']==u['question']
            and item['key']==u['input'] and item['text']==mat['goal'],'pair_utterance')
    return SCHEMA[item['route']]


def live(project):
    from . import home_owner_work as auth
    pair=auth.ACTIVE.get()
    require(pair and pair[0]==project and auth.PROCESS==pair[1]['operation'],'pair_personal_only')
    return pair[1]


def units(entries):
    return [(i,r) for i,e in enumerate(entries) for r in ROLES[:LIMITS[e['route']]]]


def match(entries,rows):
    slots=units(entries)
    require(len(rows)<=len(slots)<=56,'pair_exhausted')
    used=set()
    for j,row in enumerate(rows):
        i,role=slots[j]
        mode=entries[i]['route']
        op=row['owner_operation_id']
        require(row['round_binding']['normal_round_scope']['mode']==MODES[mode]
                and row['role']==role and row['round_binding']['max_attempts']==LIMITS[mode]
                and (op not in used if role=='orchestrator' else op==rows[j-1]['owner_operation_id'])
                and (j==len(rows)-1 or row['outcome']=='COMPLETED'),'pair_prefix')
        used.add(op)
    return slots


def next_slot(entries,rows,role):
    slots=match(entries,rows)
    require(all(row['outcome']=='COMPLETED' for row in rows),'pair_unresolved')
    require(len(rows)<len(slots),'pair_exhausted')
    i,name=slots[len(rows)]
    require(role==name,'pair_role_order')
    return i


def history(project,ledger):
    rows=ledger['attempts']
    if not rows:
        return
    entries=plan(project)
    slots=match(entries,rows)
    owner=read(project,'owner')
    require(owner['cases']==digest(entries),'pair_history_plan')
    for j,r in enumerate(rows):
        i,role=slots[j]
        receipt=read(project,'BEFORE_RESERVATION-'+str(i)+'-'+role)
        require(receipt['operation']==r['owner_operation_id'] and receipt['context']==r['context_sha256']
                and receipt['turn']==entries[i]['turn'] and receipt['decision']==owner['decision']['id']
                and r['purpose']=='ADMITTED_RADIK_ROLE_DIRECT_PLAN','pair_history_binding')
        if r['outcome']=='COMPLETED':
            require(receipt==read(project,'BEFORE_POST-'+str(i)+'-'+role),'pair_history_body')


def opening(project,selected,ledger,tasks,receipt):
    from . import home_owner_work as auth
    entries=plan(project)
    rows=ledger['attempts']
    i=next_slot(entries,rows,'orchestrator')
    d=read(project,'owner')['decision']
    auth.check(project,dict(decision=d),reserved=False)
    require(len(tasks['tasks'])==i and not ledger['active_attempt_id']
            and d['connection']==g.digest(receipt['connection_id'].encode())
            and d['installation']==selected['layout'].installation_id and d['build']==selected['build_id']
            and d['limit']==56 and d['until']<=receipt['expires_at'],'pair_open')
    if i:
        last=read(project,'accepted-'+str(i-1))
        require(last['turn']==entries[i-1]['turn'] and last['prefix']==digest(rows)
                and last['operation']==rows[-1]['owner_operation_id'],'pair_prior_not_consumed')
    write(project,'starting-'+str(i),dict(turn=entries[i]['turn'],prefix=digest(rows)))


def round_start(project,ledger,task,mode):
    entries=plan(project)
    i=next_slot(entries,ledger['attempts'],'orchestrator')
    mat=live(project)
    key=expected(project,mat)
    require(mode==MODES[entries[i]['route']] and key==SCHEMA[entries[i]['route']]
        and mat['turn']==entries[i]['turn'] and task['spec']['goal']==mat['goal']
        and task['spec']['topic']=='local_informational' and task['spec']['profile']=='explain'
        and not any(h['kind']=='ROUND_STARTED' for h in task['history']),'pair_one_round')
    write(project,'round-'+str(i),dict(task=digest(task['spec']),operation=mat['operation']))


def observe(project,stage,request,body,settings):
    mat=live(project)
    context=json.loads(request.context)
    req=wire.source(context)
    entries=plan(project)
    rows=json.loads(g.read(project,g.LEDGER))['attempts']
    i=next_slot(entries,rows[:-1] if stage=='BEFORE_POST' else rows,request.role)
    require(stage in ('BEFORE_RESERVATION','BEFORE_POST') and req and req['schema']==expected(project,mat)
            and req['turn']==mat['turn']==entries[i]['turn'] and request.body==body and context['role']==request.role
            and req['work']==mat['branch']['work'] and read(project,'round-'+str(i))==
                dict(task=digest(context['task']),operation=mat['operation']),'pair_issuer')
    record=dict(wire=wire.checked(request.context,body,settings),context=g.digest(request.context.encode()),
                work=req['work'],turn=req['turn'],operation=mat['operation'],role=request.role,decision=mat['decision']['id'])
    suffix='-'+str(i)+'-'+request.role
    if stage=='BEFORE_POST':
        require(read(project,'BEFORE_RESERVATION'+suffix)==record,'pair_changed_after_reservation')
    write(project,stage+suffix,record)


def reservation(project,view,role,context,maximum,purpose):
    mat=live(project)
    i=next_slot(plan(project),view['attempts'],role)
    row=read(project,'BEFORE_RESERVATION-'+str(i)+'-'+role)
    require(len(view['attempts'])<min(56,maximum,mat['decision']['limit'])
            and purpose=='ADMITTED_RADIK_ROLE_DIRECT_PLAN' and row['context']==context
            and row['operation']==mat['operation'] and row['decision']==mat['decision']['id']
            and row['work']==mat['branch']['work'],'pair_before_reserve')


def before_write(project,view,wire):
    mat=live(project)
    row=view['attempts'][-1]
    role=row['role']
    entries=plan(project)
    i=next_slot(entries,view['attempts'][:-1],role)
    suffix='-'+str(i)+'-'+role
    fact=read(project,'BEFORE_POST'+suffix)
    require(fact==read(project,'BEFORE_RESERVATION'+suffix) and
        fact==dict(wire=wire,context=row['context_sha256'],role=role,operation=row['owner_operation_id'],
            decision=mat['decision']['id'],work=mat['branch']['work'],turn=entries[i]['turn'])
        and view['active_attempt_id']==row['attempt_id'] and row['outcome']=='PENDING','pair_socket_body')


def interval(used,now,deadline,revoked,*,returning):
    require(type(used) is int and 0<=used<=56 and now<deadline and not revoked,'pair_invalid_interval')
    require(used<56 or returning,'pair_dispatch_closed')
    return dict(dispatch=used<56,review=True)


def veto(verdict):
    require(verdict=='ACCEPT','pair_critic_refusal')
