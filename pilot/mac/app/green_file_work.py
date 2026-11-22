"""File contributions in the native D slot lifecycle, with a PURE Host under each cell's Root."""
import json
from pathlib import PurePosixPath
import re
import sys
from types import CodeType, FunctionType

from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog import kernel
from hedgehog.kernel import effect_firewall_v01 as firewall, fractal_runtime_v02 as fractal

from . import native_authority as authority
from .contracts import canonical, digest, require
from .dynamic_native import CurrentDynamicSource, admit
from .green_file_material import chosen, sources_scope, work_value

PROFILE = 'radik.green.file_contributions.v01'
OP = 'radik.green.checked_stock_work.v01'

def _slot_origin():
    from config.native_profile_loader import _Finder, _Loader
    loader = fractal.__loader__
    module_name = 'hedgehog.kernel.fractal_runtime_v02'
    slot_name = '_d4_child_slot_lifecycle'
    require(type(loader) is _Loader and fractal.__spec__.loader is loader and
            loader.executed_module is fractal and type(loader.finder) is _Finder and
            loader.finder in sys.meta_path and loader.finder.executed_loaders.get(module_name) is loader and
            digest(loader.raw) == loader.finder.rows['hedgehog/kernel/fractal_runtime_v02.py']['sha256'],
            'green_native_slot_source')
    code = compile(loader.raw, str(loader.path), 'exec', dont_inherit=True)
    admitted, = (c for c in code.co_consts if type(c) is CodeType and c.co_name == slot_name)
    fn = getattr(fractal, slot_name)
    require(type(fn) is FunctionType and fn.__module__ == module_name and fn.__qualname__ == slot_name and
            fn.__globals__ is vars(fractal) and fn.__code__ == admitted, 'green_native_slot_origin')
    return kernel, fractal, loader, fn, fn.__code__


_SLOT_ORIGIN = _slot_origin()


def checked_slot(*, admit_slot, execute_cell, aggregate_child, accept_return):
    """Drive the four callbacks through the admitted native scheduler."""
    parent, module, loader, fn, code = _SLOT_ORIGIN
    require(kernel is parent is sys.modules.get('hedgehog.kernel') and
            fractal is module is sys.modules.get('hedgehog.kernel.fractal_runtime_v02') and
            parent.fractal_runtime_v02 is module and module.__loader__ is module.__spec__.loader is loader and
            module._d4_child_slot_lifecycle is fn and fn.__code__ is code and
            fn.__defaults__ is None and fn.__kwdefaults__ is None and fn.__closure__ is None,
            'green_native_slot_changed')
    return fn(admit_slot=admit_slot,execute_cell=execute_cell,
              aggregate_child=aggregate_child,accept_return=accept_return)


class FileWorkRefusal(ValueError):
    def __init__(self, reason, evidence):
        super().__init__(reason)
        self.reason = reason
        self.evidence = evidence


def execute(invocation):
    material = json.loads(authority.values(invocation.inputs)['material'])
    value = work_value(material)
    return authority.records({'result': ('TEXT', canonical(value).decode('utf-8'))})


def check_input(definition, inputs):
    reasons = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    if not reasons:
        try:
            require(definition.operation_id == OP and definition.effect_kind == 'PURE', 'green_capability')
            work_value(json.loads(authority.values(inputs)['material']))
        except (KeyError, ValueError, TypeError, IndexError):
            reasons = ('green_file_work_input',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=inputs,
        invocation_id=None, valid=not reasons, reason_codes=reasons)


def check_output(definition, invocation, output):
    reasons = firewall.validate_capability_values_v01(definition.output_fields, output)
    if not reasons and output != execute(invocation):
        reasons = ('green_file_work_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition, values=output,
        invocation_id=invocation.invocation_id, valid=not reasons, reason_codes=reasons)


def _records(material):
    return authority.records({'material': ('TEXT',canonical(material).decode('utf-8'))})


def _cell_review(material, tick):
    require(material['valid_from'] <= tick < material['valid_to'], 'green_work_expired')
    reviewed = authority.root_review('green-proposal:'+digest(material), material,
        dict(bounded_informational_work=True, grounded_role_evidence=True), tick,
        transaction_id=material['task'], task_id=material['task'], owning_root_id=material['owner'],
        predicate='admit_file_work',subject=PROFILE,bsep_ref=material['bsep'])
    require(reviewed[2].decision == 'ACCEPT' and not reviewed[2].permission_created, 'green_root_refused')
    return authority.root_plain(reviewed)


def _verified_value(receipt, task, owner, instance, material, codes):
    """Check exact typed inputs, Host identity, native evidence and deterministic output."""
    invocation = firewall._native_read(firewall.BoundCapabilityInvocationV01, receipt['invocation'])
    result = firewall._native_read(firewall.CapabilityExecutionResultV01, receipt['result'])
    snapshot = firewall._native_read(firewall.CapabilityAdmissionSnapshotV01, receipt['admission'])
    require(snapshot.definition.operation_id == OP and snapshot.definition.effect_kind == 'PURE' and
            (snapshot.definition.input_validator_ref,snapshot.definition.output_validator_ref,
             snapshot.definition.executor_ref)==tuple(f.__module__+'.'+f.__name__ for f in (check_input,check_output,execute)) and
            snapshot.host_instance_ref == 'host:'+owner and dict(snapshot.definition.code_sha256s) == codes and
            (invocation.task_id,invocation.work_instance_id,invocation.owning_root_id) == (task,instance,owner) and
            invocation.inputs == _records(material) and invocation.resource_refs == () and
            not firewall.validate_capability_execution_result_v01(result,invocation,snapshot) and
            result.outcome == 'SUCCEEDED' and result.output == execute(invocation), 'green_native_receipt')
    return json.loads(authority.values(result.output)['result'])


def _code_pins():
    snapshots = tuple(hosts.observe_local_capability_code_v01(fn) for fn in (check_input,check_output,execute))
    return {s.public_symbol:s.source_sha256 for s in snapshots}


class _Live:
    def __init__(self, controller):
        self.ctrl = controller

    def check(self):
        self.ctrl.current()

    def decision(self, material):
        self.check()
        tick = self.ctrl.now()
        return tick, _cell_review(material,tick)

    def current_return(self, keep):
        from config import pilot_layout
        self.check()
        project = self.ctrl.client.project
        ref = keep['proof_ref']
        require(self.ctrl.now()<keep['valid_to'] and
                digest(pilot_layout.read(project,ref['path']))==ref['sha256'],'green_retained_not_current')
        tasks = json.loads(pilot_layout.read(project,'workspace/owner_documents/state/dynamic_tasks.json'))['tasks']
        task = tasks[keep['previous_task']]
        require(task['status']=='COMPLETED' and len(task['results'])==1,'green_predecessor_not_accepted')
        output, = task['results']
        require(re.fullmatch(r'[a-zA-Z0-9_-]+\.json',output['filename']) is not None,'green_predecessor_filename')
        raw = pilot_layout.read(project,'workspace/owner_documents/output/'+output['filename'])
        require(digest(raw)==output['sha256'],'green_predecessor_output_bytes')
        value = json.loads(raw)
        require(value['proof_ref']==ref and value['result_id']==output['result_id']
                and value['task_id']==keep['previous_task'] and self.ctrl.now()<value['valid_to'],
                'green_retained_accepted_result')

    def run(self, task, owner, instance, material):
        self.check()
        source = CurrentDynamicSource(self.ctrl)
        snapshot = source.read_current_v01()
        capability = admit(OP, ('material',), (('result','TEXT'),), execute,'host:'+owner,
                           callbacks=(check_input,check_output,execute))
        host = hosts.build_root_work_execution_host_v01(owning_root_id=owner,
            registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(capability,),
            packet_bindings=(),current_dependency_observations=(),logical_time_bridge=snapshot.logical_time_bridge,
            trusted_source=source)
        inv,res,_ = hosts.execute_admitted_pure_work_v01(host,admission_id=capability.admission_id,task_id=task,
            work_instance_id=instance,inputs=_records(material),expected_revision=host.state_revision)
        snap = firewall.snapshot_admitted_capability_v01(capability)
        require((inv,res) in host.completed_work and res.outcome=='SUCCEEDED' and
                not firewall.validate_capability_execution_result_v01(res,inv,snap),'green_host_work')
        return dict(invocation=authority.plain(inv),result=authority.plain(res),admission=authority.plain(snap))


class _Historical:
    """Passive evidence reader. It has no Host, grant, executor dispatch, or original controller."""
    def __init__(self, tree):
        self.tree = tree

    def check(self):
        pass

    def decision(self, material):
        node = self.tree['nodes'][material['cell']]
        tick = node['reviewed_at']
        decision = _cell_review(material,tick)
        require(node['decision'] == decision,'green_historical_root')
        return tick, decision

    def run(self, task, owner, instance, material):
        del task, owner, material
        cell, label = instance.rsplit('/',1)
        return self.tree['nodes'][cell]['work'][label]


def _prior_contribution(spec, selected, prior, read, source_bindings, valid_from, source_profile):
    """Use only an already accepted predecessor, exact A source and actual prior A terminal receipt."""
    if prior is None:
        return None
    ref = prior['proof_ref']
    path = PurePosixPath(ref['path'])
    require(not path.is_absolute() and '..' not in path.parts and
            path.parts[:2] == ('review','pilot_sessions') and len(path.parts)==5 and
            path.parts[3]=='child_evidence' and callable(read), 'green_prior_custody')
    raw = read(ref['path'])
    require(type(raw) is bytes and len(raw) == ref['size_bytes'] and digest(raw)==ref['sha256'], 'green_prior_bytes')
    wrapper = json.loads(raw)
    require(wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY' and
            wrapper['body']['tree']==prior['tree'], 'green_prior_witness')
    old = prior['tree']
    require(spec.predecessor_task_id == old['task'] and old['profile']==PROFILE and not old['retained'] and
            old['goal'] == spec.goal and old['criterion']==spec.criterion and
            old['basis']['profile']==spec.profile and old['basis']['topic']==spec.topic and
            old['basis']['callback_pins']==source_profile and old['basis']['valid_from']<=valid_from<old['basis']['valid_to'],
            'green_prior_lineage')
    old_left = old['selected']['left']
    old_right = old['selected']['right']
    require(old_left==selected['left'] and old_right['sha256']!=selected['right']['sha256'] and
            sorted([v for v in old['basis']['sources'] if v['source_ref']!=old_right['source_ref']],key=lambda v:v['source_ref'])==
            sorted([v for v in source_bindings if v['source_ref']!=selected['right']['source_ref']],key=lambda v:v['source_ref']),
            'green_prior_changed_dependencies')
    root = old['nodes'][old['root_cell']]
    a = next(n for n in old['nodes'].values() if n['path']==['A'])
    require(a['parent']==root['cell'] and a['mode']=='executed' and list(a['work'])==['observe']
            and not a['children'], 'green_prior_a_origin')
    value = _verified_value(a['work']['observe'], old['task'], a['owner'], a['cell']+'/observe',
                            dict(operation='read_stock',fragment=old_left),source_profile)
    terminal = dict(cell=a['cell'],parent=a['parent'],value=value,children=[],
                    work=[a['work']['observe']['result']['result_id']])
    edge = dict(cell=a['cell'],parent=root['cell'],return_id=a['return_id'])
    require(a['return_body']==terminal and a['return_id']=='file-return:'+digest(terminal)
            and edge in root['children'] and root['return_body']['value']['contributors'][0]==a['return_id'],
            'green_prior_a_consumption')
    return dict(previous_task=old['task'],proof_ref=ref,cell=a['cell'],return_id=a['return_id'],body=terminal,
                source=old_left['fragment_id'],previous_parent_consumption=edge,valid_to=old['basis']['valid_to'])


def _machine(driver, spec, root, selected, binding, prior_return, profile):
    """Drive or reconstruct the same four-stage slot order. Child growth needs a returned observation."""
    tree = dict(profile=PROFILE,task=spec.task_id,root=root,goal=spec.goal,criterion=spec.criterion,
                selected=selected,basis=binding,nodes={},events=[],retained=[])
    nodes = tree['nodes']
    active = []
    returned = {}
    working = set()
    counts = dict(executed_cells=0,retained_cells=0,work_invocations=0,max_depth=0,
                  max_simultaneous_work=0,provider_calls=0,effects=0)

    def event(kind, cell, **kwargs):
        tree['events'].append(dict(sequence=len(tree['events'])+1,kind=kind,cell=cell,**kwargs))

    def call(node, label, material):
        driver.check()
        instance = node['cell']+'/'+label
        require(label not in node['work'] and not working and active[-1]==node['cell'], 'green_work_budget')
        require(counts['work_invocations'] < 5,'green_work_limit')
        working.add(instance)
        counts['max_simultaneous_work'] = max(counts['max_simultaneous_work'],len(working))
        event('WORK_START',node['cell'],instance=instance,operation=material['operation'])
        receipt = driver.run(spec.task_id,node['owner'],instance,material)
        value = _verified_value(receipt,spec.task_id,node['owner'],instance,material,profile)
        node['work'][label] = receipt
        working.remove(instance)
        counts['work_invocations'] += 1
        event('WORK_RETURN',node['cell'],instance=instance,result=receipt['result']['result_id'])
        return value

    def cell(path, parent=None, observation=None):
        name = path[-1] if path else 'Root'
        key = 'file-cell:'+digest([PROFILE,spec.task_id,root,path,binding['architect']])
        owner = 'root:'+key if path else root
        if name=='B1':
            require(parent is not None and parent['path']==['B'] and parent['work']['observe']['result']['result_id']==observation
                    and parent['observation']['unit']=='box','green_no_observed_need')
        keep = prior_return if name=='A' else None
        material = dict(task=spec.task_id,owner=owner,cell=key,parent=parent['cell'] if parent else None,
                        operation=name,bsep=binding['bsep'],family=binding['family_ref'],role=binding['architect'],
                        sources=binding['sources'],selection={k:v['fragment_id'] for k,v in selected.items()},
                        source_work=observation,retained=keep and keep['return_id'],
                        valid_from=binding['valid_from'],valid_to=binding['valid_to'])

        def admission():
            require(len(path)<=2 and len(nodes)<4 and key not in nodes and
                    (not active if parent is None else active[-1]==parent['cell']), 'green_cell_admission')
            tick, decision = driver.decision(material)
            require(keep is None or tick < keep['valid_to'],'green_retained_expired_at_admission')
            node=dict(cell=key,path=path,parent=material['parent'],owner=owner,reviewed_at=tick,decision=decision,
                      material=material,children=[],work={},mode='retained' if keep else 'executed')
            nodes[key] = node
            event('ROOT_ADMITTED',key,decision=decision['result']['decision_id'],source_work=observation)
            return node

        def work(node):
            driver.check()
            if keep:
                if isinstance(driver,_Live):
                    driver.current_return(keep)
                body = keep['body']
                tree['retained'].append(dict(**keep,current_cell=key,current_parent=node['parent'],
                                              decision=node['decision']['result']['decision_id']))
                counts['retained_cells']+=1
                event('RETAINED_REVALIDATED',key,original=keep['cell'],return_id=keep['return_id'])
            else:
                counts['executed_cells']+=1
                counts['max_depth']=max(counts['max_depth'],len(path))
                active.append(key)
                event('CELL_START',key,path=path)
                if name=='Root':
                    left=cell(['A'],node)
                    right=cell(['B'],node)
                    value=call(node,'sum',dict(operation='sum_stock',left=left,right=right))
                elif name in ('A','B'):
                    row=selected['left' if name=='A' else 'right']
                    value=call(node,'observe',dict(operation='read_stock',fragment=row))
                    node['observation']=value
                    if name=='B' and value['unit']!='piece':
                        observed=node['work']['observe']['result']['result_id']
                        event('FOLLOWUP_PROPOSED',key,proposer='NATIVE_UNIT_OBLIGATION',observation=observed,
                              observed_unit=value['unit'],required_output_unit='piece',operation='read_packing')
                        if 'packing' not in selected:
                            reason='green_no_selected_conversion_evidence'
                            event('PROPOSAL_REFUSED',key,source_work=observed,reason=reason)
                            tree['counts']=counts
                            raise FileWorkRefusal(reason,json.loads(canonical(tree)))
                        factor=cell(['B','B1'],node,observed)
                        value=call(node,'convert',dict(operation='convert_stock',stock=value,packing=factor))
                else:
                    value=call(node,'packing',dict(operation='read_packing',fragment=selected['packing'],
                                                   item=parent['observation']['item'],unit=parent['observation']['unit']))
                require(active.pop()==key,'green_cell_stack')
                body=dict(cell=key,parent=node['parent'],value=value,children=node['children'],
                          work=[r['result']['result_id'] for r in node['work'].values()])
            node['return_body']=body
            node['return_id']='file-return:'+digest(body)
            returned[key]=canonical(body)
            event('CELL_RETURN',key,return_id=node['return_id'])
            return node

        def aggregate(node, result):
            require(node is nodes[key] is result and returned[key]==canonical(result['return_body']) and
                    (not active if parent is None else active[-1]==parent['cell']),'green_child_terminal_origin')
            return result

        def consume(node, result):
            driver.check()
            data=returned[key]
            require(result is node and result['return_id']=='file-return:'+digest(data) and
                    data==canonical(result['return_body']), 'green_return_binding')
            if parent is not None:
                edge=dict(cell=key,parent=parent['cell'],return_id=result['return_id'])
                require(all(e['cell']!=key for e in parent['children']), 'green_double_consumption')
                parent['children'].append(edge)
                event('PARENT_CONSUMED',parent['cell'],child=key,return_id=result['return_id'],consumed_sha256=digest(data))
            return dict(return_id=result['return_id'],value=json.loads(data)['value'])

        return checked_slot(admit_slot=admission,execute_cell=work,aggregate_child=aggregate,accept_return=consume)

    completed=cell([])
    require(not active and not working and len(returned)==len(nodes), 'green_slot_closure')
    tree.update(root_cell=next(iter(nodes)),return_id=completed['return_id'],value=completed['value']['usable'],counts=counts)
    return tree


def execute_work(controller, sources, o, a, prior=None):
    from config import pilot_layout
    from .dynamic_roles import DynamicRoleRun
    run=controller.role_run
    require(type(run) is DynamicRoleRun and run.controller is controller and run.stage==2 and run.pending is None
            and run.family is controller.family and run.family.product==o and run.candidate==a==controller.candidate,
            'green_role_origin')
    run.current()
    current=controller.current()
    require(sources_scope(current)==sources_scope(sources) and
            [s['text'] for s in current]==[s['text'] for s in sources], 'green_current_file_scope')
    selection=chosen(sources,o,a)
    codes=_code_pins()
    spec=controller.spec
    binding=dict(profile=spec.profile,topic=spec.topic,sources=sources_scope(sources),orchestrator=digest(o),architect=digest(a),
                 family_ref=run.family.family_ref,bsep=run.family.source_context.bsep_packet['packet_id'],
                 valid_from=controller.now(),valid_to=run.family.scope['valid_to'],callback_pins=codes)
    keep=_prior_contribution(spec,selection,prior,lambda p:pilot_layout.read(controller.client.project,p),
                             binding['sources'],binding['valid_from'],codes)
    return _machine(_Live(controller),spec,controller.root_id,selection,binding,keep,codes)


def verify_tree(tree, sources, o, a, spec, root, read=None, prior=None):
    """Historical value/identity reconstruction only; no live Host or execution permission."""
    binding=tree['basis']
    codes=_code_pins()
    require(set(binding)=={'profile','topic','sources','orchestrator','architect','family_ref','bsep','valid_from','valid_to','callback_pins'} and
            binding['sources']==sources_scope(sources) and binding['orchestrator']==digest(o) and binding['architect']==digest(a)
            and binding['profile']==spec.profile and binding['topic']==spec.topic and binding['callback_pins']==codes and
            binding['valid_from']<binding['valid_to'] and tree['task']==spec.task_id and tree['root']==root, 'green_replay_basis')
    selected=chosen(sources,o,a)
    keep=_prior_contribution(spec,selected,prior,read,binding['sources'],binding['valid_from'],codes)
    expected=_machine(_Historical(tree),spec,root,selected,binding,keep,codes)
    require(canonical(tree)==canonical(expected),'green_replay_body_or_order')
    return tree['value']
