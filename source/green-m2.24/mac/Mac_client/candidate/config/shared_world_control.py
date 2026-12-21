"""Bridge ordinary Green controls to separately owned shared-world peers."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import uuid

from config import pilot_genesis as g
from config.private_menu_control import CODE


# Seatbelt keeps a specific loopback allow even when a general deny follows it.
# Field peers start with their own deny-by-default network policy.
FIELD_PEER_POLICY = """(version 1)
(allow default)
(deny network*)
(allow network-bind (local ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
"""

class World:
    def __init__(self,data,pizzeria,build=None,*,workspace=None):
        self.data=data
        self.workspace=workspace if workspace is not None else data
        self.build=build
        self.advice=None
        self.advice_channel=None
        self.instrument=data/'shared-training-instrument.json'
        self.store=data/'shared_training_worlds'
        self.store.mkdir(mode=0o700,exist_ok=True)
        self.rules=pizzeria.loopback_policy
        self.field_rules=FIELD_PEER_POLICY+pizzeria.additive_rules
        self.admit=pizzeria.control_review
        self.seats={}
        self.stock=self.stock_binding=self.stock_lock=self.stock_bridge=None
        self.input_lock=threading.RLock()
        self.record=None
        self.guest_link=None
        self.pending_redemption=None
        self.guest_error=None
        self.role=None
        self.closing=set()
        from config.field_workflow import Workflow
        self.field=Workflow(self)

    def reset(self):
        self.seats={}
        self.role=self.record=self.advice=self.guest_link=self.pending_redemption=self.guest_error=None
        self.closing=set()
        self.advice_channel=None
        self.field.applied={}
        self.field.error=None

    def view(self,seat):
        folder,proc,index=seat
        if not (folder/'view.json').is_file():
            return dict(stage='STARTING' if proc.poll() is None else 'FAILED')
        value=json.loads(g.read(folder,'view.json'))
        if value['stage']!='CLOSED' and proc.poll() is not None:
            return dict(value,stage='FAILED',exchange=None)
        return dict(value,pending=value['completed']<index)

    def snapshot(self):
        field=self.field.snapshot()
        return dict(self.seat_snapshot(),field=field)

    def seat_snapshot(self):
        if self.record:return self.record
        if self.role:
            if self.pending_redemption is not None:
                status=self.guest_link.state()
                if status=='READY':
                    self.dispatch(self.role,'redeem',self.pending_redemption)
                    self.pending_redemption=None
                elif status=='REFUSED':
                    self.pending_redemption=None
                    self.guest_error='guest_relay_refused_check_host_enrollment'
                else:
                    return dict(self.view(self.seats[self.role]),stage='CONNECTING')
            main=self.view(self.seats[self.role])
            if self.role=='pizzeria' and 'kitchen' in self.seats:
                kitchen=self.view(self.seats['kitchen'])
                main=dict(main,kitchen={k:kitchen[k] for k in ('stage','result','counts','exchange') if k in kitchen})
            if self.guest_error:main=dict(main,error=self.guest_error)
            if self.guest_link and main.get('stage')=='WAITING' and main.get('exchange'):
                main=dict(main,exchange=self.guest_link.request(main['exchange']))
            if self.advice:
                main=dict(main,advice=self.advice)
            return main
        history=[]
        for f in sorted(self.store.iterdir()):
            if re.fullmatch('[0-9a-f]{32}',f.name) and (f/'admission.json').is_file() and (f/'view.json').is_file():
                value=json.loads(g.read(f,'view.json'))
                if value['role']!='kitchen':history.append(dict(id=f.name,world=value['world'],role=value['role']))
        return dict(stage='IDLE',history=history[-20:])

    def start(self,role,body):
        path=self.store/uuid.uuid4().hex
        py=CODE/'.venv-pilot/bin/python'
        with (self.store/(path.name+'.stderr.private')).open('xb') as err:
            policy=self.rules
            if 'field_end' in body:
                policy=self.field_rules
                for port in body['field_routes'].values():
                    g.require(type(port) is int and 1024<=port<=65535,'field_peer_route')
                    policy+=f'(allow network-outbound (remote ip "localhost:{port}"))\n'
                g.exclusive(self.store,path.name+'.field-policy.json',g.canonical(dict(
                    role=role,allowed_ports=sorted(body['field_routes'].values()),sha256=g.digest(policy.encode()))))
            fds=[]
            try:
                if role=='pizzeria':
                    if self.stock is None:
                        g.require(not (self.data/'Personal Green/kitchen-stock.sqlite').exists(),'stock_owner_control_required')
                    else:
                        self.stock_lock=self.stock.admission_lock()
                        self.stock_binding=self.stock.binding()
                        fds.append(self.stock_lock)
                        if self.stock_binding:body=dict(body,stock=self.stock_binding)
                if role=='kitchen' and self.stock_binding:
                    from .stock_bridge import Bridge
                    self.stock_bridge=Bridge(self.stock,self.stock_binding)
                    fds.extend(self.stock_bridge.child)
                    body=dict(body,stock=self.stock_binding,stock_pipe=list(self.stock_bridge.child))
                proc=subprocess.Popen(['/usr/bin/sandbox-exec','-p',policy,str(py),'-I','-S','-B',
                    str(CODE/'config/shared_world_peer.py'),str(path)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                    stderr=err,start_new_session=True,pass_fds=tuple(fds))
            except BaseException:
                if role=='kitchen' and self.stock_bridge:self.stock_bridge.finish();self.stock_bridge=None
                if role=='pizzeria' and self.stock_lock is not None:os.close(self.stock_lock);self.stock_lock=self.stock_binding=None
                raise
            if role=='kitchen' and self.stock_bridge:self.stock_bridge.start()
        self.seats[role]=[path,proc,0]
        with proc.stdin as stream:stream.write(g.canonical(dict(body,role=role))+b'\n')

    def dispatch(self,role,action,body):
        with self.input_lock:
            if action in ('propose','prepare_live'):
                from app.shared_cart_author import public_question
                public_question(body)
            seat=self.seats[role]
            folder,proc,index=seat
            g.require(proc.poll() is None and (folder/'view.json').is_file(),'shared_seat_not_live')
            g.require(role not in self.closing and not self.view(seat)['pending'],'shared_seat_busy')
            g.exclusive(folder,f'input_{index+1}.json',g.canonical(dict(action=action,value=body)))
            seat[2]+=1

    def home_action(self,action,value):
        expected={'home_link':'pizzeria','home_cart':'customer','home_confirm':'customer'}
        g.require(expected.get(action) == self.role and self.role in self.seats,'public_private_membership_required')
        if self.field.player.invite:
            self.field.live_action()
        self.dispatch(self.role,action,value)

    def command(self,data):
        g.require(type(data) is dict and set(data)=={'action','value'},'shared_command_shape')
        action,value=data['action'],data['value']
        g.require(action not in ('home_link','home_cart','home_confirm'),'public_use_personal_checkout')
        if isinstance(action,str) and action.startswith('field_'):
            if action in ('field_card','field_open','field_claim','field_lobby_create','field_lobby_join'):self.admit()
            self.field.command(action,value)
            return
        if action=='download_trace':
            recorded=bool(self.record)
            g.require(type(value) is str and re.fullmatch('gameorder:[a-f0-9]{64}',value),'shared_trace_order')
            view=self.record if recorded else self.view(self.seats['customer']) if self.role=='customer' else {}
            row=next((r for r in view.get('orders',[]) if r['order_id']==value),{})
            ref=row.get('trace') or {}
            g.require(ref.get('status') in ('SAVED','SAVED_WITH_GAPS') and ref['order_id']==value and
                      re.fullmatch('[a-f0-9]{32}',ref['trace_id']),'shared_trace_unavailable')
            name='purchase-'+ref['trace_id']+'.otlp.json'
            folder=self.store/self.record_folder if recorded else self.seats['customer'][0]
            raw=g.read(folder,name,cap=1048576)
            g.require(ref['file']==name and g.digest(raw)==ref['sha256'],'shared_trace_file_changed')
            return dict(name=name,sha256=ref['sha256'],text=raw.decode('utf-8'))
        if action=='history_back' and not self.role:
            self.record=None
            return
        if action=='open':
            g.require(not self.role and type(value) is str and re.fullmatch('[0-9a-f]{32}',value),'shared_history_id')
            f=self.store/value
            g.require((f/'admission.json').is_file(),'shared_history_admission')
            old=json.loads(g.read(f,'view.json'))
            exit_note=json.loads(g.read(f,'field_leave.json')) if (f/'field_leave.json').exists() else {}
            answers=[]
            for entry in sorted(f.glob('advice_*_verified.json')):
                match=re.fullmatch('advice_([a-f0-9]{32})_verified.json',entry.name)
                if not match:continue
                case=json.loads(g.read(f,'advice_'+match[1]+'.json'))
                record=json.loads(g.read(f,entry.name))
                proof=record['proof'];result=record['result'];doc=json.loads(case['document'])
                g.require(proof['beginning_source_sha256']==g.digest(case['document'].encode())
                          and doc['facts']['role']==old['role'] and doc['facts']['world']==old['world']
                          and result['task_id']==proof['task_id'] and result['result_sha256']==proof['result_sha256'],
                          'field_advice_recorded_source_mismatch')
                answers.append(dict(goal=case['goal'],role=old['role'],statement=result['statement'],task_id=result['task_id']))
            self.record_folder=f.name
            self.record=dict(stage='RECORDED',departure=exit_note,recorded_advice=answers,**{k:old[k] for k in ('role','world','identity','result','account','tariff','orders') if k in old})
            return
        if action=='start':
            g.require(not self.role and not self.field.player.invite and type(value) is dict,'shared_one_session_per_launch')
            role=value.get('role')
            g.require(role in ('pizzeria','bank','customer'),'shared_choose_role')
            expected={'pizzeria':{'role','directory','port','kitchen_port'},'bank':{'role','offer','port'},'customer':{'role','offer'}}[role]
            g.require(set(value)==expected,'shared_role_start_shape')
            self.admit()
            guest_offer=role=='customer' and isinstance(value['offer'],dict) and value['offer'].get('version')=='green.guest_offer.v01'
            if role=='pizzeria':
                self.start(role,dict(directory=value['directory'],port=value['port']))
                self.kitchen_port=value['kitchen_port']
            else:
                role_start={k:v for k,v in value.items() if k!='role'}
                if guest_offer:
                    from config.guest_link import GuestLink
                    self.guest_link=GuestLink(self.store,value['offer'])
                    role_start=dict(offer=value['offer']['offer'], guest_ports=self.guest_link.ports)
                elif role=='bank' and not self.instrument.exists():
                    import secrets
                    role_start['private_setup']=dict(cardholder='TRAINING_'+secrets.token_hex(12).upper(),
                                                     challenge=f'{secrets.randbelow(1000):03d}')
                else:
                    info=self.instrument.lstat()
                    g.require(info.st_mode&0o777==0o600,'shared_private_instrument_mode')
                    role_start['private_setup']=json.loads(g.read(self.instrument.parent,self.instrument.name,cap=1024))
                    self.instrument.unlink()
                live_key=self.instrument.parent/'shared-cart-live-author.json'
                if role=='customer' and live_key.exists():
                    role_start['live_author']=json.loads(g.read(live_key.parent,live_key.name,cap=1024))
                self.start(role,role_start)
            self.role=role
            self.record=None
            return
        g.require(self.role is not None,'shared_membership_required')
        if action=='revoke_advice':
            from app import field_owner_advice as permit
            g.require(self.advice_channel and self.advice_channel[0]['case_id']==value,'field_advice_no_active_grant')
            g.exclusive(self.workspace,permit.reference(value,'revoked'),g.canonical(dict(case_id=value,revoked=True)))
            self.advice_channel=None
            self.advice['revoked']=True
            return
        if self.field.player.invite:
            g.require(action in ('prepare_advice','verify_advice','preview_advice','preview','preview_catalogue','publish','activate_tariff',
                       'preview_tariff','discover','propose','prepare_live','import_live','decline','confirm','reconcile','ticket','next_order','revoke'),
                      'use_field_owner_controls')
            self.field.live_action()
        if action=='prepare_advice':
            self.prepare_advice(value)
        elif action=='verify_advice':
            self.verify_advice(value)
        elif action=='preview_advice':
            self.preview_advice(value)
        elif action=='start_kitchen':
            g.require(self.role=='pizzeria' and 'kitchen' not in self.seats,'shared_merchant_kitchen_only')
            view=self.view(self.seats[self.role])
            g.require(view['stage']=='WAITING' and view['exchange']['merchant']['role']=='pizzeria','shared_merchant_offer_ready')
            self.start('kitchen',dict(offer=view['exchange'],port=self.kitchen_port))
        elif action=='redeem_kitchen':
            g.require(self.role=='pizzeria','shared_merchant_kitchen_only')
            self.dispatch('kitchen','redeem',value)
        elif action=='close':
            self.close()
        elif action=='redeem' and self.guest_link:
            g.require(type(value) is dict and set(value)=={'membership','instrument'},'guest_delivery_required')
            if self.guest_link.process is None:
                self.guest_link.connect()
            g.require(self.guest_link.state()!='REFUSED','guest_relay_closed_new_enrollment_required')
            self.pending_redemption=value
        else:self.dispatch(self.role,action,value)

    def advice_context(self):
        # Only public facts owned by this seat may cross the model boundary.
        view=self.view(self.seats[self.role])
        g.require(not view.get('pending') and view['stage'] not in
                  ('WAITING','CLOSED','FAILED','STARTING','INVITATION_ISSUED'),'online_role_not_ready')
        facts=dict(role=self.role,world=view['world'],installation=view['identity'])
        if self.role=='bank':
            g.require(view.get('tariff') and view['stage']!='TARIFF_REVIEW','online_bank_accept_terms_first')
            offer=view.get('offer') or {}
            terms=offer.get('terms') or {}
            g.require(type(terms.get('rate_bps')) is int,'online_bank_tariff_unavailable')
            facts['tariff']={k:terms[k] for k in ('rate_bps','minimum_minor','maximum_minor')}
            facts['offer_sha256']=view['offer_sha256']
        else:
            menu=view.get('menu')
            g.require(menu is not None,'online_read_current_menu')
            facts['menu']=dict(revision=menu['revision'],currency='GAME_EUR',
                               items=[{k:i[k] for k in ('item','category','available','unit_price_minor')}
                                      for i in menu['items']])
        return facts

    def prepare_advice(self,question):
        from app.shared_cart_author import public_question
        g.require(type(question) is str and question.strip()==question and bool(question),'online_public_question')
        public_question(question.replace('%',' percent '))
        context=self.advice_context()
        case_id=uuid.uuid4().hex
        document=dict(version='green.online_owner_advice.v02',case_id=case_id,facts=context)
        wire=g.canonical(document)
        self.advice=dict(case_id=case_id,goal=question,criterion='Use the attached current public role record.',
                         document=wire.decode(),source_sha256=hashlib.sha256(wire).hexdigest())
        folder=self.seats[self.role][0]
        g.exclusive(folder,'advice_'+case_id+'.json',g.canonical(self.advice))

    def verify_advice(self,case_id):
        from config.network14_bridge import verify_green_result
        case=self.advice
        g.require(case is not None and case['case_id']==case_id and self.build is not None,'online_advice_case')
        from app import field_owner_advice as permit
        channel=self.advice_channel
        g.require(channel and channel[0]['case_id']==case_id and permit.gate_time(channel[0]) and
                  not (self.workspace/permit.reference(case_id,'revoked')).exists()
                  and permit.current_seat(self,case)==channel[0]['seat'],'field_advice_permission_changed')
        if 'verified' in case:
            return
        wire=case['document'].encode()
        statement,receipts=verify_green_result(self.build,self.workspace,case['goal'],case['criterion'],wire,owner_case=channel[0])
        g.require(receipts['beginning_source_sha256']==case['source_sha256'],'online_advice_source')
        # Free language remains free language. The owner must select an explicit
        # unit-qualified value and separately approve the native preview.
        tokens=[]
        if self.role!='customer':
            unit=r'GAME[ _]EUR' if self.role=='pizzeria' else r'%'
            pattern=r'(?<![\w.,+−-])([0-9]{1,5})(?:[.,]([0-9]{1,2}))?[ ]*'+unit+r'(?!\w)'
            for match in re.finditer(pattern,statement,re.IGNORECASE):
                value=int(match[1])*100+int((match[2] or '').ljust(2,'0'))
                if (100<=value<=100000 if self.role=='pizzeria' else 0<=value<=1000) and value not in tokens:
                    tokens.append(value)
        result=dict(statement=statement,values=tokens,task_id=receipts['task_id'],result_sha256=receipts['result_sha256'])
        g.exclusive(self.seats[self.role][0],'advice_'+case_id+'_verified.json',
                    g.canonical(dict(result=result,proof=receipts)))
        case['verified']=result

    def preview_advice(self,value):
        case=self.advice
        keys={'case_id','value','result_sha256'}
        if self.role=='pizzeria':
            keys.update(('item','category'))
        g.require(case is not None and 'verified' in case and type(value) is dict and set(value)==keys
                  and value['case_id']==case['case_id'] and value['result_sha256']==case['verified']['result_sha256'],
                  'online_advice_verified_selection')
        g.require(type(value['value']) is int and value['value'] in case['verified']['values']
                  and self.role in ('pizzeria','bank'),'online_advice_select_returned_value')
        from app import field_owner_advice as permit
        channel=self.advice_channel
        g.require(channel and channel[0]['case_id']==case['case_id'] and permit.gate_time(channel[0])
                  and not (self.workspace/permit.reference(case['case_id'],'revoked')).exists()
                  and permit.current_seat(self,case)==channel[0]['seat'],'field_advice_permission_changed')
        facts=self.advice_context()
        g.require(json.loads(case['document'])['facts']==facts,'online_advice_context_changed')
        if self.role=='bank':
            self.dispatch('bank','preview_tariff',value['value'])
            return
        name=value['item']
        from app.network14_contract import item_name
        g.require(item_name(name)
                  and re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',
                                case['verified']['statement'],re.I),'online_select_item_named_in_answer')
        g.require(value['category'] in ('pizza','drink'),'online_menu_category')
        menu=self.view(self.seats['pizzeria'])['menu']
        rows=[dict(i) for i in menu['items']]
        row=next((i for i in rows if i['item']==name),None)
        if row is None:
            rows.append(dict(item=name,category=value['category'],available=True,unit_price_minor=value['value']))
        else:
            g.require(row['category']==value['category'],'online_existing_item_category')
            row['unit_price_minor']=value['value']
        change=dict(previous_revision=menu['revision'],items=rows)
        with self.input_lock:
            self.dispatch('pizzeria','preview_catalogue',change)
            folder,_,sequence=self.seats['pizzeria']
            command_name=f'input_{sequence}.json'
            command=g.read(folder,command_name)
            g.require(json.loads(command)==dict(action='preview_catalogue',value=change),'field_advice_preview_changed')
            g.exclusive(folder,f"advice_{case['case_id']}_selection_{sequence}.json",g.canonical(dict(
                case_id=case['case_id'],result_sha256=value['result_sha256'],item=name,
                selected_minor=value['value'],previous_revision=menu['revision'],
                preview_sha256=g.digest(change),command_ref=g.reference(command_name,command))))


    def close(self):
        failures=[]
        with self.input_lock:
            for name,(folder,proc,index) in self.seats.items():
                if proc.poll() is not None or name in self.closing:
                    continue
                try:
                    g.exclusive(folder,f'input_{index+1}.json',g.canonical(dict(action='close',value=None)))
                    self.closing.add(name)
                except (OSError,ValueError) as error:
                    failures.append(dict(role=name,phase='request_close',kind=type(error).__name__))
                    if not folder.exists():
                        proc.terminate()
        for name,(_,proc,_) in self.seats.items():
            if (name in self.closing or not self.seats[name][0].exists() or proc.poll() is not None) and proc.wait()!=0:
                failures.append(dict(role=name,phase='reap',exit_code=proc.returncode))
        if self.stock_bridge and 'kitchen' in self.seats and self.seats['kitchen'][1].poll() is not None:
            self.stock_bridge.finish();self.stock_bridge=None
        if self.stock_lock is not None and all(v[1].poll() is not None for v in self.seats.values()):
            os.close(self.stock_lock);self.stock_lock=self.stock_binding=None
        if self.guest_link:
            self.guest_link.close()
        self.field.player.end()
        if failures:
            g.exclusive(self.store,'closure_'+uuid.uuid4().hex+'.json',g.canonical(dict(
                primary=failures[0],secondary=failures[1:])))
            raise RuntimeError('shared_owned_peer_closure_unconfirmed')
