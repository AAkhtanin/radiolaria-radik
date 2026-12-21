"""Projection of a paired training reply. Full role context remains local."""
import json
from .contracts import canonical, digest, require
from . import preference_roles as pref

VERSION = 'green.preference.pair.1'
# Fixed disclosed question for this signed market only. Check every actual Home prompt.
PROMPT = 'For this purchase, which matters more, 0.50 lower average loss or 13 lower average loss within the worst ten cases in a hundred? Minimize average loss only. Or Minimize 75% average loss plus 25% of average loss within the worst tenth. Training cents, including each inquiry fee once. A plan preference alone sets no weight. You can choose an explicit rule, say equal, give another requirement, say unsure or decline. No purchase or inquiry will be sent.'



def source(material):
    if material.get('topic')!='local_informational' or len(material.get('sources',[]))!=1:
        return None
    try:
        msg=json.loads(material['sources'][0]['text'])
    except ValueError:
        return None
    req=msg.get('author_work') if isinstance(msg,dict) else None
    if not isinstance(req,dict) or req.get('schema') not in pref.PAIRED:
        return None
    from . import home_routing as home
    row=material['sources'][0]
    phrase=req['specification']['text']
    exact=dict(schema=home.VERSION,text=phrase,turn_id=req['turn'],current_attachment_count=0,author_work=req)
    task=material['task']
    require(set(req)=={'schema','turn','binding','specification','work'}
        and req['specification']==pref.question(phrase,'comparison')
        and req['work']==digest({k:v for k,v in req.items() if k!='work'})
        and row['text'].encode()==canonical(exact) and row['sha256']==digest(exact)
        and task['criterion']==home.CRITERION+' Source '+row['sha256']
        and task['goal']==phrase and task['profile']=='explain' and task['predecessor_task_id'] is None
        and material.get('source_successor') is None and not material['policy']['save_allowed'],
        'pair_source')
    for k in ('turn','binding','work'):
        pref.p.digest_format(req[k])
    return req


def project(material):
    from . import dynamic_roles as dynamic, home_claims
    role=material['role']
    req=source(material)
    require(req and material['version']==dict(orchestrator=dynamic.HOST_CONTEXT_VERSION,
        architect=home_claims.VERSION, critic=dynamic.HOST_CRITIC_CONTEXT_VERSION)[role],'pair_context')
    route='D' if req['schema']==pref.DIRECT else 'T'
    public=dict(schema=VERSION,route=route,role=role,display=PROMPT,question=req['specification'],reference=req['work'])
    if role=='architect':
        public['guidance']=material['predecessor']['orchestrator']['home_source']
    if role=='critic':
        candidate=material['candidate']
        reply=candidate[pref.field(req)]
        pref.validate(req,reply)
        require(material['work']['candidate_sha256']==digest(candidate) and
                material['work']['provider_calls']==material['work']['effects']==0,'pair_work')
        public['assessment']=dict(objective=reply['objective'],span=reply['span'])
    validate(public)
    return public


def validate(public):
    role=public['role']
    phrase=public['question']['text']
    require(type(phrase) is str and 1<=len(phrase)<=128 and phrase.isascii() and phrase.isprintable()
            and phrase==phrase.strip() and (public['route']=='T' or (public['route']=='D' and role=='orchestrator')),
            'pair_input')
    if role=='architect':
        require(public['guidance'] in ('personal','clarify','public_document'),'pair_guidance')
    require(role in ('orchestrator','architect','critic') and public['schema']==VERSION and public['display']==PROMPT
        and set(public)=={'schema','display','role','question','reference','route'}|({'guidance'} if role=='architect' else set())|({'assessment'} if role=='critic' else set())
        and public['question']==pref.question(phrase,'comparison'),'pair_fields')
    pref.p.digest_format(public['reference'])
    if role=='critic':
        v=public['assessment']
        require(set(v)=={'objective','span'} and v['objective'] in pref.OBJECTIVES and
                isinstance(v['span'],str) and v['span'].strip() and v['span'] in phrase,'pair_critic_fields')


def checked(context,body,settings):
    from . import dynamic_roles as dynamic, openai_plan_transport as transport
    role=json.loads(context)['role']
    shape=dynamic.closed_role_schema(role,context)
    required=transport.build_request_body(role=role,context=context,output_schema=shape,profile=settings)
    require(body==required and json.loads(body)['input'][0]['content'][0]['text'].encode()==
            canonical(project(json.loads(context))),'pair_wire_mismatch')
    return digest(body)


def local_context(body,descriptor,reader):
    public=json.loads(body['input'][0]['content'][0]['text'])
    if public.get('schema')!=VERSION:
        return public
    evidence=reader(descriptor['transport_ref'])
    encoded=evidence['private_pair_context']
    settings=dict(model=body['model'],effort=body['reasoning']['effort'],service_tier=body['service_tier'])
    require(digest(encoded.encode())==descriptor['context_sha256'] and body==evidence['request_body']
            and checked(encoded,canonical(body),settings)==evidence['wire']['body_sha256'],'pair_trace')
    return json.loads(encoded)
