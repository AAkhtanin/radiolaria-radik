"""One controlled, receipt-bound local disclosure or directory mutation."""
from contextvars import ContextVar
from . import game_bank_action as a
from .public_documents import digest, require, raw

hosts,fw=a.hosts,a.firewall
ACTIVE=ContextVar('research_transfer',default=None)
SHAPE=tuple((k,'TEXT') for k in ('operation','kind','wire','permission','effect'))


def profile(kind):
    require(kind in ('notice','publish','disclose','recall','withdraw'),'research_operation')
    name='research_'+kind
    return a.PacketProfile('radik.'+name+'.v01','mock_action:'+name,'TRAINING_'+name.upper(),
          'training:'+name,'radik.'+name,'mock_adapter:'+name,'training:'+name+':',
          'green.'+name+'_lifecycle.v01','green.'+name+'.v01')


def inputs(definition,values):
    errors=fw.validate_capability_values_v01(definition.input_fields,values)
    job=ACTIVE.get()
    if not errors:
        try:
            require(job and a.values(values)==job['inputs'],'input_binding')
            job['authorize']()
        except (ValueError,KeyError,TypeError):
            errors=('research_authority',)
    return fw.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=None,valid=not errors,reason_codes=errors)


def outputs(definition,invocation,values):
    errors=fw.validate_capability_values_v01(definition.output_fields,values)
    job=ACTIVE.get()
    if not errors and (not job or not job.get('completed') or a.values(values)!={'sha256':job['readback']}):
        errors=('research_readback',)
    return fw.build_capability_validation_evidence_v01(definition=definition,values=values,
          invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def execute(invocation):
    job=ACTIVE.get()
    require(job and not job.get('started') and invocation.owning_root_id==job['root']
            and invocation.packet_id==job['packet'] and a.values(invocation.inputs)==job['inputs'],'action_origin')
    job['authorize']()
    require(digest(job['wire'])==job['inputs']['wire'] and digest(job['material'])==job['inputs']['effect'],
            'content_changed')
    job['started']=True
    job['result']=job['apply'](job['material'])
    job['readback']=digest(job['result'])
    job['completed']=True
    return a.records(dict(sha256=('TEXT',job['readback'])))


def admit(domain,root,pin):
    functions=inputs,outputs,execute
    observed=tuple(hosts.observe_local_capability_code_v01(fn) for fn in functions)
    require(all(x.source_sha256==pin for x in observed),'action_source_pin')
    semantics=fw.build_capability_business_semantics_v01(operation_key=domain.operation,
        selected_action_class=domain.action_class,logical_effect_class=domain.effect_class,
        logical_effect_namespace=domain.operation,business_object_class='DOMAIN_OBJECT',
        business_object_namespace=domain.namespace,input_bindings=tuple(
            fw.build_capability_business_input_binding_v01(input_name=n,source_kind='RECORD',source_name=n,
                value_type=t) for n,t in SHAPE))
    definition=fw.build_capability_definition_v01(operation_id=domain.operation,version='v01',
        effect_kind='MOCK_CONSEQUENTIAL',business_semantics=semantics,
        input_fields=tuple(fw.build_capability_field_v01(name=n,value_type=t,required=True,
            consequential=True) for n,t in SHAPE),
        output_fields=(fw.build_capability_field_v01(name='sha256',value_type='TEXT',required=True,
            consequential=False),),resource_refs=(domain.resource,),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in observed))
    capability=hosts.admit_local_capability_v01(definition=definition,input_validator=inputs,
        output_validator=outputs,executor=execute,catalogue_revision=0,host_instance_ref='host:'+root)
    return capability,{x.public_symbol:x.source_sha256 for x in observed}


def dispatch(kind,root,wire,permission,material,authorize,apply,pin):
    op=digest([root,kind,wire,permission,material])
    task='research:'+op
    consent='permission:research:'+digest(permission)
    domain=profile(kind)
    fields=dict(operation=op,kind=kind,wire=digest(wire),permission=digest(permission),effect=digest(material))
    job=dict(wire=wire,material=material,order={'order_id':task},root=root,apply=apply,
             consent=consent,inputs=fields,dependencies=[digest(fields),digest(wire),digest(permission)],authorize=authorize)
    token=ACTIVE.set(job)
    try:
        authorize()
        admitted,callbacks=admit(domain,root,pin)
        source=a.Source(job)
        clock=source.sample()
        host=hosts.build_root_work_execution_host_v01(owning_root_id=root,
            registry=a.action.build_empty_action_commit_packet_registry_v02(),catalogue=(admitted,),packet_bindings=(),
            current_dependency_observations=clock.observations,logical_time_bridge=clock.logical_time_bridge,trusted_source=source)
        params=a.records({k:(t,fields[k]) for k,t in SHAPE})
        packet,review,dep,expires=a.prepare_packet(domain,admitted,params,source,
            dict(signed_owner_scope=True,exact_scope=True,local_only=True,training_only=True),
            root_id=root,task_id=task,transaction_id=task,consent_ref=consent)
        clock=source.sample()
        pid,_=hosts.install_current_action_v01(host,**packet,expected_revision=host.revision,
            evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,
            evaluation_context_id=clock.evaluation_context_id)
        job.update(packet=pid,decision=review[2].decision_id)
        clock=source.sample()
        registry,_=hosts.dispatch_current_action_v01(host,packet_id=pid,task_id=task,expected_revision=host.revision,
            evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,
            evaluation_context_id=clock.evaluation_context_id)
        attempt,=registry.action_packet_fulfillment_attempt_contexts
        require(attempt.receipt is not None and job.get('completed'),'dispatch_unconfirmed')
        authorize()
        return dict(root=a.root_plain(review),packet=pid,consent=consent,action=a.plain(packet['root_bound'].packet_identity),dependency=a.plain(dep),inputs=fields,
                 admission=a.plain(fw.snapshot_admitted_capability_v01(admitted)),callbacks=callbacks,
                 result=job['result'],receipt=a.plain(attempt.receipt),readback=job['readback'],expires=expires,provider_calls=0)
    finally:
        ACTIVE.reset(token)
