"""Source-bound cart arithmetic under the ordinary PURE Work Host."""
import json
from hedgehog.kernel import effect_firewall_v01 as firewall
from . import dynamic_work as base, native_authority as authority, typed_cart
from .contracts import canonical, require

OPERATION = 'radik.customer.cart_draft.v01'


def compute(operation, data):
    m = data['material']
    require(operation == OPERATION and m['mode']=='short' and m['task']['topic']==typed_cart.TOPIC,
            'cart_work_operation')
    output = json.loads(base._compute('radik.dynamic.explain.short.v01',data)['result'])
    output['checked_cart'] = typed_cart.checked_product(m['task'],m['candidate'],m['sources'])
    return dict(result=canonical(output).decode())


def validate_inputs(definition, inputs):
    errors = firewall.validate_capability_values_v01(definition.input_fields, inputs)
    if not errors:
        try:
            require(definition.effect_kind=='PURE' and definition.version=='v01'
                    and all(type(v.value) is str and len(v.value.encode())<=131072 for v in inputs),'cart_work_input')
            compute(definition.operation_id,base._decode(inputs))
        except (TypeError, KeyError, ValueError, IndexError):
            errors = ('cart_work_input',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=inputs,
                invocation_id=None,valid=not errors,reason_codes=errors)


def validate_outputs(definition, invocation, output):
    errors = firewall.validate_capability_values_v01(definition.output_fields,output)
    if not errors:
        try:
            require(authority.values(output)==compute(definition.operation_id,base._decode(invocation.inputs)),
                    'cart_work_output')
        except (TypeError, KeyError, ValueError, IndexError):
            errors = ('cart_work_output',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=output,
                invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def execute(invocation):
    values = compute(OPERATION,base._decode(invocation.inputs))
    return authority.records({'result':('TEXT',values['result'])})
