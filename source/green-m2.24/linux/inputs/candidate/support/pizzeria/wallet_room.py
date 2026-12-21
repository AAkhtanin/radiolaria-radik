"""Scoped portable training adaptation of the reviewed settlement controller."""
import argparse

from contextlib import contextmanager

from concurrent.futures import ThreadPoolExecutor

import hashlib

import json

import os

from pathlib import Path

import re

import runpy

import secrets

import sqlite3

import subprocess

H=Path(__file__).resolve().parents[3]

C=H/'candidate'

PYTHON=C/'.venv-pilot/bin/python'

ROLES=('drs','pizzeria','bank','kitchen','customer')

def read(path):
    assert path.resolve(strict=True)==path and path.is_file()
    return path.read_bytes()


def load(path):
    return json.loads(read(path))


def sha(body):
    return hashlib.sha256(body).hexdigest()


def save(path,value):
    with path.open('x') as out:
        json.dump(value,out,sort_keys=True,indent=2)
        out.write('\n')
        out.flush()
        os.fsync(out.fileno())


def group_closed(process):
    try:
        os.killpg(process.pid,0)
    except ProcessLookupError:
        return True
    return False


def native_prefix():
    return [str(PYTHON),'-I','-S','-B']


@contextmanager
def challenge_pipe(value):
    rx,tx=os.pipe()
    try:
        os.write(tx,value.encode('ascii'))
    finally:
        os.close(tx)
    try:
        yield rx
    finally:
        os.close(rx)


def room_type(base):
    class Room(base['Game']):
        def __init__(self,root):
            root.mkdir(mode=0o700)
            super().__init__(root)
            self.stopped=[]
            self.owners={}
            self.epochs=dict.fromkeys(ROLES,1)
            self.index=0
            self.authority=None
            self.wallet_inputs=(self.state('customer')/'private/wallet',self.state('bank')/'private/issuer')
            self.projections={}
            self.policy_paths={}
            self.first_failure=None

        def fence(self,actor):
            if actor in self.policy_paths:
                return self.policy_paths[actor]
            permitted={'customer':0,'bank':1}.get(actor)
            excluded=[path for i,path in enumerate(self.wallet_inputs) if i!=permitted]
            template=POLICY
            rule=''.join('(deny file-read* (subpath '+json.dumps(str(path))+'))\n' for path in excluded)
            profile=self.root/(actor+'.sb')
            with profile.open('x') as f:
                f.write(template+'\n'+rule)
            self.policy_paths[actor]=profile
            return profile

        def run(self,label,command,*,spawn=False,stdin=None,actor='observer',fds=(),observe_barrier=False):
            index=self.index
            self.index+=1
            name=f'{index:03d}_{label}'
            prefix=['/usr/bin/sandbox-exec','-f',str(self.fence(actor))]
            if observe_barrier:
                allowed={'customer':0,'bank':1}.get(actor)
                denied=[str(path/'read_barrier_probe') for i,path in enumerate(self.wallet_inputs) if i!=allowed]
                prefix.extend(native_prefix()+[
                    '-c',
                    'import os,sys; n=int(sys.argv[1]); marks=sys.argv[2:2+n]; argv=sys.argv[2+n:];\n'
                    'for path in marks:\n'
                    '    try: fd=os.open(path,os.O_RDONLY)\n'
                    '    except PermissionError: print("WALLET_PRIVATE_READ_DENIED",flush=True)\n'
                    '    else: os.close(fd); raise SystemExit("wallet_private_read_barrier_failed")\n'
                    'os.execv(argv[0],argv)',
                    str(len(denied)),*denied])
            with (self.root/(name+'.stdout.private')).open('xb') as out,(self.root/(name+'.stderr.private')).open('xb') as err:
                child=subprocess.Popen(prefix+command,cwd=C,stdout=out,stderr=err,stdin=stdin,
                                       pass_fds=fds,start_new_session=True)
            self.children[name]=child
            if not spawn:
                self.reap(name)
            return name

        def owner_message(self,value):
            assert self.authority.poll() is None
            self.authority.stdin.write(json.dumps(value)+'\n')
            self.authority.stdin.flush()
            line=self.authority.stdout.readline()
            assert line,'wallet_owned_fixture_process_exited'
            return json.loads(line)

        def counts(self):
            bank=self.state('bank')/'private/bank/game_ledger.sqlite'
            kitchen=self.state('kitchen')/'private/kitchen/kitchen_ledger.sqlite'
            with sqlite3.connect(bank.as_uri()+'?mode=ro',uri=True) as db:
                debit,amount=db.execute('SELECT count(*), coalesce(sum(amount),0) FROM debits').fetchone()
                uses=db.execute('SELECT state FROM wallet_uses ORDER BY use_key').fetchall()
                statements=db.execute('SELECT count(*) FROM merchant_statements').fetchone()[0]
            with sqlite3.connect(kitchen.as_uri()+'?mode=ro',uri=True) as db:
                tickets=db.execute('SELECT count(*) FROM tickets').fetchone()[0]
            return dict(debits=debit,amount_minor=amount,uses=[r[0] for r in uses],statements=statements,tickets=tickets)

    return Room
