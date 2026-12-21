"""One pilot ledger, an intact personal prefix and a strictly local suffix."""
import json
import time
from config import pilot_genesis as g, pilot_layout
from . import pilot_ledger as ledger, public_documents as p, round_adapters as adapters
from . import preference_roles as pref, operation_bridge as bridge, mixed_wire
from .public_documents import require, digest

VERSION='green.mixed.home.1'
LOCAL='MIXED_LOCAL_TOKENS_1'
PATH='state/mixed/'
SECOND='Minimize average loss only.'


def enabled(build):
    return json.loads(build.review_bytes).get('shared_account')==VERSION


def registry(build):
    manifest,r=g.build_facts(build)
    b=adapters.settings(manifest['pins'])['B']
    require(enabled(build) and r.get('mixed_limits')==dict(total=6,external=3,local=3)
        and r['execution_scope']=='home.question.language.2' and r['r10_profile']=='language'
        and r['preference_installation']==dict(schema='green.home.conversation.v02',build=build.identity)
        and r['field_owner_advice']=='green.field_owner_advice.v1'
        and r['review_decision_sha256'] and not r['model_or_effect_execution_allowed']
        and 'local_rounds' not in r and r['mixed_local']==b,'mixed_source_admission')
    return b


def active(project):
    layout=pilot_layout.current(project)
    return bool(layout and enabled(layout.build))


def read(project,name):
    return json.loads(g.read(project,PATH+name+'.json'))


def write(project,name,value):
    g.exclusive(project,PATH+name+'.json',g.canonical(value))


def limit(rows,kind,role,ceiling):
    """Called on the locked preimage. PENDING and UNKNOWN both occupy their places."""
    classes=['LOCAL' if x['purpose']==bridge.SCOPE else 'EXTERNAL' for x in rows]
    bridge.capacity(classes,kind,ceiling)
    require(classes==['EXTERNAL']*min(3,len(rows))+['LOCAL']*max(0,len(rows)-3),'mixed_order')
    require(all(x['outcome']=='COMPLETED' for x in rows),'mixed_pending')
    n=len(rows)-(3 if kind=='LOCAL' else 0)
    require(0<=n<3 and role==adapters.ROLES[n],'mixed_previous_operation_or_role')
    return n


def right(d,owner,case,expected,used,deadline,*,now,revoked,receipt=False):
    require(case==expected and d['purpose']=='PERSONAL_INFORMATION' and
        all(d[k]==owner[k] for k in ('owner','installation','build')) and
        d['start_count']==0 and d['limit']==6 and not revoked and
        d['issued']<=now<min(d['until'],deadline) and d['until']-d['issued']<=28800,
        'mixed_current_authority')
    return bridge.window(used,6,now=now,ends=[d['until'],deadline],receipt=receipt)


def live(project):
    from . import home_owner_work as auth
    pair=auth.ACTIVE.get()
    require(pair and pair[0]==project and auth.PROCESS==pair[1]['operation'],'mixed_personal_only')
    mat=pair[1]
    choice=read(project,'owner')
    require(choice['decision']==mat['decision'] and choice['case']==mat['branch']['case']
        and choice['head']==mat['design']['utterance']['head']
        and choice['question']==mat['design']['utterance']['question']
        and mat['goal']==mixed_wire.FIRST,'mixed_permission_binding')
    return mat


def observe(project,stage,request,body,settings):
    if not active(project):
        require(not mixed_wire.source(json.loads(request.context)),'mixed_other_profile')
        return
    mat=live(project)
    require(request.body==body and request.role in adapters.ROLES and
            json.loads(request.context)['role']==request.role,'mixed_issuer')
    record=dict(wire=mixed_wire.checked(request.context,body,settings),context=g.digest(request.context.encode()),
        work=mat['branch']['work'],operation=mat['operation'],role=request.role,decision=mat['decision']['id'])
    if stage=='BEFORE_POST':
        require(read(project,'BEFORE_RESERVATION-'+request.role)==record,'mixed_changed_after_reservation')
    write(project,stage+'-'+request.role,record)


def reservation(project,view,role,context,maximum,purpose):
    mat=live(project)
    row=read(project,'BEFORE_RESERVATION-'+role)
    limit(view['attempts'],'EXTERNAL',role,maximum)
    require(purpose=='ADMITTED_RADIK_ROLE_DIRECT_PLAN' and row['context']==context
        and row['operation']==mat['operation'] and row['decision']==mat['decision']['id']
        and row['work']==mat['branch']['work'],'mixed_before_reserve')


def before_write(project,view,wire):
    mat=live(project)
    row=view['attempts'][-1]
    role=row['role']
    limit(view['attempts'][:-1],'EXTERNAL',role,6)
    fact=read(project,'BEFORE_POST-'+role)
    require(fact==read(project,'BEFORE_RESERVATION-'+role) and
        fact==dict(wire=wire,context=row['context_sha256'],role=role,operation=row['owner_operation_id'],
            decision=mat['decision']['id'],work=mat['branch']['work'])
        and view['active_attempt_id']==row['attempt_id'] and row['outcome']=='PENDING','mixed_socket_body')


def complete(rows,active_id):
    require(not active_id and len(rows)==3 and [r['role'] for r in rows]==list(adapters.ROLES)
        and all(r['outcome']=='COMPLETED' and r['owner_operation_id']==rows[0]['owner_operation_id']
            and r['round_binding']==rows[0]['round_binding'] for r in rows),'mixed_incomplete_prefix')


def closed(project,view,child):
    from . import home_supplier_authoring, home_design, home_owner_work as auth
    rows=view['attempts']
    complete(rows,view['active_attempt_id'])
    result=child['result']
    actual=home_design.accepted(project,child)
    journal=home_supplier_authoring.journal(project,child)
    # The general journal returns the installation-wide pointer. A pending B
    # belongs to a different operation and cannot rewrite A's closed journal.
    if journal['active'] and journal['active'] not in {r['attempt_id'] for r in rows}:
        full=json.loads(g.read(project,g.LEDGER))
        require(len(full['attempts'])>3 and full['attempts'][:3]==rows and
            full['attempts'][-1]['attempt_id']==journal['active'] and
            full['attempts'][-1]['purpose']==bridge.SCOPE,'mixed_unknown_foreign_slot')
        journal=dict(journal,active=None)
    require(child['state']=='ACCEPTED' and child['operation']==rows[0]['owner_operation_id']
        and result['journal']==journal and journal['closure']['state']=='EXITED'
        and actual['work']==result['native'] and actual['root']['result']==result['root']
        and result['root']['decision']=='ACCEPT' and result['task']==rows[0]['round_binding']['task_id']
        and result['receipt']==child['receipt_sha256'],'mixed_parent_consumption')
    for row in rows:
        role=row['role']
        ref=(result['orchestrator'] if role=='orchestrator' else result['roles'][role])
        fact=read(project,'BEFORE_POST-'+role)
        write_fact=json.loads(g.read(project,auth.name(child['decision'],'write-'+row['attempt_id'].split(':')[1]+'.json')))
        require(ref['reservation']==row['attempt_id'] and
            actual['semantic_pipeline']['provenance'][role]['product_sha256']==ref['product']
            and fact==read(project,'BEFORE_RESERVATION-'+role) and fact['work']==child['id']
            and fact['context']==row['context_sha256'] and fact['operation']==child['operation']
            and fact['wire']==write_fact['wire_sha256']==row['telemetry']['wire_body_sha256']
            and write_fact['disposition']=='WRITE_CLAIMED' and write_fact['attempt']==ref['reservation'],
            'mixed_delivery_link')
    return result


def predecessor(project,prefix,tasks):
    from .home_questions import PREFIX
    evidence=read(project,'boundary')
    original=read(project,'owner')
    card=original['card']
    v=p.verify(card,VERSION+'.boundary',evidence)
    answer=p.verify(card,PREFIX+'language',v['confirmation'])
    seal=p.verify(card,PREFIX+'checkpoint',v['checkpoint'])
    child=v['child']
    result=closed(project,prefix,child)
    require(v['ledger']==g.digest(prefix) and v['tasks']==g.digest(tasks)
        and v['operation']==child['operation'] and answer['decision']==child['decision']==original['decision']['id']
        and answer['request']==child['request'] and answer['result']==digest(result)
        and answer['reply']==result['submission'] and answer['request']['schema']==pref.MIXED
        and pref.confirm(answer['request'],answer['reply'],answer['confirmation'])=='EQUAL'
        and seal['case']==answer['case']==original['case']==v['case']==child['parent']
        and seal['head']==v['head']!=original['head'] and seal['owner']==original['owner']
        and v['question']!=original['question'] and v['previous']==original['head']
        and v['revision']==original['revision'] and answer['input']==v['last_input'],
        'mixed_signed_predecessor')
    return original,v,digest(evidence)


def bound_request(original,boundary,intention):
    binding=digest(dict(owner=original['owner'],parent=original['case'],
        revision=boundary['checkpoint']['value']['job'],permission=digest(intention)))
    row=dict(schema=pref.INTAKE,turn=boundary['child']['turn'],binding=binding,
        specification=pref.question(SECOND,'definition'))
    return dict(row,work=digest(row))


def validate(project,selected,view,tasks):
    from . import pilot_state as state, station_history_dispatch as history
    build=selected['layout'].build
    local=registry(build)
    pol=selected['policy']
    maximum=pol['max_cumulative_attempts']
    require(maximum==90 and pol['max_session_attempts']==9 and
        selected['genesis']['initial_build_id']==build.identity and
        selected['policy_ref']==selected['genesis']['policy_ref'],'mixed_fixed_installation')
    a=state.settings()
    rows=view['attempts']
    require(len(rows)<=6,'mixed_total')
    common=dict(genesis_ref=selected['genesis_ref'],installation_id=selected['layout'].installation_id,maximum=maximum)
    settings={a['settings_sha256']:a}
    ledger.validate_rows(view,settings={**settings,digest(local):local},**common)
    prefix=view if len(rows)<=3 else dict(view,attempts=rows[:3],active_attempt_id=None,
                                        ledger_sha256=state._prefix(view,3))
    ledger.validate_rows(prefix,settings=settings,**common)
    require(all(x['purpose']=='ADMITTED_RADIK_ROLE_DIRECT_PLAN' and x['round_index']==i
        for i,x in enumerate(prefix['attempts'])),'mixed_prefix_settings')
    history.validated(project,prefix,tasks,selected)
    if (project/(PATH+'terminal.json')).exists():
        terminal=p.verify(read(project,'owner')['card'],'home.question.language.2.terminal',read(project,'terminal'))
        require(len(rows)==6 and terminal['ledger']==g.digest(view),'mixed_committed_receipt')
    if len(rows)<=3:
        return view
    original,boundary,anchor=predecessor(project,prefix,tasks)
    d=original['decision']
    previous=None
    for n,row in enumerate(rows[3:]):
        binding=row['round_binding']
        sc=binding['normal_round_scope']
        require(set(sc)=={'mode','declaration'} and sc['mode']==LOCAL,'mixed_suffix_profile')
        v=p.verify(original['card'],VERSION+'.operation',sc['declaration'])
        intention=p.verify(original['card'],'home.question.language.2.local',v['intention'])
        require(intention==dict(case=v['case'],operation=v['operation'],input=v['input'],prior=anchor,decision=d['id'])
            and v['request']==bound_request(original,boundary,v['intention'])
            and binding['dependencies_sha256']==digest([anchor,v['head'],v['input']]),'mixed_original_request')
        require(sc==read(project,'local') and row['purpose']==bridge.SCOPE and
            row['round_index']==n and row['settings_sha256']==digest(local)==v['settings']
            and v['operation']==row['owner_operation_id']!=boundary['operation']
            and v['number']==2 and v['case']==original['case'] and v['owner']==original['owner']
            and v['revision']==boundary['revision'] and v['question']==boundary['question']
            and v['head']==boundary['head'] and v['anchor']==anchor and v['decision']==d['id']
            and v['prior']==g.digest(rows[2]) and v['binding']=={k:x for k,x in binding.items() if k!='normal_round_scope'}
            and v['request']['specification']==pref.question(SECOND,'definition')
            and binding['task_spec_sha256']==digest(v['request']) and
            d['issued']<=row['started_at']<v['until']<=min(pol['expires_at'],original['until'],d['until'])
            and row['usage']=='UNKNOWN','mixed_suffix_identity')
        packet=bridge.material(v,row['role'],row['attempt_id'],previous)
        require(digest(packet)==row['context_sha256'],'mixed_suffix_context')
        if row['outcome']=='COMPLETED':
            t=row['telemetry']
            signed=t['delivery']
            require(t==dict(terminal_observed=True,receipt=digest(signed),delivery=signed),'mixed_delivery')
            previous=p.verify(original['card'],VERSION+'.result',signed)
            adapters.verify(packet,local,previous)
        else:
            require(row['outcome'] in ('UNKNOWN','PENDING'),'mixed_local_status')
    return view


def reserve(project,view,local,role,context,purpose):
    from . import pilot_state, budget, home_owner_work as auth
    selected=pilot_state.basis(project,require_current=True)
    setting=registry(selected['layout'].build)
    packet,binding=local['packet'],local['binding']
    d=read(project,'owner')['decision']
    auth.check(project,dict(decision=d),reserved=False)
    require(local['executor']=='B' and view==local['account'] and purpose==bridge.SCOPE
        and context==digest(packet) and packet['settings']==digest(setting)
        and packet['role']==role and binding['normal_round_scope']==read(project,'local')
        and time.time()<binding['normal_round_scope']['declaration']['value']['until'],'mixed_local_preimage')
    n=limit(view['attempts'],'LOCAL',role,d['limit'])
    op=packet['operation']
    require(n==ledger.reservation_limits(view,cumulative_limit=6,session_operation_id=op,
        session_counted=3,role=role,binding=binding,session_limit=9),'mixed_local_ordinal')
    fields=dict(owner_operation_id=op,run_id=op.replace('-','')[:12],round_binding=binding,
        round_index=n,previous_attempt_sha256=g.digest(view['attempts'][-1]),settings_sha256=digest(setting))
    return budget.append_reserved(view,packet['attempt'],role,context,purpose,setting,None,fields)


def runtime(project,build):
    """The independently admitted window is required even to enter AUTH preflight."""
    registry(build)
    try:
        release=read(project,'technical')
    except FileNotFoundError:
        raise ValueError('mixed_technical_release_required') from None
    r=json.loads(build.review_bytes)
    require(release['status']=='ACCEPTED_MIXED_EFFECTIVE_BOUNDARY' and release['build']==build.identity
        and release['decision']==r['review_decision_sha256'] and release['reviewer']==r['reviewer']
        and release['seal']==g.digest(build.review_bytes) and release['scope']==VERSION
        and release['issued']<=time.time()<release['until'],'mixed_technical_boundary')


def single_operation(project,selected,view,tasks,receipt):
    from . import pilot_state, home_owner_work as auth
    original=read(project,'owner')
    d=original['decision']
    auth.check(project,original,reserved=False)
    require(not view['attempts'] and not tasks['tasks'] and not (project/pilot_state.OPERATIONS).exists()
        and d['connection']==g.digest(receipt['connection_id'].encode())
        and d['installation']==selected['layout'].installation_id and d['build']==selected['build_id']
        and d['limit']==6 and original['until']<=receipt['expires_at']
        and time.time()<original['until'],'mixed_single_external_operation')
