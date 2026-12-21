"""Scoped portable training adaptation of the reviewed settlement controller."""
import argparse

import hashlib

import http.client

import json

import os

from pathlib import Path

import re

import secrets

import sqlite3

import subprocess

import time

import traceback

import uuid

HERE = Path(__file__).resolve().parents[3]

KIT = HERE / 'candidate'

PYTHON = KIT / '.venv-pilot/bin/python'

def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Game:

    def __init__(self, root):
        self.root = root
        self.children = {}
        self.receipts = []
        self.closed = set()
        self.kitchen_epoch = 1
        self.expected_cut = None
        self.session = 'portable:'+uuid.uuid4().hex


    def state(self, role):
        return self.root / role / 'STATE'


    def reap(self, name, *, required=True):
        child = self.children[name]
        if name not in self.closed:
            code = child.wait()
            try:
                os.killpg(child.pid,0)
                group_closed = False
            except ProcessLookupError:
                group_closed = True
            self.receipts.append(dict(name=name,process_id=child.pid,exit_code=code,reaped=True,group_closed=group_closed))
            self.closed.add(name)
        if required:
            assert child.returncode==0 and next(row['group_closed'] for row in self.receipts if row['name']==name), name


    def admin(self, role, action, *options, spawn=False, stdin=None):
        return self.run(role+'_'+action,
            [str(PYTHON),'-I','-S','-B',str(KIT/'config/network08_cli.py'),action,'--store',str(self.state(role)),*map(str,options)],
            spawn=spawn,stdin=stdin)


    def wait_for(self, paths, names):
        while True:
            for name in names:
                if name==self.expected_cut:
                    continue
                if self.children[name].poll() is not None:
                    raise ValueError('network10_early_exit_'+name)
            if all(path.is_file() for path in paths):
                return
            time.sleep(.1)


    def address(self,name,role):
        log=self.root/(name+'.stdout.private')
        pattern=re.compile(r'^Green '+role+r': (http://127[.]0[.]0[.]1:\d+)/#([A-Za-z0-9_-]+)$',re.M)
        while self.children[name].poll() is None:
            match=pattern.search(log.read_text())
            if match:
                return match.groups()
            time.sleep(.1)
        raise ValueError('network10_missing_view_'+role)


def request(view, action=None, body=None, *, token=None):
    origin, secret = view
    host=origin.removeprefix('http://')
    con=http.client.HTTPConnection(host,timeout=60)
    headers={'Host':host,'Origin':origin,'X-Radik-Session':secret if token is None else token}
    data=None
    if action:
        data=json.dumps(body).encode()
        headers['Content-Type']='application/json'
    try:
        con.request('POST' if action else 'GET','/api/'+(action or 'state'),body=data,headers=headers)
        response=con.getresponse()
        raw=response.read(4*1024*1024+1)
        assert len(raw)<=4*1024*1024
        return response.status,json.loads(raw)
    finally:
        con.close()


def expect(view, action=None, body=None, expected=200, *, token=None):
    code, value=request(view,action,body,token=token)
    assert code==expected,(action,code,expected)
    return value

