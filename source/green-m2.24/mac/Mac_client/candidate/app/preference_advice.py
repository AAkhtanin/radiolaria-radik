"""One owner's three-role informational question. The cockpit alone can attest current membership."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import hmac
import http.client
import json
from pathlib import Path
import re
import secrets
import time

from config import pilot_genesis as g, pilot_layout
from config.field_player import ROOM_RPC_SECONDS

PROFILE = 'green.field_owner_advice.v1'
DOCUMENT = 'green.online_owner_advice.v02'
ROLES = ('orchestrator','architect','critic')
_RUN = ContextVar('field_advice_current_task', default=None)
_ACTIVE_RUN = None  # One active console task per child process. A foreign thread has no grant.


def reference(case, leaf):
    g.require(type(case) is str and re.fullmatch('[a-f0-9]{32}', case), 'field_advice_case_id')
    return 'state/field_advice/'+case+'/'+leaf+'.json'


FRESH='green.home.conversation.v02'
INSTANCE='state/current_conversation.json'


def installation(build,project,owner,pairs,until):
    """A one-use binding to the real local setup. This carries no model authority."""
    from config import pilot_installation
    size=28 if json.loads(build.review_bytes).get('shared_account')=='green.route.comparison.1' else 1
    material=g.read(project,g.GENESIS)
    genesis=json.loads(material)
    current=pilot_installation.current(project,genesis)
    policy=g.checked_json(project,current['policy_ref'])
    g.validate_policy(policy,installation_id=genesis['installation_id'],build_id=build.identity,now=int(time.time()))
    g.require(current['policy_ref']==genesis['policy_ref'] and current['build']['build_id']==build.identity
              and genesis['initial_build_id']==build.identity and policy['expires_at']==until
              and 0<until-policy['approved_at']<=8*3600 and policy['max_cumulative_attempts']==90
              and policy['max_session_attempts']==9 and not g.exhibition_policy(policy)
              and len(pairs)==size and len({p['target'] for p in pairs.values()})==size
              and all(g.digest(dict(turn=t,actor='personal'))==v['case'] for t,v in pairs.items()),'preference_initial_policy')
    return dict(schema=FRESH,build=build.identity,installation=genesis['installation_id'],owner=owner,
                genesis=g.digest(material),policy=current['policy_ref']['sha256'],pairs=pairs,until=until)


def _preference(layout):
    """Check the reviewed profile and rederive the fresh identity, independently of the wire."""
    review=json.loads(layout.build.review_bytes)
    rule=review.get('preference_installation')
    if rule is None:
        return None
    from . import game_role_budget, green_quote, network15_bank_context, network16_context, wallet_model
    project=layout.data_root
    g.require(review['execution_scope']=='home.question.language.2' and review['field_owner_advice']==PROFILE
              and rule==dict(schema=FRESH,build=layout.build.identity)
              and layout.mode=='RUNTIME' and project.name=='Green' and project.resolve(strict=True)==project
              and re.fullmatch(r'buyer[0-9a-f]{12}',project.parent.name)
              and project.parent.parent==layout.code_root.parent/'seats' and project.name not in game_role_budget.SEATS,
              'preference_installation_scope')
    body=g.read(project,INSTANCE)
    scope=json.loads(body)
    expected=installation(layout.build,project,scope['owner'],scope['pairs'],scope['until'])
    g.require(body==g.canonical(expected) and g.digest(layout.genesis_bytes)==scope['genesis']
              and layout.installation_id==scope['installation'],'preference_fresh_binding')
    for name in (game_role_budget.SCOPE, green_quote.SCOPE, network15_bank_context.SCOPE,
                 network16_context.SCOPE, wallet_model.SCOPE):
        marker=project/name
        g.require(not marker.exists() and not marker.is_symlink(),'field_advice_foreign_legacy_scope')
    return scope


def ordinary(layout):
    if _preference(layout):
        return True
    return (json.loads(layout.build.review_bytes).get('field_owner_advice') == PROFILE and
            layout.data_root == layout.code_root.parent/'Green Station data')


def personal_product(layout, sources):
    """Only the authenticated, reviewed current Home child may use this profile."""
    scope=_preference(layout)
    if not scope:
        return
    from . import home_owner_work as work, preference_roles, home_routing, public_documents as records
    pair=work.ACTIVE.get()
    g.require(pair and pair[0]==layout.data_root and _RUN.get() is None and _ACTIVE_RUN is None,
              'preference_owner_task_required')
    mat=pair[1]
    d=mat['decision']
    b=mat['branch']
    g.require(work.PROCESS==mat['operation'] and d['start_count']==0 and d['owner']==scope['owner']
              and d['limit']<=90 and d['until']-d['issued']<=8*3600
              and d['installation']==layout.installation_id and d['build']==scope['build']
              and d['purpose']=='PERSONAL_INFORMATION' and d['until']<=scope['until']
              and d['policy_ref']['sha256']==scope['policy'] and not mat['role_case']
              and b['actor']=='personal' and b['location']=='Green Station data'
              and b['turn']==mat['turn'] and b['turn'] in scope['pairs']
              and b['case']==scope['pairs'][b['turn']]['case']==mat['design']['parent']
              and b['work']==mat['design']['work'] and len(sources)==len(mat['sources'])==1,
              'preference_personal_only')
    source=sources[0]['text'].encode()
    msg=json.loads(source)
    req=msg['author_work']
    context=mat['design']['utterance']
    from . import route_pair_account as paired
    comparison=paired.active(layout.data_root)
    g.require(context['root_text']==scope['pairs'][b['turn']]['message']
              and records.digest(req)==context['request'] and context['turn']==b['turn']
              and (context['input']==b['turn'])==(context['menu'] is None)
              and source==records.raw(msg) and g.digest(source)==mat['sources'][0]==sources[0]['sha256']
              and msg['schema']==home_routing.VERSION and msg['turn_id']==b['turn']==req['turn']
              and req['specification']==preference_roles.question(msg['text'],context['menu'])
              and g.digest(msg['text'].encode())==context['text']
              and req['work']==b['work'] and req['schema']==(paired.expected(layout.data_root,mat) if comparison else preference_roles.MIXED if
                  json.loads(layout.build.review_bytes).get('shared_account')=='green.mixed.home.1'
                  else preference_roles.INTAKE)
              and msg['text']==mat['goal']==preference_roles.goal(req)
              and records.digest({k:v for k,v in req.items() if k!='work'})==req['work'],
              'preference_wire_source_changed')


def case_of(raw):
    try:
        value=json.loads(raw)
    except (UnicodeError,ValueError):
        return None
    if type(value) is not dict or value.get('version') not in (DOCUMENT,'green.online_owner_advice.v01'):
        return None
    g.require(value['version']==DOCUMENT and set(value)=={'version','case_id','facts'}
              and raw==g.canonical(value),'field_advice_prepare_a_new_question')
    reference(value['case_id'],'grant')
    return value


def reviewed(rows):
    matches=[]
    for name,raw in rows:
        doc=case_of(raw)
        if doc is not None or Path(name).name.startswith('online-role-'):
            g.require(doc is not None and Path(name).name=='online-role-'+doc['case_id']+'.txt',
                      'field_advice_wrong_document')
            matches.append(doc)
    g.require(not matches or len(rows)==len(matches)==1,'field_advice_one_exact_document')
    return matches[0] if matches else None


def current_seat(world, case):
    world.field.live_action()
    p=world.field.player
    g.require(world.role in ('customer','bank','pizzeria') and (not p.invite or p.bound==world.role),
              'field_advice_rejoin_original_role')
    folder,proc,_=world.seats[world.role]
    g.require(proc.poll() is None,'field_advice_role_closed')
    member=json.loads(g.read(folder,'admission.json'))
    roster=member['roster']
    peer=json.loads(g.read(folder,'public_export.json'))
    accepted=json.loads(g.read(folder,'grant.json'))
    doc=json.loads(case['document'])
    g.require((not p.invite or p.state['docs']['membership']==member) and roster['peers'][world.role]==peer
              and peer['run_id']==roster['run_id']==doc['facts']['world'] and (not p.invite or roster['run_id']==p.invite['world'])
              and peer['source_build']==roster['source_build']==world.build.identity
              and peer['installation_id']==doc['facts']['installation'] and doc['facts']==world.advice_context()
              and accepted['public_config_sha256']==g.digest(roster)
              and accepted['process_id']==proc.pid,'field_advice_role_or_facts_changed')
    proof=json.loads(g.read(folder,'field_verified_membership.json'))
    g.require(proof==dict(membership=g.digest(member),own=g.digest(peer),pid=proc.pid),
              'field_advice_verified_membership_changed')
    signed=member['invitation']['value']
    g.require(signed['world']==peer['run_id'] and signed['roles'][world.role]==g.digest(peer)
              and signed['issued']<=int(time.time())<signed['until']==accepted['valid_until']
              and (signed['version']=='green.field_training_world.v01' and p.invite and signed['until']==p.state['ends_at']
                   or not p.invite and signed['version']=='green.shared_training_world.v01'),
              'field_advice_membership_expired')
    return dict(world=peer['run_id'],role=world.role,seat_installation=peer['installation_id'],
                roster_sha256=g.digest(roster),expires_at=signed['until'])


def approve(world, review, port):
    case=world.advice
    g.require(case and len(review['sources'])==1,'field_advice_open_current_question')
    source,=review['sources']
    doc=reviewed([(source['path'],source['text'].encode())])
    g.require(doc and case['case_id']==doc['case_id'] and case['document']==source['text']
              and source['sha256']==case['source_sha256']==g.digest(source['text'].encode())
              and (review['goal'],review['criterion'],review['profile'],review['candidate'])==
                  (case['goal'],case['criterion'],'explain',None),'field_advice_wrong_document')
    seat=current_seat(world,case)
    genesis=json.loads(g.read(world.workspace,g.GENESIS))
    active=json.loads(g.read(world.workspace,'state/normal_session_active.json'))
    op=json.loads(g.checked_bytes(world.workspace,active['operation_ref']))
    g.require(op['owner_operation_id']==review['operation'] and op['build_id']==world.build.identity
              and op['genesis_ref']['sha256']==g.digest(g.read(world.workspace,g.GENESIS)),
              'field_advice_session_changed')
    # This purpose-only secret authenticates challenges to the already running local cockpit.
    # It grants no browser control, model access or payment capability and is never returned to the UI.
    key=secrets.token_hex(32)
    grant=dict(schema=PROFILE,case_id=case['case_id'],installation=genesis['installation_id'],
               build=world.build.identity,operation=op['owner_operation_id'],review_id=review['review_id'],
               document_sha256=source['sha256'],goal=case['goal'],criterion=case['criterion'],
               limit=3,port=port,seat=seat,issued_at=int(time.time()),channel_commitment=g.digest(key.encode()),decision='OWNER_APPROVED_REVIEWED_ROLE_QUESTION')
    g.exclusive(world.workspace,reference(case['case_id'],'grant'),g.canonical(grant))
    world.advice_channel=(grant,key)
    case['authorized']=True
    return dict(field_grant=g.digest(g.canonical(grant)),channel_key=key)


def signature(key, data):
    return hmac.new(bytes.fromhex(key),g.canonical(data),hashlib.sha256).hexdigest()


def attest(world, msg):
    channel=getattr(world,'advice_channel',None)
    g.require(channel and type(msg) is dict and set(msg)=={'query','signature'},'field_advice_owner_required')
    grant,key=channel
    query=msg['query']
    g.require(type(query) is dict and set(query)=={'nonce','grant','stage','task','role'}
              and query['stage'] in ('intake','wire','reserve','send') and re.fullmatch('[a-f0-9]{64}',query['nonce'])
              and query['grant']==g.digest(g.canonical(grant)) and type(msg['signature']) is str
              and hmac.compare_digest(signature(key,query),msg['signature']),'field_advice_wrong_channel')
    case=world.advice
    g.require(case and case['case_id']==grant['case_id']
              and not (world.workspace/reference(case['case_id'],'revoked')).exists()
              and gate_time(grant) and current_seat(world,case)==grant['seat'],'field_advice_owner_or_room_changed')
    reply=dict(query=query,current=True)
    return dict(reply=reply,signature=signature(key,reply))


def active_case():
    held=_RUN.get()
    return held[1]['case_id'] if held else None


def ordinary_wire(project, sources):
    """Select the owner's ordinary workspace only outside all private game profiles."""
    from . import game_role_budget, green_quote, network15_bank_context, network16_context, wallet_model
    layout = pilot_layout.current(project)
    if not layout or not ordinary(layout):
        return False
    personal_product(layout, sources)
    g.require(layout.mode == 'RUNTIME', 'field_advice_wrong_installation')
    for name in (game_role_budget.SCOPE, green_quote.SCOPE, network15_bank_context.SCOPE,
                 network16_context.SCOPE, wallet_model.SCOPE):
        marker = project / name
        g.require(not marker.exists() and not marker.is_symlink(), 'field_advice_foreign_legacy_scope')
    if _RUN.get() is None:
        g.require(_ACTIVE_RUN is None, 'field_advice_wrong_execution_context')
        g.require(all(case_of(row['text'].encode()) is None for row in sources),
                  'field_advice_owner_required')
    return True


def wire_witness(grant, task, role, round_id, context_sha, schema_sha, body_sha):
    return dict(schema='green.field_owner_wire.v1', case_id=grant['case_id'],
                grant_sha256=g.digest(grant), document_sha256=grant['document_sha256'],
                task_id=task, role=role, round_id=round_id, context_sha256=context_sha,
                schema_sha256=schema_sha, body_sha256=body_sha)


def verify_wire(project, request, body, settings, binding, context):
    """Join the runtime-issued wire to the exact owner-approved task and input."""
    from . import network16_context
    run = _RUN.get()
    g.require(run is not None and ordinary_wire(project, context['sources']), 'field_advice_owner_required')
    held, grant, key, task = run
    seat = grant['seat']
    spec = context['task']
    g.require(project == held and task == _ACTIVE_RUN == binding['task_id'] == spec['task_id'] == context['task_id']
              and spec['topic'] == 'local_informational' and spec['supplied_candidate'] is None
              and spec['predecessor_task_id'] is None and not context['policy']['save_allowed']
              and len(context['sources']) == 1, 'field_advice_wire_task')
    source = context['sources'][0]['text']
    doc = case_of(source.encode())
    g.require(doc and doc['case_id'] == grant['case_id'] and
              (doc['facts']['role'], doc['facts']['world'], doc['facts']['installation']) ==
              (seat['role'], seat['world'], seat['seat_installation']) and
              g.digest(source.encode()) == grant['document_sha256'], 'field_advice_wrong_document')
    scope = dict(schema=network16_context.SCHEMA, participant=seat['role'], world=seat['world'],
                 goal=grant['goal'], criterion=grant['criterion'], source=source,
                 source_sha256=grant['document_sha256'])
    checked = network16_context.verify(body, request, scope, settings, g.canonical, json.loads,
                                       owned_participant=seat['role'])
    challenge(project, grant, key, 'wire', task, request.role)
    return wire_witness(grant, task, request.role, binding['round_id'], checked['context_sha256'],
                        checked['schema_sha256'], checked['wire_sha256'])


def gate_time(grant):
    return grant['issued_at']<=int(time.time())<grant['seat']['expires_at']


def challenge(project, grant, key, stage, task=None, role=None):
    raw=g.read(project,reference(grant['case_id'],'grant'))
    g.require(raw==g.canonical(grant) and gate_time(grant)
              and not (project/reference(grant['case_id'],'revoked')).exists(),'field_advice_grant_expired_or_revoked')
    g.require(g.digest(key.encode())==grant['channel_commitment'],'field_advice_wrong_channel')
    q=dict(nonce=secrets.token_hex(32),grant=g.digest(raw),stage=stage,task=task,role=role)
    remaining=min(ROOM_RPC_SECONDS, grant['seat']['expires_at']-time.time())
    g.require(remaining>0,'field_advice_grant_expired_or_revoked')
    conn=http.client.HTTPConnection('127.0.0.1',grant['port'],timeout=remaining)
    try:
        conn.request('POST','/field-advice-current',g.canonical(dict(query=q,signature=signature(key,q))),
                     {'Content-Type':'application/json'})
        res=conn.getresponse()
        g.require(res.status==200,'field_advice_owner_or_room_changed')
        got=json.loads(res.read(2049))
        reply=dict(query=q,current=True)
        g.require(gate_time(grant) and not (project/reference(grant['case_id'],'revoked')).exists()
                  and got['reply']==reply and hmac.compare_digest(signature(key,reply),got['signature']),
                  'field_advice_wrong_channel')
    except (OSError,http.client.HTTPException) as exc:
        raise ValueError('field_advice_local_cockpit_unavailable') from exc
    finally:
        conn.close()


def intake(project, review_id, operation, goal, profile, criterion, candidate, rows, approval):
    doc=reviewed([(r['path'],r['raw']) for r in rows])
    if not doc:
        g.require(approval=='send','field_advice_wrong_document')
        return None
    g.require(type(approval) is dict and set(approval)=={'field_grant','channel_key'},'field_advice_owner_required')
    layout=pilot_layout.current(project)
    g.require(layout and not _preference(layout) and ordinary(layout),'field_advice_wrong_installation')
    grant=json.loads(g.read(project,reference(doc['case_id'],'grant')))
    g.require(grant['schema']==PROFILE and grant['decision']=='OWNER_APPROVED_REVIEWED_ROLE_QUESTION'
              and grant['case_id']==doc['case_id'] and grant['limit']==3 and grant['review_id']==review_id
              and (grant['installation'],grant['build'],grant['operation'])==
                  (layout.installation_id,layout.build.identity,operation)
              and (grant['seat']['role'],grant['seat']['world'],grant['seat']['seat_installation'])==
                  (doc['facts']['role'],doc['facts']['world'],doc['facts']['installation'])
              and grant['document_sha256']==g.digest(rows[0]['raw']) and
              (goal,profile,criterion,candidate)==(grant['goal'],'explain',grant['criterion'],None),
              'field_advice_wrong_owner_or_document')
    g.require(approval['field_grant']==g.digest(grant),'field_advice_grant_changed')
    challenge(project,grant,approval['channel_key'],'intake')
    return grant,approval['channel_key']


@contextmanager
def executing(project, approval, task):
    global _ACTIVE_RUN
    g.require(_ACTIVE_RUN is None, 'field_advice_task_already_active')
    if approval is None:
        yield
        return
    grant,key=approval
    g.exclusive(project,reference(grant['case_id'],'task'),g.canonical(dict(task_id=task,grant=g.digest(g.canonical(grant)))))
    token=_RUN.set((project,grant,key,task))
    _ACTIVE_RUN=task
    try:
        yield
    finally:
        _RUN.reset(token)
        _ACTIVE_RUN=None


def boundary(project, stage, *, operation=None, binding=None, role=None, attempt=None):
    run=_RUN.get()
    if run is None:
        g.require(_ACTIVE_RUN is None, 'field_advice_wrong_execution_context')
        return
    held,grant,key,task=run
    g.require(project==held,'field_advice_wrong_installation')
    rows=[a for a in json.loads(g.read(project,g.LEDGER))['attempts'] if a['round_binding'] and a['round_binding']['task_id']==task]
    if stage=='reserve':
        g.require(len(rows)<3 and ROLES[len(rows)]==role and all(r['outcome']=='COMPLETED' for r in rows)
                  and operation['owner_operation_id']==grant['operation'] and binding['task_id']==task,
                  'field_advice_attempt_scope')
    else:
        g.require(rows and rows[-1]['attempt_id']==attempt and rows[-1]['outcome']=='PENDING'
                  and rows[-1]['owner_operation_id']==grant['operation'],'field_advice_dispatch_scope')
        role=rows[-1]['role']
    challenge(project,grant,key,stage,task,role)
    if stage=='send':
        g.exclusive(project,reference(grant['case_id'],'dispatch-'+role),
                    g.canonical(dict(attempt_id=attempt,task_id=task,scope_sha256=g.digest(g.canonical(grant)))))
