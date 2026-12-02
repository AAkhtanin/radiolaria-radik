"""Finite local discovery domain over inherited pipes, separate from Gate5 delivery."""
import os
import select
import struct
from hedgehog.external_drs import gate5_contracts_v01 as c
from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver
from . import game_menu as menu


def validate_message(kind,value):
    """Closed discovery domain: no addressed body or unqualified report payload."""
    if kind in ('PUBLISH','FOUND'):
        c.shape(value,('descriptor',) if kind=='PUBLISH' else
            ('descriptor','resolver','discovery_root','root_decision'))
        descriptor=value['descriptor'];c.shape(descriptor,('value','commitment','signature'))
        c.validate('pointer',descriptor['value'],profile=menu.profile())
        if kind=='FOUND':
            projection=value['resolver'];c.shape(projection,('query_id','candidate_record_ids','report_sha256'))
            pointer=descriptor['value']
            c.require(projection['query_id']=='query:game_menu02:'+str(pointer['source_revision'])
                and projection['candidate_record_ids']==[pointer['pointer_id']], 'menu_discovery_resolution_join')
            c.hash_value(projection['report_sha256']);c.ref(value['root_decision'])
            c.require(value['discovery_root']=='root:green:game_discovery','menu_discovery_root')
    elif kind=='ACK':
        c.shape(value,('pointer_ref',));c.ref(value['pointer_ref'])
    elif kind=='DISCOVER':
        c.shape(value,('revision',));c.require(type(value['revision']) is int and value['revision'] in (1,2),'menu_discovery_revision')
    elif kind in ('CLOSE','CLOSED'):
        c.shape(value,('role',));c.require(value['role'] in ('pizzeria','customer'),'menu_discovery_close_role')
    else:raise ValueError('menu_discovery_kind')


class DiscoveryChannel:
    KINDS=('PUBLISH','DISCOVER','FOUND','ACK','CLOSE','CLOSED')
    def __init__(self,read_fd,write_fd):
        self.read_fd,self.write_fd=read_fd,write_fd
    def send(self,kind,value):
        c.require(kind in self.KINDS,'menu_discovery_kind')
        validate_message(kind,value)
        raw=c.canonical(dict(version='green.menu_discovery.v01',kind=kind,value=value))
        c.require(len(raw)<=c.WIRE_MAX,'menu_discovery_bound')
        data=struct.pack('>I',len(raw))+raw
        while data:
            n=os.write(self.write_fd,data);c.require(n>0,'menu_discovery_write');data=data[n:]
    def read(self,size):
        raw=b''
        while len(raw)<size:
            # External IPC wait, distinct from a local engineering-work deadline.
            c.require(select.select([self.read_fd],[],[],60)[0],'menu_discovery_ipc_wait')
            chunk=os.read(self.read_fd,size-len(raw))
            if not chunk:raise EOFError('menu_discovery_eof')
            raw+=chunk
        return raw
    def receive(self):
        size=struct.unpack('>I',self.read(4))[0];c.require(0<size<=c.WIRE_MAX,'menu_discovery_bound')
        msg=c.decode(self.read(size));c.shape(msg,('version','kind','value'))
        c.require(msg['version']=='green.menu_discovery.v01' and msg['kind'] in self.KINDS,'menu_discovery_domain')
        validate_message(msg['kind'],msg['value'])
        return msg


def serve(folder,producer,customer,policy,own_root):
    """Stores only signed public pointers. Its Root never grants body release."""
    drs=LocalDRS(folder/'public_index');closed=set();events=[]
    channels={'pizzeria':producer,'customer':customer}
    for _ in range(16):
        active={ch.read_fd:role for role,ch in channels.items() if role not in closed}
        c.require(active,'menu_discovery_active')
        ready=select.select(list(active),[],[],None)[0];c.require(ready,'menu_discovery_ipc_wait')
        for fd in ready:
            role=active[fd];ch=channels[role];msg=ch.receive();kind=msg['kind'];value=msg['value']
            if kind=='CLOSE':
                c.require(value==dict(role=role),'menu_discovery_close_identity')
                closed.add(role);ch.send('CLOSED',dict(role=role));continue
            c.require((role,kind) in (('pizzeria','PUBLISH'),('customer','DISCOVER')),'menu_discovery_origin_operation')
            if kind=='PUBLISH':
                c.shape(value,('descriptor',));pointer=c.check_pointer(value['descriptor'],policy,int(menu.time.time()),profile=menu.profile())
                c.check_route(pointer,policy)
                # Exact shape excludes addressed body, private source and price fields.
                review=menu._review(own_root,'discovery_publication',value,
                    dict(signed_pointer=True,public_reference_only=True,owned_channel=role=='pizzeria'))
                c.require(review[2].decision=='ACCEPT','menu_discovery_publication_refused')
                resolver.write_semantic_record(drs,resolver.SemanticDRSRecordInput(record_id=pointer['pointer_id'],
                    domain='GREEN_GAME_MENU_DISCOVERY',content=dict(kind='menu_pointer',revision=pointer['source_revision'],
                        descriptor=value['descriptor']),semantic_keys=('pizzeria','menu')))
                events.append(dict(operation=kind,revision=pointer['source_revision'],pointer_ref=pointer['pointer_id'],
                    root_decision=review[2].decision_id))
                ch.send('ACK',dict(pointer_ref=pointer['pointer_id']))
            else:
                c.shape(value,('revision',));c.require(type(value['revision']) is int and value['revision'] in (1,2),'menu_discovery_revision')
                found=resolver.resolve_semantic_candidates(drs,resolver.SemanticResolveQuery(
                    query_id='query:game_menu02:'+str(value['revision']),domain='GREEN_GAME_MENU_DISCOVERY',semantic_terms=('pizzeria','menu'),
                    content_filters=dict(kind='menu_pointer',revision=value['revision']),require_root_review=True),layers=('work',))
                c.require(len(found.candidates)==1,'menu_discovery_unique')
                row=drs.read_record('work',found.candidates[0].record_id)
                descriptor=row['content']['descriptor']
                c.check_pointer(descriptor,policy,int(menu.time.time()),profile=menu.profile())
                review=menu._review(own_root,'discovery_lookup',dict(revision=value['revision'],record_id=found.candidates[0].record_id),
                    dict(owned_customer=role=='customer',metadata_only=True))
                c.require(review[2].decision=='ACCEPT','menu_discovery_lookup_refused')
                events.append(dict(operation=kind,pointer_ref=descriptor['value']['pointer_id'],root_decision=review[2].decision_id))
                resolution=menu.native.plain(found)
                resolution_ref=menu._save(folder/'resolutions'/(str(value['revision'])+'.json'),resolution)
                ch.send('FOUND',dict(descriptor=descriptor,resolver=dict(
                    query_id='query:game_menu02:'+str(value['revision']),
                    candidate_record_ids=[x.record_id for x in found.candidates],
                    report_sha256=resolution_ref['sha256']),
                    discovery_root=own_root,root_decision=review[2].decision_id))
        if len(closed)==2:
            result=dict(status='CLOSED',process_id=os.getpid(),published=2,lookups=2,events=events,
                addressed_bodies=0,provider_calls=0)
            menu._save(folder/'result.json',result);return result
    raise ValueError('menu_discovery_message_budget')
