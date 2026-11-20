"""Private loopback view of the pilot's verified COCKPIT_V01 event and input path."""
import base64
from datetime import datetime, timezone
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import secrets
from socketserver import TCPServer
import subprocess
import threading
from urllib.parse import parse_qs, urlsplit

from config import pilot_genesis as g
from .local_interactive_preview import PRIVATE_NAMES
from .pilot_airfare_example import LABEL as AIRFARE_LABEL, workspace_for_airfare
from .pilot_cockpit_recording import Recording, workspace
from .pilot_cockpit_terminal import LiveTerminal

MATERIALS = 'workspace/local_preview_materials'
MAX_BODY = 96 * 1024
VIEWS = ('outcome','orchestrator','architect','work','critic','root',
         'evidence','memory','time','effects')
STRUCTURE = {'Orchestrator':'orchestrator','Architect':'architect','Critic':'critic',
             'Native Work':'work','Local Root':'root','Time in the Loop':'time',
             'Effect Firewall':'effects','Evidence':'evidence','AVF':'root','Memory':'memory'}


class Refusal(ValueError):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def insist(condition, message, status=409):
    if not condition:
        raise Refusal(message, status)


def clean_text(value, limit):
    insist(type(value) is str and bool(value.strip()) and len(value.encode('utf-8'))<=limit
           and '\0' not in value and '\r' not in value,
           'Enter valid UTF-8 text within the field limit.',400)
    return value


def decode_draft(value):
    insist(type(value) is dict and set(value)=={'goal','profile','criterion','candidate','files'},
           'The task form changed. Review it again.',400)
    profile = value['profile']
    insist(profile in ('compare','explain','verify'), 'Choose a task profile.',400)
    candidate = clean_text(value['candidate'],4096) if profile=='verify' else None
    draft = dict(goal=clean_text(value['goal'],2048),criterion=clean_text(value['criterion'],2048),
                 profile=profile,candidate=candidate,paths=[])
    files = value['files']
    insist(type(files) is list and 1<=len(files)<=4, 'Choose one to four text files.',400)
    materials = []
    for file in files:
        insist(type(file) is dict and set(file)=={'name','content'},'Choose a named local text file.',400)
        name, content = file['name'], file['content']
        insist(type(name) is str and name.isprintable() and not name.startswith('.')
               and name.lower() not in PRIVATE_NAMES and 0<len(name.encode())<=128
               and all(c not in name for c in '/\\:')
               and type(content) is str and len(content)<=21848,
               'The selected file name or size is outside the pilot scope.',400)
        try:
            raw = base64.b64decode(content,validate=True)
            raw.decode('utf-8','strict')
        except (ValueError, UnicodeError) as error:
            raise Refusal('Choose UTF-8 text files.',400) from error
        insist(0<len(raw)<=16384 and b'\0' not in raw,
               'Each file must be UTF-8 text between 1 and 16,384 bytes.',400)
        identity = g.digest(raw)
        relative = f'{MATERIALS}/browser-{identity}/{name}'
        insist(all(relative!=path for path,_,_ in materials),'The same document is attached twice.',400)
        materials.append((relative,identity,raw))
    return draft,materials


def descriptors(view):
    return [dict(index=i,title=card.title,
                 section=STRUCTURE.get(card.title.split(' · ',1)[0],'outcome'),
                 exact=card.disclosure is not None,
                 version=g.digest(card.summary.encode())[:16] if type(card.summary) is str else None)
            for i,card in enumerate(view.records)]


class BrowserBridge(LiveTerminal):
    """The parent enqueues facts. HTTP requests reduce or read them separately."""

    def __init__(self, project):
        super().__init__(None)
        self.project = project
        self.initial_ready = True
        self.attached = False
        self.closure = None
        self.failure = None
        self.expected_review = None
        self.changed_review = False
        self.generation = 0
        self.outcome = None

    def bind_reader(self, reader):
        self.reader = reader

    def start(self, stream):
        self.input = stream
        self.events.put({'kind':'BROWSER_ATTACHED'})

    def stop(self):
        stream = self.input
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass

    def start_failure(self, code):
        self.events.put(dict(kind='BROWSER_START_FAILURE', code=code))

    def auth_progress(self, value):
        if value in ('SEPARATE_RADIK_OWNER_AUTHORIZATION_REQUIRED','OWNER_BROWSER_LOGIN_PENDING'):
            self.events.put({'kind':'BROWSER_AUTH'})

    def print_final(self, receipt):
        failure = receipt.get('first_failure') or {}
        self.events.put(dict(kind='BROWSER_CLOSURE', status=receipt['status'],
            disposition=receipt.get('normal_disposition'),code=failure.get('code'),
            verified=bool(receipt['children_reaped'] and receipt['process_group_closed']
                          and receipt['lock_released'] and receipt.get('normal_close_verified'))))

    def answer(self, value):
        selected = (json.loads(value['selected_sources']) or {}).get('sources',[])
        self.outcome = dict(statement=value['statement'],uncertainty=value['uncertainty'],
            criterion=value['criterion'],sources=[Path(source['path']).name for source in selected])
        super().answer(value)

    def structured(self, value):
        if value['kind']=='review':
            expected = self.expected_review
            received = [(source['path'],source['sha256']) for source in value['sources']]
            self.changed_review = (received != expected or any(
                g.digest(source['text'].encode())!=source['sha256'] for source in value['sources']))
        super().structured(value)

    def drain(self):
        while True:
            try:
                event = self.events.get_nowait()
            except Empty:
                return
            kind = event['kind']
            if kind=='BROWSER_ATTACHED':
                self.attached = True
            elif kind=='BROWSER_AUTH':
                self.view.status = 'Waiting for owner sign-in in the authorization tab'
            elif kind=='BROWSER_START_FAILURE':
                self.failure = event['code']
            elif kind=='BROWSER_CLOSURE':
                self.closure = {k:event[k] for k in ('status','disposition','code','verified')}
            else:
                if kind=='PRIMARY_FAILURE':
                    self.failure = event['code']
                super().received(event)

    def prompt_for(self, field, ordinal, review_id=None):
        prompt = self.prompt
        insist(self.input is not None and not self.input.closed and prompt and
               prompt['field']==field and type(ordinal) is int and prompt['ordinal']==ordinal
               and prompt['review_id']==review_id,'The session state changed. Check the current screen.')
        return prompt

    def prepare(self, ordinal, body):
        prompt = self.prompt_for('command',ordinal)
        insist(prompt['source_root']==str(self.project/MATERIALS),'The approved material folder changed.')
        draft, materials = decode_draft(body)
        for path,_,raw in materials:
            try:
                g.exclusive(self.project,path,raw)
            except FileExistsError:
                insist(g.read(self.project,path,cap=16384)==raw,
                       'A previously imported file changed. The existing file was preserved.')
            draft['paths'].append(str(self.project/path))
        self.expected_review = [(str(self.project/path),sha) for path,sha,_ in materials]
        self.changed_review = False
        self.conflict = None
        self.awaiting_review = True
        self.view.notice = ''
        self.send(draft)
        self.view.status = 'Checking the selected documents'

    def confirm(self, ordinal, review_id, answer):
        self.prompt_for('confirmation',ordinal,review_id)
        insist(self.review and self.review['review_id']==review_id,
               'This review is no longer current. Review the task again.')
        if answer=='back':
            self.send('back')
            self.review = None
        else:
            insist(not self.changed_review,'A selected file changed. Edit and review it again.')
            self.generation += 1
            self.outcome = None
            self.submit_review()

    def end(self, ordinal):
        self.prompt_for('command',ordinal)
        self.send('exit')
        self.view.status = 'Closing the live session'

    def state(self):
        view = self.view
        records = descriptors(view)
        prompt = self.prompt
        if prompt and (self.input is None or self.input.closed):
            prompt = None
        if view.records:
            active = records[view.selection]['section']
        else:
            active = 'outcome'
        review = self.review
        if review is not None:
            review = dict(goal=review['goal'],profile=review['profile'],criterion=review['criterion'],
                candidate=review['candidate'],review_id=review['review_id'],
                sources=[dict(name=Path(row['path']).name,text=row['text'],
                              size=len(row['text'].encode()),sha256=row['sha256'])
                         for row in review['sources']])
        mode = 'Closed' if self.closure is not None else 'Live' if self.attached else None
        return dict(mode=mode, generation=self.generation,
            goal=view.goal,status=view.status,notice=view.notice,active=active,records=records,
            outcome=self.outcome,review=review,conflict=self.conflict,review_changed=self.changed_review,
            prompt=None if prompt is None else {k:prompt[k] for k in ('ordinal','field','review_id')},
            budget=view.budget,duration=view.duration,closure=self.closure,failure=self.failure)


class Cockpit:
    def __init__(self, project, recordings, sheets, until, maximum):
        self.saved = {'airfare':(AIRFARE_LABEL,workspace_for_airfare(sheets))}
        for path in recordings:
            data = Recording(path)
            if data.studio:
                entries = {
                    str(i+1):(label,workspace(data,selected))
                    for i,(label,selected) in enumerate(zip(
                        ('First studio task','Provider HTTP 503','Second studio task'),
                        data.sessions,strict=True))
                }
            else:
                entries = {'4':('Airfare · recorded changed fare',workspace(data))}
            g.require(not set(entries)&self.saved.keys(),'pilot_browser_duplicate_recording')
            self.saved.update(entries)
        self.live = BrowserBridge(project)
        self.project, self.until, self.maximum = project, until, maximum
        self.actions = SimpleQueue()
        self.lock = threading.Lock()
        self.phase = 'idle' if (project/g.GENESIS).is_file() else 'unconfigured'
        self.setup_error = None

    def saved_view(self, number):
        insist(number in self.saved,'Choose an available example or recording.',404)
        return self.saved[number][1]

    def snapshot(self):
        self.live.drain()
        catalogue = [dict(number=number,label=label,mode=view.mode)
                     for number,(label,view) in self.saved.items()]
        return dict(phase=self.phase,setup_error=self.setup_error,maximum=self.maximum,
            expiry=datetime.fromtimestamp(self.until,timezone.utc).isoformat(timespec='seconds'),
            live=self.live.state(),recordings=catalogue)

    def card(self, number, index, generation, exact):
        self.live.drain()
        if number:
            view = self.saved_view(number)
        else:
            insist(generation==self.live.generation,'This card belongs to an earlier task.')
            view = self.live.view
        insist(type(index) is int and 0<=index<len(view.records),'Card evidence is not available yet.',404)
        record = view.records[index]
        insist(not exact or record.disclosure is not None,'Exact evidence is not recorded for this card.',404)
        return dict(title=record.title, text=record.read(exact))

    def recorded(self, number):
        view = self.saved_view(number)
        selected=dict(mode=view.mode,goal=view.goal,status=view.status.removeprefix('Task accepted  /  '),
            budget=view.budget,duration=view.duration,active='outcome',generation=0,
            records=descriptors(view),outcome=getattr(view,'outcome',None),
            airfare=getattr(view,'airfare',None))
        return selected

    def command(self, action, body):
        self.live.drain()
        if action=='setup':
            insist(self.phase=='unconfigured' and body=={'approval':'APPROVE '+str(self.maximum)},
                   'Approve the displayed local owner policy to create a workspace.')
            self.phase = 'installing'
            self.actions.put((action,body['approval']))
        elif action=='start':
            insist(self.phase=='idle' and body=={},'The app already has a session or is preparing one.')
            self.phase = 'starting'
            self.actions.put((action,None))
        elif action=='quit':
            insist(self.phase in ('idle','unconfigured','closed') and body=={},
                   'End the live session before quitting.')
            self.phase = 'quitting'
            self.actions.put((action,None))
        else:
            insist(self.phase=='starting' and self.live.attached,'The live session is not ready.')
            if action=='review' and set(body)=={'ordinal','draft'}:
                self.live.prepare(body['ordinal'],body['draft'])
            elif action in ('send','back') and set(body)=={'ordinal','review_id'}:
                self.live.confirm(body['ordinal'],body['review_id'],action)
            elif action=='end' and set(body)=={'ordinal'}:
                self.live.end(body['ordinal'])
            else:
                raise Refusal('This action is not available.',404)


class Loopback(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def handler(cockpit, assets, token):
    static = {'/':('index.html','text/html; charset=utf-8'),
              '/cockpit.css':('cockpit.css','text/css; charset=utf-8'),
              '/cockpit.js':('cockpit.js','text/javascript; charset=utf-8')}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, value, kind='application/json; charset=utf-8'):
            body = value if type(value) is bytes else g.canonical(value)
            self.send_response(status)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def single(self, name):
            values = self.headers.get_all(name,[])
            insist(len(values)<=1,'Duplicate request header.',400)
            return values[0] if values else None

        def authorize(self, *, api, mutation=False):
            host = f'127.0.0.1:{self.server.server_port}'
            insist(self.single('Host')==host,'Wrong local host.',403)
            origin = self.single('Origin')
            insist(origin=='http://'+host if mutation else origin in (None,'http://'+host),
                   'Wrong request origin.',403)
            site = self.single('Sec-Fetch-Site')
            insist(site in (None,'same-origin','none'),'Cross-site requests are refused.',403)
            if api:
                secret = self.single('X-Radik-Session') or ''
                insist(len(secret)==len(token) and secret.isascii() and hmac.compare_digest(secret,token),
                       'Open this cockpit from its local launch link.',403)

        def do_GET(self):
            try:
                path = urlsplit(self.path)
                insist(not path.scheme and not path.netloc,'Expected a local request path.',400)
                if path.path in static and not path.query and not path.netloc:
                    self.authorize(api=False)
                    name, mime = static[path.path]
                    self.reply(200,assets[name],mime)
                    return
                self.authorize(api=True)
                with cockpit.lock:
                    value = self.read_value(path)
                self.reply(200,value)
            except Refusal as error:
                self.reply(error.status,dict(error=str(error)))
            except (ValueError,KeyError,TypeError,OSError):
                self.reply(409,dict(error='The verified evidence is unavailable.'))

        def read_value(self, path):
            query = parse_qs(path.query,strict_parsing=True,max_num_fields=4)
            insist(all(len(values)==1 for values in query.values()),'Repeated query field.',400)
            args = {k:v[0] for k,v in query.items()}
            if path.path=='/api/state' and not args:
                return cockpit.snapshot()
            if path.path=='/api/recorded' and set(args)=={'number'}:
                return cockpit.recorded(args['number'])
            if path.path=='/api/card' and set(args)=={'number','index','generation','exact'}:
                insist(args['exact'] in ('0','1'),'Unknown evidence view.',400)
                return cockpit.card('' if args['number']=='0' else args['number'],int(args['index']),
                                     int(args['generation']),args['exact']=='1')
            raise Refusal('No such view.',404)

        def do_POST(self):
            try:
                self.authorize(api=True,mutation=True)
                length = self.single('Content-Length') or ''
                insist(self.single('Transfer-Encoding') is None and length.isdecimal() and len(length)<=6
                       and 0<int(length)<=MAX_BODY and self.single('Content-Type')=='application/json',
                       'Expected a bounded JSON request.',400)
                body = json.loads(self.rfile.read(int(length)).decode('utf-8','strict'))
                insist(type(body) is dict,'Expected an object.',400)
                action = re.fullmatch(r'/api/(setup|start|review|send|back|end|quit)',self.path)
                insist(action is not None,'No such action.',404)
                with cockpit.lock:
                    cockpit.command(action[1],body)
                    value = cockpit.snapshot()
                self.reply(200,value)
            except Refusal as error:
                self.reply(error.status,dict(error=str(error)))
            except (ValueError,KeyError,TypeError,OSError):
                self.reply(409,dict(error='The local action could not be completed. Check the current session.'))

    return Handler


def run_browser(project, recordings, assets, sheets, until, maximum, setup_workspace, start_live, *, open_browser):
    g.require(type(maximum) is int and 3<=maximum<=90,'pilot_browser_finite_attempt_policy')
    cockpit = Cockpit(project,recordings,sheets,until,maximum)
    token = secrets.token_urlsafe(32)
    with Loopback(('127.0.0.1',0),handler(cockpit,assets,token)) as server:
        url = f'http://127.0.0.1:{server.server_port}/#{token}'
        thread = threading.Thread(target=server.serve_forever,name='radik-loopback')
        thread.start()
        try:
            print('Radik Cockpit · local reopen link '+url,flush=True)
            if open_browser:
                subprocess.run(['/usr/bin/open',url],check=True)
            while True:
                action, value = cockpit.actions.get()
                if action=='quit':
                    return 0
                if action=='setup':
                    try:
                        setup_workspace(value)
                    except (OSError,ValueError) as error:
                        with cockpit.lock:
                            cockpit.setup_error = type(error).__name__
                            cockpit.phase = 'unconfigured'
                    else:
                        with cockpit.lock:
                            cockpit.phase = 'idle'
                elif action=='start':
                    try:
                        result = start_live(cockpit.live)
                    finally:
                        with cockpit.lock:
                            cockpit.phase = 'closed'
                    if result:
                        print('Live session ended. Its receipt remains available.',flush=True)
        finally:
            server.shutdown()
            thread.join()
