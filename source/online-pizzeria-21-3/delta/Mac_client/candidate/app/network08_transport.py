"""Bounded direct TCP frames. Numeric owner-provisioned loopback peers only."""
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import struct
import stat
import ssl
from . import network08_identity as identity
import time
from hedgehog.external_drs import gate5_contracts_v01 as c


class OwnerStopped(Exception):pass


def endpoint(value):return identity.endpoint(value)


def peer_endpoint(peer):
    if peer['version']=='green.hosted_menu_directory.v01':
        from . import hosted_drs
        return hosted_drs.address(hosted_drs.identity(peer)['endpoint'])
    return endpoint(peer['endpoint'])


def verify_peer(peer,envelope,purpose,scope):
    if peer['version']=='green.hosted_menu_directory.v01':
        from . import hosted_drs
        return hosted_drs.verify(peer,envelope,purpose,scope)
    return c.verify(envelope,peer['public_keys'],purpose,scope)


class Frame:
    def __init__(self,sock,folder,peer,context):
        self.context=context
        self.capture_plaintext=context.capture_plaintext
        self.sock,self.folder,self.peer=sock,Path(folder),peer;self.folder.mkdir(parents=True,exist_ok=True)
        self.sent=self.received=self.sent_bytes=self.received_bytes=0;self.started_ns=time.monotonic_ns()
        c.require(stat.S_ISSOCK(os.fstat(sock.fileno()).st_mode) and sock.family==socket.AF_INET
            and sock.type==socket.SOCK_STREAM,'tcp_actual_socket_descriptor')
        self.local=sock.getsockname();self.remote=sock.getpeername()
        c.require(isinstance(sock,ssl.SSLSocket) and sock.version()=='TLSv1.3','portable_authenticated_tls13_socket')
        self.peer_certificate_sha256=identity.sha(sock.getpeercert(binary_form=True))
        c.require(self.peer_certificate_sha256==context.config['peers'][peer]['tls_sha256'],'portable_connected_peer_certificate')
        self.peer_native_sha256=c.sha(context.config['peers'][peer]['public_keys']);self.roster_sha256=context.sha;self.negotiated_version=sock.version()
        self.cipher=sock.cipher();self.descriptor_mode=os.fstat(sock.fileno()).st_mode
    def send(self,version,kind,value,*,limit=c.WIRE_MAX):
        self.context.current()
        from . import purchase_trace as trace
        extension=trace.optional(trace.outgoing,self,version,kind,value) or {}
        raw=c.canonical(dict(version=version,kind=kind,value=value,**extension));c.require(len(raw)<=limit,'tcp_frame_bound')
        self.sent+=1;self.sent_bytes+=len(raw)
        if self.capture_plaintext:(self.folder/('sent_%03d.json'%self.sent)).write_bytes(raw)
        self.context.current();self.sock.sendall(struct.pack('!I',len(raw))+raw)
    def exact(self,size):
        raw=b''
        while len(raw)<size:
            if not self.sock.pending():c.require(select.select([self.sock],[],[],60)[0],'tcp_external_frame_wait')
            part=self.sock.recv(size-len(raw))
            if not part:raise EOFError('tcp_peer_closed_without_complete_frame')
            raw+=part
        return raw
    def receive(self,version,kinds,*,limit=c.WIRE_MAX):
        return self.receive_typed({version:kinds},limit=limit)
    def receive_typed(self,domains,*,limit=c.WIRE_MAX):
        size=struct.unpack('!I',self.exact(4))[0];c.require(0<size<=limit,'tcp_frame_bound')
        raw=self.exact(size);self.context.current();msg=c.decode(raw)
        if not self.capture_plaintext:c.require(raw==c.canonical(msg),'wallet_wire_noncanonical')
        from . import purchase_trace as trace
        trace.optional(trace.incoming,self,msg)
        c.shape(msg,('version','kind','value'))
        c.require(msg['version'] in domains and msg['kind'] in domains[msg['version']],'tcp_frame_domain')
        self.received+=1;self.received_bytes+=len(raw)
        if self.capture_plaintext:(self.folder/('received_%03d.json'%self.received)).write_bytes(raw)
        return msg
    def close(self):
        from . import purchase_trace as trace
        trace.optional(trace.rpc_closed,self)
        try:
            record=dict(version='green.network08_tls_observation.v01',process_id=os.getpid(),peer_role=self.peer,
                local_address=list(self.local),remote_address=list(self.remote),family=int(self.sock.family),socket_type=int(self.sock.type),
                descriptor_mode=self.descriptor_mode,started_monotonic_ns=self.started_ns,finished_monotonic_ns=time.monotonic_ns(),
                transport='MUTUAL_TLS',negotiated_version=self.negotiated_version,cipher=list(self.cipher),
                peer_certificate_sha256=self.peer_certificate_sha256,peer_native_keys_sha256=self.peer_native_sha256,
                roster_sha256=self.roster_sha256,sent_frames=self.sent,received_frames=self.received,
                sent_bytes=self.sent_bytes,received_bytes=self.received_bytes,inherited_peer_fds=[],provider_calls=0)
            (self.folder/'transport.json').write_bytes(c.canonical(record))
        except BaseException as error:
            try:self.context.secondary('TLS_OBSERVATION',error)
            except BaseException:pass
        finally:
            try:self.sock.close()
            except BaseException as error:
                try:self.context.secondary('TLS_CLOSE',error)
                except BaseException:pass


class Context:
    def __init__(self,folder,config,identity_value,cap,keys,*,capture_plaintext=True):
        self.folder,self.config,self.identity=Path(folder),config,identity_value
        self.cap,self.keys=cap,keys
        self.capture_plaintext=capture_plaintext
        self.frame_prefix='' if capture_plaintext else os.urandom(12).hex()+'_'
        self.raw=c.canonical(config);self.own_raw=c.canonical(identity_value);self.sha=c.sha(config);self.sequence=0;self.refusal_sequence=0;self.secondary_reporting=[]
        self.cert_bytes=identity.read(self.folder/'tls_certificate.pem')
        self.key_bytes=identity.read(self.folder/'private/tls_key.pem',private=True)
        outbound=dict(customer=('drs','pizzeria','bank','kitchen'),pizzeria=('drs',),drs=(),bank=(),kitchen=())[identity_value['role']]
        self.clients={peer:self.tls(False,(peer,)) for peer in outbound if peer in config['peers']}
        self.server=self.tls(True,tuple(peer for peer in config['peers'] if peer!=identity_value['role']))
    def tls(self,server,peers):
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
        if not server:ctx.check_hostname=False
        ctx.verify_mode=ssl.CERT_REQUIRED;ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        ctx.keylog_filename=None;ctx.options|=ssl.OP_NO_TICKET
        if server:ctx.num_tickets=0
        ctx.load_verify_locations(cadata=''.join(self.config['peers'][role]['tls_certificate_pem'] for role in peers))
        # Paths are fixed, owned, regular, no-follow, exact held identity bytes;
        # actual peer DER is checked after TLS, before any application frame.
        c.require(identity.read(self.folder/'tls_certificate.pem')==self.cert_bytes
            and identity.read(self.folder/'private/tls_key.pem',private=True)==self.key_bytes,'portable_tls_acquisition_changed')
        ctx.load_cert_chain(str(self.folder/'tls_certificate.pem'),str(self.folder/'private/tls_key.pem'))
        return ctx
    def current(self):
        from . import network08_menu as m
        c.require(c.canonical(self.config)==self.raw and c.canonical(self.identity)==self.own_raw,'portable_current_transport_object_changed')
        grant=m.current_owner_scope()
        c.require(grant['public_config_sha256']==self.sha and grant['key_id']==self.cap.key_id,'portable_context_current_scope_binding')
        return grant
    def payload(self,nonce):
        return dict(version='green.network08_session_hello.v01',role=self.identity['role'],root=self.identity['root'],
            installation_id=self.identity['installation_id'],instance=self.identity['instance'],run_id=self.config['run_id'],
            source_build=self.config['source_build'],public_keys=self.identity['public_keys'],nonce=nonce)
    def verify_hello(self,envelope,role,nonce=None):
        peer=self.config['peers'][role]
        body=verify_peer(peer,envelope,'NETWORK08_SESSION_HELLO',self.sha)
        c.shape(body,('version','role','root','installation_id','instance','run_id','source_build','public_keys','nonce'))
        c.require(body['version']=='green.network08_session_hello.v01' and all(body[n]==peer[n] for n in
            ('role','root','installation_id','instance','run_id','source_build','public_keys')),'portable_tls_native_session_join')
        c.hash_value(body['nonce'])
        if nonce is not None:c.require(body['nonce']==nonce,'portable_hello_nonce')
        return body
    def refusal(self,error,peer):
        self.refusal_sequence+=1
        value=dict(version='green.network08_tls_refusal.v01',peer_role=peer,error_class=type(error).__name__,
            code=error.args[0] if self.capture_plaintext and type(error) is ValueError else 'TLS_HANDSHAKE_OR_CERTIFICATE_REFUSED',
            observed_monotonic_ns=time.monotonic_ns(),accepted_application_frames=0,new_drafts=0,provider_calls=0)
        target=self.folder/'tls_refusals';target.mkdir(exist_ok=True)
        (target/(str(time.monotonic_ns())+'_'+str(self.refusal_sequence)+'.json')).write_bytes(c.canonical(value))
    def secondary(self,phase,error):
        value=dict(status='SECONDARY_REPORTING_FAILURE',phase=phase,error_class=type(error).__name__)
        self.secondary_reporting.append(value)
        try:print(json.dumps(value),file=__import__('sys').stderr,flush=True)
        except BaseException:pass
    def failed(self,error,peer,frame,sock):
        # Primary TLS refusal survives evidence failure; always close our socket.
        try:self.refusal(error,peer)
        except BaseException as secondary:self.secondary('TLS_REFUSAL',secondary)
        finally:
            try:
                if frame is not None:
                    try:frame.close()
                    finally:frame.sock.close()
                elif sock is not None:sock.close()
            except BaseException as secondary:self.secondary('TLS_CLOSE',secondary)
    @staticmethod
    def route(endpoint):
        return endpoint
    def connect(self,peer):
        self.current();target=self.route(peer_endpoint(self.config['peers'][peer]));sock=None;frame=None
        try:
            sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM);sock.settimeout(60);sock.connect(target)
            sock=self.clients[peer].wrap_socket(sock,server_hostname=None)
            c.require(sock.getpeername()==target,'portable_owner_pinned_connection')
            self.sequence+=1;frame=Frame(sock,self.folder/'tls'/(self.frame_prefix+'%03d_%s'%(self.sequence,peer)),peer,self)
            nonce=os.urandom(32).hex()
            frame.send('green.network08_hello.v01','HELLO',c.sign(self.cap,self.keys,'NETWORK08_SESSION_HELLO',self.payload(nonce),self.sha))
            msg=frame.receive('green.network08_hello.v01',('HELLO_ACK',));self.verify_hello(msg['value'],peer,nonce);self.current()
            return frame
        except BaseException as error:
            self.failed(error,peer,frame,sock);raise
    def accept(self,listener,allowed):
        self.current();sock,address=listener.accept();frame=None
        try:
            sock.settimeout(60);sock=self.server.wrap_socket(sock,server_side=True)
            fp=identity.sha(sock.getpeercert(binary_form=True))
            peers=[role for role in allowed if self.config['peers'][role]['tls_sha256']==fp]
            c.require(len(peers)==1,'portable_unapproved_tls_role');peer=peers[0]
            self.sequence+=1;frame=Frame(sock,self.folder/'tls'/(self.frame_prefix+'accepted_%03d_%s'%(self.sequence,peer)),peer,self)
            msg=frame.receive('green.network08_hello.v01',('HELLO',));hello=self.verify_hello(msg['value'],peer)
            frame.send('green.network08_hello.v01','HELLO_ACK',c.sign(self.cap,self.keys,'NETWORK08_SESSION_HELLO',self.payload(hello['nonce']),self.sha))
            self.current();return frame
        except (ssl.SSLError,OSError,ValueError,EOFError) as error:
            self.failed(error,'UNAPPROVED_INBOUND',frame,sock);return None


class GateClient:
    def __init__(self,context):self.context=context;self.frame=None
    def send(self,kind,value):
        c.require(kind=='REQUEST' and self.frame is None,'tcp_gate_request_only')
        self.frame=self.context.connect('pizzeria')
        try:self.frame.send('green.network08_gate5.v01',kind,value)
        except BaseException as error:
            self.context.failed(error,'pizzeria',self.frame,None);self.frame=None;raise
    def receive(self):
        frame=self.frame;c.require(frame is not None,'tcp_gate_pending')
        try:return frame.receive('green.network08_gate5.v01',('POINTER','STATUS','BUNDLE','CLOSED','ERROR'))
        finally:frame.close();self.frame=None


class GateServer:
    def __init__(self,listener,context,*,owner_view=None, owner_step=None):
        self.owner_step=owner_step
        self.owner_view=owner_view
        self.listener,self.context=listener,context;self.frame=None;self.sequence=0;self.updated=False
        self.read_fd=listener.fileno()
    def receive(self):
        while True:
            if (self.context.folder/'tariff_owner_request.json').is_file():
                from .settlement_tariff import control
                control(self.context.folder,'pizzeria',self.context)
            stop=self.context.folder/'owner_stop.json'
            if stop.exists():
                value=c.decode(stop.read_bytes());c.require(value==dict(instance=self.context.identity['instance'],op='STOP'),
                    'tcp_owner_stop_binding');raise OwnerStopped()
            if self.owner_view is not None and select.select([self.owner_view],[],[],0)[0]:
                self.owner_view.handle_request()
            if self.owner_step is not None:self.owner_step()
            update=self.context.folder/'owner_publish_next.json'
            if self.owner_view is None and update.exists() and not self.updated:
                self.context.current();value=c.decode(update.read_bytes());c.require(value==dict(instance=self.context.identity['instance'],op='PUBLISH_REVISION_2'),
                    'tcp_publisher_owner_control_binding');self.updated=True
                return dict(kind='OWNER_PUBLISH_NEXT',value=value)
            # Poll only local owner controls; this is not an operation deadline.
            if not select.select([self.listener],[],[],0.25)[0]:continue
            self.frame=self.context.accept(self.listener,('customer',))
            if self.frame is None:continue
            msg=self.frame.receive('green.network08_gate5.v01',('REQUEST',))
            c.require(msg['value']['value']['op'] in ('STATUS','FETCH'),'tcp_peer_cannot_publish_or_stop_owner')
            c.require(self.frame.peer=='customer','portable_gate_tls_sender')
            self.context.current();return msg
    def send(self,kind,value):
        frame=self.frame;c.require(frame is not None,'tcp_server_pending')
        try:frame.send('green.network08_gate5.v01',kind,value)
        finally:frame.close();self.frame=None


class DiscoveryClient:
    def __init__(self,context,cap,keys,role):self.context,self.cap,self.keys,self.role=context,cap,keys,role;self.pending=None
    def send(self,kind,value):
        c.require((self.role,kind) in (('pizzeria','PUBLISH'),('customer','DISCOVER')),'tcp_discovery_role_operation')
        self.trace_started=time.time_ns()
        now=int(time.time());request=dict(version='green.network08_discovery_request.v01',run_id=self.context.config['run_id'],
            sender=self.role,recipient='drs',operation=kind,value=value,nonce=os.urandom(32).hex(),issued_at=now,deadline=now+60)
        request['request_id']='tcpdiscovery:'+c.sha(request)
        try:
            frame=self.context.connect('drs')
        except OSError as error:
            if self.context.config['peers']['drs']['version']=='green.hosted_menu_directory.v01':
                raise ValueError('hosted_discovery_unavailable') from error
            raise
        try:frame.send('green.network08_discovery.v01','REQUEST',c.sign(self.cap,self.keys,'NETWORK08_DISCOVERY_REQUEST',request,self.context.sha))
        except BaseException as error:self.context.failed(error,'drs',frame,None);raise
        self.pending=frame,request
    def receive(self):
        frame,request=self.pending
        try:
            msg=frame.receive('green.network08_discovery.v01',('RESPONSE',));self.context.current()
            body=verify_peer(self.context.config['peers']['drs'],msg['value'],'NETWORK08_DISCOVERY_RESPONSE',self.context.sha)
            c.shape(body,('request_ref','nonce','recipient','run_id','kind','value','server_instance'))
            c.require((body['request_ref'],body['nonce'],body['recipient'],body['run_id'],body['server_instance'])==
                (request['request_id'],request['nonce'],self.role,self.context.config['run_id'],self.context.config['peers']['drs']['instance']),
                'tcp_discovery_response_binding')
            c.require(int(time.time())<request['deadline'],'tcp_discovery_response_expired')
            value=body['value']
            if request['operation']=='PUBLISH':
                c.shape(value,('pointer_ref',))
                c.require(body['kind']=='ACK' and value['pointer_ref']==request['value']['descriptor']['value']['pointer_id'],
                    'tcp_discovery_publication_ack')
            elif body['kind']=='FOUND':
                from . import network08_menu as menu
                c.shape(value,('descriptor','resolver','discovery_root','root_decision'))
                c.shape(value['descriptor'],('value','commitment','signature'))
                pointer=value['descriptor']['value'];c.validate('pointer',pointer,profile=menu.profile())
                c.shape(value['resolver'],('query_id','candidate_record_ids','report_sha256'))
                selection = request['value']['revision']
                revision = pointer['source_revision']
                c.require((revision == selection or selection == 'CURRENT' and revision in (1,*menu.SHARED_MENU_REVISIONS))
                    and value['resolver']['query_id']=='query:portable_menu06:'+str(revision)
                    and value['resolver']['candidate_record_ids']==[pointer['pointer_id']]
                    and value['discovery_root']=='root:green:portable_discovery','tcp_discovery_found_binding')
                c.hash_value(value['resolver']['report_sha256']);c.ref(value['root_decision'])
            else:
                c.shape(value,('revision','reason'))
                c.require(body['kind']=='NOT_FOUND' and value==dict(revision=request['value']['revision'],reason='NO_PUBLISHED_REFERENCE'),
                    'tcp_discovery_response_domain')
            if self.context.config['peers']['drs']['version']=='green.hosted_menu_directory.v01':
                from .network08_menu import _save
                _save(self.context.folder/'hosted_receipts'/(request['request_id'].split(':')[1]+'.json'),
                      dict(request=request,response=msg['value'],roster=self.context.sha))
            if body['kind']=='FOUND':
                from . import purchase_trace as trace
                trace.optional(trace.discovery,request,msg['value'],value['descriptor']['value']['pointer_id'],self.trace_started)
            return dict(kind=body['kind'],value=value)
        finally:frame.close();self.pending=None
