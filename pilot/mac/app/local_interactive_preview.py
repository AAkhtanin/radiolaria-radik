"""Finite owner input over the existing ordinary task/Root/Work pipeline.

Documents remain evidence. Imported identity binds path and exact approved bytes;
TaskStore readers recheck the owned snapshot at every existing use boundary.
"""
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

from config import stage08_profile, stage08_regular
from .contracts import canonical, digest, require
from .task_spec import TaskSpec, TASK_VERSION, classify_intent
from .pilot_terminal_view import (result_text, original_carrier_ref, checked_original_bytes, SCHEMA as TRACE_SCHEMA)

PROFILE = 'LOCAL_INTERACTIVE_PREVIEW_V01'
DEFAULT_CRITERION = 'Answer from the selected documents only; distinguish supported facts, differences, and unknown information.'


class InputRefusal(ValueError):
    """A pre-dispatch input error only; native/provider errors never enter here."""


class EndInput(Exception):
    pass


def input_require(ok, code):
    if not ok:
        raise InputRefusal(code)


def chunks(text, maximum=4096):
    part, size = [], 0
    for char in text:
        length = len(char.encode('utf-8'))
        if size + length > maximum:
            yield ''.join(part)
            part, size = [], 0
        part.append(char);size += length
    if part:
        yield ''.join(part)


def document_bytes(project, source_root, name):
    """Read only an explicitly selected regular UTF8 file under the admitted root."""
    input_require(type(name) is str and name and '\x00' not in name and '\\' not in name,
        'preview_source_path')
    stage08_profile.require_eligible(project)
    require(source_root == 'workspace/local_preview_materials', 'preview_admitted_source_root')
    if len(name) >= 2 and name[0] == name[-1] and name[0] in (chr(34), chr(39)):
        name = name[1:-1]
    path = Path(name).expanduser()
    path = path if path.is_absolute() else Path(project) / source_root / path
    input_require('..' not in path.parts and path.is_relative_to(Path(project) / source_root),
        'preview_source_outside_approved_root')
    denied = {'.git', '.aws', '.ssh', '.codex', 'private', '.private', 'state_private',
        'local_operator_private', 'arena', 'credentials.json', 'tokens.json', 'auth.json', '.env'}
    input_require(not any(x.lower() in denied for x in path.parts), 'preview_private_source_refused')
    root = Path(project)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        parts = path.relative_to(root).parts
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd);fd = child
        leaf = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(leaf, 'rb') as stream:
            before = os.fstat(stream.fileno())
            input_require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                'preview_source_regular_single_link')
            raw = stream.read(16385)
            after = os.fstat(stream.fileno())
            named = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        input_require(stamp(before) == stamp(after) == stamp(named), 'preview_source_changed_during_read')
    except OSError as error:
        raise InputRefusal('preview_source_unavailable_or_symlink') from error
    finally:
        os.close(fd)
    input_require(0 < len(raw) <= 16384 and b'\0' not in raw, 'preview_source_limit_16384_utf8_bytes')
    try:raw.decode('utf-8', errors='strict')
    except UnicodeError as error:raise InputRefusal('preview_source_invalid_utf8') from error
    return str(path), raw


class PreviewSession:
    def __init__(self, *, project, client, operation, scope, emit, store, run_task, controllers):
        context = stage08_profile.current(project)
        require(context is not None and context.owner_admission == scope
            and stage08_regular.is_preview(scope)
            and operation['owner_operation_id'] == scope['owner_operation_id'], 'preview_live_context')
        self.project, self.client, self.operation = Path(project), client, operation
        self.scope, self.emit, self.store = scope, emit, store
        self.run_task, self.controllers = run_task, controllers
        self.input_scope = stage08_regular.validate_input_scope(scope, stage08_regular.identity(scope),
            lambda ref: stage08_profile.reference(self.project, ref))
        self.ordinal, self.closed, self.open_action = 0, False, None
        self.initial_count = len(client.budget.snapshot()['attempts'])
        self.submissions, self.submission_refs, self.result_refs = {}, {}, []
        self.workspace = self.project / scope['workspace']
        require(not self.workspace.exists() and not self.workspace.is_symlink(), 'preview_fresh_workspace')
        self.workspace.mkdir(mode=0o700)

    def message(self, kind, text, *, task_id=None, role=None):
        text = str(text)
        value = dict(kind='PREVIEW_MESSAGE', phase='SETUP', interaction_profile=PROFILE,
            message_type=kind, text=text if len(text.encode('utf-8')) <= 4096 else '',
            task_id=task_id, role=role)
        if len(text.encode('utf-8')) > 4096:
            value['readback_ref'] = self.emit('preview_display', dict(
                schema='radik.local_preview.display.v01', message_type=kind,
                text=text, task_id=task_id, role=role))
        self.emit(value)

    def ui(self, state, *, action=None, input_kind=None):
        self.emit(dict(kind='INTERACTIVE_STATE', phase='FINALIZATION' if state == 'CLOSING' else 'SETUP',
            interaction_profile=PROFILE, state=state, input_ordinal=self.ordinal,
            owner_operation_id=self.operation['owner_operation_id'], run_id=self.scope['run_id'],
            action=action, input_kind=input_kind))

    def finish(self):
        require(self.open_action is not None, 'preview_input_step_open')
        self.ui('COMMAND_FINISHED', action=self.open_action)
        if self.open_action == 'exit':
            self.ui('CLOSING');self.closed = True
        self.open_action = None;self.ordinal += 1

    def read(self, prompt, *, action='input', defer=False, command=False):
        require(self.open_action is None and not self.closed, 'preview_input_step_order')
        self.message('PROMPT', prompt)
        self.ui('READY')
        raw = sys.stdin.buffer.readline(16386)
        self.ui('INPUT_RECEIVED', input_kind='LINE' if raw else 'EOF')
        if not raw:
            chosen = 'exit'
        else:
            try:text = raw.decode('utf-8', errors='strict').rstrip('\r\n')
            except UnicodeError:
                text = None
            chosen = action
            if action == 'submit' and (text is None or text.strip().lower() not in ('yes','да')):
                chosen = 'input'
            if command and text is not None:
                verb = text.strip().partition(' ')[0].lower()
                if verb in ('exit', 'quit', 'выход'):chosen = 'exit'
                elif verb in ('help', 'history', 'result', 'details', 'memory'):chosen = verb;defer = True
        self.open_action = chosen
        self.ui('COMMAND_STARTED', action=chosen)
        if chosen == 'exit':
            self.finish();raise EndInput()
        if len(raw) > 16384:
            while raw and not raw.endswith(b'\n'):raw = sys.stdin.buffer.readline(16386)
            self.finish();raise InputRefusal('preview_input_line_too_long')
        if text is None:
            self.finish();raise InputRefusal('preview_input_invalid_utf8')
        if not defer:self.finish()
        return text

    def multiline(self, title, maximum):
        rows, size, overflow = [], 0, False
        self.message('INFO', title + '\nPaste text; finish with .end on a separate line and press Enter (also after pasting). Limit: '+str(maximum)+' UTF-8 bytes.')
        while True:
            line = self.read('Text (.end to finish):')
            if line == '.end':break
            size += len(line.encode('utf-8')) + (1 if rows else 0)
            if size > maximum:overflow = True
            if not overflow:rows.append(line)
        input_require(not overflow, 'preview_multiline_size_limit')
        value = '\n'.join(rows)
        input_require(bool(value.strip()) and '\0' not in value, 'preview_nonempty_text_required')
        return value

    def progress(self, event):
        stage = event.get('stage');role = event.get('role');task = event.get('task_id')
        messages = {'DYNAMIC_INTAKE_ROOT_ACCEPTED':'Local Root accepted task intake.',
            'PRE_ARCHITECT_BSEP':'Source and BSEP checks passed before Architect.',
            'DYNAMIC_NATIVE_REVIEW_START':'Checking the declared nested Work.',
            'DYNAMIC_NATIVE_WORK_START':'Genuine native Work started.',
            'DYNAMIC_NATIVE_WORK_RETURN':'Native Work returned; current checks are running.',
            'DYNAMIC_RESULT_ACCEPTED':'Local Root accepted the task result.',
            'DYNAMIC_MEMORY_WRITEBACK':'Local memory writeback confirmed by exact readback.',
            'DYNAMIC_WARM_COMPLETE':'Eligible memory was actually consumed; no new model calls.'}
        if stage == 'DYNAMIC_ROLE_CONSUMED':
            self.message('ROLE', str(role)+': validated product consumed by the current application handler.', task_id=task, role=role)
        elif stage in messages:self.message('MEMORY' if 'MEMORY' in stage or 'WARM' in stage else 'INFO', messages[stage], task_id=task)

    def source_bindings(self, task_id):
        held = self.submissions.get(task_id)
        receipt = None if held is None else json.loads(held)
        if receipt is not None:
            wrapper = stage08_profile.reference(self.project, json.loads(self.submission_refs[task_id]))
            require(set(wrapper) == {'classification', 'type', 'body'}
                and wrapper.get('classification') == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
                and wrapper['type'] == 'builtins.dict' and canonical(wrapper.get('body')) == held, 'preview_submission_witness_changed')
        require(receipt is not None and receipt['spec_sha256'] == digest(self.store.spec(task_id).plain()),
            'preview_submitted_task_binding')
        return tuple(dict(source_ref=x['source_ref'], sha256=x['sha256']) for x in receipt['sources'])

    def check_sources(self, task_id, sources):
        expected = {x['source_ref']:x['sha256'] for x in self.source_bindings(task_id)}
        require(len(sources) == len(expected) and all(x['source_ref'] in expected
            and x['sha256'] == expected[x['source_ref']] == digest(x['text'].encode('utf-8')) for x in sources),
            'preview_submitted_source_bytes_changed')

    def new_task(self):
        goal = self.multiline('New informational task', 2048)
        profile = classify_intent(goal)
        while profile is None:
            value = self.read('Select the task type: compare / explain / verify').strip().lower()
            if value in ('compare','explain','verify'):profile = value
            else:self.message('REFUSAL','Only compare, explain and verify are supported; no model call has been made.')
        source_rows = []
        self.message('INFO','Select 1–4 UTF-8 files from '+str(self.project/self.input_scope['source_root'])+
            '. Each file must be at most 16384 bytes. Paths may be relative to this folder.')
        while True:
            name = self.read('File path (.end to finish the list):').strip()
            if name == '.end':break
            input_require(len(source_rows) < 4, 'preview_maximum_four_sources')
            path, raw = document_bytes(self.project, self.input_scope['source_root'], name)
            input_require(all(r['path'] != path for r in source_rows), 'preview_duplicate_source')
            source_rows.append(dict(path=path, raw=raw, sha256=digest(raw)))
        input_require(bool(source_rows), 'preview_at_least_one_document')
        self.message('INFO', 'This is the task criterion, not consent to send. Enter keeps the displayed default. A separate yes confirmation follows. For a literal yes/no criterion use text: yes or text: no.')
        while True:
            criterion = self.read('CRITERION — Enter: '+DEFAULT_CRITERION+'; or your own text:').strip()
            if criterion.lower() in ('yes', 'no', 'да', 'нет'):
                self.message('INFO', 'This is not the send confirmation. Press Enter for the default, enter a criterion, or use text: '+criterion+' for literal text.')
                continue
            criterion = criterion[6:] if criterion.startswith('text: ') else criterion or DEFAULT_CRITERION
            break
        input_require(len(criterion.encode('utf-8')) <= 2048 and '\0' not in criterion, 'preview_criterion_limit')
        candidate = self.multiline('Proposed answer to verify',4096) if profile == 'verify' else None
        self.message('INFO','Profile: '+profile+'\nTask:\n'+goal+'\nCriterion:\n'+criterion)
        if candidate is not None:self.message('INFO','Statement to verify:\n'+candidate)
        for row in source_rows:
            self.message('SOURCE', row['path']+'\n'+str(len(row['raw']))+' bytes; SHA-256 '+row['sha256']+
                '\nThis exact source text will be sent to the model (terminal controls are displayed literally):\n'+row['raw'].decode('utf-8'))
        answer = self.read('Send these selected texts to the model and run this task? yes / no', action='submit', defer=True)
        if answer.strip().lower() not in ('yes','да'):
            self.message('INFO','Submission cancelled before creating a task or model attempt.');self.finish();return
        input_require(len(self.store.state['tasks']) < 64, 'preview_task_store_capacity')
        for row in source_rows:
            current_path, current = document_bytes(self.project,self.input_scope['source_root'],row['path'])
            input_require(current_path == row['path'] and current == row['raw'], 'preview_selected_document_changed_before_submit')
            row['logical_key'] = 'radik:preview-import:v01:'+canonical(dict(path=row['path'],sha256=row['sha256'])).decode('utf-8')
            row['source_ref'] = 'radik:source:'+digest(row['logical_key'].encode('utf-8'))[:32]
        input_require(len(self.store.state['sources']) + sum(row['source_ref'] not in self.store.state['sources'] for row in source_rows) <= 64,
            'preview_source_store_capacity')
        for row in source_rows:
            if row['source_ref'] in self.store.state['sources']:
                existing = self.store.state['sources'][row['source_ref']]
                filename = row['source_ref'].split(':')[-1]+'.txt'
                require(existing['filename'] == filename and stage08_profile.read(self.project,
                    'workspace/owner_documents/input/'+filename) == row['raw'],
                    'preview_existing_snapshot_changed')
                source = row['source_ref']
            else:
                source = self.store.register_source(row['logical_key'],Path(row['path']).name,row['raw'])
            require(source == row['source_ref'], 'preview_import_identity')
        task = self.store.create(goal=goal,source_ids=tuple(r['source_ref'] for r in source_rows),profile=profile,
            criterion=criterion, supplied_candidate=candidate, topic='local_informational',
            predecessor_task_id=self.store.state['selected_task_id'])
        receipt = dict(schema='radik.local_preview.submission.v01', task_id=task,
            owner_operation_id=self.operation['owner_operation_id'], input_scope_ref=self.scope['input_scope_ref'],
            spec_sha256=digest(self.store.spec(task).plain()),sources=[{k:r[k]for k in ('path','sha256','source_ref')}for r in source_rows],
            source_mode='EXACT_SELECTED_SNAPSHOT_NOT_LIVE_ORIGINAL_FILE',explicit_submission=True,
            prepare_continuation=False,E_allowed=False,SAVE_allowed=False)
        self.submissions[task] = canonical(receipt)
        self.submission_refs[task] = canonical(self.emit('preview_submission', receipt))
        span, primary = 'preview_task_'+task.split(':')[1], None
        self.emit(dict(kind='PHASE_ENTER', phase='NATIVE', span_id=span, native=True))
        try:
            outcome = self.run_task(task,prepare_continuation=False)
        except BaseException as error:
            primary = error
            raise
        finally:
            try:self.emit(dict(kind='PHASE_EXIT', phase='NATIVE', span_id=span, native=True))
            except BaseException as closing_error:
                if primary is None:raise
                from .stage04_diagnostics import record_secondary
                record_secondary(primary,closing_error,phase='TASK_ROUND_CLOSE',step='INTERACTIVE_TASK')
        require(getattr(outcome,'status',None) != 'EXHAUSTED', 'preview_task_exhausted')
        accepted = self.store.result(task)
        require(accepted is not None and accepted['task_id'] == task, 'preview_durable_result_required')
        self.result_refs.append(self.emit('preview_task_result',dict(task_id=task,submission=receipt,accepted_result=accepted)))
        self.message('RESULT','Accepted result saved:\n'+result_text(accepted),task_id=task)
        after = self.client.budget.snapshot()
        self.message('INFO','Role attempts in this session: '+str(len(after['attempts'])-self.initial_count)+' of 9. E and SAVE are unavailable.')
        self.finish()

    def check_route_budget(self, required_attempts):
        """A genuine eligible memory hit needs zero; a miss still needs all three."""
        require(type(required_attempts) is int and required_attempts in (0, 3), 'preview_route_budget_shape')
        before = self.client.budget.snapshot()
        used = len(before['attempts']) - self.initial_count
        status = self.client.budget.scope_status()
        input_require(used + required_attempts <= self.scope['max_model_attempts']
            and required_attempts <= status['remaining_attempts'], 'preview_insufficient_route_budget')

    def selection(self, argument):
        if not argument:return self.store.state['selected_task_id']
        input_require(argument.isdigit() and 1 <= int(argument) <= len(self.store.state['queue']), 'preview_history_number')
        return self.store.state['queue'][int(argument)-1]

    def details(self, task, role=None):
        controller = self.controllers.get(task)
        if controller is None:
            self.message('DETAILS','Historical result: a live role trace is not observed in this session. No controller or permission is restored. Use result to read the preserved result.');return
        found=False
        for event in controller.events:
            if event.get('stage') != 'DYNAMIC_SEMANTIC_ROLE' or role is not None and event['role']!=role:continue
            found=True;observation=event['observation'];attempt=observation['reservation_id']
            require(re.fullmatch('radik-call:[0-9a-f]{32}',attempt), 'preview_transport_attempt_reference')
            name=self.client.observation_directory+'/result_'+attempt.split(':')[1]+'.json'
            transport_ref=original_carrier_ref(self.client._evidence_refs,name)
            read=lambda path:stage08_profile.read(self.project,path)
            raw=checked_original_bytes(self.client._evidence_refs,transport_ref,read);value=json.loads(raw)
            require(value['schema']=='radik.direct_plan_role_observation.v01'
                and value['reservation_id']==attempt and value['context_sha256']==observation['context_sha256']
                and value['proposal_observation']==observation and value['role']==event['role'],
                'preview_actual_transport_details_binding')
            consumed=[row for row in controller.events if row.get('stage')=='DYNAMIC_ROLE_CONSUMED'
                and row.get('role')==event['role']and row.get('task_id')==task
                and row.get('reservation_id')==attempt and row.get('product_sha256')==event['product_sha256']]
            require(len(consumed)<=1,'preview_trace_duplicate_consumer')
            consumer=None if not consumed else {key:consumed[0][key]for key in
                ('stage','role','task_id','reservation_id','product_sha256')}
            public_ref=original_carrier_ref(self.client._evidence_refs,value['public_output_ref']['path'])
            require(public_ref==value['public_output_ref'],'preview_trace_original_public_reference')
            checked_original_bytes(self.client._evidence_refs,public_ref,read)
            descriptor=dict(schema=TRACE_SCHEMA,task_id=task,role=event['role'],reservation_id=attempt,
                context_sha256=observation['context_sha256'],product_sha256=event['product_sha256'],
                observation_sha256=digest(observation),
                transport_ref=transport_ref,
                public_output_ref=public_ref,consumer=consumer)
            self.message('DETAILS',canonical(descriptor).decode('utf-8'),task_id=task,role=event['role'])
        if not found:self.message('DETAILS','Selected role trace: not observed.',task_id=task,role=role)

    def run(self):
        self.message('HELP','Local preview: task — a new multiline task; history; result [number]; details [number] [role]; memory; help; exit.\n'+
            'Scope: up to 9 role attempts per session; a cold answer usually uses up to 3. E, SAVE and source updates are unavailable.\n'+
            'Source snapshots used: '+str(len(self.store.state['sources']))+' of 64. Copy a new local file into '+str(self.project/self.input_scope['source_root'])+'.')
        try:
            while not self.closed:
                try:
                    line = self.read('Command (task / history / result / details / memory / help / exit):',command=True)
                    command,_,argument = line.strip().partition(' ')
                    if command in ('task','задача'):self.new_task()
                    elif command == 'help':
                        self.message('HELP','task → text until .end → 1–4 paths until .end → criterion → explicit yes. details [task number] [orchestrator|architect|critic] selects a trace. No internal IDs or JSON are required.');self.finish()
                    elif command == 'history':
                        for i,task in enumerate(self.store.state['queue'],1):
                            row=self.store.state['tasks'][task]
                            self.message('INFO',str(i)+'. '+row['status']+' — '+row['draft']['goal'])
                        self.finish()
                    elif command in ('result','details','memory'):
                        parts=argument.split()
                        chosen_role=None
                        if command=='details'and parts and parts[-1]in('orchestrator','architect','critic'):chosen_role=parts.pop()
                        input_require(len(parts)<=1,'preview_history_number')
                        task=self.selection(parts[0]if parts else'');input_require(task in self.store.state['tasks'],'preview_no_selected_result')
                        if command=='result':
                            result=self.store.result(task);self.message('RESULT','No accepted result is available.'if result is None else 'Stored historical result (not new permission):\n'+result_text(result),task_id=task)
                        elif command=='details':self.details(task,chosen_role)
                        else:
                            controller=self.controllers.get(task)
                            events=[]if controller is None else controller.memory.events
                            self.message('MEMORY','Recorded memory events from the current controller:\n'+json.dumps(events,ensure_ascii=False,indent=2)+'\nViewing history does not establish live memory consumption.',task_id=task)
                        self.finish()
                    else:self.message('REFUSAL','Unknown or unsupported command. E / SAVE / update are unavailable in this preview.')
                except InputRefusal as error:
                    self.message('REFUSAL',str(error)+'. No model request was sent for this input. Check the selected files and input, then try the corrected command.')
                    if self.open_action is not None:self.finish()
        except EndInput:
            self.emit('preview_session_return',dict(schema='radik.local_preview.session_result.v01',status='CLOSED',
                results=self.result_refs,automatic_retry=False,E_calls=0,SAVE_calls=0))
            return 0
        except BaseException as error:
            self.client._runtime_primary_error = error
            raise
