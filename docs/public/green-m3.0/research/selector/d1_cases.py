"""D1 control table. All row values are one field. No authority to execute."""
from pathlib import Path
from itertools import product
from collections import Counter
import hashlib,runpy,json,sys
base=Path(__file__).resolve().parent
m=base/'joint/review_m3/reference/app/math8.py'
assert hashlib.sha256(m.read_bytes()).hexdigest()=='6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98'
decide=runpy.run_path(str(m))['decide']
def instance(family,mode,price=2,budget=2,complete=True,states=8192,xs=None):
    if xs is None: xs=list(range(len(family)))
    return dict(rows=[[[x],list(y)] for x,y in zip(xs,family,strict=True)],mode=mode,prices=[price],left=budget,complete=complete,states=states)
def observe(k):
    r=decide(**k)
    assert r.pop('permits_action') is False
    r.pop('states')
    return r
def oracle(k):
    rows=k['rows'];p=k['prices'][0];b=k['left']; mode=k['mode']
    def label(status,win='',worst=None):
        ask=status=='ASK'
        return dict(status=status,winners=list(win),index=0 if ask else None,cost=p if ask else 0,worst=worst)
    if not k['complete'] or len(rows)>128:return label('INCOMPLETE')
    if not rows:return label('CONFLICT')
    if not k['states']:return label('INCOMPLETE')
    def solved(f):
        if not any(f):return ('NO_ACTION','')
        if mode=='ONE':
            for a in sorted(set().union(*f)):
                if all(a in r for r in f):return ('KNOWN',[a])
        elif all(r==f[0] for r in f):return ('KNOWN',f[0])
    result=solved([r for _,r in rows])
    if result:return label(*result,0)
    groups={}
    for a,y in rows:groups.setdefault(a[0],[]).append(y)
    if p is None or not all(solved(g) for g in groups.values()):return label('UNRESOLVED')
    return label('ASK' if p<=b else 'LIMIT',worst=p)
def compare(k):
    result=oracle(k)
    assert result==observe(k),(result,k,observe(k))
    return result
cases=[]
for name,family,kw in [
    ('empty',[],{}),('incomplete_empty',[],{'complete':False}),('all_empty',['',''],{}),
    ('mixed',['','a'],{}),('mixed_hidden',['','a'],{'price':None}),('mixed_low',['','a'],{'budget':1}),
    ('zero_price',['','a'],{'budget':0,'price':0}),
    ('pairwise_only',['ab','bc','ac'],{}),('pairwise_hidden',['ab','bc','ac'],{'price':None}),
    ('overlap',['ab','ac'],{}),('overlap_colliding',['ab','ac'],{'xs':[0,0]}),
    ('before',['ab','bc'],{}),('narrow',['ab'],{}),
    ('identical',['ac','ac'],{}),('same_read_different_outcome',['a','b'],{'xs':[0,0]}),
    ('zero_states',['a'],{'states':0}),('missing_registry',['a'],{'complete':False}),
    ('museum_A',['v','v'],{'price':3,'budget':3}),('museum_B',['v','z'],{'price':3,'budget':3}),
    ('museum_B_hidden',['v','z'],{'price':None,'budget':3})]:
    for mode in ('ONE','ALL'):
        k=instance(family,mode,**kw)
        cases.append(dict(name=name+'_'+mode,request=k,expected=compare(k),permits_action=False))
counts=Counter()
for n in range(4):
    for fam in product(('','a','b','c','ab','ac','bc','abc'),repeat=n):
        for mode,p,b in product(('ONE','ALL'),(None,0,2),(0,1,2)):
            k=instance(fam,mode,price=p,budget=b)
            counts[compare(k)['status']]+=1
assert sum(counts.values())==10530
payload={'format':'D1-01','expected_omits':'states','authority':'permits_action must be false in every result','cases':cases,'exhaustive_distinct_coordinates':dict(counts)}
out=base/'D1.json'
if '--make' in sys.argv and not out.exists():out.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
assert json.loads(out.read_bytes())==payload
print(len(cases),'named checks +',sum(counts.values()),'one-field finite comparisons (overlap possible)',counts)
