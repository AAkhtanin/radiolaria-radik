"""Print and check named outcomes from the reduced target's AnTT v98 headers.
This convenience reader checks reported statuses only. Trust the compiler you run.
"""
import json
from pathlib import Path
import sys

CASES=('A','B','A2')
FAIL='assign-returns-clause-attribution'
GOALS={FAIL,'receive-returns-clause-durable','assign-returns-clause-remaining','assign-returns-clause-aggregate'} | {
    'assign-receive-'+side+'-requires-clause-'+test for test in ('count','committed') for side in ('a','b')}
def check(good,label):
    if not good:raise ValueError(label)
def statuses(folder,module,items,refused,skipped):
    name='Rattle-radik_r5-crate-'+module
    header,mark,_=(folder/(name+'.oantt')).read_bytes().partition(b'\n--@ body ')
    lines=header.split(b'\n')
    check(mark and lines[0]==b'--@ antt-checked 98' and b'--@ module '+name.encode() in lines,'header '+name)
    def get(key,default=None):
        prefix=b'--@ '+key+b' '
        values=[v[len(prefix):] for v in lines if v.startswith(prefix)]
        if default is not None and not values:return default
        check(len(values)==1,'field '+key.decode())
        return json.loads(values[0])
    api=get(b'interface')
    missing=get(b'skipped',[])
    check(get(b'refused',[])==refused and len(missing)==len(skipped) and
          {s['name']:[m[1] for m in s['mentions']] for s in missing}==skipped,'refusal or dependency '+module)
    check({x['spelling'] for x in api['exports']}==items and len(api['exports'])==len(items),'exports')
    outcomes={}
    for x in api['exports']:
        key=x['spelling']
        entry=api['globals'][x['global']]
        status='refused' if key in refused else 'skipped' if key in skipped else 'sealed'
        expected={'sealed':name+'.'+key} if status=='sealed' else {'unadmitted':True}
        check(entry['name']==key and entry['kernel']==expected and entry['axiom'] is False,'marker '+key)
        outcomes[key]=status
    return outcomes
def read_all(fresh):
    seen={}
    for k in CASES:
        bad=k=='B'
        p=fresh/k
        folder=p/'radik_r5.theorem.cache'
        goals=statuses(folder,'answers',GOALS,[FAIL] if bad else [],{})
        functions=statuses(folder,'theorems',{'assign','receive'},[],{'assign':[FAIL]} if bad else {})
        link=statuses(folder,'link',{'theorem'},[],{'theorem':['proofs']} if bad else {})
        for ending in ['theorem','typing']:
            check((p/('radik_r5.'+ending)).exists()==(not bad),'unexpected output set')
        seen[k]=dict(goals=goals,functions=functions,library=link['theorem'])
    return seen
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: python3 -ISB read_answers.py FRESH')
    print(json.dumps(read_all(Path(sys.argv[1])),sort_keys=True,indent=2))
