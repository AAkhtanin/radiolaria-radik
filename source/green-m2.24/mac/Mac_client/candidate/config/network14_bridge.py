"""Sign a narrow, data-only transfer from an accepted Green task to the merchant preview."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parent.parent


def read_case(path):
    from app import network08_identity as identity, network14_contract as contract
    raw = identity.read(path)
    case = contract.decode(raw)
    contract.require(contract.encode(case)==raw and case['version']==contract.VERSION and case['merchant']==contract.MERCHANT,
        'network14_bridge_case_material')
    case_id = contract.case_id(case)
    contract.require(path.name==case_id[10:]+'.json','network14_bridge_case_locator')
    doc = contract.document(case)
    contract.require(identity.read(path.with_suffix('.txt'))==doc,'network14_bridge_case_bytes')
    return case_id, case, doc


def close_receipt(project, operation, read):
    from app import network14_contract as c
    folder = 'review/pilot_sessions/'+operation.replace('-','')
    receipt = c.decode(read(project,folder+'/receipt.json'))
    c.require(receipt['owner_operation_id']==operation and receipt['status']=='PILOT_SESSION_CLOSED'
        and receipt['normal_disposition']=='EXITED' and receipt['normal_close_verified'] is True
        and receipt['first_failure'] is None and receipt['child_exit_code']==0
        and all(receipt[k] is True for k in ('children_reaped','process_group_closed','lock_released')),
        'network14_green_close_required')
    witnesses = (project/folder/'child_evidence').glob('pilot_transport_scope_*.json')
    path, = witnesses
    raw = read(project,path.relative_to(project).as_posix())
    c.require(path.stem.rsplit('_',1)[1]==c.sha(raw),'network14_transport_scope_identity')
    scope = c.decode(raw)['body']
    c.require(scope['owner_operation_id']==operation and scope['authority_restored'] is False
        and re.fullmatch(r'review/direct_plan_passage/transport_observations/[0-9]{15,22}',scope['observation_directory']),
        'network14_live_transport_scope')
    return receipt,scope


def public_role_return(project, ref, expected_path):
    """Verify the exact bytes emitted by PlanTransport._persist, including its LF."""
    from app import network14_contract as c
    from config import pilot_layout
    from app.contracts import canonical
    c.shape(ref, 'path sha256 size_bytes', 'network14_public_role_ref_shape')
    c.require(ref['path']==expected_path and c.hash_value(ref['sha256'])
        and type(ref['size_bytes']) is int and 0<ref['size_bytes']<=131072,
        'network14_public_role_ref_identity')
    raw = pilot_layout.read(project,expected_path)
    c.require(len(raw)==ref['size_bytes'] and c.sha(raw)==ref['sha256'],
        'network14_public_role_exact_bytes')
    value = c.decode(raw)
    c.shape(value, 'schema classification text text_sha256 text_size_bytes role reservation_id response_id context_sha256 schema_sha256 wire_body_sha256 source_identity_sha256',
        'network14_public_role_carrier_shape')
    c.require(raw==canonical(value)+b'\n' and value['schema']=='radik.plan.public_model_text.v01'
        and value['classification']=='UNACCEPTED_MODEL_OUTPUT_NOT_AUTHORITY'
        and type(value['text']) is str and type(value['text_size_bytes']) is int
        and len(value['text'].encode('utf-8'))==value['text_size_bytes'],
        'network14_public_role_carrier_serialization')
    return value


def verify_green_result(build, project, goal, criterion, document, *, held_admin_lock=None, wallet_scope=None, cart_case=None, owner_case=False):
    from config import pilot_layout, pilot_installation
    from app import pilot_state, dynamic_roles, typed_cart, network14_contract as c
    from app.contracts import canonical, digest
    acquired = pilot_installation.administrative_lock(project) if held_admin_lock is None else nullcontext(held_admin_lock)
    with acquired as descriptor:
        with pilot_layout.entered(build,project,administrative_lock_fd=descriptor):
            selected, ledger, store = pilot_state.snapshot(project)
            c.require(ledger['active_attempt_id'] is None and store['active_task_id'] is None,
                      'network14_green_task_still_active')
            if owner_case:
                c.require(cart_case is None and wallet_scope is None, 'owner_document_scope')
                from app import field_owner_advice as permission
                from config import pilot_genesis as g
                case_id=owner_case['case_id']
                g.require(g.read(project,permission.reference(case_id,'grant'))==g.canonical(owner_case)
                          and owner_case['installation']==ledger['installation_id'] and owner_case['build']==build.identity
                          and owner_case['document_sha256']==g.digest(document) and permission.gate_time(owner_case)
                          and not (project/permission.reference(case_id,'revoked')).exists(),'field_advice_return_authority')
                task_ref=c.decode(g.read(project,permission.reference(case_id,'task')))
                g.require(task_ref['grant']==g.digest(owner_case),'field_advice_wrong_task')
                matches = []
                for candidate_id, candidate in [(task_ref['task_id'],store['tasks'][task_ref['task_id']])]:
                    source_ids = candidate['spec']['source_ids']
                    if (candidate['spec']['goal'] != goal or candidate['spec']['criterion'] != criterion
                            or len(source_ids) != 1):
                        continue
                    filename = store['sources'][source_ids[0]]['filename']
                    if (re.fullmatch('[a-f0-9]{32}\\.txt',filename)
                            and pilot_layout.read(project,'workspace/owner_documents/input/'+filename)==document):
                        matches.append((candidate_id, candidate))
                c.require(len(matches)==1, 'owner_document_exactly_one_green_task')
                task_id, row = matches[0]
            else:
                c.require(len(store['tasks'])==1,'network14_one_independent_green_task')
                task_id, row = next(iter(store['tasks'].items()))
            spec = row['spec']
            c.require(row['status']=='COMPLETED' and spec['topic']==(typed_cart.TOPIC if cart_case is not None else 'local_informational') and spec['profile']=='explain'
                and spec['predecessor_task_id'] is None and spec['supplied_candidate'] is None
                and spec['goal']==goal and spec['criterion']==criterion
                and len(spec['source_ids'])==1 and spec['source_ids']==spec['resource_scope'], 'network14_green_task_source')
            attempt_rows = ledger['attempts']
            if owner_case:
                attempt_rows = [a for a in attempt_rows if a['round_binding']['task_id']==task_id]
            expected_roles = ['orchestrator','architect','critic']
            correction, predecessor, approval = None, None, None
            if cart_case is not None:
                from app import shared_cart_correction as cart, game_role_budget as role_book
                approval = role_book.cart_input(project, goal, 'explain', criterion, [document])
                c.require(wallet_scope is None and approval is not None and approval['case'] == cart_case,
                          'network19_import_owner_case')
                from config.native_profile_loader import ensure_pilot_data_native
                ensure_pilot_data_native(project)
                rounds = cart.starts(row)
                c.require(len(rounds) in (1, 2) and [a['role'] for a in attempt_rows] == expected_roles * len(rounds)
                    and all(a['round_binding'] == rounds[i // 3] for i, a in enumerate(attempt_rows))
                    and row['history'][-1]['kind'] == 'ROUND_ACCEPTED',
                    'network19_import_round_chain')
                root, marker = role_book.scope(project)
                with role_book.book(root) as db:
                    role_book._approved_cart(db, marker)
                    recorded = list(db.execute('SELECT id,actor,installation,operation,round,role,context,status FROM claims ORDER BY rowid'))
                c.require(recorded == [(a['attempt_id'], 'customer', marker['installation'], a['owner_operation_id'],
                    a['round_binding']['round_id'], a['role'], a['context_sha256'], 'COMPLETED') for a in attempt_rows],
                    'network19_import_owner_claims')
                if len(rounds) == 2:
                    _checkpoint, correction, _submission = cart.recorded(project, row, rounds[0], ledger)
                    previous = attempt_rows[0]['owner_operation_id']
                    old_receipt, _ = close_receipt(project,previous,pilot_layout.read)
                    c.require(old_receipt['source_build_id']==build.identity,'network19_predecessor_build_join')
                    predecessor = dict(operation=previous, round=rounds[0]['round_id'], feedback=correction,
                                       attempts=[a['attempt_id'] for a in attempt_rows[:3]])
                c.require(rounds[-1]['normal_round_scope']['history_ordinal'] == len(rounds),
                          'network19_final_round_ordinal')
            final_attempts = attempt_rows[-3:] if cart_case is not None else attempt_rows
            c.require([a['role'] for a in final_attempts]==expected_roles
                and all(a['outcome']=='COMPLETED' and a['round_binding']['task_id']==task_id
                    and a['round_binding']['normal_round_scope']['mode']=='COLD' for a in final_attempts),
                'network14_green_cold_three_returns')
            operation = final_attempts[0]['owner_operation_id']
            c.require(all(a['owner_operation_id']==operation for a in final_attempts),'network14_green_operation_join')
            if owner_case:
                g.require(operation==owner_case['operation'],'field_advice_result_operation')
                for a in final_attempts:
                    proof=c.decode(g.read(project,permission.reference(case_id,'dispatch-'+a['role'])))
                    g.require(proof==dict(attempt_id=a['attempt_id'],task_id=task_id,scope_sha256=g.digest(owner_case)),
                              'field_advice_role_dispatch_join')
            receipt, scope = close_receipt(project,operation,pilot_layout.read)
            c.require(receipt['source_build_id']==build.identity,'network14_green_build_join')
            if wallet_scope is not None:
                from app import wallet_model
                policy = c.decode(pilot_layout.read(project,'state/pilot_owner_policy.json'))
                c.require(policy['max_cumulative_attempts']==3 and policy['owner_decision']=='EXPLICIT_LOCAL_SETUP_APPROVAL'
                    and policy['automatic_retry'] is False and policy['initial_build_id']==build.identity
                    and ledger['installation_id']==policy['installation_id']
                    and selected['policy_ref']['sha256']==c.sha(pilot_layout.read(project,'state/pilot_owner_policy.json')),
                    'wallet_green_exact_role_budget')
                participant, marker = wallet_model.load_scope(project,pilot_layout.read,c.decode)
                c.require(marker==wallet_scope and participant==wallet_scope['participant'],'wallet_green_scope_binding')
            source = store['sources'][spec['source_ids'][0]]
            c.require(re.fullmatch('[a-f0-9]{32}\\.txt',source['filename']) and pilot_layout.read(project,
                'workspace/owner_documents/input/'+source['filename'])==document,'network14_stored_source_bytes')
            output, = row['results']
            c.require(re.fullmatch('[a-zA-Z0-9_-]+\\.json',output['filename']),'network14_green_result_path')
            raw_result = pilot_layout.read(project,'workspace/owner_documents/output/'+output['filename'])
            result = c.decode(raw_result)
            c.require(c.sha(raw_result)==output['sha256'] and result['result_id']==output['result_id']
                and result['task']==spec and result['task_id']==task_id and result['root']['result']['decision']=='ACCEPT'
                and result['semantic_pipeline']['memory_origin'] is None and result['work']['provider_calls']==result['work']['effects']==0,
                'network14_green_first_accepted_result')
            hashes = []
            products, contexts = {}, {}
            for attempt in final_attempts:
                role = attempt['role']
                origin = result['semantic_pipeline']['provenance'][role]
                binding = origin['binding']
                product = dynamic_roles.validate_host_binding(binding)
                request = binding['request']
                context = c.decode(request['context'])
                source_row, = context['sources']
                c.require(source_row['text'].encode()==document and source_row['sha256']==c.sha(document)
                    and source_row['source_ref']==spec['source_ids'][0] and context['task']==spec
                    and context['source_successor'] is None and context['policy']['save_allowed'] is False,
                    'network14_role_only_current_case')
                name = scope['observation_directory']+'/result_'+attempt['attempt_id'].split(':',1)[1]+'.json'
                transport_raw = pilot_layout.read(project,name)
                transport = c.decode(transport_raw)
                wire = transport['request_body']
                user, = wire['input']
                text, = user['content']
                fields={'input','model','reasoning','service_tier','store','stream','tool_choice','tools'}
                if cart_case is not None:
                    schema=dynamic_roles.closed_role_schema(role,context)
                    c.require(wire.get('text')==typed_cart.format_for(role,schema)
                              and request['schema_sha256']==digest(schema), 'cart_bridge_wire_schema')
                fields.add('text' if cart_case is not None else 'instructions')
                c.require(wire.get('tools')==[] and wire.get('store') is False and wire.get('tool_choice')=='none'
                    and set(wire)==fields
                    and user['role']=='user' and text['text']==request['context'] and digest(canonical(wire))==request['body_sha256']
                    and transport['context_sha256']==attempt['context_sha256']==origin['context_sha256']
                    and transport['wire']['body_sha256']==request['body_sha256'] and transport['reservation_id']==attempt['attempt_id']
                    and transport['role']==role and transport['outcome']=='COMPLETED' and transport['terminal_observed'] is True
                    and transport['http_response']['status']==200 and transport['http_retries']==0
                    and any(row['point'] in ('FIRST_SEND_RETURN','REQUEST_RETURN') for row in transport['send_timing']['points']),
                    'network14_observed_actual_transport_join')
                if owner_case:
                    audit_path = scope['observation_directory']+'/field_'+case_id+'_'+role+'_predispatch.json'
                    expected = permission.wire_witness(owner_case, task_id, role, attempt['round_binding']['round_id'],
                                                       attempt['context_sha256'], request['schema_sha256'], request['body_sha256'])
                    c.require(pilot_layout.read(project,audit_path)==canonical(expected)+b'\n',
                              'field_advice_return_wire_join')
                public_path = scope['observation_directory']+'/public_output_'+attempt['attempt_id'].split(':',1)[1]+'.json'
                returned = public_role_return(project,transport['public_output_ref'],public_path)
                c.require(returned['role']==role and returned['context_sha256']==transport['context_sha256']
                    and returned['schema_sha256']==request['schema_sha256']
                    and returned['source_identity_sha256']==transport['source_identity_sha256'],
                    'network14_public_role_transport_binding')
                c.require(returned['reservation_id']==attempt['attempt_id'] and returned['response_id']==transport['response_id']
                    and returned['wire_body_sha256']==request['body_sha256'] and returned['text_sha256']==c.sha(returned['text'].encode()),
                    'network14_terminal_public_return')
                if wallet_scope is not None:
                    # The pre-dispatch audit pins the exact issued schema and
                    # complete wire without retaining a second body.
                    path = scope['observation_directory']+'/wallet_'+task_id.split(':',1)[1]+'_'+role+'_predispatch.json'
                    audit = c.decode(pilot_layout.read(project,path))
                    c.require(audit['status']=='PASS_WALLET_EXACT_PUBLIC_MODEL_WIRE' and audit['participant']==participant
                        and audit['world']==wallet_scope['world'] and audit['source_sha256']==c.sha(document)
                        and audit['public_amount_minor']==1350 and audit['credential_fields']==0
                        and audit['attachments']==audit['image_channels']==audit['tools']==0
                        and audit['wire_sha256']==request['body_sha256'] and audit['schema_sha256']==request['schema_sha256']
                        and audit['context_sha256']==attempt['context_sha256'] and audit['role']==role
                        and audit['task_id']==task_id,'wallet_green_exact_wire_audit')
                materialized = dict(version=product['version'],task_id=task_id,profile='explain',criterion=spec['criterion'])
                if role!='critic':materialized['source_scope_sha256']=context['source_scope_sha256']
                literal = c.decode(returned['text'])
                if cart_case is not None:
                    c.require(canonical(literal)==canonical(binding['observation']['value'])
                              and dynamic_roles.validate_product(role,literal,context)==product,
                              'cart_exact_literal_role_projection')
                else:
                    c.require(set(literal).isdisjoint(materialized) and dict(materialized,**literal)==product,
                        'network14_literal_return_product_binding')
                products[role], contexts[role] = product, context
                hashes.append(dict(role=role,dispatch=True,terminal=True,http_status=200,retries=0,
                    carrier_sha256=c.sha(transport_raw),body_sha256=request['body_sha256'],
                    context_sha256=transport['context_sha256'],product_sha256=binding['product_sha256'],
                    model=wire['model'],effort=wire['reasoning']['effort'],returned_model=transport['returned_model'],
                    observed_wall_seconds=transport['wall_seconds']))
                if owner_case:
                    hashes[-1].update(transport_started_utc=transport['utc_started'],
                                      transport_finished_utc=transport['utc_finished'])
            first, second, third = (contexts[k] for k in ('orchestrator','architect','critic'))
            c.require(first['predecessor'] is first['candidate'] is first['work'] is None
                and second['predecessor']['orchestrator']==products['orchestrator'] and third['predecessor']==second['predecessor']
                and third['candidate']==products['architect']==result['proposal'] and products['critic']['verdict']=='ACCEPT'
                and third['work']==dict(result['work'],business=result['business']) and third['task_id']==task_id,
                'network14_exact_live_role_and_native_descendants')
            if cart_case is not None:
                from app.dynamic_native import validate_persisted_dynamic_result
                c.require(second.get('correction') == correction
                    and second['version'] == (dynamic_roles.CART_ARCHITECT_CONTEXT if correction else
                                              dynamic_roles.HOST_CONTEXT_VERSION), 'network19_final_feedback_binding')
                validate_persisted_dynamic_result(result, third['sources'])
            statement = products['architect']['statement']
            c.require(result['business']['statement']==statement,'network14_durable_proposal_statement')
            finish = dict(status='VERIFIED_FIRST_DURABLE_LIVE_GREEN_PROPOSAL', source_build=build.identity,
                task_id=task_id,result_id=result['result_id'],result_sha256=output['sha256'],operation=operation,
                ledger_sha256=ledger['ledger_sha256'],policy_sha256=selected['policy_ref']['sha256'],
                model_dispatches=len(hashes),model_completions=len(hashes),roles=hashes,
                native_work=len(result['work']['actual_results']),native_provider_calls=0,effects=0,
                work_ids=[r['work_id'] for r in result['work']['actual_results']],
                program=result['proposal']['program'],terminal='EXITED',beginning_source_sha256=c.sha(document),
                provider_internals='Unobserved')
            if cart_case is not None:
                bound=typed_cart.checked_product(spec,products['architect'],third['sources'])
                c.require(bound==result['business']['checked_cart']==third['work']['business']['checked_cart']
                          and bound['selection']==products['architect']['cart'], 'cart_checked_work_join')
                finish.update(checked_cart=bound,cart_work_ref=result['work']['result_artifact_ref'],
                              cart_work_sha256=result['work']['result_artifact_sha256'],
                              architect_wire_sha256=hashes[1]['body_sha256'],
                              architect_product_sha256=hashes[1]['product_sha256'])
                finish.update(cart_approval_sha256=digest(approval), case_sha256=digest(cart_case),
                    accepted_round=final_attempts[0]['round_binding']['round_id'], predecessor=predecessor,
                    model_dispatches=len(attempt_rows), model_completions=len(attempt_rows))
            return statement,finish


def verify_actual(build, project, stock_case, document, *, held_admin_lock=None):
    from app import network14_contract as c
    statement,finish = verify_green_result(build,project,stock_case['instruction'],c.CRITERION,document,
        held_admin_lock=held_admin_lock)
    c.proposed(statement,stock_case)
    return statement,finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('key','controlled','live','shared-cart-live'))
    parser.add_argument('--key',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--case',type=Path)
    parser.add_argument('--result',type=Path)
    parser.add_argument('--green-data',type=Path)
    args = parser.parse_args()
    entry = runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='network14_bridge_entry')
    build = entry['admit_sources']()
    entry['enter_environment'](build)
    from app import network08_identity as identity, network14_contract as c
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key, output = args.key.absolute(),args.output.absolute()
    if args.action=='key':
        c.require(args.case is args.result is args.green_data is None,'network14_key_only')
        signer = Ed25519PrivateKey.generate()
        identity.save(key,signer.private_bytes_raw(),private=True,raw=True)
        identity.save(output,dict(public_key=signer.public_key().public_bytes_raw().hex(),runtime_build=build.identity))
        return
    c.require(args.case is not None and not output.exists(),'network14_new_transfer_artifact')
    if args.action=='shared-cart-live':
        from app import shared_cart_author
        c.require(args.green_data is not None and args.result is None,'shared_live_only_green_origin')
        raw=identity.read(args.case.absolute())
        case=c.decode(raw);doc=shared_cart_author.document(case)
        case_id='shared-cart-case:'+c.digest(case)
        statement,outcome=verify_green_result(build,args.green_data.absolute(),case['question'],
                                              shared_cart_author.typed_cart.CRITERION,doc,cart_case=case)
        mode='LIVE'
    else:
        case_id,case,doc=read_case(args.case.absolute())
    if args.action=='live':
        c.require(args.green_data is not None and args.result is None,'network14_live_only_green_origin')
        statement,outcome = verify_actual(build,args.green_data.absolute(),case,doc)
        mode = 'LIVE'
    elif args.action=='controlled':
        c.require(args.result is not None and args.green_data is None,'network14_control_fixture_only')
        raw = identity.read(args.result.absolute())
        fixture = c.decode(raw)
        c.shape(fixture,'classification case_id input_sha256 statement label','network14_control_fixture_shape')
        c.require(fixture['classification']=='CONTROLLED_PROPOSAL' and fixture['case_id']==case_id
            and fixture['input_sha256']==c.sha(doc),'network14_control_fixture_case')
        statement = fixture['statement']
        outcome = dict(status='CONTROLLED_NON_PROVIDER_PROPOSAL',result_sha256=c.sha(raw),
            result_id='control-result:'+c.sha(raw),task_id='control-task:'+c.digest([case_id,fixture['label']]),
            fixture_sha256=c.sha(raw),model_dispatches=0,model_completions=0)
        mode = 'CONTROLLED'
    signer = Ed25519PrivateKey.from_private_bytes(identity.read(key,private=True))
    envelope = c.sign_packet(signer,mode,case_id,doc,build.identity,statement,outcome)
    proof_path = output.with_name(output.stem+'_proof.json')
    identity.save(proof_path,outcome)
    identity.save(output,envelope)
    print(json.dumps(dict(status=outcome['status'],packet_sha256=c.digest(envelope),proof_sha256=c.digest(outcome))))


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        import traceback
        code = error.args[0] if type(error) is ValueError and len(error.args)==1 else None
        if not isinstance(code,str) or not re.fullmatch('[A-Za-z0-9_]{1,128}',code):code=None
        print(json.dumps(dict(status='TRANSFER_REFUSED',error_class=type(error).__name__,code=code,
            stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])),file=sys.stderr)
        raise SystemExit(1)
