"""Ordinary role adapter, local admission, scoped Work, Critic and historical joins for a live shift."""
from contextlib import nullcontext
from dataclasses import dataclass
import json
from .contracts import canonical, digest, require
from . import pilot_station_evidence as historical
from . import station_shift_domain as domain

_SEAL = object()
ROLES = ('orchestrator', 'architect', 'critic')


def engine(window):
    if window['schema'] == historical.EXHIBIT_CAPTURE:
        from . import exhibition_cells
        return exhibition_cells
    require(window['schema']==historical.CAPTURE,'station_work_profile')
    from . import station_shift_cells
    return station_shift_cells


def project_tree(tree, exhibition=False):
    result = dict(version='radik.station.critic_measurements.v02', task_id=tree['task'],
                window_sha256=tree['window'], root_return=tree['return_id'], summary=tree['summary'],
                measurements=[dict(cell=n['cell'], parent=n['parent'], kind=n['operation'], value=n['value'],
                                   result=n['result']['result_id'], returned=n['return_id'])
                              for key in sorted(tree['nodes']) for n in (tree['nodes'][key],) if n['parent'] is not None],
                provider_calls=0, effects=0)
    if tree.get('deferred_checks'):
        result['deferred_measurements'] = list(tree['deferred_checks'])
    if exhibition:
        result['local_training_intents'] = ['monitor','obtain_measurement','inspection_ticket','notify_desk','pause_transfer']
    return result


@dataclass(frozen=True)
class ShiftProjection:
    run: object
    tree: bytes
    candidate: bytes
    family: object
    seal: object
    exhibition: bool = False

    def plain(self):
        return project_tree(json.loads(self.tree), self.exhibition)

    def validate(self, spec, candidate, family):
        require(self.seal is _SEAL and spec is self.run.spec and self.run.family is family is self.family
                and self.candidate==canonical(candidate) and self.run.controller.role_run is self.run
                and type(self.tree) is bytes and self.run.controller.station_projection is self,
                'station_critic_live_origin')
        self.run.controller.current()


def checked_role(evidence, role, spec, window_sha, read, attempt):
    product,ctx,text = checked_terminal_role(evidence,role,spec,read,attempt)
    require(ctx['topic']==domain.TOPIC and len(ctx['sources'])==1 and ctx['sources'][0]['sha256']==window_sha,
            'station_shift_role_join')
    return product,ctx,text


def checked_terminal_role(evidence, role, spec, read, attempt):
    """Join the received public role product to the recorded request and charged attempt."""
    from .dynamic_roles import validate_host_binding
    b=evidence['host_binding']
    product=validate_host_binding(b)
    ctx=json.loads(b['request']['context'])
    obs=b['observation']
    require(b['role']==role and ctx['task']==spec and ctx['topic']==spec['topic']
            and obs['reservation_id']==attempt['attempt_id'] and attempt['role']==role
            and attempt['outcome']=='COMPLETED' and attempt['round_binding']['task_id']==spec['task_id'],
            'station_shift_role_join')
    t=attempt['telemetry']
    require(attempt['context_sha256']==obs['context_sha256'] and
            all(attempt[k]==obs[k] for k in ('requested_model','requested_effort'))
            and t['requested_wire_service_tier']==obs['requested_service_tier']==b['request']['wire_profile']['service_tier']
            and attempt['requested_service_tier'] in (None,obs['requested_service_tier'])
            and all(t[k]==obs[k] for k in ('wire_body_sha256','response_id','catalog_receipt_sha256','transport_version'))
            and t['terminal_observed'] and t['dispatch_may_have_started'],'station_shift_attempt_telemetry')
    def opened(ref):
        raw=read(ref['path'])
        require(len(raw)==ref['size_bytes'] and digest(raw)==ref['sha256'], 'station_shift_evidence_bytes')
        return json.loads(raw)
    pr=evidence['public_response_ref']; tr=evidence['transport_result_ref']
    suffix=obs['reservation_id'].removeprefix('radik-call:')+'.json'
    require(pr['path'].startswith('review/direct_plan_passage/transport_observations/')
            and pr['path'].endswith('/public_output_'+suffix)
            and tr['path']==pr['path'].replace('/public_output_','/result_'),'station_shift_evidence_realm')
    public=opened(pr); transport=opened(tr)
    from .dynamic_roles import STATION_EVIDENCE_CONTEXTS
    from .openai_plan_transport import station_response_value
    decoded = station_response_value(public['text']) if ctx['version'] in STATION_EVIDENCE_CONTEXTS else json.loads(public['text'])
    require(digest(public['text'].encode())==public['text_sha256']
            and canonical(decoded)==canonical(obs['value']) and transport['public_output_ref']==pr
            and transport['terminal_observed'] and transport['outcome']=='COMPLETED'
            and transport['reservation_id']==attempt['attempt_id'] and transport['role']==role
            and transport['usage']==attempt['usage']
            and digest(transport['proposal_observation'])==obs['full_observation_sha256']
            and all(public[key]==obs[key] for key in ('context_sha256','reservation_id','response_id','wire_body_sha256')),
            'station_shift_terminal_join')
    return product,ctx,public['text']


class CompletedRoleRefusal(historical.StationWorkRefusal):
    def __init__(self, reason, evidence):
        super().__init__(reason)
        self.evidence = evidence


class DeferredStationWork(CompletedRoleRefusal):
    """Close the current case while retaining its evidence and any returned native Work."""
    def __init__(self, reason, roles, *, returned_work=None):
        latest = roles[-1]
        binding = latest['host_binding']
        observation = binding['observation']
        evidence = dict(role=binding['role'], reason=reason, attempt=observation['reservation_id'],
                        outcome=observation['outcome'], public_response_ref=latest['public_response_ref'],
                        transport_result_ref=latest['transport_result_ref'], host_binding=binding,
                        accepted_roles=list(roles[:-1]))
        if returned_work is not None:
            evidence['returned_work'] = returned_work
        super().__init__(reason, evidence)


class UncertainDelivery(Exception):
    def __init__(self, disposition, evidence=None):
        self.evidence = evidence
        super().__init__('provider_delivery_unknown')
        self.disposition = disposition


# These are bound Responses lifecycle terminal events. A grant, transport or
# local integrity failure is a different transaction and cannot settle here.
PROVIDER_TERMINALS = {'plan_explicit_model_refusal': 'response.completed',
                      'plan_response_failed': 'response.failed',
                      'plan_response_incomplete': 'response.incomplete'}


def provider_terminal(t, row, reason, ticket):
    from .openai_plan_transport import TRANSPORT_VERSION
    facts, meta, wire = t['completed_output'], row['telemetry'], t['wire']
    returned = facts['returned_metadata']
    require(reason in PROVIDER_TERMINALS and t['error_code'] == facts['mismatch'] == reason
            and facts['lifecycle_terminal_received'] is True
            and facts['lifecycle_terminal_kind'] == PROVIDER_TERMINALS[reason]
            and facts['response_identity_match'] == 'MATCH'
            and t['response_id'] == meta['response_id'] != 'UNKNOWN'
            and t['terminal_observed'] is meta['terminal_observed'] is True
            and t['dispatch_may_have_started'] is meta['dispatch_may_have_started'] is True
            and t['client_http_closed'] is t['deadline_watchdog_finished'] is True
            and t['http_retries'] == 0 and t['http_response']['status'] == 200
            and t['outcome'] == row['outcome'] == 'FAILED'
            and t['usage'] == row['usage'] and (facts['usage_validation'] == 'VALID'
                    or facts['usage_validation'] == 'INVALID' and row['usage'] == 'UNKNOWN')
            and t['reservation_id'] == row['attempt_id']
            and t['role'] == row['role'] == ticket.role
            and t['context_sha256'] == row['context_sha256'] == digest(ticket.context.encode())
            and wire['body_sha256'] == meta['wire_body_sha256'] == digest(ticket.body)
            and t['request_body'] == json.loads(ticket.body)
            and t['transport_version'] == meta['transport_version'] == TRANSPORT_VERSION
            and t['catalog_receipt_sha256'] == meta['catalog_receipt_sha256'] == t['dispatch_catalog_receipt_sha256']
            and t['request_body']['model'] == row['requested_model'] and returned['model'] in (row['requested_model'], 'UNKNOWN')
            and t['request_body']['service_tier'] == meta['requested_wire_service_tier']
            and row['requested_service_tier'] in (None, meta['requested_wire_service_tier'])
            and returned['legacy_effort'] in (row['requested_effort'], 'UNKNOWN')
            and t['request_body']['reasoning']['effort'] == row['requested_effort']
            and returned['effort'] in (row['requested_effort'], 'UNKNOWN')
            and returned['service_tier'] in (meta['requested_wire_service_tier'], 'UNKNOWN')
            and not t.get('public_output_ref') and not t.get('proposal_observation')
            and facts['role_product_accepted'] is False, 'station_provider_terminal_join')


def role_progress(run, name):
    progress = dict(accepted_roles=[run.station_role_evidence(role) for role in ROLES[:run.stage]])
    if name == 'critic':
        from .dynamic_roles import FILE_TOPIC
        projection = (run.controller.file_projection if run.spec.topic == FILE_TOPIC
                      else run.controller.station_projection)
        projection.validate(run.spec, run.candidate, run.family)
        progress['returned_work'] = json.loads(projection.tree)
    return progress


def take_role(run, name, *, existing=None):
    """Settle the current role from its durable provider, product, or authorized delivery evidence."""
    from config import pilot_genesis as g
    from .openai_plan_transport import PlanTransportError
    if existing is not None:
        require(name=='critic' and existing is run.pending and existing._run is run and existing.role==name
                and id(existing) not in run.sender._reserved_role_requests, 'station_critic_ticket_changed')
    ticket = run.issue(name) if existing is None else existing
    semantic = {'dynamic_role_exact_quote','dynamic_role_duplicate_span','dynamic_role_architect_projected_span',
                'dynamic_role_all_sources_read','dynamic_role_route_binding','dynamic_role_critic_reads',
                'dynamic_role_critic_acceptance','dynamic_role_product_text_budget'}
    from .dynamic_roles import FILE_ARCHITECT_CONTEXT, STATION_ARCHITECT_CONTEXTS, STATION_EVIDENCE_CONTEXTS
    version = json.loads(ticket.context)['version']
    if name=='architect' and version==FILE_ARCHITECT_CONTEXT:
        semantic.update(('station_architect_duplicate_fragment','station_architect_materialized_claim_budget','green_file_selection_unclaimed'))
    if name == 'architect' and version in STATION_ARCHITECT_CONTEXTS:
        semantic.update(('station_architect_duplicate_fragment','station_architect_materialized_claim_budget'))
    from . import station_shift_refresh
    station_shift = run.spec.topic == domain.TOPIC
    try:
        with station_shift_refresh.role(run) if station_shift else nullcontext():
            observation = run.sender.propose(role=name, context=ticket.context,
                output_schema=json.loads(ticket.schema_bytes), role_request=ticket)
    except PlanTransportError as error:
        reason = error.code
        interrupted = reason in ('plan_dispatch_or_stream_uncertain','plan_stream_eof_without_completed',
                                 'plan_request_deadline','plan_stream_deadline','plan_truncated_sse_line')
        if version in STATION_EVIDENCE_CONTEXTS:
            if reason == 'plan_dispatch_or_stream_uncertain':
                failure = error.transport_failure or {}
                interrupted = (failure.get('substage') in ('REQUEST_SEND', 'RESPONSE_HEADERS', 'SSE_PARSE')
                    and failure.get('original_type') in ('OSError', 'TimeoutError', 'ConnectionError',
                        'ConnectionResetError', 'ConnectionAbortedError', 'BrokenPipeError',
                        'RemoteDisconnected', 'IncompleteRead'))
            elif reason == 'plan_http_body_incomplete':
                interrupted = error.stream_body.get('termination') == 'HTTP_BODY_INCOMPLETE'
            elif reason == 'plan_stream_io_uncertain':
                interrupted = (error.stream_body.get('termination') == 'IO_UNCERTAIN'
                               and isinstance(error.__context__, OSError))
        if station_shift and interrupted:
            from . import pilot_station_queue as queue, station_shift_grant as grants, station_unknown
            sender=run.sender
            expected=json.loads(run.controller.station_consent_bytes)
            with queue.opened(sender.project) as db:
                grant,ledger=grants.current(db,sender.project,expected)
            if (grant.get('continue_after_unknown') is True and ledger['active_attempt_id']
                    and ledger['attempts'][-1].get('telemetry',{}).get('dispatch_may_have_started') is True):
                attempt=ledger['attempts'][-1]
                require(attempt['attempt_id']==ledger['active_attempt_id'] and attempt['role']==name
                        and attempt['context_sha256']==digest(ticket.context.encode())
                        and attempt['round_binding']['task_id']==run.spec.task_id,
                        'station_unknown_current_role')
                disposition=station_unknown.release_shift(sender.project,sender.budget,attempt['attempt_id'],expected)
                evidence = None
                if version in STATION_EVIDENCE_CONTEXTS:
                    settled = g.checked_json(sender.project, disposition['receipt_ref'])
                    evidence = dict(role=name, reason=reason, attempt=attempt['attempt_id'], outcome='UNKNOWN',
                        transport_result_ref=settled['transport'], **role_progress(run, name))
                raise UncertainDelivery(disposition, evidence) from error
        stages = {'plan_completed_proposal_schema_invalid':'SCHEMA', 'plan_invalid_json':'JSON',
                  'plan_duplicate_json_key':'JSON', 'plan_nonfinite_json':'JSON'}
        if version in STATION_EVIDENCE_CONTEXTS and reason in PROVIDER_TERMINALS:
            # Credential, subscription and policy failures need attention. A
            # subsequent case may not spend a new reservation on a known denial.
            if error.provider_code not in ('UNKNOWN', 'UNKNOWN_PROVIDER_ERROR', 'server_error'):
                raise
            stage = 'PROVIDER_TERMINAL'
        elif reason in stages:
            stage = stages[reason]
        else:
            raise
        expected = 'FAILED'
    else:
        try:
            return run.consume(ticket, observation)
        except ValueError as error:
            if type(error) is not ValueError or len(error.args) != 1 or error.args[0] not in semantic:
                raise
            reason = error.args[0]
        expected, stage = 'COMPLETED', 'ACCEPTED'
    # Reacquire authority and the completed transaction. Infrastructure or
    # currentness failures propagate immediately, including failed publication.
    run.current()
    sender = run.sender
    ledger = sender.budget.snapshot()
    row = ledger['attempts'][-1]
    require(ledger['active_attempt_id'] is None and row['role'] == name and
            row['outcome'] == expected and row['round_binding']['task_id'] == run.spec.task_id and
            row['context_sha256'] == digest(ticket.context.encode()), 'station_refusal_attempt')
    suffix = row['attempt_id'].split(':')[-1]+'.json'
    refs = {r['path']:r for r in sender._evidence_refs}
    transport_ref = refs[sender.observation_directory+'/result_'+suffix]
    t = g.checked_json(sender.project, transport_ref)
    if stage == 'PROVIDER_TERMINAL':
        require(row['round_binding'] == sender.budget._task_round
                and row['owner_operation_id'] == sender.budget._console_operation['owner_operation_id'],
                'station_refusal_current_round')
        provider_terminal(t, row, reason, ticket)
        raise CompletedRoleRefusal(reason, dict(role=name, reason=reason, attempt=row['attempt_id'],
            outcome=expected, transport_result_ref=transport_ref, **role_progress(run, name)))
    public_ref = refs[sender.observation_directory+'/public_output_'+suffix]
    p = g.checked_json(sender.project, public_ref)
    require(t['terminal_observed'] and t['client_http_closed'] and t['deadline_watchdog_finished'] and
            t['dispatch_may_have_started'] and t['public_output_ref'] == public_ref and
            t['outcome'] == expected and t['role'] == p['role'] == name and
            t['reservation_id'] == p['reservation_id'] == row['attempt_id'] and
            t['context_sha256'] == p['context_sha256'] == row['context_sha256'] and
            t['response_id'] == p['response_id'] == row['telemetry']['response_id'] and
            p['wire_body_sha256'] == row['telemetry']['wire_body_sha256'] == digest(ticket.body) and
            t['completed_output']['product_stage'] == stage and digest(p['text'].encode()) == p['text_sha256'],
            'station_refusal_terminal_join')
    if expected == 'FAILED':
        require(t['error_code'] == reason and t['completed_output']['product_error_code'] == reason,
                'station_refusal_transport_reason')
    else:
        require(json.loads(p['text']) == observation.value and observation.reservation_id == row['attempt_id'],
                'station_refusal_product_changed')
    info = dict(role=name, reason=reason, attempt=row['attempt_id'], outcome=expected,
                public_response_ref=public_ref, transport_result_ref=transport_ref, product_path=t['completed_output'].get('product_path',[]))
    info.update(role_progress(run, name))
    raise CompletedRoleRefusal(reason, info)


def run(project, operation, spec, sources, read_current, emit, *, role_run, read_request):
    ctrl=role_run.controller
    def check_sources():
        current=read_current()
        keys=('source_ref','revision','sha256','text')
        require(len(current)==len(sources) and all(tuple(v[k] for k in keys)==tuple(w[k] for k in keys)
                and w['observed_at']<=v['observed_at']<=ctrl.now() for v,w in zip(current,sources,strict=True)),
                'station_shift_source_identity_or_clock')
    require(ctrl.role_run is role_run and role_run.stage==1,'station_shift_live_origin')
    check_sources()
    spec_data=spec.plain(); req=read_request(); sha=sources[0]['sha256']
    require(req['observation_sha256']==sha and req['intake_root']==ctrl.intake_context()['intake_root_ref'], 'station_shift_intake')
    roles=[role_run.station_role_evidence('orchestrator')]
    o=role_run.family.product
    from .dynamic_roles import STATION_EVIDENCE_CONTEXTS
    context = json.loads(roles[0]['host_binding']['request']['context'])
    projected = context['version'] in STATION_EVIDENCE_CONTEXTS
    if not o['station_needs'] or not o['evidence_requests']:
        if projected:
            raise DeferredStationWork('no_supported_station_measurement', roles)
        raise historical.StationWorkRefusal('orchestrator_deferred')
    if not projected:
        require({canonical(r) for r in o['evidence_requests']}=={canonical(r) for r in context['available_exact_spans']},
                'station_shift_incomplete_source_selection')
    def call(name):
        product=take_role(role_run, name)
        roles.append(role_run.station_role_evidence(name))
        return product
    a=call('architect')
    if not a['station_checks'] or not set(a['station_checks'])<=set(o['station_needs']):
        if projected:
            raise DeferredStationWork('no_supported_station_measurement', roles)
        raise historical.StationWorkRefusal('architect_deferred_or_outside_observed_need')
    window=historical.capture_material(sources)
    runtime=engine(window)
    ctrl.family,ctrl.candidate=role_run.family,a
    local_candidate, deferred = a, []
    if projected:
        from . import pilot_station_queue as queue, station_shift_grant as grants
        expected = json.loads(ctrl.station_consent_bytes)
        with queue.opened(project) as db:
            _, previous, policy = grants.cell_context(db, project, expected, req, spec.task_id)
        local_candidate, deferred = funded_candidate(window, a, policy, previous)
        if not local_candidate['station_checks']:
            raise DeferredStationWork('local_measurement_capacity', roles)
    tree=runtime.execute_tree(ctrl,window,sha,o,local_candidate,req)
    if deferred:
        tree['deferred_checks'] = deferred
    from config import pilot_layout
    runtime.verify_tree(tree,window,sha,o,local_candidate,spec.task_id,ctrl.root_id,reader=lambda name:pilot_layout.read(project,name))
    if projected and not a['claims']:
        check_sources()
        require(read_request() == req, 'station_shift_final_current')
        raise DeferredStationWork('no_reviewable_claims', roles, returned_work=tree)
    exhibition = window['schema'] == historical.EXHIBIT_CAPTURE
    projection=ShiftProjection(role_run,canonical(tree),canonical(a),role_run.family,_SEAL,exhibition)
    ctrl.station_projection=projection
    role_run.bind_native_work(projection)
    if exhibition and getattr(role_run.sender.auth,'station_renewal',False):
        from . import station_shift_checkpoint
        critic=station_shift_checkpoint.critic(project,role_run,req,roles,tree,emit)
        roles.append(role_run.station_role_evidence('critic'))
    else:
        critic=call('critic')
    role_run.accept_critic_assessment(role_run.critic, projection)
    role_run.current()
    check_sources()
    require(read_request()==req and role_run.stage==3,
            'station_shift_final_current')
    conclusion = case_conclusion(tree, critic)
    stamp=ctrl.now()
    final_material=dict(task=spec.task_id,request=req,window=sha,products=[r['host_binding']['product_sha256'] for r in roles],
                        root_return=tree['return_id'],critic=critic['verdict'],conclusion=conclusion)
    final=runtime.root_decision(ctrl.root_id,spec.task_id,final_material,stamp)
    witness=dict(schema=domain.RESULT,operation=operation['owner_operation_id'],task_id=spec.task_id,
                 request=req,capture=sources[0]['text'],roles=roles,tree=tree,final=final,final_material=final_material)
    ref=emit('preview_shift_witness',witness)
    station=dict(model_tick=window['rows'][-1]['tick'],shift=window['shift_id'],native_cells=len(tree['nodes']),
                 native_work=len(tree['nodes']),provider_attempts=0,conclusion=conclusion)
    result = dict(version=domain.RESULT,task_id=spec.task_id,goal=spec.goal,criterion=spec.criterion,
                accepted_at=stamp,valid_to=ctrl.family.scope['valid_to'],station=station,
                result_id='station-result:'+digest([ref,final['result']['decision_id']]),
                content=conclusion+' · '+critic['uncertainty'],proof_ref=ref)
    if exhibition and not tree.get('deferred_checks') and critic['verdict']=='ACCEPT' and critic.get('station_action','monitor')!='monitor':
        from . import exhibition_action
        def checked_result():
            raw=pilot_layout.read(project,ref['path'])
            require(len(raw)==ref['size_bytes'] and digest(raw)==ref['sha256'] and
                    int(ctrl.now())<result['valid_to'],'training_current_product_binding')
            return result['result_id']
        exhibition_action.propose(project,intent=critic['station_action'],case=req['identity'],task=spec.task_id,
            root=ctrl.root_id,result=result['result_id'],window=sha,binding=json.loads(ctrl.station_consent_bytes),check=checked_result)
    return result


def funded_candidate(window, candidate, policy, previous):
    from .station_evidence_coverage import funded_checks
    checks, deferred = funded_checks(window, candidate['station_checks'], policy, previous)
    return (dict(candidate, station_checks=checks) if deferred else candidate), deferred


def case_conclusion(tree, critic):
    if tree.get('deferred_checks'):
        return 'OPEN_AFTER_PARTIAL_MEASUREMENTS · Deferred: ' + ', '.join(tree['deferred_checks'])
    return tree['summary']['conclusion'] if critic['verdict']=='ACCEPT' else 'OPEN_AFTER_CRITIC_OBJECTION'


def verify_result(value, *, task_id, read, task, round_binding, attempts):
    from .dynamic_roles import source_scope
    spec=task['spec']; ref=value['proof_ref']
    require(value['version']==domain.RESULT and spec['topic']==domain.TOPIC and spec['task_id']==task_id==value['task_id']
            and (value['goal'],value['criterion'])==(spec['goal'],spec['criterion'])
            and round_binding['normal_round_scope']['mode']==domain.MODE
            and round_binding['max_attempts']==len(attempts)==3, 'station_shift_result_contract')
    proof=historical.read_witness(ref,read)
    operation=round_binding['normal_round_scope']['owner_operation_id']
    request=proof['request']; sha=request['observation_sha256']
    raw=proof['capture'].encode()
    window=historical.capture_material([dict(raw=raw,sha256=sha)])
    runtime=engine(window)
    require(proof['schema']==domain.RESULT and proof['operation']==operation and proof['task_id']==task_id
            and request['round_id']==round_binding['round_id'] and request['shift']==window['shift_id']
            and request['window']=='W'+str(window['rows'][-1]['tick']) and all(a['owner_operation_id']==operation and
              a['round_binding']==round_binding for a in attempts),'station_shift_operation_join')
    products=[];contexts=[];literals=[]
    for name,r,a in zip(ROLES,proof['roles'],attempts,strict=True):
        p,c,text=checked_role(r,name,spec,sha,read,a)
        products.append(p);contexts.append(c);literals.append(text)
    o,a,critic=products;co,ca,cc=contexts
    require(co['sources'][0]['text']==proof['capture'] and ca['sources']==cc['sources']==co['sources']
            and co['intake']==ca['intake']==cc['intake'] and request['intake_root']==co['intake']['intake_root_ref']
            and ca['predecessor']==cc['predecessor'] and ca['predecessor']['orchestrator']==o
            and ca['predecessor']['orchestrator_sha256']==digest(o) and cc['candidate']==a
            and source_scope(co['sources'])==task['origin_dependencies']['sources'], 'station_shift_role_predecessors')
    tree=proof['tree']; fingerprint=digest(task_id)[:24]
    root='root:radik:dynamic:'+':'.join(fingerprint[i:i+8] for i in range(0,24,8))
    from .dynamic_roles import STATION_EVIDENCE_CONTEXTS
    local_candidate, deferred = a, []
    if co['version'] in STATION_EVIDENCE_CONTEXTS:
        local_candidate, deferred = funded_candidate(window, a, tree['policy'], tree['prior_charges'])
    require(tree.get('deferred_checks', []) == deferred, 'station_tree_funded_branches')
    from .station_history_dispatch import observe_engine
    observe_engine(runtime)
    runtime.verify_tree(tree,window,sha,o,local_candidate,task_id,root,reader=read)
    observe_engine(runtime)
    require(cc['work']==project_tree(tree, window['schema']==historical.EXHIBIT_CAPTURE), 'station_shift_critic_consumer')
    conclusion = case_conclusion(tree, critic)
    material=dict(task=task_id,request=request,window=sha,products=[digest(v) for v in products],
                  root_return=tree['return_id'],critic=critic['verdict'],conclusion=conclusion)
    final=runtime.root_decision(root,task_id,material,value['accepted_at'])
    expected=dict(model_tick=window['rows'][-1]['tick'],shift=window['shift_id'],native_cells=len(tree['nodes']),
                  native_work=len(tree['nodes']),provider_attempts=0,conclusion=conclusion)
    require(value['station']==expected and proof['final_material']==material and proof['final']==final
            and value['content']==conclusion+' · '+critic['uncertainty']
            and value['result_id']=='station-result:'+digest([ref,final['result']['decision_id']]),
            'station_shift_final_result')
    return proof


def display(accepted, read):
    """Project a previously validated result into a public read-only case view."""
    from .dynamic_roles import validate_host_binding
    proof=historical.read_witness(accepted['proof_ref'],read)
    tree=proof['tree']
    roles=[]
    for name, item in zip(ROLES,proof['roles'],strict=True):
        ref=item['public_response_ref']
        raw=read(ref['path'])
        require(digest(raw)==ref['sha256'] and len(raw)==ref['size_bytes'],'station_display_public_readback')
        public=json.loads(raw)
        fields=validate_host_binding(item['host_binding'])
        roles.append(dict(role=name, public_response=public['text'], response_id=public['response_id'],
                          reservation_id=public['reservation_id'], public_ref=ref, accepted_fields=fields,
                          transport_ref=item['transport_result_ref']))
    return dict(version=domain.RESULT, request=proof['request'], result_id=accepted['result_id'],
                accepted_at=accepted['accepted_at'], roles=roles, proposal=roles[0], root=proof['final']['result'],
                tree=tree, summary=tree['summary'], conclusion=accepted['content'],
                native_cells=len(tree['nodes']),native_work=len(tree['nodes']),
                consumed=dict(disposition='USED',source_artifact_id=tree['return_id']))
