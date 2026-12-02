"""Bridge ordinary Green controls to separately owned shared-world peers."""
import json
from pathlib import Path
import re
import subprocess
import uuid

from config import pilot_genesis as g
from config.private_menu_control import CODE


class World:
    def __init__(self,data,pizzeria):
        self.instrument=data/'shared-training-instrument.json'
        self.store=data/'shared_training_worlds'
        self.store.mkdir(mode=0o700,exist_ok=True)
        self.rules=pizzeria.loopback_policy
        self.admit=pizzeria.control_review
        self.seats={}
        self.record=None
        self.guest_link=None
        self.pending_redemption=None
        self.guest_error=None
        self.role=None
        self.closing=set()

    def view(self,seat):
        folder,proc,index=seat
        if not (folder/'view.json').is_file():
            return dict(stage='STARTING' if proc.poll() is None else 'FAILED')
        value=json.loads(g.read(folder,'view.json'))
        if value['stage']!='CLOSED' and proc.poll() is not None:
            return dict(value,stage='FAILED',exchange=None)
        return dict(value,pending=value['completed']<index)

    def snapshot(self):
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
            proc=subprocess.Popen(['/usr/bin/sandbox-exec','-p',self.rules,str(py),'-I','-S','-B',
                str(CODE/'config/shared_world_peer.py'),str(path)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                stderr=err,start_new_session=True)
        self.seats[role]=[path,proc,0]
        with proc.stdin as stream:stream.write(g.canonical(dict(body,role=role))+b'\n')

    def dispatch(self,role,action,body):
        if action in ('propose','prepare_live'):
            from app.shared_cart_author import public_question
            public_question(body)
        seat=self.seats[role]
        folder,proc,index=seat
        g.require(proc.poll() is None and (folder/'view.json').is_file(),'shared_seat_not_live')
        g.require(not self.view(seat)['pending'],'shared_seat_busy')
        g.exclusive(folder,f'input_{index+1}.json',g.canonical(dict(action=action,value=body)))
        seat[2]+=1

    def command(self,data):
        g.require(type(data) is dict and set(data)=={'action','value'},'shared_command_shape')
        action,value=data['action'],data['value']
        if action=='open':
            g.require(not self.role and type(value) is str and re.fullmatch('[0-9a-f]{32}',value),'shared_history_id')
            f=self.store/value
            g.require((f/'admission.json').is_file(),'shared_history_admission')
            old=json.loads(g.read(f,'view.json'))
            self.record=dict(stage='RECORDED',**{k:old[k] for k in ('role','world','identity','result','account','tariff') if k in old})
            return
        if action=='start':
            g.require(not self.role and type(value) is dict,'shared_one_session_per_launch')
            role=value.get('role')
            g.require(role in ('pizzeria','bank','customer'),'shared_choose_role')
            expected={'pizzeria':{'role','directory','port','kitchen_port'},'bank':{'role','offer','port'},'customer':{'role','offer'}}[role]
            g.require(set(value)==expected,'shared_role_start_shape')
            self.admit()
            guest_offer=role=='customer' and isinstance(value['offer'],dict) and value['offer'].get('version')=='green.guest_offer.v01'
            self.role=role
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
            self.record=None
            return
        g.require(self.role is not None,'shared_membership_required')
        if action=='start_kitchen':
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

    def close(self):
        failures=[]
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
        if self.guest_link:
            self.guest_link.close()
        if failures:
            g.exclusive(self.store,'closure_'+uuid.uuid4().hex+'.json',g.canonical(dict(
                primary=failures[0],secondary=failures[1:])))
            raise RuntimeError('shared_owned_peer_closure_unconfirmed')
