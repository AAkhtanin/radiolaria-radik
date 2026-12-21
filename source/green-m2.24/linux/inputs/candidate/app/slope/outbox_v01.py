"""Immutable local outbox."""
import json
from pathlib import Path
from . import contracts_v01 as c


class Outbox:
    def __init__(self,directory):
        self.directory=Path(directory);self.directory.mkdir(parents=True,exist_ok=True)
        self.trail=[]

    def queue(self,report):
        raw=c.canonical(report);ref=c.identity('message',report);path=self.directory/(c.digest(ref.encode())+'.json')
        if path.exists(): c.require(path.read_bytes()==raw,'outbox_identity_conflict')
        else:
            with path.open('xb') as f:f.write(raw)
        self.trail.append(dict(state='QUEUED',message_id=ref,payload_sha256=c.digest(raw)))
        return dict(message_id=ref,payload_sha256=c.digest(raw))

    def read(self,ref):
        raw=(self.directory/(c.digest(ref.encode())+'.json')).read_bytes()
        c.require(c.identity('message',json.loads(raw))==ref,'outbox_immutable_binding')
        return raw
