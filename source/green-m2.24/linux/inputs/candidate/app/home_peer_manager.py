"""Scoped management of one laboratory endpoint on this installation."""
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import subprocess
import re
import threading
import time
import uuid

from . import public_documents as p

PACKAGE='f897df501b5c4f3cf9b609bd4a443d64e959f11da6a847c9a9e432147471d3d0'
ARCHIVE='72b5547933211398b904f961de0ac654172d76da4f9ec9120eed52fd5b3252db'
CONTRACT='calibration_planning'


def write_new(path, value):
    tmp=path.with_name('.preparing-'+uuid.uuid4().hex)
    try:
        with tmp.open('xb') as dest:
            dest.write(p.raw(value))
            dest.flush()
            os.fsync(dest.fileno())
        os.link(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def await_file(folder, name, process, until=None):
    path=folder/name
    while not path.exists():
        p.require(process.poll() is None,'public_document_process_exited')
        if until is not None:p.require(time.time()<until,'public_document_policy_expired')
        time.sleep(.08)
    return json.loads(path.read_bytes())


# Execute the held script body. Selection and its expected digest come from the
# process-owned, previously admitted build. No imports from the data directory.
PINNED_ENTRY = '''import hashlib,sys
from pathlib import Path
path=Path(sys.argv[1])
body=path.read_bytes()
expected=sys.argv[2]
if path.resolve(strict=True)!=path or hashlib.sha256(body).hexdigest()!=expected:raise ValueError("peer_entry_changed")
del sys.argv[1:3]
sys.argv[0]=str(path)
exec(compile(body,str(path),"exec"),{"__name__":"__main__","__file__":str(path)})
'''


def launch(code, build, folder, role, *, policy_digest='directory', contract=CONTRACT):
    folder.mkdir(mode=0o700)
    script=code/'app/home_peer/service.py'
    with (folder/'service.log').open('xb') as log:
        return subprocess.Popen([str(code/'.venv-pilot/bin/python'),'-I','-S','-B','-c',PINNED_ENTRY,str(script),json.loads(build.manifest_bytes)['pins']['app/home_peer/service.py'],
                                str(code),str(folder),role,build.identity,str(os.getpid()),policy_digest,contract],
                                stdin=subprocess.DEVNULL,stdout=log,stderr=log,cwd=code,
                                env={'PATH':'/usr/bin:/bin','HOME':str(folder),'LANG':'C',
                                     'TMPDIR':str(folder)},close_fds=True)


def local(folder, action, data, until):
    access=json.loads((folder/'local.json').read_bytes())
    with closing(http.client.HTTPConnection('127.0.0.1',access['port'],timeout=max(1,until-time.time()))) as link:
        link.request('POST','/'+action,p.raw(data),{'X-Local-Case':access['token']})
        res=link.getresponse()
        raw=res.read(131073)
        p.require(len(raw)<=131072,'public_document_size')
        value=json.loads(raw)
        if res.status!=200:
            code=value.get('error')
            raise ValueError('public_peer_'+code if isinstance(code,str) and code.replace('_','').isalnum()
                             else 'public_peer_refusal')
        return value


def validate_roster(roster, role, card, until, *, contract=CONTRACT, package=PACKAGE):
    from . import supplier_peer_contract as stock
    if contract == stock.CONTRACT and package != stock.PACKAGE:
        p.shape(roster,'peers package contract until implementation')
        stock.implementation(roster)
    else:
        p.shape(roster,'peers package contract until')
    p.shape(roster['peers'],'provider station directory')
    p.require(roster['contract']==contract and roster['package']==package and
              type(roster['until']) is int and time.time()<roster['until']<=until and
              roster['peers'][role]==card,'public_peer_enrollment')
    for peer_role,entry in roster['peers'].items():
        p.shape(entry,'installation root port keys certificate tls_sha256')
        p.require(hashlib.sha256(ssl.PEM_cert_to_DER_cert(entry['certificate'])).hexdigest()==entry['tls_sha256']
                  and re.fullmatch('root:green:'+peer_role+':[0-9a-f]{32}',entry['root']) and
                  entry['keys']['algorithm']=='Ed25519' and entry['keys']['root_ids']==[entry['root']]
                  and len(entry['keys']['key_ids'])==len(entry['keys']['public_key_hexes'])==1 and
                  p.digest_format(entry['keys']['public_key_hexes'][0]),'public_peer_key_binding')
        p.require(type(entry['port']) is int and 0<entry['port']<=65535,'public_peer_port')
    p.require(len({e['keys']['public_key_hexes'][0] for e in roster['peers'].values()})==3,'public_peer_signer_collision')
    for key in ('root','tls_sha256','installation'):
        p.require(len({peer[key] for peer in roster['peers'].values()})==3,'public_distinct_peers')


class Laboratory:
    contract, package, archive = CONTRACT, PACKAGE, ARCHIVE
    domain_folder, archive_file = 'domain-provider', 'laboratory.tar'
    def __init__(self,home,project,build):
        self.home,self.project,self.build=home,project,build
        self.process=self.role=self.folder=self.card=self.roster=None
        self.until=0
        self.lock=threading.RLock()

    def record(self,name,value):
        with self.home.db() as db:
            db.execute('INSERT OR REPLACE INTO config(name,body) VALUES(?,?)',(name,p.raw(value)))

    def prepare_start(self,role,code):
        from .home_peer.install import install
        if role=='provider' and not (self.project/self.domain_folder).exists():
            install(code/'app/home_peer'/self.archive_file,self.archive,self.project,folder=self.domain_folder)
        if role=='provider':
            manifest=self.project/self.domain_folder/'package/manifest.json'
            p.require(manifest.resolve(strict=True)==manifest and
                      hashlib.sha256(manifest.read_bytes()).hexdigest()==self.package,'public_domain_package')
        return {}

    def start(self,role,value):
        p.shape(value,'minutes list release')
        minutes=value['minutes']
        p.require(type(minutes) is int and 1<=minutes<=720 and type(value['list']) is bool
                  and type(value['release']) is bool,'public_document_policy')
        with self.lock:
            p.require(self.process is None,'public_document_already_started')
            p.require((self.project/'state/pilot_genesis_committed.json').is_file(),'public_setup_required')
            code=self.build.code_root
            extra = self.prepare_start(role, code)
            self.role=role
            self.folder=self.project/('home-peer-'+uuid.uuid4().hex)
            self.until=int(time.time())+60*minutes
            policy=dict(role=role,issued=int(time.time()),until=self.until,list=value['list'],
                        release=value['release'],epoch=self.folder.name,**extra)
            self.process=launch(code,self.build,self.folder,role,policy_digest=p.digest(policy),contract=self.contract)
            write_new(self.folder/'policy.json',policy)
            self.record('last_lab_policy',policy)
            self.card=await_file(self.folder,'public.json',self.process,self.until)

    def enroll(self,roster):
        with self.lock:
            p.require(self.process is not None and self.process.poll() is None and self.roster is None,
                      'public_peer_not_waiting')
            validate_roster(roster,self.role,self.card,self.until,contract=self.contract,package=self.package)
            tmp=self.folder/'enrollment.tmp'
            write_new(tmp,roster)
            tmp.rename(self.folder/'enrolled.json')
            await_file(self.folder,'ready.json',self.process,roster['until'])
            try:
                if self.role=='provider' and self.policy()['list']:
                    local(self.folder,'publish',{},roster['until'])
            except (OSError,ValueError):
                self.stop()
                raise
            self.roster=roster

    def stop(self):
        with self.lock:
            if self.process is None:return
            if not (self.folder/'stop.request').exists():write_new(self.folder/'stop.request',{})
            self.process.wait()
            self.record('last_lab_stop',dict(epoch=self.folder.name,exit_code=self.process.returncode,at_ns=time.time_ns()))
            self.process=self.role=self.card=self.roster=None

    def policy(self):
        return self.home.setting('last_lab_policy')

    def snapshot(self):
        with self.lock:
            running=self.process is not None and self.process.poll() is None
            return dict(role=self.role,card=self.card,until=self.until,
                        running=running and bool(self.roster) and time.time()<self.roster['until'],
                        waiting=running and not self.roster,policy=self.policy(),
                        stop=self.home.setting('last_lab_stop'))

    def ask(self,value):
        p.shape(value,'days submission_id')
        qty=value['days']
        p.require(type(qty) is int and 1<=qty<=1440,'public_document_quantity')
        with self.lock:
            p.require(self.role=='station' and self.snapshot()['running'],'public_peer_not_ready')
            folder,roster=self.folder,self.roster
        text=f'Request an instrument with at least {qty} full days of calibration remaining.'
        turn,fresh=self.home.submit(dict(text=text,files=[],submission_id=value['submission_id']),kind='LAB_REQUEST')
        if not fresh:return
        ident=uuid.UUID(value['submission_id']).hex
        question=dict(schema='green.home.peer_question.v01',id=ident,case=self.home.setting('conversation'),
                      message=turn,quantity=qty)
        # Bind the short installation-local conversation ID to its owning Home.
        question['case']=p.digest(dict(owner=self.home.setting('owner'),conversation=question['case']))
        question['question_sha256']=p.digest(dict(message=turn,quantity=qty,contract=CONTRACT))
        try:
            saved=local(folder,'ask',question,roster['until'])
            req=saved['request']['value']
            p.require(all(req[k]==v for k,v in question.items()),'public_document_question_join')
            doc=saved['offer']['value']['document']
            self.home.append(text,'LAB_DOCUMENT',origin=turn,document_id=saved['offer']['value']['document_sha256'],
                             document_text=doc['text'],issuer=saved['offer']['commitment']['owner_root_id'],
                             proofs=saved,roster=roster)
        except (OSError,ValueError) as error:
            self.home.append(text,'LAB_UNAVAILABLE',origin=turn,reason=str(error)[:150])
