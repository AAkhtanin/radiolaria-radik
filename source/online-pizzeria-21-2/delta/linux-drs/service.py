"""One enrolled game directory. Only public menu descriptors enter this process."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import ssl
import struct
import sys
import tempfile
import time
import uuid
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PINS = (HERE/'service-inventory.json').read_bytes()
BUILD = hashlib.sha256(PINS).hexdigest()
for name, digest in json.loads(PINS).items():
    if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != digest:
        raise SystemExit('hosted_source_inventory_changed')
sys.path.insert(0,str(HERE))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from app import network08_identity as i
from app import hosted_drs as h
from hedgehog.external_drs import gate5_contracts_v01 as c
import directory_root as native
from hedgehog.external_drs.gate5_body_profile_v01 import ReviewedBodyProfileV01, COMMON_BODY_FIELDS
from hedgehog import local_drs_resolver as resolver
from hedgehog.drs import LocalDRS

def no_body(*args):
    raise ValueError('directory_cannot_consume_addressed_body')

def summary(pointer):
    c.require(pointer['safe_summary']=='Simulated game-menu reference; addressed terms require pizzeria release; no real payment authority.','directory_summary')

PROFILE=ReviewedBodyProfileV01('GreenGameMenuOfferV02',COMMON_BODY_FIELDS+('publisher','recipient','document_sha256','offer'),
    ('domain','currency','bank_root'),'accept_game_menu_offer',no_body,summary,no_body)

def pointer(descriptor,grant,now):
    policy=dict(peer_root=i.ROOTS['pizzeria'],peer_keys=grant['peers']['pizzeria']['public_keys'],
        source_record_ref='source:game_menu02:pizzeria_menu',source_policy_ref='policy:game_menu02:pizzeria',
        object_id='object:game_menu02:pizzeria_menu',endpoint='endpoint:gate5:A',domain='GREEN_GAME_MENU',
        schemas=[PROFILE.schema_id],currency='GAME_EUR',bank_root=i.ROOTS['bank'],max_source_age=2700,max_validity_horizon=2700)
    value=c.check_pointer(descriptor,policy,now,profile=PROFILE)
    c.check_route(value,policy)
    return value

def review(label,claim,grant):
    now=int(time.time())
    c.require(grant['issued']<=now<grant['until'],'directory_game_grant_expired')
    result=native.root_review(h.ROOT,'transaction:game_menu02:'+label,'candidate:game_menu02:'+c.sha(claim),
        'source:game_menu02:pizzeria_menu',dict(authenticated_sender=True,verified_metadata_only=True),
        claim,now,predicate='radik_game_menu02_current_context',window=(grant['issued'],grant['until']))
    c.require(result[2].decision=='ACCEPT','directory_root_refused')
    return result[2].decision_id

def recv(sock,version,kind):
    def exact(n):
        out=bytearray()
        while len(out)<n:
            part=sock.recv(n-len(out))
            if not part:raise EOFError('incomplete_frame')
            out.extend(part)
        return bytes(out)
    n=struct.unpack('!I',exact(4))[0]
    c.require(0<n<=c.WIRE_MAX,'directory_frame_length')
    raw=exact(n)
    msg=c.decode(raw)
    c.shape(msg,('version','kind','value'))
    c.require(raw==c.canonical(msg) and (msg['version'],msg['kind'])==(version,kind),'directory_frame_domain')
    return msg['value']

def send(sock,version,kind,purpose,value,key,scope):
    sig=key.sign(h.signed_bytes(purpose,scope,value)).hex()
    envelope=dict(value=value,service_signature=sig)
    raw=c.canonical(dict(version=version,kind=kind,value=envelope))
    sock.sendall(struct.pack('!I',len(raw))+raw)
    return envelope

def select_record(db,store,grant):
    row=db.execute('select p.descriptor,r.request,p.revision from publications p join receipts r on r.id=p.request_id order by p.revision desc limit 1').fetchone()
    if row is None:return None
    descriptor=c.decode(row[0])
    original=c.verify(c.decode(row[1]),grant['peers']['pizzeria']['public_keys'],'NETWORK08_DISCOVERY_REQUEST',grant['roster_sha256'])
    c.require(original['run_id']==grant['run_id'] and original['operation']=='PUBLISH' and original['value']=={'descriptor':descriptor},'directory_saved_publication_join')
    ptr=pointer(descriptor,grant,int(time.time()))
    c.require(ptr['source_revision']==row[2],'directory_saved_revision')
    rev=ptr['source_revision']
    # Rebuild this bounded one-record search index from the authenticated journal.
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        drs=LocalDRS(Path(tmp))
        resolver.write_semantic_record(drs,resolver.SemanticDRSRecordInput(record_id=ptr['pointer_id'],
            domain='GREEN_TCP_MENU_DISCOVERY',content=dict(kind='menu_pointer',revision=rev,descriptor=descriptor),semantic_keys=('pizzeria','menu')))
        result=resolver.resolve_semantic_candidates(drs,resolver.SemanticResolveQuery(query_id='query:portable_menu06:'+str(rev),
            domain='GREEN_TCP_MENU_DISCOVERY',semantic_terms=('pizzeria','menu'),content_filters=dict(kind='menu_pointer',revision=rev),
            require_root_review=True),layers=('work',))
        ids=[r.record_id for r in result.candidates]
        c.require(ids==[ptr['pointer_id']] and drs.read_record('work',ids[0])['content']['descriptor']==descriptor,'directory_resolver_join')
    return descriptor,dict(query_id=result.query_id,candidate_record_ids=ids,report_sha256=c.sha(native.plain(result)))

def time_for_signed_issue(issued_at, max_wait):
    """Return observed server time; a signed request may briefly await its issue instant."""
    wall = time.time()
    if wall < issued_at <= wall + max_wait:
        stop = time.monotonic() + max_wait
        while wall < issued_at:
            remaining = stop - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(issued_at - wall, remaining))
            wall = time.time()
    return int(wall)


def handle(sock,db,store,own,grant,key,*,clock_grace=0):
    fp=i.sha(sock.getpeercert(binary_form=True))
    role,=[r for r in ('customer','pizzeria') if grant['peers'][r]['tls_sha256']==fp]
    peer=grant['peers'][role]
    scope=grant['roster_sha256']
    envelope=recv(sock,'green.network08_hello.v01','HELLO')
    hello=c.verify(envelope,peer['public_keys'],'NETWORK08_SESSION_HELLO',scope)
    fields=('role','root','installation_id','instance','run_id','source_build','public_keys')
    c.hash_value(hello['nonce'])
    c.require(hello==dict(version='green.network08_session_hello.v01',nonce=hello['nonce'],**{f:peer[f] for f in fields}),'directory_client_hello')
    def current():
        c.require(i.read(store/'grant.json')==c.canonical(grant) and grant['issued']<=int(time.time())<grant['until'],'directory_grant_not_current')
    current()
    send(sock,'green.network08_hello.v01','HELLO_ACK','NETWORK08_SESSION_HELLO',
         dict(version=hello['version'],nonce=hello['nonce'],**{f:own[f] for f in fields}),key,scope)
    envelope=recv(sock,'green.network08_discovery.v01','REQUEST')
    req=c.verify(envelope,peer['public_keys'],'NETWORK08_DISCOVERY_REQUEST',scope)
    c.shape(req,('version','run_id','sender','recipient','operation','value','nonce','issued_at','deadline','request_id'))
    c.hash_value(req['nonce'])
    c.require(req['request_id']=='tcpdiscovery:'+c.sha({k:v for k,v in req.items() if k!='request_id'}) and
        (req['version'],req['run_id'],req['sender'],req['recipient'])==('green.network08_discovery_request.v01',own['run_id'],role,'drs')
        and type(req['issued_at'])==type(req['deadline'])==int and req['issued_at']<req['deadline']<=req['issued_at']+60,'directory_request_binding')
    now=time_for_signed_issue(req['issued_at'],clock_grace)
    c.require(req['issued_at']<=now<req['deadline'],'directory_request_not_current')
    current()
    with db:
        c.require(db.execute('select count(*) from seen').fetchone()[0]<4096,'portable_discovery_request_bound')
        db.execute('insert into seen values (?)',(req['request_id'],))
        if role=='pizzeria':
            c.require(req['operation']=='PUBLISH','directory_publication_role')
            c.shape(req['value'],('descriptor',))
            descriptor=req['value']['descriptor']
            ptr=pointer(descriptor,grant,now)
            last,=db.execute('select coalesce(max(revision),0) from publications').fetchone()
            c.require(ptr['source_revision']==last+1<=256,'directory_publication_sequence')
            review('tcp_publication',req['value'],grant)
            db.execute('insert into publications values(?,?,?)',(last+1,c.canonical(descriptor),req['request_id']))
            kind,value='ACK',dict(pointer_ref=ptr['pointer_id'])
        else:
            c.require(req['operation']=='DISCOVER' and req['value']=={'revision':'CURRENT'},'directory_current_only')
            found=select_record(db,store,grant)
            if found:
                descriptor,report=found
                decision=review('tcp_lookup',dict(request=req['request_id'],pointer=descriptor['value']['pointer_id']),grant)
                kind,value='FOUND',dict(descriptor=descriptor,resolver=report,discovery_root=h.ROOT,root_decision=decision)
            else:kind,value='NOT_FOUND',dict(revision='CURRENT',reason='NO_PUBLISHED_REFERENCE')
        current()
        result=dict(request_ref=req['request_id'],nonce=req['nonce'],recipient=role,run_id=own['run_id'],
                    kind=kind,value=value,server_instance=own['instance'])
        db.execute('insert into receipts values(?,?,?,?)',(req['request_id'],role,c.canonical(envelope),c.canonical(result)))
    current()
    send(sock,'green.network08_discovery.v01','RESPONSE','NETWORK08_DISCOVERY_RESPONSE',result,key,scope)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('init','enroll','serve','report','negative'))
    p.add_argument('--state',type=Path,default=Path('/state/world'))
    p.add_argument('--address',default='127.0.0.1');p.add_argument('--port',type=int,default=19443)
    p.add_argument('--field-end',type=int);p.add_argument('--build');p.add_argument('--sha256');p.add_argument('--offer',type=Path)
    a=p.parse_args();s=a.state.absolute()
    os.umask(0o077)
    if a.action=='init':
        world='portable:'+uuid.uuid4().hex
        host,port=h.address(dict(host=a.address,port=a.port))
        i.initialize(s,'drs',world,'127.0.0.1',port,SimpleNamespace(code_root=HERE,identity=BUILD))
        setup=json.loads(i.read(s/'owner_setup.json'));key=Ed25519PrivateKey.generate()
        i.save(s/'private/service.key',key.private_bytes_raw(),private=True,raw=True)
        own=dict(version=h.VERSION,role='drs',root=h.ROOT,installation_id=setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
            run_id=world,source_build=BUILD,endpoint=dict(host=host,port=port),public_keys=dict(service_ed25519=key.public_key().public_bytes_raw().hex()),
            tls_certificate_pem=i.read(s/'tls_certificate.pem').decode(),tls_sha256=setup['tls_sha256'])
        i.save(s/'PUBLIC.json',own);print(c.sha(own));return
    own=c.decode(i.read(s/'PUBLIC.json'))
    if a.action=='enroll':
        raw=a.offer.read_bytes()
        c.require(i.sha(raw)==a.sha256,'directory_owner_enrollment_pin')
        config=c.decode(raw)
        c.shape(config,('version','run_id','source_build','peers'));c.hash_value(a.build)
        versions={'green.network08_roster.v01':i.ROLES,'green.private_menu_roster.v01':('customer','drs','pizzeria')}
        roles=versions.get(config['version'],())
        c.require(roles and config['peers']['drs']==own and config['run_id']==own['run_id'] and
            config['source_build']==a.build and set(config['peers'])==set(roles),'directory_game_roster')
        for role in roles:
            peer=config['peers'][role]
            if role!='drs':i.public(peer,a.build)
            c.require(peer['role']==role and peer['run_id']==own['run_id'],'directory_scoped_peer')
        for field in ('installation_id','instance','tls_sha256'):
            c.require(len({v[field] for v in config['peers'].values()})==len(roles),'directory_duplicate_identity')
        now=int(time.time())
        end=now+2700 if a.field_end is None else a.field_end
        c.require(now<end<=now+7200,'bounded_directory_grant')
        grant=dict(issued=now,until=end,run_id=own['run_id'],service_build=BUILD,client_build=a.build,
                   roster_sha256=c.sha(config),peers={r:config['peers'][r] for r in ('pizzeria','customer')})
        i.save(s/'grant.json',grant);print(c.sha(grant));return
    grant=c.decode(i.read(s/'grant.json'))
    if a.action=='report':
        with sqlite3.connect((s/'directory.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            rows=[dict(request_ref=k,role=r,kind=c.decode(v)['kind'],value_sha256=c.sha(c.decode(v)),request_signed_sha256=i.sha(q))
                  for k,r,q,v in db.execute('select * from receipts order by rowid')]
        print(json.dumps(dict(world=own['run_id'],service_build=BUILD,client_build=grant['client_build'],tls=own['tls_sha256'],receipts=rows)));return
    if a.action=='negative':
        with sqlite3.connect((s/'directory.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            raw,=db.execute('select descriptor from publications order by revision desc limit 1').fetchone()
        d=c.decode(raw)
        wrong=dict(grant,peers=dict(grant['peers'],pizzeria=grant['peers']['customer']))
        cases=[]
        for label,g,clock in [('expired',grant,d['value']['time_envelope']['valid_to']),('wrong_publisher',wrong,int(time.time()))]:
            try:pointer(d,g,clock)
            except ValueError as e:cases.append([label,str(e)])
            else:raise AssertionError(label)
        print(json.dumps(cases));return
    with (s/'serve.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        key=Ed25519PrivateKey.from_private_bytes(i.read(s/'private/service.key',private=True))
        c.require(key.public_key().public_bytes_raw().hex()==own['public_keys']['service_ed25519'],'directory_signer_binding')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.verify_mode=ssl.CERT_REQUIRED;ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(str(s/'tls_certificate.pem'),str(s/'private/tls_key.pem'));ctx.load_verify_locations(cadata=''.join(v['tls_certificate_pem'] for v in grant['peers'].values()))
        with sqlite3.connect(s/'directory.sqlite') as db,socket.create_server(('0.0.0.0',own['endpoint']['port'])) as server:
            db.executescript('create table if not exists seen(id text primary key); create table if not exists publications(revision integer primary key, descriptor blob, request_id text unique not null); create table if not exists receipts(id text primary key,role text,request blob,response blob);')
            print('ENROLLED_DIRECTORY_READY',flush=True)
            while True:
                raw,_=server.accept()
                with raw:
                    raw.settimeout(60)
                    try:
                        with ctx.wrap_socket(raw,server_side=True) as sock:handle(sock,db,s,own,grant,key)
                    except (OSError,EOFError,ValueError,KeyError,TypeError,sqlite3.IntegrityError) as error:
                        print('REFUSED',type(error).__name__,flush=True)

if __name__=='__main__':main()
