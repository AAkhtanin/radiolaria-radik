"""Two closed informational products. No capability selection or provider implementation here."""
import base64
import re
from datetime import date
from . import public_documents as p, home_routing
from .contracts import digest

INTAKE='green.home.estimate_intake.v02'
SOURCE='green.home.estimate_wat.v01'
PROFILES=(INTAKE,SOURCE)
AUTHOR_GOAL='Propose one closed bounded WAT source for the supplied transformation. Return it as source, without markdown.'
HOW=dict(
    goal='Find the largest valid full box load, fill boxes to capacity and return the actual final positive load, including for exact multiples. Use only the given uniform material and fixed orientation.',
    arithmetic='All integers. Sheet area in square millimetres times density in grams per square metre. One square metre is 1000000 square millimetres. Add other material once per copy. Use exact tenths of milligrams (10000 per gram). No rounding, wrapping, trapping or signed overflow, including intermediates.',
    input='Every x in 1..8000 encodes a single (density,copies) in the stated ranges, inclusive. Densities are integral grams per square metre. Box gross includes tare once and may equal the limit. Stack along the last dimension.',
    output='Return a single encoded positive y in 1..8000. Use the stated output expression. Capacity is independent of the number actually ordered.',
    interface='ASCII WAT, one module, one unnamed function exported as transform, (param i32) (result i32), no other types or functions. Numeric local indices only. No names, comments generating metadata, imports, memory, tables, calls, globals, other exports or custom sections. Only type, function, export, code sections in order.',
    limits='At most 4096 bytes each for source and binary, 1024 fuel per input, at most 32 local groups and 64 i32 locals including parameter. Depth at most 64 including function. Use only empty or i32 block results.',
    operations='block loop if else end br br_if return unreachable nop drop select local.get local.set local.tee i32.const and i32 operations eqz eq ne lt_s lt_u gt_s gt_u le_s le_u ge_s ge_u clz ctz popcnt add sub mul div_s div_u rem_s rem_u and or xor shl shr_s shr_u rotl rotr')
NUMBERS=('copies','inside_pages','minimum_gsm','budget_minor')
WORDS=('size','binding','surface','destination','date','local_time','currency')
FLAGS=('supported','whole_shipment','inclusive_delivery','prior_approval')


def question(message):
    return dict(text=message,task='Extract only explicit buyer requirements. No decisions. For incomplete or conflicting requirements mark supported false. Use zero, false or empty strings for missing fields.',
                conventions='Local times use UTC+1. Use ISO YYYY-MM-DD and HH:MM, destination exactly as written without time or trailing punctuation. Use uppercase paper size and ISO currency, lowercase surface and binding (normalize hardback to hardcover).',
                measurements='Count copies, inside pages per copy, minimum gsm and total inclusive limit in integer currency cents. Prior approval means the buyer must authorize before spending.')


def request(job,identity,spec,grant):
    profile=INTAKE if 'text' in spec else SOURCE
    binding=p.digest(dict(owner=identity,parent=job['id'],revision=p.digest(job),permission=p.digest(grant)))
    row=dict(schema=profile,turn=job['turn'],binding=binding,specification=spec)
    return dict(row,work=p.digest(row))


def goal(req):
    return AUTHOR_GOAL if req['schema']==SOURCE else req['specification']['text']


def draft(req):
    body=p.raw(dict(schema=home_routing.VERSION,text=goal(req),turn_id=req['turn'],
                    current_attachment_count=0,author_work=req))
    p.require(len(body)<=16384,'estimate_task_size')
    return dict(goal=goal(req),profile='explain',criterion=home_routing.CRITERION+' Source '+digest(body),
                candidate=None,files=[dict(name='request.json',content=base64.b64encode(body).decode())])


def field(req):
    return 'wat_return' if req['schema']==SOURCE else 'estimate_return'


def schema(req,obj,enum):
    tag=enum([req['work']])
    if req['schema']==SOURCE:
        return obj(dict(work=tag,format=enum(['wat']),source=dict(type='string',minLength=1,maxLength=4096,pattern=r'\S')))
    integer=dict(type='integer',minimum=0,maximum=1000000000)
    fields={k:dict(type='string',maxLength=160) for k in WORDS}
    fields.update({k:dict(type='boolean') for k in FLAGS})
    return obj(dict(work=tag,**fields,**{k:integer for k in NUMBERS}))


def verify_shape(reply):
    p.shape(reply,' '.join(('work',)+NUMBERS+WORDS+FLAGS))
    p.require(all(type(reply[k]) is bool for k in FLAGS)
        and all(type(reply[k]) is str and len(reply[k])<=160 for k in WORDS)
        and all(type(reply[k]) is int and 0<=reply[k]<=1000000000 for k in NUMBERS),'estimate_product_type')


def interpret(reply,turn):
    """Validate an actual structured return. Never construct omitted facts from the message."""
    verify_shape(reply)
    stop=dict(choice='clarify')
    if not all(reply[k] for k in FLAGS):
        return stop
    try:
        day=date.fromisoformat(reply['date'])
    except ValueError:
        return stop
    address=reply['destination']
    clock=reply['local_time']
    text=turn['text']
    if (day.isoformat()!=reply['date'] or day.isoweekday()!=5 or clock!='18:00' or not address
            or [reply[k] for k in ('size','binding','surface','currency')]!=['A4','hardcover','matte','EUR']):
        return stop
    # The verifier recognizes a bounded family of explicit English statements.
    # Require one unambiguous witness for every numeric or destination field.
    def one(pattern,expected):
        return re.findall(pattern,text,re.I)==[str(expected)]
    cents=reply['budget_minor']
    if not (one(r'\b(\d+)\s+(?=A4\b|copies\b|albums\b)',reply['copies'])
            and one(r'\b(\d+)[ -]pages?\b',reply['inside_pages'])
            and one(r'\bat least\s+(\d+)\s*(?:gsm|g/m²)\b',reply['minimum_gsm'])
            and one(r'\bEUR\s*(\d+(?:\.\d{2})?)\s+including delivery\b',
                    f'{cents//100}.{cents%100:02d}' if cents%100 else cents//100)
            and one(r'\b(\d{4}-\d\d-\d\d)\b',day.isoformat()) and one(r'\b(\d\d:\d\d)\b',clock)
            and one(r'\bto\s+([^.;!?]+?)\s+by\b',address)
            and all(re.search(pattern,text,re.I) for pattern in (
                r'\bA4\b',r'\bhard(?:back|cover)\b',r'\bmatte\b',r'\bFriday\b',
                r'\b(?:all copies together|whole (?:order|run) together)\b',
                r'\bapproval before (?:spending|payment|paying)\b'))
            and not re.search(r'\b(?:not|never|instead|except|cancel|without)\b',text,re.I)):
        return stop
    request=dict(trim_mm=[210,297],binding=reply['binding'],surface=reply['surface'],delivery='whole',
                 weekday=day.isoweekday(),time=clock+':00',currency=reply['currency'],payment='prior_approval',
                 **{k:reply[k] for k in NUMBERS})
    return dict(choice='service_terms',message=p.digest(turn),date=day.isoformat(),address=address,request=request)
