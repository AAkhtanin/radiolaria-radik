"""One scoped TLS query using a distinct ephemeral visitor per invocation."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import secrets
import sys
import tempfile
from types import SimpleNamespace

inputs=Path('/inputs')
root=Path('/state')
code=root/'Radik Online Pizzeria/Mac_client/candidate'
def need(ok,error):
    if not ok:raise ValueError(error)
def raw(file):
    need(file.resolve()==file and file.is_file(),'input')
    return file.read_bytes()
def sha(f):
    return hashlib.sha256(raw(f)).hexdigest()
pin,signer,search=sys.argv[1:]
need(os.getuid()==10001 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'platform')
need(sha(inputs/'pins.json')==pin,'entry')
pins=json.loads(raw(inputs/'pins.json'))
need(pins['visit.py']==sha(Path(__file__)) and pins['guest.py']==sha(inputs/'guest.py'),'visitor_changed')
for k in ('BUILD.json','REVIEW.json','config/pilot_cli.py'):
    need(sha(code/k)==pins['candidate/'+k],'installed_origin')
def observe(name,args):
    if name in ('socket.connect','socket.getaddrinfo'):
        address=args[1] if name=='socket.connect' else args[:2]
        need(address[0]=='127.0.0.1','loopback')
    if name in ('socket.sendto','socket.bind','os.system','subprocess.Popen'):
        raise PermissionError(name)
sys.addaudithook(observe)
runtime=runpy.run_path(str(inputs/'guest.py'))
runtime['verify_runtime']()
entry=runpy.run_path(str(code/'config/pilot_cli.py'))
build=entry['admit_sources']()
libraries=runtime['verify_wheels'](entry,build,root)
from app import home_domain_wire as wire, public_documents as p, home_public_terms as terms
sources={}
for fn in (wire.offer,wire.question,p.verify,p.request,p.sign,p.ident.initialize,terms.search,terms.first_read):
    path=Path(fn.__code__.co_filename)
    digest=sha(path)
    need(sys.modules[fn.__module__].__file__==str(path) and pins['candidate/'+str(path.relative_to(code))]==digest,'callback')
    sources[fn.__module__+'.'+fn.__qualname__]=digest
directory=json.loads(raw(code.parent/'Training/Personal Green/Loopback Directory/PUBLIC.json'))
p.digest_format(signer)
words=p.words(search)
need(words and len(words)<=24 and directory['port']!=38461,'search')
_,span=p.request(directory,'DOMAIN_SEARCH',dict(terms=words))
matches=[row for row in terms.search(directory,words,span) if row['value']['endpoint']['signer']==signer]
evidence=dict(directory=directory,signer=signer,words=words,search=span,callbacks=sources,build=build.identity)
if not matches:
    print(p.raw(dict(evidence,status='REFUSED_NO_CURRENT_LISTING')).decode())
else:
    listing,=matches
    ad=p.advertisement(listing)
    need(ad['descriptor']['reserve'] is None,'read_only')
    with tempfile.TemporaryDirectory() as folder:
        store=Path(folder)/'visitor'
        ident=p.ident.initialize(store,'customer','portable:'+secrets.token_hex(16),'127.0.0.1',0,
                                 SimpleNamespace(code_root=code,identity=p.VERSION))
        # A visitor has no inbound endpoint. The public card's unused slot
        # is never contacted by a seller.
        visitor=dict(port=38462,certificate=p.certificate_for(store),signer=ident['tls_sha256'])
        ask=p.sign(store,wire.ASK,dict(case=secrets.token_hex(16),target=signer,listing=p.digest(listing),
                                      quantity=1,until=ad['until']))
        wire.question(visitor,ask,listing)
        result,receipt=p.request(ad['endpoint'],'DOMAIN_QUOTE',dict(card=visitor,request=ask),signed_refusals=True)
        if 'error' in result:
            print(p.raw(dict(evidence,status='DECLINED',receipt=receipt)).decode())
        else:
            verdict=terms.first_read(listing,visitor,ask,result,receipt['ended_ns']//10**9)
            print(p.raw(dict(evidence,status='PUBLIC_READ_ONLY',receipt=receipt,verdict=verdict,
                             offer=p.digest(result['offer']),listing=p.digest(listing))).decode())
