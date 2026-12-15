"""Customer Root-owned native release of one simulator payment presentation."""

from contextvars import ContextVar

from . import game_bank_action as a, wallet_contract as w, wallet_local as local
from .wallet_transport import PrivateInput

c = w.c
a_host, a_firewall = a.hosts, a.firewall
DOMAIN = a.PacketProfile(
    'radik.customer.wallet.present.v01','mock_action:wallet_present','GAME_WALLET_PRESENTATION',
    'game:enrolled_bank_input','radik.customer.wallet','mock_adapter:wallet_present',
    'game:wallet_presentation:','green.wallet_presentation_lifecycle.v01',w.MODE)
SHAPE = (('order_id','REFERENCE'),('order_sha256','TEXT'),('amount_minor','INTEGER'),
         ('currency','TEXT'),('recipient','REFERENCE'),('offer_sha256','TEXT'),
         ('mandate_use','TEXT'),('selection_sha256','TEXT'),('challenge_sha256','TEXT'),
         ('bank_anchor','TEXT'))
_CURRENT = ContextVar('wallet_admitted_presentation',default=None)


def validate_inputs(definition, values):
    errors=a_firewall.validate_capability_values_v01(definition.input_fields,values)
    job=_CURRENT.get()
    if not errors:
        try:
            c.require(job is not None and a.values(values)==job['inputs'],'wallet_invocation_input_binding')
            job['authorize']()
        except (ValueError,KeyError,OSError,TypeError):
            errors=('wallet_invocation_input_refused',)
    return a_firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=None,valid=not errors,reason_codes=errors)


def validate_outputs(definition,invocation,values):
    errors=a_firewall.validate_capability_values_v01(definition.output_fields,values)
    job=_CURRENT.get()
    if not errors and (job is None or not job.get('completed')
                      or a.values(values)!={'receipt_ref':job['receipt_ref']}):
        errors=('wallet_native_output_binding',)
    return a_firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def execute(invocation):
    job=_CURRENT.get()
    c.require(job is not None and invocation.packet_id==job['packet']
        and invocation.owning_root_id==w.payment.CUSTOMER and a.values(invocation.inputs)==job['inputs']
        and not job.get('started'),'wallet_native_executor_binding')
    job['authorize']()
    job['started']=True
    with local.instrument(job['folder'],job['reference'],job['challenge']) as fields:
        job['authorize']()
        # Persist the uncertainty boundary first. A failed send cannot reopen the use.
        job['before_input']()
        job['codec'].send(fields)
    job['completed']=True
    return a.records(dict(receipt_ref=('REFERENCE',job['receipt_ref'])))


def admit(expected_source_sha):
    scope=a.current_owner()
    c.require(scope['root']==w.payment.CUSTOMER and w.CAPABILITY in scope['capabilities'],
              'wallet_native_capability_scope')
    functions=validate_inputs,validate_outputs,execute
    observed=tuple(a_host.observe_local_capability_code_v01(fn) for fn in functions)
    c.require(all(x.source_sha256==expected_source_sha for x in observed),'wallet_callback_source')
    semantics=a_firewall.build_capability_business_semantics_v01(operation_key=DOMAIN.operation,
        selected_action_class=DOMAIN.action_class,logical_effect_class=DOMAIN.effect_class,
        logical_effect_namespace=DOMAIN.operation,business_object_class='DOMAIN_OBJECT',
        business_object_namespace=DOMAIN.namespace,input_bindings=tuple(
            a_firewall.build_capability_business_input_binding_v01(
                input_name=n,source_kind='RECORD',source_name=n,value_type=t) for n,t in SHAPE))
    definition=a_firewall.build_capability_definition_v01(operation_id=DOMAIN.operation,version='v01',
        effect_kind='MOCK_CONSEQUENTIAL',business_semantics=semantics,
        input_fields=tuple(a_firewall.build_capability_field_v01(name=n,value_type=t,required=True,
            consequential=True) for n,t in SHAPE),
        output_fields=(a_firewall.build_capability_field_v01(name='receipt_ref',value_type='REFERENCE',
            required=True,consequential=False),),resource_refs=(DOMAIN.resource,),
        input_validator_ref=observed[0].public_symbol,output_validator_ref=observed[1].public_symbol,
        executor_ref=observed[2].public_symbol,code_sha256s=tuple((x.public_symbol,x.source_sha256) for x in observed))
    return a_host.admit_local_capability_v01(definition=definition,input_validator=validate_inputs,
        output_validator=validate_outputs,executor=execute,catalogue_revision=0,
        host_instance_ref='host:'+w.payment.CUSTOMER)


def present(*, folder, reference, challenge, input_request, frame, order, mandate,
            selection, consent, authorize, before_input, source_pin):
    root=w.payment.CUSTOMER
    order_sha=c.sha(order)
    values=dict(order_id=order['order_id'],order_sha256=order_sha,amount_minor=order['amount_minor'],
        currency=order['currency'],recipient=w.payment.BANK_ROOT,offer_sha256=order['offer_body_sha256'],
        mandate_use=w.use_key(mandate),selection_sha256=c.sha(selection),
        challenge_sha256=c.sha(input_request),bank_anchor=mandate['bank_anchor'])
    receipt_ref='wallet-presentation:'+c.sha(values)
    arguments=a.records({n:(kind,values[n]) for n,kind in SHAPE})
    job=dict(folder=folder,reference=reference,challenge=challenge,codec=PrivateInput(frame,input_request),
        order=order,consent=consent,inputs=values,dependencies=[order_sha,c.sha(values)],
        authorize=authorize,before_input=before_input,receipt_ref=receipt_ref)
    token=_CURRENT.set(job)
    try:
        authorize()
        admitted=admit(source_pin)
        source=a.Source(job)
        clock=source.sample()
        host=a_host.build_root_work_execution_host_v01(owning_root_id=root,
            registry=a.action.build_empty_action_commit_packet_registry_v02(),catalogue=(admitted,),
            packet_bindings=(),current_dependency_observations=clock.observations,
            logical_time_bridge=clock.logical_time_bridge,trusted_source=source)
        packet,review,_,_=a.prepare_packet(DOMAIN,admitted,arguments,source,
            dict(current_owner_mandate=True,exact_order=True,current_selection=True,enrolled_bank=True),
            root_id=root,task_id=order['order_id'],transaction_id=order['order_id'],consent_ref=consent)
        clock=source.sample()
        packet_id,_=a_host.install_current_action_v01(host,**packet,expected_revision=host.revision,
            evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,
            evaluation_context_id=clock.evaluation_context_id)
        job['packet']=packet_id
        clock=source.sample()
        registry,_=a_host.dispatch_current_action_v01(host,packet_id=packet_id,task_id=order['order_id'],
            expected_revision=host.revision,evaluation_time=clock.evaluation_time,
            evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
        outcome,=registry.action_packet_fulfillment_attempt_contexts
        c.require(outcome.receipt is not None and job.get('completed'),'wallet_presentation_unconfirmed')
        return dict(version=w.MODE,status='PRESENTED',receipt_ref=receipt_ref,packet_id=packet_id,
            order_id=order['order_id'],inputs=values,root=a.root_plain(review),
            admission=a.plain(a_firewall.snapshot_admitted_capability_v01(admitted)),
            receipt=a.plain(outcome.receipt),executions=1,provider_calls=0)
    finally:
        _CURRENT.reset(token)
