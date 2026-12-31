"""Owned station input → ordinary registered Work review → observed consumption."""
from datetime import datetime, timezone
import time

from config import stage08_profile
from . import pilot_state
from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import abi_v01 as abi, effect_firewall_v01 as firewall, execution_mode_router_v01 as router
from hedgehog.kernel import root_decision_v01 as roots, station_runtime_v01 as station, work_composition_v01 as work
from .contracts import digest, require
from . import native_authority as authority, pure_capability_work as inherited
from .dynamic_control import prepare_conditional_review
from .dynamic_temporal import informational_valid_to
from .pilot_station_evidence import CONNECTED_TOPIC, TOPIC, RESULT, approved, parse_capture, public_summary, statement, validate_proposal


def station_consume_v01(invocation):
    read, = invocation.inputs
    return (action.build_action_effect_parameter_record_v01(parameter_name='observed',
        value_type='INTEGER', value=read.value),)


def station_input_v01(definition, inputs):
    from hedgehog.kernel import effect_firewall_v01 as firewall

    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs,
        invocation_id=None, valid=not reasons, reason_codes=reasons)


def station_check_v01(definition, invocation, output):
    from hedgehog.kernel import effect_firewall_v01 as firewall

    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    if not reasons and output != station_consume_v01(invocation):
        reasons = ('station_consumer_value',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=output,
        invocation_id=invocation.invocation_id, valid=not reasons, reason_codes=reasons)


def run(project, operation, spec, sources, read_current, emit, *, role_run=None, read_request=None):
    from config import pilot_layout
    from .dynamic_roles import DynamicRoleRun

    connected = spec.topic == CONNECTED_TOPIC
    require(approved(project, connected=connected) and spec.topic in (TOPIC, CONNECTED_TOPIC)
        and (type(role_run) is DynamicRoleRun and role_run.spec == spec and callable(read_request)
            if connected else role_run is None and read_request is None),
        'station_work_not_admitted')
    proposal = role_run.station_proposal() if connected else None
    request_proof = read_request() if connected else None
    if connected:
        require(request_proof['observation_sha256']==sources[0]['sha256']
            and request_proof['intake_root']==role_run.controller.intake_context()['intake_root_ref'],
            'station_request_live_join')
        validate_proposal(proposal, spec.plain(), sources[0]['sha256'],
            read=lambda path: pilot_layout.read(project, path))
    emit({'stage':'LOCAL_STATION_CALLBACKS'})
    window = parse_capture(sources)
    now = int(time.time())
    from config.pilot_genesis import personal_policy
    policy = pilot_state.basis(project, require_current=True)['policy']
    valid_to = informational_valid_to(now, *(() if personal_policy(policy) else (policy['expires_at'],)))
    require(window.acquired_at <= now < valid_to, 'station_work_time')
    task_id = spec.task_id
    root_id = role_run.controller.root_id if connected else 'root:radik:station:' + operation['owner_operation_id']
    host_ref = 'host:' + root_id
    admission = station_consumer(host_ref)
    source_rows = [{name: row[name] for name in ('source_ref', 'revision', 'sha256')} for row in sources]
    binding = dict(task_id=task_id, goal=spec.goal, criterion=spec.criterion, sources=source_rows,
        operation_id=operation['owner_operation_id'], root_id=root_id, station_profile=station.PROFILE)
    if connected:
        source = role_run.family.source_context
        transaction = role_run.family.scope['transaction_id']
        binding['proposal_sha256'] = digest(proposal)
        binding['request_sha256'] = digest(request_proof)
        valid_to = min(valid_to, role_run.family.scope['valid_to'])
        require(now < valid_to, 'station_work_time')
    else:
        source = inherited.source_context(task_id, now, station=binding)
        transaction = 'transaction:' + task_id
    stamp = lambda tick: datetime.fromtimestamp(tick, timezone.utc).isoformat()
    semantic = abi.build_kernel_artifact_v01(abi_version='v1.0', artifact_id='station-task:'+digest(binding),
        artifact_type='SemanticArchitectProposal', schema_version='v1', transaction_id=transaction,
        owner_root_id=root_id, source_component='radik:station:intake', authority_class='ADVISORY',
        lifecycle_state='PROPOSED', payload=binding, trace_refs=('intent:'+task_id,),
        parent_refs=(source.bsep_packet['packet_id'],), time_envelope=dict(pt_created_at=stamp(now),
        kt_asof=stamp(now), et_observed_at=stamp(window.acquired_at), ct_session_anchor=task_id,
        ttl_seconds=valid_to-now, freshness_class='static', valid_from=stamp(now), valid_to=stamp(valid_to)))
    common = dict(catalogue=(admission,), source_context=source, semantic_proposal=semantic)
    item = work.WorkItemV01('station-interval-consumption', admission.definition.definition_id, root_id,
        (work.WorkInputBindingV01('value', work.WorkConditionalValueV01(profile=station.PROFILE)),),
        (), (), None, 'provisional-station-review')

    def rebuild(items, sources):
        return work.build_work_program_candidate_v01(task_id=task_id, previous_revision_id=None,
            intent_ref='intent:'+task_id, bsep_ref=source.bsep_packet['packet_id'],
            semantic_proposal_ref=semantic.artifact_id, catalogue_revision=0, budget=work.WorkBudgetV01(1,3,0,1,0),
            items=items, trigger_evidence_refs=(), **sources)

    candidate = work.materialize_work_program_v01(rebuild((item,), common), **common)
    bridge = action.build_logical_time_bridge_v01(origin_utc_epoch_seconds=now, seconds_per_tick=1,
        bridge_policy_version='radik.station.capture.v01')
    snapshot = hosts.TrustedWorkSourceSnapshotV01((), bridge, now, 'radik:station:current', task_id, 0)

    class CurrentSource:
        def read_current_v01(self):
            stage08_profile.require_eligible(project)
            if connected:
                role_run.current()
                require(read_request()==request_proof, 'station_request_changed')
            keys = ('source_ref', 'revision', 'sha256', 'text')
            require(tuple(tuple(row[k] for k in keys) for row in sources) ==
                tuple(tuple(row[k] for k in keys) for row in read_current()), 'station_sources_changed')
            return snapshot

    request = station.Request(task_id, root_id, spec.goal, spec.criterion, window)
    policy = station.Policy(2,2,4,3,4,0,now,valid_to)
    program, common, obligation, admitted = prepare_conditional_review(candidate, common, rebuild=rebuild,
        task=request, policy=policy, observation=snapshot, now=now)
    host_policy = work.build_work_task_policy_v01(program.candidate, **common, host_instance_ref=host_ref,
        definition_ids=(item.definition_id,), resource_refs=())
    host = hosts.build_root_work_execution_host_v01(owning_root_id=root_id,
        registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=common['catalogue'],
        packet_bindings=(), current_dependency_observations=(), logical_time_bridge=bridge,
        trusted_source=CurrentSource(), task_policies=(host_policy,))
    enrolled = work.enroll_work_program_v01(host, program, **common, expected_revision=host.state_revision)
    receipt = work.execute_work_task_review_v01(enrolled, obligation=obligation, source_context=admitted,
        semantic_proposal=common['semantic_proposal'])
    context = work.work_continuation_context_v01(host, task_id=task_id, expected_revision=host.state_revision)
    final = work.advance_work_program_v01(program, **common, host_map={root_id:host}, review_bindings=(receipt,),
        continuation_context=context)
    require(final.status == 'COMPLETED', 'station_work_consumer_refused')
    observed, = final.results
    edge, = observed.consumed_fields
    import json
    native = json.loads(receipt[2].record)
    ordinary = authority.plain(obligation)
    ordinary['ordinary']['router_input'] = router.execution_mode_router_input_to_plain_data_v01(obligation.router_input)
    ordinary['ordinary']['root_route_review'] = router.root_execution_mode_decision_to_plain_data_v01(obligation.ordinary.root_route_review)
    commitment = work.work_review_commitment_to_plain_data_v01(candidate=program.candidate, item=program.candidate.items[-1],
        source_context=common['source_context'], semantic_proposal=common['semantic_proposal'])
    route = authority.plain(admitted.route)
    route['root_decision_input'] = roots.root_decision_input_to_plain_dict_v01(admitted.route.root_decision_input)
    route['root_decision_result'] = roots.root_decision_result_to_plain_dict_v01(admitted.route.root_decision_result)
    ref = emit('preview_station_witness', dict(operation=binding['operation_id'], task_id=task_id,
        sources=source_rows, held_text=sources[0]['text'], native_record=native,
        native_sha256=receipt[2].record_sha256, review_result_id=receipt[2].review_result_id,
        invocation=authority.plain(observed.invocation), result=authority.plain(observed.result), consumed=authority.plain(edge),
        program=authority.plain(program), outcome=authority.plain(final), obligation=ordinary,
        admission=authority.plain(firewall.snapshot_admitted_capability_v01(admission)),
        g2c=authority.plain(common['source_context']), semantic=authority.plain(common['semantic_proposal']),
        observation=authority.plain(snapshot), commitment=commitment, root_route=route,
        **({'connected_proposal': proposal, 'request': request_proof} if connected else {})))
    return dict(version=RESULT, task_id=task_id, goal=spec.goal, criterion=spec.criterion,
        accepted_at=int(time.time()), valid_to=valid_to, result_id=observed.result.result_id,
        content=statement(native), station=public_summary(native), proof_ref=ref)


def station_consumer(host_ref):
    from hedgehog.kernel import effect_firewall_v01 as firewall

    functions = (station_input_v01, station_check_v01, station_consume_v01)
    code = tuple(hosts.observe_local_capability_code_v01(function) for function in functions)
    def field(name):
        return firewall.build_capability_field_v01(name=name, value_type='INTEGER', required=True,
            consequential=False, minimum=-station.LIMIT, maximum=station.LIMIT)
    definition = firewall.build_capability_definition_v01(operation_id='radik.station.consume', version='v01',
        effect_kind='PURE', business_semantics=None, resource_refs=(),
        input_fields=(field('value'),), output_fields=(field('observed'),),
        input_validator_ref=code[0].public_symbol, output_validator_ref=code[1].public_symbol,
        executor_ref=code[2].public_symbol, code_sha256s=tuple((row.public_symbol, row.source_sha256) for row in code))
    return hosts.admit_local_capability_v01(definition=definition, input_validator=functions[0],
        output_validator=functions[1], executor=functions[2], catalogue_revision=0, host_instance_ref=host_ref)
