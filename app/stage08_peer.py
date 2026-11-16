"""One connected Stage08 peer use with versioned fresh local issuance.

The ordinary session is the live receiving owner. A separately admitted child
runs Producer.serve once with fresh keys and its own state. No old peer campaign
or report is executed as a substitute for this session's native consumers.
"""
from dataclasses import dataclass
from datetime import datetime
import json
import errno
import os
from pathlib import Path
import select
import signal
import stat
import struct
import time

from . import external_drs as peer

c, exchange = peer.c, peer.exchange



class _ProducerChannel(exchange.PipeChannel):
    """Owned wait policy; native framing, decoding and budgets are unchanged."""
    def __init__(self, read_fd, write_fd, folder):
        super().__init__(read_fd, write_fd, folder)
        self._receive_deadline_ns = None

    def receive(self, allow_eof=False):
        c.require(self._receive_deadline_ns is None, 'stage08_producer_receive_not_reentrant')
        self._receive_deadline_ns = time.monotonic_ns() + 600_000_000_000
        try:
            # The original receive implementation performs both header and
            # body reads through exact(), sharing this single frame deadline.
            return super().receive(allow_eof)
        finally:
            self._receive_deadline_ns = None

    def exact(self, size, allow_eof=False):
        deadline = self._receive_deadline_ns
        if deadline is None:
            deadline = time.monotonic_ns() + 600_000_000_000
        data = b''
        while len(data) < size:
            remaining = (deadline - time.monotonic_ns()) / 1e9
            c.require(remaining > 0 and bool(select.select([self.read_fd], [], [], remaining)[0]),
                'SOURCE_UNAVAILABLE_IPC_STALLED')
            chunk = os.read(self.read_fd, size - len(data))
            if not chunk and not data and allow_eof:
                return None
            c.require(bool(chunk), 'SOURCE_UNAVAILABLE_PEER_CLOSED')
            data += chunk
        return data


def child_main(*, folder, read_fd, write_fd, event_sink=None):
    """Called by the exact-source bootstrap after its private I/O fence."""
    folder = Path(folder)
    c.require(folder.is_absolute() and folder.resolve(strict=True) == folder and not folder.is_symlink(),
        'stage08_peer_child_folder')
    c.require(all(type(fd) is int and fd > 2 and stat.S_ISFIFO(os.fstat(fd).st_mode)
        for fd in (read_fd, write_fd)), 'stage08_peer_child_pipes')
    started = time.monotonic_ns()
    cap = c.crypto.generate_root_signer_capability_v01(root_id=peer.ROOT_A)
    keys = c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    public = c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
    peer._line('PUBLIC_KEYS', 'producer', 1, public_keys=public)
    raw = __import__('sys').stdin.buffer.readline(65537)
    c.require(raw.endswith(b'\n') and len(raw) <= 65536, 'stage08_peer_bootstrap_bound')
    bootstrap = json.loads(raw)
    c.shape(bootstrap, ('session', 'contexts', 'own_policy', 'requester_policy', 'peer_keys'))
    expected = peer.policies(public, issuance_profile=peer.pure.STAGE08_ISSUANCE)
    c.require(bootstrap['session'] == 1 and bootstrap['contexts'] == peer.contexts(issuance_profile=peer.pure.STAGE08_ISSUANCE)
        and bootstrap['own_policy'] == expected['producer']
        and bootstrap['requester_policy'] == expected['recipient']
        and c.keyset(bootstrap['peer_keys']).root_ids == (peer.ROOT_B,), 'stage08_peer_bootstrap_binding')
    peer._save(folder / 'bootstrap.json', bootstrap)
    scenario = peer._read(folder / 'scenario.json')
    c.shape(scenario, ('revisions',))
    c.require(type(scenario['revisions']) is list and len(scenario['revisions']) == 2,
        'stage08_peer_finite_revisions')
    def observed(label, value):
        peer._line('NATIVE_EVENT', 'producer', 1, label=label, value=value)
        if event_sink is not None:
            event_sink(label, value)
    channel_folder = folder / 'channel'
    channel_folder.mkdir(mode=0o700)
    channel = _ProducerChannel(read_fd, write_fd, channel_folder)
    producer = peer.Producer(folder, cap, keys, scenario, observed, issuance_profile=peer.pure.STAGE08_ISSUANCE)
    producer.serve(channel, bootstrap, 1)
    result = dict(schema='radik.stage08.peer_producer_completion.v01', status='CLOSED',
        process_id=os.getpid(), public_keys=public, wire_counters=channel.counters(),
        publisher_budget=peer._read(folder / 'publisher_budget.json'),
        status_state=peer._read(folder / 'status_state.json'), provider_calls=0,
        wall_ns=time.monotonic_ns() - started)
    reference = peer._save(folder / 'completion.json', result)
    peer._line('DONE', 'producer', 1, status='CLOSED', report_ref=reference)
    return 0


@dataclass(frozen=True)
class PeerMaterial:
    owner_operation_id: str
    owner_task_id: str
    output_text: str
    result_id: str
    result_sha256: str
    invocation_id: str
    work_artifact_id: str
    accepted_ref: dict
    import_record: dict
    accepted: dict
    owner_input_binding: dict


class _ObservedChannel(exchange.PipeChannel):
    """Accepted wire format with finite message waits and bounded child drain."""
    def __init__(self, read_fd, write_fd, folder, owner):
        super().__init__(read_fd, write_fd, folder)
        self.owner = owner
        os.set_blocking(write_fd, False)

    def exact(self, size, allow_eof=False):
        data = b''
        deadline = self.owner._message_deadline()
        while len(data) < size:
            self.owner._pump()
            c.require(time.monotonic_ns() < deadline, 'stage08_peer_ipc_deadline')
            if not select.select([self.read_fd], [], [], min(0.1, (deadline-time.monotonic_ns())/1e9))[0]:
                continue
            chunk = os.read(self.read_fd, size-len(data))
            if not chunk and not data and allow_eof:
                return None
            c.require(bool(chunk), 'SOURCE_UNAVAILABLE_PEER_CLOSED')
            data += chunk
        self.owner._pump()
        return data

    def send(self, kind, value):
        body = c.canonical(dict(kind=kind, value=value))
        c.decode(body)
        c.require(len(body) <= c.WIRE_MAX, 'frame_size_before_payload_write')
        packet = struct.pack('!I', len(body)) + body
        deadline = self.owner._message_deadline()
        while packet:
            self.owner._pump()
            c.require(time.monotonic_ns() < deadline, 'stage08_peer_ipc_deadline')
            if select.select([], [self.write_fd], [], min(0.1, (deadline-time.monotonic_ns())/1e9))[1]:
                try:
                    packet = packet[os.write(self.write_fd, packet):]
                except BlockingIOError:
                    pass
        self.sent += 1
        self.sent_bytes += len(body) + 4
        (self.folder / ('wire_sent_%02d.json' % self.sent)).write_bytes(body)


class Stage08PeerSession:
    """Keep fresh peer eligibility live through final Work and SAVE.

    spawn_producer(read_fd, write_fd, folder) is the ordinary entry's reviewed
    bootstrap callback. It returns a Popen with PIPE stdin/stdout/stderr, only
    the two inherited wire descriptors and the existing owner process group.
    The callback is not a policy choice supplied by a document or model.
    """
    def __init__(self, *, folder, scenario, owner_operation_id, owner_task_id,
            owner_input_binding, deadline_ns, spawn_producer, evidence_sink):
        self.folder = Path(folder)
        c.require(self.folder.is_absolute() and self.folder.resolve() == self.folder
            and not self.folder.exists() and not self.folder.is_symlink(), 'stage08_peer_fresh_folder')
        c.require(type(scenario) is dict and set(scenario) == {'producer_input', 'recipient_input'},
            'stage08_peer_scenario_shape')
        c.require(deadline_ns is None or type(deadline_ns) is int and time.monotonic_ns() < deadline_ns,
            'stage08_peer_deadline')
        c.require(type(owner_input_binding) is dict and {'result_id', 'sha256'} <= set(owner_input_binding),
            'stage08_peer_owner_input_binding')
        c.ref(owner_operation_id); c.ref(owner_task_id)
        c.ref(owner_input_binding['result_id']); c.hash_value(owner_input_binding['sha256'])
        self.scenario = json.loads(c.canonical(scenario))
        self.operation, self.task, self.input_binding = owner_operation_id, owner_task_id, owner_input_binding
        self.deadline_ns, self.spawn, self.sink = deadline_ns, spawn_producer, evidence_sink
        self.child = self.recipient = self.material = self.terminal = None
        self.current_record = self.current_review = None
        self.refresh_attempted = False
        self.messages, self.streams, self.buffers = [], {}, {}
        self.fds, self.signals, self.closed = [], [], False
        self.cleanup_deadline_ns = None
        self.started_ns = time.monotonic_ns()

    def _message_deadline(self):
        deadline = time.monotonic_ns() + 600_000_000_000
        return deadline if self.deadline_ns is None else min(self.deadline_ns, deadline)

    def _event(self, label, value):
        return self.sink('stage08_peer_' + label, dict(owner_operation_id=self.operation,
            owner_task_id=self.task, peer_event=value))

    def _pump(self, *, consume_messages=True):
        if self.child is None:
            return
        for name in ('stdout', 'stderr'):
            stream = getattr(self.child, name)
            if stream is None or name not in self.streams or self.streams[name].closed:
                continue
            while True:
                try:
                    raw = os.read(stream.fileno(), 65536)
                except BlockingIOError:
                    break
                if not raw:
                    break
                self.streams[name].write(raw)
                self.streams[name].flush()
                c.require(self.streams[name].tell() <= 8 * 1024 * 1024, 'stage08_peer_output_bound')
                if name != 'stdout' or not consume_messages:
                    continue
                self.buffers[name] += raw
                c.require(len(self.buffers[name]) <= 1048576, 'stage08_peer_line_bound')
                while b'\n' in self.buffers[name]:
                    line, self.buffers[name] = self.buffers[name].split(b'\n', 1)
                    value = json.loads(line)
                    c.require(type(value) is dict and value.get('role') == 'producer'
                        and value.get('session') == 1 and value.get('kind') in
                        ('PUBLIC_KEYS', 'READY', 'SESSION_CLOSED', 'DONE', 'NATIVE_EVENT'),
                        'stage08_peer_child_message')
                    self.messages.append(value)
                    c.require(len(self.messages) <= 64, 'stage08_peer_message_bound')
                    if value['kind'] == 'NATIVE_EVENT':
                        self._event(value['label'], value['value'])

    def _wait(self, kind):
        deadline = self._message_deadline()
        while True:
            self._pump()
            c.require(time.monotonic_ns() < deadline, 'stage08_peer_deadline')
            values = [v for v in self.messages if v['kind'] == kind]
            if values:
                c.require(len(values) == 1, 'stage08_peer_duplicate_message')
                return values[0]
            c.require(self.child.poll() is None, 'stage08_peer_child_exited')
            select.select([self.child.stdout, self.child.stderr], [], [], 0.1)

    def start(self):
        c.require(self.child is None, 'stage08_peer_already_started')
        self.folder.mkdir(mode=0o700)
        producer, recipient = self.folder / 'producer', self.folder / 'recipient'
        producer.mkdir(mode=0o700); recipient.mkdir(mode=0o700)
        peer._save(producer / 'scenario.json', self.scenario['producer_input'])
        peer._save(recipient / 'scenario.json', self.scenario['recipient_input'])
        peer._save(self.folder / 'owner_intake_binding.json', dict(operation_id=self.operation,
            task_id=self.task, input_binding=self.input_binding, scenario_sha256=c.sha(self.scenario),
            fixed_peer_contexts_preserved=True, separate_keys_and_roots=True,
            isolation='REVIEWED_APPLICATION_LEVEL_NOT_HOSTILE_SAME_UID_OS_ISOLATION'))
        a_read, b_write = os.pipe()
        b_read, a_write = os.pipe()
        self.fds = [a_read, b_write, b_read, a_write]
        self.child = self.spawn(a_read, a_write, producer)
        c.require(self.child.stdin is not None and self.child.stdout is not None and self.child.stderr is not None,
            'stage08_peer_child_stdio')
        for fd in (a_read, a_write):
            os.close(fd); self.fds.remove(fd)
        for name in ('stdout', 'stderr'):
            os.set_blocking(getattr(self.child, name).fileno(), False)
            self.streams[name] = (self.folder / ('producer_' + name + '.raw')).open('xb')
            self.buffers[name] = b''
        public_a = self._wait('PUBLIC_KEYS')['public_keys']
        c.require(c.keyset(public_a).root_ids == (peer.ROOT_A,), 'stage08_peer_producer_anchor')
        cap_b = c.crypto.generate_root_signer_capability_v01(root_id=peer.ROOT_B)
        keys_b = c.crypto.build_trusted_root_key_set_v01(capabilities=(cap_b,))
        public_b = c.crypto.trusted_root_key_set_to_plain_dict_v01(keys_b)
        c.require(public_a != public_b, 'stage08_peer_distinct_keys')
        policies = peer.policies(public_a, issuance_profile=peer.pure.STAGE08_ISSUANCE)
        bootstrap = dict(session=1, contexts=peer.contexts(issuance_profile=peer.pure.STAGE08_ISSUANCE), own_policy=policies['producer'],
            requester_policy=policies['recipient'], peer_keys=public_b)
        self.child.stdin.write(c.canonical(bootstrap) + b'\n'); self.child.stdin.flush()
        self.child.stdin.close()
        self._wait('READY')
        channel_folder = recipient / 'channel'
        channel_folder.mkdir(mode=0o700)
        self.channel = _ObservedChannel(b_read, b_write, channel_folder, self)
        local = dict(own_policy=policies['recipient'])
        self.recipient = peer.Recipient(recipient, cap_b, keys_b, local, self.channel, 1, self._event,
            issuance_profile=peer.pure.STAGE08_ISSUANCE)
        self._event('started', dict(producer_pid=self.child.pid, recipient_pid=os.getpid(),
            producer_root=peer.ROOT_A, recipient_root=peer.ROOT_B, public_keys=dict(producer=public_a, recipient=public_b)))
        return self

    def consume(self):
        c.require(self.recipient is not None and self.material is None, 'stage08_peer_consume_order')
        recipient = self.recipient
        local = dict(recipient.scenario, terms=None, import_ref=None, body_sha256=None, local_acceptance_ref=None)
        def local_reader():
            c.require(peer._read(recipient.folder / 'scenario.json') == recipient.scenario,
                'stage06_local_source_changed')
            return dict(local_input_sha256=c.sha(recipient.scenario))
        baseline = peer._work(peer.ROOT_B, 'task:stage06:baseline', 'baseline', local, local_reader,
            recipient.folder / 'baseline', self._event, issuance_profile=peer.pure.STAGE08_ISSUANCE)
        first = recipient.describe(peer.TASKS['revision1'])
        _first_record, one = recipient.consume(first, peer.TASKS['revision1'])
        second = recipient.describe(peer.TASKS['revision2'])
        record, accepted = recipient.consume(second, peer.TASKS['revision2'])
        c.require(baseline['output']['total_price'] is None
            and one['actual_output']['total_price'] != accepted['actual_output']['total_price'],
            'stage08_peer_actual_result_change')
        native = accepted['work']['native_evidence']
        invocation, result = native['invocation'], native['result']
        c.require(result['invocation_id'] == invocation['invocation_id'] and result['outcome'] == 'SUCCEEDED'
            and len(result['output']) == 1 and result['output'][0]['parameter_name'] == 'result'
            and result['output'][0]['value_type'] == 'TEXT', 'stage08_peer_native_output')
        text = result['output'][0]['value']
        c.require(c.decode(text.encode()) == accepted['actual_output'], 'stage08_peer_actual_output_binding')
        accepted_ref = peer._save(recipient.folder / 'revision_2' / 'accepted.json', accepted)
        self.material = PeerMaterial(self.operation, self.task, text, result['result_id'], c.sha(result),
            invocation['invocation_id'], accepted['work']['artifact']['artifact_id'], accepted_ref,
            record, accepted, self.input_binding)
        self.material_sha256 = c.sha(accepted)
        self.material_policy_sha256 = c.sha(recipient.policy)
        self._event('owner_consumption_ready', dict(owner_input_binding=self.input_binding,
            peer_result_id=result['result_id'], peer_result_sha256=c.sha(result),
            peer_invocation_id=invocation['invocation_id'], work_artifact_id=self.material.work_artifact_id,
            output_text=text, accepted_ref=accepted_ref, source_revision=2, current_check=self.current()))
        return self.material

    def informational_current(self):
        """Validate retained computation as history, not an expired live lease.

        The original request is checked at its recorded genuine consumption;
        current body, pointer, monotone revision/highwater, policy, local input
        and Work issuer horizon are checked now. No signed timestamp changes.
        Only consume() enrolls the exact live-produced Work bytes in this owner.
        """
        c.require(self.material is not None and not self.closed, 'stage08_peer_no_live_result')
        self._pump()
        if self.terminal is not None:
            self.current()
        material, recipient = self.material, self.recipient
        record, accepted = material.import_record, material.accepted
        path = recipient.folder / 'revision_2' / 'accepted.json'
        c.require(Path(material.accepted_ref['path']) == path and path.resolve(strict=True) == path,
            'stage08_peer_retained_path_changed')
        named_before = path.lstat()
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            c.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == material.accepted_ref['size_bytes'] and before.st_size <= 64 * 1024 * 1024,
                'stage08_peer_retained_file_bound')
            raw = stream.read(before.st_size + 1)
            after = os.fstat(stream.fileno())
        named_after = path.lstat()
        identity = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
        c.require(c.sha(accepted) == self.material_sha256
            and material.accepted_ref['sha256'] == self.material_sha256
            and material.accepted_ref['size_bytes'] == len(c.canonical(accepted))
            and identity(named_before) == identity(before) == identity(after) == identity(named_after)
            and raw == c.canonical(accepted)
            and c.sha(recipient.policy) == self.material_policy_sha256
            and accepted['import_record'] == record
            and material.owner_operation_id == self.operation and material.owner_task_id == self.task
            and material.owner_input_binding == self.input_binding
            and material.result_id == accepted['work']['native_evidence']['result']['result_id']
            and material.result_sha256 == c.sha(accepted['work']['native_evidence']['result'])
            and material.invocation_id == accepted['work']['native_evidence']['invocation']['invocation_id']
            and material.work_artifact_id == accepted['work']['artifact']['artifact_id']
            and material.output_text == accepted['work']['native_evidence']['result']['output'][0]['value']
            and c.sha(peer._read(recipient.folder / 'scenario.json')) == c.sha(recipient.scenario),
            'stage08_peer_retained_material_changed')
        pointer = recipient.current_pointer(record['descriptor'])
        state = peer._read(recipient.store.path)
        historical = c.check_bundle(record['bundle'], record['descriptor'], record['request'], record['status'],
            recipient.policy, accepted['use_time'], state['highwater'], recipient.store.conflicts(), profile=peer.profile())
        now = int(time.time())
        body_end = c.temporal(historical['body']['time_envelope'], now, recipient.policy)
        pointer_end = c.temporal(pointer['time_envelope'], now, recipient.policy)
        work = accepted['work']
        work_end = int(datetime.fromisoformat(work['proposal']['time_envelope']['valid_to']).timestamp())
        c.require(work.get('issuance_profile') == peer.pure.STAGE08_ISSUANCE
            and work.get('validity_utc') == work_end and now < work_end,
            'stage08_peer_work_issuance_binding')
        return dict(body_sha256=c.sha(historical['body']), source_revision=pointer['source_revision'],
            status_entry_hash=historical['status_entry']['entry_hash'], local_input_sha256=c.sha(recipient.scenario),
            policy_sha256=c.sha(recipient.policy), informational_valid_to=min(body_end, pointer_end, work_end))

    def refresh_for_save(self):
        """One second genuine disclosure, no Work replay and no budget reset.

        A distinct local Root binds the old exact computation to the new
        request/status/release. It grants no transitive effect permission.
        """
        c.require(not self.refresh_attempted and self.current_record is None, 'stage08_peer_refresh_already_attempted')
        historical = self.informational_current()
        material, recipient = self.material, self.recipient
        original = material.import_record
        self.refresh_attempted = True
        peer._save(recipient.folder / 'save_refresh_attempted.json', dict(owner_operation_id=self.operation,
            historical_accepted_ref=material.accepted_ref, automatic_retry=False))
        started = time.monotonic_ns()
        request, status = recipient.status(original['descriptor'], peer.TASKS['revision2'])
        response = recipient.io(request)
        c.require(response['kind'] == 'BUNDLE', 'stage06_expected_bundle')
        bundle = response['value']
        checked = c.check_bundle(bundle, original['descriptor'], request, status, recipient.policy,
            int(time.time()), peer._read(recipient.store.path)['highwater'], recipient.store.conflicts(), profile=peer.profile())
        peer.exchange.Budget(recipient.folder / 'budgets' / (peer.TASKS['revision2'] + '.json'),
            peer.TASKS['revision2']).received_body(len(c.canonical(bundle['body'])))
        c.require(bundle['body'] == original['bundle']['body'] and bundle['manifest'] == original['bundle']['manifest']
            and recipient.store.import_body(checked, original['descriptor']['value']) == 'DUPLICATE',
            'stage08_peer_refresh_exact_duplicate_required')
        candidate = c.with_id('import', dict(version='g51.import.v01', local_request_ref=request['request_id'],
            pointer_ref=original['descriptor']['value']['pointer_id'], foreign_publisher=peer.ROOT_A,
            foreign_source_ref=peer.SOURCE_REF, foreign_revision=2, received_manifest_hash=c.sha(bundle['manifest']),
            body_hash=c.sha(bundle['body']), receive_event_ref='receive:' + c.sha(bundle),
            validation_results={k: True for k in ('shape', 'signature', 'integrity', 'arithmetic', 'provenance',
                'temporal', 'scope', 'status', 'conflict', 'local_policy')},
            status_entry_hash=checked['status_entry']['entry_hash'], dependency_fingerprint=c.sha(recipient.scenario),
            policy_hash=c.sha(recipient.policy), creates_permission=False))
        c.validate('import', candidate)
        record = dict(descriptor=original['descriptor'], request=request, status=status, bundle=bundle, candidate=candidate)
        current = recipient.check(record)
        expected = {k: v for k, v in historical.items() if k != 'informational_valid_to'}
        review = peer._review(peer.ROOT_B, 'stage08_same_material_current_use',
            dict(import_candidate=candidate, historical_material_sha256=self.material_sha256, retained_work_result_id=material.result_id,
                retained_work_result_sha256=material.result_sha256, current_binding=current),
            dict(exact_same_material=current == expected,
                historical_work_unchanged=self.informational_current() == historical,
                verified_current_disclosure=True, no_effect_permission=True),
            window=(int(time.time()), min(request['deadline'], status['value']['valid_until'],
                bundle['release']['value']['deadline'], historical['informational_valid_to'])))
        c.require(review[2].decision == 'ACCEPT', 'stage08_peer_current_use_root_refused')
        record['review'] = peer.native.root_plain(review)
        reference = peer._save(recipient.folder / 'save_current_import.json', record)
        self.current_record, self.current_review = record, review
        self.current_record_sha256, self.current_review_sha256 = c.sha(record), c.sha(peer.native.root_plain(review))
        self.current()
        proof = dict(schema='radik.stage08.peer_current_use.v01', import_sha256=reference['sha256'],
            historical_accepted_sha256=self.material_sha256,
            work_result_id=material.result_id, work_result_sha256=material.result_sha256,
            current_root_sha256=self.current_review_sha256, current_root_decision_id=review[2].decision_id,
            current_valid_to=self.current_valid_until())
        self._current_proof_bytes = c.canonical(proof)
        self._event('save_current_use', c.decode(c.canonical(dict(proof=proof, import_ref=reference,
            historical_accepted_ref=material.accepted_ref, refresh_wall_ns=time.monotonic_ns() - started,
            duplicate_import=True, new_work_attempts=0))))
        return self.current_use()

    def current_use(self):
        """Fresh checks plus regenerated exact joins, never an aliased PASS."""
        c.require(self.current_record is not None and hasattr(self, '_current_proof_bytes'),
            'stage08_peer_current_use_required')
        end = self.current_valid_until()
        proof = dict(schema='radik.stage08.peer_current_use.v01', import_sha256=c.sha(self.current_record),
            historical_accepted_sha256=self.material_sha256, work_result_id=self.material.result_id,
            work_result_sha256=self.material.result_sha256, current_root_sha256=c.sha(peer.native.root_plain(self.current_review)),
            current_root_decision_id=self.current_review[2].decision_id, current_valid_to=end)
        c.require(c.canonical(proof) == self._current_proof_bytes, 'stage08_peer_current_use_binding_changed')
        return proof

    def current(self):
        c.require(self.material is not None and not self.closed, 'stage08_peer_no_live_result')
        self._pump()
        c.require(self.deadline_ns is None or time.monotonic_ns() < self.deadline_ns, 'stage08_peer_deadline')
        if self.terminal is not None:
            request, terminal = self.terminal
            c.check_status(terminal, self.material.import_record['descriptor']['value'], request,
                self.recipient.policy, int(time.time()), peer._read(self.recipient.store.path)['highwater'])
            raise ValueError('stage08_peer_terminal_status_not_refused')
        current = self.recipient.check(self.current_record or self.material.import_record)
        if self.current_record is not None:
            c.require(c.sha(self.current_record) == self.current_record_sha256
                and c.sha(peer.native.root_plain(self.current_review)) == self.current_review_sha256,
                'stage08_peer_current_proof_changed')
        c.require(c.sha(self.material.accepted) == self.material_sha256
            and self.material.owner_operation_id == self.operation and self.material.owner_task_id == self.task
            and self.material.output_text == self.material.accepted['work']['native_evidence']['result']['output'][0]['value'],
            'stage08_peer_result_changed')
        return current

    def current_valid_until(self):
        """Earliest verified issuer boundary; no fresh request or status is sent."""
        self.current()
        record, accepted = self.current_record or self.material.import_record, self.material.accepted
        now = int(time.time())
        policy = self.recipient.policy
        body_end = c.temporal(record['bundle']['body']['time_envelope'], now, policy)
        pointer_end = c.temporal(record['descriptor']['value']['time_envelope'], now, policy)
        status = record['status']['value']
        work = accepted['work']
        envelope = work['proposal']['time_envelope']
        work_end = int(datetime.fromisoformat(envelope['valid_to']).timestamp())
        c.require(work.get('issuance_profile') == peer.pure.STAGE08_ISSUANCE
            and work.get('validity_utc') == work_end, 'stage08_peer_work_issuance_binding')
        end = min(body_end, pointer_end, record['request']['deadline'],
            record['bundle']['release']['value']['deadline'], status['valid_until'],
            status['checked_at'] + 60, work_end)
        c.require(now < end, 'stage08_peer_current_issuer_expired')
        return end

    def revoke(self):
        c.require(self.material is not None and not self.closed, 'stage08_peer_revoke_order')
        historical_sha256 = c.sha(self.material.accepted)
        before = len(list(self.recipient.folder.glob('revision_*/native_work.json')))
        # Only this predeclared, signed metadata context requests revocation.
        self.terminal = self.recipient.status(self.material.import_record['descriptor'], peer.TASKS['restart'])
        c.require(self.terminal[1]['value']['entry']['state'] == 'REVOKED', 'stage08_peer_revocation_expected')
        peer._save(self.recipient.folder / 'terminal_observation.json',
            dict(request=self.terminal[0], status=self.terminal[1], retained_state=peer._read(self.recipient.store.path)))
        refusal = self.recipient.refuse('stage08_revoked_current_use', 'status_not_active',
            self.current)
        after = len(list(self.recipient.folder.glob('revision_*/native_work.json')))
        c.require(before == after and c.sha(self.material.accepted) == historical_sha256,
            'stage08_peer_revocation_history_or_work_changed')
        self._event('revoked_current_use', dict(refusal=refusal, historical_sha256=historical_sha256,
            consumer_work_before=before, consumer_work_after=after))
        return refusal

    def close(self, *, graceful=True, cleanup_deadline_ns=None):
        if self.closed:
            return self.completion
        if self.cleanup_deadline_ns is None:
            now = time.monotonic_ns()
            self.cleanup_deadline_ns = min(now + 30_000_000_000,
                cleanup_deadline_ns if cleanup_deadline_ns is not None else now + 30_000_000_000)
        self.deadline_ns = (self.cleanup_deadline_ns if self.deadline_ns is None
            else min(self.deadline_ns, self.cleanup_deadline_ns))
        first_error, diagnostics = None, []
        resources = []
        def record(operation, error):
            nonlocal first_error
            if first_error is None:
                first_error = error
            if len(diagnostics) < 64:
                diagnostics.append(dict(operation=operation, error_class=type(error).__name__,
                    observed_ns=time.monotonic_ns(), first_failure_preserved=True))
        def attempt(operation, call):
            try:
                return call()
            except BaseException as error:
                record(operation, error)
                return None
        def descriptor_closed(fd):
            try:
                os.fstat(fd)
            except OSError as error:
                return error.errno == errno.EBADF
            return False
        def close_stream(name, stream, *, durable):
            if stream is None:
                return
            if stream.closed:
                resources.append(dict(resource=name, closed=True))
                return
            fd = attempt(name + '_fileno', stream.fileno)
            if durable:
                attempt(name + '_flush', stream.flush)
                if fd is not None:
                    attempt(name + '_fsync', lambda: os.fsync(fd))
            attempt(name + '_close', stream.close)
            closed = bool(stream.closed) or fd is not None and descriptor_closed(fd)
            if not closed and fd is not None:
                # The same owned descriptor is closed even when buffered flush
                # fails. Other descriptors still receive independent cleanup.
                attempt(name + '_descriptor_close', lambda: os.close(fd))
                closed = descriptor_closed(fd)
            resources.append(dict(resource=name, closed=closed))
        try:
            if graceful and self.recipient is not None and self.child.poll() is None:
                request = peer._request(self.recipient.policy, 'CLOSE', peer.TASKS['restart'])
                response = self.recipient.io(request)
                c.require(response['kind'] == 'CLOSED', 'stage08_peer_close_response')
                value = c.verify(response['value'], self.recipient.policy['peer_keys'], 'CLOSE', c.sha(self.recipient.policy))
                c.require(value == dict(request_ref=request['request_id'], session=1), 'stage08_peer_close_binding')
                self._wait('DONE')
        except BaseException as error:
            record('graceful_close', error)
        finally:
            if self.child is not None:
                try:
                    if self.child.poll() is None and (first_error is not None or not graceful):
                        self.child.send_signal(signal.SIGTERM); self.signals.append('SIGTERM')
                    stop_ns = max(time.monotonic_ns(), self.cleanup_deadline_ns - 2_000_000_000)
                    while self.child.poll() is None and time.monotonic_ns() < stop_ns:
                        self._pump(consume_messages=False)
                        select.select([self.child.stdout, self.child.stderr], [], [], 0.05)
                except BaseException as error:
                    record('child_drain', error)
                # A drain failure cannot bypass the final kill/wait attempt.
                if self.child.returncode is None:
                    def kill():
                        self.child.kill(); self.signals.append('SIGKILL')
                    attempt('child_kill', kill)
                attempt('child_wait', lambda: self.child.wait(timeout=max(0,
                    (self.cleanup_deadline_ns-time.monotonic_ns())/1e9)))
                attempt('child_final_drain', lambda: self._pump(consume_messages=False))
            remaining = []
            for ordinal, fd in enumerate(self.fds):
                attempt('wire_close_' + str(ordinal), lambda fd=fd: os.close(fd))
                closed = attempt('wire_probe_' + str(ordinal), lambda fd=fd: descriptor_closed(fd)) is True
                resources.append(dict(resource='wire_' + str(ordinal), closed=closed))
                if not closed:
                    remaining.append(fd)
            self.fds = remaining
            for name, stream in self.streams.items():
                attempt('log_cleanup_' + name, lambda name=name, stream=stream:
                    close_stream('log_' + name, stream, durable=True))
            if self.child is not None:
                for name in ('stdin', 'stdout', 'stderr'):
                    stream = getattr(self.child, name)
                    attempt('pipe_cleanup_' + name, lambda name=name, stream=stream:
                        close_stream('pipe_' + name, stream, durable=False))
        reaped = self.child is None or self.child.returncode is not None
        expected_resources = len(resources)
        descriptors_complete = all(row['closed'] for row in resources) and not self.fds
        # Outer cleanup exceptions are recorded even if a resource observation
        # itself failed; they cannot be turned into an all-closed claim.
        descriptors_complete = descriptors_complete and not any(row['operation'].startswith(
            ('log_cleanup_', 'pipe_cleanup_')) for row in diagnostics)
        counters = None if self.recipient is None else attempt('wire_counters', self.channel.counters)
        failure = None if first_error is None else dict(error_class=type(first_error).__name__,
            code='stage08_peer_cleanup_failed')
        self.completion = dict(schema='radik.stage08.peer_completion.v01', operation_id=self.operation,
            producer_pid=None if self.child is None else self.child.pid,
            producer_exit_code=None if self.child is None else self.child.returncode,
            producer_reaped=reaped, descriptors_closed=descriptors_complete,
            status=('CLOSED' if failure is None else 'CLOSED_WITH_DIAGNOSTICS')
                if reaped and descriptors_complete else 'UNKNOWN',
            signals=self.signals, failure=failure, secondary_diagnostics=diagnostics,
            resource_closure=resources, observed_resource_count=expected_resources,
            wall_ns=time.monotonic_ns()-self.started_ns, cleanup_deadline_ns=self.cleanup_deadline_ns,
            wire_counters=counters, provider_calls=0)
        self.closed = True
        try:
            peer._save(self.folder / 'completion.json', self.completion)
        except BaseException as error:
            record('completion_persistence', error)
        try:
            self._event('closed', self.completion)
        except BaseException as error:
            record('completion_event', error)
        try:
            peer._save(self.folder / 'cleanup_diagnostics.json', dict(
                first_error_class=None if first_error is None else type(first_error).__name__,
                diagnostics=diagnostics, cleanup_deadline_ns=self.cleanup_deadline_ns,
                producer_reaped=reaped, descriptors_closed=descriptors_complete))
        except BaseException as error:
            record('diagnostics_persistence', error)
        if first_error is not None:
            raise first_error
        c.require(reaped and descriptors_complete and (not graceful or self.child.returncode == 0),
            'stage08_peer_incomplete_close')
        return self.completion
