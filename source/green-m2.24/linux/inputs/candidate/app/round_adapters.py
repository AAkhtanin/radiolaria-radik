"""Two closed local proposal implementations. No provider or business authority."""
import re
from . import preference_roles as pref
from .public_documents import digest, require, shape

ROLES=('orchestrator','architect','critic')
VERSION='green.local.preference.1'


def phrase(role, spec, previous):
    """Locate the smallest explicit decision phrase with its original offset."""
    text=spec['text']
    matches=[]
    for words,choice in [('equally important','EQUAL'),('average loss only','E'),('worst tenth rule','J')]:
        for m in re.finditer(r'\b'+re.escape(words)+r'\b',text,re.I):
            matches.append((choice,m.start(),m.end()))
    require(len(matches)==1,'local_ambiguous_phrase')
    choice,start,end=matches[0]
    marker=dict(method='phrase',interval=[start,end])
    if role=='orchestrator':
        return marker
    if role=='architect':
        require(previous==marker,'phrase_origin')
        return dict(objective=choice,span=text[start:end])
    require(previous==dict(objective=choice,span=text[start:end]),'phrase_check')
    return previous


def tokens(role, spec, previous):
    """Parse a whole controlled utterance against a sequence grammar."""
    units=re.findall('[A-Za-z]+',spec['text'].lower())
    require(' '.join(units)==spec['text'].lower().rstrip('.'),'local_token_shape')
    marker=dict(method='tokens',tokens=units)
    if role=='orchestrator':
        return marker
    match units:
        case ['both','goals','are','equally','important']: choice='EQUAL'
        case ['minimize','average','loss','only']: choice='E'
        case ['use','the','worst','tenth','rule']: choice='J'
        case _:raise ValueError('local_token_grammar')
    value=dict(objective=choice,span=spec['text'])
    require(previous==(marker if role=='architect' else value),'token_origin')
    return value


def settings(pins):
    return {k:dict(model='local-'+fn.__name__,effort='bounded',schema=VERSION,
                   symbol=fn.__name__,source=pins['app/round_adapters.py']) for k,fn in [('A',phrase),('B',tokens)]}


def dispatch(packet, setting):
    req,role=packet['request'],packet['role']
    require(setting['schema']==VERSION and packet['settings']==digest(setting)
            and role in ROLES,'local_adapter_binding')
    fn={'phrase':phrase,'tokens':tokens}[setting['symbol']]
    prior=packet['previous']
    proposal=fn(role,req['specification'],None if prior is None else prior['proposal'])
    reply=None
    if role=='critic':
        reply=dict(proposal,work=req['work'])
        pref.validate(req,reply)
    return dict(attempt=packet['attempt'],operation=packet['operation'],round=packet['round'],
        role=role,settings=packet['settings'],source=setting['source'],symbol=fn.__name__,
        context=digest(packet),proposal=proposal,reply=reply)


def verify(packet, setting, result):
    shape(result,'attempt operation round role settings source symbol context proposal reply')
    require(all(result[k]==packet[k] for k in ('round','attempt','operation','role','settings'))
            and result['context']==digest(packet) and result['source']==setting['source']
            and result['symbol']==setting['symbol'],'foreign_round_return')
    v=result['proposal']
    req=packet['request']
    if result['role']=='orchestrator':
        require(result['reply'] is None and v['method']==setting['symbol'],'route_result')
    else:
        value=dict(v,work=req['work'])
        pref.validate(req,value)
        require(result['reply'] is None if result['role']=='architect' else
            value==result['reply'] and v==packet['previous']['proposal'],'proposal_chain')
