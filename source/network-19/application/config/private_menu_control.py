"""Owned Green bridge for a private, read-only menu peer."""
import json
import os
from pathlib import Path
import re
import subprocess
import uuid
from config import pilot_genesis as g

CODE = Path(__file__).resolve().parent.parent
BUNDLE = CODE.parent
VERSION = 'private-menu'


class Rooms:
    def __init__(self, data, rules):
        self.root = data/'private_menu_rooms'
        self.root.mkdir(mode=0o700,exist_ok=True)
        self.rules = rules
        self.folder = self.process = None
        self.index = 0

    def read_view(self, folder):
        raw = g.read(folder,'view.json')
        return json.loads(raw)

    def snapshot(self):
        if self.folder is not None:
            if not (self.folder/'view.json').is_file():
                return dict(stage='STARTING' if self.process.poll() is None else 'FAILED',history=[])
            value=self.read_view(self.folder)
            if self.process.poll() is not None and value['stage'] not in ('CLOSED','REVOKED'):
                value=dict(value,stage='FAILED',exchange=None,roster=None)
            return dict(value,pending=value.get('completed',0)<self.index and self.process.poll() is None,
                        owned_session=self.folder.name)
        history=[]
        for folder in sorted(self.root.iterdir()):
            if re.fullmatch('[0-9a-f]{32}',folder.name) and (folder/'view.json').is_file():
                value=self.read_view(folder)
                if (folder/'admission.json').is_file():
                    history.append(dict(id=folder.name,world=value['world'],role=value['role']))
        return dict(stage='IDLE',history=history[-16:])

    def command(self, data):
        g.require(type(data) is dict and set(data)=={'action','value'},'private_command_shape')
        action,body=data['action'],data['value']
        if action=='open':
            g.require(self.folder is None and isinstance(body,str) and re.fullmatch('[0-9a-f]{32}',body),'private_history_id')
            folder=self.root/body
            g.require((folder/'admission.json').is_file(),'private_history_membership')
            old=self.read_view(folder)
            return dict(stage='RECORDED',world=old['world'],role=old['role'],identity=old['identity'],
                        verified=old.get('verified'),lookup=None)
        if action in ('host','guest'):
            g.require(self.folder is None,'private_one_session_per_launch')
            if action=='host':
                g.require(type(body) is dict and set(body)=={'directory','bind','route'},'private_host_setup')
            else:g.require(type(body) is dict and set(body)=={'merchant','directory'},'private_guest_setup')
            role='pizzeria' if action=='host' else 'customer'
            start=dict(body,role=role) if role=='pizzeria' else dict(role=role,offer=body)
            folder=self.root/uuid.uuid4().hex
            logfile=self.root/(folder.name+'.stderr.private')
            policy=('(version 1)(allow default)(deny network*)'
                    '(allow network-bind (local ip "localhost:*"))'
                    '(allow network-inbound (local ip "localhost:*"))'
                    '(allow network-outbound (remote ip "localhost:*"))\n'+self.rules)
            # The acceptance profiles additionally forbid each peer's direct
            # counterpart port and installation tree at the OS boundary.
            extra=os.environ.get('RADIK_PRIVATE_MENU_DENY_PORT')
            if extra:
                g.require(re.fullmatch('[0-9]{1,5}',extra) and 0<int(extra)<65536,'private_test_port')
                policy+='(deny network-outbound (remote ip "localhost:'+extra+'"))\n'
            py=CODE/'.venv-pilot/bin/python'
            with logfile.open('xb') as errors:
                process=subprocess.Popen(['/usr/bin/sandbox-exec','-p',policy,str(py),'-I','-S','-B',
                    str(CODE/'config/private_menu_peer.py'),str(folder)],stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,stderr=errors,start_new_session=True)
            self.process,self.folder=process,folder
            process.stdin.write(g.canonical(start)+b'\n')
            process.stdin.close()
            return
        g.require(self.process is not None and self.process.poll() is None and (self.folder/'view.json').is_file(),
                  'private_session_not_live')
        g.require(self.read_view(self.folder).get('completed',0)==self.index,'private_action_pending')
        g.require(action in ('issue','join','activate','discover','preview','publish','revoke','close'),'private_action_name')
        next_index=self.index+1
        g.exclusive(self.folder,f'input_{next_index}.json',g.canonical(data))
        self.index=next_index

    def close(self):
        if self.process is None:return
        if self.process.poll() is None and self.folder.exists():
            g.exclusive(self.folder,f'input_{self.index+1}.json',g.canonical(dict(action='close',value=None)))
        self.process.wait()
