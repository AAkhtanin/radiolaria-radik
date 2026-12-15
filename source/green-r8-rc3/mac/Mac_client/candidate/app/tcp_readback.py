"""Fresh passive customer draft verification; no signer, Root or network restored."""
import hashlib
import json
import os
from pathlib import Path
import sys
from config import menu_cli


def run(build,folder):
    folder=Path(folder).absolute()
    if folder.resolve()!=folder or folder.is_symlink():raise ValueError('tcp_read_owned_case')
    menu_cli.fence(folder,{0,1,2});menu_cli.install_native(build)
    def passive(event,args):
        if event=='open':
            mode,flags=args[1:3]
            if type(mode) is str and any(x in mode for x in 'wax+') or type(flags) is int and flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):
                raise PermissionError('tcp_readback_no_write')
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.mkdir','os.remove','os.rename','os.symlink','os.link'):
            raise PermissionError('tcp_readback_no_effect')
    sys.addaudithook(passive)
    from app import tcp_menu as m
    c=m.c;before={p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file()}
    config=c.decode((folder/'public_peers.json').read_bytes());result=c.decode((folder/'result.json').read_bytes())
    policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))['recipient'];summaries=[]
    for draft in result['drafts']:
        revision=draft['output']['source_revision'];raw=(folder/('revision_'+str(revision))/'accepted.json').read_bytes();w=json.loads(raw)
        if len(raw)!=draft['witness_ref']['size_bytes'] or hashlib.sha256(raw).hexdigest()!=draft['witness_ref']['sha256']:raise ValueError('tcp_read_witness_bytes')
        value=dict(draft);identity=value.pop('draft_id')
        c.require(draft['draft_id']=='draft:'+c.sha(value) and c.decode((folder/'drafts'/(identity.split(':')[1]+'.json')).read_bytes())==draft,
            'tcp_read_exact_saved_draft')
        original_work=json.loads((folder/('revision_'+str(revision))/'native_work.json').read_bytes())
        c.require(w['work']==original_work,'tcp_read_original_native_return')
        record=w['import_record'];checked=c.check_bundle(record['bundle'],record['descriptor'],record['request'],record['status'],
            policy,w['use_time'],{}, {},profile=m.profile())
        c.require(draft['version']=='green.tcp_menu_draft.v01' and w['actual_output']==w['work']['output']==draft['output']
            and w['work']['artifact']['artifact_id']==draft['consumed_work_ref'] and w['work']['provider_calls']==0,
            'tcp_read_actual_consumption')
        c.require(draft['offer_pointer_ref']==record['descriptor']['value']['pointer_id']
            and draft['offer_body_sha256']==c.sha(record['bundle']['body'])
            and draft['import_ref']==record['candidate']['import_id']
            and draft['request_ref']==record['request']['request_id']
            and draft['root_decision_ref']==w['final_draft_root']['result']['decision_id'],
            'tcp_read_draft_causal_refs')
        c.require(draft['output']['unit_price_minor']==checked['body']['offer']['unit_price_minor']
            and draft['output']['amount_minor']==c.mul(draft['output']['quantity'],checked['body']['offer']['unit_price_minor'])
            and not draft['order_submitted'] and not draft['payment_requested'],'tcp_read_received_price')
        summaries.append(dict(draft_id=draft['draft_id'],source_revision=revision,amount_minor=draft['output']['amount_minor'],
            consumed_work_ref=draft['consumed_work_ref'],pointer_ref=draft['offer_pointer_ref']))
    discovery=[];direct=[]
    for path in sorted((folder/'tcp').iterdir()):
        transport=c.decode((path/'transport.json').read_bytes())
        c.require(transport['family']==2 and transport['socket_type']==1
            and transport['local_address'][0]==transport['remote_address'][0]=='127.0.0.1'
            and not transport['inherited_peer_fds'],'tcp_read_real_loopback')
        sent=c.decode((path/'sent_001.json').read_bytes());received=c.decode((path/'received_001.json').read_bytes())
        if transport['peer_role']=='drs':
            request=c.verify(sent['value'],config['peers']['customer']['public_keys'],'TCP_DISCOVERY_REQUEST',c.sha(config))
            response=c.verify(received['value'],config['peers']['drs']['public_keys'],'TCP_DISCOVERY_RESPONSE',c.sha(config))
            c.require(response['kind']=='FOUND' and response['request_ref']==request['request_id'] and response['nonce']==request['nonce']
                and response['recipient']=='customer' and response['run_id']==config['run_id']
                and response['server_process_id']==config['peers']['drs']['process_id'],'tcp_read_discovery_join')
            revision=request['value']['revision'];pointer=json.loads((folder/('pointer_'+str(revision)+'.json')).read_bytes())
            c.require(pointer['discovery']==response['value'] and pointer['review']['result']['decision']=='ACCEPT',
                'tcp_read_discovered_pointer_consumed')
            discovery.append(revision)
        else:
            request=c.verify(sent['value'],config['peers']['customer']['public_keys'],'REQUEST',c.sha(policy))
            c.require(tuple(transport['remote_address'])==(config['peers']['pizzeria']['endpoint']['host'],config['peers']['pizzeria']['endpoint']['port']),
                'tcp_read_direct_publisher_endpoint')
            direct.append(request['op'])
    c.require(discovery==[1,2] and direct==['STATUS','FETCH','STATUS','FETCH'],'tcp_read_drs_first_direct_route')
    after={p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file()}
    c.require(before==after and m._OWNER_SCOPE is None,'tcp_history_not_live_authority')
    return dict(status='PASS_PASSIVE_TCP_DRAFT_READBACK',drafts=summaries,discovery_revisions=discovery,direct_publisher_operations=direct,files_exact=len(before),new_Work=0,new_orders=0,
        new_effects=0,provider_calls=0,authority_restored=False)
