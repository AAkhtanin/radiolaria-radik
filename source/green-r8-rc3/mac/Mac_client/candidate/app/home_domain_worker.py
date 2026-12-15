"""Invoke only the admitted Root reviewer or existing sealed peer-document worker."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from . import public_documents as p
from .home_peer_manager import PINNED_ENTRY
from . import home_domain_package as pkg

ROOT='app/home_domain_root.py'
LEGACY_ENTRY='app/home_peer/native_entry.py'


class Worker:
    def __init__(self, build, project):
        self.build,self.project=build,project

    def run(self, entry, arguments, scratch, *, value=b''):
        code=self.build.code_root
        pins=json.loads(self.build.manifest_bytes)['pins']
        path=code/entry
        p.require(entry in (ROOT,LEGACY_ENTRY) and pkg.sha(p.ident.read(path))==pins[entry],
                  'public_domain_worker_source')
        trees=[code,scratch,self.project/'review/pilot_installation',Path('/System'),Path('/usr/lib'),
               Path('/usr/share'),Path('/private/var/db/timezone'),Path('/dev')]
        files=[self.project/n for n in ('pilot_setup_intent.json','state/pilot_genesis.json',
            'state/pilot_genesis_committed.json','state/pilot_owner_policy.json','state/pilot_installation_index.json')]
        reads=['(subpath '+json.dumps(str(tree))+')' for tree in trees]
        reads+=['(literal '+json.dumps(str(file))+')' for file in files]
        sandbox=('(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read-data)'
                 '(allow file-read-data (vnode-type DIRECTORY) '+' '.join(reads)+')'
                 '(allow file-write* (subpath '+json.dumps(str(scratch))+'))')
        argv=['/usr/bin/sandbox-exec','-p',sandbox,str(code/'.venv-pilot/bin/python'),
              '-I','-S','-B','-c',PINNED_ENTRY,str(path),pins[entry],*map(str,arguments)]
        env=dict(PATH='/usr/bin:/bin',HOME=str(scratch),TMPDIR=str(scratch),LANG='C')
        if sys.platform=='linux':
            p.require(entry==ROOT and sys.executable=='/usr/local/bin/python3.14','linux_domain_worker')
            argv=[sys.executable,'-I','-S','-B','-c',PINNED_ENTRY,str(path),pins[entry],*map(str,arguments)]
        child=subprocess.run(argv,input=value,capture_output=True,cwd=scratch,env=env,close_fds=True)
        if sys.platform=='linux':
            if child.returncode:
                sys.audit('green.domain.child_failure',entry,child.returncode,child.stderr[-2048:])
            else:
                p.require(len(child.stderr)<=2048,'linux_domain_proof')
                observation=json.loads(child.stderr)
                p.require(observation['build']==self.build.identity and
                          observation['material']==p.digest(json.loads(value)['material']),'linux_domain_proof')
                sys.audit('green.domain.root',observation)
        p.require(child.returncode==0 and len(child.stdout)<=65536,'public_domain_worker_refused')
        return child.stdout

    def decision(self, subject, material, checks, *, permission=None):
        with tempfile.TemporaryDirectory(dir=self.project,prefix='home-domain-root-') as folder:
            value=p.raw(dict(subject=subject,material=material,checks=checks,permission=permission))
            result=self.run(ROOT,(self.build.code_root,self.project,self.build.identity),Path(folder),value=value)
            return json.loads(result)

    def document(self, package, data, request, root):
        bodies=pkg.legacy_members(self.build,package)
        with tempfile.TemporaryDirectory(dir=self.project,prefix='home-domain-document-') as folder:
            base=Path(folder)
            implementation,current,scratch=(base/n for n in ('package','current','run'))
            for dest in (implementation,current,scratch):
                dest.mkdir(mode=0o700)
            for name,raw in bodies.items():
                (implementation/name).write_bytes(raw)
            if type(data) is not bytes:
                raise ValueError('public_domain_document_source')
            (current/pkg.LAB_FILES[2]).write_bytes(data)
            (scratch/'input.json').write_bytes(p.raw(request))
            self.run(LEGACY_ENTRY,(self.build.code_root,implementation,scratch,
                     package['implementation']['manifest_sha256'],root,self.build.identity),base)
            output=json.loads((scratch/'output.json').read_bytes())
            p.shape(output,'document evidence')
            document=output['document']
            p.shape(document,'title text basis')
            verdict=output['evidence']['root_review']['result']
            p.require(len(document['basis'])==1 and document['basis'][0]['sha256']==pkg.sha(data)
                      and verdict['target_root_id']==root and verdict['decision']=='ACCEPT'
                      and not verdict['permission_created'],'public_domain_document_binding')
            return output
