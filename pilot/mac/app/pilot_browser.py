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
import sqlite3
from socketserver import TCPServer
import subprocess
import threading
from urllib.parse import parse_qs, urlsplit

from config import pilot_genesis as g
from .local_interactive_preview import PRIVATE_NAMES
from .pilot_airfare_example import LABEL as AIRFARE_LABEL, workspace_for_airfare
from .pilot_cockpit_recording import Recording, workspace
from .pilot_cockpit_terminal import LiveTerminal
from .pilot_cockpit_view import Record, Workspace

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
    required = {'goal','profile','criterion','candidate','files'}
    insist(type(value) is dict and set(value) in (required, required | {'revision_of'}),
           'The task form changed. Review it again.',400)
    profile = value['profile']
    insist(profile in ('compare','explain','verify','local_affine','station_balance'), 'Choose a task profile.',400)
    candidate = clean_text(value['candidate'],4096) if profile=='verify' else None
    draft = dict(goal=clean_text(value['goal'],2048),criterion=clean_text(value['criterion'],2048),
                 profile=profile,candidate=candidate,paths=[])
    if 'revision_of' in value:
        prior = value['revision_of']
        insist(type(prior) is str and re.fullmatch(r'green-file-result:[0-9a-f]{64}',prior) and profile=='compare',
               'Choose a saved file result to revise.',400)
        draft['revision_of'] = prior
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
        self.station_access = None
        self.station_product = None
        self.file_history = {}
        self.expected_revision = None
        self.file_refusal = None
        self.station_roles = {}
        self.station_request = None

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
        self.outcome['station_trace'] = value.get('station_trace')
        self.outcome['file_trace'] = value.get('file_trace')
        self.outcome['historical'] = value['historical']
        self.outcome['goal'] = value['goal'] if 'goal' in value else self.view.goal
        super().answer(value)

    def structured(self, value):
        if value['kind']=='history':
            self.file_history[value['number']] = {k:value[k] for k in ('number','task_id','status','goal')}
        if value['kind']=='file_refusal':
            self.file_refusal = {k:v for k,v in value.items() if k not in ('kind','schema')}
        if value['kind']=='review':
            expected = self.expected_review
            received = [(source['path'],source['sha256']) for source in value['sources']]
            self.changed_review = (received != expected or value.get('revision_of')!=self.expected_revision or any(
                g.digest(source['text'].encode())!=source['sha256'] for source in value['sources']))
        super().structured(value)
        if value['kind']=='station_access':
            self.station_access={key:value[key] for key in ('task_id','window','role','code','checkpoint','completed_roles',
                'returned_cells','attempted_pending_role','critic_attempts')}
        if value['kind']=='task_started':
            self.station_product = None
            self.station_roles.clear()
        if value['kind']=='role_trace':
            descriptor=value['descriptor']
            if self.station_request and descriptor['task_id']==self.task_id:
                from .pilot_terminal_view import trace_material
                body, literal, consumed = trace_material(descriptor,self.reader)
                context=json.loads(body['input'][0]['content'][0]['text'])
                if context.get('topic') in ('connected_station_balance_v01','station_shift_investigation_v02'):
                    self.station_product=dict(task=self.task_id,role=descriptor['role'],reservation_id=descriptor['reservation_id'],
                        public_response=literal,public_ref=descriptor['public_output_ref'],transport_ref=descriptor['transport_ref'])
                    self.station_roles[descriptor['role']]=self.station_product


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
        self.expected_revision = draft.get('revision_of')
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
            self.file_refusal = None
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
                candidate=review['candidate'],review_id=review['review_id'],revision_of=review.get('revision_of'),
                sources=[dict(name=Path(row['path']).name,text=row['text'],
                              size=len(row['text'].encode()),sha256=row['sha256'])
                         for row in review['sources']])
        mode = 'Closed' if self.closure is not None else 'Live' if self.attached else None
        return dict(mode=mode, generation=self.generation,
            goal=view.goal,status=view.status,notice=view.notice,active=active,records=records,
            outcome=self.outcome,station_access=self.station_access if prompt and prompt['field']=='station_access' else None,station_product=self.station_product,station_roles=list(self.station_roles.values()),current_task=self.task_id,review=review,conflict=self.conflict,review_changed=self.changed_review,
            prompt=None if prompt is None else {k:prompt[k] for k in ('ordinal','field','review_id')},
            budget=view.budget,duration=view.duration,closure=self.closure,failure=self.failure,
            history_rows=list(self.file_history.values()),file_refusal=self.file_refusal)


class Cockpit:
    def __init__(self, project, recordings, sheets, until, maximum, *, growth_recordings=()):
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
        for i,result in enumerate(growth_recordings,1):
            short=result['growth']
            view=Workspace('Recorded',goal=result['goal'],status='Task accepted  /  Controlled submission')
            view.outcome=dict(statement=result['content'],criterion=result['criterion'],sources=[],
                uncertainty='Recorded controlled inputs. This view does not execute or renew the task.')
            view.add(Record('Native Work · '+short['lane'],result['content'],lambda result=result: json.dumps(
                result['growth'],indent=2,sort_keys=True)))
            view.add(Record('Evidence · retained consumer','Verified result and witness bytes.',
                lambda result=result: json.dumps(result,indent=2,sort_keys=True)))
            self.saved['growth-'+str(i)]=('Local computation · '+short['lane'].lower(),view)
        self.live = BrowserBridge(project)
        self.project, self.until, self.maximum = project, until, maximum
        self.actions = SimpleQueue()
        self.lock = threading.Lock()
        self.phase = 'idle' if (project/g.GENESIS).is_file() else 'unconfigured'
        self.setup_error = None
        self.shift_grant = None
        self.shift_pending = None
        self.shift_notice = 'Manual mode'
        self.sampler = None
        self.exhibition = None
        self.unknown_display = (None,None)

    def saved_view(self, number):
        insist(number in self.saved,'Choose an available example or recording.',404)
        return self.saved[number][1]

    def pump_shift(self):
        from . import pilot_station_queue as queue, station_shift_grant as grants
        grant=self.shift_grant
        prompt=self.live.prompt
        if not grant or not self.live.attached or not prompt or self.phase!='starting':
            return
        try:
            field=prompt['field']
            try:
                with queue.opened(self.project,poll=self.exhibition is not None) as db:
                    if field=='confirmation' and self.shift_pending:
                        request=queue.get(db,self.shift_pending)
                        grants.current(db,self.project,grants.binding(grant),identity=request['identity'])
                        review=self.live.review
                        if not review:
                            return
                        insist(len(review['sources'])==1 and review['sources'][0]['sha256']==request['details']['observation_sha256']
                            and review['goal']==request['question'] and self.live.station_request==request['identity'],
                            'Frozen shift review changed.')
                    elif field=='command' and not self.shift_pending:
                        request=grants.claim_next(db,self.project,grants.binding(grant),include_request=True)
                        if request is None:
                            self.shift_notice='Monitoring · waiting for an eligible case or capacity'
                            return
                    else:
                        return
            except sqlite3.OperationalError as error:
                if not queue.lock_contention(error):
                    raise
                self.shift_notice='Monitoring · waiting for the station database'
                return
            # Dispatch stays outside the local storage retry boundary.
            if field=='confirmation':
                self.live.confirm(prompt['ordinal'],prompt['review_id'],'send')
                self.shift_pending=None
            else:
                identity=request['identity']
                self.shift_pending=identity
                self.live.expected_review=[(str(self.project/MATERIALS/('station-'+identity+'.txt')),request['details']['observation_sha256'])]
                self.live.expected_revision = None
                self.live.awaiting_review=True
                self.live.changed_review=False
                self.live.station_request=identity
                self.live.send(dict(station_request=identity,shift_grant=grants.binding(grant)))
                self.shift_notice='Investigating '+request['window']
        except (ValueError, OSError, Refusal) as error:
            with queue.opened(self.project) as db:
                grants.stop(db,grant['id'])
            self.shift_grant=None
            self.shift_notice='Shift stopped · '+str(error)[:100]

    def pending_delivery(self):
        from . import pilot_state, station_unknown
        from config import pilot_layout
        if not self.exhibition or self.phase not in ('idle','closed') or (self.project/pilot_state.ACTIVE).exists():
            return None
        try:
            ledger=json.loads(g.read(self.project,g.LEDGER))
        except FileNotFoundError:
            return None
        if ledger['active_attempt_id'] is None:
            return None
        if self.unknown_display[0]!=ledger['ledger_sha256']:
            with pilot_layout.entered(self.approved_build,self.project):
                self.unknown_display=(ledger['ledger_sha256'],station_unknown.pending(self.project))
        return self.unknown_display[1]

    def snapshot(self):
        if self.exhibition is None:
            self.live.drain()
            self.pump_shift()
        catalogue = [dict(number=number,label=label,mode=view.mode)
                     for number,(label,view) in self.saved.items()]
        identity=None
        if self.exhibition and self.project.exists():
            folder=self.project.stat()
            genesis_path=self.project/g.GENESIS
            identity=dict(build=self.build_id,device=folder.st_dev,inode=folder.st_ino,
                genesis=g.digest(g.read(self.project,g.GENESIS)) if genesis_path.exists() else None)
        return dict(pending_unknown=self.pending_delivery(),phase=self.phase,exhibition=self.exhibition is not None,service_identity=identity,setup_error=self.setup_error,maximum=self.maximum,
            shift_grant=self.shift_grant if self.phase=='starting' else None,shift_notice=self.shift_notice if self.phase=='starting' else 'No current shift grant',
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
        if action.startswith('exhibition_'):
            from . import exhibition_service as service, pilot_station_queue as queue
            insist(self.exhibition is not None and self.exhibition.initialized,'Exhibition service is not ready.')
            if action=='exhibition_close_unknown':
                from .station_unknown import release_closed
                insist(self.phase in ('idle','closed') and set(body)=={'attempt_id','approval'},
                       'Close the live session before reviewing the uncertain delivery.')
                from config import pilot_layout
                with pilot_layout.entered(self.approved_build,self.project):
                    release_closed(self.project,body['attempt_id'],approval=body['approval'])
                if self.phase=='closed':
                    self.live=BrowserBridge(self.project)
                    self.phase='idle'
                self.shift_grant=None
                self.shift_pending=None
                self.shift_notice='Previous attempt retained. Authorize a new shift to investigate new cases.'
                return None
            if action=='exhibition_decline_measurement':
                from .exhibition_followup import decline
                insist(set(body)=={'case','id'} and all(isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v)
                       for v in body.values()),'Choose the exact pending measurement.')
                with queue.opened(self.project) as db, queue.transaction(db):
                    decline(db,body['case'],body['id'],service.read_state(db)['tick'])
                return {}
            if action=='exhibition_reconcile':
                insist(set(body)=={'id'},'Select the exact training attempt.')
                with queue.opened(self.project) as db:
                    return service.reconcile(db,body['id'])
            if action=='exhibition_export':
                from .exhibition_export import assemble,archive
                insist(set(body)=={'case'} and (body['case'] is None or
                    type(body['case']) is str and re.fullmatch('[0-9a-f]{64}',body['case'])),'Choose a local incident.')
                with queue.opened(self.project) as db:
                    with queue.transaction(db):
                        install=json.loads(g.read(self.project,g.GENESIS))
                        files=assemble(self.project,db,body['case'],install['initial_build_id'],'ORDINARY_STATION_RECEIPTS_PROVIDER_ORIGIN_NOT_INDEPENDENTLY_ATTESTED')
                return archive(files,Path.home()/'Downloads'/'Radik',body['case'])
            if action=='exhibition_recover' and not body:
                self.exhibition.retry=True
                return {}
            if action=='exhibition_command':
                with queue.opened(self.project) as db:
                    return service.submit(db,body)
            if action=='exhibition_question':
                insist(set(body)=={'shift','window','submission','question'},'Choose a frozen window.')
                with queue.opened(self.project) as db:
                    record=db.execute('SELECT exact_bytes FROM captures WHERE shift=? AND scope=? AND window=? AND revision=1',
                                      (body['shift'],queue.SCOPE,body['window'])).fetchone()
                    insist(record is not None,'This window is unavailable.')
                    row=queue.observed(record[0])
                    with queue.transaction(db):
                        case_id=queue.manual(db,row,submission=body['submission'],question=body['question'])
                    return dict(identity=case_id)
            raise Refusal('Unknown exhibition command.')
        if action=='station_access':
            insist(self.phase=='starting' and self.exhibition and self.live.attached and
                   set(body)=={'ordinal','checkpoint','choice'} and body['choice'] in
                   ('AUTHORIZE BROWSER LOGIN','KEEP EVIDENCE AND STOP'), 'No current station access decision.')
            self.live.prompt_for('station_access',body['ordinal'],body['checkpoint'])
            insist(self.live.station_access and self.live.station_access['checkpoint']==body['checkpoint'],
                   'The pending role has changed.')
            if body['choice']=='AUTHORIZE BROWSER LOGIN':
                insist(self.shift_grant is not None, 'The original shift ended.')
            self.live.send(body['choice'])
            return {}
        if action=='station_shift_start':
            from . import pilot_station_queue as queue, station_shift_grant as grants
            insist(self.phase=='starting' and self.live.attached and self.live.prompt and self.live.prompt['field']=='command'
                   and self.shift_grant is None and set(body) in (
                       ({'shift','cap','approval','mock'},{'shift','cap','approval','mock','continue_after_unknown'})
                       if self.exhibition else ({'shift','cap','approval'},)),'Start a live session before authorizing a shift.')
            with queue.opened(self.project) as db:
                self.shift_grant=grants.create(db,self.project,body['shift'],body['approval'],body['cap'],mock=body.get('mock',False),
                    continue_after_unknown=body.get('continue_after_unknown'))
                if self.exhibition:
                    from .exhibition_service import set_background
                    set_background(db, True)
            self.shift_notice='Shift authorized · monitoring'
            return None
        if action=='station_shift_stop':
            from . import pilot_station_queue as queue, station_shift_grant as grants
            insist(self.shift_grant and body=={'id':self.shift_grant['id']},'No matching active shift.')
            with queue.opened(self.project) as db:
                grants.stop(db,self.shift_grant['id'])
                if self.exhibition:
                    from .exhibition_service import set_background
                    set_background(db,False)
            self.shift_grant=None
            if self.live.prompt and self.live.prompt['field']=='station_access':
                self.live.send('KEEP EVIDENCE AND STOP')
            if self.shift_pending and self.live.prompt and self.live.prompt['field']=='confirmation':
                p=self.live.prompt
                self.live.confirm(p['ordinal'],p['review_id'],'back')
            self.shift_pending=None
            self.shift_notice='Shift stopped · dispatched attempts retain their recorded outcomes'
            return None
        if action=='station_amend':
            from . import pilot_station_queue as queue
            insist(self.phase not in ('unconfigured','installing','quitting') and
                   set(body)=={'identity','predecessor','offset_milli'},'Choose a recorded calibration window.')
            with queue.opened(self.project) as db:
                revised=queue.amend_calibration(db,body['identity'],body['predecessor'],body['offset_milli'])
            return dict(identity=revised)
        if action == 'station_observation':
            insist(self.exhibition is None,'Exhibition observations are acquired by the station service.')
            from . import pilot_station_queue as queue
            insist(self.phase not in ('unconfigured','installing','quitting') and
                set(body) in ({'capture'}, {'capture','sampler'}, {'capture','submission','question'}), 'A configured station is required.')
            insist(type(body['capture']) is str and len(body['capture'].encode()) <= 16384, 'The observation is too large.')
            raw = body['capture'].encode()
            row = queue.observed(raw)
            with queue.opened(self.live.project) as connection:
                automatic = queue.finalize(connection, row, raw=raw,sampler=body.get('sampler'))
                manual = queue.manual(connection,row,submission=body['submission'],question=body['question']) \
                    if 'submission' in body else None
            return dict(window=row.window, automatic=automatic, manual=manual)
        if action=='setup':
            insist(self.phase=='unconfigured' and body=={'approval':'APPROVE '+str(self.maximum)},
                   'Approve the displayed local owner policy to create a workspace.')
            self.phase = 'installing'
            self.actions.put((action,body['approval']))
        elif action=='start':
            insist(self.phase=='idle' and body=={},'The app already has a session or is preparing one.')
            insist(self.pending_delivery() is None,'Review the uncertain delivery before starting another session.')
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
                self.live.station_request=None
                self.live.prepare(body['ordinal'],body['draft'])
            elif action in ('send','back') and set(body)=={'ordinal','review_id'}:
                self.live.confirm(body['ordinal'],body['review_id'],action)
            elif action == 'station_review' and set(body)=={'ordinal','identity'}:
                self.live.prompt_for('command', body['ordinal'])
                from . import pilot_station_queue as queue
                with queue.opened(self.live.project) as connection:
                    request = queue.get(connection,body['identity'])
                    insist(not connection.execute('SELECT 1 FROM claims WHERE identity=?',
                        (request['identity'],)).fetchone(), 'This request already has a recorded execution identity.')
                name = 'station-'+request['identity']+'.txt'
                self.live.expected_review = [(str(self.live.project/MATERIALS/name),request['details']['observation_sha256'])]
                self.live.expected_revision = None
                self.live.changed_review = False
                self.live.awaiting_review = True
                self.live.station_request=request['identity']
                self.live.send({'station_request':request['identity']})
            elif action=='task_history' and set(body)=={'ordinal'}:
                self.live.prompt_for('command',body['ordinal'])
                self.live.file_history.clear()
                self.live.send('history')
            elif action=='task_result' and set(body)=={'ordinal','number'}:
                self.live.prompt_for('command',body['ordinal'])
                number=body['number']
                insist(type(number) is int and number in self.live.file_history,'Read the current task list first.')
                self.live.generation+=1
                self.live.outcome=None
                self.live.file_refusal=None
                self.live.send('result '+str(number))
            elif action == 'station_history' and set(body)=={'ordinal','number'}:
                self.live.prompt_for('command', body['ordinal'])
                number = body['number']
                insist(type(number) is int and 1<=number<=(666 if self.exhibition else 64),'Invalid history number.')
                self.live.send('result '+str(number))
            elif action=='end' and set(body)=={'ordinal'}:
                if self.shift_grant:
                    from . import pilot_station_queue as queue, station_shift_grant as grants
                    with queue.opened(self.project) as db:
                        grants.stop(db,self.shift_grant['id'])
                    self.shift_grant=None
                    self.shift_pending=None
                self.live.end(body['ordinal'])
            else:
                raise Refusal('This action is not available.',404)


class Loopback(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def handler(cockpit, assets, token):
    station_assets = ('station_plant.js', 'station_capture.js', 'station_desk.js', 'station_overview.js')
    static = {'/'+name:(name,'text/javascript; charset=utf-8') for name in station_assets}
    static.update({'/':('index.html','text/html; charset=utf-8'),
              '/cockpit.css':('cockpit.css','text/css; charset=utf-8'),
              '/cockpit.js':('cockpit.js','text/javascript; charset=utf-8')})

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
            if path.path=='/api/exhibition_state' and set(args)=={'after'}:
                insist(cockpit.exhibition is not None and args['after'].isdecimal() and len(args['after'])<=12,'Invalid cursor.')
                if not cockpit.exhibition.initialized:
                    return dict(ready=False,fault=cockpit.exhibition.fault)
                from . import pilot_station_queue as queue,exhibition_service as service
                try:
                    with queue.opened(cockpit.project,poll=True) as db:
                        return dict(ready=True,fault=cockpit.exhibition.fault,**service.view(db,int(args['after'])))
                except sqlite3.OperationalError as error:
                    if not queue.lock_contention(error):
                        raise
                    return dict(ready=False,fault=queue.BUSY_STATUS)
            if path.path=='/api/station_cursor' and set(args)=={'after'}:
                from . import pilot_station_queue as queue
                insist(args['after'].isdecimal(),'Invalid sampling cursor.')
                if cockpit.phase in ('unconfigured','installing'):
                    return dict(shift=None,steps=[])
                with queue.opened(cockpit.project) as db:
                    return queue.sampler_page(db,int(args['after']))
            if path.path=='/api/station_recording' and not args:
                return assets['station_recording.json']
            if path.path=='/api/station_capture' and set(args)=={'id'}:
                from . import pilot_station_queue as queue
                insist(cockpit.phase not in ('unconfigured','installing','quitting'),'Set up the station workspace first.')
                with queue.opened(cockpit.project) as connection:
                    return queue.get(connection,args['id'])['raw']
            if path.path=='/api/station_page' and set(args)=={'shift','before'}:
                from . import pilot_station_queue as queue
                insist(cockpit.phase not in ('unconfigured','installing','quitting')
                    and re.fullmatch(r'[a-f0-9-]{36}',args['shift'])
                    and re.fullmatch(r'[0-9]{1,18}',args['before']),'Station page unavailable.')
                before=int(args['before'])
                with queue.opened(cockpit.project) as connection:
                    ids=[row[0] for row in connection.execute(
                        'SELECT sequence FROM requests WHERE shift=? AND scope=? AND (?=0 OR sequence<?) '
                        'ORDER BY sequence DESC LIMIT 25',(args['shift'],queue.SCOPE,before,before))]
                    after=ids[-1] if len(ids)==25 else 0
                    rows=queue.projected(connection,cockpit.project,args['shift'],after=after)
                    return dict(rows=[r for r in rows if not before or r['cursor']<before],
                        older=ids[23] if len(ids)==25 else None)
            if path.path=='/api/station_capacity' and set(args)=={'shift'}:
                from . import pilot_station_queue as queue
                from config import pilot_installation
                insist(cockpit.phase not in ('unconfigured','installing','quitting')
                       and re.fullmatch(r'[a-f0-9-]{36}',args['shift']),'Capacity unavailable.')
                project=cockpit.project
                ledger=json.loads(g.read(project,g.LEDGER))
                genesis=json.loads(g.read(project,g.GENESIS))
                policy=g.checked_json(project,pilot_installation.current(project,genesis)['policy_ref'])
                with queue.opened(project) as connection:
                    claims=connection.execute('SELECT operation,task,decision,reason FROM claims JOIN requests USING(identity) '
                                              'WHERE shift=? AND scope=?',(args['shift'],queue.SCOPE)).fetchall()
                linked={(op,task) for op,task,_,_ in claims}
                count=sum((a['owner_operation_id'],a['round_binding']['task_id']) in linked for a in ledger['attempts'])
                return dict(used=len(ledger['attempts']),limit=policy['max_cumulative_attempts'],expiry=policy['expires_at'],
                            shift_attempts=count,shift_intake_roots=len({why for _,_,d,why in claims if d=='ADMITTED'}),
                            occupied=ledger['active_attempt_id'] is not None)
            if path.path == '/api/station_shifts' and not args:
                from . import pilot_station_queue as queue
                insist(cockpit.phase not in ('unconfigured','installing','quitting'),
                    'The station journal is unavailable.')
                with queue.opened(cockpit.live.project) as connection:
                    rows = connection.execute('SELECT shift,MAX(sequence) FROM requests GROUP BY shift '
                        'ORDER BY MAX(sequence) DESC LIMIT 25').fetchall()
                return [row[0] for row in rows]
            if path.path == '/api/station_requests' and set(args)=={'shift','after'}:
                from . import pilot_station_queue as queue
                insist(cockpit.phase not in ('unconfigured','installing','quitting')
                    and re.fullmatch('[a-f0-9-]{36}',args['shift']) and args['after'].isdecimal(),
                    'The station journal is unavailable.')
                with queue.opened(cockpit.live.project) as connection:
                    return queue.projected(connection,cockpit.live.project,args['shift'],after=int(args['after']))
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
                action = re.fullmatch(r'/api/(setup|start|review|send|back|end|quit|task_history|task_result|station_observation|station_review|station_history|station_access|station_shift_start|station_shift_stop|station_amend|exhibition_command|exhibition_question|exhibition_recover|exhibition_export|exhibition_close_unknown|exhibition_reconcile|exhibition_decline_measurement)',self.path)
                insist(action is not None,'No such action.',404)
                with cockpit.lock:
                    value = cockpit.command(action[1],body)
                    if value is None:
                        value = cockpit.snapshot()
                self.reply(200,value)
            except Refusal as error:
                self.reply(error.status,dict(error=str(error)))
            except (ValueError,KeyError,TypeError,OSError):
                self.reply(409,dict(error='The local action could not be completed. Check the current session.'))

    return Handler


def run_browser(project, recordings, assets, sheets, until, maximum, setup_workspace, start_live, *, open_browser, growth_recordings=(), exhibition=False, build_id=None, approved_build=None):
    from contextlib import nullcontext
    from . import exhibition_service as service
    g.require(type(maximum) is int and 3<=maximum<=(g.EXHIBITION_LIMIT if exhibition else 90),'pilot_browser_finite_attempt_policy')
    cockpit = Cockpit(project,recordings,sheets,until,maximum,growth_recordings=growth_recordings)
    cockpit.build_id=build_id
    cockpit.approved_build=approved_build
    token = secrets.token_urlsafe(32)
    with (service.service_owner(project) if exhibition else nullcontext()), Loopback(('127.0.0.1',0),handler(cockpit,assets,token)) as server:
        if exhibition:
            cockpit.exhibition=service.Acquisition(cockpit)
        url = f'http://127.0.0.1:{server.server_port}/#{token}'
        if exhibition:
            service.write_reopen(project,url)
            cockpit.exhibition.thread.start()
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
            if cockpit.exhibition:
                cockpit.exhibition.halt.set()
                cockpit.exhibition.thread.join()
                service.clear_reopen(project,url)
            server.shutdown()
            thread.join()
