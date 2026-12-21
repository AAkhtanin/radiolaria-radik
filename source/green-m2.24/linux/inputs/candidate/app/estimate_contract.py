"""Typed, information-only contracts. One orientation, one stack, exact training materials."""
from .public_documents import require, raw, digest, shape
from . import home_terms_logic as logic, home_design_spec as design

REFERENCE='4622895d5f4dc1273993a2b7a9d2de03bfeb8b5689bf9da46e8b6245f8d50cb8'
PAPER=dict(trim_mm=[210,297],inside_pages=120,sides=2,leaves=60,binding='hardcover',
           surface='matte',other_g=110,variation_dmg=0,item_mm=[220,310,10],dimension_variation_mm=0)
BOX=dict(inside_mm=[230,320,200],orientation='one upright stack',tare_g=400,limit_g=12000,
         inclusive=True,variation_dmg=0,dimension_variation_mm=0,rule='uniform_fill_to_capacity_then_remainder')
SPEC=dict(version='homogeneous.stack.1',paper=PAPER,box=BOX,unit='dmg = 0.1 mg',copies=[1,160],
          density_g_m2=[130,179],input='x = 160*(density-130)+copies',
          output='y = 16*(20*capacity+last_load)+boxes',objective='minimum_nonempty_groups',
          runtime='pure-i32-bounded-8000-v02 / transform(i32)->i32 / WAT no imports, memory, names or custom sections')
def same(a,b):
    return raw(a)==raw(b)

def integer(x,lo,hi):
    return type(x) is int and lo<=x<=hi

def fits(k,mass,dim,box):
    return (integer(k,1,160) and integer(mass,1,2**31-1)
            and all(0<u<=v for u,v in zip([dim[0],dim[1],dim[2]*k],box['inside_mm'],strict=True))
            and k*mass+box['tare_g']*10000<=box['limit_g']*10000)

def encode(n,g,paper,box):
    require(integer(n,*SPEC['copies']) and integer(g,*SPEC['density_g_m2']),'outside_grid')
    require(same(paper,PAPER) and same(box,BOX),'unsupported_physics')
    # Fold area and units exactly, before using the i32 interface.
    area=paper['leaves']*paper['trim_mm'][0]*paper['trim_mm'][1]
    factor,rem=divmod(area*10000,10**6)
    mass=factor*g+10000*paper['other_g']
    require(not rem and fits(1,mass,paper['item_mm'],box),'indivisible_or_infeasible')
    x=160*(g-130)+n
    require(integer(x,1,8000),'codec')
    return dict(x=x,n=n,density_g_m2=g,item_dmg=mass,profile=digest(SPEC))

def project(facts,y):
    # Validate a witness. No division to determine how many books fit, or how many boxes to send.
    require(same(facts,encode(facts['n'],facts['density_g_m2'],PAPER,BOX)) and integer(y,1,8000),'witness_input')
    prefix,b=divmod(y,16)
    c,t=divmod(prefix,20)
    require(1<=t<=c and b>0 and (b-1)*c+t==facts['n'],'conservation')
    mass=facts['item_dmg']
    feasible=lambda k:fits(k,mass,PAPER['item_mm'],BOX)
    require(feasible(c) and not feasible(c+1),'capacity_witness')
    loads=[c]*(b-1)+[t]
    require(all(map(feasible,loads)),'parcel_limit')
    gross=[BOX['tare_g']*10000+k*mass for k in loads]
    require(sum(gross)<=2**31-1,'projection_overflow')
    return dict(x=facts['x'],y=y,capacity=c,loads=loads,gross_dmg=gross,
                places=b,max_gross_dmg=max(gross),total_gross_dmg=sum(gross))

def field(key,unit):
    return dict(meaning=key,label=key,kind='integer',unit=unit,count=1,minimum=1,maximum=logic.BOUND)

def document(role,facts=None):
    basis=[field('copies','count'),field('item_mass','dmg'),field('tare','dmg')]
    doc=dict(subject='homogeneous_items',applies='single_dispatch',role=role,revision=1)
    if role=='provides':
        return dict(doc,schema=logic.SCHEMA,fields=[dict(field=f,values=[v]) for f,v in
                    zip(basis[:2],[facts['n'],facts['item_dmg']],strict=True)])
    return dict(doc,schema='green.terms.v02',
        fields=[dict(field=field(name,unit),basis=basis,aggregation='none')
                for name,unit in [('places','count'),('max_gross','dmg')]],
        joint=dict(policy=BOX['rule'],objective=SPEC['objective'],capacity=BOX['limit_g']*10000,
            quantity='copies',increment='item_mass',overhead='tare',
            measures=dict(places='group_count',max_gross='largest_group_total')))

def inspect_terms(docs):
    provided,required=(d['value']['terms'] for d in docs)
    links={d['value']['terms']['role']:dict(document=digest(d['value']['terms']),signed=digest(d)) for d in docs}
    # Box tare belongs to the carrier. The joint basis records both owners.
    box=docs[1]['value']['record']['box']
    require(same(box,BOX),'missing_or_unsupported_box')
    provided=dict(provided,fields=[*provided['fields'],
        dict(field=field('tare','dmg'),values=[box['tare_g']*10000])])
    links['provides'].update(document=digest(provided),tare_from=links['requires']['signed'])
    comparison=logic.compare(provided,required,{},links)
    return dict(comparison=comparison,design=design.plan(comparison,required))

def fields(plan):
    return {k:plan[k] for k in ('places','gross_dmg','max_gross_dmg','total_gross_dmg')}

def check_manifest(manifest,box):
    shape(manifest,'places gross_dmg max_gross_dmg total_gross_dmg')
    weights=manifest['gross_dmg']
    require(type(weights) is list and integer(manifest['places'],1,160)
            and len(weights)==manifest['places'] and all(integer(v,box['tare_g']*10000+1,box['limit_g']*10000)
            for v in weights) and same([max(weights),sum(weights)],
            [manifest['max_gross_dmg'],manifest['total_gross_dmg']]),'inconsistent_manifest')

def cents(rates,manifest):
    check_manifest(manifest,BOX)
    shape(rates,'base per_box per_started_kg above supplement')
    require(all(integer(x,0,10**7) for x in rates.values()),'rate_units')
    b=manifest['places']
    return (rates['base']+rates['per_box']*b+rates['per_started_kg']*((manifest['total_gross_dmg']+9999999)//10000000)
            +(rates['supplement'] if b>rates['above'] else 0))
