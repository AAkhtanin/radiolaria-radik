"""A closed training profile inside the installation transaction. No AUTH or send capability."""
import json
import time

from config import pilot_genesis as g
from . import pilot_ledger as l, public_documents as p, preference_roles as pref, round_adapters as roles
from .public_documents import digest, require, shape

VERSION = 'green.operation.bridge.1'
SCOPE = 'LOCAL_INTERPRET_ONCE'
PREFIX = 'home.question.local.1.training.'
DIRECT = 'LOCAL_PREFERENCE_DIRECT_V01'
TRIO = 'LOCAL_PREFERENCE_TRIO_V01'


def registry(build):
    manifest, review = g.build_facts(build)
    pins = manifest['pins']
    table = roles.settings(pins)
    direct = dict(table['A'], symbol='direct', schema='green.local.direct.1',
                  source=pins['app/operation_bridge.py'])
    require(review.get('shared_account') == VERSION and
            review.get('local_rounds') == dict(version=roles.VERSION, settings=table, ceilings=[3,6])
            and review.get('direct_preference') == direct and review['r10_profile']=='questions'
            and review['execution_scope']=='home.question.local.1' and review['review_decision_sha256']
            and review['author']!=review['reviewer'] and review['model_or_effect_execution_allowed'] is False,
            'bridge_closed_profile')
    return dict(table, D=direct)


def capacity(classes, requested, maximum):
    """Reservations, including uncertain ones. This pure bound supplies no dispatch permission."""
    require(type(maximum) is int and 3<=maximum<=90 and type(classes) is list
            and all(x in ('LOCAL','EXTERNAL') for x in classes+[requested]), 'bridge_class')
    require(len(classes)<min(6,maximum), 'pilot_cumulative_budget_exhausted')
    require(classes.count('EXTERNAL')+int(requested=='EXTERNAL')<=3, 'bridge_external_exhausted')


def window(used, maximum, *, now, ends, receipt):
    require(type(now) is int and ends and all(type(t) is int and now<t for t in ends),'scope_expired')
    require(0<=used<=min(maximum,6) and (used<min(maximum,6) or receipt and used>0),
            'pilot_cumulative_budget_exhausted')
    return dict(dispatch=used<min(maximum,6), review=bool(receipt))


def initial(project):
    return g._initial_values(json.loads(g.read(project, g.INTENT)))[0]


def validate(project, selected, view, tasks):
    """Verify the full training stream. Keep ordinary station history separately empty."""
    from . import station_history_dispatch
    table = registry(selected['layout'].build)
    before = initial(project)
    policy = selected['policy']
    maximum = policy['max_cumulative_attempts']
    require(before[g.GENESIS]==selected['genesis'] and before[g.POLICY]==policy
            and maximum in (3,6) and before[g.TASKS]==tasks, 'bridge_unmixed_genesis')
    station_history_dispatch.validated(project, before[g.LEDGER], tasks, selected)
    settings = {digest(v):v for v in table.values()}
    l.validate_rows(view, genesis_ref=selected['genesis_ref'], installation_id=policy['installation_id'],
                    maximum=maximum, settings=settings, local_direct=digest(table['D']))
    previous = None
    scope = None
    completed = set()
    for ix,row in enumerate(view['attempts']):
        binding = row['round_binding']
        attribution = binding['normal_round_scope']
        shape(attribution,'mode local_profile local_intent card declaration')
        card = attribution['card']
        value = p.verify(card, PREFIX+'operation', attribution['declaration'])
        key = row['settings_sha256']
        direct = settings[key]==table['D']
        require(row['purpose']==SCOPE and row['usage']=='UNKNOWN' and
                attribution['mode']==(DIRECT if direct else TRIO) and
                binding['profile']=='explain' and binding['max_attempts']==(1 if direct else 3)
                and attribution['local_profile']==key==value['settings']
                and attribution['local_intent']==value['intent']
                and value['schema']==VERSION and value['genesis']==view['genesis_ref']
                and value['owner']['installation']==view['installation_id']
                and value['owner']['build']==selected['build_id']
                and value['signer']==card['signer']
                and value['binding']=={k:v for k,v in binding.items() if k!='normal_round_scope'}
                and value['operation']==row['owner_operation_id'] and value['opened']==ix-row['round_index']
                and policy['approved_at']<=row['started_at']<value['until']<=policy['expires_at'],
                'bridge_original_profile')
        if row['round_index']==0:
            require((scope is None and settings[key]!=table['B']) or (scope is not None and not direct and
                    scope['settings']==digest(table['A'])), 'bridge_sequence')
            require(value['operation'] not in completed and value['prior']==row['previous_attempt_sha256']
                    and (scope is None and value['number']==1 and value['consumed'] is None or
                         scope is not None and value['number']==2 and l.is_hash(value['consumed'])
                         and all(value[k]==scope[k] for k in ('owner','case','signer'))
                         and value['question']!=scope['question'] and value['input']!=scope['input']
                         and previous is not None and previous['reply'] is not None),
                    'bridge_operation_continuity')
            previous = None
            completed.add(value['operation'])
            scope = value
        require(scope==value, 'bridge_scope_change')
        packet = material(scope, row['role'], row['attempt_id'], previous)
        require(digest(packet)==row['context_sha256'], 'bridge_original_context')
        if row['outcome']=='COMPLETED':
            telemetry = row['telemetry']
            signed = telemetry['delivery']
            require(telemetry==dict(terminal_observed=True,receipt=digest(signed),delivery=signed),
                    'bridge_delivery_link')
            previous = p.verify(card,PREFIX+'result',signed)
            verify(packet,settings[key],previous)
        else:
            require(row['outcome']=='PENDING' or row['outcome']=='UNKNOWN' and
                    row['telemetry']==dict(terminal_observed=False),'bridge_unresolved')
    return view


def material(v, role, attempt, previous):
    return dict(case=v['case'],revision=v['revision'],version=v['number'],question=v['question'],input=v['input'],
                operation=v['operation'],round=v['binding']['round_id'],task=v['binding']['task_id'],role=role,
                attempt=attempt,settings=v['settings'],request=v['request'],previous=previous)


def reserve(project, view, local, role, context, purpose):
    """Only called inside the locked pre/post transaction on admitted synthetic installations."""
    from . import budget, pilot_state
    selected = pilot_state.basis(project,require_current=True)
    table = registry(selected['layout'].build)
    maximum = selected['policy']['max_cumulative_attempts']
    packet, binding = local['packet'], local['binding']
    setting = table[local['executor']]
    key = digest(setting)
    rows = view['attempts']
    require(view==local['account'] and purpose==SCOPE and context==digest(packet) and
            key==packet['settings'] and packet['role']==role, 'bridge_locked_origin')
    scope = binding['normal_round_scope']['declaration']['value']
    require(int(time.time())<scope['until'], 'scope_expired')
    capacity(['LOCAL']*len(rows),'LOCAL',maximum)
    n = l.reservation_limits(view,cumulative_limit=maximum,session_operation_id=packet['operation'],
            session_counted=scope['opened'],role=role,binding=binding,
            session_limit=selected['policy']['max_session_attempts'])
    fields = dict(owner_operation_id=packet['operation'],run_id=packet['operation'].replace('-','')[:12],
                  round_binding=binding,round_index=n,settings_sha256=key,
                  previous_attempt_sha256=l.digest(rows[-1]) if rows else None)
    return budget.append_reserved(view,packet['attempt'],role,context,purpose,setting,None,fields)


def direct(spec):
    """One offline decision. No downstream critic or invented response."""
    span = spec['text']
    lower = span.lower()
    if any(w in lower.split() for w in ('not','never','except','unless')):
        return dict(objective='CLARIFY',span=span)
    words = [('equally important','EQUAL'),('average loss only','E'),
             ('worst tenth rule','J'),('decline to answer','REFUSE')]
    hits = [v for k,v in words if k in lower]
    return dict(objective=hits[0] if len(hits)==1 else 'CLARIFY',span=span)


def dispatch(packet, setting):
    if setting['symbol']!='direct':
        return roles.dispatch(packet,setting)
    require(packet['role']=='orchestrator' and packet['previous'] is None and
            digest(setting)==packet['settings'],'direct_scope')
    req = packet['request']
    proposal = direct(req['specification'])
    reply = dict(proposal,work=req['work'])
    pref.validate(req,reply)
    return dict(attempt=packet['attempt'],operation=packet['operation'],round=packet['round'],
                role=packet['role'],settings=packet['settings'],source=setting['source'],symbol='direct',
                context=digest(packet),proposal=proposal,reply=reply)


def verify(packet, setting, result):
    if setting['symbol']!='direct':
        return roles.verify(packet,setting,result)
    require(packet['role']=='orchestrator' and packet['previous'] is None and
            result==dict(attempt=packet['attempt'],operation=packet['operation'],round=packet['round'],
            role=packet['role'],settings=digest(setting),source=setting['source'],symbol='direct',
            context=digest(packet),proposal=result['proposal'],
            reply=dict(result['proposal'],work=packet['request']['work'])), 'foreign_direct_return')
    pref.validate(packet['request'],result['reply'])


def body(packet):
    """Dry projection only. Does not construct a PlanAuth, challenge, headers or a client."""
    from . import openai_plan_transport as wire
    req = packet['request']
    spec = req['specification']
    require(spec==pref.question(spec['text'],spec['menu']) and packet['role'] in roles.ROLES,
            'bridge_projection_spec')
    context = dict(role=packet['role'],work=req['work'],question=spec)
    require((packet['previous'] is None)==(packet['role']=='orchestrator'),'bridge_projection_prior')
    if packet['previous'] is not None:
        proposed = packet['previous']['proposal']
        if packet['role']=='architect':
            shape(proposed,'method interval')
            require(proposed['method']=='phrase' and len(proposed['interval'])==2 and
                    all(type(x) is int and 0<=x<=len(spec['text']) for x in proposed['interval']),
                    'bridge_projection_prior')
        else:
            shape(proposed,'objective span')
            pref.validate(req,dict(proposed,work=req['work']))
        context.update(prior=proposed)
    schema = pref.schema(req,lambda x:dict(type='object',properties=x,required=list(x),
                              additionalProperties=False),lambda x:dict(type='string',enum=x))
    entity = wire._request_entity(wire.canonical(context).decode(),wire._request_profile())
    entity['instructions'] = wire._generic_instructions(packet['role'],schema)
    return wire.canonical(entity)


def check_body(packet, candidate):
    from . import openai_plan_transport as wire
    result = wire.validate_final_request(method='POST',host=wire.HOST,path=wire.RESPONSES_PATH,body=candidate)
    require(candidate==body(packet),'bridge_projection_fields')
    return result
