"""Compare independently admitted public parameters. Cannot issue authority.
Use after native service/identity/grant verification, never to replace those.
"""
from .pb47_exchange import PROFILE,PIN,policy
from . import pb47 as p
import re,time
OPS=['QUOTE_REQUEST','QUOTE','HOLD_ONE_SLOT','READ_ORIGINAL','SLOT_HELD']
def check(doc,now=None):
    if now is None:now=int(time.time())
    fields={'protocol','service','exchange','pin','run','buyer','seller','scope','policy','directory_id','route_id','allowed','start_utc','until_utc','read_until_utc'}
    p.need(type(doc) is dict and set(doc)==fields,'public contract fields')
    p.need(doc['protocol']==p.V and doc['service']==p.SERVICE and doc['exchange']==PROFILE and
           doc['pin']==PIN and doc['allowed']==OPS,'incompatible version or permissions')
    for k in ('buyer','seller','scope','directory_id','route_id'):
        v=doc[k];p.need(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) and len(set(v))>1,'public digest: '+k)
    p.need(len({doc[k] for k in ('buyer','seller','scope','directory_id','route_id')})==5,'distinct bindings')
    p.check_id(doc['run'])
    p.need(not doc['run'].startswith(('offline-','test-')) and doc['policy']==policy(doc['run']),'training policy')
    a,b,c=doc['start_utc'],doc['until_utc'],doc['read_until_utc']
    p.need(all(type(x) is int for x in (a,b,c,now)) and 0<a<b<=c,'windows')
    return {'phase':'BEFORE' if now<a else 'NEW' if now<b else 'READ_ONLY' if now<c else 'EXPIRED',
            'comparison_sha256':p.ref(doc),'native_authority_checked_here':False}
