"""Exercise the original selector on a proposed new observation, outside Home.
Requires a locally verified rc2 source tree. Python 3.10+. Never runs a model.
"""
import json,sys,hashlib,runpy,csv
from pathlib import Path
if not (sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__):raise SystemExit('Use python3 -ISB')
root=Path(__file__).resolve().parent
source=Path(sys.argv[1])/'app'/'math8.py'
pin='6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98'
if hashlib.sha256(source.read_bytes()).hexdigest()!=pin:raise ValueError("source differs from rc2")
decide=runpy.run_path(str(source))['decide']
obs=(root/'tables/dell.tsv').read_bytes()
assert hashlib.sha256(obs).hexdigest()=='3e73a5d178b16d4e3d12ab328e41fc237fe6b7b55e5a358c08ffd69a8f1d5e93'
def price(n,g,b):
    k=(n*(60*210*297*g+110000000)+b*400000000+999999999)//1000000000
    return k,10*n+7+5*b+k+233*(b>8)
data=[[] for _ in range(161)]
for row in obs.splitlines():
    x,y=map(int,row.split());n=1+(x-1)%160;g=130+(x-1)//160;b=y%16
    data[n].append((b,*price(n,g,b)))
def examine(orders,field,threshold,limit):
    relation=[((int(r[field]<=threshold),),('fits' if r[2]<=limit else 'over',)) for r in orders]
    varies=len({r[1] for r in relation})>1
    for cost in [1,None]:
        q=decide(relation,'ALL',[cost],1,complete=True)
        assert q['permits_action'] is False
        assert q['status']==('KNOWN' if not varies else 'ASK' if cost else 'UNRESOLVED')
        if not varies:assert q['winners']==list(relation[0][1])
        elif cost:assert q['index']==0
    return varies
assert sum(examine(rows,0,8,1530) for rows in data[1:])==24
tally=0
with (root/'cuts.tsv').open() as f:
    for r in csv.DictReader(f,delimiter='\t'):
        for field,key in enumerate(['boxes_le_or_na','kg_le_or_na']):
            if r[key]=='-':continue
            assert examine(data[int(r['n'])],field,int(r[key]),int(r['budget_min_eur_inclusive']))
            tally+=1
assert tally==2699
print(json.dumps(dict(status='PASS',component='math8.decide',source_sha256=pin,runs=160,dependent_runs=24,threshold_options=tally,permission_modes=2,decisions=2*(160+tally),network_calls=0,scope='Proposed threshold field supplied externally, not built into Home'),indent=2))
