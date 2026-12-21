"""Enroll the controlled modules only inside a separately reviewed seat."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from config import pilot_genesis as g, native_profile_loader as n

BASE='review/studies_v01/'
TF='hedgehog.domains.testflix'
FB='candidate_domain'

class Study(n._Finder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname!=self.prefix and not fullname.startswith(self.prefix+'.'):
            return None
        if self.prefix==TF:
            return super().find_spec(fullname,path,target)
        logical=fullname.replace('.','/')
        source=logical+('/__init__.py' if fullname==FB else '.py')
        g.require(source in self.rows and fullname not in self.executed_loaders,'unregistered_study_module')
        ref=self.rows[source]
        data=g.read(self.project,ref['path'])
        g.require(g.digest(data)==ref['sha256'],'pack_changed')
        location=self.project/ref['path']
        loader=n._Loader(location,data,self)
        self.executed_loaders[fullname]=loader
        return importlib.util.spec_from_file_location(fullname,location,loader=loader,
            submodule_search_locations=[str(location.parent)] if fullname==FB else None)

def enroll(build,name,facts):
    b,r=g.build_facts(build)
    g.require(name in ('football','testflix') and r.get('study')=='green.study.1.'+name and
        r['reviewer']!=r['author'] and r['review_decision_sha256'] and not r['model_or_effect_execution_allowed']
        and r['r10_profile']=='ordinary' and r['execution_scope']=='R10_PRIVATE_LOOPBACK_ORDINARY'
        and r['source_inputs']==b['pins'] and r['study_input']==facts,'private_study_review')
    prefix=TF if name=='testflix' else FB
    g.require(not any(k==prefix or k.startswith(prefix+'.') for k in sys.modules),'fresh_study')
    rows={k[len(BASE):]:dict(path=k,sha256=h) for k,h in b['pins'].items()
          if k.startswith(BASE+prefix.replace('.','/')+'/') and k.endswith('.py')}
    root=Path(__file__).resolve().parents[1]
    if prefix==FB:
        data=g.read(root,BASE+'candidate.json')
        g.require(g.digest(data)=='701f79ca02d0d125a17222281b8ae13fd9fb9ea3e448b3ad49503b3392b3317a','pack_identity')
        doc=json.loads(data)
        g.require(doc['entrypoint']==FB+'.run' and {f['path']:f['sha256'] for f in doc['files']
            if f['path'].startswith(FB+'/') and f['path'].endswith('.py')}=={k:v['sha256'] for k,v in rows.items()},'pack_manifest')
    for ref in rows.values():
        g.require(g.digest(g.read(root,ref['path']))==ref['sha256'],'study_source')
    finder=Study(root,rows,BASE)
    finder.prefix=prefix
    sys.meta_path.insert(0,finder)
    return finder
