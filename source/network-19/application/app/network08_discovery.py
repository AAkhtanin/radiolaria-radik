"""Independent metadata discovery, menu publisher and Green TCP recipient."""
import json
import os
import select
import time
from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver
from . import network08_menu as m,network08_transport as t
c=m.c
DRS_ROOT='root:green:portable_discovery'


def discovery(listener,context,cap,keys,*,scene=False):
    drs=LocalDRS(context.folder/'public_index');seen=set();events=[];count=0
    policy=m.policies(context.config['peers']['pizzeria']['public_keys'],transport_binding=context.sha,scene=scene)['recipient']
    latest = 0
    while True:
        stop=context.folder/'owner_stop.json'
        if stop.exists():
            c.require(c.decode(stop.read_bytes())==dict(instance=context.identity['instance'],op='STOP'),'tcp_drs_owner_stop')
            break
        if not select.select([listener],[],[],0.25)[0]:continue
        count+=1;c.require(count<=64,'portable_discovery_request_bound')
        frame=context.accept(listener,('pizzeria','customer'))
        if frame is None:continue
        try:
            context.current();msg=frame.receive('green.network08_discovery.v01',('REQUEST',));envelope=msg['value']
            # The untrusted sender label only selects a fixed expected public key;
            # it cannot create a role, grant or destination.
            role=envelope['value']['sender'];c.require(role in ('pizzeria','customer') and role==frame.peer,'portable_discovery_authenticated_sender')
            req=c.verify(envelope,context.config['peers'][role]['public_keys'],'NETWORK08_DISCOVERY_REQUEST',context.sha)
            c.shape(req,('version','run_id','sender','recipient','operation','value','nonce','issued_at','deadline','request_id'))
            c.require(req['version']=='green.network08_discovery_request.v01' and req['run_id']==context.config['run_id']
                and req['recipient']=='drs' and req['sender']==role,'tcp_discovery_request_identity')
            c.require(type(req['issued_at']) is int and type(req['deadline']) is int
                and req['issued_at']<=int(time.time())<req['deadline']<=req['issued_at']+60,'tcp_discovery_request_expired')
            c.hash_value(req['nonce']);c.require(req['request_id']=='tcpdiscovery:'+c.sha({k:v for k,v in req.items() if k!='request_id'})
                and req['request_id'] not in seen,'tcp_discovery_replay');seen.add(req['request_id'])
            if role=='pizzeria':
                c.require(req['operation']=='PUBLISH','tcp_discovery_publication_role');c.shape(req['value'],('descriptor',))
                descriptor=req['value']['descriptor'];pointer=c.check_pointer(descriptor,policy,int(time.time()),profile=m.profile())
                c.check_route(pointer,policy)
                if scene:
                    c.require(pointer['source_revision'] == latest + 1 and latest < 3, 'network10_discovery_sequence')
                review=m._review(DRS_ROOT,'tcp_publication',req['value'],dict(authenticated_publisher=True,
                    signed_public_pointer=True,metadata_only=True))
                c.require(review[2].decision=='ACCEPT','tcp_discovery_publication_root')
                resolver.write_semantic_record(drs,resolver.SemanticDRSRecordInput(record_id=pointer['pointer_id'],
                    domain='GREEN_TCP_MENU_DISCOVERY',content=dict(kind='menu_pointer',revision=pointer['source_revision'],
                        descriptor=descriptor),semantic_keys=('pizzeria','menu')))
                latest = pointer['source_revision']
                kind,value='ACK',dict(pointer_ref=pointer['pointer_id'])
            else:
                c.require(req['operation']=='DISCOVER','tcp_discovery_lookup_role');c.shape(req['value'],('revision',))
                selection = req['value']['revision']
                c.require((scene and selection == 'CURRENT') or (not scene and type(selection) is int and selection in (1,2)),
                    'tcp_discovery_revision')
                revision = latest if scene else selection
                found=resolver.resolve_semantic_candidates(drs,resolver.SemanticResolveQuery(query_id='query:portable_menu06:'+str(revision),
                    domain='GREEN_TCP_MENU_DISCOVERY',semantic_terms=('pizzeria','menu'),content_filters=dict(kind='menu_pointer',revision=revision),
                    require_root_review=True),layers=('work',))
                c.require(len(found.candidates)<=1,'tcp_discovery_unique')
                if not found.candidates:kind,value='NOT_FOUND',dict(revision=selection,reason='NO_PUBLISHED_REFERENCE')
                else:
                    descriptor=drs.read_record('work',found.candidates[0].record_id)['content']['descriptor']
                    c.check_pointer(descriptor,policy,int(time.time()),profile=m.profile());c.check_route(descriptor['value'],policy)
                    review=m._review(DRS_ROOT,'tcp_lookup',dict(request=req['request_id'],pointer=descriptor['value']['pointer_id']),
                        dict(authenticated_customer=True,metadata_only=True,current_signed_reference=True))
                    c.require(review[2].decision=='ACCEPT','tcp_discovery_lookup_root')
                    reference=m._save(context.folder/'resolutions'/(req['request_id'].split(':')[1]+'.json'),m.native.plain(found))
                    kind,value='FOUND',dict(descriptor=descriptor,resolver=dict(query_id=found.query_id,
                        candidate_record_ids=[x.record_id for x in found.candidates],report_sha256=reference['sha256']),
                        discovery_root=DRS_ROOT,root_decision=review[2].decision_id)
            response=dict(request_ref=req['request_id'],nonce=req['nonce'],recipient=role,run_id=context.config['run_id'],
                kind=kind,value=value,server_instance=context.identity['instance'])
            frame.send('green.network08_discovery.v01','RESPONSE',c.sign(cap,keys,'NETWORK08_DISCOVERY_RESPONSE',response,context.sha))
            if scene==m.WALLET_QUOTE and kind=='FOUND':
                from . import game_trace
                game_trace.mark(context.folder,'drs',context.config['run_id'],'discovery.matched',
                                value['descriptor']['value']['pointer_id'])
            events.append(dict(operation=req['operation'],sender=role,request_ref=req['request_id'],outcome=kind))
            m._save(context.folder/'requests'/(req['request_id'].split(':')[1]+'.json'),dict(request=envelope,response=response))
        finally:frame.close()
    result=dict(status='CLOSED_BY_DISCOVERY_OWNER',process_id=os.getpid(),events=events,addressed_bodies=0,
        provider_calls=0,orders=0,payments=0)
    m._save(context.folder/'result.json',result);return result
