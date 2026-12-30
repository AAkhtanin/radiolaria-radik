"""Offline checks for the public preview. Python 3.10 or later. Run with python3 -ISB verify.py."""
import hashlib, json, re, sys, itertools, xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
if not __debug__: raise SystemExit('Enable assertions')
root=Path(__file__).resolve().parent
def h(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(n): return (root/n).read_text(encoding='utf-8')
def unique(pairs):
    assert len(dict(pairs))==len(pairs)
    return dict(pairs)
data=json.loads(read('MACHINE_MANIFEST.json'),object_pairs_hook=unique)
xml=ET.fromstring(read('MATHEMATICAL_APPENDIX.xml'))
assert data['metadata']==xml.attrib
assert xml.attrib['status']=='Developer Preview'
rows=data['claims']
assert all(x.tag=='claim' for x in xml)
assert rows==[unique(list(x.attrib.items())+[(c.tag,c.text) for c in x]) for x in xml]
assert len(rows)==len(set(x['id'] for x in rows))==64
evidence=read('EVIDENCE.md').split('\n## ')[1:]
assert len(evidence)==64
stages={}
for c,b in zip(rows,evidence):
    stages.setdefault(c['stage'],[]).append(c['id'])
    t='{id}\n\n**{title}** | {kind} | {scope}\n\n{statement}\n\n    {formula}'.format(**c)
    for key in ('preconditions','counterexample','evidence','replay','revision','limit'):
        t+='\n\n**'+key.capitalize()+'**  '+c[key]
    assert b.strip()==t,c['id']
    assert re.fullmatch(r'[0-9a-f]{40}',c['revision'])
    if c['stage']=='P1':assert c['revision']==xml.attrib['revision']
mst=read('MILESTONES.md')
table=re.findall(r'^\| ((?:M|ZH|D|P)\d+) \| .*? \| (.*?) \|$',mst,re.M)
assert [s for s,b in table]==list(stages)==[f'M{i}' for i in range(10)]+[f'{k}{i}' for k in ('ZH','D') for i in range(1,5)]+['P1']
for stage,body in table:
    assert re.findall(r'\[([^]]+)\]\(EVIDENCE.md#([^)]+)\)',body)==[(r,r.lower().replace('.','')) for r in stages[stage]]
    if not stage.startswith('M'):
        name='index' if stage=='P1' else stage.lower()
        assert '(lab/'+name+'.html)' in mst
        assert "current='"+stage+"'" in read('lab/'+name+'.html')
links=0
for f in sorted(root.rglob('*')):
    assert not f.is_symlink()
    if f.is_dir() or f.suffix=='.webp':continue
    t=f.read_text(encoding='utf-8')
    assert not re.search(r'[\u0400-\u052f\u2de0-\u2dff\ua640-\ua69f\u1c80-\u1c8f]',t+f.name),f
    if f.suffix=='.md':
        for ref in re.findall(r'\[[^\]\n]+\]\(([^)]+)\)',t):
            url=urlsplit(ref)
            if url.scheme:assert url.scheme=='https';continue
            p=(f.parent/url.path).resolve() if url.path else f
            assert p.is_relative_to(root) and p.is_file(),(f.name,ref)
            if url.fragment and p.suffix=='.md':
                heads=re.findall(r'^#+ (.+)$',p.read_text(encoding='utf-8'),re.M)
                assert sum(url.fragment==re.sub(r'[^a-z0-9 -]','',k.lower()).replace(' ','-') for k in heads)==1,ref
            links+=1
frames=json.loads(read('lab/frames/index.json'))['frames']
assert [f['frame'] for f in frames]==[f'{i:02}.webp' for i in range(1,15)]
for f in frames: assert h(root/'lab/frames'/f['frame'])==f['webp_sha256']
def solve(f,covered,goal):
    outcomes={}
    for mill,price,cost in [('Rye',365,315),('Oak',425,350)]:
        for bank,fee,expense in [('X',f,2),('Y',75,15)]:
            if (mill,bank)==('Rye','X') and not covered:continue
            score=(550-price-fee)*(price-cost)*(fee-expense)
            outcomes[mill+'+'+bank]=score if goal=='g4' else -(price+fee+3)
    return sorted(n for n,v in outcomes.items() if v==max(outcomes.values()))
market=json.loads(read('lab/market.json'))
assert len(market)==36
expected=[]
for goal,f,x in itertools.product(('price_one','price_all','g4'),(5,51,52,75),(None,False,True)):
    worlds={str(int(v)):solve(f,v,goal) for v in ([False,True] if x is None else [x])}
    common=sorted(set.intersection(*map(set,worlds.values())))
    possible=sorted(set.union(*map(set,worlds.values())))
    winners=common[:1] if goal=='price_one' else (common if common==possible else [])
    expected.append(dict(goal=goal,fee=f,coverage=x,need=not winners,winners=winners,worlds=worlds))
assert market==expected
for f in (root/'lab').glob('*.html'):
    assert json.dumps(market,ensure_ascii=False,separators=(',',':')) in f.read_text(encoding='utf8'),f
for attr in ('sha256','ubuntu_sha256','ubuntu_source_sha256','build','ubuntu_build'):
    assert xml.attrib[attr] in read('PLATFORMS.md')
if len(sys.argv)==2:
    folder=Path(sys.argv[1])
    for prefix in ('','ubuntu_','ubuntu_source_'):
        key=prefix+'archive' if prefix!='ubuntu_source_' else 'ubuntu_source'
        p=folder/xml.attrib[key]
        assert p.stat().st_size==int(xml.attrib[prefix+'bytes']) and h(p)==xml.attrib[prefix+'sha256'],p.name
print('PASS',len(rows),'records',len(stages),'milestones',links,'local links',len(frames),'frames',len(market),'market comparisons')

compact=json.loads(read('CLAIMS.json'),object_pairs_hook=unique)['records']
brief=ET.fromstring(read('CLAIMS.xml'))
assert len(compact)==len(brief)==64
assert compact==unique([(x.attrib['id'],unique([(p.tag,p.text) for p in x])) for x in brief])
for c in rows:
    one=compact[c['id']]
    assert set(one)==(set(c)-{'id','evidence','replay'})|{'xml'}
    assert all(k=='xml' or c[k]==v for k,v in one.items())
    assert xml.find(one['xml']).attrib['id']==c['id']
    assert c['statement'] in read('READER.md') and c['limit'] in read('READER.md')
print('PASS 64 compact references and reader summaries')
