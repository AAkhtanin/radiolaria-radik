"""Passive original network order custody, not live authority or a debit path."""
import json,hashlib,sys,os
from pathlib import Path
from config import menu_cli

def read(build,folder):
    folder=Path(folder).absolute()
    if folder.resolve()!=folder or folder.is_symlink():raise ValueError('network07_history_owned_path')
    menu_cli.fence(folder,{0,1,2});menu_cli.install_native(build)
    def passive(event,args):
        if event=='open':
            mode,flags=args[1:3]
            if type(mode) is str and any(x in mode for x in 'wax+') or type(flags) is int and flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):raise PermissionError('network07_passive_no_write')
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.mkdir','os.remove','os.rename','os.symlink','os.link','sqlite3.connect'):raise PermissionError('network07_passive_no_effect')
    sys.addaudithook(passive)
    from . import network_game_menu as m,checkout_protocol as p,checkout_statement as statements,game_bank_action as a,network_game_identity as identity
    c=p.c;load=lambda path:json.loads((folder/path).read_bytes());before={v.relative_to(folder).as_posix():hashlib.sha256(v.read_bytes()).hexdigest() for v in folder.rglob('*') if v.is_file() and 'private' not in v.relative_to(folder).parts}
    result=load('game_result.json');config=load('public_peers.json');draft=result['drafts'][0];order=result['orders'][0];p.validate_order(order)
    raw=(folder/'revision_1/accepted.json').read_bytes();w=json.loads(raw)
    c.require(len(raw)==draft['witness_ref']['size_bytes'] and hashlib.sha256(raw).hexdigest()==draft['witness_ref']['sha256'],'network07_history_witness_exact')
    d=dict(draft);identifier=d.pop('draft_id');c.require(identifier=='draft:'+c.sha(d) and load('drafts/'+identifier.split(':')[1]+'.json')==draft,'network07_history_draft_id')
    policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))['recipient']
    original=w['import_record'];checked=c.check_bundle(original['bundle'],original['descriptor'],original['request'],original['status'],policy,w['use_time'],{},{},profile=m.profile())
    c.require(w['actual_output']==w['work']['output']==draft['output'] and w['work']==load('revision_1/native_work.json')
        and w['work']['artifact']['artifact_id']==draft['consumed_work_ref'] and w['work']['provider_calls']==0,'network07_history_actual_consumption')
    c.require(order['draft_id']==draft['draft_id'] and order['draft_sha256']==c.sha(draft) and order['consumed_work_ref']==draft['consumed_work_ref']
        and order['offer_pointer_ref']==draft['offer_pointer_ref']==original['descriptor']['value']['pointer_id']
        and order['offer_body_sha256']==draft['offer_body_sha256']==c.sha(checked['body']) and order['amount_minor']==draft['output']['amount_minor']==2400,'network07_history_order_draft_join')
    confirmed=load('orders/'+c.sha(order)+'.json');e=confirmed['source']
    c.require(confirmed['order']==order and e['draft']==draft and e['request']['use_class']=='GAME_ORDER','network07_history_confirmation')
    current=c.check_bundle(e['bundle'],e['descriptor'],e['request'],e['status'],policy,order['confirmed_at'],{},{},profile=m.profile())
    c.require(current['body']==checked['body'],'network07_history_same_received_offer')
    enrollment=c.verify(load('bank_enrollment_receipt.json'),config['peers']['customer']['public_keys'],'NETWORK_BANK_REENROLLMENT_RECORD',c.sha(config))
    c.require(enrollment['previous_export_sha256']==c.sha(config['peers']['bank']),'network07_history_prior_bank')
    identity.public(enrollment['peer'],config['source_build']);c.require(enrollment['peer']['role']=='bank' and enrollment['peer']['run_id']==config['run_id'],'network07_history_bank_enrollment_scope')
    fresh=c.decode(c.canonical(config));fresh['peers']['bank']=enrollment['peer'];configs={c.sha(config):config,c.sha(fresh):fresh}
    statement=result['statement'];statements.verify(statement,order,(config['peers']['bank']['public_keys'],))
    accepted=load('accepted_statement.json');c.require(accepted['order']==order and accepted['statement']==statement,'network07_history_accepted_statement')
    requests=[load(v.relative_to(folder).as_posix())['request'] for v in sorted((folder/'bank_requests').glob('*.json'))]
    posts=[v for v in requests if v['op']=='POST'];queries=[v for v in requests if v['op']=='RECONCILE']
    c.require(len(posts)==1 and len(queries)==2 and posts[0]['order']==order and posts[0]['evidence']==e and all(v['order']==order for v in queries),'network07_history_request_counts')
    pending=[load(v.relative_to(folder).as_posix()) for v in (folder/'pending').glob('*.json')]
    c.require(len(pending)==1 and pending[0]['state']=='UNKNOWN_DELIVERY' and pending[0]['request_ref']==posts[0]['request_id'] and pending[0]['receipt_received'] is False,'network07_history_unknown_preserved')
    responses=[load(v.relative_to(folder).as_posix()) for v in (folder/'bank_responses').glob('*.json')]
    c.require(len(responses)==2,'network07_history_two_read_confirmations')
    for record in responses:
        value=c.verify(record['response'],fresh['peers']['bank']['public_keys'],'NETWORK_BANK_RESPONSE',p.POLICY_SHA)
        c.require(record['request'] in queries and value['request_ref']==record['request']['request_id'] and value['state']=='POSTED'
            and value['merchant_statement']==statement and value['duplicate'] is True,'network07_history_original_statement')
    bank_frames=0;menu_ops=[];discoveries=0
    for path in sorted((folder/'tls').iterdir()):
        transport=c.decode((path/'transport.json').read_bytes());cfg=configs[transport['roster_sha256']];peer=cfg['peers'][transport['peer_role']]
        c.require(transport['transport']=='MUTUAL_TLS' and transport['negotiated_version']=='TLSv1.3'
            and transport['family']==2 and transport['socket_type']==1 and transport['inherited_peer_fds']==[]
            and transport['remote_address']==[peer['endpoint']['host'],peer['endpoint']['port']]
            and transport['peer_certificate_sha256']==peer['tls_sha256'] and transport['peer_native_keys_sha256']==c.sha(peer['public_keys']),'network07_history_observed_peer')
        sent=c.decode((path/'sent_001.json').read_bytes());received=c.decode((path/'received_001.json').read_bytes())
        hello=c.verify(sent['value'],cfg['peers']['customer']['public_keys'],'NETWORK_GAME07_SESSION_HELLO',c.sha(cfg));ack=c.verify(received['value'],peer['public_keys'],'NETWORK_GAME07_SESSION_HELLO',c.sha(cfg))
        c.require(sent['kind']=='HELLO' and received['kind']=='HELLO_ACK' and hello['version']==ack['version']=='green.network_game07_session_hello.v01'
            and hello['nonce']==ack['nonce'] and all(ack[n]==peer[n] for n in ('role','root','installation_id','instance','run_id','source_build','public_keys'))
            and all(hello[n]==cfg['peers']['customer'][n] for n in ('role','root','installation_id','instance','run_id','source_build','public_keys')),'network07_history_tls_hello')
        if transport['peer_role']=='drs':
            discoveries+=1
            sent2=c.decode((path/'sent_002.json').read_bytes());received2=c.decode((path/'received_002.json').read_bytes())
            request=c.verify(sent2['value'],cfg['peers']['customer']['public_keys'],'NETWORK_GAME07_DISCOVERY_REQUEST',c.sha(cfg))
            response=c.verify(received2['value'],peer['public_keys'],'NETWORK_GAME07_DISCOVERY_RESPONSE',c.sha(cfg))
            pointer=load('pointer_1.json')
            c.require(response['kind']=='FOUND' and response['nonce']==request['nonce'] and response['request_ref']==request['request_id']
                and response['server_instance']==peer['instance'] and response['recipient']=='customer' and response['run_id']==config['run_id']
                and response['value']==pointer['discovery'] and response['value']['descriptor']==original['descriptor'], 'network07_history_discovery_consumed_join')
        elif transport['peer_role']=='pizzeria':
            sent2=c.decode((path/'sent_002.json').read_bytes());received2=c.decode((path/'received_002.json').read_bytes())
            request=c.verify(sent2['value'],cfg['peers']['customer']['public_keys'],'REQUEST',c.sha(policy))
            c.require(request['pointer_ref']==original['descriptor']['value']['pointer_id'],'network07_history_requested_pointer')
            menu_ops.append((request['use_class'],request['op']))
            expected=original if request['use_class']=='LOCAL_CONTEXT' else e
            c.require(request['use_class'] in ('LOCAL_CONTEXT','GAME_ORDER'),'network07_history_disclosure_use')
            if request['op']=='STATUS':
                c.require(received2['kind']=='STATUS' and received2['value']==expected['status'] and request['subject_request_ref']==expected['request']['request_id']
                    and request['nonce']==expected['request']['nonce'],'network07_history_status_consumed_join')
            else:
                c.require(request['op']=='FETCH' and received2['kind']=='BUNDLE' and request==expected['request']
                    and received2['value']==expected['bundle'],'network07_history_fetch_consumed_join')
        if transport['peer_role']=='bank':
            bank_frames+=1;request_frame=c.decode((path/'sent_002.json').read_bytes());request=c.verify(request_frame['value'],cfg['peers']['customer']['public_keys'],'GAME_REQUEST',p.POLICY_SHA)
            c.require(request in requests,'network07_history_sent_request')
            reply=path/'received_002.json'
            if request['op']=='POST':c.require(not reply.exists(),'network07_history_lost_post_response')
            else:
                response=c.decode(reply.read_bytes());c.require(any(v['request']==request and v['response']==response['value'] for v in responses),'network07_history_received_response')
    c.require(discoveries==1 and menu_ops==[('LOCAL_CONTEXT','STATUS'),('LOCAL_CONTEXT','FETCH'),('GAME_ORDER','STATUS'),('GAME_ORDER','FETCH')],'network07_history_complete_menu_route')
    c.require(bank_frames==3 and statement['signature']['key_id']!=fresh['peers']['bank']['public_keys']['key_ids'][0],'network07_history_old_issuer_new_channel')
    after={v.relative_to(folder).as_posix():hashlib.sha256(v.read_bytes()).hexdigest() for v in folder.rglob('*') if v.is_file() and 'private' not in v.relative_to(folder).parts}
    c.require(before==after and m._OWNER_SCOPE is None and a._OWNER is None,'network07_history_no_authority_restored')
    return dict(status='PASS_PASSIVE_NETWORK_ORDER_AND_ORIGINAL_STATEMENT',order_id=order['order_id'],amount_MINOR=2400,bank_POST_requests=1,reconcile_requests=2,
        received_confirmations=2,original_statement_id=statement['value']['receipt_id'],original_issuer_key_id=statement['signature']['key_id'],
        current_connection_key_id=fresh['peers']['bank']['public_keys']['key_ids'][0],authority_restored=False,new_Work=0,new_debits=0,provider_calls=0,files_exact=len(before))
