"""Native PURE quote work and cold reconstruction under the existing D slot order."""

import json
import time

from hedgehog import action_commit_packet_v02 as action, work_execution_host_v01 as hosts
from hedgehog.kernel import effect_firewall_v01 as firewall

from . import green_quote as quote, native_authority as authority
from .contracts import canonical, digest, require
from .dynamic_native import CurrentDynamicSource, admit
from .green_file_material import chosen, fragments, sources_scope
from .green_file_work import checked_slot

OP = 'radik.green.checked_stock_quote.v01'
# The predecessor BUILD used these same three PURE function bodies. Only the
# live confirmation courier changed. This pin is accepted by replay alone.
_LEGACY_QUOTE_WORK_SHA256 = 'ec6c8cc12bda970c62a44795233d62e1f8ff8ce419cbd5559ec2b2a0e3547ac9'


def execute(invocation):
    material=json.loads(authority.values(invocation.inputs)['material'])
    return authority.records({'result':('TEXT',canonical(quote.native_value(material)).decode())})


def check_input(definition, inputs):
    reasons=firewall.validate_capability_values_v01(definition.input_fields,inputs)
    if not reasons:
        try:
            require(definition.operation_id==OP and definition.effect_kind=='PURE','green_quote_capability')
            quote.native_value(json.loads(authority.values(inputs)['material']))
        except (KeyError,ValueError,TypeError,IndexError):
            reasons=('green_quote_work_input',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
        invocation_id=None,valid=not reasons,reason_codes=reasons)


def check_output(definition, invocation, output):
    reasons=firewall.validate_capability_values_v01(definition.output_fields,output)
    if not reasons and output!=execute(invocation):
        reasons=('green_quote_work_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=output,
        invocation_id=invocation.invocation_id,valid=not reasons,reason_codes=reasons)


def _pins():
    held=[hosts.observe_local_capability_code_v01(fn) for fn in (check_input,check_output,execute)]
    return {v.public_symbol:v.source_sha256 for v in held}


def _inputs(value):
    return authority.records({'material':('TEXT',canonical(value).decode())})


def _verified(receipt, task, owner, instance, input_value, pins):
    invocation=firewall._native_read(firewall.BoundCapabilityInvocationV01,receipt['invocation'])
    result=firewall._native_read(firewall.CapabilityExecutionResultV01,receipt['result'])
    snapshot=firewall._native_read(firewall.CapabilityAdmissionSnapshotV01,receipt['admission'])
    d=snapshot.definition
    require(d.operation_id==OP and d.effect_kind=='PURE' and snapshot.host_instance_ref=='host:'+owner
        and (d.input_validator_ref,d.output_validator_ref,d.executor_ref)==tuple(f.__module__+'.'+f.__name__
            for f in (check_input,check_output,execute)) and dict(d.code_sha256s)==pins
        and (invocation.task_id,invocation.owning_root_id,invocation.work_instance_id)==(task,owner,instance)
        and invocation.inputs==_inputs(input_value) and invocation.resource_refs==()
        and not firewall.validate_capability_execution_result_v01(result,invocation,snapshot)
        and result.outcome=='SUCCEEDED' and result.output==execute(invocation),'green_quote_work_receipt')
    return json.loads(authority.values(result.output)['result'])


def _review(material, tick):
    require(material['valid_from']<=tick<material['valid_to'],'green_quote_root_expired')
    review=authority.root_review('green-quote-proposal:'+digest(material),material,
        dict(bounded_informational_work=True, exact_sources=True),tick,
        transaction_id=material['task'],task_id=material['task'],owning_root_id=material['owner'],
        predicate='admit_stock_quote_work',subject=quote.PROFILE,bsep_ref=material['bsep'])
    require(review[2].decision=='ACCEPT' and not review[2].permission_created,'green_quote_root_refused')
    return authority.root_plain(review)


class Live:
    def __init__(self, controller, valid_to):
        self.controller=controller
        self.valid_to=valid_to

    def check(self):
        self.controller.current()
        require(self.controller.now()<self.valid_to,'green_quote_live_window_ended')

    def tick(self, _):
        self.check()
        return self.controller.now()

    def work_tick(self, cell, operation):
        return self.tick(cell)

    def confirmation(self, request):
        from config import pilot_genesis
        project=self.controller.client.project
        self.check()
        from .green_quote_correction import refresh_paths
        hold = getattr(self.controller, 'quote_correction', None)
        asked, replied = refresh_paths(json.loads(hold) if hold is not None else None)
        pilot_genesis.exclusive(project,asked,canonical(request))
        target=project/replied
        while not (target.exists() or target.is_symlink()):
            require(self.controller.now()<self.valid_to,'green_quote_confirmation_window_ended')
            time.sleep(.05)
        self.check()
        return json.loads(pilot_genesis.read(project,replied))

    def run(self, task, owner, instance, material):
        self.check()
        source=CurrentDynamicSource(self.controller)
        snapshot=source.read_current_v01()
        cap=admit(OP,('material',),(('result','TEXT'),),execute,'host:'+owner,
                  callbacks=(check_input,check_output,execute))
        host=hosts.build_root_work_execution_host_v01(owning_root_id=owner,
            registry=action.build_empty_action_commit_packet_registry_v02(),catalogue=(cap,),
            packet_bindings=(),current_dependency_observations=(),logical_time_bridge=snapshot.logical_time_bridge,
            trusted_source=source)
        inv,result,_=hosts.execute_admitted_pure_work_v01(host,admission_id=cap.admission_id,task_id=task,
            work_instance_id=instance,inputs=_inputs(material),expected_revision=host.state_revision)
        require((inv,result) in host.completed_work,'green_quote_actual_host_return')
        return dict(admission=authority.plain(firewall.snapshot_admitted_capability_v01(cap)),
                    invocation=authority.plain(inv),result=authority.plain(result))


class Historical:
    """Historical receipts have no dispatch capabilities or current grant."""
    def __init__(self, tree):
        self.nodes=tree['nodes']
        self.reply=tree['menu_confirmation']
        if 'renewed_kitchen_evidence' in tree:
            self.reply=dict(menu=self.reply,kitchen=tree['renewed_kitchen_evidence'])

    def check(self):
        pass

    def tick(self, cell):
        return self.nodes[cell]['reviewed_at']

    def work_tick(self, cell, operation):
        return self.nodes[cell]['work_ticks'][operation]

    def confirmation(self, request):
        return self.reply

    def run(self, task, owner, instance, material):
        cell,label=instance.rsplit('/',1)
        return self.nodes[cell]['work'][label]


def _machine(driver, spec, root, selected, basis):
    tree=dict(profile=quote.PROFILE,task=spec.task_id,root=root,goal=spec.goal,criterion=spec.criterion,
              selected=selected,basis=basis,nodes={},events=[],retained=[],menu_confirmation=None)
    counts=dict(executed_cells=0,retained_cells=0,work_invocations=0,max_depth=0,
                max_simultaneous_work=0,provider_calls=0,effects=0)
    active=[]
    returns={}
    renewed_menu=None
    if basis.get('correction_round') is not None:
        from . import green_quote_correction
        from .green_file_work import FileWorkRefusal
        if 'menu' not in selected or 'stock' not in selected:
            raise FileWorkRefusal('green_quote_correction_required_sources_unselected',None)
        original=selected['menu']['record']
        request=quote.confirmation_request(spec.task_id,original,basis['valid_to'])
        reply=driver.confirmation(request)
        if set(reply)!={'menu','kitchen'} or reply['menu']['status']!='VERIFIED':
            raise FileWorkRefusal('green_quote_correction_current_evidence_unavailable',None)
        renewed_menu=reply['menu']
        effective=green_quote_correction.renewed_kitchen(selected,renewed_menu,reply['kitchen'],basis)
        tree['renewed_kitchen_evidence']=reply['kitchen']
        selected=effective
    timeline=[basis['valid_from']]
    nodes=tree['nodes']

    def event(kind, cell, **details):
        tree['events'].append(dict(sequence=len(tree['events'])+1,kind=kind,cell=cell,**details))

    def call(node, operation, **args):
        driver.check()
        require(active[-1]==node['cell'] and operation not in node['work'] and counts['work_invocations']<3,
                'green_quote_work_limit')
        identifier=node['cell']+'/'+operation
        tick=driver.work_tick(node['cell'],operation)
        require(type(tick) is int and timeline[-1]<=tick<basis['valid_to'],'green_quote_work_clock')
        timeline.append(tick)
        node['work_ticks'][operation]=tick
        material=dict(operation=operation,as_of=tick,**args)
        event('WORK_START',node['cell'],instance=identifier,operation=operation,as_of=tick)
        receipt=driver.run(spec.task_id,node['owner'],identifier,material)
        value=_verified(receipt,spec.task_id,node['owner'],identifier,material,basis['callback_pins'])
        node['work'][operation]=receipt
        counts['work_invocations']+=1
        counts['max_simultaneous_work']=1
        event('WORK_RETURN',node['cell'],instance=identifier,result=receipt['result']['result_id'])
        return value

    def slot(parent=None, stock_work=None):
        path=[] if parent is None else ['Recipe']
        cell='file-cell:'+digest([quote.PROFILE,spec.task_id,root,path,basis['architect']])
        owner=root if parent is None else 'root:'+cell
        operation='price_stock_quote' if parent is None else 'read_quote_recipe'
        why='CUSTOMER_QUOTE' if parent is None else 'OBSERVED_PORTIONS_REQUIRE_RECIPE'
        if parent:
            require('recipe' in selected and parent['observation']['record']['stock_unit']=='mushroom_portion'
                and stock_work==parent['work']['observe_quote_stock']['result']['result_id'],
                'green_quote_no_observed_dependency')
        material=dict(task=spec.task_id,owner=owner,cell=cell,parent=parent['cell'] if parent else None,
                      operation=operation,reason=why,bsep=basis['bsep'],family=basis['family_ref'],
                      role=basis['architect'],sources=basis['sources'],source_work=stock_work,
                      selection={k:v['fragment_id'] for k,v in selected.items()},
                      valid_from=basis['valid_from'],valid_to=basis['valid_to'])

        def admission():
            require(cell not in nodes and len(nodes)<2 and
                    (active==[parent['cell']] if parent else not active),'green_quote_slot_admission')
            tick=driver.tick(cell)
            require(timeline[-1]<=tick,'green_quote_admission_clock')
            timeline.append(tick)
            decision=_review(material,tick)
            node=dict(cell=cell,path=path,parent=material['parent'],owner=owner,reviewed_at=tick,
                      decision=decision,material=material,children=[],work={},work_ticks={},mode='executed')
            nodes[cell]=node
            event('ROOT_ADMITTED',cell,decision=decision['result']['decision_id'],operation=operation,reason=why)
            return node

        def work(node):
            active.append(cell)
            counts['executed_cells']+=1
            counts['max_depth']=max(counts['max_depth'],len(path))
            event('CELL_START',cell,path=path)
            if parent is None:
                stock=None
                recipe=None
                if 'stock' in selected:
                    observed=call(node,'observe_quote_stock',fragment=selected['stock'])
                    node['observation']=observed
                    stock=observed['record']
                    if stock and stock['stock_unit']=='mushroom_portion' and stock['lemonade_units']>=4:
                        source=node['work']['observe_quote_stock']['result']['result_id']
                        event('FOLLOWUP_PROPOSED',cell,proposer='NATIVE_UNIT_OBLIGATION',observation=source,
                              observed_unit='mushroom_portion',required_output_unit='whole_pizza',
                              operation='read_quote_recipe',reason='OBSERVED_PORTIONS_REQUIRE_RECIPE')
                        if 'recipe' in selected:
                            recipe=slot(node,source)
                        else:
                            event('PROPOSAL_REFUSED',cell,reason='CURRENT_RECIPE_NOT_SELECTED')
                current_menu=None
                if 'menu' in selected:
                    from .green_quote_peer import checked_confirmation
                    initial=selected['menu']['record']
                    request=quote.confirmation_request(spec.task_id,initial,basis['valid_to'])
                    reply=renewed_menu if renewed_menu is not None else driver.confirmation(request)
                    current_menu=checked_confirmation(reply,request,initial)
                    tree['menu_confirmation']=reply
                    event('MENU_CONFIRMATION',cell,disposition=reply['status'],
                          evidence_sha256=current_menu['evidence_sha256'] if current_menu else None)
                value=call(node,'price_stock_quote',menu=selected.get('menu'),current_menu=current_menu,
                           stock=stock,recipe=recipe)
            else:
                value=call(node,'read_quote_recipe',fragment=selected['recipe'])
            require(active.pop()==cell,'green_quote_cell_stack')
            body=dict(cell=cell,parent=node['parent'],value=value,children=node['children'],
                      work=[receipt['result']['result_id'] for receipt in node['work'].values()])
            node.update(return_body=body,return_id='file-return:'+digest(body))
            returns[cell]=canonical(body)
            event('CELL_RETURN',cell,return_id=node['return_id'])
            return node

        def aggregate(node, result):
            require(result is node is nodes[cell] and returns[cell]==canonical(result['return_body'])
                and (active==[parent['cell']] if parent else not active),'green_quote_slot_origin')
            return result

        def consume(node, result):
            driver.check()
            data=returns[cell]
            require(result is node and result['return_id']=='file-return:'+digest(data)
                    and data==canonical(result['return_body']),'green_quote_exact_return')
            if parent:
                require(not parent['children'],'green_quote_repeated_consume')
                parent['children'].append(dict(cell=cell,parent=parent['cell'],return_id=result['return_id']))
                event('PARENT_CONSUMED',parent['cell'],child=cell,return_id=result['return_id'],consumed_sha256=digest(data))
            return dict(return_id=result['return_id'],return_sha256=digest(data),value=json.loads(data)['value'])

        return checked_slot(admit_slot=admission,execute_cell=work,aggregate_child=aggregate,accept_return=consume)

    completed=slot()
    require(not active and len(returns)==len(nodes),'green_quote_slots_incomplete')
    tree.update(root_cell=next(iter(nodes)),return_id=completed['return_id'],value=completed['value'],counts=counts)
    return tree


def execute_work(controller, sources, o, a, prior=None):
    from .dynamic_roles import DynamicRoleRun
    run=controller.role_run
    require(prior is None and type(run) is DynamicRoleRun and run.controller is controller and run.stage==2
            and run.pending is None and run.family is controller.family and run.family.product==o
            and run.candidate==a==controller.candidate,'green_quote_live_proposal_origin')
    run.current()
    current=controller.current()
    require(sources_scope(current)==sources_scope(sources) and [s['text'] for s in current]==[s['text'] for s in sources],
            'green_quote_live_source')
    selected=chosen(sources,o,a)
    spec=controller.spec
    start=controller.now()
    captured=max(row['record']['captured_at'] for row in fragments(sources))
    require(captured<=start,'green_quote_future_capture')
    end=run.family.scope['valid_to']
    basis=dict(profile=spec.profile,topic=spec.topic,sources=sources_scope(sources),orchestrator=digest(o),architect=digest(a),
        family_ref=run.family.family_ref,bsep=run.family.source_context.bsep_packet['packet_id'],
        valid_from=start,valid_to=end,captured_at=captured,callback_pins=_pins())
    hold=getattr(controller,'quote_correction',None)
    if hold is not None:
        basis['correction_round']=json.loads(hold)['predecessor_round']
    return _machine(Live(controller,end),spec,controller.root_id,selected,basis)


def verify_tree(tree, sources, o, a, spec, root, *, prior=None):
    basis=tree['basis']
    extra={'correction_round'} if basis.get('correction_round') is not None else set()
    require(prior is None and set(basis)==extra|{'profile','topic','sources','orchestrator','architect','family_ref','bsep',
            'valid_from','valid_to','captured_at','callback_pins'} and basis['sources']==sources_scope(sources)
        and basis['orchestrator']==digest(o) and basis['architect']==digest(a) and basis['profile']==spec.profile
        and basis['topic']==spec.topic and basis['callback_pins'] in (
            _pins(), {fn.__module__+'.'+fn.__name__: _LEGACY_QUOTE_WORK_SHA256
                      for fn in (check_input, check_output, execute)})
        and basis['captured_at']==max(row['record']['captured_at'] for row in fragments(sources))
        and basis['captured_at']<=basis['valid_from']<basis['valid_to']
        and tree['task']==spec.task_id and tree['root']==root,
        'green_quote_replay_basis')
    selected=chosen(sources,o,a)
    expected=_machine(Historical(tree),spec,root,selected,basis)
    require(canonical(tree)==canonical(expected),'green_quote_replay_body_or_order')
    return expected['value']
