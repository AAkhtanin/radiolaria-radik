"""One enrolled domain peer, directory, or local case connector. Loopback only."""
import datetime
import hashlib
import http.client
import http.server
import json
import os
from pathlib import Path
import secrets
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid

GREEN, FOLDER, ROLE=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3]
SRC=Path(__file__).resolve().parent
NATIVE=GREEN/'review/stage08_full_minimal_stand_passage/v01/native_runtime'
SITE=GREEN/'.venv-pilot/lib/python3.14/site-packages'
def admitted_entry():
    # The launching Green supplies its admitted BUILD identity to each fresh peer.
    build_raw=(GREEN/'BUILD.json').read_bytes()
    if hashlib.sha256(build_raw).hexdigest()!=sys.argv[4]:raise ValueError('peer_build_identity')
    pins=json.loads(build_raw)['pins']
    for logical in ('config/pilot_cli.py','app/home_peer/service.py','app/home_peer/native_entry.py'):
        path=GREEN/logical
        if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!=pins[logical]:
            raise ValueError('peer_source_pin')
    cli=GREEN/'config/pilot_cli.py'
    body=cli.read_bytes()
    if hashlib.sha256(body).hexdigest()!=pins['config/pilot_cli.py']:raise ValueError('peer_bootstrap_changed')
    ns=dict(__name__='peer_bootstrap',__file__=str(cli))
    exec(compile(body,str(cli),'exec'),ns)
    return ns
bootstrap=admitted_entry()
build=bootstrap['admit_sources']()
bootstrap['enter_environment'](build)
from config.menu_cli import install_native
install_native(build)
from app.home_peer.protocol import verify_saved,accept,call,context,digest,gate,insist,read,request_current,store,verify,wire
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID,NameOID
from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver
from app.native_authority import root_plain, root_review
from app.home_peer_manager import PINNED_ENTRY,validate_roster,CONTRACT as LAB_CONTRACT,PACKAGE as LAB_PACKAGE
from app import supplier_peer_contract as stock
from app.home_peer import pair
from app.supplier_peer_proof import OUTCOME,REFUSALS,verify_outcome

CONTRACT=sys.argv[7] if len(sys.argv)>7 else LAB_CONTRACT
insist(CONTRACT in (LAB_CONTRACT, stock.CONTRACT),'peer_contract')
IS_STOCK = CONTRACT == stock.CONTRACT

def loopback_only(event,args):
    if event in ('socket.connect','socket.bind'):
        address=args[1]
        insist(isinstance(address,tuple) and address[0]=='127.0.0.1','peer_loopback_only')
    if event=='socket.getaddrinfo':insist(args[0]=='127.0.0.1','peer_no_remote_name')
sys.addaudithook(loopback_only)

def identity(port):
    ident=uuid.uuid4().hex
    root='root:green:'+ROLE+':'+ident
    cap=gate.crypto.generate_root_signer_capability_v01(root_id=root)
    keys=gate.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,ident)])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
          .not_valid_after(now+datetime.timedelta(days=1)).add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH,ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
          .sign(key,hashes.SHA256()))
    (FOLDER/'tls.key').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    pem=cert.public_bytes(serialization.Encoding.PEM)
    (FOLDER/'tls.crt').write_bytes(pem)
    genesis=read(FOLDER.parent/'state/pilot_genesis.json') if ROLE!='directory' else None
    public=dict(installation=genesis['installation_id'] if genesis else ident,root=root,port=port,keys=gate.crypto.trusted_root_key_set_to_plain_dict_v01(keys),
                certificate=pem.decode(),tls_sha256=digest(cert.public_bytes(serialization.Encoding.DER)))
    store(FOLDER/'public.json',public)
    return cap,keys

def sign(purpose,value):
    return gate.sign(cap,keys,purpose,value,digest(wire(roster)))

def decision(subject,value,*,witness=None):
    d=root_review('document:'+digest(wire(value)),value,{'request_and_document_verified':True},
        int(time.time()),transaction_id='transaction:'+digest(wire(value)),owning_root_id=cap.root_id,
        predicate=subject,subject='informational_document')
    insist(d[2].decision=='ACCEPT' and not d[2].permission_created,'root_refused')
    if witness is not None:
        store(witness,root_plain(d))
    return d[2].decision_id

def pointer(v):
    p=verify(roster,'provider','CASE_LOCATOR',v)
    insist(p==dict(contract=roster['contract'],root=roster['peers']['provider']['root'],port=roster['peers']['provider']['port'],
                   until=roster['until'],package=roster['package']),'locator_binding')
    insist(int(time.time())<p['until'],'expired_locator')
    return p

def current_policy():
    policy=read(FOLDER/'policy.json')
    insist(digest(wire(policy))==sys.argv[6],'peer_owner_decision_changed')
    return policy

def compute_document(request,run):
    store(run/'input.json',request)
    package=FOLDER.parent/('domain-supplier' if IS_STOCK else 'domain-provider')/'package'
    tmp=run/'scratch';tmp.mkdir()
    # The guest inherits a no-network Seatbelt and can write only inside its own request.
    project=FOLDER.parent
    read_trees=[str(GREEN),str(package.parent),str(run),str(project/'review/pilot_installation'),
                '/System','/usr/lib','/usr/share','/private/var/db/timezone','/dev']
    read_files=[str(project/n) for n in ('pilot_setup_intent.json','state/pilot_genesis.json',
        'state/pilot_genesis_committed.json','state/pilot_owner_policy.json','state/pilot_installation_index.json')]
    filters=['(subpath '+json.dumps(path)+')' for path in read_trees]
    filters+=['(literal '+json.dumps(path)+')' for path in read_files]
    sandbox_profile=('(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read-data)'
        '(allow file-read-data (vnode-type DIRECTORY) '+' '.join(filters)+')'
        '(allow file-write* (subpath '+json.dumps(str(run))+'))')
    env=dict(PATH='/usr/bin:/bin',HOME=str(run),TMPDIR=str(tmp),PYTHONDONTWRITEBYTECODE='1',LANG='C',
             PYTHONNOUSERSITE='1',PYTHONPATH=os.pathsep.join(map(str,(NATIVE,SITE,GREEN))))
    cmd=['/usr/bin/sandbox-exec','-p',sandbox_profile,str(GREEN/'.venv-pilot/bin/python'),'-I','-S','-B',
         '-c',PINNED_ENTRY,str(SRC/'native_entry.py'),json.loads(build.manifest_bytes)['pins']['app/home_peer/native_entry.py'],
         str(GREEN),str(package),str(run),roster['package'],cap.root_id,build.identity]
    with (run/'worker.stderr').open('xb') as err:
        subprocess.run(cmd,cwd=run,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=err,check=True)
    computed=read(run/'output.json')
    doc=computed['document']
    for basis,logical in zip(doc['basis'],read(package/'manifest.json')['initial_documents'],strict=True):
        insist(digest((package.parent/'current'/logical).read_bytes())==basis['sha256'],'source_changed_before_sign')
        name='basis-'+basis['sha256']+'.json'
        content=(package.parent/'current'/logical).read_bytes()
        insist(digest(content)==basis['sha256'],'retained_source_binding')
        (run/name).write_bytes(content)
    return doc

release_lock=threading.RLock()
release_revoked=False


def require_release(policy):
    insist(not release_revoked and not (FOLDER/'release-revocation.json').exists(),'peer_read_not_allowed')
    if 'pair' in policy:
        pair.status(policy,roster,sys.argv[4])
    else:
        insist(policy['release'],'peer_read_not_allowed')


def revoke_release(policy,body):
    global release_revoked
    insist(body=={'policy_sha256':digest(wire(policy))} and (policy['release'] or 'pair' in policy),'supplier_release_binding')
    with release_lock:
        path=FOLDER/'release-revocation.json'
        if not release_revoked:
            record=dict(policy_sha256=body['policy_sha256'],epoch=policy['epoch'],
                        root=cap.root_id,revoked_ns=time.time_ns())
            store(path,record)
            release_revoked=True
        if 'pair' in policy and not (FOLDER/'signed-revocation.json').exists():
            store(FOLDER/'signed-revocation.json',sign('PAIR_REVOKED',read(path)))
        return read(path)


def pair_check(policy,grant,question=None):
    require_release(policy)
    intent=read(FOLDER/'pair-request.json')
    insist(question is None or intent==question,'pair_other_request')
    observed=verify(roster,'provider','PAIR_STATUS',read(FOLDER/'pair-status.json'))
    insist(observed['request']==digest(wire(intent)),'pair_status_binding')
    return pair.authorize(policy,roster,sys.argv[4],intent,grant)


def issue_stock(policy,grant=None):
    require_release(policy)
    path=FOLDER/'issued-delivery.json'
    if 'pair' in policy:
        insist(grant is not None,'pair_status_only')
        pair_check(policy,grant)
        saved=FOLDER/'pair-issue.json'
        if saved.exists():
            insist(read(saved)==grant,'pair_issue_conflict')
        else:
            insist(not path.exists(),'pair_issue_missing')
            store(saved,grant)
    else:
        insist(grant is None,'pair_profile_required')
    independent='implementation' in roster
    if independent:
        from app import supplier_package, supplier_package_store
        insist(policy.get('implementation')==roster['implementation'],'supplier_provider_package_changed')
        archive=supplier_package_store.serving_archive(policy['package_store'],roster['peers']['provider']['installation'],policy)
    if path.exists():
        issued=read(path)
        stock.delivery_value(roster,verify(roster,'provider','STOCK_DELIVERY',issued))
        return issued
    origin=stock.address(roster)
    request=dict(**origin,id=origin['delivery_id'][:32],quantity=2,until=min(policy['until'],roster['until']))
    run=FOLDER/('issue-'+uuid.uuid4().hex);run.mkdir(mode=0o700)
    if independent:
        info=roster['implementation']
        answer=supplier_package.evaluate(archive,info['package'],info['archive_sha256'],quantity=request['quantity'])
        material=stock.delivery_material(roster)
        insist(answer==dict(quantity=request['quantity'],basis_sha256=info['basis_sha256'],handler_sha256=info['handler_sha256'],
                            package=info['package'],archive_sha256=info['archive_sha256']), 'supplier_handler_result_binding')
        evidence=dict(request=request,evaluation=answer,policy_sha256=digest(wire(policy)),
                      admission_sha256=policy['admission_sha256'],enrollment_sha256=digest(wire(roster)))
        if grant is not None:
            evidence.update(authorization=pair_check(policy,grant),agreement_sha256=digest(wire(grant)))
        value=dict(**origin,schema='green.stock.delivery.v01',ingredient='mushrooms',unit='portion',
                   quantity=answer['quantity'],**material,issue_decision=decision('issue_addressed_stock_delivery',evidence,witness=run/'root-review.json'))
        stock.delivery_value(roster,value)
        store(run/'input.json',request)
        store(run/'output.json',dict(delivery=value,evidence=evidence))
        insist(archive==supplier_package_store.serving_archive(policy['package_store'],
               roster['peers']['provider']['installation'],policy),'supplier_package_changed_before_sign')
    else:
        doc=compute_document(request,run)
        value=stock.delivery_value(roster,doc['delivery'])
    insist(not (FOLDER/'stop.request').exists() and current_policy()==policy and int(time.time())<request['until'],
           'peer_policy_changed')
    with release_lock:
        require_release(policy)
        insist(not (FOLDER/'stop.request').exists() and int(time.time())<request['until'],'peer_policy_changed')
        if grant is not None:
            pair_check(policy,grant)
        issued=sign('STOCK_DELIVERY',value)
        store(path,issued)
        return issued

def existing_stock_document():
    path=FOLDER/'issued-delivery.json'
    insist(path.is_file(),'supplier_delivery_not_issued')
    original=read(path)
    v=stock.delivery_value(roster,verify(roster,'provider','STOCK_DELIVERY',original))
    return dict(title='Mushroom delivery',text='Two portions of mushrooms for the enrolled kitchen.',
                basis=[dict(name='Supplier portion catalogue',sha256=v['basis_sha256'])],delivery=original)

def provider(action,body,caller):
    insist(not (FOLDER/'stop.request').exists(),'peer_stopped')
    policy=current_policy()
    insist(int(time.time())<min(policy['until'],roster['until']),'peer_policy_expired')
    if IS_STOCK and action=='revoke-release' and caller=='local':
        return revoke_release(policy,body)
    if IS_STOCK and action=='withdraw' and caller=='local':
        insist(body=={},'withdraw_scope')
        target=dict(locator=digest(wire(sign('CASE_LOCATOR',dict(contract=roster['contract'],root=cap.root_id,
            port=roster['peers']['provider']['port'],until=roster['until'],package=roster['package'])))))
        result=call(FOLDER,roster,'directory','withdraw',sign('LOCATOR_WITHDRAW_V1',target))
        insist(verify(roster,'directory','WITHDRAWN_V1',result)==target,'locator_withdraw_ack')
        return result
    if IS_STOCK and action=='issue' and caller=='local':
        insist(body=={},'supplier_issue_input')
        return issue_stock(policy)
    if IS_STOCK and action=='issue-pair' and caller=='local':
        with release_lock:
            return issue_stock(policy,body)
    if action=='publish' and caller=='local':
        if 'pair' in policy:
            require_release(policy)
        insist(policy['list'],'peer_listing_not_allowed')
        v=sign('CASE_LOCATOR',dict(contract=roster['contract'],root=cap.root_id,port=roster['peers']['provider']['port'],
            until=roster['until'],package=roster['package']))
        result=call(FOLDER,roster,'directory','publish',v)
        ack=verify(roster,'directory','PUBLISHED',result)
        insist(ack=={'locator':'locator:'+digest(wire(v))},'publication_ack_binding')
        store(FOLDER/'published.json',result)
        return result
    insist(action=='document' and caller=='station','provider_scope')
    request=verify(roster,'station','CASE_QUESTION',body)
    request_current(request,roster)
    run=FOLDER/('run-'+request['id'])
    manual=(IS_STOCK and request.get('schema')=='green.home.peer_question.v01'
            and request['message']!=request['case'])
    if manual:
        # Only the authenticated manual contract can get a signed final refusal.
        # Never reverse an existing response, including after withdrawal.
        with release_lock:
            closed=FOLDER/('refused-'+request['id']+'.json')
            if closed.exists():
                prior=read(closed)
                insist(verify(roster,'provider','READ_REFUSED_V1',prior)['request']==digest(wire(body)),
                       'supplier_request_conflict')
                return prior
            reason=None
            if release_revoked or (FOLDER/'release-revocation.json').exists() or (
                    'pair' not in policy and not policy['release']):
                reason='peer_read_not_allowed'
            elif 'pair' in policy:
                require_release(policy)
                # Only a specific Home request may receive this document.
                reason='pair_other_request'
            elif not (FOLDER/'issued-delivery.json').is_file():
                reason='supplier_delivery_not_issued'
            if reason:
                insist(not (run/'offer.json').exists(),'supplier_existing_answer')
                refusal=sign('READ_REFUSED_V1',dict(schema=OUTCOME,request=digest(wire(body)),
                             build=sys.argv[4],state='REFUSED',reason=reason))
                store(closed,refusal)
                return refusal
    require_release(policy)
    if IS_STOCK:
        if 'pair' in policy:
            with release_lock:
                require_release(policy)
                path=FOLDER/'pair-request.json'
                if not path.exists():
                    insist(request.get('schema')=='green.home.peer_question.v01' and
                           request['quantity']==2 and request['message']==request['case'],'pair_home_request')
                    store(path,body)
                insist(read(path)==body,'pair_other_request')
                if not (FOLDER/'issued-delivery.json').exists():
                    status=FOLDER/'pair-status.json'
                    if not status.exists():
                        parent=pair.status(policy,roster,sys.argv[4])
                        store(status,sign('PAIR_STATUS',dict(request=digest(wire(body)),grant=digest(wire(parent)),
                            purpose=pair.PURPOSE,build=sys.argv[4],policy=digest(wire(policy)),observed=int(time.time()))))
                    return read(status)
                pair_check(policy,read(FOLDER/'pair-issue.json'),body)
        original=existing_stock_document()
        run.mkdir(mode=0o700,exist_ok=True)
        if (run/'offer.json').is_file():
            previous=read(run/'offer.json')
            insist(accept(roster,body,previous)==original,'supplier_request_conflict')
            with release_lock:
                require_release(policy)
                request_current(request,roster)
                insist(not (FOLDER/'stop.request').exists(),'peer_policy_changed')
                if 'pair' in policy:
                    pair_check(policy,read(FOLDER/'pair-issue.json'),body)
                return previous
        doc=original
    else:
        run.mkdir(mode=0o700)
        doc=compute_document(request,run)
    request_current(request,roster)
    insist(not (FOLDER/'stop.request').exists() and current_policy()==policy and int(time.time())<policy['until'],'peer_policy_changed')
    with release_lock:
        if IS_STOCK:
            require_release(policy)
            request_current(request,roster)
            insist(not (FOLDER/'stop.request').exists(),'peer_policy_changed')
        if 'pair' in policy:
            pair_check(policy,read(FOLDER/'pair-issue.json'),body)
        offer=sign('CASE_DOCUMENT',dict(request_digest=digest(wire(body)),case=request['case'],request_id=request['id'],
            issued=int(time.time()),until=request['until'],document=doc,document_sha256=digest(wire(doc))))
        store(run/'offer.json',offer)
        return offer

def directory(action,body,caller):
    storepath=FOLDER/'directory'
    drs=LocalDRS(storepath)
    withdrawn=FOLDER/'locator-revoked.json'
    if action=='withdraw' and caller=='provider':
        target=verify(roster,'provider','LOCATOR_WITHDRAW_V1',body)
        insist(target=={'locator':digest(wire(read(FOLDER/'publication.json')))},'locator_withdraw_binding')
        store(withdrawn,body)
        return sign('WITHDRAWN_V1',target)
    if action=='publish' and caller=='provider':
        insist(not withdrawn.exists(),'locator_revoked')
        p=pointer(body);record=resolver.SemanticDRSRecordInput(record_id='locator:'+digest(wire(body)),
            domain='GREEN_CASE_DOCUMENT',content={'contract':p['contract'],'locator':body},semantic_keys=(p['contract'],))
        resolver.write_semantic_record(drs,record);store(FOLDER/'publication.json',body)
        return sign('PUBLISHED',{'locator':record.record_id})
    insist(action=='find' and caller=='station','directory_scope')
    q=verify(roster,'station','CASE_DISCOVERY',body)
    insist(set(q)=={'contract','id'} and q['contract']==roster['contract'],'directory_unsupported_profile')
    result=resolver.resolve_semantic_candidates(drs,resolver.SemanticResolveQuery(query_id='query:'+q['id'],
        domain='GREEN_CASE_DOCUMENT',semantic_terms=(q['contract'],),content_filters={'contract':q['contract']},
        require_root_review=True),layers=('work',))
    insist(result.candidates,'directory_empty')
    insist(len(result.candidates)==1,'directory_ambiguous')
    insist(not withdrawn.exists(),'locator_revoked')
    one,=result.candidates
    loc=drs.read_record('work',one.record_id)['content']['locator'];pointer(loc)
    val=dict(query=q,record=one.record_id,locator=loc)
    return sign('DISCOVERED',dict(**val,decision=decision('accept_public_locator',val)))

def station(action,body,caller):
    insist(caller=='local','local_station_only')
    if action=='stock-receipt' and IS_STOCK:
        policy=current_policy()
        insist(not (FOLDER/'stop.request').exists() and int(time.time())<min(policy['until'],roster['until']),
               'peer_policy_expired')
        checked=stock.receipt_value(roster,body)
        decision('sign_kitchen_stock_receipt',checked)
        insist(not (FOLDER/'stop.request').exists() and current_policy()==policy and int(time.time())<min(policy['until'],roster['until']),
               'peer_policy_changed')
        return sign('KITCHEN_STOCK_RECEIPT',checked)
    if action=='read':
        import re
        insist(set(body)=={'case','id'} and re.fullmatch('[0-9a-f]{64}',body['case']) and re.fullmatch('[0-9a-f]{32}',body['id']),'history_id')
        saved=read(FOLDER/('case-'+body['case'])/(body['id']+'.json'))
        verify_saved(roster,saved)
        return saved
    insist(action=='ask','station_scope')
    manual=IS_STOCK and set(body)=={'manual'}
    if manual:body=body['manual']
    r=dict(**body,contract=roster['contract'],source=cap.root_id,target=roster['peers']['provider']['root'],until=roster['until'])
    request_current(r,roster)
    folder=FOLDER/('case-'+r['case']);folder.mkdir(exist_ok=True)
    if IS_STOCK and (folder/(r['id']+'.json')).is_file():
        previous=read(folder/(r['id']+'.json'))
        verify_saved(roster,previous)
        insist(previous['request']['value']==r,'supplier_request_conflict')
        return previous
    if manual:
        insist(r.get('schema')=='green.home.peer_question.v01' and r['message']!=r['case'],'supplier_manual_scope')
        # Exclusive claim before discovery. An earlier ambiguous attempt cannot
        # later be certified as never sent by re-entering the station.
        store(folder/(r['id']+'.manual'),dict(question=digest(wire(r))))
    else:
        insist(not (folder/(r['id']+'.manual')).exists(),'supplier_manual_claim')
    s=sign('CASE_QUESTION',r)
    def persist(suffix,value):
        path=folder/(r['id']+suffix)
        if IS_STOCK and path.exists():
            insist(read(path)==value,'supplier_request_conflict')
        else:
            store(path,value)
    persist('.intent',s)
    query=dict(contract=roster['contract'],id=r['id'])
    query_body=sign('CASE_DISCOVERY',query)
    persist('.discovery',query_body)
    def stop_result(discovery=None,refusal=None):
        state,reason='NOT_SENT','peer_directory_unavailable'
        if refusal is not None:
            reason=verify(roster,'provider','READ_REFUSED_V1',refusal)['reason']
            insist(reason in REFUSALS,'supplier_refusal_reason')
            state='REFUSED'
        value=dict(schema=OUTCOME,request=digest(wire(s)),build=sys.argv[4],state=state,reason=reason,
                   discovery=digest(wire(discovery)),refusal=digest(wire(refusal)))
        evidence=dict(request=s,discovery=discovery,refusal=refusal,outcome=sign('READ_RESULT_V1',value))
        verify_outcome(roster,evidence,roster['peers']['station']['installation'],body,sys.argv[4])
        persist('.outcome',evidence)
        return evidence
    directory_started=time.time_ns()
    try:
        answer=call(FOLDER,roster,'directory','find',query_body)
    except (OSError,http.client.HTTPException) as error:
        # A local phase boundary, before the provider call. Remote error
        # strings and ambiguous failures after that boundary cannot close a row.
        if manual:return stop_result()
        raise ValueError('peer_directory_unavailable') from error
    if r['case']==r.get('message') and not (folder/(r['id']+'.directory-interval')).exists():
        store(folder/(r['id']+'.directory-interval'),dict(request_id=r['id'],start_ns=directory_started,end_ns=time.time_ns()))
    found=verify(roster,'directory','DISCOVERED',answer)
    insist(found['query']==query and found['record']=='locator:'+digest(wire(found['locator'])),'discovery_request_binding')
    pointer(found['locator'])
    started_ns=time.time_ns()
    try:
        offer=call(FOLDER,roster,'provider','document',s)
    except (OSError,http.client.HTTPException) as error:
        raise ValueError('peer_supplier_unavailable') from error
    finally:
        if not IS_STOCK or not (folder/(r['id']+'.interval')).exists():
            store(folder/(r['id']+'.interval'),dict(request_id=r['id'],start_ns=started_ns,end_ns=time.time_ns()))
    if manual and offer['commitment']['commitment_scope']=='gate5:READ_REFUSED_V1:v01':
        return stop_result(answer,offer)
    if IS_STOCK and offer['commitment']['commitment_scope']=='gate5:PAIR_STATUS:v01':
        status=verify(roster,'provider','PAIR_STATUS',offer)
        insist(status['request']==digest(wire(s)) and status['purpose']==pair.PURPOSE
               and status['build']==sys.argv[4],'pair_status_binding')
        persist('.status',dict(request=s,discovery=answer,status=offer))
        raise ValueError('pair_status_only')
    doc=accept(roster,s,offer)
    out=dict(request=s,discovery=answer,offer=offer,decision=decision('consume_addressed_document',dict(case=r['case'],request=r['id'],document=digest(wire(doc)))))
    out['consumption']=sign('CASE_CONSUMED',dict(request=r['id'],document=digest(wire(doc)),offer=digest(wire(offer)),
        discovery=digest(wire(answer)),case=r['case'],decision=out['decision']))
    verify_saved(roster,out)
    store(folder/(r['id']+'.json'),out)
    return out

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        status=409
        try:
            n=int(self.headers['Content-Length'])
            insist(0<n<=131072 and not self.headers.get('Transfer-Encoding'),'length')
            data=json.loads(self.rfile.read(n))
            if getattr(self.server,'local_only',False):
                insist(secrets.compare_digest(self.headers.get('X-Local-Case',''),local_key),'local_identity')
                sender='local'
            else:
                fp=digest(self.connection.getpeercert(binary_form=True))
                sender,=[k for k,p in roster['peers'].items() if p['tls_sha256']==fp]
            out={'station':station,'directory':directory,'provider':provider}[ROLE](self.path[1:],data,sender)
            status=200
        except Exception as e:
            code=str(e) if type(e) is ValueError else type(e).__name__
            with (FOLDER/'errors.log').open('a') as log:print(code,file=log)
            out={'error':code}
        raw=wire(out);self.send_response(status);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)

if __name__=='__main__':
    os.umask(0o077)
    class PeerServer(http.server.HTTPServer):
        def get_request(self):
            sock,addr=super().get_request()
            sock.settimeout(8)  # Same idle I/O bound as the public Home responder.
            try:
                if getattr(self,'peer_tls',None):
                    sock=self.peer_tls.wrap_socket(sock,server_side=True)
                return sock,addr
            except BaseException:
                sock.close()
                raise
    server=PeerServer(('127.0.0.1',0),Handler)
    local=PeerServer(('127.0.0.1',0),Handler);local.local_only=True
    local_key=secrets.token_hex(32)
    store(FOLDER/'local.json',dict(port=local.server_port,token=local_key))
    cap,keys=identity(server.server_port)
    parent_pid=int(sys.argv[5])
    def stopping():
        return (FOLDER/'stop.request').exists() or os.getppid()!=parent_pid
    while not (FOLDER/'enrolled.json').exists():
        if stopping():sys.exit(0)
        time.sleep(.1)
    roster=read(FOLDER/'enrolled.json')
    policy=current_policy() if ROLE!='directory' else {'until':roster['until']}
    expected_package=LAB_PACKAGE
    if IS_STOCK:
        if ROLE=='provider':
            expected_package=policy.get('implementation',{}).get('package',stock.PACKAGE)
            insist(policy.get('implementation')==roster.get('implementation'),'supplier_provider_package_changed')
        else:
            expected_package=roster['package']
    validate_roster(roster,ROLE,read(FOLDER/'public.json'),policy['until'],contract=CONTRACT,package=expected_package)
    if ROLE!='directory':
        insist(policy['role']==ROLE and policy['epoch']==FOLDER.name and
               policy['issued']<=time.time()<policy['until'],'peer_owner_scope')
    insist(roster['peers'][ROLE]==read(FOLDER/'public.json'),'own_enrollment')
    server.peer_tls=context(FOLDER,roster,True)
    threading.Thread(target=local.serve_forever,daemon=True).start()
    store(FOLDER/'ready.json',dict(role=ROLE,port=server.server_port))
    def watch():
        while not stopping():time.sleep(.2)
        server.shutdown()
    threading.Thread(target=watch,daemon=True).start()
    try:server.serve_forever()
    finally:
        local.shutdown()
        local.server_close()
        server.server_close()
