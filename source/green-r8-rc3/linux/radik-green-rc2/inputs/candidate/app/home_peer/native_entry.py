"""Sandboxed package entry, with a digest-pinned implementation and exact input."""
import hashlib
import json
import os
from pathlib import Path
import sys
green,package,run=[Path(n).resolve(strict=True) for n in sys.argv[1:4]]
import runpy
import uuid
build_bytes=(green/'BUILD.json').read_bytes()
if hashlib.sha256(build_bytes).hexdigest()!=sys.argv[6]:raise ValueError('worker_build_identity')
cli=green/'config/pilot_cli.py'
body=cli.read_bytes()
if cli.resolve(strict=True)!=cli or hashlib.sha256(body).hexdigest()!=json.loads(build_bytes)['pins']['config/pilot_cli.py']:
    raise ValueError('worker_bootstrap_changed')
bootstrap=dict(__file__=str(cli),__name__='peer_bootstrap')
exec(compile(body,str(cli),'exec'),bootstrap)
build=bootstrap['admit_sources']()
bootstrap['enter_environment'](build)
from config.menu_cli import install_native
install_native(build)
# The approved finder reads the immutable code root. Resolve the handler's
# native dependencies before entering this installation's data-root context.
from app import native_authority
from app.native_authority import root_review,root_plain
from config import pilot_layout
project=package.parent.parent
request=json.loads((run/'input.json').read_bytes())
manifest=(package/'manifest.json').read_bytes()
if hashlib.sha256(manifest).hexdigest()!=sys.argv[4]:raise ValueError('domain_identity')
files=json.loads(manifest)['files']; held={}
for name,sha in files.items():
    p=package/name
    if p.resolve(strict=True)!=p or p.parent!=package:raise ValueError('domain_file')
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('domain_hash')
    held[name]=raw
impl={'__name__':'approved_domain_handler'}
exec(compile(held['handler.py'],str(package/'handler.py'),'exec'),impl)
def observe(label):
    raise ValueError('informational_laboratory_has_no_worker_dispatch')
with pilot_layout.entered(build,project):
    if native_authority.root_review is not root_review or native_authority.root_plain is not root_plain:
        raise ValueError('laboratory_native_callback_changed')
    document,evidence=impl['calculate'](package,package.parent/'current',request,sys.argv[5],observe)
with (run/'output.json').open('x') as f:
    json.dump(dict(document=document,evidence=evidence),f);f.flush();os.fsync(f.fileno())
