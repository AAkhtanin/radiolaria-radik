"""Single terminal owner. The supervisor never waits for a draw or a key."""
from contextlib import contextmanager
import json
import os
from queue import Empty, SimpleQueue
import select
import signal
import sys
import termios
import threading
import tty

from .pilot_cockpit_view import DEFAULT, Record, Workspace, clip, frame, lines
from .pilot_terminal_view import SCHEMA, inert, width

CSI = '\x1b['
START_PASTE, END_PASTE = b'\x1b[200~', b'\x1b[201~'
KEYS = {
    b'\x1b[A':'up', b'\x1b[B':'down', b'\x1b[C':'right', b'\x1b[D':'left',
    b'\x1bOA':'up', b'\x1bOB':'down', b'\x1bOC':'right', b'\x1bOD':'left',
    b'\x1b[Z':'shift_tab', b'\x1b[5~':'pageup', b'\x1b[6~':'pagedown',
    b'\x1b[H':'home', b'\x1b[F':'end', b'\x1bOH':'home', b'\x1bOF':'end',
    b'\r':'enter', b'\n':'enter', b'\t':'tab', b'\x7f':'backspace', b'\x08':'backspace',
    b'\x03':'interrupt', b'\x04':'eof', b'\x13':'send', b'\x1b[3~':'delete',
}


class Keyboard:
    def __init__(self):
        self.pending = b''
        self.pasting = False

    def read(self, fd, wait):
        available = select.select([fd], [], [], wait)[0]
        if available:
            incoming = os.read(fd, 8192)
            if not incoming:
                return [('key','eof')]
            self.pending += incoming
        elif self.pending == b'\x1b' and not self.pasting:
            self.pending = b''
            return [('key','esc')]
        return self.parse()

    def parse(self):
        events = []
        while self.pending:
            if self.pasting:
                end = self.pending.find(END_PASTE)
                if end < 0:
                    if len(self.pending)>65536:
                        raise ValueError('cockpit_paste_limit')
                    break
                events.append(('paste',self.pending[:end].decode('utf-8','strict')))
                self.pending = self.pending[end+len(END_PASTE):]
                self.pasting = False
                continue
            if self.pending.startswith(START_PASTE):
                self.pending = self.pending[len(START_PASTE):]
                self.pasting = True
                continue
            token = next((key for key in KEYS if self.pending.startswith(key)), None)
            if token:
                events.append(('key',KEYS[token]))
                self.pending = self.pending[len(token):]
                continue
            if any(token.startswith(self.pending) for token in (*KEYS,START_PASTE)):
                break
            if self.pending.startswith(b'\x1b'):
                self.pending = self.pending[1:]
                events.append(('key','esc'))
                continue
            first = self.pending[0]
            size = 1 if first < 128 else 2 if first < 224 else 3 if first < 240 else 4
            if len(self.pending)<size:
                break
            char = self.pending[:size].decode('utf-8','strict')
            self.pending = self.pending[size:]
            if char.isprintable():
                events.append(('key',char))
        return events


@contextmanager
def terminal():
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        sys.stdout.write(CSI+'?1049h'+CSI+'?2004h'+CSI+'?25l')
        sys.stdout.flush()
        yield fd
    finally:
        # Flush queued cockpit keys before returning to the shell. Darwin
        # otherwise leaves canonical input marked PENDIN after raw mode.
        termios.tcsetattr(fd,termios.TCSAFLUSH,saved)
        sys.stdout.write(CSI+'0m'+CSI+'?25h'+CSI+'?2004l'+CSI+'?1049l')
        sys.stdout.flush()


def draw(screen, columns):
    color = not os.environ.get('NO_COLOR')
    result = []
    for index, value in enumerate(screen,1):
        text = clip(inert(value).replace('\n',' '), max(1,columns-1))
        highlight = color and (index==1 or text.startswith(('> ','› ','[ Continue','[ Send')))
        result.append(f'{CSI}{index};1H'+CSI+'2K'+(CSI+'1;36m' if highlight else '')+text+
                      (CSI+'0m' if highlight else ''))
    sys.stdout.write(''.join(result))
    sys.stdout.flush()


def recorded_terminal(workspace, *, alternatives=()):
    keyboard = Keyboard()
    with terminal() as fd:
        previous = None
        while True:
            size = os.get_terminal_size(fd)
            screen = workspace.render(size.columns,size.lines)
            if alternatives:
                screen[-2] = '1 First studio task    2 Provider 503    3 Second studio task'
            if screen != previous:
                draw(screen,size.columns)
                previous = screen
            for kind,key in keyboard.read(fd,0.1):
                if kind=='key':
                    if key in ('q','eof','interrupt'):
                        return 0
                    if alternatives and key in ('1','2','3'):
                        workspace=alternatives[int(key)-1]
                    else:
                        workspace.key(key)


class Draft:
    def __init__(self):
        self.values = dict(goal='', profile='compare', criterion=DEFAULT, paths='', candidate='')
        self.positions = {name:0 for name in self.values}
        self.positions['criterion'] = len(DEFAULT)
        self.page = 'goal'
        self.focus = 0

    def fields(self):
        if self.page=='goal':
            return ['goal','continue']
        return ['profile','criterion','paths', *(['candidate'] if self.values['profile']=='verify' else []),'choose','review']

    def active(self):
        return self.fields()[self.focus]

    def edit(self, key, *, paste=False):
        name = self.active()
        if name in ('continue','review','choose'):
            return
        if name=='profile':
            if not paste and key in ('left','right','up','down','enter'):
                profiles = ('compare','explain','verify')
                change = -1 if key in ('left','up') else 1
                self.values[name] = profiles[(profiles.index(self.values[name])+change)%len(profiles)]
            return
        text, cursor = self.values[name], self.positions[name]
        if not paste and key in ('up','down','home','end'):
            left = text.rfind('\n',0,cursor)+1
            right = text.find('\n',cursor)
            right = len(text) if right<0 else right
            if key=='home':cursor=left
            elif key=='end':cursor=right
            elif key=='up' and left:
                prior=text.rfind('\n',0,left-1)+1
                cursor=min(left-1,prior+cursor-left)
            elif key=='down' and right<len(text):
                end=text.find('\n',right+1)
                cursor=min(len(text) if end<0 else end,right+1+cursor-left)
        elif not paste and key=='left':
            cursor=max(0,cursor-1)
        elif not paste and key=='right':
            cursor=min(len(text),cursor+1)
        elif not paste and key=='backspace':
            text=text[:max(0,cursor-1)]+text[cursor:]
            cursor=max(0,cursor-1)
        elif not paste and key=='delete':
            text=text[:cursor]+text[cursor+1:]
        elif paste or key=='enter' or len(key)==1:
            inserted = '\n' if not paste and key=='enter' else key
            text = text[:cursor]+inserted+text[cursor:]
            cursor += len(inserted)
        self.values[name], self.positions[name] = text,cursor

    def payload(self):
        result = dict(self.values)
        result['paths'] = result['paths'].split('\n') if result['paths'] else []
        result['candidate'] = result['candidate'] if result['profile']=='verify' else None
        return result

    def display(self,name,columns):
        value = self.values[name]
        if self.active()==name and name!='profile':
            cursor = self.positions[name]
            value = value[:cursor]+'▏'+value[cursor:]
        return list(lines(value or '(empty)',columns))


class LiveTerminal:
    def __init__(self, reader):
        self.view = Workspace('Live')
        self.reader = reader
        self.events = SimpleQueue()
        self.done = threading.Event()
        self.thread = self.input = None
        self.prompt = self.pending_prompt = self.review = self.draft = None
        self.review_scroll = 0
        self.error = None
        self.consumer_events = {}
        self.awaiting_review = False
        self.submit_started = None
        self.answer_saved = False
        self.detail_command = None
        self.task_id = None
        self.initial_ready = False
        self.review_exact = False
        self.picking = False
        self.choice = 0
        self.conflict = None
        self.requested_result = self.history_requested = False
        self.role_traces = {}
        self.attempts = 0
        self.view.budget = 'Session role attempts 0/9'

    def __call__(self, event):
        self.events.put(event)

    def start(self, stream):
        self.input = stream
        self.thread = threading.Thread(target=self.interact,name='pilot-cockpit-terminal')
        self.thread.start()

    def stop(self):
        self.done.set()
        if self.thread is not None:
            self.thread.join()
        self.close_input()

    def close_input(self):
        if self.input is not None:
            try:
                self.input.close()
            except OSError:
                pass
            self.input = None

    def print_final(self, receipt):
        failed = receipt.get('first_failure')
        print('Session '+inert(receipt['status'])+'.',flush=True)
        if failed:
            print('First failure: '+inert(failed['code'])+'. '
                  + ('An answer was shown after durable readback. Inspect the receipt before deciding what to do.'
                     if self.answer_saved else 'Inspect the receipt for saved evidence and closure.')+
                  ' No automatic retry.',flush=True)
        if self.error:
            print('Cockpit display ended: '+inert(self.error)+'.',flush=True)

    def send(self, value):
        if self.prompt is None or self.input is None:
            return
        prompt, self.prompt = self.prompt, None
        body = json.dumps({k:prompt[k] for k in ('field','ordinal','review_id')} | {'value':value},
                          ensure_ascii=False,allow_nan=False).encode('utf-8')+b'\n'
        if len(body)>65536:
            self.view.notice = 'Input exceeds the supported UTF-8 frame size. Edit and review again.'
            self.prompt = prompt
            self.awaiting_review = False
            return
        try:
            self.input.write(body)
            self.input.flush()
        except (OSError,ValueError):
            self.close_input()
            self.view.notice = 'Input is closed. See the final session receipt.'

    def received(self, event):
        kind = event['kind']
        seq = event.get('event_sequence')
        if kind=='INTERACTIVE_STATE':
            state = event['state']
            if state=='READY':
                pending = self.pending_prompt
                if pending is not None and pending['ordinal']==event['input_ordinal']:
                    self.prompt = pending
                    self.pending_prompt = None
                    self.view.status = ('Review before sending' if self.prompt['field']=='confirmation'
                                        else 'Ready · waiting for input')
                    if self.prompt['field']=='command':
                        self.awaiting_review = False
                        if not self.initial_ready:
                            self.initial_ready = True
                            self.draft = Draft()
            elif state=='CLOSING':
                self.view.status = 'Closing session'
            elif state=='COMMAND_STARTED' and event['action']=='submit':
                self.submit_started = event['child_at_monotonic_ns']
            elif state=='COMMAND_FINISHED' and event['action']=='submit' and self.submit_started is not None:
                sec = (event['child_at_monotonic_ns']-self.submit_started)//10**9
                self.view.duration = f'Submit to finish {sec//60}m{sec%60:02d}s'
        elif kind=='ACTIVITY':
            stage = event['stage']
            stages = {'DYNAMIC_INTAKE_ROOT_ACCEPTED': ('Local Root · intake','Task intake accepted.'),
                      'PRE_ARCHITECT_BSEP': ('Source and BSEP checks','Checks passed before Architect.'),
                      'DYNAMIC_NATIVE_REVIEW_START': ('Native Work · review','Checking declared nested Work.'),
                      'DYNAMIC_NATIVE_WORK_START': ('Native Work','Execution started.'),
                      'DYNAMIC_NATIVE_WORK_RETURN': ('Native Work','Work returned; current result checks are running.'),
                      'DYNAMIC_RESULT_ACCEPTED': ('Local Root · result','Result accepted. Durable readback follows.'),
                      'DYNAMIC_MEMORY_WRITEBACK': ('Memory','Local writeback verified by readback.'),
                      'DYNAMIC_WARM_COMPLETE': ('Memory','Eligible local memory consumed.')}
            if not self.task_id:
                return
            if stage=='DYNAMIC_ROLE_CONSUMED':
                if event['task_id'] != self.task_id:
                    return
                key = self.role_key(event)
                self.consumer_events[key] = seq
                self.view.status = event['role'].capitalize()+' · proposal consumed'
                self.show_role(key, activate=True)
            elif stage in stages:
                title, summary = stages[stage]
                self.view.status = summary
                group = 'Evidence & boundaries' if title=='Memory' else 'Execution'
                self.view.add(Record(title, summary, key=(self.task_id,title), group=group),
                              activate=group=='Execution', replace=True)
        elif kind=='PHASE' and event['phase']=='PROVIDER':
            self.view.status = ('Waiting for provider data' if event['transition']=='PHASE_ENTER'
                                else 'Provider returned · validating')
        elif kind=='PRIMARY_FAILURE':
            self.prompt = None
            self.view.status = 'Session failed'
            self.view.notice = ('Provider unavailable on this attempt (HTTP 503). No answer for this task.'
                                if event['code']=='plan_http_status_503' and not self.answer_saved else inert(event['code']))
        elif kind=='PREVIEW_MESSAGE':
            tag, text = event['message_type'],event['text']
            if tag=='COCKPIT':
                self.structured(json.loads(text))
            elif tag=='DETAILS' and text.startswith('{'):
                value=json.loads(text)
                if value.get('schema')==SCHEMA:
                    self.structured(dict(kind='role_trace',descriptor=value))
            elif tag in ('REFUSAL','DETAILS','INFO','RESULT'):
                self.view.notice=next(iter(text.splitlines()),'')

    @staticmethod
    def role_key(value):
        return tuple(value[k] for k in ('task_id','role','reservation_id','product_sha256'))

    def show_role(self, key, *, activate=False):
        from .pilot_cockpit_recording import role_record
        descriptor = self.role_traces.get(key)
        observed = self.consumer_events[key]
        group = 'Execution' if key[0]==self.task_id else 'History'
        if descriptor is None:
            card = Record(key[1].capitalize(), 'Proposal consumed. Bound detail will appear when the public trace is available.')
        else:
            card = role_record(key[1], descriptor, self.reader, observed)
        card.key, card.group = key, group
        index = self.view.add(card, activate=activate, replace=descriptor is not None)
        if descriptor is not None and self.detail_command:
            self.view.open(index)
            self.detail_command = None

    def structured(self, value):
        kind=value['kind']
        if kind=='prompt':
            self.pending_prompt=value
        elif kind=='review':
            self.review=value
            self.review_scroll=0
            self.review_exact=False
            self.awaiting_review=False
        elif kind=='profile_conflict':
            self.conflict=(value['selected'],value['detected'])
            self.awaiting_review=False
        elif kind=='task_started':
            self.task_id=value['task_id']
            self.view.goal=value['goal']
        elif kind=='role_trace':
            descriptor=value['descriptor']
            key=self.role_key(descriptor)
            if key not in self.role_traces:
                self.role_traces[key]=descriptor
                if key in self.consumer_events:
                    self.show_role(key)
            elif self.detail_command and key in self.consumer_events:
                self.show_role(key) if key not in self.view.index else self.view.open(self.view.index[key])
                self.detail_command=None
        elif kind=='budget':
            self.view.budget=f"Session role attempts {value['used']}/{value['maximum']}"
        elif kind=='history':
            number = value['number']
            index=self.view.add(Record(f"Task {number} · {value['status']}",
                value['goal']+'\n\nEnter opens its durable result.', command=f'result {number}',
                key=(value['task_id'],'History'), group='History'))
            if self.history_requested:
                self.view.open(index)
                self.history_requested=False
        elif kind=='station_answer_ref':
            import re
            reference = value['reference']
            if not re.fullmatch(r'review/pilot_sessions/[0-9a-f]{32}/child_evidence/preview_station_display_[0-9a-f]{64}\.json', reference['path']):
                raise ValueError('station_display_reference')
            wrapper = self.reader(reference)
            if (wrapper.get('classification') != 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
                    or wrapper.get('type') != 'builtins.dict' or wrapper['body'].get('kind') != 'answer'
                    or wrapper['body'].get('task_id') != value['task_id']):
                raise ValueError('station_display_reference')
            self.answer(wrapper['body'])
        elif kind=='answer':
            self.answer(value)

    def answer(self, value):
        from .pilot_cockpit_recording import show_json, utc
        view, task = self.view, value['task_id']
        history = 'History' if value['historical'] and task!=self.task_id else 'Execution'
        self.answer_saved = self.answer_saved or not value['historical']
        note = 'Task '+value['task_status']+' · accepted result read back'
        if value['late_failure']:
            note += '\nLater failure recorded. Open x for the receipt reference.'
        outcome = Record('Outcome',value['statement']+'\n\nUnknown\n'+
            str(value['uncertainty'] or 'Not recorded')+'\n\n'+note+
            '\nSee Evidence for the selected sources.\n\nCriterion: '+value['criterion'],
            lambda: show_json({'result':value['business'],'late_failure':value['late_failure']}),
            key=(task,'Outcome'),group=history)
        index = view.add(outcome)
        requested,self.requested_result=self.requested_result,False
        view.result(index, requested=requested)
        section = 'Evidence & boundaries' if history=='Execution' else 'History'
        def card(title, summary, exact=None, group=section):
            view.add(Record(title, summary, exact, key=(task,title), group=group), replace=True)
        root = value['root'] or {}
        card('Local Root · result', str(value['decision'] or 'Decision not observed')+
            ' · '+str(value['reason'] or 'reason unavailable')+
            '\n\nDecision recorded for this result.',lambda:show_json(root),history)
        selected = (json.loads(value['selected_sources']) or {}).get('sources', [])
        quotes = value['evidence'].splitlines()
        mapping = {item['source_ref']: os.path.basename(item['path']) for item in selected}
        visible = []
        for line in quotes:
            if len(line)>0 and line.startswith('radik:source:'):
                reference,_,quote = line.partition(' ')
                visible.append(mapping.get(reference,'Selected source')+' '+quote)
        card('Evidence','Verified source spans\n'+('\n'.join(visible) or 'See exact source bindings with x.'),
            lambda:show_json(dict(selected=selected,readback=value['evidence'])))
        memory = value['memory']
        memory_summary = '\n'.join((f"Local search · {row['candidates']} candidates" if row['operation']=='SEARCH'
            else 'Local '+row['operation'].lower()+' · '+str(row['record_id'] or 'record ID unavailable')[:26])
            for row in memory)
        origin = value['memory_origin']
        reuse = ('Eligible local memory was consumed · '+str(origin['record_id'])[:26]+'…'
                 if origin else 'Prior memory consumption is not recorded for this result.')
        card('Memory',(memory_summary or 'Local operations not observed in this session.')+
             '\n'+reuse+'\nExternal DRS · not configured',
             lambda:show_json(dict(events=memory,origin=origin)))
        t = value['temporal']
        temporal = (f"Accepted {utc(t['accepted_at'])}\nRecorded valid until {utc(t['valid_to'])}."
                    if t else 'Result validity not recorded.')
        if task == self.task_id and (task,'Local Root · intake') in view.index:
            temporal += '\nObserved order: intake before result acceptance.'
        temporal += '\n'+reuse
        card('Time in the Loop',temporal,lambda:show_json(dict(result=t,memory_origin=origin)))
        work = value['work'] or {}
        if work.get('actual_results'):
            operations = work['actual_results']
            card('Native Work',f"{len(operations)} observed operation(s) · {work['provider_calls']} provider calls · {work['effects']} effects.\n"+
                 '\n'.join(str(row.get('status',row.get('outcome','Result recorded'))) for row in operations),
                 lambda:show_json(operations),history)
        if 'growth' in value:
            growth=value['growth']
            explanations={
                'SHORT':'B was already canonical. Existing operations used its checked value.',
                'COLD':'B was raw. LocalDRS had no eligible source. The deterministic generator produced WAT and an independent 256-input oracle checked it.',
                'WARM':'B was raw. A need-based LocalDRS search returned source bytes. The current task readmitted them using all 256 trials.'}
            card('Native Work · local computation',explanations[growth['lane']]+'\n'+
                f"Actual B value {growth['b']} went into the join with retained A {growth['a']}.\n"+
                f"Workers reaped {growth['workers']}. D cells 0. The task scope is closed.",
                lambda:show_json(growth),history)
        card('Effect Firewall','Informational profile · E0 / SAVE0.\n'+
             'Effect requested by final Root: '+str(root.get('effect_requested','not recorded'))+
             '\nFirewall denial: not observed for this task.')

    def submit_review(self,confirmation='send'):
        self.view.goal=self.review['goal']
        self.send(confirmation)
        self.review=self.draft=None
        self.task_id=None
        self.answer_saved=False
        self.view.reset()
        self.view.notice=''
        self.view.add(Record('Preparing task','Checking the reviewed sources and task scope.'))
        self.view.duration=''
        self.view.budget='Last checked · '+self.view.budget.removeprefix('Last checked · ')
        self.view.open()
        self.view.follow=True
        self.view.status='Submitted · checking current inputs'

    def change(self, kind, key):
        if kind=='key' and key=='interrupt':
            os.kill(os.getpid(),signal.SIGINT)
            return
        if kind=='key' and key=='eof':
            self.close_input()
            self.prompt=None
            return
        if self.review is not None:
            if kind!='key':
                return
            if key=='esc' and self.prompt and self.prompt['field']=='confirmation':
                self.send('back')
                self.review=None
            elif key=='x':
                self.review_exact=not self.review_exact
                self.review_scroll=0
            elif key=='send' and self.prompt and self.prompt['field']=='confirmation':
                self.submit_review()
            elif key in ('up','down','pageup','pagedown'):
                self.review_scroll=max(0,self.review_scroll+dict(up=-1,down=1,pageup=-10,pagedown=10)[key])
            return
        if self.awaiting_review:
            return
        if self.draft is not None:
            draft = self.draft
            if self.conflict is not None:
                if kind=='key' and self.prompt:
                    if key=='a':
                        draft.values['profile']=self.conflict[1]
                        draft.focus=0
                        self.conflict=None
                    elif key=='e' or key=='esc':
                        draft.page,draft.focus='goal',0
                        self.conflict=None
                return
            if self.picking:
                if kind=='key':
                    self.pick(draft,key)
                return
            if kind=='key' and key in ('tab','shift_tab'):
                draft.focus=(draft.focus+(1 if key=='tab' else -1))%len(draft.fields())
            elif kind=='key' and key=='esc':
                if draft.page=='sources':
                    draft.page,draft.focus='goal',0
                else:
                    self.draft=None
            elif kind=='key' and key=='enter' and draft.active()=='continue':
                draft.page,draft.focus='sources',0
            elif kind=='key' and key=='enter' and draft.active()=='choose' and self.prompt:
                self.picking=True
                self.choice=0
                self.view.notice=''
            elif kind=='key' and key=='enter' and draft.active()=='review' and self.prompt:
                self.awaiting_review=True
                self.send(draft.payload())
            else:
                draft.edit(key,paste=kind=='paste')
            return
        if kind!='key':
            return
        if self.prompt and self.prompt['field']=='command':
            if key=='n':
                self.view.notice=''
                self.draft=Draft()
                return
            selected = self.view.records[self.view.selection] if self.view.records else None
            if key=='enter' and self.view.focus=='steps' and selected and selected.command:
                self.view.open()
                self.requested_result=True
                self.send(selected.command)
                return
            if key=='d':
                title=selected.title.split(' · ')[0].lower() if selected else ''
                if title in ('orchestrator','architect','critic') and selected.disclosure:
                    self.view.open()
                else:
                    self.detail_command=title in ('orchestrator','architect','critic')
                    self.send('details '+title if self.detail_command else 'details')
                return
            if key=='m' and (self.task_id,'Memory') in self.view.index:
                self.view.open(self.view.index[self.task_id,'Memory'])
                return
            commands = {'q':'exit','h':'history','r':'result'}
            if key in commands:
                if key=='r':self.requested_result=True
                if key=='h':self.history_requested=True
                self.send(commands[key])
                return
        self.view.key(key)

    def pick(self,draft,key):
        names = self.prompt['choices']
        if key in ('esc','enter','tab'):
            self.picking=False
            return
        if key in ('up','down') and names:
            self.choice=max(0,min(len(names)-1,self.choice+(1 if key=='down' else -1)))
        if key==' ' and names:
            name=names[self.choice]
            selected=draft.payload()['paths']
            if name in selected:
                selected.remove(name)
            elif len(selected)<4:
                selected.append(name)
            else:
                self.view.notice='Select up to four files.'
                return
            draft.values['paths']='\n'.join(selected)
            draft.positions['paths']=len(draft.values['paths'])
            self.view.notice=''

    def screen(self, columns, rows):
        if not self.draft and not self.review:
            screen=self.view.render(columns,rows)
            if self.prompt and self.prompt['field']=='command':
                screen[-2]=clip((screen[-2]+'   ' if screen[-2] else '')+
                    'n New task   h History   r Result   d Details   q Exit',columns-1)
            return screen
        head=['RADIK  /  Live  /  '+self.view.status, 'New task', '']
        if self.review is not None:
            r=self.review
            parts=[r['goal'],'','Criterion: '+r['criterion'],'Profile: '+r['profile']]
            if r['candidate'] is not None:
                parts+=['Statement to verify:',r['candidate']]
            for source in r['sources']:
                parts+=['',os.path.basename(source['path'])]
                if self.review_exact:
                    parts+=['SHA-256 '+source['sha256'],source['path']]
                parts+=[source['text']]
            body=list(lines('\n'.join(parts),columns-1))
            self.review_scroll=min(self.review_scroll,max(0,len(body)-(rows-len(head)-2)))
            return frame(head+['Review what will be shared'],body[self.review_scroll:],
                         'Confirm only when the selected text, task and criterion are right.',
                         ('↑↓ Scroll   x File details   Esc Edit   Ctrl+S Send' if self.prompt is not None
                          else '↑↓ Scroll'),rows)
        draft=self.draft
        if self.conflict is not None:
            selected,detected=self.conflict
            body=[f'You selected {selected.capitalize()}. The question reads as {detected.capitalize()}.',
                  'No task or model attempt was sent. Your text and files are kept.','',
                  'a  Accept '+detected.capitalize()+' and return to review',
                  'e  Edit the question']
            return frame(head+['Choose a task profile'],body,'','a Accept detected profile   e Edit question',rows)
        if self.picking:
            names = self.prompt['choices']
            selected = draft.payload()['paths']
            room=max(1,rows-len(head)-4)
            offset=max(0,self.choice-room+1)
            body = [clip(('› ' if self.choice==i else '  ')+
                         ('[x] ' if name in selected else '[ ] ')+inert(name),columns-1)
                    for i,name in enumerate(names) if offset<=i<offset+room]
            body = body or ['No files offered. You can enter an approved path in the previous screen.']
            return frame(head+['Choose material · '+str(len(selected))+'/4 selected'],body,self.view.notice,
                         '↑↓ Select   Space Toggle   Enter Done   Esc Back',rows)
        head[1]='New task  /  '+('1. Write the task below' if draft.page=='goal' else '2. Criterion and sources')
        body=[]
        if draft.page=='goal':
            body.append('Type or paste a question. Then Tab to Continue to attach sources.')
        elif self.prompt:
            body.extend(lines('Source folder: '+self.prompt['source_root'],columns-1))
        labels=dict(goal='Task',profile='Profile (← →)',criterion='Criterion',
                    paths='Selected files (one path per line)',candidate='Statement to verify')
        for name in draft.fields():
            icon='> ' if draft.active()==name else '  '
            if name in ('continue','review','choose'):
                labels_for_buttons={'continue':'[ Continue ]','choose':'[ Choose files by name ]',
                    'review':'[ Review selected texts ]'}
                body.append(icon+labels_for_buttons[name])
            else:
                body.append(icon+labels[name])
                material=draft.display(name,columns-5)
                limit=max(3,rows-11) if name=='goal' else 3
                cursor=next((i for i,row in enumerate(material) if '▏' in row),0)
                body.extend('    '+row for row in material[max(0,cursor-limit+1):][:limit])
        return frame(head,body,self.view.notice,'Tab / Shift+Tab  Focus   Enter  Edit or open   Esc  Back',rows)

    def interact(self):
        keyboard=Keyboard()
        try:
            with terminal() as fd:
                previous=None
                while not self.done.is_set():
                    while True:
                        try:event=self.events.get_nowait()
                        except Empty:break
                        self.received(event)
                    size=os.get_terminal_size(fd)
                    screen=self.screen(size.columns,size.lines)
                    if screen!=previous:
                        draw(screen,size.columns)
                        previous=screen
                    for kind,key in keyboard.read(fd,0.10):
                        self.change(kind,key)
        except Exception as error:
            self.error=type(error).__name__
            self.close_input()
