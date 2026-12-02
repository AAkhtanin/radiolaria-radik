"""Scoped portable training adaptation of the reviewed settlement controller."""
import base64

from datetime import datetime, timezone

import hashlib

import json

import os

from pathlib import Path

import re

import subprocess

import time

H = Path(__file__).resolve().parents[3]

CODE = H/'candidate'

STATE = ('state/console_model_turns.json','workspace/owner_documents/state/dynamic_tasks.json')

def digest(body):
    return hashlib.sha256(body).hexdigest()


def raw(path):
    assert path.resolve(strict=True)==path and path.is_file()
    return path.read_bytes()


def load(path):
    return json.loads(raw(path))


def find_view(out,child):
    while child.poll() is None:
        match=re.search(rb'(http://127\.0\.0\.1:[1-9][0-9]{0,4})/#([A-Za-z0-9_-]{43})(?:\s|$)',out.read_bytes())
        if match:
            return tuple(x.decode() for x in match.groups())
        time.sleep(.15)
    raise ValueError('network16_green_launcher_early_exit')


def group_closed(pid):
    try:
        os.killpg(pid,0)
    except ProcessLookupError:
        return True
    return False


def task_state(root):
    return load(root/STATE[1])


def ledger(root):
    return load(root/STATE[0])


class Green:

    def state(self):
        if self.child.poll() is not None:
            raise ValueError('network16_green_owner_exited_'+self.role)
        return self.request(self.view)


    def wait(self,stage,*,start_when_ready=False):
        started=False
        while True:
            state=self.state()
            live=state['live']
            prompt=live['prompt']
            if prompt and prompt['field']==stage and (stage!='confirmation' or live['review']):
                return prompt,live
            if state.get('setup_error') or live['failure'] or live['conflict']:
                raise ValueError('network16_green_reported_failure_'+self.role)
            if state['phase'] not in ('idle','installing','starting','unconfigured'):
                raise ValueError('network16_green_wait_terminal_'+self.role)
            if start_when_ready and state['phase']=='idle' and not started:
                self.request(self.view,'start',{})
                started=True
            time.sleep(.2)


    def ensure_current(self, build, *, start=False):
        prompt,_=self.wait('command',start_when_ready=start)
        sessions=sorted((self.root/'review/pilot_sessions').glob('*/receipt.json'))
        hits=[p for p in sessions if load(p)['status']=='STARTED']
        active,=hits
        self.session=active.parent
        receipt=load(active)
        assert receipt['source_build_id']==build and receipt['first_failure'] is None
        witnesses={}
        observed=[]
        for name in ('pilot_current_grant','pilot_entry_binding','pilot_transport_scope','pilot_source_entry','pilot_source_pre_provider'):
            paths=sorted((self.session/'child_evidence').glob(name+'_*.json'))
            assert paths and (len(paths)==1 or name=='pilot_source_pre_provider')
            for path in paths:
                b=raw(path)
                assert path.stem.endswith('_'+digest(b))
                value=json.loads(b)['body']
                if name in ('pilot_source_entry','pilot_source_pre_provider'):
                    observed.append(value)
                else:
                    witnesses[name]=value
        scope=witnesses['pilot_current_grant']
        binding=witnesses['pilot_entry_binding']
        assert scope['status']=='OWN_PLAN_GRANT_VERIFIED' and scope['issuer_verified'] and scope['issued_client_identity_binding_verified']
        assert scope['expires_at']>int(time.time())+120
        assert binding['code_root']==str(CODE) and binding['data_root']==str(self.root)
        assert all(not binding[k] for k in ('automatic_retry','E_allowed','SAVE_allowed'))
        for seen in observed:
            assert not seen['missing_names'] and not seen['permission_cached']
            for row in seen['callbacks']:
                source=row['module_source'].removeprefix('runtime/')
                assert row['module_source']==row['callback_source'] and digest(raw(CODE/source))==row['module_sha256']
            for row in seen['native_origins']:
                assert digest(raw(CODE/row['source'].removeprefix('runtime/')))==row['sha256']
        policy=load(self.root/'state/pilot_owner_policy.json')
        assert (policy['initial_build_id']==build and policy['max_cumulative_attempts']==self.limit and
                policy['owner_decision']=='EXPLICIT_LOCAL_SETUP_APPROVAL')
        assert int(time.time())<policy['expires_at']
        attempts=ledger(self.root)
        assert attempts['active_attempt_id'] is None and len(attempts['attempts'])<self.limit
        transport=witnesses['pilot_transport_scope']
        assert transport['owner_operation_id']==receipt['owner_operation_id'] and not transport['authority_restored']
        return prompt,receipt,transport


    def stop(self):
        if self.child.poll() is None:
            state=self.state()
            if state['phase']=='starting':
                if self.session is None:
                    current=[p.parent for p in (self.root/'review/pilot_sessions').glob('*/receipt.json')
                             if load(p)['status']=='STARTED']
                    self.session=current[0] if len(current)==1 else None
                pending=state['live']['prompt']
                if pending and pending['field']=='confirmation':
                    self.request(self.view,'back',dict(ordinal=pending['ordinal'],review_id=pending['review_id']))
                while self.state()['phase']=='starting':
                    current=self.state()
                    ready=current['live']['prompt']
                    if ready and ready['field']=='command' and ledger(self.root)['active_attempt_id'] is None:
                        self.request(self.view,'end',dict(ordinal=ready['ordinal']))
                        break
                    if current['live']['failure']:
                        break
                    time.sleep(.2)
                while self.state()['phase']=='starting':
                    time.sleep(.2)
            self.request(self.view,'quit',{})
        code=self.child.wait()
        proof=dict(exit_code=code,reaped=True,group_closed=group_closed(self.child.pid))
        if self.session is not None:
            receipt=load(self.session/'receipt.json')
            proof.update({k:receipt[k] for k in ('normal_disposition','normal_close_verified','children_reaped',
                'process_group_closed','lock_released','child_exit_code','first_failure')})
        return proof

