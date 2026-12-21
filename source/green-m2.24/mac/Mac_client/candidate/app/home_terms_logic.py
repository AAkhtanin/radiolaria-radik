"""Finite, read-only compatibility rules for two public information contracts."""
import re
from . import public_documents as p

SCHEMA='green.terms.v01'
ROLES=('provides','requires')
# This local comparison catalogue has no plugin or author dispatch facility.
CATALOGUE=dict(version='green.home.compatibility.v01',units={'g':1,'kg':1000},
               operations=['identity','exact_mass_scale','sum_additive_series'])
BOUND=10**9


def symbol(name):
    p.require(type(name) is str and re.fullmatch('[a-z][a-z0-9_]{0,47}',name),'terms_symbol')
    return name


def field(f):
    p.shape(f,'meaning label kind unit count minimum maximum')
    symbol(f['meaning'])
    symbol(f['unit'])
    p.label(f['label'],72)
    p.require(f['kind']=='integer' and type(f['count']) is int and 1<=f['count']<=32 and
              all(type(f[k]) is int for k in ('minimum','maximum')) and
              0<=f['minimum']<=f['maximum']<=BOUND,'terms_integer_field')
    return f


def fits(f,values):
    return (type(values) is list and len(values)==f['count'] and
            all(type(x) is int and f['minimum']<=x<=f['maximum'] for x in values))


def validate(doc):
    if type(doc) is dict and doc.get('schema')=='green.terms.v02':
        p.shape(doc,'schema subject applies role revision fields joint')
        p.require(doc['role']=='requires','terms_joint_consumer')
        validate({**{k:v for k,v in doc.items() if k!='joint'},'schema':SCHEMA})
        from .home_design_spec import joint_rule
        joint_rule(doc)
        p.require(len(p.raw(doc))<=16384,'terms_document')
        return doc
    p.shape(doc,'schema subject applies role revision fields')
    symbol(doc['subject'])
    symbol(doc['applies'])
    role=doc['role']
    rows=doc['fields']
    p.require(doc['schema']==SCHEMA and role in ROLES and type(doc['revision']) is int and
              1<=doc['revision']<=BOUND and type(rows) is list and 1<=len(rows)<=8 and
              len(p.raw(doc))<=16384,'terms_document')
    seen=set()
    for row in rows:
        f=field(row['field'])
        p.require(f['meaning'] not in seen,'terms_duplicate_meaning')
        seen.add(f['meaning'])
        if role=='provides':
            if 'question' in row:
                p.shape(row,'field question')
                p.label(row['question'],144)
                p.require(f['count']==1,'terms_single_owner_value')
            else:
                p.shape(row,'field values')
                p.require(fits(f,row['values']),'terms_values')
        else:
            p.shape(row,'field basis aggregation')
            base=row['basis']
            p.require(row['aggregation'] in ('none','sum') and type(base) is list and
                      len(base)<=8 and len({field(t)['meaning'] for t in base})==len(base),
                      'terms_basis')
    return doc


def project(source,target,aggregate=False):
    """Only equal semantic quantities can be scaled or reduced."""
    f=source['field']
    if f['meaning']!=target['meaning']:
        return None,'different meaning'
    values=source['values']
    rule='identity'
    if f['count']!=target['count']:
        if not (aggregate and f['count']>1 and target['count']==1):
            return None,'unresolved object count'
        values=[sum(values)]
        rule='sum_additive_series'
    if f['unit']!=target['unit']:
        scales=CATALOGUE['units']
        if not all(t['unit'] in scales for t in (f,target)):
            return None,'unknown unit relationship'
        converted=[divmod(v*scales[f['unit']],scales[target['unit']]) for v in values]
        if any(r for _,r in converted):
            return None,'nonintegral conversion'
        values=[q for q,_ in converted]
        rule='exact_mass_scale' if rule=='identity' else rule+' + exact_mass_scale'
    if not fits(target,values):
        return None,'outside the declared range'
    return dict(operation=rule,values=values),None


def compare(provided,required,answers,links):
    """Pure projection over checked signed evidence. Never executes a proposed operation."""
    p.require([validate(d)['role'] for d in (provided,required)]==list(ROLES),'terms_direction')
    inputs={}
    questions={}
    for item in provided['fields']:
        f=item['field']
        key=f['meaning']
        if 'question' in item:
            questions[key]=item
            if key not in answers:
                continue
            p.require(fits(f,[answers[key]]),'terms_owner_value')
            inputs[key]=dict(field=f,values=[answers[key]],origin='owner')
        else:
            inputs[key]=dict(item,origin='document')
    p.require(set(answers)<=set(questions),'terms_unasked_input')
    scope={k:provided[k] for k in ('subject','applies')}
    aligned=all(required[k]==v for k,v in scope.items())
    outcomes=[]
    ask={}
    for row in required['fields']:
        target=row['field']
        key=target['meaning']
        item=dict(required=target,used=[],unfilled=[])
        outcomes.append(item)
        if not aligned:
            item.update(status='AMBIGUOUS',reason='Subjects or applicability differ. Confirm the intended scope.')
            continue
        if key in inputs:
            selected=inputs[key]
            result,error=project(selected,target,row['aggregation']=='sum')
            item['used'].append(selected)
            if error:
                item.update(status='AMBIGUOUS',reason=error)
            else:
                item.update(status='DIRECT' if result['operation']=='identity' else 'AVAILABLE',**result)
            continue
        base=[target] if key in questions or not row['basis'] else row['basis']
        unresolved=False
        for expected in base:
            name=expected['meaning']
            if name in inputs:
                projection,error=project(inputs[name],expected)
                if projection:
                    item['used'].append(dict(inputs[name],projected=projection))
                    continue
                unresolved=True
            elif name in questions:
                # Ask in the issuer's units. The answer still has to pass both
                # ranges and any exact conversion before it can be used.
                offered=questions[name]['field']
                units=CATALOGUE['units']
                if (offered['count']==expected['count'] and
                        (offered['unit']==expected['unit'] or
                         (offered['unit'] in units and expected['unit'] in units))):
                    ask[name]=questions[name]
                    error='owner clarification required'
                else:
                    unresolved=True
                    error='incompatible fact units or count'
            else:
                error='no verified value for this meaning'
            item['unfilled'].append(dict(field=expected,reason=error))
        if item['unfilled']:
            item.update(status='AMBIGUOUS' if unresolved else 'MISSING_FACT',
                        reason='Resolve the indicated inputs before assessing a transformation.')
        elif any(x['field']['meaning']==key for x in item['used']):
            item.update(status='AMBIGUOUS',reason='Target would depend on itself.')
        else:
            item.update(status='NEEDS_OPERATION',reason='Different quantities. No matching rule in this local catalogue.',
                        need=dict(version='green.terms.need.v01',scope=scope,inputs=item['used'],
                                  output=target,aggregation=row['aggregation'],documents=links,
                                  consumer=links['requires'],catalogue_sha256=p.digest(CATALOGUE),
                                  owner_answers_sha256=p.digest(answers)))
    return dict(scope=scope,catalogue=CATALOGUE,inputs=list(inputs.values()),questions=list(ask.values()),
                outcomes=outcomes,answers=answers,links=links)
