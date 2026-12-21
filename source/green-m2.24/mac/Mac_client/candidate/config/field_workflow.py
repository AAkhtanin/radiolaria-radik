"""Connect authenticated room documents to the existing seat process and native checks."""
import os
import time
import secrets
from config import pilot_genesis as g
from config.field_player import Player
from config.room_lobby import Lobby

class Workflow:
    def __init__(self,world):
        self.world=world
        self.player=Player(world.data)
        self.lobby=Lobby(self.player, world.build, world.admit)
        self.public_card=None
        self.applied={}
        self.error=None

    def step(self,role,action,value):
        pin=g.digest(g.canonical(value))
        if self.applied.get((role,action))!=pin:
            self.world.dispatch(role,action,value)
            self.applied[(role,action)]=pin

    def tick(self):
        p=self.player
        if not p.invite or p.error:return
        if time.monotonic()-p.last_read>1:p.rpc('status')
        s=p.state;role=p.bound
        if not role or s['closed'] or time.time()>=s['ends_at']:return
        docs=s['docs'];w=self.world
        base={'field_end':s['ends_at']}
        if not w.role:
            if role=='pizzeria':
                w.start(role,dict(base,directory=s['directory'],port=p.local['pizzeria'],field_routes={'drs':p.local['drs']}))
            elif 'merchant' in docs:
                arg=dict(base,offer=docs['merchant'],field_routes=p.local if role=='customer' else {})
                if role=='bank':
                    arg.update(port=p.local['bank'],private_setup=dict(cardholder='TRAINING_'+secrets.token_hex(12).upper(),challenge=f'{secrets.randbelow(1000):03d}'))
                w.start(role,arg)
            else:return
            w.role=role;w.record=None
        main=w.view(w.seats[role]);stage=main['stage']
        if main.get('pending') or main.get('error') or stage in ('STARTING','FAILED','CLOSED'):return
        if stage=='WAITING':
            p.publish('merchant' if role=='pizzeria' else role,main.get('exchange'))
        kitchen=None
        if role=='pizzeria':
            if 'kitchen' not in w.seats and stage=='WAITING':
                w.start('kitchen',dict(base,offer=main['exchange'],port=p.local['kitchen'],field_routes={}))
            if 'kitchen' in w.seats:
                kitchen=w.view(w.seats['kitchen'])
                if kitchen['stage']=='WAITING':p.publish('kitchen',kitchen['exchange'])
        if s['network']['ready'] and p.tunnel is None:p.connect()
        if p.transport()!='Connected':return
        if role=='pizzeria' and stage=='INVITATION_ISSUED':p.publish('membership',main['exchange'])
        member=docs.get('membership')
        if member and s['network']['enrolled']:
            if role=='pizzeria' and kitchen and not kitchen.get('pending') and kitchen['stage']=='WAITING':
                self.step('kitchen','redeem',member)
            if role=='pizzeria' and stage=='INVITATION_ISSUED':self.step(role,'activate',g.digest(g.canonical(member['roster'])))
            if role=='bank' and stage=='WAITING':self.step(role,'redeem',member)
            if role=='customer' and stage=='WAITING' and 'wallet' in docs:
                self.step(role,'redeem',dict(membership=member,instrument=docs['wallet']))
        if role=='bank':
            p.publish('wallet',main.get('wallet_delivery'))
            ex=main.get('exchange')
            if ex and 'signature' in ex and ex.get('value',{}).get('offer'):p.publish('activation',ex)
            if ex and 'signed' in ex:p.publish('settlement',ex)
        if role=='pizzeria':
            ex=main.get('exchange')
            if ex and set(ex)=={'activation','acceptance'}:p.publish('agreement',ex)
        if role in ('customer','bank') and 'agreement' in docs and stage not in ('WAITING','TARIFF_REVIEW') and member:
            # A bank accepts only its current exact activation. Its peer validates the signed agreement again.
            if role!='bank' or main.get('exchange')==docs['agreement']['activation'] or main.get('tariff'):
                self.step(role,'terms',docs['agreement'])
        if role=='pizzeria' and main.get('tariff') and 'settlement' in docs:
            self.step(role,'settlement',docs['settlement'])

    def snapshot(self):
        p=self.player
        try:self.tick()
        except (OSError,ValueError) as error:self.error=str(error)
        if not p.invite:return dict(card=self.public_card,lobby=self.lobby.snapshot())
        s=p.state or {};d=s.get('docs',{})
        return dict(card=self.public_card,world=p.invite['world'],player=p.invite['player'],role=p.bound,
                    seats=s.get('seats',{}),ends_at=p.invite['end'],join_until=p.invite['join'],closed=s.get('closed'),
                    error=p.error or self.error,transport=p.transport(),ready=s.get('network',{}).get('ready'),
                    can_issue=p.bound=='pizzeria' and all(n in d for n in ('bank','customer','kitchen')) and 'membership' not in d,
                    can_accept=p.bound=='pizzeria' and 'activation' in d and d.get('agreement',{}).get('activation')!=d['activation'])

    def command(self,action,value):
        w=self.world;p=self.player;self.error=None
        if action.startswith('field_lobby_'):
            g.require(not w.role and not p.invite and not w.record,'leave_current_world_first')
            kind=action.removeprefix('field_lobby_')
            if kind in ('create','join'):
                self.lobby.start(kind,value)
            elif kind=='check':
                self.lobby.check()
            elif kind=='forget':
                self.lobby.clear()
            else:
                raise ValueError('unknown_room_enrollment_action')
            return
        if action=='field_card':self.public_card=p.card();return
        if action=='field_open':
            g.require(not w.role and not self.lobby.pending,'leave_current_world_first');p.open(value);w.record=None;return
        if action=='field_leave':
            if w.role:
                main=w.view(w.seats[w.role])
                g.require(not main.get('pending'),'wait_for_current_action')
                if main.get('stage')=='BANK_DELIVERY_UNKNOWN' and value!='LEAVE WITH ORIGINAL OUTCOME UNRESOLVED':
                    raise ValueError('reconcile_or_explicitly_keep_the_original_order_unknown')
                folder=w.seats[w.role][0]
                if not (folder/'field_leave.json').exists():
                    g.exclusive(folder,'field_leave.json',g.canonical(dict(world=main.get('world'),role=w.role,stage=main.get('stage'),
                                order=main.get('order_id'),receipt=main.get('result'),at=int(time.time()))))
            if p.invite and p.bound and not p.state.get('closed') and time.time()<p.invite['end']:
                try:g.require(p.rpc('leave').get('closed'),'room_leave_unconfirmed')
                except (ValueError,OSError):
                    if value not in ('LEAVE LOCALLY WITH ROOM UNCONFIRMED','LEAVE WITH ORIGINAL OUTCOME UNRESOLVED'):raise
                    g.exclusive(p.run,'unconfirmed-leave-'+str(time.time_ns())+'.json',g.canonical(dict(world=p.invite['world'],seat=p.bound)))

            w.close();w.reset();return
        g.require(p.invite is not None,'open_your_room_invitation')
        if action=='field_reconnect':
            p.close_control();s=p.rpc('status')
            if p.bound and not s['closed'] and s['network']['ready'] and p.transport()=='Disconnected':p.connect()
            return
        if action=='field_claim':
            g.require(not w.role and not p.bound and value in ('customer','bank','pizzeria'),'select_an_available_seat')
            p.claim(value);return
        s=p.rpc('status')
        g.require(not s['closed'] and s['ends_at']>time.time() and p.transport()=='Connected','room_is_not_active')
        docs=s['docs']
        if action=='field_issue':
            g.require(p.bound=='pizzeria','pizzeria_owner_required')
            w.dispatch('pizzeria','issue',{n:docs[n] for n in ('customer','bank','kitchen')});return
        if action=='field_accept':
            g.require(p.bound=='pizzeria','pizzeria_owner_required')
            w.dispatch('pizzeria','accept_tariff',docs['activation']);return
        raise ValueError('unknown_field_action')

    def live_action(self):
        p=self.player
        if p.invite:
            s=p.rpc('status')
            g.require(p.bound and p.bound==s['seat'] and not s['closed'] and time.time()<s['ends_at']
                      and p.transport()=='Connected','round_closed_or_disconnected')
