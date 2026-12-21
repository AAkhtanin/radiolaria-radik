"""One current Stage08 SAVE through the existing native effect boundary.

Source admission is not consent. Construction performs no writes. Only save()
may create the new operation quota and dispatch the exact current accepted text.
The old console, old quota and all earlier effect profiles remain unchanged.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import time

from hedgehog import action_commit_packet_v02 as action
from hedgehog import work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi

from . import native_authority as authority
from .native_document import CurrentDocumentSource, descriptors, normalize_sources
from .save_quota import CONTEXT_KEYS, VERSION, SingleSaveQuota

require, canonical, digest = authority.require, authority.canonical, authority.digest
OPERATION_ID = 'e6eb5722d4734cbebac45e068fc67273'
WORKSPACE = 'workspace/stage08_' + OPERATION_ID
TARGET = 'accepted_live_e6eb5722d473.txt'
SCOPE_PATH = 'review/stage08_full_minimal_stand_passage/v01/save_scope_successor_25.json'
SCOPE_SCHEMA = 'radik.stage08.single_save_scope.v02'
LEGACY_SCOPE_SCHEMA = 'radik.stage08.single_save_scope.v01'
MATERIAL_SCHEMA = 'radik.stage08.final_material.v01'
CURRENT_MATERIAL_SCHEMA = 'radik.stage08.final_material.v02'
HASH = re.compile('[0-9a-f]{64}')
SCOPE_KEYS = {'schema', 'mode', 'operation_id', 'root_id', 'output_directory',
    'target', 'quota_directory', 'material_type', 'max_bytes', 'adapter_id',
    'validity_basis', 'maximum_dispatch_attempts', 'overwrite', 'automatic_retry'}
LEGACY_SCOPE_KEYS = (SCOPE_KEYS - {'validity_basis'}) | {'validity_seconds'}


@dataclass(frozen=True)
class AcceptedFinal:
    """Live final value; its validator must retain the actual Work consumers.

    A JSON reconstruction cannot supply the live Root triple or the current
    object identity. The session independently validates input/result edges,
    native consumer receipts and current source/peer eligibility on each read.
    """
    operation_id: str
    task_id: str
    revision: int
    root_id: str
    transaction_id: str
    result_id: str
    content: str
    material: dict
    root_review: tuple
    accepted_at: int
    valid_to: int


def _owned(project, relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(v not in ('', '.', '..') for v in relative.split('/')),
        'stage08_save_owned_path')
    path = project
    for part in relative.split('/'):
        path /= part
        require(not path.is_symlink(), 'stage08_save_symlink')
    require(path.resolve().is_relative_to(project), 'stage08_save_owned_path')
    return path


def _read(project, relative, cap=65536):
    path = _owned(project, relative)
    before = path.stat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mode, s.st_nlink, s.st_mtime_ns, s.st_ctime_ns)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap
        and identity(before) == identity(opened) == identity(after) and len(raw) == before.st_size,
        'stage08_save_regular_read')
    return raw


def validate_final(value, *, operation_id, root_id, now, max_bytes, informational=False):
    """Validate the current native Root/material binding, never restore it."""
    require(type(value) is AcceptedFinal and value.operation_id == operation_id and value.root_id == root_id,
        'stage08_save_live_result_required')
    require(type(value.revision) is int and value.revision >= 1 and type(value.content) is str
        and 0 < len(value.content.encode('utf-8')) <= max_bytes,
        'stage08_save_material_bound')
    require(type(value.accepted_at) is int and type(value.valid_to) is int
        and value.accepted_at <= now < value.valid_to, 'stage08_save_result_expired')
    material = value.material
    require(type(material) is dict and material.get('schema') in (MATERIAL_SCHEMA, CURRENT_MATERIAL_SCHEMA)
        and material.get('operation_id') == operation_id
        and material.get('content') == value.content and material.get('task_id') == value.task_id
        and material.get('revision') == value.revision, 'stage08_save_material_binding')
    if material['schema'] == CURRENT_MATERIAL_SCHEMA:
        require(material.get('purpose') == ('INFORMATIONAL_COMPOSITION' if informational else 'SAVE_AUTHORIZED'),
            'stage08_save_material_purpose')
        if not informational:
            require(type(material.get('predecessor_result_id')) is str and material['predecessor_result_id']
                and type(material.get('predecessor_material_sha256')) is str
                and HASH.fullmatch(material['predecessor_material_sha256'])
                and type(material.get('peer_current_use')) is dict
                and material['peer_current_use'].get('schema') == 'radik.stage08.peer_current_use.v01',
                'stage08_save_fresh_peer_binding')
    bindings = material.get('input_bindings')
    require(type(bindings) is dict and set(bindings) == {'document', 'peer', 'pure', 'retained_child'}
        and all(type(v) is dict and type(v.get('result_id')) is str and v['result_id']
            and type(v.get('sha256')) is str and HASH.fullmatch(v['sha256']) for v in bindings.values()),
        'stage08_save_input_receipts_required')
    require(type(value.root_review) is tuple and len(value.root_review) == 3,
        'stage08_save_current_root_required')
    root = authority.root_plain(value.root_review)
    candidate = 'radik:stage08:final:' + digest(material)
    require(root['input']['target_root_id'] == root['result']['target_root_id'] == root_id
        and root['input']['transaction_id'] == value.transaction_id
        and root['result']['decision'] == 'ACCEPT'
        and root['result']['selected_candidate_id'] == candidate,
        'stage08_save_current_root_required')
    claims = root['input']['root_review_packet']['synthesis_proposal']['normalized_claims']
    require(any(v['claim_id'] == candidate and v['object_or_value'] == material for v in claims),
        'stage08_save_root_material_claim')
    result_id = 'radik:stage08:accepted:' + digest(dict(material_sha256=digest(material),
        root_decision_id=root['result']['decision_id']))
    require(value.result_id == result_id, 'stage08_save_result_identity')
    return root


@dataclass(frozen=True)
class _OwnerSaveConsent:
    """Exact session binding, never a retained eligibility decision.

    The private SAVE prefix can use one freshly returned owner admission for
    its owner and consent predicates. Independent calls perform the complete
    current check. Only immutable expected bytes survive between calls.
    """
    project: Path
    expected_scope: bytes

    def _checked(self, current):
        require(canonical(current) == self.expected_scope,
            'stage08_save_current_session_admission')
        return current['save_consent']

    def __call__(self):
        from config import stage08_profile
        return self._checked(stage08_profile.require_eligible(self.project))


_OWNER_CONSENT_SLOTS = tuple((name, method, method.__code__, method.__defaults__, method.__kwdefaults__)
    for name, method in (('__call__', _OwnerSaveConsent.__call__), ('_checked', _OwnerSaveConsent._checked)))
_OWNER_CONSENT_DICT = vars(_OwnerSaveConsent)['__dict__']


def _owned_consent_shape(consent, project):
    """Qualify only the exact private callback skipped by the fused prefix."""
    if type(consent) is not _OwnerSaveConsent or _OwnerSaveConsent.__getattribute__ is not object.__getattribute__:
        return False
    layout = vars(_OwnerSaveConsent)
    if (_OwnerSaveConsent.__mro__ != (_OwnerSaveConsent, object)
            or layout.get('__dict__') is not _OWNER_CONSENT_DICT
            or 'project' in layout or 'expected_scope' in layout):
        return False
    fields = _OWNER_CONSENT_DICT.__get__(consent, _OwnerSaveConsent)
    if (type(fields) is not dict or len(fields) != 2 or any(type(key) is not str for key in fields)
            or set(fields) != {'project', 'expected_scope'}
            or type(fields['project']) is not type(project) or type(fields['expected_scope']) is not bytes):
        return False
    return fields['project'] == project and all(layout.get(name) is method
        and method.__code__ is code and method.__defaults__ is defaults and method.__kwdefaults__ is kwdefaults
        for name, method, code, defaults, kwdefaults in _OWNER_CONSENT_SLOTS)


class Stage08Effect:
    """Finite current policy adapter; the native Firewall owns dispatch.

    current_result_reader returns the actual session object. The independent
    current validator must return that identical object after checking native
    producer/consumer edges. current_consent_reader returns this scope digest
    only while the explicit owner operation remains active and unrevoked.
    """
    def __init__(self, *, project, scope_ref, explicit_consent, operation_started_utc=None,
            operation_deadline_utc=None, current_result_reader, validate_current_result,
            source_reader, current_consent_reader, evidence_sink, isolated=False):
        import json
        self.project = Path(project)
        require(self.project.is_absolute() and self.project.resolve(strict=True) == self.project
            and not self.project.is_symlink(), 'stage08_save_project')
        require(type(scope_ref) is dict and set(scope_ref) == {'path', 'sha256', 'size_bytes'}
            and type(scope_ref['sha256']) is str and HASH.fullmatch(scope_ref['sha256']),
            'stage08_save_scope_reference')
        raw = _read(self.project, scope_ref['path'])
        require(len(raw) == scope_ref['size_bytes'] and digest(raw) == scope_ref['sha256'],
            'stage08_save_scope_changed')
        scope = json.loads(raw)
        self.elapsed_authorization = type(scope) is dict and scope.get('schema') == SCOPE_SCHEMA
        require(type(scope) is dict
            and (set(scope) == SCOPE_KEYS and scope['schema'] == SCOPE_SCHEMA
                and scope['validity_basis'] == 'CURRENT_ACCEPTED_RESULT_AND_ISSUERS'
                or set(scope) == LEGACY_SCOPE_KEYS and scope['schema'] == LEGACY_SCOPE_SCHEMA
                and type(scope['validity_seconds']) is int and 0 < scope['validity_seconds'] <= 7800)
            and scope['material_type'] == 'text/plain; charset=utf-8'
            and type(scope['max_bytes']) is int and 0 < scope['max_bytes'] <= 262144
            and scope['adapter_id'] == 'mock_adapter:radik_owned_output'
            and type(scope['maximum_dispatch_attempts']) is int and scope['maximum_dispatch_attempts'] == 1
            and scope['overwrite'] is False and scope['automatic_retry'] is False,
            'stage08_save_scope_contract')
        require(type(isolated) is bool, 'stage08_save_mode')
        if isolated:
            # Isolated grants cannot name the production operation or resources.
            require(scope['mode'] == 'ISOLATED_EFFECT_SEAM'
                and re.fullmatch('fixture_[0-9a-f]{12}', scope['operation_id'])
                and scope['output_directory'] == 'workspace/isolated_effect/output'
                and scope['target'] == 'accepted_live_' + scope['operation_id'][8:] + '.txt'
                and scope['quota_directory'] == 'state/isolated_effect_quota'
                and '/review/stage08_full_minimal_stand_passage/' in str(self.project)
                and '/isolated/' in str(self.project), 'stage08_save_isolated_resource')
        elif scope['mode'] == 'OWNER_STAGE08_REGULAR':
            from config import stage08_profile
            current_scope = stage08_profile.require_eligible(self.project)
            require(current_scope.get('session_mode') == 'INTERACTIVE'
                and (not self.elapsed_authorization or current_scope.get('schema') == 'radik.stage08.regular_admission.v02'
                    and stage08_profile.elapsed_only(self.project))
                and current_scope.get('save_scope_ref') == scope_ref
                and current_scope.get('save_consent') == explicit_consent
                and current_scope['owner_operation_id'].replace('-', '') == scope['operation_id'],
                'stage08_save_fresh_regular_authority')
        else:
            require(self.elapsed_authorization and scope_ref['path'] == SCOPE_PATH and scope['mode'] == 'OWNER_STAGE08'
                and scope['operation_id'] == OPERATION_ID and scope['output_directory'] == WORKSPACE + '/output'
                and scope['target'] == TARGET
                and scope['quota_directory'] == 'state/stage08_save_operations/' + OPERATION_ID,
                'stage08_save_exact_owner_scope')
        now = int(time.time())
        if self.elapsed_authorization:
            require(operation_started_utc is None and operation_deadline_utc is None,
                'stage08_save_no_exam_clock_authority')
        else:
            require(type(operation_started_utc) is int and type(operation_deadline_utc) is int
                and operation_started_utc <= now < operation_deadline_utc
                and operation_deadline_utc - operation_started_utc <= scope['validity_seconds'],
                'stage08_save_operation_validity')
        require(explicit_consent == scope_ref['sha256'], 'stage08_save_explicit_consent_required')
        self.scope, self.scope_ref, self.scope_raw = scope, dict(scope_ref), raw
        self.started, self.deadline = operation_started_utc, operation_deadline_utc
        self.reader, self.validator, self.source_reader = current_result_reader, validate_current_result, source_reader
        self.consent_reader, self.sink = current_consent_reader, evidence_sink
        self.output = _owned(self.project, scope['output_directory'])
        require(self.output.is_dir() and self.output.resolve(strict=True) == self.output,
            'stage08_save_output_directory')
        self.isolated, self.pending, self.quota = isolated, None, None
        prepared = self.reader()
        self._prepared_informational = (type(prepared) is AcceptedFinal
            and prepared.material.get('schema') == CURRENT_MATERIAL_SCHEMA
            and prepared.material.get('purpose') == 'INFORMATIONAL_COMPOSITION')
        if self._prepared_informational:
            require(self.validator(prepared) is prepared, 'stage08_save_prepared_consumer_validation')
            validate_final(prepared, operation_id=scope['operation_id'], root_id=scope['root_id'],
                now=int(time.time()), max_bytes=scope['max_bytes'], informational=True)
            self._prepared_result_id = prepared.result_id
            self._prepared_material_sha256 = digest(prepared.material)
            self._prepared_inputs = canonical({k: prepared.material[k]
                for k in ('task_id', 'revision', 'sources', 'content', 'input_bindings', 'work_result_id')})
        else:
            self._result = self._current_result()
            self._material_sha256 = digest(self._result.material)
        self._content_sha256 = digest(prepared.content.encode('utf-8'))
        self.source = CurrentDocumentSource(prepared.task_id, source_reader, self._policy, lambda: int(time.time()))
        self.source.bind_release(lambda job: require(job['directory']==self.output and
                                 job['current']==self.source.current,'stage08_save_owner'))
        self._admitted_save = authority.admit_save('host:stage08:effect:' + scope['operation_id'])

    def _current_result(self):
        now = int(time.time())
        current_scope = None
        consent = self.consent_reader
        qualified_consent = (self.elapsed_authorization and self.scope['mode'] == 'OWNER_STAGE08'
            and _owned_consent_shape(consent, self.project))
        if not self.elapsed_authorization:
            require(self.started <= now < self.deadline, 'stage08_save_operation_expired')
        if not self.isolated and (self.elapsed_authorization or self.scope['mode'] == 'OWNER_STAGE08_REGULAR'):
            from config import stage08_profile
            # A prepared-read observer is a separate callback boundary. Retain
            # the original independent checks for that path and custom readers.
            context = stage08_profile.current(self.project)
            qualified_consent = (qualified_consent and stage08_profile._PREPARED_READ_OBSERVER.get() is None
                and context is not None and context.owner_admission.get('ack_mode') == stage08_profile.ACKNOWLEDGED_BASELINE_MODE
                and context.owner_admission.get('session_mode') != 'INTERACTIVE')
            if self.elapsed_authorization and qualified_consent:
                current_scope = stage08_profile._require_elapsed_eligible(self.project)
            else:
                if self.elapsed_authorization:
                    require(stage08_profile.elapsed_only(self.project), 'stage08_save_current_elapsed_owner_required')
                current_scope = stage08_profile.require_eligible(self.project)
            require(current_scope.get('save_scope_ref') == self.scope_ref
                and current_scope.get('save_consent') == self.scope_ref['sha256']
                and current_scope['owner_operation_id'].replace('-', '') == self.scope['operation_id'],
                'stage08_save_current_owner_authority')
        require(_read(self.project, self.scope_ref['path']) == self.scope_raw, 'stage08_save_scope_changed')
        if qualified_consent and current_scope is not None:
            require(stage08_profile._PREPARED_READ_OBSERVER.get() is None
                and self.consent_reader is consent and _owned_consent_shape(consent, self.project),
                'stage08_save_current_observer_changed')
        current_consent = (consent._checked(current_scope)
            if qualified_consent and current_scope is not None else self.consent_reader())
        require(current_consent == self.scope_ref['sha256'], 'stage08_save_consent_withdrawn')
        result = self.reader()
        require(self.validator(result) is result, 'stage08_save_current_consumer_validation')
        now = int(time.time())
        if not self.elapsed_authorization:
            require(self.started <= now < self.deadline, 'stage08_save_operation_expired')
        validate_final(result, operation_id=self.scope['operation_id'], root_id=self.scope['root_id'],
            now=now, max_bytes=self.scope['max_bytes'])
        if self._prepared_informational:
            require(result.material.get('schema') == CURRENT_MATERIAL_SCHEMA
                and result.material.get('purpose') == 'SAVE_AUTHORIZED'
                and result.material['predecessor_result_id'] == self._prepared_result_id
                and result.material['predecessor_material_sha256'] == self._prepared_material_sha256
                and canonical({k: result.material[k] for k in
                    ('task_id', 'revision', 'sources', 'content', 'input_bindings', 'work_result_id')}) == self._prepared_inputs,
                'stage08_save_prepared_material_changed')
        elif self.elapsed_authorization and self.scope['mode'] == 'OWNER_STAGE08':
            require(result.material.get('schema') == CURRENT_MATERIAL_SCHEMA
                and result.material.get('purpose') == 'SAVE_AUTHORIZED', 'stage08_save_owner_current_material_required')
        current_sources = descriptors(normalize_sources(self.source_reader()))
        require(result.material['sources'] == current_sources, 'stage08_save_current_sources')
        if hasattr(self, '_result'):
            require(result is self._result and digest(result.material) == self._material_sha256
                and digest(result.content.encode('utf-8')) == self._content_sha256,
                'stage08_save_result_changed')
        if not self.isolated and (self.elapsed_authorization or self.scope['mode'] == 'OWNER_STAGE08_REGULAR'):
            # Result/source validation may pump the peer and invoke evidence
            # callbacks. Re-observe owner authority after those callbacks;
            # no result/peer callback runs after this final owner decision.
            owned_consent = (self.consent_reader is consent and _owned_consent_shape(consent, self.project)
                and stage08_profile._PREPARED_READ_OBSERVER.get() is None)
            if owned_consent:
                fresh_scope = (stage08_profile._require_elapsed_eligible(self.project)
                    if self.elapsed_authorization else stage08_profile.require_eligible(self.project))
                fresh_consent = consent._checked(fresh_scope)
            else:
                fresh_consent = self.consent_reader()
                # A custom reader is another callback, so the full current
                # owner decision follows it rather than preceding it.
                fresh_scope = (stage08_profile._require_elapsed_eligible(self.project)
                    if self.elapsed_authorization else stage08_profile.require_eligible(self.project))
            require(fresh_scope.get('save_scope_ref') == self.scope_ref
                and fresh_scope.get('save_consent') == self.scope_ref['sha256']
                and fresh_scope['owner_operation_id'].replace('-', '') == self.scope['operation_id']
                and fresh_consent == self.scope_ref['sha256']
                and _read(self.project, self.scope_ref['path']) == self.scope_raw,
                'stage08_save_current_owner_authority')
        return result

    def _policy(self):
        return self._policy_for(self._current_result())

    def _policy_for(self, current):
        """Formatting only, within its caller's callback-free checked frame."""
        return dict(save_allowed=True, consent_ref='permission:stage08:' + self.scope_ref['sha256'],
            valid_to=current.valid_to if self.elapsed_authorization else min(self.deadline, current.valid_to),
            revision=current.revision, workspace_ref='radik:owned:output')

    def _grant(self):
        from .stage08_save_preparation import effect_boundary
        effect_boundary(self)
        result = self._current_result()
        if self._prepared_informational and not hasattr(self, '_result'):
            self._result = result
            self._material_sha256 = digest(result.material)
        root = authority.root_plain(result.root_review)
        policy = self._policy_for(result)
        sources = result.material['sources']
        return dict(version=VERSION, kind='STAGE08_CURRENT_COMPOSITE',
            handoff_path=str(_owned(self.project, self.scope_ref['path'])), handoff_sha256=self.scope_ref['sha256'],
            caller_id=self.scope['operation_id'], root_id=result.root_id, task_id=result.task_id,
            result_id=result.result_id, result_sha256=digest(result.material), content_sha256=self._content_sha256,
            root_decision_id=root['result']['decision_id'], root_binding_sha256=digest(root), sources=sources,
            source_scope_sha256=digest(sources), policy_revision=policy['revision'], consent_ref=policy['consent_ref'],
            valid_to=policy['valid_to'], target=self.scope['target'], output_directory=str(self.output))

    def _dispatch(self):
        from .stage08_save_preparation import effect_boundary
        effect_boundary(self)
        result = self._current_result()
        policy = self._policy_for(result)
        admitted = self._admitted_save
        clock = self.source.sample()
        host = hosts.build_root_work_execution_host_v01(owning_root_id=result.root_id,
            registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=(admitted,), packet_bindings=(),
            current_dependency_observations=clock.observations, logical_time_bridge=clock.logical_time_bridge,
            trusted_source=self.source)
        data = dict(content=result.content, result_ref=result.result_id,
            source_scope_sha256=digest(result.material['sources']), target=self.scope['target'])
        job = dict(inputs=data, sources=result.material['sources'], consent_ref=policy['consent_ref'],
            expires=min(policy['valid_to'], int(time.time()) + authority.PENDING_SAVE_SECONDS),
            current=self.source.current, directory=self.output, directory_identity=self.output.resolve(strict=True),
            root_id=result.root_id, definition=admitted.definition, packet_id=None)
        inputs = authority.records({k: ('REFERENCE' if k == 'result_ref' else 'TEXT', v) for k, v in data.items()})
        token = authority.CURRENT_SAVE.set(job)
        try:
            prepared, review, dependency, expires = authority.prepare_save(admitted, inputs, self.source,
                dict(current_composite_accepted=True, actual_consumers_valid=True, exact_scope_consent=True,
                    current_sources=True, current_utc=True, bounded_output=True),
                root_id=result.root_id, task_id=result.task_id, transaction_id=result.transaction_id,
                consent_ref=policy['consent_ref'])
            clock = self.source.sample()
            packet_id, _ = hosts.install_current_action_v01(host, **prepared, expected_revision=host.revision,
                evaluation_time=clock.evaluation_time, evaluation_time_source=clock.evaluation_time_source,
                evaluation_context_id=clock.evaluation_context_id)
            job.update(packet_id=packet_id, expires=expires)
            self.pending = dict(effect_host=host, job=job, prepared=prepared, review=review, dependency=dependency)
            from .stage08_save_preparation import pending_boundary
            pending_boundary(self)
            self.sink('stage08_save_pending', dict(prepared=authority.plain(prepared), root=authority.root_plain(review),
                final_result_id=result.result_id, final_material_sha256=self._material_sha256,
                scope_ref=self.scope_ref, quota_state='RESERVED'))
            clock = self.source.sample()
            registry, revision = hosts.dispatch_current_action_v01(host, packet_id=packet_id, task_id=result.task_id,
                expected_revision=host.revision, evaluation_time=clock.evaluation_time,
                evaluation_time_source=clock.evaluation_time_source, evaluation_context_id=clock.evaluation_context_id)
            attempts = registry.action_packet_fulfillment_attempt_contexts
            require(len(attempts) == 1 and attempts[0].receipt is not None and job.get('readback') is not None,
                'stage08_save_missing_receipt_unknown')
            receipt = dict(schema='radik.stage08.current_save_receipt.v01',
                classification='NATIVE_MOCK_CONSEQUENTIAL_ADAPTER_WITH_ACTUAL_EXCLUSIVE_LOCAL_FILE_WRITE',
                operation_id=self.scope['operation_id'], isolated_test_resource=self.isolated,
                packet_id=packet_id, receipt=abi.kernel_artifact_to_plain_dict_v01(attempts[0].receipt),
                root=authority.root_plain(review), final_root=authority.root_plain(result.root_review),
                final_result_id=result.result_id, final_material_sha256=self._material_sha256,
                input_bindings=result.material['input_bindings'], scope_ref=self.scope_ref,
                readback=job['readback'], host_revision=revision,
                executor_starts=sum(e[0] == 'EXECUTOR_STARTED' for e in host.events))
            return receipt
        finally:
            authority.CURRENT_SAVE.reset(token)

    def _verify_receipt(self, receipt):
        pending = self.pending
        require(pending is not None and pending['effect_host'].registry.action_packet_fulfillment_attempt_contexts,
            'stage08_save_actual_host_required')
        actual = pending['effect_host'].registry.action_packet_fulfillment_attempt_contexts[-1].receipt
        require(actual is not None and receipt['receipt'] == abi.kernel_artifact_to_plain_dict_v01(actual)
            and receipt['packet_id'] == pending['job']['packet_id'] and receipt['executor_starts'] == 1,
            'stage08_save_actual_receipt_binding')
        raw = _read(self.project, self.scope['output_directory'] + '/' + self.scope['target'], self.scope['max_bytes'])
        require(raw == self._result.content.encode('utf-8') and digest(raw) == self._content_sha256
            and receipt['readback']['sha256'] == digest(raw) and receipt['readback']['target'] == self.scope['target'],
            'stage08_save_exact_readback')
        return dict(packet_id=receipt['packet_id'], receipt_id=actual.artifact_id,
            receipt_sha256=digest(receipt['receipt']), readback_sha256=digest(raw), executor_starts=1)

    def save(self):
        """Reserve durably, execute once, retain CLOSED or UNKNOWN forever."""
        if self.quota is not None:
            require(self.quota.state() == 'GRANTED', 'quota_consumed_or_unknown')
        grant = self._grant()
        directory = _owned(self.project, self.scope['quota_directory'])
        # The supervisor prepares the fixed parent before the operation starts.
        require(directory.parent.is_dir() and not directory.parent.is_symlink(), 'stage08_save_quota_parent')
        directory.mkdir(mode=0o700, exist_ok=True)
        self.quota = SingleSaveQuota(directory, grant)
        from .stage08_save_preparation import quota_boundary
        quota_boundary(self)
        context = {k: grant[k] for k in CONTEXT_KEYS}
        receipt = self.quota._run(context, self.scope['target'], self._dispatch, self._verify_receipt)
        require(self.quota.state() == 'CLOSED', 'stage08_save_quota_not_closed')
        self.sink('stage08_save_receipt_readback', dict(receipt=receipt, quota_state='CLOSED', retry_allowed=False))
        return receipt
