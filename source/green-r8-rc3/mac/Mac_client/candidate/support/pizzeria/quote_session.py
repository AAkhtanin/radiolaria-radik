"""Scoped portable training adaptation of the reviewed settlement controller."""
import argparse

import base64

from datetime import datetime, timezone

import hashlib

import json

import os

from pathlib import Path

import re

import runpy

import subprocess

import time

import traceback

H=Path(__file__).resolve().parents[3]

C=H/'candidate'

GATE=H/'CONTROL_REVIEW.json'

PYTHON=C/'.venv-pilot/bin/python'

def canon(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    assert path.resolve(strict=True)==path and path.is_file()
    return path.read_bytes()


def load(path):
    return json.loads(read(path))


def save(path,value):
    with path.open('xb') as stream:
        stream.write(canon(value))
        stream.flush()
        os.fsync(stream.fileno())


def failure(error,phase):
    reason=error.args[0] if len(error.args)==1 else None
    return dict(phase=phase,error_class=type(error).__name__,code=reason if type(reason) is str
        and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,120}',reason) else None,
        stack=[dict(file=Path(row.filename).name,line=row.lineno,function=row.name)
               for row in traceback.extract_tb(error.__traceback__)])


def green_class(base,tools):
    class Green(tools['Green']):
        def __init__(self, root, pin, *, control, actor='customer', resume=False):
            assert actor in ('customer','pizzeria','bank','kitchen')
            self.role,self.limit,self.request=actor,3,base['expect']
            label=actor+('_resume' if resume else '')
            self.root,self.session,self.view=root/actor,None,None
            policy=root/(label+'_green.sb')
            private=(root/'ROOM'/r/'STATE/private' for r in ('customer','pizzeria','bank','kitchen','drs'))
            deny=''.join('(deny file-read* (subpath '+json.dumps(str(path))+'))\n' for path in private)
            assert control
            mode=POLICY
            with policy.open('x') as f:f.write(mode+'\n'+deny)
            self.policy=policy
            prefix=['/usr/bin/sandbox-exec','-f',str(policy),str(PYTHON),'-I','-S','-B']
            until=datetime.fromtimestamp(int(time.time())+86400,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            if resume:
                expires=load(self.root/'state/pilot_owner_policy.json')['expires_at']
                until=datetime.fromtimestamp(expires,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            args=['--data-root',str(self.root),'--max-attempts',str(self.limit),'--expires-at',until]
            if control:
                prefix += [str(Path(__file__).with_name('offline_quote_green.py')),'--review',GATE.name,'--sha256',pin]
                if not resume:
                    self.one_shot(root,actor+'_install',[*prefix,'--','--install',*args],input=f'APPROVE {self.limit}\n'.encode())
                    self.one_shot(root,actor+'_seed',[*prefix,'--seed'],env=dict(os.environ,RADIK_OFFLINE_DATA=str(self.root)))
                prefix.append('--')
            else:
                prefix.append(str(C/'config/pilot_cli.py'))
            self.stdout=root/(label+'_green_stdout.private')
            with self.stdout.open('xb') as out,(root/(label+'_green_stderr.private')).open('xb') as err:
                self.child=subprocess.Popen([*prefix,'--browser','--no-browser-open',*args],cwd=H,
                    stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
            try:
                self.view=tools['find_view'](self.stdout,self.child)
                assert self.state()['maximum']==self.limit
                if not control:
                    subprocess.run(['/usr/bin/open','-a','Google Chrome',self.view[0]+'/#'+self.view[1]],check=True,
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    print(json.dumps(dict(stage='OWNER_POLICY_REQUIRED',host=self.view[0],actor=actor,maximum=3)),flush=True)
                    while self.state()['phase'] in ('unconfigured','installing'):
                        assert not self.state()['setup_error'],'quote_green_setup_failed'
                        time.sleep(.2)
            except BaseException:
                if self.child.poll() is None:
                    self.child.terminate()  # No review or send exists at startup.
                self.child.wait()
                raise

        def one_shot(self,root,label,argv,**kwargs):
            with (root/(label+'_stdout.private')).open('xb') as out, (root/(label+'_stderr.private')).open('xb') as err:
                subprocess.run(argv,cwd=H,stdout=out,stderr=err,check=True,**kwargs)

        def assert_kitchen_private_denial(self, raw_stock):
            code=('import sys\n'
                  'try: open(sys.argv[1],"rb").close()\n'
                  'except PermissionError: raise SystemExit(0)\n'
                  'raise SystemExit("quote_kitchen_private_read_allowed")\n')
            subprocess.run(['/usr/bin/sandbox-exec','-f',str(self.policy),str(PYTHON),'-I','-S','-B',
                            '-c',code,str(raw_stock)],cwd=H,check=True)

        def submit_quote(self, terms, root, build, game):
            prompt,receipt,_=self.ensure_current(build)
            assert not tools['ledger'](self.root)['attempts'] and not tools['task_state'](self.root)['tasks']
            docs=terms['documents']
            save(self.root/'state/green_quote_scope.json',terms)
            files=[dict(name='quote-'+json.loads(d)['type']+'.txt',content=base64.b64encode(d.encode()).decode()) for d in docs]
            request=self.request
            sent_ordinal=prompt['ordinal']
            request(self.view,'review',dict(ordinal=prompt['ordinal'],draft=dict(goal=terms['goal'],
                profile='compare',candidate=None,criterion=terms['criterion'],files=files)))
            while True:
                state=self.state()
                live=state['live']
                prompt=live['prompt']
                if prompt and prompt['field']=='confirmation' and live['review']:
                    break
                if (state['phase']!='starting' or live['failure'] or live['conflict'] or
                    (prompt and prompt['field']=='command' and prompt['ordinal']!=sent_ordinal)):
                    raise ValueError('pizzeria_ordinary_draft_refused')
                time.sleep(.2)
            assert [doc['text'] for doc in live['review']['sources']]==docs
            assert live['review']['review_id']==prompt['review_id']
            menu=json.loads(docs[0])
            assert int(time.time())<menu['valid_to'] and receipt['existing_grant_precheck']['expires_at']>int(time.time())+120
            save(root/'SEND_INTENT.json',dict(operation=receipt['owner_operation_id'],source_hashes=[sha(d.encode()) for d in docs],
                                             review_id=prompt['review_id'],one_send=True))
            request(self.view,'send',dict(ordinal=prompt['ordinal'],review_id=prompt['review_id']))
            self.wait_after_send(root,game,menu,receipt['owner_operation_id'])
            state=tools['task_state'](self.root)
            task,=state['tasks']
            row=state['tasks'][task]
            if row['status']!='COMPLETED':
                return dict(status='QUOTE_NOT_ACCEPTED',task_id=task,task_status=row['status'])
            before=[sha(read(self.root/name)) for name in tools['STATE']]
            prompt,_=self.wait('command')
            request(self.view,'task_history',dict(ordinal=prompt['ordinal']))
            prompt,actual=self.wait('command')
            record,=(x for x in actual['history_rows'] if x['task_id']==task)
            request(self.view,'task_result',dict(ordinal=prompt['ordinal'],number=record['number']))
            _,actual=self.wait('command')
            assert actual['outcome']['historical'] and actual['outcome']['file_trace']['task_id']==task
            assert before==[sha(read(self.root/name)) for name in tools['STATE']]
            return dict(status='COMPLETED',task_id=task,history_extra_attempts=0,history_extra_effects=0)

        def wait_after_send(self, root, game, menu, operation, *, correction=None, ordinal=None):
            target=self.root/'state/green_quote_refresh_request.json'
            reply=self.root/'state/green_quote_refresh_result.json'
            if correction:
                token=correction.split(':',1)[1]
                assert re.fullmatch('[a-f0-9]{32}',token) and type(ordinal) is int
                target=self.root/f'state/green_quote_refresh_request_{token}.json'
                reply=self.root/f'state/green_quote_refresh_result_{token}.json'
            courier_done=False
            intent=load(root/'RUN_INTENT.json')
            fixture=intent['case'] if intent['mode']=='CONTROLLED' else None
            while True:
                status=self.state()
                live=status['live']
                if live['prompt'] and live['prompt']['field']=='command':
                    return
                assert status['phase']=='starting' and not live['failure'] and not live['conflict'],'quote_green_failed'
                if not courier_done and (target.exists() or target.is_symlink()):
                    payload=load(target)
                    try:
                        assert set(payload)=={'schema','task','world','original_evidence_sha256','menu_body_sha256',
                                             'roster_sha256','work_valid_to'}
                        assert payload['schema']=='green.quote_refresh_request.v01'
                        assert payload['world']==game.session
                        assert int(time.time())<payload['work_valid_to']
                        assert payload['menu_body_sha256']==menu['body_sha256']
                        assert payload['roster_sha256']==menu['roster_sha256']
                        assert payload['original_evidence_sha256']==menu['evidence_sha256']
                        state=tools['task_state'](self.root)
                        appears=state['active_task_id']
                        assert appears==payload['task'] and set(state['tasks'])=={appears}
                        ledger=tools['ledger'](self.root)
                        assert ledger['active_attempt_id'] is None
                        last=ledger['attempts'][-1]['round_binding']
                        rows=[r for r in ledger['attempts'] if r['round_binding']==last]
                        assert [(r['role'],r['outcome']) for r in rows]==[
                            ('orchestrator','COMPLETED'),('architect','COMPLETED')]
                        assert all(r['owner_operation_id']==operation and r['round_binding']['task_id']==appears for r in rows)
                        if fixture=='missing_confirmation':
                            value=dict(request=payload,status='UNAVAILABLE',proof=None)
                        else:
                            if fixture=='eight' and correction is None:
                                while int(time.time())<menu['valid_to']:
                                    time.sleep(.25)
                            observed=(self.request(game.view,'read_quote_correction_menu',{'number':ordinal})
                                      if correction else self.request(game.view,'discover',{}))
                            assert (observed.get('quote_only') or observed.get('quote_cart')) and observed['revision']==2
                            proc=helper(root,'refresh',correction=ordinal)
                            if proc.returncode:
                                (root/'MENU_REFRESH.stderr.private').write_bytes(proc.stderr)
                                raise ValueError('quote_verify_fresh_menu_failed')
                            proof=json.loads(proc.stdout)
                            if fixture=='expired_confirmation':
                                while int(time.time())<proof['evidence']['checked']['effective_end']:
                                    time.sleep(.25)
                            value=dict(request=payload,status='VERIFIED',proof=proof)
                            if correction:
                                self.request(game.view,'read_quote_correction_stock',{'number':ordinal})
                                stock=load(game.state('customer')/f'quote_stock_correction_{ordinal}.json')
                                value=dict(menu=value,kitchen=stock)
                    except Exception as error:
                        save(root/'MENU_REFRESH_REFUSAL.json',failure(error,'READ_ONLY_MENU_CONFIRMATION'))
                        value=dict(request=payload,status='UNAVAILABLE',proof=None)
                    save(reply,value)
                    courier_done=True
                time.sleep(.1)
    return Green


def helper(run, action, *, correction=None):
    return subprocess.run(['/usr/bin/sandbox-exec','-p',POLICY,str(PYTHON),'-I','-S','-B',
        str(C/'config/green_quote_verify.py'),action,str(run),*(['--correction',str(correction)] if correction else [])],cwd=H,stdout=subprocess.PIPE,stderr=subprocess.PIPE)

