"""Reproduce conditional supports and a price versus depth example in the frozen selector."""
import hashlib, json, runpy
from pathlib import Path
assert __debug__
folder=Path(__file__).resolve().parent
def load(name):return runpy.run_path(str(folder/(name+'.py')))
s=load('selector')
assert hashlib.sha256((folder/'selector.py').read_bytes()).hexdigest()=='6a0360520c2772fc39d79cd1567cd648cc622aeec48e9629cc57232a6dcf8d98'
for kind in ('gutenberg','supports','cost_depth'):
    name='verify_'+kind
    assert json.loads(json.dumps(load(name)['run']()))==json.loads((folder/(name+'.json')).read_bytes())
g=load('verify_gutenberg')
hist={}
for n in range(1,161):
    rows=g['rows'](n)
    for t in sorted({x[4] for x in rows})[:-1]:
        rows_b=[(r[2:4],('yes' if r[4]<=t else 'no',)) for r in rows]
        supports=tuple(s['minimal'](rows_b,'ALL',(True,True)))
        assert supports==tuple(i for i,k in [(1,2),(2,3)] if g['enough']([(r,r[4]<=t) for r in rows],k))
        hist[str(supports)]=hist.get(str(supports),0)+1
d=load('verify_cost_depth')
def follow(x):
    rows=list(d['X'])
    left=4
    path=''
    while rows:
        r=s['decide']([(row,(str(d['target'](row)),)) for row in rows],'ALL',d['price'],left,complete=True)
        assert not r['permits_action']
        if r['status']=='KNOWN':
            assert r['winners']==[str(d['target'](x))]
            return path,4-left
        ix=r['index']
        path+='abcde'[ix]
        left-=r['cost']
        keep=[row for row in rows if row[ix]==x[ix]]
        assert 0<len(keep)<len(rows)
        rows=keep
out=sorted(set(follow(x) for x in d['X']))
assert out==[('acd',3),('ae',4)]
print(json.dumps(dict(supports=hist,paths=out,controlled_rows=len(d['X']),total=sum(hist.values())),sort_keys=True))
