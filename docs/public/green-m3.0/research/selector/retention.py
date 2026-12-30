"""Conditional fact reuse, exact results. Only the simulated leaf #5/#6."""
from pathlib import Path
from itertools import product,combinations
import json,hashlib,runpy,sys
p=Path(__file__).resolve().parent
m=p/'joint/review_m3/reference/app/math8.py'
assert hashlib.sha256(m.read_bytes()).hexdigest()=='6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98'
g=runpy.run_path(str(m))['decide']
questions='PLHM'
known={'P':0,'L':0,'M':1}
def worlds(keep):
    for w in product((0,1),repeat=4):
        p,l,h,m=w
        if h and not m or any(w[questions.index(x)]!=known[x] for x in keep):continue
        yield w,('storage' if p or h else 'display' if m or l else 'podium',)
def rec(rows,cols):
    if len({label for _,label in rows})==1:return 0
    return min((2,1,3,2)[q]+max(rec([(w,y) for w,y in rows if w[q]==v],cols-{q}) for v in (0,1))
               for q in cols if len({w[q] for w,_ in rows})==2)
trials=[]
for n in range(4):
    for keep in combinations(known,n):
        rows=list(worlds(keep))
        r=g(rows,'ALL',[2,1,3,2],3,complete=True)
        assert not r['permits_action']
        assert r['worst']==rec(rows,set(range(4)))
        assert (r['status']=='ASK' and r['index']==2)==({'P','M'}<=set(keep))
        assert r['status'] in ('LIMIT','ASK')
        trials.append({'keep':''.join(keep),'worlds':len(rows),'need':r['worst'],'status':r['status'],'next':None if r['index'] is None else questions[r['index']]})
out=p/'retention.json'
if '--make' in sys.argv and not out.exists():
    out.write_text(json.dumps(dict(scenario='B after A reaches {5,6}',charged=5,remaining=3,reacquisition_permitted=True,trials=trials),indent=2)+'\n')
assert json.loads(out.read_bytes())['trials']==trials
for t in trials:print(t)
