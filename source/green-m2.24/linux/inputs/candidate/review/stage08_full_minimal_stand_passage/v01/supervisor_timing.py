"""Stage08 explicit clock policy and exact-child event protocol.

This module is stdlib-only. Importing it creates no operation, file, timer thread,
application object, model call, native call, authorization or execution admission.
The accepted Stage05 source remains unchanged. Its bounded defaults are retained
for the separately admitted regular route; ELAPSED_ONLY is an explicit opt-in.
"""
import json
import os
import re
import time


LEGACY_SCHEMA = 'radik.p28.owner_event.v01'
SCHEMA = 'radik.p28.owner_event.v02'
PREVIEW_SCHEMA = 'radik.p28.owner_event.v03'
PREVIEW_PROFILE = 'LOCAL_INTERACTIVE_PREVIEW_V01'
SCHEMAS = frozenset((LEGACY_SCHEMA, SCHEMA, PREVIEW_SCHEMA))
EMERGENCY_IO_EXIT = 86
LIMITS = dict(clock_mode='BOUNDED', operation_seconds=5400, native_seconds=1500,
    early_checkpoint_seconds=600, semantic_idle_seconds=900, cleanup_seconds=30,
    interrupt_grace_seconds=10, terminate_grace_seconds=5, kill_wait_seconds=5,
    poll_seconds=0.05, status_seconds=30, event_rows=8192, event_row_bytes=65536,
    stdout_bytes=33554432, evidence_bytes=67108864, receipt_bytes=4194304,
    input_bytes=67108864, input_count=1024)
PHASES = frozenset(('BOOTSTRAP', 'SETUP', 'INTAKE', 'PROVIDER', 'NATIVE', 'E',
    'PERSISTENCE', 'FINALIZATION'))
LEGACY_KINDS = frozenset(('PHASE_ENTER', 'PHASE_EXIT', 'E_ENTER', 'E_EXIT',
    'REPORT_READBACK_ACK', 'STATUS', 'HEARTBEAT', 'PRIMARY_FAILURE',
    'REQUIRED_WITNESS_UNAVAILABLE', 'FINAL'))
CURRENT_KINDS = LEGACY_KINDS | {'INTERACTIVE_STATE'}
KINDS = CURRENT_KINDS | {'PREVIEW_MESSAGE'}
INTERACTIVE_ACTIONS = frozenset(('create-primary', 'run-primary', 'qualify-experience',
    'use-experience', 'switch-topic', 'run-secondary', 'return-primary', 'change-source',
    'continue-primary', 'archive-label', 'peer-current', 'compose-final', 'save-once',
    'peer-revoke', 'cancel-pending', 'replay', 'exit'))
PREVIEW_ACTIONS = frozenset(('input', 'submit', 'help', 'history', 'result', 'details', 'memory', 'exit'))
PREVIEW_MESSAGES = frozenset(('PROMPT', 'INFO', 'SOURCE', 'ROLE', 'MEMORY', 'RESULT', 'DETAILS', 'REFUSAL', 'HELP', 'COCKPIT'))
INTERACTIVE_STATES = frozenset(('READY', 'INPUT_RECEIVED', 'COMMAND_STARTED',
    'COMMAND_FINISHED', 'CLOSING'))
EVENT_FIELDS = frozenset(('schema', 'child_pid', 'run_binding', 'operation_started_ns',
    'sequence', 'kind', 'phase', 'at_monotonic_ns', 'elapsed_wall_ns',
    'elapsed_process_cpu_ns', 'elapsed_main_thread_cpu_ns'))
INTERACTIVE_FIELDS = frozenset(('state', 'input_ordinal', 'owner_operation_id',
    'run_id', 'action', 'input_kind'))
NS = 1000000000
ELAPSED_ONLY_FIELDS = ('operation_seconds', 'native_seconds',
    'early_checkpoint_seconds', 'semantic_idle_seconds')


def require(value, code):
    if not value:
        raise ValueError(code)


def validate_limits(limits):
    mode = limits.get('clock_mode')
    require(mode in ('BOUNDED', 'ELAPSED_ONLY'), 'terminal_clock_mode')
    for field in ELAPSED_ONLY_FIELDS:
        value = limits.get(field)
        require(value is None if mode == 'ELAPSED_ONLY' else
            type(value) in (int, float) and value > 0, 'terminal_clock_mode_limits')
    require(type(limits.get('cleanup_seconds')) in (int, float)
        and 0 < limits['cleanup_seconds'] <= 30, 'terminal_cleanup_limit')
    return mode


def inherited_clock(started_ns, deadline_ns, now_ns):
    mode = validate_limits(LIMITS)
    require(type(started_ns) is int and started_ns >= 0 and started_ns <= now_ns,
        'terminal_inherited_start_clock')
    require(deadline_ns is None if mode == 'ELAPSED_ONLY' else
        type(deadline_ns) is int and deadline_ns == started_ns + LIMITS['operation_seconds'] * NS
        and now_ns < deadline_ns, 'terminal_inherited_operation_clock')
    return mode


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')


def token(value):
    require(type(value) is str and re.fullmatch(r'[A-Za-z0-9_:./-]{1,256}', value),
        'terminal_event_token')
    return value


def failure(value):
    """Only closed diagnostic identifiers enter Terminal; full raw evidence stays raw."""
    require(type(value) is dict and set(value) == {'phase', 'error_class', 'code'},
        'terminal_failure_shape')
    return {key: token(value[key]) for key in ('phase', 'error_class', 'code')}


def fallback(code, error_class='ProtocolIntegrityError', phase='OWNER_TERMINAL'):
    return dict(phase=token(phase), error_class=token(error_class), code=token(code))


def validate_operation_clock(*, started_ns, deadline_ns, started_utc):
    """Validate inherited elapsed time against real UTC without creating authority."""
    now_ns = time.monotonic_ns()
    now_utc = time.time()
    inherited_clock(started_ns, deadline_ns, now_ns)
    require(type(started_utc) is int and started_utc > 0
        and abs((now_utc-started_utc) - (now_ns-started_ns)/NS) <= 5,
        'terminal_inherited_real_time_boundary')
    return dict(operation_started_ns=started_ns, operation_deadline_ns=deadline_ns,
        operation_started_utc=started_utc, clock_mode=LIMITS['clock_mode'], observed_monotonic_ns=now_ns,
        observed_utc=now_utc)


def interactive_shape(row):
    require(row.get('schema') in (SCHEMA, PREVIEW_SCHEMA)
        and set(row) == EVENT_FIELDS | INTERACTIVE_FIELDS |
            ({'interaction_profile'} if row.get('schema') == PREVIEW_SCHEMA else set())
        and (row.get('schema') != PREVIEW_SCHEMA or row.get('interaction_profile') == PREVIEW_PROFILE)
        and type(row['state']) is str and row['state'] in INTERACTIVE_STATES
        and type(row['input_ordinal']) is int
        and row['input_ordinal'] >= 0
        and type(row['owner_operation_id']) is str
        and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', row['owner_operation_id'])
        and type(row['run_id']) is str and re.fullmatch('[0-9a-f]{12}', row['run_id']),
        'terminal_interactive_shape')
    state = row['state']
    require(row['phase'] == ('FINALIZATION' if state == 'CLOSING' else 'SETUP'),
        'terminal_interactive_phase')
    require(type(row['action']) is str and row['action'] in (PREVIEW_ACTIONS if row['schema'] == PREVIEW_SCHEMA else INTERACTIVE_ACTIONS)
        if state in ('COMMAND_STARTED', 'COMMAND_FINISHED')
        else row['action'] is None, 'terminal_interactive_action')
    require(row['input_kind'] in ('LINE', 'EOF') if state == 'INPUT_RECEIVED'
        else row['input_kind'] is None, 'terminal_interactive_input_kind')


def preview_shape(row):
    require(row.get('schema') == PREVIEW_SCHEMA
        and set(row) == EVENT_FIELDS | {'interaction_profile', 'message_type', 'text', 'task_id', 'role'} |
            ({'readback_ref'} if 'readback_ref' in row else set())
        and row.get('interaction_profile') == PREVIEW_PROFILE
        and row.get('message_type') in PREVIEW_MESSAGES
        and type(row.get('text')) is str and len(row['text'].encode('utf-8')) <= 4096
        and (row.get('task_id') is None or type(row['task_id']) is str
            and re.fullmatch('radik-task:[0-9a-f]{32}', row['task_id']))
        and row.get('role') in (None, 'orchestrator', 'architect', 'critic')
        and ('readback_ref' not in row or row['text'] == ''
            and type(row['readback_ref']) is dict and set(row['readback_ref']) == {'path', 'sha256', 'size_bytes'}
            and type(row['readback_ref']['path']) is str and not row['readback_ref']['path'].startswith('/')
            and '..' not in row['readback_ref']['path'].split('/')
            and type(row['readback_ref']['sha256']) is str and re.fullmatch('[0-9a-f]{64}',row['readback_ref']['sha256'])
            and type(row['readback_ref']['size_bytes']) is int and 0 < row['readback_ref']['size_bytes'] <= 8388608),
        'preview_terminal_message_shape')


def display_text(value):
    """Preserve visible Unicode while escaping terminal/bidi control characters."""
    import unicodedata
    require(type(value) is str, 'preview_display_text')
    return ''.join(('\\u%04x' % ord(c)) if unicodedata.category(c) in ('Cc', 'Cf')
        and c not in ('\n', '\t') else c for c in value)


def event_shape(row, *, child_pid, run_binding, operation_started_ns,
        owner_operation_id=None, run_id=None):
    require(type(row) is dict and row.get('schema') in SCHEMAS
        and row.get('child_pid') == child_pid and row.get('run_binding') == run_binding
        and row.get('operation_started_ns') == operation_started_ns,
        'terminal_event_binding')
    require(type(row.get('sequence')) is int and row['sequence'] > 0
        and row.get('kind') in (LEGACY_KINDS if row['schema'] == LEGACY_SCHEMA else
            CURRENT_KINDS if row['schema'] == SCHEMA else KINDS)
        and row.get('phase') in PHASES,
        'terminal_event_shape')
    require(all(type(row.get(key)) is int and row[key] >= 0 for key in
        ('at_monotonic_ns', 'elapsed_wall_ns', 'elapsed_process_cpu_ns',
            'elapsed_main_thread_cpu_ns')), 'terminal_event_clocks')
    require(row['elapsed_wall_ns'] == row['at_monotonic_ns'] - operation_started_ns,
        'terminal_event_operation_clock_reset')
    if row['kind'] == 'PREVIEW_MESSAGE':
        preview_shape(row)
    if row['kind'] == 'INTERACTIVE_STATE':
        interactive_shape(row)
        require(owner_operation_id is not None and run_id is not None
            and row['owner_operation_id'] == owner_operation_id and row['run_id'] == run_id,
            'terminal_interactive_operation_binding')
    return row


class InteractiveObservation:
    """UI-only state and cost boundaries; never consulted by Deadline or authority.

    CPU values are exact child event samples. Wall intervals use the shared host
    monotonic clock. Command spans include dispatch/readback; dispatch is a
    labelled subset and must not be added again. Human wait is never Work.
    """
    def __init__(self, started_ns):
        self.started_ns = started_ns
        self.state, self.ordinal, self.action = 'PREPARING', 0, None
        self.first_ready = self.ready = self.received = self.command = None
        self.closing = self.final = None
        self.last_ui = None
        self.commands = []

    def validate(self, row):
        if row['kind'] not in ('INTERACTIVE_STATE', 'FINAL'):
            return
        if self.last_ui is not None:
            require(all(row[key] >= self.last_ui[key] for key in ('at_monotonic_ns',
                'elapsed_process_cpu_ns', 'elapsed_main_thread_cpu_ns')),
                'terminal_interactive_clock_order')
        if row['kind'] == 'FINAL':
            return
        state, ordinal = row['state'], row['input_ordinal']
        if state == 'READY':
            valid = (self.state == 'PREPARING' and ordinal == 0 or
                self.state == 'COMMAND_FINISHED' and self.action != 'exit' and ordinal == self.ordinal + 1)
        else:
            previous = dict(INPUT_RECEIVED='READY', COMMAND_STARTED='INPUT_RECEIVED',
                COMMAND_FINISHED='COMMAND_STARTED', CLOSING='COMMAND_FINISHED')
            valid = self.state == previous[state] and ordinal == self.ordinal
        require(valid and self.final is None, 'terminal_interactive_state_order')
        if state == 'COMMAND_FINISHED':
            require(row['action'] == self.action, 'terminal_interactive_command_binding')
        if state == 'CLOSING':
            require(self.action == 'exit', 'terminal_interactive_close_binding')
        if state == 'COMMAND_STARTED' and self.received['input_kind'] == 'EOF':
            require(row['action'] == 'exit', 'terminal_interactive_EOF_binding')

    @staticmethod
    def interval(before, after):
        return dict(wall_ns=after['at_monotonic_ns']-before['at_monotonic_ns'],
            child_process_cpu_ns=after['elapsed_process_cpu_ns']-before['elapsed_process_cpu_ns'],
            child_main_thread_cpu_ns=after['elapsed_main_thread_cpu_ns']-before['elapsed_main_thread_cpu_ns'])

    def event(self, row):
        if row['kind'] == 'FINAL':
            self.final = dict(row)
            return
        if row['kind'] == 'PRIMARY_FAILURE':
            self.state = 'FAILED'
            return
        if row['kind'] != 'INTERACTIVE_STATE':
            return
        self.validate(row)
        self.last_ui = dict(row)
        self.state, self.ordinal = row['state'], row['input_ordinal']
        if self.state == 'READY':
            self.first_ready = self.first_ready or dict(row)
            self.ready = dict(row)
        elif self.state == 'INPUT_RECEIVED':
            self.received = dict(row)
        elif self.state == 'COMMAND_STARTED':
            self.action, self.command = row['action'], dict(row)
        elif self.state == 'COMMAND_FINISHED':
            self.commands.append(dict(input_ordinal=self.ordinal, action=self.action,
                input_kind=self.received['input_kind'], ready_at_ns=self.ready['at_monotonic_ns'],
                received_at_ns=self.received['at_monotonic_ns'], started_at_ns=self.command['at_monotonic_ns'],
                finished_at_ns=row['at_monotonic_ns'], waiting=self.interval(self.ready, self.received),
                command=self.interval(self.received, row), dispatch_subset=self.interval(self.command, row)))
        elif self.state == 'CLOSING':
            self.closing = dict(row)

    def measurement(self, now_ns):
        ready = self.first_ready
        return dict(schema='radik.stage08.interactive_cost.v01', state=self.state,
            first_ready_at_ns=None if ready is None else ready['at_monotonic_ns'],
            preparation=None if ready is None else dict(wall_ns=ready['at_monotonic_ns']-self.started_ns,
                child_process_cpu_ns=ready['elapsed_process_cpu_ns'],
                child_main_thread_cpu_ns=ready['elapsed_main_thread_cpu_ns']),
            commands=list(self.commands), closing_at_ns=None if self.closing is None else self.closing['at_monotonic_ns'],
            child_final_at_ns=None if self.final is None else self.final['at_monotonic_ns'],
            child_closing=None if self.closing is None or self.final is None
                else self.interval(self.closing, self.final),
            observed_through_ns=now_ns, current_wait_wall_ns=(now_ns-self.ready['at_monotonic_ns']
                if self.state == 'READY' else None),
            scope='OBSERVATION_ONLY_NOT_AUTHORITY_OR_SEMANTIC_PROGRESS',
            child_CPU_scope='PROCESS_LIFETIME_EVENT_SAMPLES_NOT_PARENT_CPU',
            preparation_scope='PARENT_OPERATION_START_TO_CHILD_READY_AFTER_SESSION_PREPARATION',
            overlapping_dispatch_subset_must_not_be_summed=True)


class Deadline:
    """One operation clock; native spans accumulate across all phases.

    Native time is the union of explicitly entered native intervals. It never
    restarts at E. Early-checkpoint and semantic-idle clocks exist only inside
    the single evidenced E invocation. Parent observation time grants progress;
    child elapsed clocks and liveness never grant it.
    """
    def __init__(self, started_ns, *, limits=None):
        require(type(started_ns) is int and started_ns >= 0, 'terminal_start_clock')
        self.limits = dict(LIMITS if limits is None else limits)
        self.clock_mode = validate_limits(self.limits)
        self.started_ns = started_ns
        self.deadline_ns = (None if self.limits['operation_seconds'] is None else
            started_ns + int(self.limits['operation_seconds'] * NS))
        self.phase = 'BOOTSTRAP'
        self.native_spans = set()
        self.native_since_ns = None
        self.native_elapsed_ns = 0
        self.provider_span = None
        self.last_event_ns = started_ns
        self.e_call_id = None
        self.e_entered_ns = None
        self.e_exited_ns = None
        self.first_checkpoint_ns = None
        self.last_useful_ns = None
        self.last_useful_identity = None
        self.stop_ns = None
        self.reason = None
        self.terminate_ns = None
        self.kill_ns = None

    def native_used_ns(self, now_ns):
        return self.native_elapsed_ns + (0 if self.native_since_ns is None else
            max(0, now_ns - self.native_since_ns))

    def event(self, row, *, observed_ns, readback_verified=False):
        require(self.started_ns <= row['at_monotonic_ns'] <= observed_ns
            and row['at_monotonic_ns'] >= self.last_event_ns,
            'terminal_event_time_order')
        at = row['at_monotonic_ns']
        self.last_event_ns = at
        kind = row['kind']
        if self.stop_ns is not None:
            return False
        if kind in ('PHASE_ENTER', 'PHASE_EXIT'):
            native = row.get('native')
            require(type(native) is bool, 'terminal_native_scope_flag')
            span = token(row.get('span_id'))
            if row['phase'] == 'PROVIDER':
                require(not native and (self.e_entered_ns is None or
                    self.e_exited_ns is not None),
                    'terminal_provider_inside_e_refused')
                if kind == 'PHASE_ENTER':
                    require(self.provider_span is None, 'terminal_overlapping_provider')
                    self.provider_span = span
                    if self.native_since_ns is not None:
                        self.native_elapsed_ns += at - self.native_since_ns
                        self.native_since_ns = None
                else:
                    require(self.provider_span == span, 'terminal_provider_exit_binding')
                    self.provider_span = None
                    if self.native_spans:
                        self.native_since_ns = at
                self.phase = row['phase'] if kind == 'PHASE_ENTER' else 'NATIVE'
                return False
            if kind == 'PHASE_ENTER':
                require(span not in self.native_spans, 'terminal_duplicate_native_span')
                if native:
                    require(self.provider_span is None, 'terminal_native_during_provider')
                    require(row['phase'] in ('NATIVE', 'E'), 'terminal_native_phase')
                    if not self.native_spans:
                        self.native_since_ns = at
                    self.native_spans.add(span)
                self.phase = row['phase']
            elif native:
                require(span in self.native_spans, 'terminal_unknown_native_span')
                self.native_spans.remove(span)
                if not self.native_spans:
                    require(self.provider_span is None, 'terminal_native_exit_during_provider')
                    self.native_elapsed_ns += at - self.native_since_ns
                    self.native_since_ns = None
        elif kind == 'E_ENTER':
            require(self.e_entered_ns is None and row['phase'] == 'E'
                and readback_verified and self.native_spans,
                'terminal_e_entry_requires_native_and_capture_readback')
            self.e_call_id = token(row.get('e_call_id'))
            self.e_entered_ns = at
            self.last_useful_ns = at
            self.phase = 'E'
        elif kind == 'E_EXIT':
            require(self.e_entered_ns is not None and self.e_exited_ns is None
                and row.get('e_call_id') == self.e_call_id and row['phase'] == 'E',
                'terminal_e_exit_binding')
            self.e_exited_ns = at
        elif kind == 'REPORT_READBACK_ACK':
            useful = row.get('useful')
            require(type(useful) is bool, 'terminal_useful_readback_flag')
            if useful:
                require(row['phase'] == 'E' and self.e_entered_ns is not None
                    and self.e_exited_ns is None and row.get('e_call_id') == self.e_call_id
                    and readback_verified, 'terminal_useful_e_readback_binding')
                # A late readback never rescues an already expired boundary.
                early = (None if self.limits['early_checkpoint_seconds'] is None else
                    self.e_entered_ns + int(self.limits['early_checkpoint_seconds'] * NS))
                idle = (None if self.limits['semantic_idle_seconds'] is None else
                    self.last_useful_ns + int(self.limits['semantic_idle_seconds'] * NS))
                if (early is not None and self.first_checkpoint_ns is None and observed_ns >= early) \
                        or (idle is not None and observed_ns >= idle):
                    return False
                self.first_checkpoint_ns = self.first_checkpoint_ns or observed_ns
                self.last_useful_ns = observed_ns
                self.last_useful_identity = dict(report_kind=token(row.get('report_kind')),
                    readback_ref=dict(row['readback_ref']), sequence=row['sequence'])
                return True
        return False

    def due_reason(self, now_ns):
        require(type(now_ns) is int and now_ns >= self.started_ns,
            'terminal_parent_clock')
        if self.deadline_ns is not None and now_ns >= self.deadline_ns:
            return 'OPERATION_LIMIT'
        if self.limits['native_seconds'] is not None and \
                self.native_used_ns(now_ns) >= int(self.limits['native_seconds'] * NS):
            return 'CUMULATIVE_NATIVE_LIMIT'
        if self.e_entered_ns is not None and self.e_exited_ns is None:
            if self.limits['early_checkpoint_seconds'] is not None and \
                    self.first_checkpoint_ns is None and now_ns - self.e_entered_ns >= \
                    int(self.limits['early_checkpoint_seconds'] * NS):
                return 'E_EARLY_CHECKPOINT_TIMEOUT'
            if self.limits['semantic_idle_seconds'] is not None and \
                    now_ns - self.last_useful_ns >= int(self.limits['semantic_idle_seconds'] * NS):
                return 'E_SEMANTIC_IDLE_LIMIT'
        return None

    def action(self, now_ns, *, owner_interrupt=False, monitor_failure=False,
            required_failure=False, emergency_failure=False):
        if self.stop_ns is None:
            reason = ('REQUIRED_WITNESS_UNAVAILABLE' if required_failure else
                'REQUIRED_WITNESS_CHANNEL_IO_FAILED' if emergency_failure else
                'MONITOR_FAILURE' if monitor_failure else
                'OWNER_INTERRUPT' if owner_interrupt else self.due_reason(now_ns))
            if reason is not None:
                self.reason, self.stop_ns = reason, now_ns
                return 'INTERRUPT'
        elif self.terminate_ns is None and now_ns - self.stop_ns >= \
                int(self.limits['interrupt_grace_seconds'] * NS):
            self.terminate_ns = now_ns
            return 'TERMINATE'
        elif self.terminate_ns is not None and self.kill_ns is None and now_ns - self.terminate_ns >= \
                int(self.limits['terminate_grace_seconds'] * NS):
            self.kill_ns = now_ns
            return 'KILL'
        return None

    def measurement(self, now_ns):
        return dict(clock='SHARED_HOST_MONOTONIC_NS', clock_mode=self.clock_mode,
            time_limits_enforced={field:self.limits[field] is not None for field in ELAPSED_ONLY_FIELDS},
            started_ns=self.started_ns,
            deadline_ns=self.deadline_ns, elapsed_wall_ns=now_ns-self.started_ns,
            native_elapsed_ns=self.native_used_ns(now_ns), phase=self.phase,
            open_native_spans=sorted(self.native_spans), provider_span=self.provider_span,
            e_call_id=self.e_call_id,
            e_entered_ns=self.e_entered_ns, e_exited_ns=self.e_exited_ns,
            first_checkpoint_ns=self.first_checkpoint_ns,
            last_useful_ns=self.last_useful_ns, last_useful_identity=self.last_useful_identity,
            stop_ns=self.stop_ns, stop_reason=self.reason,
            heartbeat_status_cpu_counter_credit=False)


class EventWriter:
    """Small pinned bridge, installed only after source admission in the child.

    Hooks call this bridge at actual call boundaries. It does not wrap a model,
    choose a route, perform readbacks, accept native results or mint authority.
    """
    def __init__(self, *, started_ns, deadline_ns, run_binding, child_pid=None,
            write=None, emergency_exit=None):
        inherited_clock(started_ns, deadline_ns, time.monotonic_ns())
        require(type(run_binding) is str and re.fullmatch('[0-9a-f]{64}', run_binding),
            'terminal_run_binding')
        self.started_ns, self.deadline_ns = started_ns, deadline_ns
        self.run_binding, self.pid = run_binding, os.getpid() if child_pid is None else child_pid
        require(self.pid == os.getpid(), 'terminal_writer_own_child')
        self.sequence = 0
        # These OS CPU clocks already measure the child's lifetime, including
        # earlier bootstrap/exec work. A newly attached bridge must not reset it.
        self.cpu_started_ns = 0
        self.thread_started_ns = 0
        self.write = (lambda raw: os.write(1, raw)) if write is None else write
        self.emergency_exit = os._exit if emergency_exit is None else emergency_exit

    def emit(self, kind, phase, **details):
        require(kind in KINDS and phase in PHASES, 'terminal_writer_closed_event')
        now = time.monotonic_ns()
        require(self.deadline_ns is None or now < self.deadline_ns or kind in ('PRIMARY_FAILURE',
            'REQUIRED_WITNESS_UNAVAILABLE', 'FINAL'), 'terminal_operation_deadline')
        self.sequence += 1
        row = dict(schema=SCHEMA, child_pid=self.pid, run_binding=self.run_binding,
            operation_started_ns=self.started_ns, sequence=self.sequence,
            kind=kind, phase=phase, at_monotonic_ns=now,
            elapsed_wall_ns=now-self.started_ns,
            elapsed_process_cpu_ns=time.process_time_ns()-self.cpu_started_ns,
            elapsed_main_thread_cpu_ns=time.thread_time_ns()-self.thread_started_ns)
        require(not set(details).intersection(row), 'terminal_writer_reserved_field')
        row.update(details)
        if kind == 'PREVIEW_MESSAGE' or kind == 'INTERACTIVE_STATE' and details.get('interaction_profile') == PREVIEW_PROFILE:
            row['schema'] = PREVIEW_SCHEMA
        if kind == 'PREVIEW_MESSAGE':
            preview_shape(row)
        if kind == 'INTERACTIVE_STATE':
            interactive_shape(row)
        raw = canonical(row) + b'\n'
        require(len(raw) <= LIMITS['event_row_bytes'], 'terminal_writer_event_bound')
        try:
            offset = 0
            while offset < len(raw):
                written = self.write(raw[offset:])
                require(type(written) is int and 0 < written <= len(raw)-offset,
                    'terminal_writer_short_write')
                offset += written
        except BaseException:
            # The exit code is an independent fail-closed emergency channel.
            self.emergency_exit(EMERGENCY_IO_EXIT)
            raise RuntimeError('terminal_emergency_exit_returned') from None
        return row


class CleanupBoundary:
    """One saved stop instant and one signal ledger across every cleanup path.

    A second exception may request cleanup again but cannot restart its clock
    or resend an action already issued to the exact child.
    """
    def __init__(self, *, started_ns, limits):
        self.started_ns = started_ns
        self.limits = dict(limits)
        self.stop_ns = None
        self.signals = []
        self.entries = 0

    def begin(self, now_ns, *, known_stop_ns=None):
        require(type(now_ns) is int and now_ns >= self.started_ns,
            'terminal_cleanup_clock')
        if self.stop_ns is None:
            self.stop_ns = now_ns if known_stop_ns is None else known_stop_ns
            require(type(self.stop_ns) is int and self.started_ns <= self.stop_ns <= now_ns,
                'terminal_cleanup_saved_stop')
        self.entries += 1
        return self.stop_ns

    def end_ns(self):
        require(self.stop_ns is not None, 'terminal_cleanup_not_started')
        seconds = min(self.limits['cleanup_seconds'],
            self.limits['interrupt_grace_seconds'] +
            self.limits['terminate_grace_seconds'] + self.limits['kill_wait_seconds'])
        return self.stop_ns + int(seconds * NS)

    def record_signal(self, action, now_ns):
        require(action in ('INTERRUPT', 'TERMINATE', 'KILL'), 'terminal_cleanup_action')
        if any(row['action'] == action for row in self.signals):
            return False
        self.signals.append(dict(action=action, elapsed_wall_ns=now_ns-self.started_ns))
        return True

    def measurement(self):
        return dict(stop_ns=self.stop_ns, end_ns=None if self.stop_ns is None else self.end_ns(),
            entries=self.entries, signals=list(self.signals), clock_renewal_allowed=False)
