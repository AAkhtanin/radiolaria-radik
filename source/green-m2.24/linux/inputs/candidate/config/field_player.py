"""One installation's field enrollment, force-command channel and scoped SSH routes."""
import contextlib
import ipaddress
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import threading
import time
from config import pilot_genesis as g
from config.guest_link import check_public

ROOM_RPC_SECONDS=8
PORTS={'drs':29443,'pizzeria':29444,'bank':29445,'kitchen':29446}

def key(path):
    if not path.exists():
        subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-C','radik-player','-f',str(path)],
                       check=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    g.require(not path.is_symlink() and path.stat().st_mode&0o777==0o600,'player_identity_permissions')
    return check_public(' '.join(path.with_suffix('.pub').read_text().split()[:2]))

def ports(names):
    with contextlib.ExitStack() as stack:
        result={}
        for n in names:
            while True:
                s=stack.enter_context(socket.socket());s.bind(('127.0.0.1',0));v=s.getsockname()[1]
                if v not in PORTS.values():result[n]=v;break
        return result

def options(identity,known,alias):
    return ['/usr/bin/ssh','-4','-F','/dev/null','-T','-i',str(identity),*sum((['-o',opt] for opt in
            ('BatchMode=yes','IdentitiesOnly=yes','IdentityAgent=none','HostKeyAlgorithms=ssh-ed25519',
             'HostKeyAlias='+alias,'StrictHostKeyChecking=yes','GlobalKnownHostsFile=/dev/null',
             'UserKnownHostsFile='+json.dumps(str(known)),'UpdateHostKeys=no','ConnectTimeout=8',
             'ServerAliveInterval=10','ServerAliveCountMax=2')),[])]

def restrict_ssh(command,targets):
    policy='(version 1)(allow default)(deny network-outbound)\n'
    for host,port in targets:
        g.require(str(ipaddress.IPv4Address(host))==host and type(port) is int and 1<=port<=65535,'ssh_route_scope')
        selector='localhost' if host=='127.0.0.1' else '*'
        policy+=f'(allow network-outbound (remote ip "{selector}:{port}"))\n'
        if selector=='*':policy+='(deny network-outbound (remote ip "localhost:*"))\n'
    for path in json.loads(os.environ.get('RADIK_PORTABLE_ACCEPTANCE_DENY','[]')):
        g.require(type(path) is str and Path(path).is_absolute() and Path(path)!=Path('/'),'field_acceptance_root')
        policy+='(deny file-read* (subpath '+json.dumps(path)+'))\n'
    return ['/usr/bin/sandbox-exec','-p',policy,*command]

def pinned_file(path,body):
    if not path.exists():g.exclusive(path.parent,path.name,body)
    g.require(g.read(path.parent,path.name)==body,'room_host_pin_changed')

class Player:
    def __init__(self,data):
        self.folder=data/'field_player'
        self.invite=None
        self.control=self.tunnel=self.bridge=None
        self.streams=set()
        self.closed_children=[]
        self.state=None
        self.last_read=0
        self.error=None
        self.receipts={}
        self.local={}
        self.bound=None

    def card(self):
        self.folder.mkdir(mode=0o700,exist_ok=True)
        return dict(version='green.player_card.v1',key=key(self.folder/'player'))

    def open(self,value):
        g.require(not self.invite and isinstance(value,dict) and set(value)==
                  {'version','room','world','player','key','host','port','host_key','join','end'},'field_invitation_fields')
        g.require(value['version']=='green.field_invite.v1' and re.fullmatch('radik21-[a-f0-9]{16}',value['room'])
                  and re.fullmatch('portable:[a-f0-9]{32}',value['world']) and value['player'] in ('A','B','C')
                  and value['key']==self.card()['key'],'invitation_belongs_to_another_player')
        g.require(str(ipaddress.IPv4Address(value['host']))==value['host'] and ipaddress.IPv4Address(value['host']).is_global
                  and type(value['port']) is int and 1<=value['port']<=65535,'field_gateway_address')
        g.require(type(value['join']) is type(value['end']) is int and value['join']<value['end'] and time.time()<value['end'],'round_invitation_expired')
        check_public(value['host_key'])
        self.run=self.folder/value['room']; self.run.mkdir(mode=0o700,exist_ok=True)
        pinned_file(self.run/'invitation.json',g.canonical(value))
        pinned_file(self.run/'known_hosts',('green-field-vps '+value['host_key']+'\n').encode())
        self.inner=key(self.run/'transport')
        self.outer=options(self.folder/'player',self.run/'known_hosts','green-field-vps')+['-p',str(value['port']),'rfr'+value['room'][8:]+'@'+value['host']]
        self.outer=restrict_ssh(self.outer,[(value['host'],value['port'])])
        self.invite=value
        try:self.rpc('status')
        except Exception:self.end();raise

    def rpc(self,action,**values):
        if self.control is None or self.control.poll() is not None:
            self.control=subprocess.Popen(self.outer+['room'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL,start_new_session=True)
        wire=g.canonical(dict(world=self.invite['world'],action=action,**values))+b'\n'
        # Bound a control exchange even if an authenticated peer stops replying.
        # A lost response is reconciled by status; no business action is replayed.
        end=time.monotonic()+ROOM_RPC_SECONDS
        raw=bytearray()
        try:
            writer=self.control.stdin.fileno();reader=self.control.stdout.fileno()
            os.set_blocking(writer,False);os.set_blocking(reader,False)
            sent=0
            while sent<len(wire):
                if not select.select([],[writer],[],max(0,end-time.monotonic()))[1]:raise TimeoutError()
                sent+=os.write(writer,wire[sent:])
            while len(raw)<1048576 and not raw.endswith(b'\n'):
                if not select.select([reader],[],[],max(0,end-time.monotonic()))[0]:raise TimeoutError()
                piece=os.read(reader,65536)
                if not piece:break
                raw.extend(piece)
        except (TimeoutError,BrokenPipeError,OSError):raw=b''
        if not raw or not raw.endswith(b'\n'):
            self.close_control()
            self.error='Room disconnected. Reconnect to read the original state.'
            raise ValueError('field_room_disconnected')
        reply=json.loads(raw)
        g.require(reply.get('ok') is True,reply.get('error','field_room_refused'))
        state=reply['state']
        g.require(state['world']==self.invite['world'] and state['ends_at']==self.invite['end'],'field_round_changed')
        self.state=state;self.error=None;self.last_read=time.monotonic()
        return state

    def claim(self,role):
        state=self.rpc('claim',role=role,key=self.inner)
        g.require(state['seat']==role,'field_claim_not_confirmed')
        if self.bound is None:
            self.bound=role
            self.local=ports({'customer':list(PORTS),'pizzeria':['drs','pizzeria','kitchen'],'bank':['bank']}[role])

    def publish(self,name,value):
        if value is None:return
        pin=g.digest(g.canonical(value))
        if self.receipts.get(name)!=pin:
            self.rpc('publish',name=name,value=value)
            self.receipts[name]=pin

    def connect(self):
        if self.tunnel is not None and self.tunnel.poll() is None:return
        self.stop_tunnel()
        g.require(self.state['network']['ready'] and self.bound and self.state['seat']==self.bound,'field_relay_unavailable')
        relay=check_public(self.state['network']['relay_key'])
        pinned_file(self.run/'relay_hosts',('green-field-relay '+relay+'\n').encode())
        # A bridge handles byte streams only. No participant-controlled command is interpreted.
        self.bridge=socket.create_server(('127.0.0.1',0))
        self.bridge.settimeout(.4);listener=self.bridge
        def accept():
            while self.bridge is listener:
                try:stream,_=listener.accept()
                except socket.timeout:continue
                except OSError:return
                with stream:
                    for old in tuple(self.streams):
                        if old.poll() is not None:self.reap(old);self.streams.remove(old)
                    if len(self.streams)<2:
                        self.streams.add(subprocess.Popen(self.outer+['relay'],stdin=stream,stdout=stream,
                                                          stderr=subprocess.DEVNULL,start_new_session=True))
        self.bridge_thread=threading.Thread(target=accept,daemon=True);self.bridge_thread.start()
        cmd=options(self.run/'transport',self.run/'relay_hosts','green-field-relay')+['-nN','-o','ExitOnForwardFailure=yes','-o','LogLevel=DEBUG1']
        for name,port in self.local.items():
            if self.bound=='customer' or name=='drs':cmd+=['-L',f'127.0.0.1:{port}:127.0.0.1:{PORTS[name]}']
            else:cmd+=['-R',f'127.0.0.1:{PORTS[name]}:127.0.0.1:{port}']
        account='guest' if self.bound=='customer' else 'merchant'
        cmd+=['-p',str(listener.getsockname()[1]),account+'@127.0.0.1']
        direct=[('127.0.0.1',listener.getsockname()[1])]+[('127.0.0.1',v) for n,v in self.local.items() if self.bound!='customer' and n!='drs']
        cmd=restrict_ssh(cmd,direct)
        self.log=self.run/('relay-'+str(time.time_ns())+'.log')
        with self.log.open('xb') as out:self.tunnel=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=out,start_new_session=True)

    def transport(self):
        if not self.tunnel:return 'Waiting'
        if self.tunnel.poll() is not None:return 'Disconnected'
        raw=self.log.read_bytes()
        if b'Entering interactive session.' not in raw:return 'Connecting'
        for name,port in self.local.items():
            if self.bound=='customer' or name=='drs':
                mark=f'Local forwarding listening on 127.0.0.1 port {port}.'
            else:mark=f'remote forward success for: listen 127.0.0.1:{PORTS[name]}'
            if mark.encode() not in raw:return 'Connecting'
        return 'Connected'

    def reap(self,proc):
        if not proc:return
        if proc.poll() is None:proc.terminate()
        code=proc.wait()
        try:os.killpg(proc.pid,0)
        except ProcessLookupError:gone=True
        else:gone=False
        self.closed_children.append(dict(pid=proc.pid,status=code,group_gone=gone))
        g.require(gone,'field_transport_group_not_closed')

    def close_control(self):
        proc,self.control=self.control,None
        if proc:
            try:self.reap(proc)
            finally:
                if proc.stdin:proc.stdin.close()
                if proc.stdout:proc.stdout.close()

    def stop_tunnel(self):
        listener,self.bridge=self.bridge,None
        if listener:
            listener.close();self.bridge_thread.join()
        tasks=[self.tunnel,*self.streams];self.tunnel=None;self.streams.clear()
        errors=[]
        for proc in tasks:
            try:self.reap(proc)
            except (ValueError,OSError) as err:errors.append(str(err))
        if errors:raise ValueError('field_transport_cleanup_'+str(len(errors)))

    def end(self):
        errors=[]
        for action in (self.stop_tunnel,self.close_control):
            try:action()
            except (ValueError,OSError) as err:errors.append(str(err))
        if self.invite:
            g.exclusive(self.run,'closure-'+str(time.time_ns())+'.json',g.canonical(dict(children=self.closed_children,failures=errors)))
        self.closed_children=[]
        self.invite=self.bound=self.state=None
        self.receipts={};self.local={};self.error=None
        if errors:raise ValueError('field_cleanup_unconfirmed')
