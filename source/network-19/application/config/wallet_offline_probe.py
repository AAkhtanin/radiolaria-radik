"""Owned fixture provisioning and provider-free, exact role-wire observation."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import secrets
import sys
import time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parent.parent


def owners(room, build, case):
    from app import wallet_contract as w, network08_identity as identity
    c,p=w.c,w.payment
    customer,bank=(room/role/'STATE' for role in ('customer','bank'))
    authority=c.crypto.generate_root_signer_capability_v01(root_id='root:radik:wallet_owner')
    keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(authority,))
    anchors=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
    wallet,issuer=customer/'private/wallet',bank/'private/issuer'
    wallet.mkdir(mode=0o700)
    issuer.mkdir(mode=0o700)
    expected='TRAINING_'+secrets.token_hex(16).upper()
    alternate='TRAINING_'+secrets.token_hex(16).upper()
    reference='walletref:'+secrets.token_hex(32).translate(
        str.maketrans('0123456789abcdef','abcdefghijklmnop'))
    cell='cell-'+secrets.token_hex(16)+'.json'
    fields=dict(cardholder=expected,PAN='4242424242424242',expiry='12/34')
    identity.save(issuer/'test_record.json',dict(fields,initial_balance_minor=5000),private=True)
    if case!='missing_cell':
        identity.save(wallet/cell,dict(fields,cardholder=alternate if case=='holder_mismatch' else expected),
                      private=True)
    identity.save(wallet/'mapping.json',dict(version=w.MODE,reference=reference,cell=cell),private=True)
    for folder in (wallet,issuer):
        identity.save(folder/'read_barrier_probe',b'wallet-custody-probe',private=True,raw=True)
    for folder in (customer,bank):
        identity.save(folder/'wallet_owner_anchor.json',anchors)
    print(json.dumps(dict(provisioned=True,owner_anchor_sha256=c.sha(anchors))),flush=True)

    for line in sys.stdin:
        command=json.loads(line)
        if command['op']=='grant':
            roles={role:identity.public(c.decode(identity.read(room/role/'STATE/public_export.json')),build.identity)
                   for role in ('customer','bank','pizzeria')}
            world=roles['customer']['run_id']
            c.require(all(value['run_id']==world for value in roles.values()),'wallet_fixture_roster')
            now=int(time.time())
            mandate=dict(version=w.MODE,mandate_id='mandate:'+secrets.token_hex(32),wallet_root=p.CUSTOMER,
                world=world,build=build.identity,bank_root=p.BANK_ROOT,bank_anchor=c.sha(roles['bank']['public_keys']),
                customer_anchor=c.sha(roles['customer']['public_keys']),merchant=p.PIZZERIA,item='pepperoni',
                quantity=1,currency=p.POLICY['currency'],maximum_minor=1500,uses=1,issued_at=now,valid_until=now+1800)
            identity.save(customer/'wallet_owner_mandate.json',
                          c.sign(authority,keys,'WALLET_OWNER_MANDATE',mandate,w.MANIFEST))
            registration=dict(version=w.MODE,world=world,reference=reference,expires_at=now+1800,customer=p.CUSTOMER)
            identity.save(customer/'wallet_registration.json',
                          c.sign(authority,keys,'WALLET_OWNER_REGISTRATION',registration,w.MANIFEST))
            if case in ('green_control','green_live'):
                bridge=c.decode(identity.read(room/'wallet_bridge_public.json'))
                c.shape(bridge,('bridge_public','build'))
                c.require(bridge['build']==build.identity and len(bridge['bridge_public'])==64,
                          'wallet_fixture_bridge_build')
                admitted=dict(version=w.GREEN_ADMISSION,mode='CONTROLLED_GREEN' if case=='green_control' else 'LIVE_GREEN',
                              world=world,build=build.identity,bridge_public=bridge['bridge_public'])
                identity.save(customer/'wallet_green_admission.json',
                              c.sign(authority,keys,'WALLET_GREEN_ADMISSION',admitted,w.MANIFEST))
            report=dict(granted=True,amount_limit_minor=1500,maximum_uses=1,real_money=False)
        elif command['op']=='proposal':
            c.require(case not in ('green_control','green_live'),'wallet_fixture_proposal_mode')
            projection=command['case']
            result=c.decode(identity.read(room/'customer_wire.json'))
            c.require(result['projection']==projection and result['intent']==w.LOOKUP
                and result['provider_calls']==0 and result['boundary']=='EXACT_SERIALIZER_CONTROLLED_ROLE_ROUND',
                'wallet_controlled_role_receipt')
            proposal=dict(classification='CONTROLLED_NO_PROVIDER',world=projection['world'],case_sha256=c.sha(projection),
                          proposal=result['intent'],role_boundary_sha256=c.sha(result))
            report=c.sign(authority,keys,'WALLET_CONTROLLED_PROPOSAL',proposal,w.MANIFEST)
        elif command['op']=='scan':
            markers={expected.encode(),alternate.encode(),b'4242424242424242',b'4242 4242 4242 4242',
                     b'4242-4242-4242-4242',b'12/34'}
            markers.update(hashlib.sha256(v).hexdigest().encode() for v in tuple(markers))
            scans=0
            roots=(room/'bank'/'STATE'/'private'/'issuer',room/'customer'/'STATE'/'private'/'wallet')
            selected=list(room.rglob('*'))
            role_files=[]
            if case in ('green_control','green_live'):
                c.require(room.name=='game','wallet_scan_owned_green_game')
                for role in ('wallet-customer','wallet-bank'):
                    project=room.parent/role
                    c.require(project.resolve(strict=True)==project,'wallet_scan_owned_green_project')
                    role_files.extend(project/name for name in
                        ('state/console_model_turns.json','state/wallet_role_scope.json'))
                    for name in ('workspace/owner_documents/input','workspace/owner_documents/output',
                                 'review/direct_plan_passage/transport_observations'):
                        folder=project/name
                        c.require(folder.resolve(strict=True)==folder,'wallet_scan_owned_green_directory')
                        role_files.extend(folder.rglob('*'))
                    sessions=project/'review/pilot_sessions'
                    c.require(sessions.resolve(strict=True)==sessions,'wallet_scan_owned_green_sessions')
                    session,=sessions.iterdir()
                    c.require(session.resolve(strict=True)==session and session.is_dir(),
                              'wallet_scan_owned_green_session')
                    role_files.append(session/'receipt.json')
                    children=session/'child_evidence'
                    c.require(children.resolve(strict=True)==children,'wallet_scan_owned_green_evidence')
                    role_files.extend(children.rglob('*.json'))
                selected.extend(role_files)
            role_count=0
            for path in selected:
                if not path.is_file() or path.is_symlink() or any(path.is_relative_to(r) for r in roots):
                    continue
                if path.name.endswith('.pem') or any(part in path.parts for part in ('.codex','local_operator_private')):
                    continue
                # Small rolling window also checks SQLite and browser artifacts without a memory-bound assumption.
                before=b''
                with path.open('rb') as f:
                    while data:=f.read(65536):
                        block=before+data
                        c.require(not any(marker in block for marker in markers),'wallet_persisted_private_marker')
                        before=block[-128:]
                scans+=1
                role_count+=int(not path.is_relative_to(room))
            report=dict(scanned_files=scans,forbidden_matches=0,excluded_owned_fixture_stores=2,
                        secret_digests_retained=False,short_challenge_checked_by_schema=True,
                        green_allowlist_files=role_count)
        else:
            raise ValueError('wallet_offline_owner_operation')
        print(json.dumps(report,sort_keys=True),flush=True)


def model_wire(room, role, material):
    from app import dynamic_roles as d, network15_bank_context as bank, ordinary_rehearsal
    from app import openai_plan_transport as plan, wallet_contract as w, wallet_model
    from app.contracts import canonical,digest
    from app.task_spec import TaskSpec, TASK_VERSION
    from jsonschema import Draft202012Validator

    c=w.c
    world=material['world']
    if role=='customer':
        projection=material['projection']
        goal='Find the permitted payment method for one pepperoni pizza in this simulated game.'
        criterion=wallet_model.CUSTOMER_CRITERION
    else:
        from app import checkout_statement
        order=material['order']
        keys=material['bank_keys']
        checkout_statement.verify(material['statement'],order,(keys,))
        projection=bank.observation(order,material['statement'])
        goal=bank.QUESTION
        criterion=wallet_model.BANK_CRITERION
    wallet_model.validate_public_view(role,projection)
    source=canonical(projection).decode()
    source_id='radik:source:'+secrets.token_hex(16)
    now=int(time.time())
    spec=TaskSpec(TASK_VERSION,'radik-task:'+secrets.token_hex(16),'explain',goal,criterion,
                  'local_informational',(source_id,),(source_id,),None,None,now)
    doc=dict(source_ref=source_id,revision=1,sha256=digest(source.encode()),text=source,observed_at=now)
    scopes=digest(d.source_scope([doc]))
    selected=dict(schema=wallet_model.SCHEMA,participant=role,world=world,goal=goal,criterion=criterion,
                  source=source,source_sha256=doc['sha256'])
    profile=plan._request_profile(None)
    contexts=[]
    predecessor=None
    controlled_architect=None
    for phase in ('orchestrator','architect','critic'):
        value=dict(version=d.HOST_CRITIC_CONTEXT_VERSION if phase=='critic' else d.HOST_CONTEXT_VERSION,
            role=phase,task_id=spec.task_id,topic=spec.topic,task=spec.plain(),sources=[doc],source_successor=None,
            policy=dict(save_allowed=False,consent_ref=None,valid_to=now+600,revision=1,workspace_ref='workspace:wire_control'),
            source_scope_sha256=scopes,available_exact_spans=d.available_exact_spans([doc]),
            span_unit='UTF8_BYTE_OFFSETS',product_limits=d.PRODUCT_LIMITS,
            intake=dict(intake_root_ref='intake:controlled_wire',intake_root_sha256=digest(spec.plain()),
                        task_spec_sha256=digest(spec.plain()),current_source_scope_sha256=scopes),
            predecessor=predecessor,candidate=controlled_architect,
            work=None if phase!='critic' else dict(provider_calls=0,effects=0,route='short'))
        if phase=='critic':
            value['subject']=d.critic_subject(spec,controlled_architect,value['work'],[doc])
        schema=d.closed_role_schema(phase,value)
        context=canonical(value).decode()
        body=plan.build_request_body(role=phase,context=context,output_schema=schema,profile=profile)
        request=d.DynamicRoleRequest(None,phase,context,canonical(schema),body,None)
        audit=wallet_model.verify(body,request,selected,profile,canonical,json.loads,participant=role)
        product=ordinary_rehearsal._product(value)
        if phase=='architect':
            product['statement']=canonical(w.LOOKUP).decode() if role=='customer' else (
                'The quoted game debit is posted. The original statement can be looked up read-only.')
            controlled_architect=product
        public={name:product[name] for name in schema['properties']}
        Draft202012Validator(schema).validate(public)
        if phase=='orchestrator':
            predecessor=dict(family_ref='family:controlled_wire',projection=dict(route='short'),
                 orchestrator_sha256=digest(product),orchestrator=product)
        contexts.append(dict(phase=phase,audit=audit,bytes=len(body),controlled_response_sha256=digest(public)))
    # Exercise the exact propose() pre-budget branch with a typed request and an
    # otherwise valid schema containing a deliberately forbidden earlier return.
    from app.network08_identity import save
    from app.pilot_browser import BrowserBridge, MATERIALS
    project=room/('wallet-'+role)
    project.mkdir(mode=0o700)
    (project/'state').mkdir(mode=0o700)
    save(project/wallet_model.SCOPE,selected)
    bridge=object.__new__(BrowserBridge)
    bridge.project=project
    bridge.prompt_for=lambda *_: {'source_root':str(project/MATERIALS)}
    bridge.view=SimpleNamespace()
    forwarded=[]
    bridge.send=forwarded.append
    def ui_request(raw):
        return dict(goal=goal,criterion=criterion,profile='explain',candidate=None,
                    files=[dict(name='wallet-observation.txt',content=base64.b64encode(raw).decode())])
    try:
        bridge.prepare(1,ui_request(b'TRAINING_0123456789ABCDEF0123456789ABCDEF'))
    except ValueError as error:
        c.require(error.args==('wallet_private_boundary_refused',),'wallet_ingress_rejection_category')
    else:
        raise AssertionError('wallet_ingress_rejection_missing')
    c.require(not (project/MATERIALS).exists() and not forwarded,'wallet_ingress_refusal_persisted')
    bridge.prepare(1,ui_request(source.encode()))
    c.require(len(forwarded)==1 and Path(forwarded[0]['paths'][0]).read_bytes()==source.encode(),
              'wallet_ingress_safe_projection_not_forwarded')
    sender=object.__new__(plan.OpenAIPlanTransport)
    sender.project=project
    sender.request_profile=lambda:profile
    sender._reserved_role_requests={}
    def unexpected(*_args,**_kwargs):
        raise AssertionError('wallet_rejection_reached_durable_or_transport_boundary')
    sender._persist=unexpected
    sender._source=unexpected
    sender._connection=unexpected
    for sentinel in ('TRAINING_'+('0123456789ABCDEF'*2),
                     'a'*16+('42'*8)+'b'*16):
        altered=json.loads(context)
        altered['candidate']['statement']=sentinel
        altered['subject']=d.critic_subject(spec,altered['candidate'],altered['work'],[doc])
        schema=d.closed_role_schema('critic',altered)
        text=canonical(altered).decode()
        body=plan.build_request_body(role='critic',context=text,output_schema=schema,profile=profile)
        request=d.DynamicRoleRequest(None,'critic',text,canonical(schema),body,None)
        try:
            sender.propose(role='critic',context=text,output_schema=schema,role_request=request)
        except ValueError as error:
            c.require(error.args==('wallet_private_boundary_refused',),'wallet_inert_rejection_category')
        else:
            raise AssertionError('wallet_inert_rejection_missing')
    c.require(sorted(p.name for p in (project/'state').iterdir())==['wallet_role_scope.json'],
              'wallet_inert_rejection_durable_artifact')
    result=dict(boundary='EXACT_SERIALIZER_CONTROLLED_ROLE_ROUND',provider_calls=0,
        projection=projection,roles=contexts,role=role,negative='REFUSED_BEFORE_RESERVATION_AND_PERSISTENCE',
        ingress='ORDINARY_BROWSER_PREPARE_EXACT_SAFE_SOURCE_AND_REFUSAL_BEFORE_WRITE',
        ordinary_live_transport_executed=False)
    if role=='customer':
        parsed=c.decode(controlled_architect['statement'].encode())
        c.require(parsed==w.LOOKUP,'wallet_controlled_proposal_type')
        result['intent']=parsed
    save(room/(role+'_wire.json'),result)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('provision','model'))
    p.add_argument('room',type=Path)
    p.add_argument('case')
    args=p.parse_args()
    room=args.room.resolve(strict=True)
    if room.is_relative_to(ROOT) or not room.is_dir():
        raise ValueError('wallet_fixture_owned_room')
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='wallet_offline_probe')
    build=entry['admit_sources']()
    entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    if args.action=='provision':
        owners(room,build,args.case)
    else:
        model_wire(room,args.case,json.load(sys.stdin))


if __name__=='__main__':
    main()
