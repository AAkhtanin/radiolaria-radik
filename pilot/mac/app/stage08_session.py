"""One finite ordinary session over the existing task dispatcher and consumers.

The scenario supplies commands and source bytes. It never supplies role answers,
Root decisions, Work outputs or state repairs. Evidence is persisted after each
completed command, including before later current-use revocation.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

from config.stage08_commands import Dispatcher, PARAMETERS, exam_inputs, parse, verify_exam

from . import native_authority as authority
from . import pure_capability_work as pure
from .contracts import canonical, digest, require
from .owner_scenario import (DOCUMENT_A, DOCUMENT_B, DOCUMENT_A_UPDATED, GOAL, CRITERION,
    SelectiveScenarioGuard, _checked_result, _latest, _document)
from .qualified_experience import QualifiedExperience, validate_strategy_history
from .stage08_effect import AcceptedFinal, Stage08Effect, _OwnerSaveConsent
from .stage08_composition import compose

def run(*, project, client, operation, scope, emit):
    from . import runtime
    require(Path(project) == runtime.PROJECT and callable(emit), 'stage08_canonical_runtime')
    return runtime.main(client=client, interactive=scope.get('session_mode') == 'INTERACTIVE',
        stage08_context=dict(operation=operation, scope=scope, emit=emit))


class Stage08Session:
    def __init__(self, *, project, client, operation, scope, emit, store, run_task, controllers):
        from config import stage08_profile
        context = stage08_profile.current(project)
        require(context is not None and context.owner_admission == scope
            and operation['owner_operation_id'] == context.owner_admission['owner_operation_id'],
            'stage08_current_operation_required')
        self.context, self.project, self.client = context, Path(project), client
        self.operation, self.scope, self.emit = operation, scope, emit
        self.operation_id = operation['owner_operation_id'].replace('-', '')
        self.input_mode = scope.get('session_mode', 'EXAM_INPUT')
        require(self.input_mode in ('EXAM_INPUT', 'INTERACTIVE'), 'stage08_input_mode')
        self.store, self.run_task, self.controllers = store, run_task, controllers
        self.workspace = self.project / ('workspace/stage08_' + self.operation_id)
        require(not self.workspace.exists() and not self.workspace.is_symlink(), 'stage08_fresh_workspace')
        self.workspace.mkdir(mode=0o700)
        for name in ('input', 'output', 'drs'):
            (self.workspace/name).mkdir(mode=0o700)
        quota_parent = self.project/'state/stage08_save_operations'
        require(not quota_parent.is_symlink(), 'stage08_quota_parent')
        quota_parent.mkdir(mode=0o700, exist_ok=True)
        self.primary = self.secondary = self.guard = self.final = self.composition = None
        self.peer = self.archive_task = self.archive_result = None
        self.ordinal, self.closed, self.saved = 0, False, False
        self.current_command = None
        self.dispatcher = Dispatcher({name: getattr(self, name.replace('-', '_'))
            for name in PARAMETERS}, save_consent=context.save_consent)
        self.catalog = self._catalog()
        self.initial_count = len(client.budget.snapshot()['attempts'])
        self.evidence = []
        from .stage08_replay_contract import _SessionCapture
        self._replay_capture = _SessionCapture(self.project, context.selected['manifest'], self.operation_id)
        self.experience = QualifiedExperience(self.workspace / 'qualified_experience', on_event=client.owner_event_sink)
        self.report = dict(schema='radik.stage08.connected_session.v01', status='OPEN',
            operation_id=self.operation_id, commands=[], input_mode=self.input_mode,
            actual_acceptance='PENDING_INDEPENDENT_REVIEW',
            FULL_MINIMAL_STAND=False, inherited_controls='ACCEPTED_DEPENDENCIES_NOT_RERUN')

    def put(self, label, value):
        from .stage08_save_preparation import active
        prepared = active(self)
        caller = sys._getframe(1)
        if prepared is None:
            reference = self.emit('stage08_' + label, authority.plain(value))
        else:
            with prepared.callback():
                reference = self.emit('stage08_' + label, authority.plain(value))
        require(type(reference) is dict, 'stage08_evidence_reference')
        self._replay_capture.record(label, reference, caller)
        self.evidence.append(reference)
        return reference

    def _catalog(self):
        if self.input_mode == 'EXAM_INPUT':
            return dict(comparison=dict(left=DOCUMENT_A, right=DOCUMENT_B, updated_left=DOCUMENT_A_UPDATED,
                goal=GOAL, criterion=CRITERION), **{
                'archive-desk': dict(document=b'Fictional archive desk opens at 10:00 on Monday. Access is local. No remote booking is offered.\n',
                    goal='Explain the conditions for visiting the fictional archive desk.',
                    criterion='Identify opening time, local access and the absence of remote booking from the source.'),
                'rowan-support': dict(producer_input=dict(revisions=[dict(revision=1,
                    document='Service Rowan support terms.\nRevision: 1.\nSupport call price: 3 USD.\nApplies to informational cost clarification only.\n'),
                    dict(revision=2, document='Service Rowan support terms.\nRevision: 2.\nSupport call price: 4 USD.\nApplies to informational cost clarification only.\n')]),
                    recipient_input=dict(base_price=20, support_calls=2)),
                'archive-shelf': dict(document=b'Archive shelf request.\nSource code: 37.\nRevision: 1.\nUse: informational shelf label only.\n')})
        from config import stage08_profile as profile
        catalog = profile.reference(self.project, self.scope['input_catalog_ref'])
        require(catalog.get('operation_id') == self.operation_id, 'stage08_catalog_operation')
        result = {name: dict(catalog[name]) for name in ('comparison', 'archive-desk', 'rowan-support', 'archive-shelf')}
        for name, fields in (('comparison', ('left', 'right', 'updated_left')),
                ('archive-desk', ('document',)), ('archive-shelf', ('document',))):
            for field in fields:
                ref = result[name][field]
                raw = profile.read(self.project, ref['path'])
                require(len(raw) == ref['size_bytes'] and digest(raw) == ref['sha256']
                    and 0 < len(raw) <= 262144, 'stage08_catalog_raw_source_changed')
                raw.decode('utf-8')
                result[name][field] = raw
        for name in ('comparison', 'archive-desk'):
            require(all(type(result[name][key]) is str and 0 < len(result[name][key]) <= 4096
                for key in ('goal', 'criterion')), 'stage08_catalog_task_text')
        return result

    def controller(self):
        require(self.primary in self.controllers, 'stage08_primary_not_executed')
        return self.controllers[self.primary]

    def current_documents(self):
        from .stage08_save_preparation import active
        prepared = active(self)
        if prepared is not None:
            return prepared.document()
        controller = self.controller()
        controller.current()
        accepted = _checked_result(self.store, self.primary, controller)
        require(accepted['task_id'] == self.primary and accepted['work']['native_revision'] == 1,
            'stage08_current_revision_required')
        return accepted

    def _create(self, label, raws, *, goal, criterion, profile='compare', required_route=None):
        sources = []
        for index, raw in enumerate(raws):
            relative = 'workspace/owner_documents/input/stage08_' + self.operation_id + '_' + label + '_' + str(index) + '.txt'
            path = _document(self.project, relative, raw)
            source_id = self.store.register_source(str(path), path.name, raw)
            sources.append(dict(path=str(path), source_ref=source_id, sha256=digest(raw)))
        task = self.store.create(goal=goal, source_ids=tuple(row['source_ref'] for row in sources),
            profile=profile, criterion=criterion, topic='stage08_' + label + '_' + self.operation_id,
            required_route=required_route)
        return task, sources

    def dispatch(self, command):
        native = self.input_mode == 'INTERACTIVE'
        span = 'stage08_command_' + str(self.ordinal)
        primary = None
        self.current_command = 'INVALID_COMMAND'
        if native:
            self.emit(dict(kind='PHASE_ENTER', phase='NATIVE', span_id=span, native=True))
        try:
            parsed = parse(command, save_consent=self.context.save_consent)
            self.current_command = parsed['action']
            if native:
                self._interactive_event('COMMAND_STARTED', action=parsed['action'])
            return self._dispatch(parsed)
        except BaseException as error:
            primary = error
            try:
                observed = time.monotonic_ns()
                first = getattr(error, 'stage08_first_failure_ns', None)
                if type(first) is not int or not self.context.started_ns <= first <= observed:
                    error.stage08_first_failure_ns = observed
            except BaseException:
                pass
            raise
        finally:
            if native:
                try:
                    self.emit(dict(kind='PHASE_EXIT', phase='NATIVE', span_id=span, native=True))
                except BaseException:
                    if primary is None:
                        raise

    def _dispatch(self, command):
        require(not self.closed, 'stage08_session_closed')
        before = len(self.client.budget.snapshot()['attempts'])
        started = time.monotonic_ns()
        parsed, _ = self.dispatcher.dispatch(command)
        action = parsed['action']
        print('Stage08 completed command: ' + action, flush=True)
        after = len(self.client.budget.snapshot()['attempts'])
        require(after - self.initial_count <= 9, 'stage08_attempt_cap')
        expected = 3 if action in ('run-primary', 'run-secondary', 'continue-primary') else 0
        require(after - before == expected, 'stage08_command_attempt_count')
        row = dict(ordinal=self.ordinal, command=action, parameters=parsed['parameters'], status='COMPLETED',
            selected_task_id=self.store.state['selected_task_id'], attempt_delta=after-before,
            cumulative_attempts=after-self.initial_count, elapsed_ns=time.monotonic_ns()-started,
            store_sha256=digest(self.store.snapshot()))
        self.report['commands'].append(row)
        self.put('command_' + str(self.ordinal), row)
        self.ordinal += 1

    def _interactive_event(self, state, *, action=None, input_kind=None, ordinal=None):
        # This cheap observation is not a readback, Root decision or permission.
        return self.emit(dict(kind='INTERACTIVE_STATE',
            phase='FINALIZATION' if state == 'CLOSING' else 'SETUP', state=state,
            input_ordinal=self.ordinal if ordinal is None else ordinal,
            owner_operation_id=self.operation['owner_operation_id'], run_id=self.scope['run_id'],
            action=action, input_kind=input_kind))

    def run(self):
        primary = None
        try:
            if self.input_mode == 'EXAM_INPUT':
                for command in exam_inputs(save_consent=self.context.save_consent):
                    self.dispatch(command)
                verify_exam(self.dispatcher)
            else:
                while not self.closed:
                    # The constructor/runtime have completed. Readiness is emitted
                    # by this exact child immediately before its real input wait.
                    self._interactive_event('READY')
                    line = sys.stdin.buffer.readline(4097)
                    self._interactive_event('INPUT_RECEIVED', input_kind='LINE' if line else 'EOF')
                    require(len(line) <= 4096, 'stage08_command_size')
                    ordinal = self.ordinal
                    self.dispatch(line.decode('utf-8') if line else {'action': 'exit', 'parameters': {}})
                    self._interactive_event('COMMAND_FINISHED', action=self.current_command, ordinal=ordinal)
                    if self.closed:
                        self._interactive_event('CLOSING', ordinal=ordinal)
            complete = set(PARAMETERS) <= self.dispatcher.completed
            self.report.update(status=('COMPLETED_AWAITING_INDEPENDENT_ACTUAL_ACCEPTANCE'
                if self.input_mode == 'EXAM_INPUT' and complete else 'ORDINARY_SESSION_CLOSED'),
                attempts=len(self.client.budget.snapshot()['attempts'])-self.initial_count,
                E_calls=0 if self.guard is None else self.guard.before_e_calls, one_SAVE=self.saved,
                one_E=0 if self.guard is None else self.guard.before_e_calls,
                completed_exam=self.input_mode == 'EXAM_INPUT' and complete,
                final_result_id=None if self.final is None else self.final.result_id)
            self.put('session_return', self.report)
            return 0
        except BaseException as error:
            primary = error
            self.first_failure_ns = getattr(error, 'stage08_first_failure_ns', time.monotonic_ns())
            try:error.stage08_first_failure_ns = self.first_failure_ns
            except BaseException:pass
            code = getattr(error, 'code', None)
            if type(code) is not str:code = error.args[0] if error.args and type(error.args[0]) is str else ''
            if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,159}', code):code = 'stage08_session_command_failed'
            self.report.update(status='FAILED', failed_command=self.current_command,
                failure_type=type(error).__name__, failure_code=code, automatic_retry=False)
            failure_ref = None
            try:failure_ref = self.put('session_failure', self.report)
            except BaseException as persistence_error:
                self.report['failure_persistence_error_class'] = type(persistence_error).__name__
            try:
                event = dict(kind='PRIMARY_FAILURE', phase='FINALIZATION',
                    failure=dict(phase='STAGE08_SESSION', error_class=type(error).__name__, code=code),
                    first_failure_ns=self.first_failure_ns, primary_persistence_failed=failure_ref is None)
                if failure_ref is not None:event['readback_ref'] = failure_ref
                self.emit(event)
            except BaseException:pass
            raise
        finally:
            if self.peer is not None:
                try:
                    self.peer.close(graceful=primary is None,
                        cleanup_deadline_ns=None if primary is None else self.first_failure_ns + 30_000_000_000)
                except BaseException:
                    if primary is None:
                        raise

    def create_primary(self, *, sources):
        selected = self.catalog[sources]
        self.primary, self.documents = self._create('comparison', (selected['left'], selected['right']),
            goal=selected['goal'], criterion=selected['criterion'], required_route='nested')
        self.put('primary_intake', dict(task_id=self.primary, task=self.store.spec(self.primary).plain(),
            documents=self.documents, parent_operation=self.operation_id))

    def run_primary(self, *, task):
        self.run_task(self.primary)
        controller = self.controller()
        self.cold = _checked_result(self.store, self.primary, controller)
        require(controller.memory_origin is None and controller.candidate['program']['route'] == 'nested',
            'stage08_cold_nested_required')
        require(controller.control_bundle is not None and controller.review_bindings,
            'stage08_required_work_review_missing')
        self.guard = SelectiveScenarioGuard(controller, self.documents[0]['source_ref'],
            digest(self.catalog['comparison']['updated_left']))
        controller.owner_scenario_guard = self.guard
        self.put('cold_actual', self.cold)

    def qualify_experience(self, *, task):
        self.cold_experience = self.experience.consume(self.controller(), cold=True)
        self.feedback = self.experience.observe(self.controller(), predicted=True)
        self.put('prospective_qualified_experience', self.feedback)

    def switch_topic(self, *, sources):
        selected = self.catalog[sources]
        self.secondary, _ = self._create('other_topic', (selected['document'],), profile='explain',
            goal=selected['goal'], criterion=selected['criterion'])
        require(self.store.state['selected_task_id'] == self.secondary, 'stage08_topic_switch')

    def run_secondary(self, *, task):
        self.run_task(self.secondary, prepare_continuation=False)
        self.put('secondary_actual', _checked_result(self.store, self.secondary, self.controllers[self.secondary]))

    def return_primary(self, *, task):
        before = self.store.state['tasks'][self.primary]['results'][:]
        self.store.select(self.primary)
        controller = self.controller(); controller.current()
        selection = controller.memory.select(sources=controller.initial_sources, task_id=self.primary,
            topic_id=controller.spec.topic, intent=controller.spec.goal, criterion=controller.spec.criterion,
            now=controller.now())
        require(selection is not None and selection.material['outcome']['result_id'] == self.cold['result_id']
            and self.store.state['tasks'][self.primary]['results'] == before, 'stage08_return_current_memory')
        self.put('return_memory', dict(task_id=self.primary, selection=authority.plain(selection),
            preserved_results=before, authority_restored=False))

    def use_experience(self, *, task):
        self.qualified = self.experience.consume(self.controller())
        validate_strategy_history(self.controller(), self.qualified)
        cold, warm = self.cold_experience.report, self.qualified.report
        require(warm['history_ref'] is not None and warm['history_ref'] != cold['history_ref']
            and (warm['selected_operation'] != cold['selected_operation']
                or (warm['mandatory_check'] is None) != (cold['mandatory_check'] is None)),
            'stage08_experience_must_change_work')
        self.put('experience_actual_consumer', warm)

    def change_source(self, *, source, revision):
        path = Path(self.documents[0]['path'])
        selected = self.catalog['comparison']
        _document(self.project, str(path.relative_to(self.project)), selected['updated_left'], previous=selected['left'])
        require(self.store.register_source(str(path), path.name, selected['updated_left']) == self.documents[0]['source_ref'],
            'stage08_same_logical_source')
        self.put('source_change', dict(task_id=self.primary, source_ref=self.documents[0]['source_ref'],
            before_sha256=digest(selected['left']), after_sha256=digest(selected['updated_left'])))

    def continue_primary(self, *, task):
        self.run_task(self.primary, source_update=True)
        controller = self.controller()
        require(self.guard.before_e_calls == 1 and controller.native_revision == 1,
            'stage08_one_selective_E')
        current = self.current_documents()
        self.put('continued_current_actual', current)
        from .native_consumer import read_current as read_current_native_consumer
        native_ref, native = read_current_native_consumer(controller)
        business_ref, business = _latest(controller, 'dynamic_delta_business_consumer')
        require(native['consumer']['native_E'] == native['consumer']['native_retained_consumer'] == 'PASS'
            and business['status'] == 'PASS' and business['unchanged_business_outputs_consumed'] == 1
            and business['full_recompute'] is False, 'stage08_fresh_selective_consumers')
        historical = business['historical_bindings'][str(self.guard.topology['retained_index'])]
        parent = controller.results[-1]
        value = authority.values(parent.invocation.inputs)['branch' + str(self.guard.topology['retained_index'])]
        require(value == historical['value']['value'] and business['actual_parent_result'] == authority.plain(parent.result),
            'stage08_retained_actual_parent_bytes')
        self.retained = dict(historical=historical, parent_result_id=parent.result.result_id,
            parent_input_sha256=digest(value.encode()), native_return_ref=native_ref, business_ref=business_ref)
        self.put('delta_actual_consumers', dict(retained=self.retained, pre_E=self.guard.pre_e_receipt))

    def peer_current(self, *, source):
        from .stage08_peer import Stage08PeerSession
        scenario = self.catalog[source]
        from .stage08_entry import spawn_producer
        accepted = self.current_documents()
        self.peer = Stage08PeerSession(folder=self.workspace/'peer', scenario=scenario,
            owner_task_id=self.primary, owner_operation_id='operation:stage08:' + self.operation_id,
            owner_input_binding=dict(result_id=accepted['result_id'], sha256=digest(accepted)),
            deadline_ns=self.context.deadline_ns, evidence_sink=self.put,
            spawn_producer=lambda read_fd, write_fd, folder: spawn_producer(read_fd, write_fd, folder, context=self.context))
        self.peer.start()
        self.peer_material = self.peer.consume()
        self.put('peer_current_for_task', self.peer_material)

    def archive_label(self, *, source):
        from .stage08_worker_route import WorkerRoute
        ref = dict(self.scope['worker_manifest_ref'])
        ref['path'] = str(self.project/ref['path'])
        with WorkerRoute(folder=self.workspace/'pure_workers', manifest_ref=ref,
                operation_id=self.operation_id, deadline_ns=self.context.deadline_ns, evidence_sink=self.put) as route:
            self._archive_work()
            route.observe([self.archive_attempt.worker_result,
                self.archive_task['host'].pure_guest_evidence[0].worker_result])

    def _archive_work(self):
        document = self.catalog['archive-shelf']['document'].decode('utf-8')
        path = self.workspace/'input'/'archive.txt'
        with path.open('xb') as stream:
            stream.write(document.encode()); stream.flush(); os.fsync(stream.fileno())
        self.archive_binding = dict(path=str(path), sha256=digest(document.encode()), revision=1,
            task_id=self.primary, operation_id=self.operation_id)
        def current():
            require(path.read_bytes() == document.encode() and not path.is_symlink(), 'stage08_archive_current_source')
            self.current_documents()
            return self.archive_binding
        task = pure.build_task(task_id=self.primary + ':archive', root_id=self.scope['save_root_id'],
            document=document, logical_time=1014, current_reader=current)
        self.archive_task = task
        self.put('archive_missing_need', pure.task_witness(task))
        pure.review(task, task['need'].need_id, 'approve_finite_archive_generation', self.archive_binding)
        proposal = pure.pure.generate_controlled_pure_candidate_v01(task['host'], need=task['need'],
            expected_revision=task['host'].state_revision)
        attempt, package = pure.pure.admit_pure_candidate_v01(task['host'], need=task['need'],
            source=proposal.wat, source_format='wat', contract_version=pure.pure.CONTRACT_VERSION,
            expected_revision=task['host'].state_revision)
        self.put('archive_admission', pure.plain(dict(attempt=attempt, package=package)))
        self.archive_attempt = attempt
        require(attempt.admitted and package is not None and len(attempt.worker_result.trials) == 256,
            'stage08_archive_admission_failed')
        self.archive_result = pure.continue_task(task, package)
        self.put('archive_same_task_consumption', pure.plain(dict(task=pure.task_witness(task),
            continuation={k: v for k,v in self.archive_result.items() if k != 'common'})))

    def input_bindings(self, *, informational=False):
        from .stage08_save_preparation import active
        prepared = active(self)
        if prepared is not None:
            return prepared.bindings(informational=informational)
        document = self.current_documents()
        self.peer.informational_current() if informational else self.peer.current()
        peer = self.peer_material
        require(peer is self.peer.material and peer.owner_task_id == self.primary
            and peer.owner_input_binding == dict(result_id=document['result_id'], sha256=digest(document)),
            'stage08_peer_current_identity')
        task, archive = self.archive_task, self.archive_result
        require(task is not None and archive is not None, 'stage08_archive_required')
        task['current']()
        pure.pure.validate_pure_guest_evidence_v01(task['host'].pure_guest_evidence[0], host=task['host'])
        context = pure.work.work_continuation_context_v01(task['host'],
            task_id=task['need'].permission.task_id, expected_revision=task['host'].state_revision)
        require(pure.work.validate_work_continuation_outcome_v01(archive['final'], context=context,
            **archive['common']) == (True, ()), 'stage08_archive_current_continuation')
        row = next(row for row in archive['final'].results if row.work_id == 'label')
        guest = next(row for row in archive['final'].results if row.work_id == 'need')
        encoded = authority.values(guest.result.output)['value']
        require(row.result.output[0].value == archive['label']
            and authority.values(row.invocation.inputs)['value'] == encoded
            and any(edge.source_artifact_id == guest.result.result_id for edge in row.consumed_fields),
            'stage08_archive_result_identity')
        def bound(kind, identity, value):
            return dict(kind=kind, result_id=identity, sha256=digest(value), value=value)
        return dict(document=bound('document', document['result_id'], document['content']),
            peer=bound('peer', peer.result_id, json.loads(peer.output_text)),
            pure=bound('pure', row.result.result_id, dict(label=row.result.output[0].value, encoded=encoded)),
            retained_child=bound('retained_child', self.retained['historical']['result_id'], self.retained))

    def compose_final(self, *, task):
        # Composition consumes exact retained information. Its old transport
        # lease is historical evidence, never prospective SAVE permission.
        bindings = self.input_bindings(informational=True)
        self.composition = compose(task_id=self.primary, root_id=self.scope['save_root_id'],
            source_context=self.controller().family.source_context, bindings=bindings,
            current_reader=lambda: dict(bindings=self.input_bindings(informational=True), task=self.primary, revision=1), evidence_sink=self.put,
            issuance_profile='radik.stage08.composition_issuance.v03',
            issuer_valid_to=min(self.current_documents()['valid_to'], self.peer.informational_current()['informational_valid_to']))
        output = self.composition.validate()
        now = int(time.time())
        material = dict(schema='radik.stage08.final_material.v02', purpose='INFORMATIONAL_COMPOSITION',
            operation_id=self.operation_id, task_id=self.primary, revision=1,
            sources=self.current_documents()['sources'], **output)
        transaction = 'transaction:' + self.primary
        root = authority.root_review('radik:stage08:final:' + digest(material), material,
            dict(current_inputs=bindings == self.input_bindings(informational=True), actual_work=True, selective_E=True), now,
            transaction_id=transaction, owning_root_id=self.scope['save_root_id'])
        require(root[2].decision == 'ACCEPT', 'stage08_final_root_refused')
        identity = 'radik:stage08:accepted:' + digest(dict(material_sha256=digest(material), root_decision_id=root[2].decision_id))
        self.final = AcceptedFinal(self.operation_id, self.primary, 1, self.scope['save_root_id'], transaction,
            identity, material['content'], material, root, now, min(self.composition.valid_to, self.current_documents()['valid_to']))
        self.validate_final(self.final)
        self.put('final_accepted_material', dict(material=material, result_id=identity, root=authority.root_plain(root),
            task_id=self.primary, current_valid_to=self.final.valid_to))
        from hedgehog.drs import LocalDRS
        from hedgehog.local_drs_resolver import write_semantic_record, SemanticDRSRecordInput
        write_semantic_record(LocalDRS(self.workspace/'drs'), SemanticDRSRecordInput(record_id=identity,
            domain='RADIK_STAGE08_ACCEPTED_NOTE', content=dict(material=material, result_id=identity,
                root=authority.root_plain(root), historical_evidence_only=True, authority_restored=False),
            semantic_keys=('comparison', 'support', 'archive')))

    def validate_final(self, value):
        from .stage08_save_preparation import active
        prepared = active(self)
        if prepared is not None:
            return prepared.validate_final(value)
        require(value is self.final and value is not None and self.composition is not None, 'stage08_live_final_identity')
        actual = self.composition.validate()
        require(value.content == actual['content'] and value.material['input_bindings'] == actual['input_bindings']
            and value.material['work_result_id'] == actual['work_result_id'], 'stage08_final_native_binding')
        if value.material.get('purpose') == 'SAVE_AUTHORIZED':
            self.peer.current()
            require(value.material['peer_current_use'] == self.peer.current_use()
                and value.material['predecessor_result_id'] == self.informational_final.result_id
                and value.material['predecessor_material_sha256'] == digest(self.informational_final.material)
                and int(time.time()) < min(self.composition.valid_to, self.peer.current_valid_until(),
                    self.current_documents()['valid_to']), 'stage08_final_fresh_authorization')
        return value

    def _authorize_save(self):
        """Derive a distinct final Root after immutable SAVE preparation.

        This shared ordinary consumer performs no effect or quota reservation.
        Its coherent peer refresh is single-use within the existing budget.
        """
        # Immutable composition validation, scope preparation and capability
        # admission above precede the fresh Gate5 cut. No quota/effect exists.
        from .stage08_save_preparation import active
        prepared = active(self)
        values=None
        self.informational_final = self.final
        if prepared is None:
            self.peer_use = self.peer.refresh_for_save()
            output = self.composition.validate()
        else:
            # An external interaction owns no prepared consumer view. Re-entry
            # checks actual selected data; immutable computation stays held.
            with prepared.callback():
                self.peer_use = self.peer.refresh_for_save()
                # Preserve the cut even if callback-exit revalidation refuses.
                prepared.mark_peer_refresh()
            values=prepared.current_values()
            require(values['peer_use']==self.peer_use,'stage08_save_fresh_projection_peer_join')
            output = values['output']
        if prepared is not None:
            require(_OwnerSaveConsent(self.project, canonical(self.scope))() == self.context.save_consent,
                'stage08_save_consent_withdrawn')
        bindings = self.input_bindings() if values is None else values['bindings']
        now = int(time.time())
        material = dict(schema='radik.stage08.final_material.v02', purpose='SAVE_AUTHORIZED',
            operation_id=self.operation_id, task_id=self.primary, revision=1,
            predecessor_result_id=self.informational_final.result_id,
            predecessor_material_sha256=digest(self.informational_final.material), peer_current_use=self.peer_use,
            sources=(self.current_documents() if values is None else values['document'])['sources'], **output)
        root = authority.root_review('radik:stage08:final:' + digest(material), material,
            dict(current_inputs=output['input_bindings'] == {k: {n: row[n] for n in ('result_id', 'sha256')}
                for k, row in bindings.items()}, fresh_peer_current_use=True, actual_work=True, exact_owner_consent=True),
            now, transaction_id=self.informational_final.transaction_id, owning_root_id=self.scope['save_root_id'])
        require(root[2].decision == 'ACCEPT', 'stage08_final_save_root_refused')
        identity = 'radik:stage08:accepted:' + digest(dict(material_sha256=digest(material), root_decision_id=root[2].decision_id))
        self.final = AcceptedFinal(self.operation_id, self.primary, 1, self.scope['save_root_id'],
            self.informational_final.transaction_id, identity, material['content'], material, root, now,
            min(self.composition.valid_to, self.current_documents()['valid_to'], self.peer.current_valid_until())
                if values is None else min(self.composition.valid_to,values['document']['valid_to'],values['validity']))
        if prepared is not None:
            prepared.bind_final(self.final)
        self.validate_final(self.final)
        self.put('save_authorized_material', dict(material=material, result_id=identity,
            root=authority.root_plain(root), task_id=self.primary, current_valid_to=self.final.valid_to))

    def save_once(self, *, scope_sha256):
        from .stage08_save_preparation import prepared_save
        require(scope_sha256 == self.context.save_consent == self.scope['save_scope_ref']['sha256'],
            'stage08_save_explicit_consent_required')
        with prepared_save(self) as prepared:
            from config import stage08_profile
            current_consent = _OwnerSaveConsent(self.project, canonical(self.scope))
            legacy_clock = {} if stage08_profile.elapsed_only(self.project) else dict(
                operation_started_utc=self.context.started_utc,
                operation_deadline_utc=self.context.started_utc + self.scope['limits']['operation_seconds'])
            effect = Stage08Effect(project=self.project, scope_ref=self.scope['save_scope_ref'],
                explicit_consent=self.context.save_consent, **legacy_clock,
                current_result_reader=lambda: self.final, validate_current_result=self.validate_final,
                source_reader=prepared.sources, current_consent_reader=current_consent,
                evidence_sink=self.put)
            prepared.bind_effect(effect)
            self._authorize_save()
            self.save_receipt = effect.save()
            self.saved = True
            self.put('one_save_receipt', self.save_receipt)
            host = effect.pending['effect_host']
            starts = sum(event[0] == 'EXECUTOR_STARTED' for event in host.events)
            quota_bytes = effect.quota.path.read_bytes()
            require(starts == 1 and effect.quota.state() == 'CLOSED', 'stage08_save_actual_closed')
            try:
                effect.save()
            except ValueError as error:
                require(error.args == ('quota_consumed_or_unknown',)
                    and effect.quota.path.read_bytes() == quota_bytes and effect.quota.state() == 'CLOSED'
                    and sum(event[0] == 'EXECUTOR_STARTED' for event in host.events) == starts,
                    'stage08_repeat_save_exact_refusal')
                self.put('repeated_save_refused', dict(reason=error.args[0], second_effect=False,
                    executor_starts_before=starts, executor_starts_after=starts,
                    quota_before_sha256=digest(quota_bytes), quota_after_sha256=digest(effect.quota.path.read_bytes())))
            else:
                raise ValueError('stage08_repeated_save_not_refused')

    def peer_revoke(self, *, source):
        self.put('peer_revoked_current_use', self.peer.revoke())

    def cancel_pending(self, *, sources):
        task = self.store.create(goal='Explain the archive desk conditions.', profile='explain',
            criterion='Explain only the stated opening time.', source_ids=self.store.spec(self.secondary).source_ids,
            topic='stage08_cancelled_' + self.operation_id)
        self.store.cancel(task)
        require(self.store.state['tasks'][task]['status'] == 'CANCELLED'
            and not self.store.state['tasks'][task]['results'], 'stage08_cancelled_no_consumer')
        self.put('cancelled', dict(task_id=task, state=self.store.state['tasks'][task]))

    def replay(self, *, evidence):
        from .stage08_replay import replay, seal_records
        from .stage08_replay_contract import _context_from_session_seal
        references = tuple(self.evidence)
        context_body = self._replay_capture.body(references, transaction_id=self.final.transaction_id,
            owner_root_id=self.final.root_id)
        seal = seal_records(self.project, references, transaction_id=self.final.transaction_id,
            owner_root_id=self.final.root_id, capture_context=context_body)
        seal_ref = self.put('evidence_seal', seal)
        context = _context_from_session_seal(context_body, seal_ref)
        self.put('offline_replay', replay(self.project, references, seal_ref=seal_ref, capture_context=context))

    def exit(self):
        require(self.store.state['active_task_id'] is None, 'stage08_active_task_on_exit')
        if self.input_mode == 'EXAM_INPUT':
            require(self.saved and self.final is not None, 'stage08_incomplete_exam_exit')
        if self.peer is not None:
            self.put('peer_terminal', self.peer.close())
        self.closed = True
