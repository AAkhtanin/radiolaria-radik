"""Scoped portable training adaptation of the reviewed settlement controller."""
import argparse

import json

import os

from pathlib import Path

import re

import runpy

import secrets

import sqlite3

import subprocess

import time

from datetime import datetime, timezone

H=Path(__file__).resolve().parents[3]

C=H/'candidate'

PYTHON=C/'.venv-pilot/bin/python'

SEATS=('pizzeria','customer','bank','kitchen')

ROLES=('drs',*SEATS)

def observed_account(game):
    ledger=game.state('bank')/'private/bank/game_ledger.sqlite'
    assert ledger.resolve(strict=True)==ledger and ledger.is_relative_to(game.root)
    with sqlite3.connect(ledger.as_uri()+'?mode=ro',uri=True) as db:
        genesis,=db.execute('SELECT body FROM genesis WHERE id=1').fetchone()
        balance,=db.execute('SELECT balance FROM account WHERE id=1').fetchone()
        debits=db.execute('SELECT order_id,amount FROM debits').fetchall()
    body=json.loads(genesis)
    assert body['run_id']==game.session
    assert body['policy']['max_total_debit_minor']==body['policy']['max_order_amount_minor']==6700
    assert body['policy']['max_orders']==body['policy']['max_debits']==1
    return dict(opening_minor=body['initial_balance_minor'],remaining_minor=balance,debits=debits)


def room_type(base,checkout,quote):
    class Room(checkout['room_type'](base)):
        def begin(self,scenario,consent,enroll=None):
            local=SEATS if self.hosted else ROLES
            if self.hosted:
                (self.root/'drs').mkdir(mode=0o700)
                from app import network08_identity as identity
                identity.save(self.root/'drs/PUBLIC.json',self.hosted)
            for role in local:
                (self.root/role).mkdir(mode=0o700)
                self.admin(role,'init','--role',role,'--session',self.session)
            command=['/usr/bin/sandbox-exec','-p',POLICY,str(PYTHON),'-I','-S','-B',
                str(C/'config/wallet_quote_owner.py'),str(self.root),scenario]
            with (self.root/'owner_stderr.private').open('xb') as errors:
                self.authority=subprocess.Popen(command,cwd=H,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    stderr=errors,text=True,start_new_session=True)
            seed=json.loads(self.authority.stdout.readline())
            assert seed['provisioned'] and seed['initial_balance_minor']==(6600 if scenario=='funds' else 8000)
            quote['save'](self.root.parent/'BANK_OPENING.json',seed)
            challenge=f'{secrets.randbelow(1000):03d}'
            for role in local:
                start=[str(PYTHON),'-I','-S','-B',str(C/'config/network08_cli.py'),'start',
                       '--store',str(self.state(role)),'--wallet-quote-cart']
                if role=='bank' and scenario=='recover':
                    start.append('--wallet-withhold-ack')
                if role in ('bank','customer'):
                    with checkout['challenge_pipe'](challenge) as fd:
                        os.set_inheritable(fd,True)
                        self.owners[role]=self.run(role+'_wallet',start+['--wallet-challenge-fd',str(fd)],
                            spawn=True,actor=role,fds=(fd,),stdin=subprocess.DEVNULL,observe_barrier=True)
                else:
                    self.owners[role]=self.run(role+'_wallet',start,spawn=True,actor=role,
                        stdin=subprocess.DEVNULL,observe_barrier=True)
            self.wait_for([self.state(role)/'public_export.json' for role in local],self.owners.values())
            for role in local:
                self.admin(role,'export','--file',self.root/role/'PUBLIC.json')
            if self.hosted:
                config=dict(version='green.network08_roster.v01',run_id=self.session,
                    source_build=quote['load'](self.root/'customer/PUBLIC.json')['source_build'],
                    peers={role:quote['load'](self.root/role/'PUBLIC.json') for role in ROLES})
                identity.save(self.root.parent/'HOSTED_ENROLLMENT.json',config)
                enroll(quote['sha'](identity.canonical(config)))
            for role in local:
                for peer in ROLES:
                    if role!=peer:
                        path=self.root/peer/'PUBLIC.json'
                        self.admin(role,'trust','--file',path,'--sha256',quote['sha'](quote['read'](path)))
            self.wait_for([self.state(r)/name for r,name in (
                ('pizzeria','source_published_2.json'),('kitchen','ready.json'),('bank','ready.json'),('drs','ready.json')) if r in local],
                self.owners.values())
            for role,name in self.owners.items():
                evidence=quote['read'](self.root/(name+'.stdout.private')).count(b'WALLET_PRIVATE_READ_DENIED')
                assert evidence==(1 if role in ('bank','customer') else 2)
            self.accept_tariff(consent)
            self.view=self.address(self.owners['customer'],'customer')
            self.merchant=self.address(self.owners['pizzeria'],'pizzeria')

        def tariff_admin(self,role,action,path):
            from tempfile import TemporaryFile
            pin=quote['sha'](quote['read'](path))
            command=[str(PYTHON),'-I','-S','-B',str(C/'config/network08_cli.py'),action,
                     '--store',str(self.state(role)),'--file',str(path),'--sha256',pin]
            with TemporaryFile() as decision:
                if action in ('tariff-activate','tariff-accept','tariff-retire'):
                    decision.write((action.upper()+' '+pin+'\n').encode())
                    decision.seek(0)
                self.run(role+'_'+action,command,actor=role,stdin=decision)
            return pin

        def accept_tariff(self,consent):
            bank=self.state('bank')
            merchant=self.state('pizzeria')
            consent('bank',quote['load'](bank/'tariff_offer.json'))
            self.tariff_admin('bank','tariff-activate',bank/'tariff_offer.json')
            self.wait_for([bank/'tariff_activation.json'],self.owners.values())
            consent('merchant',quote['load'](bank/'tariff_activation.json')['value'])
            self.tariff_admin('pizzeria','tariff-accept',bank/'tariff_activation.json')
            self.wait_for([merchant/'tariff_acceptance.json'],self.owners.values())
            self.tariff_admin('bank','tariff-import',merchant/'tariff_acceptance.json')
            assert quote['read'](bank/'tariff_acceptance.json')==quote['read'](merchant/'tariff_acceptance.json')

        def merchant_settlement(self):
            bank=self.state('bank')
            original=bank/'tariff_original_settlement.json'
            self.tariff_admin('pizzeria','tariff-statement',original)
            raw=quote['read'](original)
            assert raw==quote['read'](self.state('pizzeria')/'tariff_settlement_received.json')
            signed=quote['load'](original)['signed']
            with sqlite3.connect((bank/'private/bank/game_ledger.sqlite').as_uri()+'?mode=ro',uri=True) as db:
                order=signed['value']['order_id']
                rows=dict(db.execute('SELECT account,minor FROM movements WHERE order_id=?',(order,)))
                stored,=db.execute('SELECT signed FROM settlements WHERE order_id=?',(order,)).fetchone()
                assert json.loads(stored)==signed
            assert rows==dict(customer=-6700,merchant_payable=6650,bank_fee_revenue=50)
            body=signed['value']
            assert body['gross']==6700 and body['fee']==50 and body['net']==6650
            return dict(order=order,signed_sha256=quote['sha'](quote['canon'](signed)),movements=rows,
                        applied=body['applied'],native=body['native'])

        def restart_bank_for_read(self):
            bank=self.owners['bank']
            self.admin('bank','stop')
            self.reap(bank)
            assert quote['load'](self.state('bank')/'closure.json')['status']=='CLOSED_BY_BANK_OWNER'
            self.owners['bank']=self.run('bank_read_restart',[str(PYTHON),'-I','-S','-B',
                str(C/'config/network08_cli.py'),'start','--store',str(self.state('bank')),
                '--wallet-quote-cart','--epoch','2'],spawn=True,actor='bank',stdin=subprocess.DEVNULL,observe_barrier=True)
            self.epochs['bank']=2
            epoch=self.state('bank')/'epochs/2'
            self.wait_for([epoch/'public_export.json'],self.owners.values())
            exported=self.root/'bank/PUBLIC_READ_ONLY.json'
            self.admin('bank','export','--epoch','2','--file',exported)
            self.admin('customer','enroll-bank','--file',exported,'--sha256',quote['sha'](quote['read'](exported)))
            self.wait_for([epoch/'ready.json'],self.owners.values())
            grant=quote['load'](self.state('bank')/'private/bank/game_grant_2.json')
            assert grant['capabilities']==['READ_GAME_OUTCOME'] and grant['epoch']==2
            return dict(status='READ_ONLY_REENROLLED',old_pid=self.children[bank].pid,
                new_pid=self.children[self.owners['bank']].pid,order_effect_allowed=False)

        def close(self):
            errors=[]
            for role,name in self.owners.items():
                try:
                    # A sibling may fail while this owner is still creating its
                    # export. A stop must name its genuine instance.
                    while self.children[name].poll() is None and not (self.state(role)/'public_export.json').is_file():
                        time.sleep(.1)
                    if self.children[name].poll() is None:
                        self.admin(role,'stop','--epoch',self.epochs[role])
                    self.reap(name,required=False)
                except Exception as error:
                    errors.append(quote['failure'](error,'OWNED_PEER_CLOSURE'))
            owner_code=None
            owner_group=None
            if self.authority is not None:
                try:
                    self.authority.stdin.close()
                except Exception as error:
                    errors.append(quote['failure'](error,'PROVISIONER_PIPE_CLOSE'))
                finally:
                    try:
                        owner_code=self.authority.wait()
                        owner_group=checkout['group_closed'](self.authority)
                    except Exception as error:
                        errors.append(quote['failure'](error,'PROVISIONER_WAIT'))
            return dict(processes=self.receipts,errors=errors,owner_exit_code=owner_code,
                owner_group_closed=owner_group,
                closed=not errors and owner_code==0 and owner_group is True
                and len(self.receipts)==len(self.children)
                and all(r['reaped'] and r['group_closed'] and r['exit_code']==0 for r in self.receipts))
    return Room

