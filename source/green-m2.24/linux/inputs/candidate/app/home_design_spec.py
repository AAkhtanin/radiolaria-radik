"""Finite non-executable design obligations over recorded, signed input contracts."""
from . import public_documents as p, home_terms_logic as logic

PROFILE='green.home.design.v01'
CATALOGUE_PIN='378c3a6c86105c03e2e74775c9477c7f8dd2a10a9c40fc4ebb92e64c0c43d00f'
MEASURES=('group_count','largest_group_total','smallest_group_total')
QUESTIONS=['joint_rule','input_limits','result_semantics']
GOAL='Assess the attached joint specification for design readiness and identify any missing conditions. No implementation or execution.'


def joint_rule(doc):
    """The consumer explicitly defines one partition and each requested statistic."""
    rule=doc['joint']
    p.shape(rule,'policy objective capacity quantity increment overhead measures')
    p.require(rule['policy']=='uniform_fill_to_capacity_then_remainder' and
              rule['objective']=='minimum_nonempty_groups' and
              type(rule['capacity']) is int and 1<=rule['capacity']<=logic.BOUND,'design_policy')
    keys=[logic.symbol(rule[k]) for k in ('quantity','increment','overhead')]
    measures=rule['measures']
    rows=doc['fields']
    p.require(len(set(keys))==3 and type(measures) is dict and
              set(measures)=={r['field']['meaning'] for r in rows} and
              not set(keys).intersection(measures) and all(v in MEASURES for v in measures.values()),
              'design_rule_coverage')
    for row in rows:
        fields={f['meaning']:f for f in row['basis']}
        target=row['field']
        p.require(set(fields)==set(keys) and row['aggregation']=='none' and target['count']==1 and
                  p.raw(row['basis'])==p.raw(rows[0]['basis']) and all(f['count']==1 for f in fields.values()),
                  'design_shared_basis')
        qty,inc,base=(fields[k] for k in keys)
        unit='count' if measures[target['meaning']]=='group_count' else inc['unit']
        p.require(qty['unit']=='count' and qty['minimum']>=1 and base['unit']==inc['unit']
                  and target['unit']==unit,'design_rule_units')
    return rule


def catalogue():
    p.require(p.digest(logic.CATALOGUE)==CATALOGUE_PIN,'design_catalogue_unavailable')
    return CATALOGUE_PIN


def plan(result,document):
    """Do not infer a joint algorithm from names, cardinality or numeric ranges."""
    catalogue()
    p.require(p.digest(result['catalogue'])==CATALOGUE_PIN,'design_catalogue_changed')
    outcomes=result['outcomes']
    if not outcomes or any(o['status'] not in ('DIRECT','AVAILABLE','NEEDS_OPERATION') for o in outcomes):
        return dict(status='RESOLVE_INPUTS')
    missing=[o for o in outcomes if o['status']=='NEEDS_OPERATION']
    if not missing:
        return dict(status='COVERED',rules=[o['operation'] for o in outcomes])
    if len(missing)!=len(outcomes):
        return dict(status='PARTIAL_COVERAGE')
    link=result['links']['requires']
    p.require(p.digest(document)==link['document'] and document['role']=='requires','design_consumer_contract')
    fields=document['fields']
    p.require(len(fields)==len(missing),'design_goal_count')
    goals={}
    for row,o in zip(fields,missing):
        n=o['need']
        p.require(n['consumer']==link and n['documents']==result['links'] and n['scope']==result['scope']
                  and n['owner_answers_sha256']==p.digest(result['answers']) and n['catalogue_sha256']==CATALOGUE_PIN
                  and n['output']==row['field']==o['required'] and n['inputs']==o['used'],'design_need_binding')
        if (not row['basis'] or row['aggregation']!='none' or row['basis']!=fields[0]['basis']
                or n['inputs']!=missing[0]['used']):
            return dict(status='SEPARATE_SCOPES')
        goals[n['output']['meaning']]=dict(need=p.digest(n),target=n['output'])
    p.require(len(goals)==len(outcomes),'design_duplicate_goal')
    basis=fields[0]['basis']
    used=missing[0]['used']
    p.require(len(basis)==len(used),'design_input_count')
    inputs={}
    for expected,source in zip(basis,used):
        key=expected['meaning']
        projection,error=logic.project(source,expected)
        p.require(not error and projection==source['projected'],'design_input_projection')
        inputs[key]=dict(values=projection['values'],unit=expected['unit'],origin=source['origin'],
                         min=expected['minimum'],max=expected['maximum'])
    rule=joint_rule(document) if document['schema']=='green.terms.v02' else None
    # Without a common signed policy the only possible assignment is a review
    # of the omissions in this single consumer's request.
    purpose='ASSESS_DESIGN' if rule else 'IDENTIFY_MISSING_RULE'
    return dict(status=purpose,scope=result['scope'],consumer=link['document'],inputs=inputs,
                goals=goals,joint=rule,catalogue=catalogue())


def check_reply(req,answer):
    """Validate the proposed contract, not the model's confidence or prose."""
    p.shape(answer,'assessment measures inputs method obligations questions')
    spec=req['specification']
    rule=spec['joint']
    goals=spec['goals']
    p.require(set(answer['measures'])==set(goals),'design_incomplete_targets')
    p.require(answer['inputs']==sorted(spec['inputs']),'design_incomplete_inputs')
    if not rule:
        p.require(spec['status']=='IDENTIFY_MISSING_RULE' and answer['assessment']=='CLARIFY'
                  and answer['method']=='undetermined' and not answer['obligations']
                  and all(v=='unspecified' for v in answer['measures'].values())
                  and answer['questions']==QUESTIONS,'design_unjustified_readiness')
    else:
        p.require(spec['status']=='ASSESS_DESIGN' and answer['assessment']=='READY_FOR_DESIGN'
                  and answer['method']=='bounded_uniform_partition' and answer['measures']==rule['measures']
                  and answer['obligations']==['conserve_items','respect_capacity','add_overhead_once_per_group',
                                              'reject_out_of_range']
                  and not answer['questions'],'design_rule_not_covered')
    return dict(disposition=answer['assessment'],method=answer['method'],obligations=answer['obligations'],
                questions=answer['questions'],inputs=answer['inputs'],
                targets=[dict(meaning=k,unit=goals[k]['target']['unit'],need=goals[k]['need'],
                              measure=v) for k,v in sorted(answer['measures'].items())])


def wire_schema(req):
    def choice(options):
        return dict(type='string',enum=list(options))
    def record(fields):
        return dict(type='object',required=sorted(fields),properties=fields,additionalProperties=False)
    def options(choices):
        return dict(type='array',maxItems=len(choices),items=choice(choices),uniqueItems=True)
    spec=req['specification']
    return record(dict(assessment=choice(('CLARIFY','READY_FOR_DESIGN')),
        measures=record({k:choice((*MEASURES,'unspecified')) for k in spec['goals']}),
        method=choice(('undetermined','bounded_uniform_partition')),
        inputs=options(sorted(spec['inputs'])),questions=options(QUESTIONS),
        obligations=options(('conserve_items','respect_capacity','add_overhead_once_per_group','reject_out_of_range'))))
