"""One explicit UNKNOWN acknowledgment followed by a fresh Stage08 operation.

The parent pins the selected source, consumes a durable admission reservation,
holds the existing owner lock and reaps its entire process group under one clock.
Import is inert. SOURCE checks must use a separate admitted isolated driver.
"""
import argparse
import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
import types

# Observation only: include startup before admission load in the launch clock.
_LAUNCH_OBSERVED_NS = time.monotonic_ns()
_LAUNCH_CPU_NS = time.process_time_ns()

PROJECT = None  # This kit uses the shared process supervisor through pilot_parent.
CANDIDATE = 'review/stage08_full_minimal_stand_passage/candidate_checkout'
PASSAGE = CANDIDATE + '/review/stage08_full_minimal_stand_passage/v01'
ADMISSION = PASSAGE + '/owner_admission_successor_25.json'
OPERATION = 'e6eb5722-d473-4cbe-bac4-5e068fc67273'
RESERVATION = 'state/stage08_operations/' + OPERATION.replace('-', '') + '.json'
TIMING = PASSAGE + '/supervisor_timing.py'
TIMING_SHA = 'ea0755f5d91a22fed0cb6731f889b0a609e74fa25d7c37cecc9538eb8dfe4730'
REVIEWER = '/root/source52_contract_reviewer'
MAX_REPORT = 64 * 1024 * 1024
RETURN_TAIL = PASSAGE + '/return_after_owner.py'
RETURN_PUBLISHER = 'review/package_direct_plan_return.py'
RETURN_PUBLISHER_SHA = 'c94aafcd966692f389c13694059256639f9cf5d2cc2e496407fc38463008066e'


def require(value, code):
    if not value:raise ValueError(code)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
        allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value if type(value) is bytes else raw(value)).hexdigest()


def path(relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/')),
        'stage08_terminal_owned_path')
    result = PROJECT
    for part in relative.split('/'):
        result /= part
        require(not result.is_symlink(), 'stage08_terminal_symlink')
    require(result.resolve().is_relative_to(PROJECT), 'stage08_terminal_owned_path')
    return result


def read(relative, cap=MAX_REPORT):
    fd = os.open(path(relative), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= cap,
            'stage08_terminal_regular_bound')
        result = stream.read(cap + 1)
    require(len(result) == info.st_size, 'stage08_terminal_read_changed')
    return result


WITNESS_GRAPH_SOURCE_SHA256 = 'dbc7b367c4f12bb65d7abbced57b1f4bb1fed3b94b64fa61ae7452c33f0d93cb'

def ref(value, *, profile_ref=None):
    reference_path = value['path']
    result = read(reference_path)
    require(sha(result) == value['sha256'] and len(result) == value['size_bytes'],
        'stage08_terminal_reference_changed')
    value = json.loads(result)
    if type(value)is dict and value.get('schema') in (
            'radik.g2e.passive_produced_consumer.v02', 'radik.g2e.selected_native_report.v02'):
        # This is a full-witness availability check; a small header alone earns
        # no checkpoint. No application/native authority is reconstructed.
        codec_name='review/stage08_full_minimal_stand_passage/candidate_checkout/app/witness_graph.py'
        codec_raw=read(codec_name)
        require(sha(codec_raw)==WITNESS_GRAPH_SOURCE_SHA256,'stage08_terminal_witness_codec_changed')
        codec=types.ModuleType('radik_parent_witness_graph')
        codec.__file__=str(path(codec_name))
        sys.modules[codec.__name__]=codec
        exec(compile(codec_raw,codec.__file__,'exec',dont_inherit=True),codec.__dict__)
        require(type(profile_ref)is dict,'stage08_terminal_report_profile_required')
        admitted_profile=ref(profile_ref)
        source_identity=sha(json.dumps(admitted_profile['pins'],sort_keys=True,
            separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
        codec.verify_report(path(reference_path).parent.parent,value,
            expected_source_identity=source_identity)
    return value


def put(relative, value, *, replace=False):
    destination = path(relative)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = raw(value) + b'\n'
    require(len(data) <= MAX_REPORT, 'stage08_terminal_write_bound')
    target = destination.with_name(destination.name + '.pending') if replace else destination
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    if replace:os.replace(target, destination)
    fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    require(read(relative) == data, 'stage08_terminal_write_readback')
    return dict(path=relative, sha256=sha(data), size_bytes=len(data))


def validate_return_admission(admission, manifest):
    """Check the future reporting route before any owner reservation or child.

    Only immutable source-reviewed inputs are read here. Actual receipts,
    current observations and the publisher build remain post-owner actions.
    """
    reference=admission['return_review_ref']
    review=ref(reference)
    require(review.get('schema')=='radik.stage08.owner_return_review.v01'
        and review.get('status')=='SOURCE_ACCEPTED_FOR_ONE_STAGE08_OWNER_RETURN'
        and review.get('reviewer')==REVIEWER
        and type(review.get('author')) is str and bool(review['author']) and review['author']!=REVIEWER
        and review.get('operation_id')==OPERATION
        and type(review.get('approved_invocation_count')) is int and review['approved_invocation_count']==1
        and review.get('owner_actual_acceptance')=='PENDING_INDEPENDENT_REVIEW'
        and review.get('public_push_authorized') is False
        and review.get('code_source_pins')==manifest['pins']
        and RETURN_TAIL in manifest['pins'], 'stage08_terminal_return_independent_admission')
    publisher=review['publisher_ref']
    data=read(publisher['path'])
    require(publisher['path']==RETURN_PUBLISHER and publisher['sha256']==RETURN_PUBLISHER_SHA
        and sha(data)==publisher['sha256'] and len(data)==publisher['size_bytes'],
        'stage08_terminal_return_publisher_changed')
    roots=review['evidence_roots']
    require(type(roots) is list and len(roots)==3 and set(roots)=={
        admission['terminal_directory'],admission['evidence_directory'],
        'workspace/stage08_' + OPERATION.replace('-', '')},
        'stage08_terminal_return_evidence_scope')
    observations=review['current_observation_paths']
    require(type(observations) is list and set(observations)<={
        'state/console_model_turns.json',RESERVATION,'workspace/owner_documents/state/dynamic_tasks.json',
        'state/stage08_refresh_operations/' + OPERATION.replace('-', '') + '.json'},
        'stage08_terminal_return_observation_scope')
    metadata=review['metadata_refs']
    require(type(metadata) is list and len(metadata)<=4096
        and type(review['basis']) is dict and type(review['prior_archives']) is list,
        'stage08_terminal_return_metadata_scope')
    dependent_paths={ADMISSION,reference['path'],admission['command_review_ref']['path'],
        admission['terminal_directory']+'/receipt.json',RESERVATION,*observations}
    for item in metadata:
        require(item['path'] not in dependent_paths,'stage08_terminal_return_metadata_cycle_or_mutable')
        data=read(item['path'])
        require(sha(data)==item['sha256'] and len(data)==item['size_bytes'],
            'stage08_terminal_return_metadata_changed')


def load_owner_gate(manifest):
    profile_path = CANDIDATE + '/config/stage08_profile.py'
    profile_raw = read(profile_path)
    require(sha(profile_raw) == manifest['pins'].get(profile_path), 'stage08_terminal_profile_gate_changed')
    profile = types.ModuleType('stage08_parent_shared_owner_gate')
    profile.__file__ = str(path(profile_path))
    exec(compile(profile_raw, profile.__file__, 'exec'), profile.__dict__)
    profile.REAL_PROJECT = PROJECT
    return profile


def load(admission_ref, consent, refresh_consent=None, *, ack_unknown=None, ack_consent=None):
    require(admission_ref['path'] == ADMISSION, 'stage08_terminal_admission_path')
    admission = ref(admission_ref)
    manifest = ref(admission['profile_ref'])
    review = ref(manifest['source_review_ref'])
    require(review.get('reviewer') == REVIEWER
        and type(review.get('author')) is str and bool(review['author'].strip()) and review['author'] != REVIEWER
        and review.get('status') == 'STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION'
        and review.get('pins') == manifest['pins'], 'stage08_terminal_independent_admission')
    for relative, expected in manifest['pins'].items():
        require(sha(read(relative)) == expected, 'stage08_terminal_source_changed')
    profile = load_owner_gate(manifest)
    admission, selected = profile.validate_owner_admission(PROJECT, admission_ref, consent=consent,
        refresh_consent=refresh_consent)
    require(profile.ADMISSION == ADMISSION and profile.OPERATION == OPERATION
        and profile.RESERVATION == RESERVATION and selected['manifest'] == manifest,
        'stage08_terminal_child_gate_identity')
    if admission.get('ack_mode') in ('ALREADY_ACKNOWLEDGED', profile.ACKNOWLEDGED_BASELINE_MODE):
        require(ack_unknown is None and ack_consent is None, 'stage08_existing_ACK_no_reack_flags')
    else:
        require(ack_unknown == admission['ack_selected_attempt_id']
            and ack_consent == admission['ack_consent'] == admission['ack_proposal_ref']['sha256'],
            'stage08_explicit_ACK_consent_required')
    validate_return_admission(admission,manifest)
    for reference in profile.action_dependency_refs(admission, manifest):
        data = read(reference['path'])
        require(sha(data) == reference['sha256'] and len(data) == reference['size_bytes'],
            'stage08_terminal_preserved_guard_changed')
    limits = admission['limits']
    require(limits.get('clock_mode') == 'ELAPSED_ONLY'
        and all(limits.get(field) is None for field in ('operation_seconds', 'native_seconds',
            'early_checkpoint_seconds', 'semantic_idle_seconds'))
        and limits['model_seconds'] == (6000 if admission['schema'] in ('radik.stage08.owner_admission.v02', profile.OWNER_DEPENDENCY_SCHEMA,profile.OWNER_PARTITIONED_SCHEMA) else 600)
        and limits['cleanup_seconds'] == 30,
        'stage08_terminal_budget')
    timing_raw = read(TIMING)
    require(sha(timing_raw) == TIMING_SHA, 'stage08_terminal_clock_changed')
    timing = types.ModuleType('stage08_owner_timing')
    timing.__file__ = str(path(TIMING))
    exec(compile(timing_raw, timing.__file__, 'exec'), timing.__dict__)
    timing.LIMITS = dict(timing.LIMITS, **limits)
    return admission, timing


def check_owner_auth(admission, *, admission_ref=None, lock_fd=None, started_ns=None):
    """Check AUTH before the Stage08 reservation.

    The ordinary no-context call only reads the existing grant. The explicit
    owner branch requires the admitted consent, held lock and original clock;
    its bounded refresh allowance is shared with the later child operation.
    """
    manifest = ref(admission['profile_ref'])
    refresh_ref = admission.get('refresh_policy_ref')
    require(type(refresh_ref) is dict and refresh_ref == manifest.get('refresh_policy_ref')
        and admission.get('refresh_consent') == refresh_ref.get('sha256'),
        'stage08_terminal_refresh_policy_binding')
    ref(refresh_ref)
    auth_review_ref = manifest.get('auth_only_review_ref')
    require(type(auth_review_ref) is dict
        and auth_review_ref.get('path') == PASSAGE + '/auth_only_source_review_25.json'
        and admission.get('auth_only_review_ref') == auth_review_ref,
        'stage08_terminal_AUTH_review_binding')
    # The future admission and manifest bind the exact independent AUTH review.
    # The helper also validates that fixed review before importing PlanAuth.
    ref(auth_review_ref)
    relative = CANDIDATE + '/config/plan_auth_only.py'
    source = read(relative)
    require(sha(source) == manifest['pins'].get(relative), 'stage08_terminal_AUTH_helper_changed')
    module = types.ModuleType('stage08_parent_existing_plan_grant')
    module.__file__ = str(path(relative))
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
    minimum = 120
    began = int(time.time())
    if admission_ref is None:
        require(lock_fd is None and started_ns is None, 'stage08_readonly_AUTH_context')
        result = module.check_existing(PROJECT, path(CANDIDATE), minimum_validity_seconds=minimum)
    else:
        require(type(lock_fd) is int and lock_fd >= 0 and type(started_ns) is int
            and 0 <= started_ns <= time.monotonic_ns(), 'stage08_owner_AUTH_context')
        print('STAGE08 ' + json.dumps(dict(kind='AUTH_PREFLIGHT_START',
            maximum_refresh_attempts=2, maximum_refresh_seconds=60,
            operation_clock_mode='ELAPSED_ONLY', owner_reservation_created=False),
            sort_keys=True), flush=True)
        result = module.check_for_owner(PROJECT, path(CANDIDATE), admission_ref=admission_ref,
            consent=admission['save_consent'], refresh_consent=admission['refresh_consent'],
            lock_fd=lock_fd, started_ns=started_ns, minimum_validity_seconds=minimum)
    fields = ('status', 'operation', 'grant_present', 'required_scopes_present', 'expires_at',
        'observed_at', 'remaining_seconds', 'minimum_validity_seconds', 'current_grant_usable', 'eligible')
    require(type(result) is dict and all(name in result for name in fields),
        'stage08_terminal_AUTH_diagnostic_shape')
    diagnostic = {name: result[name] for name in fields}
    require(all(type(diagnostic[name]) is str
            and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', diagnostic[name]) for name in ('status', 'operation'))
        and all(diagnostic[name] is None or type(diagnostic[name]) is bool
            for name in ('grant_present', 'required_scopes_present', 'current_grant_usable'))
        and type(diagnostic['eligible']) is bool
        and type(diagnostic['minimum_validity_seconds']) is int
        and diagnostic['minimum_validity_seconds'] == minimum
        and type(diagnostic['observed_at']) is int and began <= diagnostic['observed_at'] <= int(time.time())
        and all(diagnostic[name] is None or type(diagnostic[name]) is int
            for name in ('expires_at', 'remaining_seconds')), 'stage08_terminal_AUTH_diagnostic_fields')
    # Only this fixed projection reaches stdout or a future owner receipt.
    # Missing expiry/scope details stay unknown; no connection identity is exposed.
    print('STAGE08 ' + json.dumps(dict(kind='AUTH_PRECHECK', **diagnostic), sort_keys=True), flush=True)
    eligible = (diagnostic['eligible'] and diagnostic['status'] == 'OWN_PLAN_GRANT_VERIFIED'
        and diagnostic['grant_present'] is True and diagnostic['required_scopes_present'] is True
        and diagnostic['current_grant_usable'] is True
        and type(diagnostic['expires_at']) is int
        and diagnostic['remaining_seconds'] == diagnostic['expires_at'] - diagnostic['observed_at']
        and diagnostic['expires_at'] >= int(time.time()) + minimum)
    if not eligible:
        error = ValueError('stage08_existing_grant_not_eligible')
        error.stage08_AUTH_diagnostic = diagnostic
        raise error
    return diagnostic


def precheck_failure_path():
    return 'state/stage08_refresh_operations/' + OPERATION.replace('-', '') + '/preflight_failure.json'


def record_precheck_failure(error, *, admission_ref, started_ns, observed_ns=None, phase=None):
    """Persist only curated first-cause facts before releasing the owner lock.

    Exclusive creation retains the first record on re-entry. Missing or invalid
    HTTP cleanup observations are unknown, never evidence of worker closure.
    This function does not reserve or create an owner scenario directory.
    """
    observed = time.monotonic_ns() if observed_ns is None else observed_ns
    require(type(started_ns) is int and type(observed) is int and 0 <= started_ns <= observed,
        'stage08_precheck_failure_clock')
    name = type(error).__name__
    error_class = name if name.isidentifier() and len(name) <= 80 else 'BaseException'
    candidate = getattr(error, 'code', None)
    if candidate is None and error.args and type(error.args[0]) is str:
        candidate = error.args[0]
    code = (candidate if type(candidate) is str
        and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', candidate)
        else 'OWNER_INTERRUPT' if isinstance(error, KeyboardInterrupt) else 'stage08_AUTH_precheck_failure')
    value = dict(schema='radik.stage08.owner_AUTH_preflight_failure.v02',
        owner_operation_id=OPERATION, admission_ref=admission_ref, operation_started_ns=started_ns,
        observed_monotonic_ns=observed, first_failure=dict(code=code, error_class=error_class,
            at_monotonic_ns=observed),
        automatic_retry=False, owner_scenario_started=False, lock_release_pending=True,
        AUTH_http_cleanup=dict(closure_state='UNKNOWN_NOT_OBSERVED'),
        AUTH_diagnostic=None)
    value['refresh_entry_ref']=None
    value['clock_origin']='UNAVAILABLE'
    try:
        admission=ref(admission_ref)
        manifest=ref(admission['profile_ref'])
        relative=CANDIDATE+'/config/stage08_refresh.py'
        source=read(relative)
        require(sha(source)==manifest['pins'].get(relative),'stage08_failure_refresh_source_changed')
        refresh=types.ModuleType('stage08_parent_failure_clock')
        refresh.__file__=str(path(relative))
        exec(compile(source,refresh.__file__,'exec'),refresh.__dict__)
        entry=refresh.RefreshController.failure_entry_ref(PROJECT,admission_ref,admission,started_ns)
        value['refresh_entry_ref']=entry
        value['clock_origin']='NO_PROSPECTIVE_ENTRY' if entry is None else 'RECORDED_ENTRY_BOOT'
    except BaseException:
        # Clock-domain projection is secondary; retain the original AUTH cause.
        # An unverified prospective domain cannot authorize a later rebase.
        value['clock_binding_secondary']='stage08_precheck_clock_binding_unavailable'
    cleanup = getattr(error, 'auth_http_cleanup', None)
    keys = {'first_failure_monotonic_ns', 'cleanup_deadline_monotonic_ns', 'caller_cancelled',
        'worker_finished', 'worker_joined', 'closure_state', 'secondary_cleanup_errors'}
    phases = {'SOCKET_SHUTDOWN', 'CONNECTION_CLOSE', 'RESPONSE_CLOSE', 'CANCEL_EVENT', 'CALLER_CLOSE',
        'WORKER_JOIN', 'WORKER_CLOSURE', 'CLEANUP_OBSERVATION', 'CALLER_CLEANUP'}
    valid = (type(cleanup) is dict and set(cleanup) == keys
        and type(cleanup['first_failure_monotonic_ns']) is int
        and started_ns <= cleanup['first_failure_monotonic_ns'] <= observed
        and type(cleanup['cleanup_deadline_monotonic_ns']) is int
        and 0 <= cleanup['cleanup_deadline_monotonic_ns'] <= cleanup['first_failure_monotonic_ns'] + 30*10**9
        and all(type(cleanup[key]) is bool for key in ('caller_cancelled', 'worker_finished', 'worker_joined'))
        and cleanup['closure_state'] in ('COMPLETE', 'UNKNOWN')
        and (cleanup['closure_state'] != 'COMPLETE' or cleanup['worker_finished'] and cleanup['worker_joined'])
        and type(cleanup['secondary_cleanup_errors']) is list and len(cleanup['secondary_cleanup_errors']) <= 8
        and all(type(row) is dict and set(row) == {'phase', 'error_class'}
            and type(row['phase']) is str and row['phase'] in phases and type(row['error_class']) is str
            and row['error_class'].isidentifier() and len(row['error_class']) <= 80
            for row in cleanup['secondary_cleanup_errors']))
    if valid:
        value['AUTH_http_cleanup'] = dict(cleanup,
            secondary_cleanup_errors=[dict(row) for row in cleanup['secondary_cleanup_errors']])
        value['first_failure']['at_monotonic_ns'] = cleanup['first_failure_monotonic_ns']
    elif cleanup is not None:
        value['AUTH_http_cleanup']['observation_rejected'] = True
    diagnostic = getattr(error, 'stage08_AUTH_diagnostic', None)
    fields = {'status', 'operation', 'grant_present', 'required_scopes_present', 'expires_at',
        'observed_at', 'remaining_seconds', 'minimum_validity_seconds', 'current_grant_usable', 'eligible'}
    if (type(diagnostic) is dict and set(diagnostic) == fields
            and all(type(diagnostic[key]) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', diagnostic[key])
                for key in ('status', 'operation'))
            and all(diagnostic[key] is None or type(diagnostic[key]) is bool
                for key in ('grant_present', 'required_scopes_present', 'current_grant_usable'))
            and diagnostic['eligible'] is False and type(diagnostic['eligible']) is bool
            and type(diagnostic['minimum_validity_seconds']) is int and diagnostic['minimum_validity_seconds'] == 120
            and type(diagnostic['observed_at']) is int and 0 <= diagnostic['observed_at'] <= int(time.time())
            and all(diagnostic[key] is None or type(diagnostic[key]) is int
                for key in ('expires_at', 'remaining_seconds'))):
        value['AUTH_diagnostic'] = dict(diagnostic)
    require(phase in (None,'LOCKED_ADMISSION','AUTH_PREFLIGHT','ACK'), 'stage08_precheck_phase')
    if phase is not None:value['precheck_phase']=phase
    require(len(raw(value)) <= 16384, 'stage08_precheck_failure_public_bound')
    destination=precheck_failure_path()
    if path(destination).exists():
        folder=path(destination).parent
        names=sorted(p.name for p in folder.iterdir() if re.fullmatch('preflight_failure_[0-9]{6}.json',p.name))
        require(names==['preflight_failure_%06d.json'%n for n in range(1,len(names)+1)],
            'stage08_precheck_failure_sequence')
        destination=destination.removesuffix('/preflight_failure.json')+'/preflight_failure_%06d.json'%(len(names)+1)
    return put(destination, value)


class FailureRecorder:
    """Keep the first cause immutable and retain separate bounded diagnostics."""
    def __init__(self, *, receipt, cleanup, started_ns, persist_primary, persist_secondary, console):
        self.receipt, self.cleanup, self.started_ns = receipt, cleanup, started_ns
        self.persist_primary, self.persist_secondary, self.console = persist_primary, persist_secondary, console
        self.diagnostics = dict(schema='radik.stage08.secondary_failure_diagnostics.v01',
            records=[], maximum_records=32, total_observed_records=0, omitted_records=0, first_failure_replaced=False,
            cleanup_deadline_renewed=False)

    @staticmethod
    def token(value, fallback):
        return value if type(value) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', value) else fallback

    def _secondary(self, code, error_class, diagnostic=None):
        primary = self.receipt['first_failure']
        self.diagnostics['total_observed_records'] += 1
        row = dict(sequence=self.diagnostics['total_observed_records'],
            code=self.token(code, 'stage08_secondary_failure'),
            error_class=self.token(error_class, 'RuntimeError'), observed_at_monotonic_ns=time.monotonic_ns(),
            first_failure_sha256=sha(primary), cleanup_stop_ns=self.cleanup.stop_ns,
            cleanup_deadline_ns=self.cleanup.end_ns())
        if diagnostic is not None and type(diagnostic.get('errno')) is int:
            row['errno'] = diagnostic['errno']
        if len(self.diagnostics['records']) < self.diagnostics['maximum_records']:
            self.diagnostics['records'].append(row)
        else:
            self.diagnostics['omitted_records'] += 1
        self.receipt['secondary_failure_diagnostics'] = self.diagnostics
        try:
            reference = self.persist_secondary(self.diagnostics)
            require(type(reference) is dict and {'path', 'sha256', 'size_bytes'} <= set(reference),
                'stage08_secondary_diagnostic_reference')
            self.receipt['secondary_failure_diagnostics_ref'] = reference
            self.receipt['secondary_failure_diagnostics_persisted'] = True
        except BaseException as error:
            self.receipt.pop('secondary_failure_diagnostics_ref', None)
            self.receipt['secondary_failure_diagnostics_persisted'] = False
            self.receipt['secondary_failure_persistence_error_class'] = type(error).__name__
        try:
            self.console.secondary(row,
                persisted=self.receipt['secondary_failure_diagnostics_persisted'])
        except BaseException as error:
            self.receipt['secondary_failure_display_error_class'] = type(error).__name__

    def __call__(self, code, error_class='RuntimeError', at_ns=None, *, diagnostic=None):
        if self.receipt['first_failure'] is not None:
            self._secondary(code, error_class, diagnostic)
            return
        observed = time.monotonic_ns()
        stop = observed if at_ns is None else at_ns
        require(self.started_ns <= stop <= observed, 'stage08_terminal_first_failure_clock')
        self.cleanup.begin(observed, known_stop_ns=stop)
        self.receipt['first_failure'] = dict(phase='STAGE08_OWNER_TERMINAL',
            code=self.token(code, 'stage08_terminal_failure'),
            error_class=self.token(error_class, 'RuntimeError'), at_monotonic_ns=stop)
        try:
            self.persist_primary(self.receipt['first_failure'])
            self.receipt['primary_failure_persisted'] = True
        except BaseException as error:
            self.receipt['primary_failure_persisted'] = False
            self.receipt['failure_persistence_error_class'] = type(error).__name__
            self._secondary('stage08_primary_failure_persistence_failed', type(error).__name__)
        try:
            self.console.failure(self.receipt['first_failure'],
                persisted=self.receipt['primary_failure_persisted'])
        except BaseException as error:
            self.receipt['failure_display_error_class'] = type(error).__name__
            self._secondary('stage08_primary_failure_display_failed', type(error).__name__)

    def exception(self, code, error):
        self(code, type(error).__name__, diagnostic=dict(errno=getattr(error, 'errno', None)))


def cleanup_exception(fail, code, error):
    if isinstance(fail, FailureRecorder):
        fail.exception(code, error)
    else:
        fail(code, type(error).__name__)


def guarded_terminal_display(write, fail, code):
    """A broken final display is evidence, never a replacement exception."""
    try:
        write()
        return True
    except BaseException as error:
        cleanup_exception(fail, code, error)
        return False


def cleanup_group(child, cleanup, fail, *, cooperative_until_ns=None):
    """Confirm the exact child's reap and group absence under one saved deadline.

    A failed probe or signal is evidence, not a reason to abandon all remaining
    confirmation. Every retry below is a nonblocking OS observation; signals
    retain their existing once-only schedule and no cleanup clock is renewed.
    """
    if child is None:
        return dict(children_reaped=True, process_group_closed=True, child_exit_code=None)
    group, deadline = child.pid, cleanup.end_ns()
    observed = dict(child_exit_code=None, child_reap_observed_ns=None,
        group_present=None, group_observed_ns=None, cleanup_deadline_ns=deadline)
    def observe():
        try:
            code = child.poll()
            if code is not None:
                observed.update(child_exit_code=code, child_reap_observed_ns=time.monotonic_ns())
        except BaseException as error:
            cleanup_exception(fail, 'stage08_cleanup_poll_failed', error)
            try:
                code = child.wait(timeout=0)
                observed.update(child_exit_code=code, child_reap_observed_ns=time.monotonic_ns())
            except subprocess.TimeoutExpired:
                pass
            except BaseException as wait_error:
                cleanup_exception(fail, 'stage08_cleanup_nonblocking_wait_failed', wait_error)
        try:
            os.killpg(group, 0)
            observed.update(group_present=True, group_observed_ns=time.monotonic_ns())
        except ProcessLookupError:
            observed.update(group_present=False, group_observed_ns=time.monotonic_ns())
        except BaseException as error:
            observed.update(group_present=None, group_observed_ns=time.monotonic_ns())
            cleanup_exception(fail, 'stage08_cleanup_group_probe_failed', error)
        return observed['child_exit_code'] is not None and observed['group_present'] is False
    cooperative_offset = 0
    if cooperative_until_ns is not None:
        require(type(cooperative_until_ns) is int and cleanup.stop_ns <= cooperative_until_ns
            <= min(deadline, cleanup.stop_ns + 2_000_000_000), 'stage08_cleanup_cooperative_bound')
        cooperative_offset = (cooperative_until_ns-cleanup.stop_ns)/10**9
    observed['cooperative_until_ns'] = cooperative_until_ns
    schedule = (('INTERRUPT', signal.SIGINT, cooperative_offset),
        ('TERMINATE', signal.SIGTERM, cleanup.limits['interrupt_grace_seconds']),
        ('KILL', signal.SIGKILL, cleanup.limits['interrupt_grace_seconds']+cleanup.limits['terminate_grace_seconds']))
    next_signal = 0
    while True:
        if observe(): break
        now = time.monotonic_ns()
        if now >= deadline: break
        if next_signal < len(schedule):
            action, number, offset = schedule[next_signal]
            due = cleanup.stop_ns+int(offset*10**9)
            if now >= due:
                next_signal += 1
                try:
                    if cleanup.record_signal(action, now): os.killpg(group, number)
                except ProcessLookupError:
                    pass
                except BaseException as error:
                    cleanup_exception(fail, 'stage08_cleanup_signal_failed', error)
                continue
        until = deadline if next_signal == len(schedule) else min(deadline,
            cleanup.stop_ns+int(schedule[next_signal][2]*10**9))
        try: time.sleep(min(0.05, max(0, (until-time.monotonic_ns())/10**9)))
        except BaseException as error: cleanup_exception(fail, 'stage08_cleanup_wait_interrupted', error)
    result = dict(child_exit_code=observed['child_exit_code'],
        children_reaped=observed['child_exit_code'] is not None,
        process_group_closed=observed['group_present'] is False,
        cleanup_confirmation=observed)
    if not result['children_reaped']: fail('stage08_child_not_reaped')
    if not result['children_reaped'] or not result['process_group_closed']:
        fail('stage08_process_cleanup_incomplete')
    return result


class ConsoleProgress:
    """Display only parent facts and validated event metadata, never raw output.

    Display ticks do not call Deadline.event and cannot grant semantic progress.
    Child CPU is the last reported sample, with its age shown explicitly.
    """
    def __init__(self, *, clock, output_paths, interval_seconds=None, write=None,
            interactive=None, owner_operation_id=None, run_id=None, preview=False, escape_text=None, preview_reader=None, preview_evidence=None):
        self.clock = clock
        self.started_cpu_ns = time.process_time_ns()
        self.output_paths = {name: str(value) for name, value in output_paths.items()}
        self.interval_ns = int((clock.limits['status_seconds'] if interval_seconds is None
            else interval_seconds) * 10**9)
        require(self.interval_ns > 0, 'stage08_terminal_display_interval')
        self.next_ns = clock.started_ns + self.interval_ns
        self.last_child_observed_ns = self.last_child_sample_ns = self.last_child_cpu_ns = None
        require(type(preview) is bool and (not preview or callable(escape_text) and callable(preview_reader)
            and type(preview_evidence) is str), 'preview_parent_renderer')
        self.preview, self.escape_text, self.ready_displayed = preview, escape_text, False
        self.preview_reader, self.preview_evidence = preview_reader, preview_evidence
        self.write = write if write is not None else self._write_preview if preview else self._write
        self.interactive = interactive
        self.owner_operation_id, self.run_id = owner_operation_id, run_id

    @staticmethod
    def _write(value):
        print('STAGE08 ' + json.dumps(value, sort_keys=True, ensure_ascii=False), flush=True)
        if value.get('kind') == 'INTERACTIVE_STATE':
            print(value['message'], flush=True)
            if value['state'] == 'READY':
                print('Пример: ' + json.dumps(value['example'], ensure_ascii=False), flush=True)
                print('Выход: ' + json.dumps(value['exit'], ensure_ascii=False), flush=True)

    def _write_preview(self, value):
        kind = value.get('kind')
        if kind == 'PREVIEW_MESSAGE':
            for line in self.escape_text(value['text']).split('\n'):
                print('│ '+line, flush=True)
        elif kind == 'START':
            print('Радик: подготовка; готовность ребёнка ещё не подтверждена.', flush=True)
        elif kind == 'INTERACTIVE_STATE':
            if value['state'] == 'READY' and not self.ready_displayed:
                self.ready_displayed = True
                print('Радик готов. Можно вводить новую задачу.', flush=True)
            elif value['state'] == 'COMMAND_STARTED' and value['action'] == 'submit':
                print('Задание подтверждено. Проверяю выбранные материалы и память.', flush=True)
            elif value['state'] == 'CLOSING':
                print('Закрываю сеанс и сохраняю его состояние.', flush=True)
        elif kind == 'STATUS':
            if value.get('state') == 'WAITING_FOR_INPUT':
                print('Ожидаю ваш ввод; задача не вычисляется.', flush=True)
            else:
                print('Работа продолжается; прошедшее время: '+str(round(value.get('wall_seconds', 0),1))+' с.', flush=True)
        elif kind == 'PHASE' and value.get('phase') == 'PROVIDER':
            print('Ожидаю данные от провайдера (HTTP/SSE).' if value['transition'] == 'PHASE_ENTER'
                else 'Ожидание провайдера завершено; проверяю итог.', flush=True)
        elif kind == 'PRIMARY_FAILURE':
            print('Первичный отказ: '+self.escape_text(str(value['code']))+' / '+self.escape_text(str(value['error_class']))+
                '; durable='+str(value['durable_first_failure_recorded'])+'. Автоматического повтора нет.', flush=True)
        elif kind == 'SECONDARY_FAILURE':
            print('Дополнительная диагностика: '+self.escape_text(str(value['code']))+
                '; durable='+str(value['durable_diagnostic_recorded'])+'. Первая причина не заменена.', flush=True)
        elif kind in ('CHILD_CLOSED', 'CLOSED'):
            print('Закрытие: '+self.escape_text(str(value.get('display_state', value.get('status','UNKNOWN')))), flush=True)

    @staticmethod
    def _label(value, fallback):
        return value if type(value) is str and re.fullmatch('[A-Za-z0-9_:./-]{1,160}', value) else fallback

    def start(self):
        limits = self.clock.limits
        self.write(dict(kind='START', output_paths=self.output_paths,
            display_state='PREPARING' if self.interactive is not None else None,
            readiness='NOT_YET_OBSERVED_FROM_CHILD',
            clock_mode=self.clock.clock_mode,
            limits_seconds={name: limits[name] for name in ('operation_seconds', 'native_seconds',
                'cleanup_seconds', 'early_checkpoint_seconds', 'semantic_idle_seconds')},
            model_attempt_limit_seconds=limits.get('model_seconds'),
            status_interval_seconds=self.interval_ns/10**9, raw_child_output_displayed=False))

    def validate_event(self, event):
        if event.get('schema') == 'radik.p28.owner_event.v03':
            require(self.preview, 'preview_parent_profile_required')
        if event['kind'] == 'PREVIEW_MESSAGE':
            require(self.preview, 'preview_parent_profile_required')
        if event['kind'] == 'INTERACTIVE_STATE':
            require(self.interactive is not None, 'stage08_terminal_interactive_route_required')
        if self.interactive is not None:
            self.interactive.validate(event)

    def observation(self, now_ns):
        return None if self.interactive is None else self.interactive.measurement(now_ns)

    def event(self, event, *, observed_ns, readback_verified, semantic_progress_credited):
        self.last_child_observed_ns = observed_ns
        self.last_child_sample_ns = event['at_monotonic_ns']
        self.last_child_cpu_ns = event['elapsed_process_cpu_ns']
        if self.interactive is not None:
            self.interactive.event(event)
        if self.preview and event['kind']=='STATUS'and type(event.get('stage'))is str:
            self.write(dict(kind='ACTIVITY',stage=event['stage'],event_sequence=event['sequence'],
                **{key:event[key]for key in('role','task_id','reservation_id','product_sha256')if key in event}))
        if event['kind'] == 'PREVIEW_MESSAGE':
            text = event['text']
            if 'readback_ref' in event:
                require(readback_verified and event['readback_ref']['path'].startswith(
                    self.preview_evidence + '/preview_display_'), 'preview_parent_display_reference_scope')
                wrapper = self.preview_reader(event['readback_ref'])
                require(type(wrapper) is dict and set(wrapper) == {'classification', 'type', 'body'}
                    and wrapper['classification'] == 'PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
                    and wrapper['type'] == 'builtins.dict' and type(wrapper['body']) is dict,
                    'preview_parent_display_envelope')
                value = wrapper['body']
                require(value.get('schema') == 'radik.local_preview.display.v01'
                    and set(value) == {'schema', 'message_type', 'text', 'task_id', 'role'}
                    and value['message_type'] == event['message_type']
                    and value['task_id'] == event['task_id'] and value['role'] == event['role']
                    and type(value['text']) is str and len(value['text'].encode('utf-8')) <= 8388608,
                    'preview_parent_exact_display_body')
                text = value['text']
            self.write(dict(kind='PREVIEW_MESSAGE', text=text, message_type=event['message_type'],
                task_id=event['task_id'],role=event['role'],event_sequence=event['sequence']))
        if event['kind'] == 'INTERACTIVE_STATE':
            messages = dict(READY='Радик готов. Ожидаю задачу/команду.',
                INPUT_RECEIVED='Ввод получен. Проверяю команду.',
                COMMAND_STARTED='Выполняю команду: ' + str(event['action']),
                COMMAND_FINISHED='Команда завершена: ' + str(event['action']),
                CLOSING='Завершаю сеанс. Сохраняю результаты и закрываю процессы.')
            value = dict(kind='INTERACTIVE_STATE', state=event['state'],
                input_ordinal=event['input_ordinal'], action=event['action'], input_kind=event['input_kind'],
                owner_operation_id=event['owner_operation_id'], run_id=event['run_id'],
                child_pid=event['child_pid'], run_binding=event['run_binding'],
                event_sequence=event['sequence'], child_at_monotonic_ns=event['at_monotonic_ns'],
                parent_observed_ns=observed_ns, semantic_progress_credited=False,
                message=messages[event['state']], input_format='LOCAL_PREVIEW_MULTILINE_UTF8_V01' if self.preview else 'ACTION_PARAMETERS_JSON_V01')
            if event['state'] == 'READY' and not self.preview:
                value.update(example=dict(action='create-primary', parameters=dict(sources='comparison')),
                    exit=dict(action='exit', parameters={}))
            self.write(value)
        if event['kind'] in ('PHASE_ENTER', 'PHASE_EXIT', 'E_ENTER', 'E_EXIT'):
            self.write(dict(kind='PHASE', transition=event['kind'], phase=event['phase'],
                event_sequence=event['sequence'], wall_seconds=(observed_ns-self.clock.started_ns)/10**9))
        if event['kind'] == 'REPORT_READBACK_ACK' and readback_verified:
            self.write(dict(kind='CHECKPOINT_COMPLETED', phase=event['phase'],
                label=self._label(event.get('report_kind', event.get('milestone')), 'verified_readback'),
                event_sequence=event['sequence'], readback_verified=True,
                semantic_progress_credited=semantic_progress_credited))

    def periodic(self, now_ns):
        if now_ns < self.next_ns:
            return
        self.next_ns = now_ns + self.interval_ns
        if self.interactive is not None and self.interactive.state == 'READY':
            self.write(dict(kind='STATUS', phase='WAITING_FOR_INPUT', state='WAITING_FOR_INPUT',
                wall_seconds=(now_ns-self.clock.started_ns)/10**9,
                waiting_wall_seconds=(now_ns-self.interactive.ready['at_monotonic_ns'])/10**9,
                wall_scope='SESSION_ELAPSED_INCLUDING_HUMAN_WAIT',
                child_CPU_sample_hidden_while_waiting=True, semantic_progress_credited=False,
                message='Ожидаю ввод владельца. Команда не выполняется.'))
            return
        native = self.clock.native_used_ns(now_ns)
        self.write(dict(kind='STATUS', phase=self.clock.phase,
            display_state=None if self.interactive is None else self.interactive.state,
            wall_seconds=(now_ns-self.clock.started_ns)/10**9,
            parent_cpu_seconds=(time.process_time_ns()-self.started_cpu_ns)/10**9,
            child_cpu_seconds_last_observed=None if self.last_child_cpu_ns is None else self.last_child_cpu_ns/10**9,
            last_child_observation_age_seconds=None if self.last_child_observed_ns is None
                else (now_ns-self.last_child_observed_ns)/10**9,
            child_cpu_sample_age_seconds=None if self.last_child_sample_ns is None
                else (now_ns-self.last_child_sample_ns)/10**9,
            native_seconds=native/10**9,
            remaining_operation_seconds=None if self.clock.deadline_ns is None else
                max(0, self.clock.deadline_ns-now_ns)/10**9,
            remaining_native_seconds=None if self.clock.limits['native_seconds'] is None else
                max(0, self.clock.limits['native_seconds']-native/10**9),
            clock_mode=self.clock.clock_mode,
            semantic_progress_credited=False))

    def failure(self, value, *, persisted):
        if self.interactive is not None:
            self.interactive.state = 'FAILED'
        self.write(dict(kind='PRIMARY_FAILURE', phase=self._label(value['phase'], 'OWNER_TERMINAL'),
            code=self._label(value['code'], 'stage08_terminal_failure'),
            error_class=self._label(value['error_class'], 'RuntimeError'),
            first_failure_at_monotonic_ns=value['at_monotonic_ns'],
            durable_first_failure_recorded=persisted, automatic_retry=False))

    def secondary(self, value, *, persisted):
        self.write(dict(kind='SECONDARY_FAILURE', code=value['code'], error_class=value['error_class'],
            sequence=value['sequence'], durable_diagnostic_recorded=persisted,
            first_failure_unchanged=True, cleanup_deadline_unchanged=True))

    def closed(self, receipt, *, final_receipt_persisted=None, final_reservation_persisted=None):
        value = dict(kind='CHILD_CLOSED', status=receipt['status'],
            child_exit_code=receipt.get('child_exit_code'), children_reaped=receipt['children_reaped'],
            process_group_closed=receipt['process_group_closed'],
            lock_released=receipt.get('lock_released'),
            wall_seconds=receipt['elapsed_wall_ns']/10**9,
            return_packaging_started=False)
        if final_receipt_persisted is not None:
            value['final_receipt_persisted'] = final_receipt_persisted
        if final_reservation_persisted is not None:
            value['final_reservation_persisted'] = final_reservation_persisted
        if self.interactive is not None:
            persisted = final_receipt_persisted is True and final_reservation_persisted is True
            closed = receipt['children_reaped'] and receipt['process_group_closed'] and receipt.get('lock_released')
            value.update(display_state='CLOSED' if persisted and closed else 'CLOSURE_NOT_CONFIRMED',
                observation=self.observation(time.monotonic_ns()))
        self.write(value)


def supervise_child(*, child, timing, clock, cleanup, run_binding, receipt,
        output_paths, readback, persist, fail, console):
    """Monitor an already spawned child and close its exact process group.

    This shared stdlib control creates no admission, child command, reservation,
    model operation or effect permission. The admitted caller owns those steps.
    Independent controls may use it with real stdlib children and their own
    isolated I/O, without constructing a Stage08 owner admission.
    """
    selector = None
    outputs, totals, raw_eof = {}, {}, {}
    started = clock.started_ns
    cooperative_until_ns = None
    require(set(output_paths) == {'stdout', 'stderr'}, 'stage08_terminal_output_paths')
    try:
        selector = selectors.DefaultSelector()
        buffers = {child.stdout: bytearray(), child.stderr: bytearray()}
        totals = {child.stdout: 0, child.stderr: 0}
        for name, stream in (('stdout', child.stdout), ('stderr', child.stderr)):
            outputs[stream] = open(output_paths[name], 'xb')
            raw_eof[stream] = False
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ)
        last_sequence, final = 0, None
        while selector.get_map() or child.poll() is None:
            now = time.monotonic_ns()
            reason = clock.due_reason(now)
            if reason: fail(reason)
            if receipt['first_failure'] is not None: break
            console.periodic(now)
            for key, _mask in selector.select(0.05):
                stream = key.fileobj
                data = os.read(stream.fileno(), 65536)
                if not data:
                    raw_eof[stream] = True
                    selector.unregister(stream); continue
                totals[stream] += len(data)
                require(totals[stream] <= timing.LIMITS['stdout_bytes'], 'stage08_terminal_output_bound')
                outputs[stream].write(data); outputs[stream].flush()
                if stream is not child.stdout: continue
                buffers[stream].extend(data)
                while b'\n' in buffers[stream]:
                    line, _, tail = buffers[stream].partition(b'\n'); buffers[stream] = bytearray(tail)
                    require(len(line) <= timing.LIMITS['event_row_bytes'], 'stage08_terminal_line_bound')
                    if not line.startswith(b'{'): continue
                    event = json.loads(line)
                    if event.get('schema') not in timing.SCHEMAS: continue
                    timing.event_shape(event, child_pid=child.pid, run_binding=run_binding,
                        operation_started_ns=started, owner_operation_id=receipt.get('owner_operation_id'),
                        run_id=receipt.get('run_id'))
                    require(event['sequence'] == last_sequence+1, 'stage08_terminal_event_sequence')
                    console.validate_event(event)
                    last_sequence += 1
                    checked = False
                    if 'readback_ref' in event: readback(event['readback_ref']); checked = True
                    observed = time.monotonic_ns()
                    progress = clock.event(event, observed_ns=observed, readback_verified=checked)
                    receipt['events'].append(event)
                    require(len(receipt['events']) <= timing.LIMITS['event_rows'], 'stage08_terminal_event_count')
                    if event['kind'] in ('PRIMARY_FAILURE', 'REQUIRED_WITNESS_UNAVAILABLE'):
                        first = event.get('first_failure_ns', event['at_monotonic_ns'])
                        require(type(first) is int and started <= first <= event['at_monotonic_ns'],
                            'stage08_terminal_child_failure_clock')
                        detail = timing.failure(event.get('failure', dict(phase=event['phase'],
                            error_class='RuntimeError', code='stage08_required_witness_unavailable')))
                        fail(detail['code'], detail['error_class'], at_ns=first)
                        # A validated child failure is already visible and durable.
                        # Give its existing finally block a short cooperative close
                        # window inside the same first-failure cleanup deadline.
                        # Parent failures and timeouts never receive this window.
                        if event['kind'] == 'PRIMARY_FAILURE':
                            cooperative_until_ns = min(cleanup.end_ns(), cleanup.stop_ns + 2_000_000_000)
                    console.event(event, observed_ns=observed, readback_verified=checked,
                        semantic_progress_credited=progress)
                    if event['kind'] == 'FINAL':
                        require(final is None, 'stage08_terminal_duplicate_final'); final = event
                    persist(receipt)
                    if receipt['first_failure'] is not None: break
                require(len(buffers[stream]) <= timing.LIMITS['event_row_bytes'], 'stage08_terminal_line_bound')
                if receipt['first_failure'] is not None: break
        if receipt['first_failure'] is None:
            require(child.wait(timeout=1) == 0 and final is not None and final.get('success') is True
                and final.get('readback_ref') is not None, 'stage08_terminal_complete_return_required')
            receipt['status'] = 'OWNER_RETURNED_PENDING_INDEPENDENT_ACCEPTANCE'
    except BaseException as error:
        code = ('OWNER_INTERRUPT' if isinstance(error, KeyboardInterrupt) else
            error.args[0] if error.args and type(error.args[0]) is str else 'stage08_terminal_failure')
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', code): code = 'stage08_terminal_failure'
        fail(code, type(error).__name__)
    finally:
        cleanup.begin(time.monotonic_ns())
        try:
            receipt.update(cleanup_group(child, cleanup, fail,
                cooperative_until_ns=cooperative_until_ns))
        except BaseException as error:
            cleanup_exception(fail, 'stage08_terminal_cleanup_failed', error)
        # Tail persistence remains independent of a failed closure probe and
        # cannot grant late progress or extend the saved cleanup deadline.
        raw_tails_complete = receipt.get('children_reaped') is True and receipt.get('process_group_closed') is True
        for stream, output in outputs.items():
            try:
                while time.monotonic_ns() < cleanup.end_ns():
                    try: data = os.read(stream.fileno(), 65536)
                    except BlockingIOError: break
                    if not data:
                        raw_eof[stream] = True
                        break
                    totals[stream] += len(data)
                    require(totals[stream] <= timing.LIMITS['stdout_bytes'], 'stage08_terminal_output_bound')
                    output.write(data)
                output.flush(); os.fsync(output.fileno())
            except BaseException as error:
                raw_tails_complete = False
                cleanup_exception(fail, 'stage08_terminal_raw_tail_unavailable', error)
            finally:
                for handle in (output, stream):
                    try: handle.close()
                    except BaseException as error:
                        raw_tails_complete = False
                        cleanup_exception(fail, 'stage08_terminal_stream_close_failed', error)
        receipt['raw_tails_complete'] = raw_tails_complete and len(outputs) == 2 and all(raw_eof.values())
        if not receipt['raw_tails_complete']:
            fail('stage08_terminal_raw_tail_incomplete')
        if selector is not None:
            try: selector.close()
            except BaseException as error: cleanup_exception(fail, 'stage08_terminal_selector_close_failed', error)
        for stream in (child.stdout, child.stderr):
            if stream is not None and not stream.closed:
                try: stream.close()
                except BaseException as error: cleanup_exception(fail, 'stage08_terminal_stream_close_failed', error)
        receipt.update(measurement=clock.measurement(time.monotonic_ns()), cleanup=cleanup.measurement(),
            elapsed_wall_ns=time.monotonic_ns()-started,
            elapsed_parent_cpu_ns=time.process_time_ns()-console.started_cpu_ns)
        if console.interactive is not None:
            receipt['interactive_measurement'] = console.observation(time.monotonic_ns())
        if receipt['first_failure'] is not None:
            receipt['status'] = ('FAILED_CLOSED_NO_RETRY' if receipt['children_reaped']
                and receipt['process_group_closed'] else 'FAILED_CLOSURE_UNCONFIRMED_NO_RETRY')
    return receipt


def child_command(admission_ref, consent, *, lock_fd, started_ns, started_utc, deadline_ns, run_binding,
        refresh_consent=None, ack_unknown=None, ack_consent=None, ack_receipt_ref=None, regular=False):
    """The complete fixed ordinary route; data cannot add another launcher."""
    command = [str(PROJECT/'.venv-plan/bin/python'), '-I', '-S', '-B',
        str(PROJECT/CANDIDATE/'config/launch.py'), '--console',
        '--stage08-admission', admission_ref['path'], '--stage08-admission-sha256', admission_ref['sha256'],
        '--stage08-save-consent', consent, '--owner-lock-fd', str(lock_fd),
        '--owner-operation-started-ns', str(started_ns), '--owner-operation-started-utc', str(started_utc),
        '--owner-run-binding', run_binding]
    if deadline_ns is not None:
        command.extend(('--owner-operation-deadline-ns', str(deadline_ns)))
    require(type(regular) is bool, 'stage08_child_mode_type')
    if regular:
        require(refresh_consent is None and ack_unknown is None and ack_consent is None
            and ack_receipt_ref is None, 'stage08_regular_child_no_exam_authority')
        command.append('--stage08-regular')
        return command
    if refresh_consent is not None:
        command.extend(['--stage08-refresh-consent', refresh_consent])
    require(type(ack_receipt_ref) is dict, 'stage08_child_ACK_receipt_required')
    if ack_unknown is not None or ack_consent is not None:
        require(type(ack_unknown) is str and type(ack_consent) is str, 'stage08_child_ACK_flags')
        command.extend(['--stage08-ack-unknown', ack_unknown, '--stage08-ack-consent', ack_consent])
    command.extend(['--stage08-ack-receipt', ack_receipt_ref['path'],
        '--stage08-ack-receipt-sha256', ack_receipt_ref['sha256'],
        '--stage08-ack-receipt-size', str(ack_receipt_ref['size_bytes'])])
    return command


def return_command(admission_ref, receipt_ref):
    return [str(PROJECT/'.venv-plan/bin/python'), '-I', '-S', '-B', str(PROJECT/RETURN_TAIL),
        '--admission', admission_ref['path'], '--sha256', admission_ref['sha256'],
        '--receipt', receipt_ref['path'], '--receipt-sha256', receipt_ref['sha256']]


def return_failure_diagnostic(output, error, exit_code, manifest):
    """Project untrusted child text into bounded, source-pinned diagnostics.

    No raw stream, exception message or source line is retained. Parsed frames
    are child-reported locations, not independently observed execution traces.
    """
    result = dict(schema='radik.stage08.return_child_failure.v01',
        primary_code='CHILD_EXIT_NONZERO', exit_code=exit_code,
        output_size_bytes=len(output), output_sha256=sha(output),
        error_size_bytes=len(error), error_sha256=sha(error),
        exception_class=None, whitelisted_code=None, child_reported_pinned_frames=[],
        raw_streams_retained=False, original_exception_message_retained=False)
    classes = {'ValueError', 'TypeError', 'KeyError', 'AssertionError', 'RuntimeError',
        'FileNotFoundError', 'FileExistsError', 'PermissionError', 'OSError',
        'JSONDecodeError', 'ImportError', 'ModuleNotFoundError', 'ReturnRefusal'}
    codes = set()
    for relative in (RETURN_TAIL, RETURN_PUBLISHER):
        source = read(relative)
        require(sha(source) == manifest['pins'].get(relative), 'stage08_return_diagnostic_source_pin')
        for node in ast.walk(ast.parse(source, filename=relative)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                values = node.args[1:2] if node.func.id == 'require' else node.args[:1] if node.func.id in classes else []
                for value in values:
                    if isinstance(value, ast.Constant) and type(value.value) is str and re.fullmatch(
                            '[a-z][a-z0-9_]{0,127}', value.value):
                        codes.add(value.value)
    lines = error[-65536:].decode('utf-8', errors='replace').splitlines()
    for line in lines:
        match = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_.]*): (.*)', line)
        if match and (match[1] in classes or match[1] == 'stage08_unchanged_return_publisher.ReturnRefusal'):
            result['exception_class'] = match[1].rsplit('.', 1)[-1]
            result['whitelisted_code'] = match[2] if match[2] in codes else None
        frame = re.fullmatch(r'  File "([^"\n]+)", line ([0-9]{1,7}), in ([A-Za-z_][A-Za-z0-9_]*|<module>)', line)
        if frame:
            absolute = Path(frame[1])
            if absolute.is_absolute() and absolute.is_relative_to(PROJECT):
                relative = str(absolute.relative_to(PROJECT))
                if relative in manifest['pins'] and relative.endswith('.py'):
                    source = read(relative)
                    if sha(source) == manifest['pins'][relative] and 0 < int(frame[2]) <= len(source.splitlines()):
                        result['child_reported_pinned_frames'].append(dict(path=relative,
                            source_sha256=manifest['pins'][relative], line=int(frame[2])))
                        result['child_reported_pinned_frames'] = result['child_reported_pinned_frames'][-8:]
    return result


def return_tail(admission, admission_ref, receipt_ref):
    """One reporting child with separately observed direct-child and group closure."""
    started=time.monotonic_ns();deadline=started+600*10**9
    outcome=dict(schema='radik.stage08.owner_return_tail.v01',automatic_retry=False,
        owner_receipt_ref=receipt_ref,owner_actual_acceptance='PENDING_INDEPENDENT_REVIEW',
        packaging_limit_seconds=600,packaging_separate_from_owner_native_budget=True)
    child=None;primary=None;cleanup_deadline=None
    observed=dict(child_exit_code=None,child_reap_observed_ns=None,
        process_group_present=None,group_observed_ns=None)
    def secondary(code, error):
        rows=outcome.setdefault('secondary_diagnostics', [])
        if len(rows)<8:
            rows.append(dict(code=code,
                error_class=FailureRecorder.token(type(error).__name__, 'BaseException')))
        else:
            outcome['secondary_diagnostics_omitted']=outcome.get('secondary_diagnostics_omitted',0)+1
    def failed(error, code=None):
        nonlocal primary,cleanup_deadline
        selected=code or ('OWNER_INTERRUPT' if isinstance(error,KeyboardInterrupt) else
            error.args[0] if error.args and type(error.args[0]) is str else 'stage08_return_tail_failure')
        selected=FailureRecorder.token(selected,'stage08_return_tail_failure')
        if primary is not None:
            secondary(selected,error)
            return
        primary=error
        try:first=time.monotonic_ns()
        except BaseException as clock_error:
            # An earlier anchor is conservative when a clock observation fails.
            first=started
            secondary('return_first_failure_clock_unavailable',clock_error)
        cleanup_deadline=min(deadline,first+30*10**9)
        failure=dict(schema='radik.stage08.return_first_failure.v01',
            owner_receipt_ref=receipt_ref,code=selected,
            error_class=FailureRecorder.token(type(error).__name__,'BaseException'),
            first_failure_monotonic_ns=first,cleanup_deadline_ns=cleanup_deadline,
            cleanup_deadline_renewed=False,automatic_retry=False)
        outcome.update(status='RETURN_UNCONFIRMED_NO_RETRY',primary_code=selected,
            error_class=failure['error_class'],first_failure_monotonic_ns=first,
            cleanup_deadline_ns=cleanup_deadline,cleanup_deadline_renewed=False)
        try:
            outcome['first_failure_ref']=put(admission['terminal_directory']+'/return_tail_first_failure.json',failure)
        except BaseException as persistence_error:
            secondary('return_first_failure_persistence_failed',persistence_error)
    def clock_now(phase):
        try:return time.monotonic_ns()
        except BaseException as error:
            failed(error,phase)
            return None
    def observe_child_and_group():
        try:
            code=child.poll()
            if code is not None:
                observed['child_exit_code']=code
                observed['child_reap_observed_ns']=clock_now('return_child_reap_clock_failed')
        except BaseException as error:
            failed(error,'return_child_poll_failed')
        try:
            os.killpg(child.pid,0)
            observed['process_group_present']=True
            observed['group_observed_ns']=clock_now('return_group_observation_clock_failed')
        except ProcessLookupError:
            observed['process_group_present']=False
            observed['group_observed_ns']=clock_now('return_group_observation_clock_failed')
        except BaseException as error:
            observed['process_group_present']=None
            observed['group_observed_ns']=None
            failed(error,'return_child_group_probe_failed')
        return observed['child_exit_code'] is not None and observed['process_group_present'] is False
    try:
        manifest=ref(admission['profile_ref'])
        require(sha(read(RETURN_TAIL))==manifest['pins'][RETURN_TAIL], 'stage08_return_tail_changed')
        child=subprocess.Popen(return_command(admission_ref,receipt_ref),cwd=PROJECT,
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            start_new_session=True,env={'PATH':'/usr/bin:/bin','HOME':str(Path.home()),
                'PYTHONDONTWRITEBYTECODE':'1'})
        outcome.update(child_pid=child.pid,process_group=child.pid)
        outcome['child_started_ref']=put(admission['terminal_directory']+'/return_tail_child_started.json',
            dict(schema='radik.stage08.return_child_started.v01',child_pid=child.pid,
                process_group=child.pid,parent_pid=os.getpid(),started_monotonic_ns=started,
                reporting_deadline_ns=deadline,owner_receipt_ref=receipt_ref,automatic_retry=False))
        output,error=child.communicate(timeout=max(.001,(deadline-time.monotonic_ns())/1e9-2))
        if child.returncode != 0:
            diagnostic=dict(schema='radik.stage08.return_child_failure.v01',
                primary_code='CHILD_EXIT_NONZERO',exit_code=child.returncode,
                output_size_bytes=len(output),output_sha256=sha(output),
                error_size_bytes=len(error),error_sha256=sha(error),raw_streams_retained=False)
            try:diagnostic=return_failure_diagnostic(output,error,child.returncode,manifest)
            except BaseException as projection_error:
                diagnostic['projection_error_class']=FailureRecorder.token(type(projection_error).__name__,'BaseException')
            outcome['primary_diagnostic']=diagnostic
            try:
                outcome['primary_diagnostic_ref']=put(
                    admission['terminal_directory']+'/return_tail_primary_failure.json',diagnostic)
            except BaseException as persistence_error:
                outcome['diagnostic_persistence_error_class']=FailureRecorder.token(type(persistence_error).__name__,'BaseException')
        require(len(output)<=MAX_REPORT and len(error)<=MAX_REPORT,'stage08_return_tail_output_bound')
        require(child.returncode==0,'stage08_return_tail_failed_no_repack')
        result=json.loads(output)
        # Keep a known delivery result even if a later ownership check fails.
        outcome['publisher_result']=result
        require(result.get('report_status')=='DELIVERY_VERIFIED','stage08_return_delivery_unconfirmed')
        outcome['status']='DELIVERY_VERIFIED'
    except BaseException as error:
        failed(error)
    finally:
        if child is not None:
            closed=observe_child_and_group()
            if not closed:
                if primary is None:
                    failed(ValueError('stage08_return_process_closure_unconfirmed'))
                # This PGID belongs to the child created above, even if the
                # direct child exited while a descendant remained alive.
                if observed['process_group_present'] is not False:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    except BaseException as error:failed(error,'return_child_group_kill_failed')
                now=clock_now('return_cleanup_wait_clock_failed')
                if observed['child_exit_code'] is None and now is not None and now<cleanup_deadline:
                    try:
                        code=child.wait(timeout=(cleanup_deadline-now)/1e9)
                        observed['child_exit_code']=code
                        observed['child_reap_observed_ns']=clock_now('return_child_wait_clock_failed')
                    except BaseException as error:failed(error,'return_child_wait_failed')
                while True:
                    if observe_child_and_group():break
                    now=clock_now('return_cleanup_group_wait_clock_failed')
                    if now is None or now>=cleanup_deadline:break
                    try:time.sleep(min(.05,(cleanup_deadline-now)/1e9))
                    except BaseException as error:failed(error,'return_cleanup_wait_interrupted')
            for stream in (child.stdout,child.stderr):
                try:
                    if stream is not None and not stream.closed:stream.close()
                except BaseException as error:failed(error,'return_child_pipe_close_failed')
            # Confirm after stream cleanup as well; neither old process absence
            # nor a successful publisher message supplies this observation.
            closed=observe_child_and_group()
            if not closed:
                failed(ValueError('stage08_return_process_closure_unconfirmed'))
            outcome.update(child_started=True,child_reaped=observed['child_exit_code'] is not None,
                child_exit_code=observed['child_exit_code'],process_group_closed=observed['process_group_present'] is False,
                cleanup_confirmation=dict(observed,cleanup_deadline_ns=cleanup_deadline,
                    cleanup_deadline_renewed=False,owned_group_id=child.pid))
        else:
            outcome.update(child_started=False,child_reaped=None,child_exit_code=None,
                process_group_closed=None,cleanup_confirmation=None)
        ended=clock_now('return_elapsed_clock_failed')
        outcome['elapsed_packaging_ns']=None if ended is None else ended-started
        if primary is not None:
            outcome['status']='RETURN_UNCONFIRMED_NO_RETRY'
    try:put(admission['terminal_directory']+'/return_tail_readback.json',outcome)
    except BaseException as error:
        failed(error,'return_final_readback_persistence_failed')
        raise primary
    return outcome



def supervise(admission_ref, consent, refresh_consent, *, ack_unknown=None, ack_consent=None):
    launch = dict(schema='radik.outer_launch_observation.v01',
        module_enter_monotonic_ns=_LAUNCH_OBSERVED_NS, module_enter_cpu_ns=_LAUNCH_CPU_NS,
        admission_load_enter_monotonic_ns=time.monotonic_ns(),
        admission_load_enter_cpu_ns=time.process_time_ns(), runtime_deadline=False)
    print(json.dumps(dict(status='ADMISSION_LOAD_ENTER', observation=launch)), flush=True)
    try:
        admission, timing = load(admission_ref, consent, refresh_consent,
            ack_unknown=ack_unknown, ack_consent=ack_consent)
    finally:
        launch.update(admission_load_exit_monotonic_ns=time.monotonic_ns(),
            admission_load_exit_cpu_ns=time.process_time_ns())
        print(json.dumps(dict(status='ADMISSION_LOAD_EXIT', observation=launch)), flush=True)
    lock_fd = os.open(path('review/direct_plan_passage/owner_start.lock'), os.O_RDWR | os.O_NOFOLLOW)
    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    started = time.monotonic_ns();started_utc = int(time.time())
    ack_receipt_ref = None
    precheck_phase='LOCKED_ADMISSION'
    try:
        require(not path(RESERVATION).exists()
            and not path(admission['terminal_directory']).exists(), 'stage08_terminal_previous_attempt_present')
        gate = load_owner_gate(ref(admission['profile_ref']))
        current, selected = gate.validate_owner_admission(PROJECT, admission_ref,
            consent=consent, refresh_consent=refresh_consent)
        require(current == admission, 'stage08_locked_admission_changed')
        precheck_phase='AUTH_PREFLIGHT'
        auth_precheck = check_owner_auth(admission, admission_ref=admission_ref,
            lock_fd=lock_fd, started_ns=started)
        precheck_phase='ACK'
        acknowledged = gate.owner_ack_state(PROJECT, selected, admission, phase='BEFORE_ACK')
        if (admission.get('ack_mode') in ('ALREADY_ACKNOWLEDGED', gate.ACKNOWLEDGED_BASELINE_MODE)
                or admission.get('ack_mode') == gate.BOUND_ACK_MODE and acknowledged.get('already_applied') is True):
            # The exact committed receipt can precede a still-unused admission
            # after interruption. Verify it; never apply the acknowledgement again.
            ack_receipt_ref = acknowledged['receipt_ref']
            print('STAGE08 ' + json.dumps(dict(kind='EXISTING_ACK_VERIFIED',
                selected_attempt_id=admission['ack_selected_attempt_id'], receipt_ref=ack_receipt_ref,
                new_ACK_applied=False, owner_reservation_created=False), sort_keys=True), flush=True)
        else:
            print('STAGE08 ' + json.dumps(dict(kind='ACK_UNKNOWN_START',
                selected_attempt_id=ack_unknown, owner_reservation_created=False,
                automatic_retry=False), sort_keys=True), flush=True)
            ack_receipt_ref = gate.apply_owner_ack(PROJECT, selected, admission,
                lock_fd=lock_fd, ack_unknown=ack_unknown, ack_consent=ack_consent)
            print('STAGE08 ' + json.dumps(dict(kind='ACK_UNKNOWN_RECORDED',
                selected_attempt_id=ack_unknown, receipt_ref=ack_receipt_ref,
                remote_outcome='UNKNOWN', owner_reservation_created=False), sort_keys=True), flush=True)
    except BaseException as primary:
        # A refused precheck creates no Stage08 evidence directory or reservation.
        # An admitted AUTH refresh may already have its own durable no-retry record.
        # Preserve its original exception even if releasing the lock also fails.
        release_errors = []
        try:
            record_precheck_failure(primary, admission_ref=admission_ref, started_ns=started, phase=precheck_phase)
        except BaseException as error:
            name = type(error).__name__
            release_errors.append(dict(code='stage08_precheck_failure_record_unavailable',
                error_class=name if name.isidentifier() and len(name) <= 80 else 'BaseException'))
        try: fcntl.flock(lock_fd,fcntl.LOCK_UN)
        except BaseException as error:
            release_errors.append(dict(code='stage08_precheck_lock_release_failed', error_class=type(error).__name__))
        try: os.close(lock_fd)
        except BaseException as error:
            release_errors.append(dict(code='stage08_precheck_lock_close_failed', error_class=type(error).__name__))
        if release_errors:
            try: print('STAGE08 ' + json.dumps(dict(kind='PRECHECK_RELEASE_DIAGNOSTIC',
                first_failure_unchanged=True, errors=release_errors), sort_keys=True), flush=True)
            except BaseException: pass
        raise
    child, monitored = None, False
    final_receipt_ref, reservation_persisted = None, False
    clock = timing.Deadline(started, limits=timing.LIMITS)
    cleanup = timing.CleanupBoundary(started_ns=started, limits=timing.LIMITS)
    run_binding = sha(dict(admission_ref=admission_ref, operation_started_ns=started,
        operation_started_utc=started_utc, owner_pid=os.getpid(), ack_receipt_ref=ack_receipt_ref))
    folder = admission['terminal_directory']
    output_paths = {name: path(folder+'/'+name+'.raw') for name in ('stdout', 'stderr')}
    console = ConsoleProgress(clock=clock, output_paths=dict(output_paths,
        receipt=path(folder+'/receipt.json'), first_failure=path(folder+'/first_failure.json')))
    receipt = dict(schema='radik.stage08.owner_terminal_receipt.v01', status='STARTED',
        admission_ref=admission_ref, run_binding=run_binding, started_utc=started_utc,
        operation_started_ns=started, source_accepted=True, owner_actual_acceptance='PENDING',
        existing_grant_precheck=auth_precheck, ack_receipt_ref=ack_receipt_ref,
        outer_launch_observation=launch,
        automatic_retry=False, first_failure=None, children_reaped=False,
        process_group_closed=False, lock_released=False, events=[], signal_history=[])
    reservation = dict(schema='radik.stage08.owner_reservation.v01', state='RESERVED',
        admission_ref=admission_ref, run_binding=run_binding, operation_started_ns=started,
        owner_pid=os.getpid(), automatic_retry=False, ack_receipt_ref=ack_receipt_ref)
    fail = FailureRecorder(receipt=receipt, cleanup=cleanup, started_ns=started, console=console,
        persist_primary=lambda value:put(folder+'/first_failure.json', value),
        persist_secondary=lambda value:put(folder+'/secondary_failures.json', value,
            replace=path(folder+'/secondary_failures.json').exists()))
    def persist_final():
        nonlocal final_receipt_ref, reservation_persisted
        final_receipt_ref, reservation_persisted = None, False
        if receipt['first_failure'] is not None:
            receipt['status']=('FAILED_CLOSED_NO_RETRY' if receipt['children_reaped']
                and receipt['process_group_closed'] else 'FAILED_CLOSURE_UNCONFIRMED_NO_RETRY')
        try:
            final_receipt_ref = put(folder+'/receipt.json', receipt,
                replace=path(folder+'/receipt.json').exists())
        except BaseException as error:
            cleanup_exception(fail, 'stage08_terminal_final_receipt_unavailable', error)
        if final_receipt_ref is not None:
            reservation.update(state='CLOSED' if receipt['children_reaped']
                and receipt['process_group_closed'] else 'UNKNOWN',
                receipt_ref=final_receipt_ref, outcome=receipt['status'], retry_allowed=False)
            try:
                # Never replace a reservation created by another invocation.
                if path(RESERVATION).exists() and json.loads(read(RESERVATION)).get('run_binding')==run_binding:
                    put(RESERVATION,reservation,replace=True)
                    reservation_persisted = True
                else:
                    fail('stage08_terminal_reservation_binding_changed')
            except BaseException as error:
                cleanup_exception(fail, 'stage08_terminal_final_reservation_unavailable', error)
        if receipt['first_failure'] is not None:
            receipt['status']=('FAILED_CLOSED_NO_RETRY' if receipt['children_reaped']
                and receipt['process_group_closed'] else 'FAILED_CLOSURE_UNCONFIRMED_NO_RETRY')
    try:
        console.start()
        # Exclusive creation intentionally refuses any previous uncertain attempt.
        put(RESERVATION, reservation)
        put(folder+'/receipt.json', receipt)
        command = child_command(admission_ref,consent,lock_fd=lock_fd,started_ns=started,
            started_utc=started_utc,deadline_ns=clock.deadline_ns,run_binding=run_binding,
            refresh_consent=refresh_consent, ack_unknown=ack_unknown, ack_consent=ack_consent,
            ack_receipt_ref=ack_receipt_ref)
        child = subprocess.Popen(command, cwd=PROJECT, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
            pass_fds=(lock_fd,), env={'PATH':'/usr/bin:/bin','HOME':str(Path.home()),'PYTHONDONTWRITEBYTECODE':'1'})
        receipt.update(child_pid=child.pid, process_group=child.pid, command=command)
        monitored = True
        supervise_child(child=child,timing=timing,clock=clock,cleanup=cleanup,
            run_binding=run_binding,receipt=receipt,output_paths=output_paths,
            readback=lambda value:ref(value,profile_ref=admission['profile_ref']),persist=lambda value:put(folder+'/receipt.json',value,replace=True),
            fail=fail,console=console)
    except BaseException as error:
        code = error.args[0] if error.args and type(error.args[0]) is str else 'stage08_terminal_failure'
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', code):code='stage08_terminal_failure'
        fail(code, type(error).__name__)
    finally:
        if not monitored:
            cleanup.begin(time.monotonic_ns())
            try:receipt.update(cleanup_group(child,cleanup,fail))
            except BaseException as error:cleanup_exception(fail,'stage08_terminal_cleanup_failed',error)
            receipt.update(measurement=clock.measurement(time.monotonic_ns()),cleanup=cleanup.measurement(),
                elapsed_wall_ns=time.monotonic_ns()-started,
                elapsed_parent_cpu_ns=time.process_time_ns()-console.started_cpu_ns)
        unlocked, descriptor_closed = False, False
        try:
            fcntl.flock(lock_fd,fcntl.LOCK_UN)
            unlocked = True
        except BaseException as error:
            cleanup_exception(fail, 'stage08_terminal_lock_release_failed', error)
        try:
            os.close(lock_fd)
            descriptor_closed = True
        except BaseException as error:
            cleanup_exception(fail, 'stage08_terminal_lock_descriptor_close_failed', error)
        receipt['lock_released'] = unlocked or descriptor_closed
        receipt['lock_descriptor_closed'] = descriptor_closed
        persist_final()
    closure_displayed = guarded_terminal_display(lambda:console.closed(receipt,
        final_receipt_persisted=final_receipt_ref is not None,
        final_reservation_persisted=reservation_persisted), fail, 'stage08_terminal_closure_display_failed')
    if not closure_displayed:
        # Persist the display failure before stopping. This is evidence I/O,
        # never another owner attempt, cleanup clock or publisher invocation.
        persist_final()
    tail=None
    if (receipt['children_reaped'] and receipt['process_group_closed'] and receipt['lock_released']
            and final_receipt_ref is not None and reservation_persisted and closure_displayed):
        closed=ref(reservation['receipt_ref'])
        require(closed==receipt,'stage08_terminal_closed_receipt_changed')
        tail=return_tail(admission,admission_ref,reservation['receipt_ref'])
    final_displayed = guarded_terminal_display(lambda:print(json.dumps(dict(status=receipt['status'],receipt=folder+'/receipt.json',
        elapsed_seconds=receipt['elapsed_wall_ns']/1e9,children_reaped=receipt['children_reaped'],
        final_receipt_persisted=final_receipt_ref is not None,
        final_reservation_persisted=reservation_persisted, closure_notice_displayed=closure_displayed,
        return_tail=tail),sort_keys=True),flush=True), fail, 'stage08_terminal_final_display_failed')
    # A post-publisher display failure stays in separate durable diagnostics.
    # Never rewrite the already packaged receipt or retry the publisher.
    if not final_displayed and tail is None:
        persist_final()
    return 0 if (final_displayed and receipt['first_failure'] is None and tail is not None
        and tail['status']=='DELIVERY_VERIFIED') else 2


def main():
    require(PROJECT is not None, 'stage08_terminal_legacy_owner_unavailable_in_pilot')
    parser=argparse.ArgumentParser(description='One finite, reviewed Stage08 owner operation.')
    parser.add_argument('--admission',required=True)
    parser.add_argument('--sha256',required=True)
    parser.add_argument('--save-consent',required=True)
    parser.add_argument('--refresh-consent',required=True)
    parser.add_argument('--ack-unknown')
    parser.add_argument('--ack-consent')
    args=parser.parse_args()
    require(sys.dont_write_bytecode, 'stage08_terminal_requires_no_bytecode')
    data=read(args.admission)
    return supervise(dict(path=args.admission,sha256=args.sha256,size_bytes=len(data)),
        args.save_consent,args.refresh_consent, ack_unknown=args.ack_unknown, ack_consent=args.ack_consent)


if __name__=='__main__':
    raise SystemExit(main())
