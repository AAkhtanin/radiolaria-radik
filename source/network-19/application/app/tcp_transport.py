"""Bounded direct TCP frames. Numeric owner-provisioned loopback peers only."""
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import struct
import stat
import time
from hedgehog.external_drs import gate5_contracts_v01 as c


class OwnerStopped(Exception):pass


def endpoint(value):
    c.shape(value,('host','port'))
    c.require(value['host']=='127.0.0.1' and type(value['port']) is int and 1<=value['port']<=65535,
        'tcp_numeric_loopback_endpoint')
    return value['host'],value['port']


class Frame:
    def __init__(self,sock,folder,peer):
        self.sock,self.folder,self.peer=sock,Path(folder),peer;self.folder.mkdir(parents=True,exist_ok=True)
        self.sent=self.received=self.sent_bytes=self.received_bytes=0;self.started_ns=time.monotonic_ns()
        c.require(stat.S_ISSOCK(os.fstat(sock.fileno()).st_mode) and sock.family==socket.AF_INET
            and sock.type==socket.SOCK_STREAM,'tcp_actual_socket_descriptor')
        self.local=sock.getsockname();self.remote=sock.getpeername()
        c.require(self.local[0]==self.remote[0]=='127.0.0.1','tcp_connected_loopback_only')
    def send(self,version,kind,value):
        raw=c.canonical(dict(version=version,kind=kind,value=value));c.require(len(raw)<=c.WIRE_MAX,'tcp_frame_bound')
        self.sent+=1;self.sent_bytes+=len(raw)
        (self.folder/('sent_%03d.json'%self.sent)).write_bytes(raw)
        self.sock.sendall(struct.pack('!I',len(raw))+raw)
    def exact(self,size):
        raw=b''
        while len(raw)<size:
            c.require(select.select([self.sock],[],[],60)[0],'tcp_external_frame_wait')
            part=self.sock.recv(size-len(raw))
            if not part:raise EOFError('tcp_peer_closed_without_complete_frame')
            raw+=part
        return raw
    def receive(self,version,kinds):
        size=struct.unpack('!I',self.exact(4))[0];c.require(0<size<=c.WIRE_MAX,'tcp_frame_bound')
        raw=self.exact(size);msg=c.decode(raw);c.shape(msg,('version','kind','value'))
        c.require(msg['version']==version and msg['kind'] in kinds,'tcp_frame_domain')
        self.received+=1;self.received_bytes+=len(raw)
        (self.folder/('received_%03d.json'%self.received)).write_bytes(raw)
        return msg
    def close(self):
        record=dict(version='green.loopback_tcp_observation.v01',process_id=os.getpid(),peer_role=self.peer,
            local_address=list(self.local),remote_address=list(self.remote),family=int(self.sock.family),socket_type=int(self.sock.type),
            descriptor_mode=os.fstat(self.sock.fileno()).st_mode,started_monotonic_ns=self.started_ns,finished_monotonic_ns=time.monotonic_ns(),transport='TCP',
            sent_frames=self.sent,received_frames=self.received,sent_bytes=self.sent_bytes,received_bytes=self.received_bytes,
            inherited_peer_fds=[],provider_calls=0)
        (self.folder/'transport.json').write_bytes(c.canonical(record));self.sock.close()


class Context:
    def __init__(self,folder,config,identity):
        self.folder,self.config,self.identity=Path(folder),config,identity
        self.raw=c.canonical(config);self.sha=c.sha(config);self.sequence=0
    def current(self):
        from . import tcp_menu as m
        c.require((self.folder/'public_peers.json').read_bytes()==self.raw,'tcp_public_provision_changed')
        return m.current_owner_scope()
    def connect(self,peer):
        self.current();target=endpoint(self.config['peers'][peer]['endpoint'])
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM);sock.connect(target)
        c.require(sock.getpeername()==target,'tcp_owner_pinned_connection')
        self.sequence+=1;return Frame(sock,self.folder/'tcp'/('%03d_%s'%(self.sequence,peer)),peer)


class GateClient:
    def __init__(self,context):self.context=context;self.frame=None
    def send(self,kind,value):
        c.require(kind=='REQUEST' and self.frame is None,'tcp_gate_request_only')
        self.frame=self.context.connect('pizzeria');self.frame.send('green.tcp_gate5.v01',kind,value)
    def receive(self):
        frame=self.frame;c.require(frame is not None,'tcp_gate_pending')
        try:return frame.receive('green.tcp_gate5.v01',('POINTER','STATUS','BUNDLE','CLOSED','ERROR'))
        finally:frame.close();self.frame=None


class GateServer:
    def __init__(self,listener,context):
        self.listener,self.context=listener,context;self.frame=None;self.sequence=0;self.updated=False
        self.read_fd=listener.fileno()
    def receive(self):
        while True:
            stop=self.context.folder/'owner_stop.json'
            if stop.exists():
                value=c.decode(stop.read_bytes());c.require(value==dict(instance=self.context.identity['instance'],op='STOP'),
                    'tcp_owner_stop_binding');raise OwnerStopped()
            update=self.context.folder/'owner_publish_next.json'
            if update.exists() and not self.updated:
                self.context.current();value=c.decode(update.read_bytes());c.require(value==dict(instance=self.context.identity['instance'],op='PUBLISH_REVISION_2'),
                    'tcp_publisher_owner_control_binding');self.updated=True
                return dict(kind='OWNER_PUBLISH_NEXT',value=value)
            # Poll only local owner controls; this is not an operation deadline.
            if not select.select([self.listener],[],[],0.25)[0]:continue
            sock,address=self.listener.accept();c.require(address[0]=='127.0.0.1','tcp_accept_loopback')
            self.sequence+=1;self.frame=Frame(sock,self.context.folder/'tcp'/('accepted_%03d'%self.sequence),'customer')
            msg=self.frame.receive('green.tcp_gate5.v01',('REQUEST',))
            c.require(msg['value']['value']['op'] in ('STATUS','FETCH'),'tcp_peer_cannot_publish_or_stop_owner')
            self.context.current();return msg
    def send(self,kind,value):
        frame=self.frame;c.require(frame is not None,'tcp_server_pending')
        try:frame.send('green.tcp_gate5.v01',kind,value)
        finally:frame.close();self.frame=None


class DiscoveryClient:
    def __init__(self,context,cap,keys,role):self.context,self.cap,self.keys,self.role=context,cap,keys,role;self.pending=None
    def send(self,kind,value):
        c.require((self.role,kind) in (('pizzeria','PUBLISH'),('customer','DISCOVER')),'tcp_discovery_role_operation')
        now=int(time.time());request=dict(version='green.tcp_discovery_request.v01',run_id=self.context.config['run_id'],
            sender=self.role,recipient='drs',operation=kind,value=value,nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
        request['request_id']='tcpdiscovery:'+c.sha(request)
        frame=self.context.connect('drs');frame.send('green.tcp_discovery.v01','REQUEST',
            c.sign(self.cap,self.keys,'TCP_DISCOVERY_REQUEST',request,self.context.sha));self.pending=frame,request
    def receive(self):
        frame,request=self.pending
        try:
            msg=frame.receive('green.tcp_discovery.v01',('RESPONSE',));self.context.current()
            body=c.verify(msg['value'],self.context.config['peers']['drs']['public_keys'],'TCP_DISCOVERY_RESPONSE',self.context.sha)
            c.shape(body,('request_ref','nonce','recipient','run_id','kind','value','server_process_id'))
            c.require((body['request_ref'],body['nonce'],body['recipient'],body['run_id'],body['server_process_id'])==
                (request['request_id'],request['nonce'],self.role,self.context.config['run_id'],self.context.config['peers']['drs']['process_id']),
                'tcp_discovery_response_binding')
            c.require(int(time.time())<request['deadline'],'tcp_discovery_response_expired')
            value=body['value']
            if request['operation']=='PUBLISH':
                c.shape(value,('pointer_ref',))
                c.require(body['kind']=='ACK' and value['pointer_ref']==request['value']['descriptor']['value']['pointer_id'],
                    'tcp_discovery_publication_ack')
            elif body['kind']=='FOUND':
                from . import tcp_menu as menu
                c.shape(value,('descriptor','resolver','discovery_root','root_decision'))
                c.shape(value['descriptor'],('value','commitment','signature'))
                pointer=value['descriptor']['value'];c.validate('pointer',pointer,profile=menu.profile())
                c.shape(value['resolver'],('query_id','candidate_record_ids','report_sha256'))
                c.require(pointer['source_revision']==request['value']['revision']
                    and value['resolver']['query_id']=='query:tcp_menu05:'+str(request['value']['revision'])
                    and value['resolver']['candidate_record_ids']==[pointer['pointer_id']]
                    and value['discovery_root']=='root:green:tcp_discovery','tcp_discovery_found_binding')
                c.hash_value(value['resolver']['report_sha256']);c.ref(value['root_decision'])
            else:
                c.shape(value,('revision','reason'))
                c.require(body['kind']=='NOT_FOUND' and value==dict(revision=request['value']['revision'],reason='NO_PUBLISHED_REFERENCE'),
                    'tcp_discovery_response_domain')
            return dict(kind=body['kind'],value=value)
        finally:frame.close();self.pending=None
