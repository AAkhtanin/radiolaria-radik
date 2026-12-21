"""Closed personal preference product. Only the active message enters the role envelope."""
import base64
from . import public_documents as p, home_routing
from .contracts import digest

INTAKE = 'green.home.loss_preference.v02'
MIXED = 'green.home.loss_preference.mixed.1'
DIRECT='green.comparison.direct.1'
TRIO='green.comparison.trio.1'
PAIRED=(DIRECT,TRIO)
PROFILES = (INTAKE, MIXED, *PAIRED)
ATTEST = 'green.home.confirmed_preference.v02'


OBJECTIVES=('E','J','CLARIFY','EQUAL','UNSURE','REFUSE','CONSTRAINT')
DEFINITIONS=dict(E='Minimize average loss only',
                 J='Minimize 75% average loss plus 25% of average loss within the worst tenth')


def question(text,menu=None):
    p.require(type(text) is str and text.strip() and len(text)<=512 and
              menu in (None,'comparison','definition'), 'message_required')
    current={None:None,'comparison':'Which priority matters more, a lower average or lower loss in the worst tenth?',
             'definition':'Which defined rule should apply to this batch?'}[menu]
    return dict(text=text,displayed_question=current,menu=menu,
        displayed_rules=DEFINITIONS if menu else None,
        task='Interpret only the current words. Copy work exactly. Quote verbatim the relevant span. '
             'No advice or action. Return E or J only for a clear rule or a unique reference to a displayed rule. '
             'A concern alone sets no weight. Do not infer an unspoken tradeoff.',
        **DEFINITIONS,
        CLARIFY='The choice is incomplete, ambiguous, conflicting or expresses a priority without choosing a rule.',
        EQUAL='Both priorities matter equally without a precise rule.',
        UNSURE='Cannot decide or does not know how to answer.',
        REFUSE='Declines to answer or asks to stop.',
        CONSTRAINT='Different requirement or unsupported request.')


def specification(home,prior,utterance):
    msg=home.turn(utterance)
    p.require(msg['owner']==home.setting('owner') and msg['conversation']==home.setting('conversation')
              and not msg['files'] and p.digest(msg)==utterance,'other_utterance')
    if utterance==prior['turn']:
        p.require(prior['state']=='WAITING_FOR_PERMISSION' and prior['draft'] and not prior.get('child')
                  and msg['status']=='HOME_MESSAGE' and msg['predecessor'] is None,'initial_only')
        return question(msg['text'])
    q=prior['pending']['present>owner']
    p.require(prior['state']=='WAITING_FOR_CLARIFICATION' and msg['status']=='CLARIFICATION_REPLY'
              and msg['predecessor']==prior['last_input'] and msg['observed_ns']>=prior['last_ns']
              and q['meaning']['definitions']==DEFINITIONS and all(x in q['text'] for x in DEFINITIONS.values())
              and q['case']==prior['id'] and q['revision']==prior['revision'],'not_current_question')
    return question(msg['text'],q['meaning']['menu'])


def request(job,identity,spec,grant,*,schema=INTAKE):
    binding=p.digest(dict(owner=identity,parent=job['id'],revision=p.digest(job),permission=p.digest(grant)))
    row=dict(schema=schema,turn=job['turn'],binding=binding,specification=spec)
    return dict(row,work=p.digest(row))


def goal(req):
    return req['specification']['text']


def draft(req):
    body=p.raw(dict(schema=home_routing.VERSION,text=goal(req),turn_id=req['turn'],
                    current_attachment_count=0,author_work=req))
    p.require(len(body)<=16384,'preference_task_size')
    return dict(goal=goal(req),profile='explain',criterion=home_routing.CRITERION+' Source '+digest(body),
                candidate=None,files=[dict(name='request.json',content=base64.b64encode(body).decode())])


def field(req):
    return 'preference_return'


def schema(req,obj,enum):
    return obj(dict(work=enum([req['work']]),objective=enum(list(OBJECTIVES)),
                    span=dict(type='string',minLength=1,maxLength=512,pattern=r'\S')))


def verify_shape(reply):
    p.require(type(reply) is dict,'missing_preference')
    p.shape(reply,'work objective span')
    p.digest_format(reply['work'])
    p.require(reply['objective'] in OBJECTIVES and type(reply['span']) is str and
              reply['span'].strip() and len(reply['span'])<=512,'clarify_preference')


def validate(req,reply):
    verify_shape(reply)
    p.require(req['work']==p.digest({k:v for k,v in req.items() if k!='work'})==reply['work'],
              'other_preference_work')
    text=goal(req)
    p.require(req['schema'] in PROFILES and req['specification']==question(text,req["specification"]["menu"]) and
              reply['span'] in text,'unsupported_preference_span')
    return reply['objective']


def confirm(req,reply,decision):
    """A semantic veto by the delegate can stop an interpretation but cannot supply a label."""
    objective=validate(req,reply)
    p.require(decision==dict(action='CONFIRM_FAITHFUL',work=req['work'],
              return_sha256=p.digest(reply)), 'clarification_required')
    return objective
