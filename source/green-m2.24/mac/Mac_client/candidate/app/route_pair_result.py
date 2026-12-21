"""One actual Direct Plan product, or three ordinary host-bound products."""
import json
from .contracts import require,digest
from . import preference_roles as pref, route_pair_account as account


def run(controller,spec,sources,client):
    from .dynamic_roles import DynamicRoleRun
    from .native_authority import root_review,root_plain
    controller.admit_intake()
    path=controller.role_run=DynamicRoleRun(controller,spec,sources)
    request=path.issue('orchestrator')
    req=account.wire.source(json.loads(request.context))
    require(req and req['schema']==pref.DIRECT,'pair_direct_request')
    observation=client.propose(role=request.role,context=request.context,
                               output_schema=json.loads(request.schema_bytes),role_request=request)
    product=path.consume(request,observation)
    path.current()
    value=product['preference_return']
    pref.validate(req,value)
    now=controller.now()
    work=dict(version='green.comparison.advisory.1',task_id=spec.task_id,submission=value,
              source=req['work'],product=digest(product),family=path.family.native_sha,
              provider_calls=0,effects=0)
    root=root_plain(root_review('proposal:'+digest(work),work,
        dict(current=value['work']==req['work'],verbatim=value['span'] in spec.goal,
             bound=path.provenance['orchestrator']['product_sha256']==digest(product)),
        now,transaction_id='radik:dynamic_transaction:'+digest(spec.plain()),
        owning_root_id=controller.root_id,task_id=spec.task_id))
    path.current()
    require(controller.now()<min(path.policy['valid_to'],path.family.scope['valid_to']),'pair_direct_expired')
    require(root['result']['decision']=='ACCEPT','pair_direct_root')
    return dict(version='green.comparison.result.1',result_id='direct:'+digest(work),task_id=spec.task_id,
        goal=spec.goal,criterion=spec.criterion,accepted_at=now,valid_to=min(path.policy['valid_to'],path.family.scope['valid_to']),
        content='Review interpretation only. '+value['objective'],root=root,work=work,
        semantic_pipeline=dict(provenance=path.provenance))


def verify(result,binding,rows):
    from . import dynamic_roles as dr
    mode=binding['normal_round_scope']['mode']
    route='D' if mode==account.MODES['D'] else 'T'
    provenance=result['semantic_pipeline']['provenance']
    expected=account.ROLES[:account.LIMITS[route]]
    require(set(provenance)==set(expected)|{'version'} and len(rows)==len(expected)
            and result['root']['result']['decision']=='ACCEPT' and result['task_id']==binding['task_id']
            and (result['version']=='green.comparison.result.1' if route=='D'
                 else result['version']=='radik.dynamic.result.v01'),'pair_receipt_count')
    products={}
    for role,row in zip(expected,rows,strict=True):
        material=provenance[role]
        h=material['binding']
        ctx=json.loads(h['request']['context'])
        req=account.wire.source(ctx)
        require(req['schema']==account.SCHEMA[route] and dr.host_provenance(h)==material
            and row['role']==role==material['role'] and row['round_binding']==binding
            and row['outcome']=='COMPLETED' and row['attempt_id']==material['reservation_id']
            and row['context_sha256']==material['context_sha256'] and h['task_spec_sha256']==binding['task_spec_sha256']
            and result['goal']==ctx['task']['goal'] and result['criterion']==ctx['task']['criterion'],'pair_product_origin')
        products[role]=dr.validate_host_binding(h)
    if route=='D':
        reply=products['orchestrator']['preference_return']
        work=result['work']
        claims=result['root']['input']['root_review_packet']['synthesis_proposal']['normalized_claims']
        require(work['submission']==reply and work['source']==req['work']
                and work['provider_calls']==work['effects']==0 and work['product']==digest(products['orchestrator'])
                and work['task_id']==binding['task_id'] and result['result_id']=='direct:'+digest(work)
                and any(v['object_or_value']==work for v in claims),'pair_direct_consumption')
    else:
        reply=ctx['candidate']['preference_return']
        account.veto(products['critic']['verdict'])
        require(ctx['work']['candidate_sha256']==digest(ctx['candidate'])
                and ctx['work']==dict(result['work'],business=result['business'])
                and provenance['architect']['product_sha256']==digest(ctx['candidate']),'pair_critic')
    pref.validate(req,reply)
    return reply


def conditional(job,objective):
    # A pure projection for the examiner. No call to answer, accept, send or apply.
    from . import clarify_policy
    question=job['pending']['present>owner']
    menu=question['meaning']
    require(menu['menu']=='comparison' and menu['definitions']==pref.DEFINITIONS
            and question['case']==job['id'] and question['revision']==job['revision']
            and objective in pref.OBJECTIVES,'pair_conditional_scope')
    result=dict(case=job['id'],head=job['head'],question=question['id'],objective=objective,applied=False)
    if objective in clarify_policy.H:
        require(menu['branches'][objective]==[objective],'pair_undefined_rule')
        return dict(result,outcome='COMPARE_'+objective,terms=job['preview']['costs'][objective])
    if objective in ('EQUAL','CLARIFY'):
        if job['counts']['owner']>=job['limits']['owner']:
            return dict(result,outcome='QUESTION_BUDGET_EXHAUSTED')
        next_view=clarify_policy.question(job['preview'],digest(question))
        require(next_view['meaning']['menu']=='definition','pair_not_refined')
        return dict(result,outcome='ASK',alternatives=clarify_policy.H,next_text=next_view['text'])
    return dict(result,outcome=dict(REFUSE='DECLINED',UNSURE='UNCERTAIN',
                                    CONSTRAINT='UNSUPPORTED_REQUIREMENT')[objective])
