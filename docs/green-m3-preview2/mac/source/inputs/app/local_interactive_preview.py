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
PRIVATE_NAMES = frozenset({'.git', '.aws', '.ssh', '.codex', 'private', '.private', 'state_private',
    'local_operator_private', 'arena', 'credentials.json', 'tokens.json', 'auth.json', '.env'})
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
    parts = path.parts
    # The system's canonical temporary-directory prefix is not private task data.
    # The admitted source root and all components below that prefix are still checked.
    if parts[:3] == ('/', 'private', 'tmp'):
        parts = parts[3:]
    input_require(not any(x.lower() in PRIVATE_NAMES for x in parts), 'preview_private_source_refused')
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


def material_choices(project, source_root):
    """Offer names only. Selected bytes still pass document_bytes at review and submit."""
    require(source_root == 'workspace/local_preview_materials', 'preview_admitted_source_root')
    fd = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in Path(source_root).parts:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        names = []
        with os.scandir(fd) as entries:
            for entry in entries:
                name = entry.name
                if (name.startswith('.') or name.lower() in PRIVATE_NAMES or
                        not name.isprintable() or '\\' in name):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= 16384:
                        names.append(name)
                except FileNotFoundError:
                    continue
                if len(names) == 64:
                    break
        return sorted(names, key=str.casefold)
    except OSError:
        return []
    finally:
        os.close(fd)


class PreviewSession:
    def __init__(self, *, project, client, operation, scope, emit, store, run_task, controllers, cockpit=False):
        context = stage08_profile.current(project)
        require(context is not None and context.owner_admission == scope
            and stage08_regular.is_preview(scope)
            and operation['owner_operation_id'] == scope['owner_operation_id'], 'preview_live_context')
        self.project, self.client, self.operation = Path(project), client, operation
        self.scope, self.emit, self.store = scope, emit, store
        self.run_task, self.controllers = run_task, controllers
        self.station_claim = None
        self.file_predecessors = {}
        self.input_scope = stage08_regular.validate_input_scope(scope, stage08_regular.identity(scope),
            lambda ref: stage08_profile.reference(self.project, ref))
        self.cockpit = cockpit
        self.ordinal, self.closed, self.open_action = 0, False, None
        self.initial_count = len(client.budget.snapshot()['attempts'])
        self.submissions, self.submission_refs, self.result_refs = {}, {}, []
        self.role_cards = {}
        self.workspace = self.project / scope['workspace']
        require(not self.workspace.exists() and not self.workspace.is_symlink(), 'preview_fresh_workspace')
        self.workspace.mkdir(mode=0o700)
        self.growth_epoch = time.monotonic()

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

    def cockpit_message(self, kind, **fields):
        self.message('COCKPIT', canonical(dict(kind=kind, **fields)).decode('utf-8'))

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
            if action == 'submit' and (text is None or text.strip().lower() not in ('yes','\N{CYRILLIC SMALL LETTER DE}\N{CYRILLIC SMALL LETTER A}')):
                chosen = 'input'
            if command and text is not None:
                verb = text.strip().partition(' ')[0].lower()
                if verb in ('exit', 'quit', '\N{CYRILLIC SMALL LETTER VE}\N{CYRILLIC SMALL LETTER YERU}\N{CYRILLIC SMALL LETTER HA}\N{CYRILLIC SMALL LETTER O}\N{CYRILLIC SMALL LETTER DE}'):chosen = 'exit'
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
            if self.cockpit:
                controller = self.controllers.get(task)
                try:
                    row = next(row for row in reversed(controller.events)
                        if row.get('stage') == 'DYNAMIC_SEMANTIC_ROLE' and
                        row['observation']['reservation_id'] == event['reservation_id'])
                    consumer = {k:event[k] for k in
                        ('stage','role','task_id','reservation_id','product_sha256')}
                    card = self.role_descriptor(task, row, consumer)
                except (AttributeError, StopIteration, ValueError, KeyError, TypeError):
                    # The durable task is independent of the optional presentation.
                    pass
                else:
                    self.role_cards.setdefault(task,{})[role] = card
                    self.cockpit_message('role_trace', descriptor=card)
            else:
                self.message('ROLE', str(role)+': validated product consumed by the current application handler.', task_id=task, role=role)
        elif not self.cockpit and stage in messages:
            self.message('MEMORY' if 'MEMORY' in stage or 'WARM' in stage else 'INFO', messages[stage], task_id=task)

    def role_descriptor(self, task, event, consumer):
        observation = event['observation']
        attempt = observation['reservation_id']
        require(re.fullmatch(r'radik-call:[0-9a-f]{32}',attempt), 'preview_transport_attempt_reference')
        folder = self.client.observation_directory
        suffix = attempt.split(':')[1]+'.json'
        return dict(schema=TRACE_SCHEMA,task_id=task,role=event['role'],reservation_id=attempt,
            context_sha256=observation['context_sha256'],product_sha256=event['product_sha256'],
            observation_sha256=digest(observation),
            transport_ref=original_carrier_ref(self.client._evidence_refs,folder+'/result_'+suffix),
            public_output_ref=original_carrier_ref(self.client._evidence_refs,folder+'/public_output_'+suffix),
            consumer=consumer)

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
            if criterion.lower() in ('yes', 'no', '\N{CYRILLIC SMALL LETTER DE}\N{CYRILLIC SMALL LETTER A}', '\N{CYRILLIC SMALL LETTER EN}\N{CYRILLIC SMALL LETTER IE}\N{CYRILLIC SMALL LETTER TE}'):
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
        if answer.strip().lower() not in ('yes','\N{CYRILLIC SMALL LETTER DE}\N{CYRILLIC SMALL LETTER A}'):
            self.message('INFO','Submission cancelled before creating a task or model attempt.');self.finish();return
        self.submit(goal, profile, source_rows, criterion, candidate)

    def cockpit_task(self, draft):
        from config import pilot_genesis as g
        from . import pilot_station_queue as queue
        request = None
        shift_grant = None
        if type(draft) is dict and set(draft) in ({'station_request'}, {'station_request','shift_grant'}):
            shift_grant=draft.get('shift_grant')
            from .pilot_station_evidence import CONNECTED_FORM
            with queue.opened(self.project) as connection:
                request = queue.get(connection, draft['station_request'])
                if shift_grant is not None:
                    from .station_shift_grant import current
                    current(connection,self.project,shift_grant,identity=request['identity'])
                input_require(not connection.execute('SELECT 1 FROM claims WHERE identity=?',
                    (request['identity'],)).fetchone(), 'station_request_already_recorded')
            path = self.input_scope['source_root']+'/station-'+request['identity']+'.txt'
            try:
                g.exclusive(self.project, path, request['raw'])
            except FileExistsError:
                input_require(g.read(self.project, path, cap=16384) == request['raw'], 'station_capture_changed')
            draft = dict(goal=request['question'], profile=CONNECTED_FORM, criterion=queue.CRITERION,
                paths=[str(self.project/path)], candidate=None)
        fields={'goal', 'profile', 'criterion', 'paths', 'candidate'}
        input_require(type(draft) is dict and set(draft) in (fields,fields|{'revision_of'}),'cockpit_draft_fields')
        revision_of=draft.get('revision_of')
        if 'revision_of' in draft:
            input_require(isinstance(revision_of,str) and re.fullmatch(r'green-file-result:[0-9a-f]{64}',revision_of),
                          'green_file_revision_identity')
        goal, profile, criterion, paths, candidate = (
            draft[key] for key in ('goal', 'profile', 'criterion', 'paths', 'candidate'))
        for value, limit in ((goal, 2048), (criterion, 2048)):
            input_require(type(value) is str and bool(value.strip())
                and '\0' not in value and '\r' not in value and len(value.encode('utf-8')) <= limit,
                'cockpit_task_or_criterion_utf8_limit')
        classified = classify_intent(goal)
        from . import wallet_model
        if self.project.name=='wallet-bank' and goal==wallet_model.BANK_GOAL:
            participant, marker=wallet_model.load_scope(self.project,g.read,json.loads)
            wallet_model.checked_scope(marker,canonical,json.loads,participant)
            input_require(marker['goal']==goal and marker['criterion']==criterion and profile=='explain'
                          and candidate is None,'wallet_bank_explanation_scope')
            classified='explain'
        from . import green_quote
        quote_scope=None
        if goal==green_quote.GOAL and self.project.name=='customer':
            quote_scope=json.loads(stage08_profile.read(self.project,green_quote.SCOPE))
            input_require(profile=='compare' and criterion==green_quote.CRITERION
                and candidate is None and revision_of is None,'green_quote_exact_entry')
            classified='compare'
        from . import pilot_growth_evidence as growth, pilot_station_evidence as station
        input_require(profile in ('compare', 'explain', 'verify') or
            profile==growth.FORM and growth.approved(self.project) or
            (profile==station.FORM or profile==station.CONNECTED_FORM and request is not None)
                and station.approved(self.project,connected=profile==station.CONNECTED_FORM), 'cockpit_profile_matches_task_intent')
        from . import home_routing
        check_intent=(profile=='explain' and classified=='verify' and
                      criterion.startswith(home_routing.CRITERION+' Source ') and
                      home_routing.intent(goal) in ('lookup','clarify'))
        if profile not in (growth.FORM, station.FORM, station.CONNECTED_FORM) and classified is not None and classified != profile and not check_intent:
            self.cockpit_message('profile_conflict', selected=profile, detected=classified)
            return
        if profile == 'verify':
            input_require(type(candidate) is str and bool(candidate.strip())
                and '\0' not in candidate and '\r' not in candidate
                and len(candidate.encode('utf-8')) <= 4096, 'cockpit_verify_statement_required')
        else:
            input_require(candidate is None, 'cockpit_unexpected_verify_statement')
        input_require(type(paths) is list and 1 <= len(paths) <= 4, 'cockpit_select_one_to_four_sources')
        rows = []
        for name in paths:
            path, raw = document_bytes(self.project, self.input_scope['source_root'], name)
            input_require(all(row['path'] != path for row in rows), 'preview_duplicate_source')
            rows.append(dict(path=path, raw=raw, sha256=digest(raw)))
        if check_intent and not home_routing.lookup_profile(goal,criterion,rows):
            self.cockpit_message('profile_conflict',selected=profile,detected=classified)
            return
        from . import bank_tariff_case
        if bank_tariff_case.admitted(self.project):
            bank_tariff_case.check_draft(self.project,goal,profile,criterion,[r['raw'] for r in rows])
            self.check_route_budget(2)
        if self.project.name in wallet_model.PARTICIPANTS:
            wallet_model.verify_ingress(self.project,draft,
                [(row['path'],row['sha256'],row['raw']) for row in rows],canonical,json.loads,g.read)
        if quote_scope is not None:
            from .green_file_case import matches_input
            green_quote.verify_scope(quote_scope,[r['raw'].decode() for r in rows],participant=self.project.name)
            input_require(matches_input(self.project,rows),'green_quote_profile_unadmitted')
        if profile==growth.FORM:
            try:
                from .pilot_growth import parse_material
                parse_material(rows)
            except (ValueError, KeyError, TypeError) as error:
                raise InputRefusal('local_growth_unsupported_need_or_material') from error
        if profile in (station.FORM, station.CONNECTED_FORM):
            try:
                station.parse_capture(rows)
            except (ValueError, KeyError, TypeError) as error:
                raise InputRefusal('station_invalid_window') from error
        review = dict(goal=goal, profile=profile, criterion=criterion, candidate=candidate,
            sources=[dict(path=row['path'], sha256=row['sha256'], text=row['raw'].decode('utf-8'))
                for row in rows], ordinal=self.ordinal, operation=self.operation['owner_operation_id'])
        prior_task=None
        if revision_of is not None:
            from .green_file_case import match_revision
            prior_task=match_revision(self,rows,goal,profile,criterion,revision_of)
            review['revision_of']=revision_of
        review_id = digest(review)
        self.cockpit_message('review', review_id=review_id, **review)
        answer = self.cockpit_read('confirmation', review_id=review_id)
        if answer == 'back':
            self.message('INFO', 'Review cancelled before creating a task or model attempt.')
            self.finish()
            return
        request_id = None
        if request is not None:
            self.check_route_budget(3 if shift_grant is not None else 1)
            request_id = request['identity']
            with queue.opened(self.project) as connection:
                current = queue.get(connection, request_id)
                input_require(current == request and rows[0]['raw'] == request['raw'], 'station_capture_changed')
                claimed = queue.claim(connection, request_id, self.operation['owner_operation_id'])
                input_require(claimed is not None, 'station_request_already_recorded')
            self.station_claim = (request_id, claimed)
            self.shift_grant = shift_grant
        try:
            from . import field_owner_advice
            from . import home_owner_work
            with home_owner_work.entering(self.project,answer,review_id,self.operation['owner_operation_id'],goal,rows) as inner:
                grant=field_owner_advice.intake(self.project,review_id,self.operation['owner_operation_id'],
                                                goal,profile,criterion,candidate,rows,inner)
                if grant is not None:self.check_route_budget(3)
                self.submit(goal, profile, rows, criterion, candidate, station_request=request_id, advice_grant=grant,
                            file_revision=(prior_task,revision_of) if prior_task else None)
        finally:
            self.station_claim = None

    def check_station_shift(self, task):
        from . import pilot_station_queue as queue, station_shift_grant as grants
        require(self.station_claim is not None and self.station_claim[1]==task,'station_shift_claim_changed')
        with queue.opened(self.project) as db:
            grants.current(db,self.project,self.shift_grant,identity=self.station_claim[0],task=task)

    def station_request(self, task):
        from . import pilot_station_queue as queue
        require(self.station_claim is not None and self.station_claim[1] == task, 'station_live_request_binding')
        with queue.opened(self.project) as connection:
            return queue.execution(connection,self.station_claim[0],project=self.project,
                operation=self.operation['owner_operation_id'],task=task)

    def station_admission(self, task, root):
        from . import pilot_station_queue as queue
        require(self.station_claim is not None and self.station_claim[1] == task, 'station_live_request_binding')
        with queue.opened(self.project) as connection:
            queue.resolve(connection, self.station_claim[0], operation=self.operation['owner_operation_id'],
                task=task, decision='ADMITTED', reason=root)

    def cockpit_read(self, field, *, review_id=None):
        require(self.open_action is None and not self.closed, 'preview_input_step_order')
        self.cockpit_message('prompt', field=field, ordinal=self.ordinal, review_id=review_id,
            source_root=str(self.project/self.input_scope['source_root']),
            choices=material_choices(self.project,self.input_scope['source_root']) if field=='command' else [])
        self.ui('READY')
        raw = sys.stdin.buffer.readline(65537)
        self.ui('INPUT_RECEIVED', input_kind='LINE' if raw else 'EOF')
        envelope = None
        if raw and len(raw) <= 65536 and raw.endswith(b'\n'):
            try:
                envelope = json.loads(raw.decode('utf-8', errors='strict'))
            except (UnicodeError, ValueError):
                pass
        valid = type(envelope) is dict and set(envelope) == {'field','ordinal','review_id','value'} \
            and envelope['field'] == field and type(envelope['ordinal']) is int \
            and envelope['ordinal'] == self.ordinal and envelope['review_id'] == review_id
        value = envelope['value'] if valid else None
        allowed = ('history','result','details','memory','help','exit')
        command = value.partition(' ')[0] if type(value) is str else ''
        if not raw:
            action = 'exit'
        elif field == 'confirmation':
            action = 'submit' if value == 'send' or type(value) is dict else 'input'
        elif field=='command' and type(value) is dict and set(value)=={'correct_quote','predecessor_round'}:
            action = 'submit'
        else:
            action = command if command in allowed else 'input'
        self.open_action = action
        self.ui('COMMAND_STARTED', action=action)
        if not raw or (field == 'command' and value == 'exit'):
            self.finish()
            raise EndInput()
        if len(raw) > 65536:
            while raw and not raw.endswith(b'\n'):
                raw = sys.stdin.buffer.readline(65537)
        input_require(valid, 'cockpit_input_frame_or_prompt_changed')
        if field == 'station_access':
            input_require(value in ('AUTHORIZE BROWSER LOGIN','KEEP EVIDENCE AND STOP'), 'station_access_confirmation_required')
            return value
        if field == 'confirmation':
            bound=(type(value) is dict and set(value)=={'field_grant','channel_key'}
                   and all(type(v) is str and re.fullmatch('[a-f0-9]{64}',v) for v in value.values()))
            home=type(value) is dict and set(value)=={'home','inner'} and type(value['home']) is dict
            input_require(value in ('send','back') or bound or home, 'cockpit_explicit_confirmation_required')
            return value
        if type(value) is dict:
            if action!='submit':self.finish()
            return value
        input_require(type(value) is str and command in allowed and len(value) <= 128
            and '\n' not in value and '\r' not in value, 'cockpit_command_not_supported')
        return value

    def show_cockpit_result(self, accepted, *, historical=False):
        task = self.store.state['tasks'][accepted['task_id']]
        late_failure = None
        if task['status'] == 'FAILED_AFTER_ACCEPTANCE':
            late_failure = 'Original failure reason not observed.'
            for event in reversed(task['history']):
                binding = event.get('operation_round')
                if binding is not None:
                    proof = binding.get('normal_round_scope', {})
                    op = proof.get('owner_operation_id', '')
                    if re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',op):
                        name = 'review/pilot_sessions/'+op.replace('-','')+'/receipt.json'
                        try:
                            receipt = json.loads(stage08_profile.read(self.project,name))
                            failure = receipt.get('first_failure') or {}
                            code = failure.get('code','')
                            if (receipt.get('operation_ref')==proof['operation_ref']
                                and receipt.get('owner_operation_id')==op
                                and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,159}',code)):
                                late_failure = code+' · '+name
                        except (OSError, ValueError, KeyError, TypeError):
                            pass
                    break
        business = accepted.get('business')
        view = dict(task_id=accepted['task_id'], goal=accepted['goal'], criterion=accepted['criterion'],
            statement=business['statement'] if isinstance(business, dict) else accepted['content'],
            uncertainty=business.get('uncertainty') if isinstance(business, dict) else None,
            evidence=result_text(accepted), historical=historical, task_status=task['status'],
            late_failure=late_failure,
            decision=accepted.get('root', {}).get('result', {}).get('decision'),
            reason=accepted.get('root', {}).get('result', {}).get('reason_code'))
        match=next((r for r in task['results'] if r['result_id']==accepted['result_id']),None)
        from .home_routing import CRITERION
        if accepted['criterion'].startswith(CRITERION+' Source '):
            orchestrator=accepted.get('semantic_pipeline',{}).get('provenance',{}).get('orchestrator')
            provenance=accepted.get('semantic_pipeline',{}).get('provenance',{})
            view['home_role_bindings']={role:{k:row[k] for k in ('reservation_id','product_sha256')}
                for role,row in provenance.items() if role in ('architect','critic')}
            if accepted.get('version')=='green.comparison.result.1':
                view['home_direct_result']=True
            if orchestrator is not None:
                view['home_orchestrator']={k:orchestrator[k] for k in ('reservation_id','product_sha256')}
        if match:
            view['accepted_result_sha256']=match['sha256']
        controller = self.controllers.get(accepted['task_id'])
        if controller is not None:
            memory = controller.memory.events
            rows = [dict(operation=row.get('operation'), record_id=row.get('record_id'),
                candidates=len(row.get('candidate_ids') or [])) for row in memory
                if row.get('operation') in ('SEARCH','CONSUME','WRITEBACK')]
        else:
            rows = []
        view.update(business=business,
            selected_sources=self.submissions.get(accepted['task_id'], b'null').decode('utf-8'),
            memory=rows, memory_origin=accepted.get('semantic_pipeline',{}).get('memory_origin'),
            temporal=accepted.get('temporal_binding'), work=accepted.get('work'),
            root=accepted.get('root',{}).get('result'))
        if 'station' in accepted:
            summary = accepted['station']
            view.update(station=summary, uncertainty='Synthetic station observations; review coverage and provenance.',
                evidence=result_text(accepted)+'\nObserved station window: '+str(summary['model_tick'])+
                ' · native cells '+str(summary['native_cells'])+' · native provider attempts '+str(summary['provider_attempts']))
            from . import pilot_station_evidence as station
            if task['spec']['topic'] == station.SHIFT_TOPIC:
                from config import pilot_layout
                from .station_shift_case import display
                view['station_trace']=display(accepted,lambda name:pilot_layout.read(self.project,name))
            if task['spec']['topic'] == station.CONNECTED_TOPIC:
                from config import pilot_layout
                def read(name): return pilot_layout.read(self.project,name)
                witness = station.read_witness(accepted['proof_ref'], read)
                role = station.validate_proposal(witness['connected_proposal'],task['spec'],
                    witness['sources'][0]['sha256'],read=read)
                route = witness['root_route']
                connected=witness['connected_proposal']
                ref=connected['transport_result_ref']
                def receipt(ref):
                    raw=read(ref['path'])
                    require(len(raw)==ref['size_bytes'] and digest(raw)==ref['sha256'],'station_display_receipt_changed')
                    return json.loads(raw)
                transport=receipt(ref)
                view.update(station_trace=dict(
                    summary=summary,accepted_at=accepted['accepted_at'],public_receipt=receipt(connected['public_response_ref']),
                    references=dict(transport=ref,public=connected['public_response_ref'],witness=accepted['proof_ref']),
                    transport=dict(outcome=transport['outcome'],terminal=transport['terminal_observed'],
                        send_returned=any(p['point'] in ('REQUEST_RETURN','FIRST_SEND_RETURN') for p in transport['send_timing']['points']),
                        finished=transport['utc_finished']),
                    result_id=accepted['result_id'], window_sha256=witness['sources'][0]['sha256'],
                    request=witness['request'], 
                    proposal=role, root=route['root_decision_result'],
                    work_id=witness['review_result_id'], consumed=witness['consumed'],
                    native_cells=witness['native_record']['dispatched_cells'],
                    native_work=witness['native_record']['native_work'],
                    native_events=[dict(kind=row['kind'],event_id=row['event_id'],payload=row['artifact']['payload'])
                        for row in witness['native_record']['events']]))

        if task.get('spec',{}).get('topic')=='green_file_investigation_v01':
            from config import pilot_layout
            from .green_file_case import display
            trace=display(accepted,lambda name:pilot_layout.read(self.project,name))
            trace['stored_filename']='workspace/owner_documents/output/'+next(
                r['filename'] for r in task['results'] if r['result_id']==accepted['result_id'])
            view.update(file_trace=trace, root=trace['root']['result'], decision=trace['root']['result']['decision'],
                        reason=trace['root']['result']['reason_code'],uncertainty=trace['uncertainty'])
        if 'growth' in accepted:
            view['growth']=accepted['growth']
            proof=accepted['growth']
            view.update(root=proof['final_root'],decision=proof['final_root']['decision'],
                reason=proof['final_root']['reason_code'],uncertainty='Finite local integer computation from the approved documents.')
        if task['spec']['topic'] == 'station_shift_investigation_v02':
            # Send a receipt on the UI event channel. The answer keeps its original length on disk.
            ref = self.emit('preview_station_display', dict(kind='answer', **view))
            self.cockpit_message('station_answer_ref', task_id=accepted['task_id'], reference=ref)
        else:
            self.cockpit_message('answer', **view)

    def submit(self, goal, profile, source_rows, criterion, candidate, *, station_request=None, file_revision=None, advice_grant=None):
        from . import pilot_growth_evidence as growth, pilot_station_evidence as station
        local_growth=profile==growth.FORM
        local_station=profile in (station.FORM, station.CONNECTED_FORM)
        if local_station:
            require(station.approved(self.project),'station_work_not_admitted')
        if local_growth:
            require(growth.approved(self.project),'local_growth_profile_not_admitted')
        from .game_role_budget import cart_input
        try:
            cart = cart_input(self.project, goal, profile, criterion, [row['raw'] for row in source_rows])
        except ValueError as error:
            raise InputRefusal(str(error)) from error
        if cart is not None:
            input_require(self.cockpit and not self.store.state['tasks'] and candidate is None,
                          'cart_one_owner_task_only')
            self.check_route_budget(3)
        input_require(self.store.task_limit is None or len(self.store.state['tasks']) < self.store.task_limit, 'preview_task_store_capacity')
        for row in source_rows:
            current_path, current = document_bytes(self.project,self.input_scope['source_root'],row['path'])
            input_require(current_path == row['path'] and current == row['raw'], 'preview_selected_document_changed_before_submit')
            row['logical_key'] = 'radik:preview-import:v01:'+canonical(dict(path=row['path'],sha256=row['sha256'])).decode('utf-8')
            row['source_ref'] = 'radik:source:'+digest(row['logical_key'].encode('utf-8'))[:32]
        input_require(self.store.source_limit is None or len(self.store.state['sources']) + sum(row['source_ref'] not in self.store.state['sources'] for row in source_rows) <= self.store.source_limit,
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
        from .green_file_case import matches_input, TOPIC as file_topic
        from . import bank_tariff_case
        bank_task=bank_tariff_case.admitted(self.project)
        if bank_task:
            bank_tariff_case.check_draft(self.project,goal,profile,criterion,[r['raw'] for r in source_rows])
            require(self.cockpit and not self.store.state['tasks'],'bank_one_new_task_only')
        file_task=self.cockpit and profile=='compare' and matches_input(self.project,source_rows)
        input_require(file_revision is None or file_task,'green_file_revision_material_changed')
        if file_task:self.check_route_budget(3)
        from . import home_owner_work
        # Home carries its explicit conversation predecessor and accepted evidence in
        # its checked source document. The last task selected in another UI is unrelated.
        predecessor=None if advice_grant or home_owner_work.ACTIVE.get() else self.store.state['selected_task_id']
        if file_task:predecessor=file_revision[0] if file_revision else None
        task = self.store.create(goal=goal,source_ids=tuple(r['source_ref'] for r in source_rows),
            profile='compare' if local_growth or local_station else profile,
            criterion=criterion, supplied_candidate=candidate, topic=cart['use'] if cart is not None else bank_tariff_case.TOPIC if bank_task else growth.TOPIC if local_growth else
                station.SHIFT_TOPIC if station_request is not None and self.shift_grant else station.CONNECTED_TOPIC if station_request is not None else station.TOPIC if local_station else file_topic if file_task else 'local_informational',
            predecessor_task_id=predecessor, station_request=station_request)
        if file_revision:self.file_predecessors[task]=file_revision[1]
        receipt = dict(schema='radik.local_preview.submission.v01', task_id=task,
            owner_operation_id=self.operation['owner_operation_id'], input_scope_ref=self.scope['input_scope_ref'],
            spec_sha256=digest(self.store.spec(task).plain()),sources=[{k:r[k]for k in ('path','sha256','source_ref')}for r in source_rows],
            source_mode='EXACT_SELECTED_SNAPSHOT_NOT_LIVE_ORIGINAL_FILE',explicit_submission=True,
            prepare_continuation=False,E_allowed=False,SAVE_allowed=False)
        if file_revision:receipt['revision_of']=file_revision[1]
        self.submissions[task] = canonical(receipt)
        self.submission_refs[task] = canonical(self.emit('preview_submission', receipt))
        if self.cockpit:
            self.cockpit_message('task_started', task_id=task, goal=goal)
        span, primary = 'preview_task_'+task.split(':')[1], None
        self.emit(dict(kind='PHASE_ENTER', phase='NATIVE', span_id=span, native=True))
        try:
            from . import field_owner_advice
            with field_owner_advice.executing(self.project,advice_grant,task):
                outcome = self.run_task(task,prepare_continuation=False)
                if isinstance(outcome,dict) and outcome.get('status')=='HOME_INCOMPLETE_PRODUCT':
                    from . import home_claims
                    feedback=outcome['feedback']
                    self.cockpit_message('home_refusal', task_id=task, feedback=feedback)
                    enough=home_claims.correction_ready(self,task,feedback)
                    if enough:
                        try:
                            self.check_route_budget(3)
                        except InputRefusal as error:
                            if str(error)!='preview_insufficient_route_budget':
                                raise
                            enough=False
                    if not enough:
                        self.cockpit_message('home_correction_stopped', reason='home_correction_budget')
                        self.finish()
                        return
                    outcome=self.run_task(task,prepare_continuation=False,home_correction=feedback)
                    if isinstance(outcome,dict) and outcome.get('status')=='HOME_INCOMPLETE_PRODUCT':
                        self.cockpit_message('home_refusal', task_id=task, feedback=outcome['feedback'])
                        self.cockpit_message('home_correction_stopped', reason='home_correction_incomplete')
                        self.finish()
                        return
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
        from .shared_cart_correction import READY
        if cart is not None and isinstance(outcome, dict) and outcome.get('status') == READY:
            self.cockpit_message('file_refusal', task_id=task, reason='The Critic requested a correction.',
                feedback=outcome['feedback'], proof_ref=outcome['proof_ref'], correction_status=READY,
                predecessor_round=outcome['round'])
            self.cockpit_message('budget', used=len(self.client.budget.snapshot()['attempts'])-self.initial_count,
                maximum=self.scope['max_model_attempts'])
            self.finish()
            return
        if bank_task and outcome.get('status')=='WAITING_FOR_OWNER_AFTER_TWO_REFUSALS':
            self.message('INFO','Two submitted modules were refused. The review and receipts are saved for the owner.',task_id=task)
            self.finish()
            return
        if file_task and isinstance(outcome,dict) and outcome.get('status')=='GREEN_FILE_PROPOSAL_REFUSED':
            self.file_refusal(task, outcome)
            after=self.client.budget.snapshot()
            self.cockpit_message('budget',used=len(after['attempts'])-self.initial_count,maximum=self.scope['max_model_attempts'])
            self.finish()
            return
        if station_request is not None and isinstance(outcome,dict) and outcome.get('status')=='STATION_CRITIC_NOT_SENT':
            self.message('INFO','Critic was not sent. The two earlier roles and native returns are saved. '+outcome['reason'],task_id=task)
            self.finish()
            return
        if station_request is not None and isinstance(outcome,dict) and outcome.get('status') in ('STATION_WORK_REFUSED','STATION_WORK_DEFERRED','STATION_DELIVERY_UNKNOWN'):
            if outcome['status']=='STATION_DELIVERY_UNKNOWN':
                message='Delivery remains unknown. The attempt is charged. This case is closed without retry.'
            elif outcome['status']=='STATION_WORK_DEFERRED':
                reason = outcome['reason']
                if reason == 'no_reviewable_claims':
                    count = len(outcome['proposal']['returned_work']['nodes'])
                    message = f'Case deferred. Native Work returned {count} cells. The Architect response supplied no grounded claim for the Critic to review.'
                elif reason == 'local_measurement_capacity':
                    message = 'Case deferred. The available local cell allowance could not fund a complete measurement.'
                else:
                    message = 'Case deferred. The recorded evidence supports no available measurement.'
                message += ' The shift can take its next case.'
            else:
                message='A role response was recorded. Local station Work was refused: '+outcome['reason']+'.'
            self.message('INFO',message,task_id=task)
            after = self.client.budget.snapshot()
            self.cockpit_message('budget',used=len(after['attempts'])-self.initial_count,
                maximum=self.scope['max_model_attempts'])
            self.finish()
            return
        accepted = self.store.result(task)
        require(accepted is not None and accepted['task_id'] == task, 'preview_durable_result_required')
        if file_task:
            from . import game_trace
            game_trace.quote(self.project,'quote.saved',accepted['result_id'],receipt=task)
        self.result_refs.append(self.emit('preview_task_result',dict(task_id=task,submission=receipt,accepted_result=accepted)))
        if self.cockpit:
            self.show_cockpit_result(accepted)
        else:
            self.message('RESULT','Accepted result saved:\n'+result_text(accepted),task_id=task)
        after = self.client.budget.snapshot()
        if self.cockpit:
            self.cockpit_message('budget', used=len(after['attempts'])-self.initial_count,
                maximum=self.scope['max_model_attempts'])
        else:
            self.message('INFO','Role attempts in this session: '+str(len(after['attempts'])-self.initial_count)+' of 9. E and SAVE are unavailable.')
        self.finish()

    def file_refusal(self, task, outcome):
        self.cockpit_message('file_refusal',task_id=task,reason=outcome['reason'],tree=outcome['tree'],
            partial=outcome['partial'],roles=outcome['roles'],proof_ref=outcome['proof_ref'],
            correction_status=outcome.get('correction_status'), predecessor_round=outcome['round'])

    def correct_quote(self, task, prior_round):
        from . import green_quote_correction
        from . import game_trace
        from .game_role_budget import cart_approval
        if cart_approval(self.project, current=False) is not None:
            return self.correct_cart(task, prior_round)
        correction=None
        try:
            pending, correction, submission = green_quote_correction.pending(self, task)
            input_require(correction['predecessor_round']==prior_round,'quote_correction_superseded_round')
            self.check_route_budget(3)
        except (ValueError, FileNotFoundError) as error:
            reason = str(error) if re.fullmatch('[a-z_]+', str(error)) else 'quote_correction_unavailable'
            self.emit('preview_quote_correction_wait', dict(task_id=task, predecessor_round=prior_round, reason=reason))
            if correction is not None and correction['predecessor_round']==prior_round:
                game_trace.quote(self.project,'quote.correction.waiting',task)
            raise InputRefusal(reason) from error
        self.submissions[task] = canonical(submission)
        self.submission_refs[task] = canonical(pending['submission_ref'])
        self.cockpit_message('task_started', task_id=task, goal=self.store.spec(task).goal)
        game_trace.quote(self.project,'quote.correction.started',task)
        result = self.run_task(task, prepare_continuation=False, quote_correction=correction)
        if result.get('status')=='GREEN_FILE_PROPOSAL_REFUSED':
            self.file_refusal(task, result)
        else:
            accepted = self.store.result(task)
            require(accepted==result, 'quote_correction_durable_result')
            game_trace.quote(self.project,'quote.saved',accepted['result_id'],receipt=task)
            self.result_refs.append(self.emit('preview_task_result',dict(task_id=task,submission=submission,accepted_result=accepted)))
            self.show_cockpit_result(accepted)
        self.cockpit_message('budget', used=len(self.client.budget.snapshot()['attempts'])-self.initial_count,
            maximum=self.scope['max_model_attempts'])
        self.finish()

    def correct_cart(self, task, prior_round):
        from . import shared_cart_correction as cart
        try:
            pending, correction, submission = cart.pending(self, task)
            input_require(correction['predecessor_round'] == prior_round, 'cart_correction_superseded_round')
            self.check_route_budget(3)
        except (ValueError, FileNotFoundError) as error:
            reason = str(error) if re.fullmatch('[a-z_]+', str(error)) else 'cart_correction_unavailable'
            self.emit('preview_cart_correction_refused', dict(task_id=task, predecessor_round=prior_round, reason=reason))
            raise InputRefusal(reason) from error
        self.submissions[task] = canonical(submission)
        self.submission_refs[task] = canonical(pending['submission_ref'])
        self.cockpit_message('task_started', task_id=task, goal=self.store.spec(task).goal)
        result = self.run_task(task, prepare_continuation=False, cart_correction=correction)
        accepted = self.store.result(task)
        require(accepted is not None and accepted == result.plain, 'cart_correction_durable_result')
        self.result_refs.append(self.emit('preview_task_result', dict(task_id=task, submission=submission, accepted_result=accepted)))
        self.show_cockpit_result(accepted)
        self.cockpit_message('budget', used=len(self.client.budget.snapshot()['attempts'])-self.initial_count,
            maximum=self.scope['max_model_attempts'])
        self.finish()

    def run_growth(self,spec,sources,read_current):
        from . import pilot_growth
        folder=self.workspace/'local_growth'
        folder.mkdir(mode=0o700,exist_ok=True)
        return pilot_growth.run(self.project,self.operation,spec,sources,read_current,self.emit,folder=folder,
            session_tick=1000+int(time.monotonic()-self.growth_epoch))

    def check_route_budget(self, required_attempts):
        """A genuine eligible memory hit needs zero; a miss still needs all three."""
        require(type(required_attempts) is int and required_attempts in (0, 1, 2, 3), 'preview_route_budget_shape')
        before = self.client.budget.snapshot()
        used = len(before['attempts']) - self.initial_count
        status = self.client.budget.scope_status()
        if required_attempts:
            from .game_role_budget import check_remaining
            try:
                check_remaining(self.project,required_attempts)
            except ValueError as error:
                raise InputRefusal(str(error)) from error
        input_require(used + required_attempts <= self.scope['max_model_attempts']
            and required_attempts <= status['remaining_attempts'], 'preview_insufficient_route_budget')

    def selection(self, argument):
        if not argument:return self.store.state['selected_task_id']
        input_require(argument.isdigit() and 1 <= int(argument) <= len(self.store.state['queue']), 'preview_history_number')
        return self.store.state['queue'][int(argument)-1]

    def details(self, task, role=None):
        if self.cockpit and task in self.role_cards:
            for name, descriptor in self.role_cards[task].items():
                if role is None or role == name:
                    self.cockpit_message('role_trace', descriptor=descriptor)
            return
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
            'Source snapshots used: '+str(len(self.store.state['sources']))+('' if self.store.source_limit is None else ' of '+str(self.store.source_limit))+'. Copy a new local file into '+str(self.project/self.input_scope['source_root'])+'.')
        try:
            while not self.closed:
                try:
                    if self.cockpit:
                        line = self.cockpit_read('command')
                        if type(line) is dict:
                            if set(line)=={'correct_quote','predecessor_round'}:
                                self.correct_quote(line['correct_quote'],line['predecessor_round'])
                            else:
                                self.cockpit_task(line)
                            continue
                    else:
                        line = self.read('Command (task / history / result / details / memory / help / exit):',command=True)
                    command,_,argument = line.strip().partition(' ')
                    if command in ('task','\N{CYRILLIC SMALL LETTER ZE}\N{CYRILLIC SMALL LETTER A}\N{CYRILLIC SMALL LETTER DE}\N{CYRILLIC SMALL LETTER A}\N{CYRILLIC SMALL LETTER CHE}\N{CYRILLIC SMALL LETTER A}'):self.new_task()
                    elif command == 'help':
                        self.message('HELP','task → text until .end → 1–4 paths until .end → criterion → explicit yes. details [task number] [orchestrator|architect|critic] selects a trace. No internal IDs or JSON are required.');self.finish()
                    elif command == 'history':
                        for i,task in enumerate(self.store.state['queue'],1):
                            row=self.store.state['tasks'][task]
                            if self.cockpit:
                                self.cockpit_message('history', number=i, task_id=task,
                                    status=row['status'], goal=row['draft']['goal'])
                            else:
                                self.message('INFO',str(i)+'. '+row['status']+' — '+row['draft']['goal'])
                        self.finish()
                    elif command in ('result','details','memory'):
                        parts=argument.split()
                        chosen_role=None
                        if command=='details'and parts and parts[-1]in('orchestrator','architect','critic'):chosen_role=parts.pop()
                        input_require(len(parts)<=1,'preview_history_number')
                        task=self.selection(parts[0]if parts else'');input_require(task in self.store.state['tasks'],'preview_no_selected_result')
                        if command=='result':
                            result=self.store.result(task)
                            if self.cockpit and result is not None:
                                self.show_cockpit_result(result, historical=True)
                            else:
                                self.message('RESULT','No accepted result is available.'if result is None else 'Stored historical result (not new permission):\n'+result_text(result),task_id=task)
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
