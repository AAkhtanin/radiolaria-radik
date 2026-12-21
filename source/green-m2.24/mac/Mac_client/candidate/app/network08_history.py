"""Passive original network order custody, not live authority or a debit path."""
import json,hashlib,sys,os
from pathlib import Path
from config import menu_cli

def read(build,folder):
    folder=Path(folder).absolute()
    if folder.resolve()!=folder or folder.is_symlink():raise ValueError('network08_history_owned_path')
    menu_cli.fence(folder,{0,1,2});menu_cli.install_native(build)
    def passive(event,args):
        if event=='open':
            mode,flags=args[1:3]
            if type(mode) is str and any(x in mode for x in 'wax+') or type(flags) is int and flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):raise PermissionError('network08_passive_no_write')
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.mkdir','os.remove','os.rename','os.symlink','os.link','sqlite3.connect'):raise PermissionError('network08_passive_no_effect')
    sys.addaudithook(passive)
    from . import network08_menu as m,checkout_protocol as p,checkout_statement as statements,game_bank_action as a,network08_identity as identity,network08_kitchen_protocol as k,kitchen_action as ka
    c=p.c
    # Every parsed body comes from this owned, no-follow, held byte snapshot.
    # End hashes observe later changes; they do not justify earlier derivation.
    held={v.relative_to(folder).as_posix():identity.read(v) for v in folder.rglob('*') if v.is_file() and 'private' not in v.relative_to(folder).parts}
    before={n:hashlib.sha256(raw).hexdigest() for n,raw in held.items()}
    def body(path):
        name=Path(path).relative_to(folder).as_posix()
        if name not in held:raise FileNotFoundError(name)
        return held[name]
    load=lambda path:json.loads(body(folder/path))
    def files(directory):return [folder/n for n in sorted(held) if Path(n).parent.as_posix()==directory and n.endswith('.json')]
    def directories(directory):return sorted({folder/Path(n).parts[0]/Path(n).parts[1] for n in held if len(Path(n).parts)==3 and Path(n).parts[0]==directory})
    def present(path):return Path(path).relative_to(folder).as_posix() in held
    result=load('game_result.json');config=load('public_peers.json');draft=result['drafts'][0];order=result['orders'][0];p.validate_order(order)
    raw=body(folder/'revision_1/accepted.json');w=json.loads(raw)
    c.require(len(raw)==draft['witness_ref']['size_bytes'] and hashlib.sha256(raw).hexdigest()==draft['witness_ref']['sha256'],'network08_history_witness_exact')
    d=dict(draft);identifier=d.pop('draft_id');c.require(identifier=='draft:'+c.sha(d) and load('drafts/'+identifier.split(':')[1]+'.json')==draft,'network08_history_draft_id')
    policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))['recipient']
    original=w['import_record'];checked=c.check_bundle(original['bundle'],original['descriptor'],original['request'],original['status'],policy,w['use_time'],{},{},profile=m.profile())
    c.require(w['actual_output']==w['work']['output']==draft['output'] and w['work']==load('revision_1/native_work.json')
        and w['work']['artifact']['artifact_id']==draft['consumed_work_ref'] and w['work']['provider_calls']==0,'network08_history_actual_consumption')
    c.require(order['draft_id']==draft['draft_id'] and order['draft_sha256']==c.sha(draft) and order['consumed_work_ref']==draft['consumed_work_ref']
        and order['offer_pointer_ref']==draft['offer_pointer_ref']==original['descriptor']['value']['pointer_id']
        and order['offer_body_sha256']==draft['offer_body_sha256']==c.sha(checked['body']) and order['amount_minor']==draft['output']['amount_minor']==2400,'network08_history_order_draft_join')
    confirmed=load('orders/'+c.sha(order)+'.json');e=confirmed['source']
    c.require(confirmed['order']==order and e['draft']==draft and e['request']['use_class']=='GAME_ORDER','network08_history_confirmation')
    current=c.check_bundle(e['bundle'],e['descriptor'],e['request'],e['status'],policy,order['confirmed_at'],{},{},profile=m.profile())
    c.require(current['body']==checked['body'],'network08_history_same_received_offer')
    enrollment=c.verify(load('bank_enrollment_receipt.json'),config['peers']['customer']['public_keys'],'NETWORK08_BANK_REENROLLMENT_RECORD',c.sha(config))
    c.require(enrollment['previous_export_sha256']==c.sha(config['peers']['bank']),'network08_history_prior_bank')
    identity.public(enrollment['peer'],config['source_build']);c.require(enrollment['peer']['role']=='bank' and enrollment['peer']['run_id']==config['run_id'],'network08_history_bank_enrollment_scope')
    fresh=c.decode(c.canonical(config));fresh['peers']['bank']=enrollment['peer']
    kitchen_enrollment=c.verify(load('kitchen_enrollment_receipt.json'),config['peers']['customer']['public_keys'],'NETWORK08_KITCHEN_REENROLLMENT_RECORD',c.sha(config))
    c.require(kitchen_enrollment['previous_export_sha256']==c.sha(config['peers']['kitchen']),'network08_history_prior_kitchen')
    identity.public(kitchen_enrollment['peer'],config['source_build'])
    c.require(kitchen_enrollment['peer']['role']=='kitchen' and kitchen_enrollment['peer']['run_id']==config['run_id']
        and kitchen_enrollment['peer']['instance']!=config['peers']['kitchen']['instance'],'network08_history_kitchen_enrollment_scope')
    kitchen_fresh=c.decode(c.canonical(config));kitchen_fresh['peers']['kitchen']=kitchen_enrollment['peer']
    configs={c.sha(config):config,c.sha(fresh):fresh,c.sha(kitchen_fresh):kitchen_fresh}
    statement=result['statement'];statements.verify(statement,order,(config['peers']['bank']['public_keys'],))
    accepted=load('accepted_statement.json');c.require(accepted['order']==order and accepted['statement']==statement,'network08_history_accepted_statement')
    requests=[load(v.relative_to(folder).as_posix())['request'] for v in files('bank_requests')]
    posts=[v for v in requests if v['op']=='POST'];queries=[v for v in requests if v['op']=='RECONCILE']
    c.require(len(posts)==1 and len(queries)==2 and posts[0]['order']==order and posts[0]['evidence']==e and all(v['order']==order for v in queries),'network08_history_request_counts')
    pending=[load(v.relative_to(folder).as_posix()) for v in files('pending') if load(v.relative_to(folder).as_posix())['state']=='UNKNOWN_DELIVERY']
    c.require(len(pending)==1 and pending[0]['state']=='UNKNOWN_DELIVERY' and pending[0]['request_ref']==posts[0]['request_id'] and pending[0]['receipt_received'] is False,'network08_history_unknown_preserved')
    responses=[load(v.relative_to(folder).as_posix()) for v in files('bank_responses')]
    c.require(len(responses)==2,'network08_history_two_read_confirmations')
    for record in responses:
        value=c.verify(record['response'],fresh['peers']['bank']['public_keys'],'NETWORK08_BANK_RESPONSE',p.POLICY_SHA)
        c.require(record['request'] in queries and value['request_ref']==record['request']['request_id'] and value['state']=='POSTED'
            and value['merchant_statement']==statement and value['duplicate'] is True,'network08_history_original_statement')
    ticket=result['kitchen_receipt'];ticket_body=k.verify_receipt(ticket,order,statement,(config['peers']['kitchen']['public_keys'],))
    accepted_ticket=load('accepted_kitchen_receipt.json')
    c.require(accepted_ticket['order']==order and accepted_ticket['statement']==statement and accepted_ticket['receipt']==ticket,'network08_history_accepted_ticket')
    kitchen_requests=[load(v.relative_to(folder).as_posix())['request'] for v in files('kitchen_requests')]
    accepts=[v for v in kitchen_requests if v['op']=='ACCEPT'];reads=[v for v in kitchen_requests if v['op']=='RECONCILE']
    lab=load('kitchen_applicability_intent.json');other=lab['order'];p.validate_order(other)
    c.require(other['order_id']!=order['order_id'] and all(other[n]==order[n] for n in ('item','quantity','amount_minor','currency','draft_id','draft_sha256','consumed_work_ref')),'network08_history_other_intent')
    k.checked_source(other,lab['source'],config['peers']['pizzeria']['public_keys'],c.sha(config))
    c.require(lab['label']=='INDEPENDENT_RECEIVER_CONTROL_NOT_A_SECOND_PURCHASE' and lab['review']['result']['decision']=='ACCEPT','network08_history_lab_review')
    c.require(len(accepts)==2 and len(reads)==2 and all(v['bank_receipt']==statement for v in kitchen_requests)
        and any(v['order']==order and v['source']==e for v in accepts)
        and any(v['order']==other and v['source']==lab['source'] for v in accepts)
        and all(v['order']==order and v['source'] is None for v in reads),'network08_history_kitchen_request_counts')
    kitchen_pending=[load(v.relative_to(folder).as_posix()) for v in files('pending') if load(v.relative_to(folder).as_posix())['state']=='KITCHEN_UNKNOWN_DELIVERY']
    c.require(len(kitchen_pending)==1 and kitchen_pending[0]['order_id']==order['order_id']
        and kitchen_pending[0]['request_ref']==next(v for v in accepts if v['order']==order)['request_id'] and kitchen_pending[0]['receipt_received'] is False,'network08_history_kitchen_unknown')
    kitchen_responses=[load(v.relative_to(folder).as_posix()) for v in files('kitchen_responses')]
    c.require(len(kitchen_responses)==3,'network08_history_kitchen_response_counts')
    for record in kitchen_responses:
        req=record['request'];is_read=req['op']=='RECONCILE';cfg=kitchen_fresh if is_read else config
        value=c.verify(record['response'],cfg['peers']['kitchen']['public_keys'],'KITCHEN_RESPONSE',k.POLICY_SHA)
        c.require(req in kitchen_requests and value['request_ref']==req['request_id'] and value['order_id']==req['order']['order_id'],'network08_history_kitchen_response_join')
        if is_read:c.require(value['state']=='TICKET_ISSUED' and value['receipt']==ticket and value['duplicate'] is True,'network08_history_original_ticket')
        else:c.require(req['order']==other and value['state']=='REFUSED_PAYMENT' and value['reason']=='MERCHANT_STATEMENT_NOT_APPLICABLE' and value['receipt'] is None,'network08_history_other_order_refusal')
    cut1,cut2,cut3=(load('status_cutoffs/'+str(n)+'.json') for n in (1,2,3))
    c.require(cut1['payment']=='UNCONFIRMED' and cut1['kitchen']=='NOT_SENT' and cut1['merchant_statement'] is None and cut1['kitchen_ticket'] is None,'network08_history_cut1')
    c.require(cut2['payment']=='CONFIRMED' and cut2['kitchen']=='UNKNOWN' and cut2['merchant_statement']==statement and cut2['kitchen_ticket'] is None,'network08_history_cut2')
    c.require(cut3['payment']=='CONFIRMED' and cut3['kitchen']=='ACCEPTED' and cut3['merchant_statement']==statement and cut3['kitchen_ticket']==ticket,'network08_history_cut3')
    for row,phase,sequence in ((cut1,'BANK_ACK_LOST',1),(cut2,'KITCHEN_ACK_LOST',2),(cut3,'KITCHEN_RECONCILED',3)):
        c.shape(row,('version','phase','sequence','public_order_alias','order_id','order_sha256','run_id','payment','kitchen',
            'merchant_statement','kitchen_ticket','evidence_origin','cooking','delivery','observation_monotonic_ns'))
        c.require(row['version']=='green.checkout_customer_status.v01' and row['phase']==phase and row['sequence']==sequence
            and row['run_id']==order['run_id'] and row['order_sha256']==c.sha(order) and row['public_order_alias']=='Checkout O1'
            and row['cooking'] is False and row['delivery'] is False and type(row['observation_monotonic_ns']) is int,'network08_history_cutoff_contract')
    c.require(all(v['order_id']==order['order_id'] and v['evidence_origin']=='CUSTOMER_VERIFIED_RECEIVED_ONLY' for v in (cut1,cut2,cut3))
        and cut1['observation_monotonic_ns']<cut2['observation_monotonic_ns']<cut3['observation_monotonic_ns'],'network08_history_observed_cutoff_order')
    bank_frames=0;kitchen_frames=0;menu_ops=[];discoveries=0
    for path in directories('tls'):
        transport=c.decode(body(path/'transport.json'));cfg=configs[transport['roster_sha256']];peer=cfg['peers'][transport['peer_role']]
        c.require(transport['transport']=='MUTUAL_TLS' and transport['negotiated_version']=='TLSv1.3'
            and transport['family']==2 and transport['socket_type']==1 and transport['inherited_peer_fds']==[]
            and transport['remote_address']==[peer['endpoint']['host'],peer['endpoint']['port']]
            and transport['peer_certificate_sha256']==peer['tls_sha256'] and transport['peer_native_keys_sha256']==c.sha(peer['public_keys']),'network08_history_observed_peer')
        sent=c.decode(body(path/'sent_001.json'));received=c.decode(body(path/'received_001.json'))
        hello=c.verify(sent['value'],cfg['peers']['customer']['public_keys'],'NETWORK08_SESSION_HELLO',c.sha(cfg));ack=c.verify(received['value'],peer['public_keys'],'NETWORK08_SESSION_HELLO',c.sha(cfg))
        c.require(sent['kind']=='HELLO' and received['kind']=='HELLO_ACK' and hello['version']==ack['version']=='green.network08_session_hello.v01'
            and hello['nonce']==ack['nonce'] and all(ack[n]==peer[n] for n in ('role','root','installation_id','instance','run_id','source_build','public_keys'))
            and all(hello[n]==cfg['peers']['customer'][n] for n in ('role','root','installation_id','instance','run_id','source_build','public_keys')),'network08_history_tls_hello')
        if transport['peer_role']=='drs':
            discoveries+=1
            sent2=c.decode(body(path/'sent_002.json'));received2=c.decode(body(path/'received_002.json'))
            request=c.verify(sent2['value'],cfg['peers']['customer']['public_keys'],'NETWORK08_DISCOVERY_REQUEST',c.sha(cfg))
            response=c.verify(received2['value'],peer['public_keys'],'NETWORK08_DISCOVERY_RESPONSE',c.sha(cfg))
            pointer=load('pointer_1.json')
            c.require(response['kind']=='FOUND' and response['nonce']==request['nonce'] and response['request_ref']==request['request_id']
                and response['server_instance']==peer['instance'] and response['recipient']=='customer' and response['run_id']==config['run_id']
                and response['value']==pointer['discovery'] and response['value']['descriptor']==original['descriptor'], 'network08_history_discovery_consumed_join')
        elif transport['peer_role']=='pizzeria':
            sent2=c.decode(body(path/'sent_002.json'));received2=c.decode(body(path/'received_002.json'))
            request=c.verify(sent2['value'],cfg['peers']['customer']['public_keys'],'REQUEST',c.sha(policy))
            c.require(request['pointer_ref']==original['descriptor']['value']['pointer_id'],'network08_history_requested_pointer')
            menu_ops.append((request['use_class'],request['op']))
            expected=original if request['use_class']=='LOCAL_CONTEXT' else e
            c.require(request['use_class'] in ('LOCAL_CONTEXT','GAME_ORDER'),'network08_history_disclosure_use')
            if request['op']=='STATUS':
                c.require(received2['kind']=='STATUS' and received2['value']==expected['status'] and request['subject_request_ref']==expected['request']['request_id']
                    and request['nonce']==expected['request']['nonce'],'network08_history_status_consumed_join')
            else:
                c.require(request['op']=='FETCH' and received2['kind']=='BUNDLE' and request==expected['request']
                    and received2['value']==expected['bundle'],'network08_history_fetch_consumed_join')
        if transport['peer_role']=='bank':
            bank_frames+=1;request_frame=c.decode(body(path/'sent_002.json'));request=c.verify(request_frame['value'],cfg['peers']['customer']['public_keys'],'GAME_REQUEST',p.POLICY_SHA)
            c.require(request in requests,'network08_history_sent_request')
            reply=path/'received_002.json'
            if request['op']=='POST':c.require(not present(reply),'network08_history_lost_post_response')
            else:
                response=c.decode(body(reply));c.require(any(v['request']==request and v['response']==response['value'] for v in responses),'network08_history_received_response')
        if transport['peer_role']=='kitchen':
            kitchen_frames+=1;sent2=c.decode(body(path/'sent_002.json'))
            req=c.verify(sent2['value'],cfg['peers']['customer']['public_keys'],'KITCHEN_REQUEST',k.POLICY_SHA)
            c.require(sent2['version']=='green.network08_kitchen_wire.v01' and req in kitchen_requests,'network08_history_kitchen_sent_request')
            reply=path/'received_002.json'
            if req['op']=='ACCEPT' and req['order']==order:c.require(not present(reply),'network08_history_kitchen_lost_reply')
            else:
                response=c.decode(body(reply))
                c.require(any(v['request']==req and v['response']==response['value'] for v in kitchen_responses),'network08_history_kitchen_received_response')
    c.require(discoveries==1 and menu_ops==[('LOCAL_CONTEXT','STATUS'),('LOCAL_CONTEXT','FETCH'),('GAME_ORDER','STATUS'),('GAME_ORDER','FETCH')],'network08_history_complete_menu_route')
    c.require(bank_frames==3 and statement['signature']['key_id']!=fresh['peers']['bank']['public_keys']['key_ids'][0],'network08_history_old_issuer_new_channel')
    after={v.relative_to(folder).as_posix():hashlib.sha256(v.read_bytes()).hexdigest() for v in folder.rglob('*') if v.is_file() and 'private' not in v.relative_to(folder).parts}
    c.require(before==after and m._OWNER_SCOPE is None and a._OWNER is None and ka._OWNER is None,'network08_history_no_authority_restored')
    c.require(kitchen_frames==4 and ticket['signature']['key_id']!=kitchen_fresh['peers']['kitchen']['public_keys']['key_ids'][0],'network08_history_old_kitchen_issuer_new_channel')
    return dict(status='PASS_PASSIVE_NETWORK_ORDER_STATEMENT_AND_ORIGINAL_KITCHEN_TICKET',order_id=order['order_id'],amount_MINOR=2400,bank_POST_requests=1,reconcile_requests=2,
        received_confirmations=2,original_statement_id=statement['value']['receipt_id'],original_issuer_key_id=statement['signature']['key_id'],
        current_connection_key_id=fresh['peers']['bank']['public_keys']['key_ids'][0],original_ticket_id=ticket_body['ticket_id'],original_kitchen_receipt_id=ticket_body['receipt_id'],
        kitchen_ACCEPT_requests=2,kitchen_reconcile_requests=2,kitchen_received_responses=3,kitchen_ticket_confirmations=2,kitchen_applicability_refusals=1,new_tickets=0,
        authority_restored=False,new_Work=0,new_debits=0,provider_calls=0,files_exact=len(before))
