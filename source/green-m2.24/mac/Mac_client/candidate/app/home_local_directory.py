"""Home controls for the shipped Mac catalogue, public cards and a one-item draft."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import time

from . import home_domain_package as pkg, public_documents as p
from .home_services import owned_folder

INVENTORY='dcebcb521d2fabbbdddbd27c349eff90242f18ff873370aee0f1ace2321aaa21'
VISITOR='home.visitor_card.v01'


def checked_source(root):
    def read(file,pin):
        p.require(file.resolve()==file and file.is_relative_to(root),'public_directory_source')
        data=file.read_bytes()
        p.require(hashlib.sha256(data).hexdigest()==pin,'public_directory_source')
        return data
    for name,pin in json.loads(read(root/'service-inventory.json',INVENTORY)).items():
        read(root/name,pin)


def draft(value):
    p.shape(value,'text name item label total terms submission_id')
    p.require(all(type(v) is str and len(v)<=limit for v,limit in
                  zip((value[k] for k in 'text name item label total terms submission_id'.split()),
                      (2048,80,40,80,12,512,36))),'public_domain_draft')
    return value


def prepare(value):
    p.shape(value,'draft file')
    row=draft(value['draft'])
    if value['file'] is not None:
        raw=base64.b64decode(value['file'],validate=True)
    else:
        p.require(row['total'].isascii() and row['total'].isdigit(),'public_domain_quantity')
        raw=p.raw(dict(name=row['name'],source=dict(item=row['item'],label=row['label'],total=int(row['total'])),
                       terms=sorted(set(p.words(row['terms'])))))
    info=pkg.owner_inventory(raw)
    files=[dict(name='inventory.json',content=base64.b64encode(raw).decode('ascii'))]
    return dict(info=info,files=files,share=p.digest(files),version=p.digest(dict(text=row['text'],files=files)))


class LocalDirectory:
    def __init__(self,domains):
        self.domains=domains
        self.home=domains.home
        self.process=None
        self.hosted=None

    def close(self):
        with self.domains.commands:
            process=self.process
            if process:
                if process.poll() is None:
                    process.terminate()
                process.wait()
                process.stdout.close()
                self.process=None
                self.hosted=None

    def start(self):
        self.domains.owner()
        if self.process and self.process.poll() is None:
            return self.invite(self.hosted)
        self.close()
        code=self.domains.build.code_root
        root=code.parent.parent/'linux-drs'
        checked_source(root)
        store=owned_folder(self.home.folder/'Loopback Directory')
        path=store/'PUBLIC.json'
        known=self.home.setting('directory')
        if known:
            p.require(path.exists() and json.loads(p.ident.read(path))==known,'public_directory_already_trusted')
        sandbox=('(version 1)(allow default)(deny network*)(allow network-bind (local ip "localhost:*"))'
                 '(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))'
                 '(deny file-write*)(allow file-write* (subpath '+json.dumps(str(store))+'))'
                 '(deny file-read-data)(allow file-read-data (vnode-type DIRECTORY) '+
                 ' '.join('(subpath '+json.dumps(str(folder))+')' for folder in
                          (root,code,store,'/System','/usr/lib','/usr/share','/dev','/private/var/db/timezone'))+')')
        self.process=subprocess.Popen(['/usr/bin/sandbox-exec','-p',sandbox,str(code/'.venv-pilot/bin/python'),
            '-I','-B',str(root/'public_service.py'),'--store',str(store)],cwd=root,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,env=dict(PATH='/usr/bin:/bin',HOME=str(store),TMPDIR=str(store),LANG='en_US.UTF-8'))
        try:
            p.require(self.process.stdout.readline().decode().strip()==str(path),'public_directory_start')
            self.hosted=json.loads(p.ident.read(path))
            return self.invite(self.hosted)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def invite(card):
        result,span=p.request(card,'INDEX',{})
        p.shape(result,'terms')
        return dict(card=card,challenge=span['request'],proof=span['reply'])

    @staticmethod
    def inspect(invite):
        p.shape(invite,'card challenge proof')
        card,query=invite['card'],invite['challenge']
        reply=p.verify(card,'reply.INDEX',invite['proof'])
        p.shape(query,'version operation nonce data')
        p.require(query['operation']=='INDEX' and query['data']=={} and query['version']==p.VERSION and
                  reply['request_sha256']==p.digest(query) and reply['nonce']==query['nonce'] and
                  'terms' in reply['result'],'public_directory_card')
        return card

    def recipient(self,entry):
        p.shape(entry,'card proof')
        card=entry['card']
        scope=p.verify(card,VISITOR,entry['proof'])
        p.shape(scope,'visitor directory issued until')
        p.require(scope['visitor']==p.digest(card) and
                  scope['directory']==p.digest(self.home.setting('directory')) and
                  type(scope['issued']) is type(scope['until']) is int and
                  scope['issued']<=time.time()<scope['until']==scope['issued']+3600,
                  'public_visitor_card')
        return card['signer']

    def status(self):
        return dict(hosting=bool(self.process and self.process.poll() is None),
                    directory=self.home.setting('directory'),draft=self.home.setting('domain_draft'))

    def command(self,op,value):
        if op=='save':
            with self.home.db() as db:
                db.execute("INSERT OR REPLACE INTO config VALUES('domain_draft',?)",(p.raw(draft(value)),))
            return dict(saved=True)
        if op=='prepare':
            return prepare(value)
        if op=='host' and value is None:
            return self.start()
        if op=='inspect':
            return dict(signer=self.inspect(value)['signer'])
        if op=='trust':
            card=self.inspect(value)
            self.invite(card)
            with self.home.commands:
                self.home.command(dict(action='trust',value=dict(card=card,minutes=60)),None)
            return dict(directory=card['signer'])
        if op=='card' and value is None:
            self.domains.lookup()
            card=self.domains.card()
            now=int(time.time())
            scope=dict(visitor=p.digest(card),directory=p.digest(self.home.setting('directory')),issued=now,until=now+3600)
            return dict(card=card,proof=p.sign(self.home.folder/'domain-visitor',VISITOR,scope))
        if op=='inspect_visitor':
            return dict(signer=self.recipient(value))
        raise ValueError('public_directory_operation')
