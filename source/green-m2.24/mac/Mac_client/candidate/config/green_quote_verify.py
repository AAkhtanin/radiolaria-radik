"""Replay customer-scoped source provenance and saved Green quote evidence."""

import argparse
import copy
import json
from pathlib import Path
import runpy

BASE=Path(__file__).resolve().parent.parent


def public_sources(run, build, *, fresh=False, correction=None):
    from app import green_quote as quote, green_quote_peer as peer, network08_menu as menu
    from app import network08_identity as identity
    from app.network14_contract import decode as decode_report
    c=menu.c
    folder=run/'ROOM/customer/STATE'
    own=c.decode(identity.read(folder/'public_export.json'))
    config=c.decode(identity.read(folder/'public_peers.json'))
    assert identity.public(own,build.identity)==config['peers']['customer']
    assert identity.roster(folder,own,build.identity)==config
    name=(f'catalogue_2_correction_{correction}.json' if correction else 'catalogue_2_fresh.json') if fresh else 'catalogue_2.json'
    held=identity.read(folder/name)
    evidence=decode_report(held)
    assert c.canonical(evidence)==held,'quote_menu_report_serialization'
    until=c.decode(identity.read(folder/'grant.json'))['valid_until']
    first=peer.verify_menu_observation(evidence,config,until)
    assert [(x['available'],x['unit_price_minor']) for x in (first['mushroom'],first['lemonade'])]==[(True,1425),(True,250)]
    if fresh:
        return dict(config=config,owner_valid_to=until,evidence=evidence)
    stock=c.decode(identity.read(folder/'quote_stock_receipt.json'))
    observations=peer.verify_kitchen(stock['request'],stock['envelopes'],config)
    assert observations==stock['records']
    documents=[quote.document(record).decode() for record in (first,*observations)]
    marker=dict(schema=quote.MODE,participant='customer',world=config['run_id'],goal=quote.GOAL,
                criterion=quote.CRITERION,documents=documents)
    quote.verify_scope(marker,documents,participant='customer')
    return marker


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('sources','refresh','reopen'))
    cli.add_argument('run',type=Path)
    cli.add_argument('--correction',type=int,choices=range(1,10))
    args=cli.parse_args()
    assert args.correction is None or args.action=='refresh'
    run=args.run.absolute()
    assert run.resolve(strict=True)==run and run.is_dir() and not run.is_relative_to(BASE)
    entry=runpy.run_path(str(BASE/'config/pilot_cli.py'),run_name='quote_stock_source_reader')
    build=entry['admit_sources']()
    entry['enter_environment'](build)
    if args.action in ('sources','refresh'):
        from config import menu_cli
        menu_cli.install_native(build)
        print(json.dumps(public_sources(run,build,fresh=args.action=='refresh',correction=args.correction)))
        return
    from config import pilot_genesis, pilot_installation, pilot_layout
    from config.native_profile_loader import ensure_pilot_data_native
    from app.contracts import canonical, digest
    from app.task_spec import TaskSpec
    project=run/'customer'
    state_reads=('state/console_model_turns.json','workspace/owner_documents/state/dynamic_tasks.json')
    before=[digest(pilot_genesis.read(project,n)) for n in state_reads]
    with pilot_installation.administrative_lock(project) as fd:
        with pilot_layout.entered(build,project,administrative_lock_fd=fd):
            ensure_pilot_data_native(project)
            from app import green_file_case, green_quote, green_quote_review, green_quote_work, pilot_state
            from app.dynamic_roles import source_scope
            from app.pilot_station_evidence import read_witness
            documents=public_sources(run,build)['documents']
            read=lambda name:pilot_layout.read(project,name)
            _,ledger,store=pilot_state.snapshot(project)
            assert ledger['active_attempt_id'] is None and store['active_task_id'] is None
            task,=store['tasks'].values()
            spec=TaskSpec.from_plain(task['spec'])
            assert spec.goal==green_quote.GOAL and spec.criterion==green_quote.CRITERION
            attempts=ledger['attempts']
            starts = [event['operation_round'] for event in task['history'] if event['kind']=='ROUND_STARTED']
            assert starts
            binding=starts[-1]
            attempts=[a for a in attempts if a['round_binding']==binding]
            assert len(attempts)==3 and [a['role'] for a in attempts]==list(green_file_case.ROLES)
            assert all(a['outcome']=='COMPLETED' for a in attempts)
            original_ref=None
            result=None
            result_sha=None
            if task['status']=='COMPLETED':
                result_ref,=task['results']
                raw=read('workspace/owner_documents/output/'+result_ref['filename'])
                result_sha=digest(raw)
                assert result_sha==result_ref['sha256']
                result=json.loads(raw)
                witness=green_file_case.validate_result(result,read=read,tasks=store['tasks'],binding=binding,ledger=ledger)
                original_ref=result['proof_ref']
                assert witness['schema']==green_quote_review.WITNESS
            else:
                assert task['status']=='FAILED' and task['results']==[]
                assert task['history'][-1]['kind']=='ROUND_STOPPED_WITHOUT_RETRY'
                operation=attempts[0]['owner_operation_id']
                session='review/pilot_sessions/'+operation.replace('-','')
                from app.pilot_station_evidence import read_witness as witness_at
                paths=[]
                for candidate in (project/session/'child_evidence').glob('preview_file_refusal_*.json'):
                    name=candidate.relative_to(project).as_posix()
                    raw=read(name)
                    trial=dict(path=name,sha256=digest(raw),size_bytes=len(raw))
                    if witness_at(trial,read)['round']==binding['round_id']:
                        paths.append(candidate)
                path,=paths
                held=read(path.relative_to(project).as_posix())
                pin=digest(held)
                assert path.name=='preview_file_refusal_'+pin+'.json'
                original_ref=dict(path=path.relative_to(project).as_posix(),sha256=pin,size_bytes=len(held))
                witness=read_witness(original_ref,read)
                assert witness['reason']=='green_file_critic_requested_revision'
                assert witness['task_id']==spec.task_id and witness['operation']==operation
                assert witness['round']==binding['round_id']
                assert all(a['owner_operation_id']==operation and a['round_binding']==binding for a in attempts)
            from app.station_shift_case import checked_terminal_role
            role_inputs=[checked_terminal_role(w,r,spec.plain(),read,row)
                         for w,r,row in zip(witness['roles'],green_file_case.ROLES,attempts,strict=True)]
            inputs=role_inputs[0][1]['sources']
            assert sorted(doc['text'] for doc in inputs)==sorted(documents)
            assert all(ctx['sources']==inputs for _,ctx,_ in role_inputs)
            tree=witness['tree']
            o,oc,_=role_inputs[0]
            a,ac,_=role_inputs[1]
            critic,cc,_=role_inputs[2]
            assert source_scope(inputs)==task['origin_dependencies']['sources']
            assert oc['intake']==ac['intake']==cc['intake'] and ac['predecessor']==cc['predecessor']
            assert ac['predecessor']['orchestrator']==o and cc['candidate']==a
            family=ac['predecessor']
            assert tree['basis']['family_ref']==family['family_ref']
            assert tree['basis']['bsep']==family['projection']['bsep_binding']['source_packet_id']
            green_quote_work.verify_tree(tree,inputs,o,a,spec,green_file_case.root_id(spec.task_id))
            assert cc['work']==green_file_case.projection(tree,quote_evidence=True)
            assert critic['verdict']==('ACCEPT' if result else 'REVISE')
            signed_original=tree['selected']['menu']['record']
            carrier=json.loads(read(witness['roles'][-1]['transport_result_ref']['path']))
            held=canonical(carrier['request_body'])
            wire_sha=digest(held)
            assert wire_sha==carrier['wire']['body_sha256'] and len(held)==carrier['wire']['body_bytes']
            assert carrier['request_body']['input'][0]['content'][0]['text']==witness['roles'][-1]['host_binding']['request']['context']
            if binding['normal_round_scope']['history_ordinal']==1 and (run/'CRITIC_WIRE.json').exists():
                assert (run/'CRITIC_WIRE.json').read_bytes()==held
            edges=[event for event in tree['events'] if event['kind']=='PARENT_CONSUMED']
            negative=None
            if edges:
                broken=copy.deepcopy(tree)
                # Substitute the terminal child return without changing any
                # original byte. The same fresh reader must refuse it.
                edge=next(event for event in broken['events'] if event['kind']=='PARENT_CONSUMED')
                broken['nodes'][edge['child']]['return_id']='file-return:'+'1'*64
                try:
                    green_quote_work.verify_tree(broken,inputs,role_inputs[0][0],role_inputs[1][0],spec,tree['root'])
                except ValueError as error:
                    assert error.args==('green_quote_replay_body_or_order',)
                    negative=error.args[0]
                else:
                    raise ValueError('green_quote_mismatched_return_accepted')
            report=dict(status='VERIFIED_SAVED_GREEN_QUOTE' if result else 'VERIFIED_REFUSED_GREEN_QUOTE',
                        result=result,result_sha256=result_sha,proof_ref=original_ref,tree=tree,critic=critic,
                        critic_projection=cc['work'],critic_wire_sha256=wire_sha,critic_wire_bytes=len(held),
                        original_menu_valid_to=signed_original['valid_to'],
                        rejected_substituted_return=negative,provider_attempts_observed=len(attempts),
                        edges=edges,roles=[dict(role=n,reservation_id=a['attempt_id'],outcome=a['outcome'],
                            accepted_product_sha256=w['host_binding']['product_sha256'])
                            for n,a,w in zip(green_file_case.ROLES,attempts,witness['roles'],strict=True)],
                        verified_signed_input_hashes=[digest(d.encode()) for d in documents],
                        replay_effects=0,replay_provider_calls=0)
    assert before==[digest(pilot_genesis.read(project,n)) for n in state_reads]
    print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    main()
