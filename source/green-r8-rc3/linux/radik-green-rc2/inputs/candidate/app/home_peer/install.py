"""Install one reviewed bounded domain package into an existing fresh Green installation."""
import hashlib
import io
import re
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

def install(archive,expected,project,*,folder='domain-provider'):
    if not all((project/'state'/name).is_file() for name in ('pilot_genesis.json','pilot_genesis_committed.json')):raise ValueError('ordinary_green_installation_required')
    raw=archive.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('package_archive_pin')
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        m=t.getmembers()
        if len(m)>32 or any(not x.isfile() or '/' in x.name or x.name.startswith('.') or x.size>65536 for x in m):raise ValueError('package_surface')
        bodies={x.name:t.extractfile(x).read() for x in m}
    manifest=json.loads(bodies['manifest.json'])
    if (set(manifest)!={'protocol','contract','effect','files','initial_documents','form'} or
        not re.fullmatch('[a-z][a-z0-9_]{1,80}', manifest['contract']) or
        type(manifest['initial_documents']) is not list or len(set(manifest['initial_documents']))!=len(manifest['initial_documents']) or
        any(n not in bodies or not re.fullmatch('[a-zA-Z0-9_-]+[.]json',n) for n in manifest['initial_documents']) or
        set(manifest['form'])!={'label','minimum','maximum','default'} or
        not 1<=manifest['form']['minimum']<=manifest['form']['default']<=manifest['form']['maximum']<=1440 or
        len(bodies)!=len(m) or set(bodies)!=set(manifest['files'])|{'manifest.json'} or
        manifest['protocol']!='green.peer.document.v1' or manifest['effect']!='informational' or
        any(hashlib.sha256(bodies[n]).hexdigest()!=s for n,s in manifest['files'].items())):raise ValueError('package_manifest')
    if folder not in ('domain-provider','domain-supplier'):raise ValueError('domain_installation_folder')
    dest=project/folder
    with tempfile.TemporaryDirectory(dir=project) as tmp:
        stage=Path(tmp)/'prepared';stage.mkdir();(stage/'package').mkdir();(stage/'current').mkdir()
        for n,body in bodies.items():(stage/'package'/n).write_bytes(body)
        for n in manifest['initial_documents']:(stage/'current'/n).write_bytes(bodies[n])
        if dest.exists():raise ValueError('already_installed')
        stage.rename(dest)
    return hashlib.sha256(bodies['manifest.json']).hexdigest()
if __name__=='__main__':print(install(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])))
