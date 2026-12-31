"""Fresh, source-pinned local Root review for a Home package action."""
import hashlib
import json
from pathlib import Path
import sys
import time

code,project=map(Path,sys.argv[1:3])
expected=sys.argv[3]
raw=(code/'BUILD.json').read_bytes()
if hashlib.sha256(raw).hexdigest()!=expected:
    raise ValueError('public_domain_build')
cli=code/'config/pilot_cli.py'
body=cli.read_bytes()
if cli.resolve(strict=True)!=cli or hashlib.sha256(body).hexdigest()!=json.loads(raw)['pins']['config/pilot_cli.py']:
    raise ValueError('public_domain_loader')
namespace={'__file__':str(cli),'__name__':'domain_root_bootstrap'}
exec(compile(body,str(cli),'exec'),namespace)
build=namespace['admit_sources']()
linux_proof=None
if sys.platform=='linux':
    from app import home_linux
    linux_proof=home_linux.enter(build,project)
else:
    namespace['enter_environment'](build)
from config.menu_cli import install_native
install_native(build)
from app.native_authority import root_plain,root_review
from config import pilot_layout
from app import public_documents as p

message=sys.stdin.buffer.read(32769)
p.require(0<len(message)<=32768,'public_domain_review_size')
value=json.loads(message)
p.shape(value,'subject material checks permission')
allowed={'admit_home_package','enable_home_package','reserve_home_offer',
         'approve_pickup','release_pickup','address_pickup','authorize_inspection','decide_pickup','address_handoff','approve_handoff','decide_handoff'}
if value['subject']=='approve_pb47_hold' and sys.platform=='darwin':
    from app import pb47_route
    p.require(value['permission'] is None,'pb47_owner_scope')
    pb47_route.review_shape(value['material'],value['checks'])
    allowed.add(pb47_route.SUBJECT)
p.require(value['subject'] in allowed and value['checks'] and
          all(v is True for v in value['checks'].values()),'public_domain_review_scope')
if linux_proof:
    subject=value['subject']
    if subject=='decide_pickup':
        ref=value['permission']
        p.require(type(ref) is str and ref=='owner:pickup:'+p.digest_format(ref.removeprefix('owner:pickup:')),
                  'linux_domain_scope')
    else:
        p.require(subject in ('admit_home_package','enable_home_package','address_handoff',
                              'approve_handoff','decide_handoff','authorize_inspection')
                  and value['permission'] is None,'linux_domain_scope')
    print(json.dumps(dict(linux_proof,subject=value['subject'],material=p.digest(value['material']))),file=sys.stderr)
now=int(time.time())
with pilot_layout.entered(build,project) as realm:
    material=value['material']
    p.require(material['installation']==realm.installation_id and material['build']==build.identity and
              now<material['until'],'public_domain_current_review')
    root='root:green:installation:'+realm.installation_id
    reference=p.digest(material)
    decision=root_review('candidate:'+reference,material,value['checks'],now,transaction_id='transaction:'+reference,
                         predicate=value['subject'],subject=value['subject'],owning_root_id=root,
                         permission_ref=value['permission'])
    answer=decision[2]
    p.require(answer.decision=='ACCEPT' and answer.target_root_id==root and not answer.permission_created,
              'public_domain_root_refused')
    print(json.dumps(root_plain(decision),sort_keys=True,allow_nan=False))
