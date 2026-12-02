"""Offline-only Green pizzeria. Each consent belongs to one fresh simulated world."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from config import pilot_genesis as g

CODE = Path(__file__).resolve().parent.parent
BUNDLE = CODE.parent
SUPPORT = CODE / 'support/pizzeria'
PYTHON = CODE / '.venv-pilot/bin/python'
CART = [['mushroom',4,1425],['lemonade',4,250]]
TERMINAL = ('PASS_PORTABLE_PIZZERIA', 'CLOSED_BY_OPERATOR_NO_RETRY', 'FAILED_NO_AUTOMATIC_RETRY')
WORLD = re.compile(r'CONTROL_[a-f0-9]{32}')
MODULE = 'b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea'


class Stopped(Exception):
    pass


class Pizzeria:
    def __init__(self, build, data):
        g.require(data == BUNDLE/'Green Station data' and data.resolve(strict=True)==data and
                  data.stat().st_uid==os.getuid(),'pizzeria_owned_installation')
        # Older installations keep their original game identities and histories.
        # The ordinary workspace requires a pristine root for its first owner approval.
        legacy=any((data/name).exists() for name in ('private_menu_rooms','shared_training_worlds','field_player','shared-training-instrument.json','shared-cart-live-author.json'))
        separate=BUNDLE/'Online Pizzeria data'
        g.require(not (legacy and separate.exists()),'ambiguous_pizzeria_data_roots')
        self.training_data=data if legacy else separate
        self.training_data.mkdir(mode=0o700,exist_ok=True)
        info=self.training_data.lstat()
        g.require(self.training_data.resolve(strict=True)==self.training_data and self.training_data.is_dir()
                  and info.st_uid==os.getuid() and not info.st_mode&0o022,'pizzeria_local_data_owner')
        self.build = build
        self.manifest, _ = g.build_facts(build)
        self.additive_rules = self.helper('acceptance_boundary.py')['rules']()
        base = g.read(CODE, 'support/pizzeria/loopback_only.sb')
        g.require(g.digest(base)==self.manifest['pins']['support/pizzeria/loopback_only.sb'],'pizzeria_base_policy')
        self.loopback_policy = base.decode()+'\n'+self.additive_rules
        self.current = None

    def helper(self, name):
        relative = 'support/pizzeria/'+name
        path = CODE/relative
        body = g.read(CODE, relative)
        g.require(g.digest(body)==self.manifest['pins'][relative],'pizzeria_helper_changed')
        scope = {'__file__':str(path),'__name__':'portable_pizzeria_helper',
                 'POLICY':getattr(self,'loopback_policy',None)}
        exec(compile(body,str(path),'exec'),scope)
        return scope

    def roots(self):
        for run in sorted(BUNDLE.glob('CONTROL_*'), key=lambda p:p.name):
            if WORLD.fullmatch(run.name) and not run.is_symlink() and run.is_dir() and run.stat().st_uid==os.getuid():
                yield run

    def catalog(self):
        rows=[]
        for run in self.roots():
            path=run/'WORLD_OUTCOME.json'
            if path.is_file() and not path.is_symlink():
                result=json.loads(g.read(run,path.name))
                if result['status']=='PASS_PORTABLE_PIZZERIA':
                    rows.append(dict(world_id=result['world'],state='CLOSED',order_id=result['order']))
        return dict(worlds=rows,current_world=self.current)

    def close(self):
        return self.catalog()

    def history(self, name):
        run, = [run for run in self.roots() if (
            (run/'WORLD_OUTCOME.json').is_file() and
            json.loads(g.read(run,'WORLD_OUTCOME.json')).get('world')==name)]
        decision = json.loads(g.read(run,'WORLD_OUTCOME.json'))
        g.require(decision['status']=='PASS_PORTABLE_PIZZERIA','pizzeria_history_closed_world')
        return self.read_original(run, decision['original'])

    def read_original(self, run, expected):
        command=['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)(deny file-write*)\n'+self.additive_rules,
                 str(PYTHON),'-I','-S','-B',str(CODE/'config/tariff_history_read.py'),str(run),'--ticket']
        result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        original=json.loads(result.stdout)
        g.require(original==expected,'pizzeria_closed_history_changed')
        return original

    def control_review(self):
        gate_raw=g.read(BUNDLE,'CONTROL_REVIEW.json')
        gate=json.loads(gate_raw)
        g.require(gate['status']=='ACCEPTED_PORTABLE_PIZZERIA_CONTROLLED_SOURCE' and
                  gate['reviewer']=='/root/green_revision_reviewer' and gate['author']=='/root' and
                  gate['manifest_ref']['sha256']==self.build.identity,'pizzeria_control_review')
        for name,pin in gate['files'].items():
            cap=32*1024*1024 if name=='candidate/support/cpython/bin/python3.14' else None
            g.require(g.digest(g.read(BUNDLE,name,cap))==pin,'pizzeria_reviewed_source_changed')
        return g.digest(gate_raw)

    def __call__(self, observe, control):
        gate_pin=self.control_review()
        base=self.helper('local_peers.py')
        wallet=self.helper('wallet_room.py')
        checkout=self.helper('settlement_room.py')
        quote=self.helper('quote_session.py')
        tools=self.helper('green_session.py')
        run=BUNDLE/('CONTROL_'+uuid.uuid4().hex)
        run.mkdir(mode=0o700)
        save,load=quote['save'],quote['load']
        game=checkout['room_type'](base,wallet,quote)(run/'ROOM')
        # The owner installs an independently fingerprinted public export. Absent means local.
        settings=BUNDLE/'Hosted DRS.json'
        game.hosted=None
        if settings.exists() or settings.is_symlink():
            from app import hosted_drs
            game.hosted=hosted_drs.identity(json.loads(g.read(BUNDLE,settings.name)))
            g.require(game.hosted['endpoint']['host']=='127.0.0.1','hosted_local_forward_required')
            game.session=game.hosted['run_id']
            g.exclusive(BUNDLE,'HOSTED_USED_'+game.session.split(':')[1],game.session.encode())
        sessions=[]
        self.current=game.session
        phase='INITIALIZE'
        original=None
        failure=None
        outcome='FAILED_NO_AUTOMATIC_RETRY'

        def update(message,label='status'):
            observe(dict(name='pizzeria',label=label,event=dict(kind='PROGRESS',message=message)))

        def choose(prompt):
            observe(dict(name='customer',label='training_confirmation',event=dict(kind='DRAFT_READY',prompt=prompt)))
            action=control()
            if action==dict(kind='STOP'):raise Stopped()
            g.require(action==dict(kind='CONFIRM',intent=prompt),'pizzeria_exact_current_consent')

        def consent(actor, body):
            nonlocal phase
            phase='BANK_ACTIVATION' if actor=='bank' else 'MERCHANT_ACCEPTANCE'
            offer=body if actor=='bank' else body['offer']
            terms=offer['terms']
            g.require(terms['wasm_sha256']==MODULE and terms['currency']=='GAME_EUR' and terms['funding']=='MERCHANT'
                      and offer['world']==game.session,'pizzeria_training_terms')
            choose(dict(stage=actor,world=game.session,amount_minor=6700,fee_minor=50,opening_minor=8000,
                        shape=CART,terms=terms,valid_until=offer['valid_until'],binding=g.digest(body)))

        def allowance(action, *options, decision=b''):
            command=['/usr/bin/sandbox-exec','-p',self.loopback_policy,str(PYTHON),'-I','-S','-B',
                     str(CODE/'config/game_allowance_cli.py'),action,str(run),*options]
            proc=subprocess.run(command,input=decision,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if proc.returncode:
                with (run/(action+'_allowance.stderr.private')).open('xb') as stream:stream.write(proc.stderr)
                raise ValueError('pizzeria_simulated_role_allowance')
            return proc.stdout

        req=base['expect']
        build=self.build.identity
        try:
            save(run/'RUN_INTENT.json',dict(case='portable',mode='CONTROLLED',world=game.session,one_sale=True))
            expires=int(time.time())+2700
            from app.game_role_budget import terms
            decision=('APPROVE GAME '+g.digest(terms(game.session,expires,3))+'\n').encode()
            allowance('initialize','--world',game.session,'--ceiling','3','--expires',str(expires),decision=decision)
            phase='PEER_PROVISION'
            update('Starting five independent local participants and qualifying the pinned tariff.')
            def enroll(pin):
                choose(dict(stage='enroll',world=game.session,roster_sha256=pin,
                            file=run.name+'/HOSTED_ENROLLMENT.json'))
            game.begin('positive',consent,enroll)
            phase='CHECKED_QUOTE'
            update('Reading the current menu via DRS and asking the local controlled roles to prepare a native quote.')
            Green=quote['green_class'](base,tools)
            customer=Green(run,gate_pin,control=True)
            sessions.append(customer)
            # Install and synthetic grant are already created, but the game book
            # must be joined before the ordinary role operation starts.
            allowance('enroll','--actor','customer','--world',game.session)
            customer.ensure_current(build,start=True)
            state=req(game.view,'discover',{})
            g.require(state['quote_cart'] and state['revision']==2,'pizzeria_menu_scope')
            req(game.view,'read_quote_stock',{})
            sources=quote['helper'](run,'sources')
            if sources.returncode:
                (run/'SOURCE_FAILURE.stderr.private').write_bytes(sources.stderr)
                raise ValueError('pizzeria_quote_sources')
            selected=json.loads(sources.stdout)
            g.require(selected['world']==game.session,'pizzeria_wrong_quote_world')
            menu=json.loads(selected['documents'][0])
            observe(dict(name='drs',label='verified_menu',event=dict(kind='DISCOVERY_VERIFIED',
                revision=menu['revision'],body_sha256=menu['body_sha256'])))
            save(run/'SELECTED_INPUTS.json',selected)
            save(run/'customer/state/game_trace_scope.json',dict(version='green.game_trace_scope.v01',world=game.session))
            result=customer.submit_quote(selected,run,build,game)
            g.require(result['status']=='COMPLETED','pizzeria_quote_not_accepted')
            close=customer.stop()
            g.require(close.get('normal_disposition')=='EXITED' and close['exit_code']==0
                      and close['group_closed'] and close['reaped'],'pizzeria_quote_normal_exit')
            save(run/'CUSTOMER_GREEN_CLOSURE.json',close)
            sessions.pop()
            phase='CART_CONFIRMATION'
            choose(dict(stage='purchase',world=game.session,amount_minor=6700,fee_minor=50,opening_minor=8000,
                        shape=CART,quote_task=result['task_id']))
            phase='ONE_USE_MANDATE'
            approved=game.owner_message({'op':'grant'})
            g.require(approved['granted'] and approved['uses']==1 and approved['amount_minor']==6700,
                      'pizzeria_wallet_mandate')
            quote_id=approved['quote']['result_id']
            req(game.view,'wallet_quote_bind',dict(result_id=quote_id))
            req(game.view,'wallet_register',{})
            intent=req(game.view,'wallet_select',dict(result_id=quote_id))['confirmation']
            g.require(intent['amount_minor']==6700 and intent['result_id']==quote_id and
                      sorted([x['item'],x['quantity'],x['unit_price_minor']] for x in intent['lines'])==sorted(CART),
                      'pizzeria_wallet_cart_changed')
            save(run/'PURCHASE_INTENT.json',dict(world=game.session,intent=intent,use=1))
            phase='BANK_SUBMIT_ONCE'
            state=req(game.view,'wallet_pay',dict(intent=intent))
            g.require(state['checkout_status']=='PAYMENT_CONFIRMED','pizzeria_bank_outcome_requires_reconciliation')
            order_id=state['payment_order']['order_id']
            settlement=game.merchant_settlement()
            phase='ONE_KITCHEN_TICKET'
            state=req(game.view,'submit_first_ticket',dict(order_id=order_id))
            g.require(state['checkout_status']=='TICKET_RECEIVED','pizzeria_ticket_outcome_unconfirmed')
            bank=game.owner_message({'op':'bank'})
            kitchen=game.owner_message({'op':'kitchen'})
            g.require(bank['order_id']==kitchen['order_id']==order_id,'pizzeria_persisted_outcome_binding')
            counts=game.counts()
            account=checkout['observed_account'](game)
            g.require(counts==dict(debits=1,amount_minor=6700,uses=['POSTED'],statements=1,tickets=1) and
                      account==dict(opening_minor=8000,remaining_minor=1300,debits=[(order_id,6700)]),
                      'pizzeria_one_effect_readback')
            tree=load(run/'VERIFIED_TREE.json')
            edge,=tree['edges']
            report=load(game.state('bank')/'tariff_original_settlement.json')
            order=report['order']
            payment=load(game.state('bank')/'wallet_bank_receipt.json')['value']['statement']
            ticket=load(game.state('kitchen')/'private/kitchen/outcomes'/(g.digest(order)+'.json'))['receipt']
            original=dict(world_id=game.session,order_id=order_id,game_balance_minor=1300,game_debits=1,kitchen_tickets=1,
                          ticket_id=ticket['value']['ticket_id'],merchant_receipt_id=payment['value']['receipt_id'],
                          signed_settlement_sha256=settlement['signed_sha256'],payment_sha256=g.digest(payment),
                          ticket_sha256=g.digest(ticket),entries=settlement['movements'],module=settlement['native']['module_sha256'],
                          native=settlement['native'],role_attempts=3,external_provider_calls=0)
            save(run/'PURCHASE_READBACK.json',dict(original=original,signed_settlement=report['signed'],paid_statement=payment,
                kitchen_ticket=ticket,recipe_edge=edge,recipe_return=tree['tree']['nodes'][edge['child']]['return_body']))
            phase='PASSIVE_READBACK'
            update('The bank posted one debit and the kitchen issued one ticket. Closing the world and verifying durable history.')
            outcome='PASS_PORTABLE_PIZZERIA'
        except Stopped:
            outcome='CLOSED_BY_OPERATOR_NO_RETRY'
        except BaseException as error:
            failure=quote['failure'](error,phase)
            save(run/'FIRST_FAILURE.json',failure)
        finally:
            secondary=[]
            for session in sessions:
                try:session.stop()
                except Exception as error:secondary.append(quote['failure'](error,'GREEN_CLOSURE'))
            closure=game.close()
            save(run/'CLOSURE.json',dict(peers=closure,secondary=secondary))
            if outcome=='PASS_PORTABLE_PIZZERIA':
                try:
                    g.require(closure['closed'] and not secondary,'pizzeria_peer_close')
                    self.read_original(run,original)
                except Exception as error:
                    failure=quote['failure'](error,'PASSIVE_READBACK')
                    save(run/'FIRST_FAILURE.json',failure)
                    outcome='FAILED_NO_AUTOMATIC_RETRY'
        report=dict(status=outcome,world=game.session,order=original['order_id'] if original else None,
                    original=original,failure=failure,closed=closure['closed'])
        save(run/'WORLD_OUTCOME.json',report)
        return report
