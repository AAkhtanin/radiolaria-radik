"""Projection of a single Home reply. Full role context remains local."""
import json
from .contracts import canonical, digest, require
from . import preference_roles as pref

VERSION = 'green.preference.wire.1'
FIRST = 'Both goals are equally important.'


def source(material):
    if material.get('topic')!='local_informational' or len(material.get('sources',[]))!=1:
        return None
    try:
        msg=json.loads(material['sources'][0]['text'])
    except ValueError:
        return None
    req=msg.get('author_work') if isinstance(msg,dict) else None
    if not isinstance(req,dict) or req.get('schema')!=pref.MIXED:
        return None
    from . import home_routing as home
    row=material['sources'][0]
    exact=dict(schema=home.VERSION,text=FIRST,turn_id=req['turn'],current_attachment_count=0,author_work=req)
    task=material['task']
    require(set(req)=={'schema','turn','binding','specification','work'}
        and req['specification']==pref.question(FIRST,'comparison')
        and req['work']==digest({k:v for k,v in req.items() if k!='work'})
        and row['text'].encode()==canonical(exact) and row['sha256']==digest(exact)
        and task['criterion']==home.CRITERION+' Source '+row['sha256']
        and task['goal']==FIRST and task['profile']=='explain' and task['predecessor_task_id'] is None
        and material.get('source_successor') is None and not material['policy']['save_allowed'],
        'mixed_source')
    for k in ('turn','binding','work'):
        pref.p.digest_format(req[k])
    return req


def project(material):
    from . import dynamic_roles as dynamic, home_claims
    role=material['role']
    req=source(material)
    require(req and material['version']==dict(orchestrator=dynamic.HOST_CONTEXT_VERSION,
        architect=home_claims.VERSION, critic=dynamic.HOST_CRITIC_CONTEXT_VERSION)[role],'mixed_context')
    public=dict(schema=VERSION,role=role,question=req['specification'],reference=req['work'])
    if role=='critic':
        candidate=material['candidate']
        reply=candidate[pref.field(req)]
        pref.validate(req,reply)
        require(material['work']['candidate_sha256']==digest(candidate) and
                material['work']['provider_calls']==material['work']['effects']==0,'mixed_work')
        public['assessment']=dict(objective=reply['objective'],span=reply['span'])
    return public


def validate(public):
    role=public['role']
    require(role in ('orchestrator','architect','critic') and public['schema']==VERSION
        and set(public)=={'schema','role','question','reference'}|({'assessment'} if role=='critic' else set())
        and public['question']==pref.question(FIRST,'comparison'),'mixed_fields')
    pref.p.digest_format(public['reference'])
    if role=='critic':
        v=public['assessment']
        require(set(v)=={'objective','span'} and v['objective'] in pref.OBJECTIVES and
                isinstance(v['span'],str) and v['span'].strip() and v['span'] in FIRST,'mixed_critic_fields')


def checked(context,body,settings):
    from . import dynamic_roles as dynamic, openai_plan_transport as transport
    role=json.loads(context)['role']
    shape=dynamic.closed_role_schema(role,context)
    required=transport.build_request_body(role=role,context=context,output_schema=shape,profile=settings)
    require(body==required and json.loads(body)['input'][0]['content'][0]['text'].encode()==
            canonical(project(json.loads(context))),'mixed_wire_mismatch')
    return digest(body)


def local_context(body,descriptor,reader):
    public=json.loads(body['input'][0]['content'][0]['text'])
    from . import route_pair_wire as paired
    if public.get('schema')==paired.VERSION:
        return paired.local_context(body,descriptor,reader)
    if public.get('schema')!=VERSION:
        return public
    evidence=reader(descriptor['transport_ref'])
    encoded=evidence['private_mixed_context']
    settings=dict(model=body['model'],effort=body['reasoning']['effort'],service_tier=body['service_tier'])
    require(digest(encoded.encode())==descriptor['context_sha256'] and body==evidence['request_body']
            and checked(encoded,canonical(body),settings)==evidence['wire']['body_sha256'],'mixed_trace')
    return json.loads(encoded)
