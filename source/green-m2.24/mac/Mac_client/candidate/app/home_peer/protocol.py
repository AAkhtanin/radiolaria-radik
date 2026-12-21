"""Enrolled localhost peers and immutable, request-bound public document envelopes."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import re
import ssl
import time
from hedgehog.external_drs import gate5_contracts_v01 as gate

def insist(ok,code):
    if not ok:raise ValueError(code)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()

def read(path):
    insist(path.resolve(strict=True)==path,'owned_path')
    return json.loads(path.read_bytes())

def store(path,data):
    temp=path.with_name('.pending-'+secrets.token_hex(16))
    try:
        with temp.open('xb') as out:
            out.write(wire(data));out.flush();os.fsync(out.fileno())
        os.link(temp,path)
    finally:
        temp.unlink(missing_ok=True)

def context(folder,roster,server):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    if not server:ctx.check_hostname=False
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.verify_mode=ssl.CERT_REQUIRED
    ctx.load_verify_locations(cadata='\n'.join(p['certificate'] for p in roster['peers'].values()))
    ctx.load_cert_chain(folder/'tls.crt',folder/'tls.key')
    return ctx

def call(folder,roster,target,action,body):
    peer=roster['peers'][target]
    con=http.client.HTTPSConnection('127.0.0.1',peer['port'],timeout=max(1,roster['until']-time.time()),context=context(folder,roster,False))
    try:
        con.connect()
        insist(digest(con.sock.getpeercert(binary_form=True))==peer['tls_sha256'],'peer_tls_identity')
        con.request('POST','/'+action,wire(body),{'Content-Type':'application/json'})
        res=con.getresponse();raw=res.read(131073)
        insist(len(raw)<=131072,'transport_size')
        value=json.loads(raw)
        if res.status!=200:raise ValueError(value.get('error','remote_refusal'))
        return value
    finally:con.close()

def verify(roster,role,purpose,envelope):
    entry=roster['peers'][role]
    obj=gate.verify(envelope,entry['keys'],purpose,digest(wire(roster)))
    insist(envelope['commitment']['owner_root_id']==entry['root'],'issuer_identity')
    return obj

def request_current(r,roster):
    if r.get('schema')=='green.home.peer_question.v01':
        insist(set(r)=={'schema','id','case','message','question_sha256','quantity','contract','source','target','until'},
               'home_request_shape')
        insist(re.fullmatch('[a-f0-9]{64}',r['message']) and
               r['question_sha256']==digest(wire({'message':r['message'],'quantity':r['quantity'],'contract':r['contract']})),
               'home_question_binding')
    else:
        insist(set(r)=={'id','case','capture','window','revision','shift','question_sha256','quantity','contract','source','target','until'},
               'request_shape')
        insist(re.fullmatch('[a-f0-9]{64}',r['capture']),'request_capture')
    insist(re.fullmatch('[a-f0-9]{32}',r['id']) and all(re.fullmatch('[a-f0-9]{64}',r[k]) for k in ('case','question_sha256')),
           'request_binding')
    insist(r['contract']==roster['contract'] and r['source']==roster['peers']['station']['root'] and
           r['target']==roster['peers']['provider']['root'] and type(r['quantity']) is int and 1<=r['quantity']<=1440 and
           int(time.time())<r['until']<=roster['until'],'request_scope')

def accept(roster,signed_request,offer,*,historical=False):
    r=verify(roster,'station','CASE_QUESTION',signed_request)
    v=verify(roster,'provider','CASE_DOCUMENT',offer)
    insist(set(v)=={'request_digest','case','request_id','issued','until','document','document_sha256'} and
           (v['request_digest'],v['case'],v['request_id'])==(digest(wire(signed_request)),r['case'],r['id']),'offer_request_binding')
    d=v['document']
    insist(v['document_sha256']==digest(wire(d)) and isinstance(d['text'],str) and d['title'] and d['basis'] and
           all(re.fullmatch('[0-9a-f]{64}',x['sha256']) for x in d['basis']),'signed_document_binding')
    insist(v['issued']<=v['until']==r['until'],'offer_period')
    if not historical:
        request_current(r,roster);insist(v['issued']<=int(time.time())<v['until'],'offer_expired')
    return d

def verify_saved(roster,saved):
    doc=accept(roster,saved['request'],saved['offer'],historical=True)
    req=saved['request']['value']
    consumed=verify(roster,'station','CASE_CONSUMED',saved['consumption'])
    insist(consumed==dict(request=req['id'],document=digest(wire(doc)),offer=digest(wire(saved['offer'])),
        discovery=digest(wire(saved['discovery'])),case=req['case'],decision=saved['decision']),'saved_consumption_binding')
    discovery=verify(roster,'directory','DISCOVERED',saved['discovery'])
    p=verify(roster,'provider','CASE_LOCATOR',discovery['locator'])
    insist(discovery['query']==dict(contract=req['contract'],id=req['id']) and p['root']==req['target']
        and p['contract']==req['contract'] and p['package']==roster['package'],'saved_locator_binding')
    return doc
