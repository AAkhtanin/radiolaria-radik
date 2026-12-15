"""Bounded read-only subprocess for verifying saved supplier evidence using the pinned native verifier."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time

code=Path(__file__).resolve().parents[2]
def audit(event,args):
    if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.exec','os.posix_spawn'):
        raise PermissionError('supplier_readback_offline')
sys.addaudithook(audit)
build_raw=(code/'BUILD.json').read_bytes()
if hashlib.sha256(build_raw).hexdigest()!=sys.argv[1]:
    raise ValueError('supplier_readback_build')
pins=json.loads(build_raw)['pins']
cli=code/'config/pilot_cli.py'
raw=cli.read_bytes()
if cli.resolve(strict=True)!=cli or hashlib.sha256(raw).hexdigest()!=pins['config/pilot_cli.py']:
    raise ValueError('supplier_readback_bootstrap')
ns=dict(__file__=str(cli),__name__='supplier_bootstrap')
exec(compile(raw,str(cli),'exec'),ns)
build=ns['admit_sources']()
ns['enter_environment'](build)
from config.menu_cli import install_native
install_native(build)
from app.supplier_peer_proof import verify_exchange,verify_original,verify_receipt,verify_outcome

def review_package(roster,body):
    from app import supplier_package as package
    from app.native_authority import root_plain, root_review
    from config import pilot_genesis as g
    from app import public_documents as p
    import uuid
    p.shape(body,'archive installation home_owner implementation exam')
    raw=base64.b64decode(body['archive'],validate=True)
    info=package.inspect_package(raw)
    exam=package.exam_package(raw)
    installation=body['installation']
    owner=body['home_owner']
    p.require(roster is None and str(uuid.UUID(installation))==installation and type(owner) is str
              and uuid.UUID(hex=owner).hex==owner and info==body['implementation']
              and exam==body['exam'] and exam['passed'] is True,'supplier_package_exam_binding')
    project=Path.home()
    genesis=g.read(project,g.GENESIS)
    commit=json.loads(g.read(project,g.COMMIT))
    p.require(g.reference(g.GENESIS,genesis) in commit['initial_refs'] and json.loads(genesis)['installation_id']==installation,
              'supplier_package_installation_binding')
    now=int(time.time())
    material=dict(schema='green.supplier.package_admission.v01',installation=installation,home_owner=owner,
                  implementation=info,exam=exam,build=build.identity,at=now)
    ref=p.digest(material)
    root='root:green:installation:'+installation
    review=root_review('candidate:'+ref,material,dict(installation_owner=True,exam_passed=True,exact_package=True),
                         now,transaction_id='transaction:'+ref,owning_root_id=root,
                         predicate='admit_supplier_package',subject='supplier_package')
    decision=review[2]
    p.require(decision.decision=='ACCEPT' and not decision.permission_created,'supplier_package_root_refused')
    return dict(**material,decision_id=decision.decision_id,owning_root=root,root_review=root_plain(review))


raw=sys.stdin.buffer.read(131073)
if not 0<len(raw)<=131072:raise ValueError('supplier_readback_size')
value=json.loads(raw)
try:
    check={"outcome":verify_outcome,"exchange":verify_exchange,'original':verify_original,'receipt':verify_receipt,'package_admission':review_package}[value['check']]
    result=check(value['roster'],value['body'],*value['args'])
    print(json.dumps(dict(verified=result),allow_nan=False))
except (ValueError,TypeError,KeyError,AttributeError) as error:
    print(json.dumps(dict(error=str(error)[:160])))
