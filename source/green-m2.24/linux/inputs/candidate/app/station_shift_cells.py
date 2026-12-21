"""Scoped, provider-free Station cells built from the admitted PURE Host and D slot lifecycle."""
from datetime import datetime, timezone
import json

from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import effect_firewall_v01 as firewall
from hedgehog.kernel import fractal_runtime_v02 as fractal

from . import native_authority as auth
from .contracts import canonical, digest, require
from .station_shift_domain import basis, measure, plan, summary

PROFILE = 'radik.station.measurements.v02'
OP = 'radik.station.observed_measurement.v02'


_SLOT=fractal._d4_child_slot_lifecycle
_SLOT_CODE=_SLOT.__code__


def execute_slot(admission,work,aggregate,consume):
    require(fractal._d4_child_slot_lifecycle is _SLOT and _SLOT.__code__ is _SLOT_CODE,'station_native_slot_changed')
    return _SLOT(admit_slot=admission,execute_cell=work,aggregate_child=aggregate,accept_return=consume)


def compute(material):
    if material['kind'] == 'investigation':
        return summary(material['returns'])
    if material['kind']=='retained_contribution':
        require(material['value']['source_digest']==digest(material['readings'])
                and material['value']['readings']==material['readings'], 'station_retained_input_binding')
        return material['value']
    return measure(material['kind'], material['readings'])


def execute(invocation):
    result = compute(json.loads(auth.values(invocation.inputs)['material']))
    return auth.records({'result': ('TEXT', canonical(result).decode())})


def check_input(definition, inputs):
    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    if not reasons:
        try:
            require(definition.operation_id == OP and definition.effect_kind == 'PURE', 'station_capability_scope')
            compute(json.loads(auth.values(inputs)['material']))
        except (KeyError, TypeError, ValueError, IndexError):
            reasons = ('station_measurement_input',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs,
        invocation_id=None, valid=not reasons, reason_codes=reasons)


def check_output(definition, invocation, output):
    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    if not reasons and output != execute(invocation):
        reasons = ('station_measurement_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=output,
        invocation_id=invocation.invocation_id, valid=not reasons, reason_codes=reasons)


def cell_name(task, window_sha, path, architect):
    return 'station-cell:' + digest([PROFILE, task, window_sha, path, architect])


def root_decision(root, task, material, now):
    checked = auth.root_review('station-review:' + digest(material), material,
        dict(current_observed_material=True, informational_only=True), now,
        transaction_id=task, task_id=task, owning_root_id=root, predicate='admit_scoped_measurement',
        subject=PROFILE)
    require(checked[2].decision == 'ACCEPT' and not checked[2].permission_created,
            'station_cell_root_refused')
    return auth.root_plain(checked)


def execute_tree(controller, window, window_sha, o, a, request):
    from .dynamic_native import CurrentDynamicSource, admit
    from .station_shift_memory import lookup

    requested = plan(o, a)
    require(bool(requested), 'station_shift_no_obligation')
    task = controller.spec.task_id
    architect = digest(a)
    from .station_shift_trace import NativeTrace
    from . import pilot_station_queue as queue,station_shift_grant as grants
    expected=json.loads(controller.station_consent_bytes)
    with queue.opened(controller.client.project) as db:
        lineage,previous,policy=grants.cell_context(db,controller.client.project,expected,request,task)
    started=controller.now()
    trace=NativeTrace(task,controller.root_id,window,window_sha,o,a,started,previous,policy)
    events, nodes, active = [], {}, []
    def event(kind, cell, **facts):
        events.append(dict(sequence=len(events), kind=kind, cell=cell,
                           utc=datetime.now(timezone.utc).isoformat(), **facts))
        trace.record(events[-1],nodes[cell],nodes)

    def dispatch(name, parent=None, observed=None):
        path = [] if parent is None else [*parent['path'], name]
        cell = cell_name(task, window_sha, path, architect)
        local_root = controller.root_id if parent is None else 'root:' + cell
        collected = []
        reads = [] if parent is None else basis(window, name)
        controller.current()
        retained=lookup(controller.client.project,window['shift_id'],name,reads,controller.now()) if parent else None
        material = dict(memory=None if retained is None else digest(retained),profile=PROFILE, task=task, window=window_sha, architect=architect,
                        cell=cell, path=path, selected=digest(reads), parent=None if parent is None else parent['cell'],
                        observation=observed)
        def admission():
            controller.current()
            require(cell not in nodes and len(nodes)<8 and len(path)<=2 and
                    (not active if parent is None else active[-1]==parent['cell']), 'station_slot_budget_or_parent')
            valid = (name=='investigation' if not path else name in requested if len(path)==1 else
                     path==['vibration','p1_reference'] and observed==parent['result']['result_id']
                     and parent['value']['status']=='SHARED_PHYSICAL_ORIGIN')
            require(valid, 'station_slot_without_observed_need')
            stamp=controller.now()
            decision = root_decision(local_root, task, material, stamp)
            node = dict(cell=cell, path=path, operation=name, parent=material['parent'], material=material,
                        decision=decision, reviewed_at=stamp, children=[],memory=retained)
            node['scope']=trace.scope(cell,material['parent'],name,observed)
            with queue.opened(controller.client.project) as db:
                grants.charge_cell(db,controller.client.project,expected,request,task,cell)
            nodes[cell] = node
            event('SCOPED_ORCHESTRATION',cell,source=material['selected'],requested=digest(o),predecessor=observed)
            event('SCOPED_ARCHITECTURE',cell,operation=name,architect=architect,parent=material['parent'])
            event('ROOT_ADMITTED',cell,decision=decision['result']['decision_id'],observed=observed)
            return node
        def work(node):
            controller.current()
            active.append(cell)
            event('CELL_START',cell)
            if not path:
                for check in requested:
                    branch = dispatch(check, node)
                    collected.extend(branch)
                body = dict(kind=name, returns=collected)
            else:
                body = dict(kind=name, readings=reads)
                if retained is not None:
                    require(lookup(controller.client.project,window['shift_id'],name,reads,retained['evaluated_at'])==retained
                            and controller.now()<retained['valid_to'],'station_memory_changed_before_use')
                    body=dict(kind='retained_contribution',readings=reads,value=retained['value'],
                              prior_return=retained['prior_return'],record=retained['record_sha256'])
            capability = admit(OP, ('material',), (('result','TEXT'),), execute, 'host:'+local_root,
                               callbacks=(check_input, check_output, execute), version='v02')
            source = CurrentDynamicSource(controller)
            snapshot = source.read_current_v01()
            host = hosts.build_root_work_execution_host_v01(owning_root_id=local_root,
                registry=action.build_empty_action_commit_packet_registry_v02(), catalogue=(capability,),
                packet_bindings=(), current_dependency_observations=(), logical_time_bridge=snapshot.logical_time_bridge,
                trusted_source=source)
            inv, res, _ = hosts.execute_admitted_pure_work_v01(host, admission_id=capability.admission_id,
                task_id=task, work_instance_id=cell, inputs=auth.records({'material':('TEXT',canonical(body).decode())}),
                expected_revision=host.state_revision)
            snap = firewall.snapshot_admitted_capability_v01(capability)
            require((inv,res) in host.completed_work and not firewall.validate_capability_execution_result_v01(res,inv,snap),
                    'station_shift_actual_pure_result')
            node.update(invocation=auth.plain(inv), result=auth.plain(res), admission=auth.plain(snap),
                        value=json.loads(auth.values(res.output)['result']))
            event('WORK_RETURN',cell,result=res.result_id)
            if name=='vibration' and node['value']['status']=='SHARED_PHYSICAL_ORIGIN':
                event('FOLLOWUP_REQUIRED',cell,observed=res.result_id,
                      reason=node['value']['status'],check='p1_reference')
                collected.extend(dispatch('p1_reference',node,res.result_id))
            node['return_id']='station-return:'+digest([cell,res.result_id,node['value'],node['children']])
            require(active.pop()==cell,'station_cell_order')
            event('CELL_RETURN',cell,returned=node['return_id'])
            with queue.opened(controller.client.project) as db:
                grants.finish_cell(db,cell,node['return_id'])
            return node
        def aggregate(node, returned):
            require(node is returned and returned is nodes[cell] and
                    (not active if parent is None else active[-1]==parent['cell']), 'station_parent_return_origin')
            return returned
        def consume(node, returned):
            if parent is not None:
                edge=dict(cell=cell, returning=returned['return_id'], parent=parent['cell'])
                require(edge not in parent['children'], 'station_duplicate_cell_return')
                parent['children'].append(edge)
                event('PARENT_CONSUMED',parent['cell'],**{'return_id':edge['returning'],'child':cell})
            return [node['value'],*collected] if path else node
        return execute_slot(admission,work,aggregate,consume)
    head=dispatch('investigation')
    return dict(profile=PROFILE,task=task,root=controller.root_id,window=window_sha,checks=list(requested),
                architect=architect,root_cell=head['cell'],nodes=nodes,events=events,summary=head['value'],
                return_id=head['return_id'],provider_calls=0,effects=0,trace_started_at=started,native_trace=trace.manifest(),lineage=lineage,prior_charges=previous,policy=policy)


def verify_tree(tree, window, sha, o, a, task, root, *, reader):
    """Replay typed material and native receipts as historical DATA."""
    checks=plan(o,a)
    require(tree['profile']==PROFILE and tree['task']==task and tree['root']==root and tree['window']==sha
            and tree['checks']==list(checks) and tree['architect']==digest(a) and tree['provider_calls']==tree['effects']==0,
            'station_tree_scope')
    nodes=tree['nodes']; visited=set(); order=[]
    def visit(path,parent=None,observed=None):
        name=path[-1] if path else 'investigation'
        cell=cell_name(task,sha,path,digest(a)); node=nodes[cell]
        owner=root if not path else 'root:'+cell
        reads=basis(window,name) if path else []
        retained=node['memory']
        material=dict(memory=None if retained is None else digest(retained),profile=PROFILE,task=task,window=sha,architect=digest(a),cell=cell,path=path,
                      selected=digest(reads),parent=parent,observation=observed)
        require(cell not in visited and (node['cell'],node['path'],node['parent'],node['operation'],node['material'])
                ==(cell,path,parent,name,material),'station_replay_cell')
        visited.add(cell)
        dec=node['decision']
        require(dec['result']['decision']=='ACCEPT' and dec['result']['target_root_id']==owner
                and not dec['result']['permission_created'] and dec['result']['selected_candidate_id']=='station-review:'+digest(material),
                'station_replay_root')
        require(dec==root_decision(owner,task,material,node['reviewed_at']), 'station_replay_root_evidence')
        order.extend([dict(kind='SCOPED_ORCHESTRATION',cell=cell,source=material['selected'],requested=digest(o),predecessor=observed),
                      dict(kind='SCOPED_ARCHITECTURE',cell=cell,operation=name,architect=digest(a),parent=parent),
                      dict(kind='ROOT_ADMITTED',cell=cell,decision=dec['result']['decision_id'],observed=observed),dict(kind='CELL_START',cell=cell)])
        values=[];edges=[]
        def child(childname,pred=None):
            childvalues,child_id,returned=visit([*path,childname],cell,pred)
            values.extend(childvalues)
            edges.append(dict(cell=child_id,returning=returned,parent=cell))
            order.append(dict(kind='PARENT_CONSUMED',cell=cell,return_id=returned,child=child_id))
        if not path:
            for check in checks: child(check)
        data=dict(kind=name,readings=reads) if path else dict(kind=name,returns=values)
        if retained is not None:
            from .station_shift_memory import path_for,key,check_origin
            require(path and retained['record_id']==key(window['shift_id'],name,reads),'station_memory_replay_scope')
            raw=reader(path_for(retained['record_id']));record=json.loads(raw)
            content=check_origin(None,record,window['shift_id'],name,reads,reader)
            require(digest(raw)==retained['record_sha256'] and retained['value']==content['value']==measure(name,reads)
                    and retained['prior_return']==content['return_id'] and retained['prior_result']==content['result_id']
                    and retained['provenance']==record['provenance'] and
                    record['time_envelope']['accepted_at']<=retained['evaluated_at']<=node['reviewed_at']<retained['valid_to']==record['time_envelope']['valid_to'],
                    'station_memory_retained_replay')
            data=dict(kind='retained_contribution',readings=reads,value=retained['value'],
                      prior_return=retained['prior_return'],record=retained['record_sha256'])
        inv=firewall._native_read(firewall.BoundCapabilityInvocationV01,node['invocation'])
        res=firewall._native_read(firewall.CapabilityExecutionResultV01,node['result'])
        cap=firewall._native_read(firewall.CapabilityAdmissionSnapshotV01,node['admission'])
        codes=[hosts.observe_local_capability_code_v01(fn) for fn in (check_input,check_output,execute)]
        require(dict(cap.definition.code_sha256s)=={c.public_symbol:c.source_sha256 for c in codes}
                and cap.definition.operation_id==OP and cap.definition.effect_kind=='PURE'
                and cap.host_instance_ref=='host:'+owner and (inv.task_id,inv.work_instance_id,inv.owning_root_id)==(task,cell,owner)
                and inv.inputs==auth.records({'material':('TEXT',canonical(data).decode())})
                and not firewall.validate_capability_execution_result_v01(res,inv,cap)
                and res.output==execute(inv) and node['value']==compute(data),'station_replay_measurement')
        order.append(dict(kind='WORK_RETURN',cell=cell,result=res.result_id))
        if name=='vibration' and node['value']['status']=='SHARED_PHYSICAL_ORIGIN':
            order.append(dict(kind='FOLLOWUP_REQUIRED',cell=cell,observed=res.result_id,reason=node['value']['status'],check='p1_reference'))
            child('p1_reference',res.result_id)
        returned='station-return:'+digest([cell,res.result_id,node['value'],edges])
        require(node['children']==edges and node['return_id']==returned,'station_replay_immediate_parent')
        order.append(dict(kind='CELL_RETURN',cell=cell,returned=returned))
        return [node['value'],*values],cell,returned
    values,cell,returned=visit([])
    require(visited==set(nodes) and len(visited)<=8 and tree['root_cell']==cell and tree['return_id']==returned
            and tree['summary']==values[0] and [{k:v for k,v in e.items() if k not in ('utc','sequence')} for e in tree['events']]==order
            and [e['sequence'] for e in tree['events']]==list(range(len(order))), 'station_replay_causal_closure')
    from .station_shift_trace import replay
    replay(tree,window,sha,o,a)
    return values[0]
