"""Generate a minimal candidate-relative overlay from verified M2.24 and M8 bytes."""
import hashlib,json,shutil,sys
from pathlib import Path
assert __debug__
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from transactions import rewrite
old=root.parent/'math3-09'
original,out=(Path(a).resolve() for a in sys.argv[1:])
sha=lambda d:hashlib.sha256(d).hexdigest()
build=original/'BUILD.json'
assert sha(build.read_bytes())=='3259323469f84ba1d1bc825e5d2e74cf41412e73b027835e6e72e99ed468a96a'
pins=json.loads(build.read_bytes())['pins']
assert len(pins)==638 and all(sha((original/n).read_bytes())==h for n,h in pins.items())
assert not out.exists()
out.mkdir()
def write(n,b):
    dest=out/n
    dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with dest.open('xb') as f:f.write(b)
def patch(n,old,new):
    b=(original/n).read_bytes()
    assert b.count(old.encode())==1
    labels={
        "app/pilot_browser.py": [("Green Home · Private RC1","Green M3.0 Preview 1 · Private Home")],
        "support/browser/index.html": [("Green Home · Private Mac RC1","Green M3.0 Preview 1 · Private Home"),
            ("Private RC1 · Training only","Private Preview 1 · Training only")]}
    for before,after in labels.get(n,[]):
        assert b.count(before.encode())==1
        b=b.replace(before.encode(),after.encode())
    write(n,b.replace(old.encode(),new.encode()))
for path in sorted((old/'overlay/app').glob('math9*.py')):
    change=root/'overlay/app'/path.name
    if change.exists():path=change
    assert not (original/'app'/path.name).exists()
    write('app/'+path.name,path.read_bytes())
for version,names in [
  (2,'math3_join math3_tariff'),(3,'math3_ask'),(4,'math4'),(5,'math5_plan math5_owner'),
  (6,'math6_market'),(7,'math7_bridge math7_choice math7_path math7_store'),(8,'math8 math8_market')]:
    for name in names.split():
        rel='app/'+name+'.py'
        assert not (original/rel).exists()
        write(rel,rewrite(name+'.py',(root.parent/f'math3-{version:02}'/rel).read_bytes()))
anchor="        if action=='sentinel':"
patch('app/home_services.py',anchor,"""        if action=='training_market':
            p.require(mode=='ordinary' and getattr(self,'market_entry',False)
                      and not hasattr(self,'comparison') and world is None,'public_market_profile')
            from . import math9_gate
            with self.commands:
                return math9_gate.command(self,value)
"""+anchor)
anchor="                    elif body.get('action')=='select':"
patch('app/pilot_browser.py',anchor,"""                    elif body.get('action')=='training_market':
                        with cockpit.lock:
                            insist(cockpit.phase=='idle' and not cockpit.exhibition
                                   and not (cockpit.conversation and cockpit.conversation.job)
                                   and cockpit.home.domains.profile=='ordinary'
                                   and not scene_actions,'Finish setup and close active work first.')
                            with cockpit.home.commands:
                                cockpit.home.market_entry=True
                                try:
                                    value=cockpit.home.command(body,None)
                                finally:
                                    cockpit.home.market_entry=False
"""+anchor)
assets='support/browser/'
def fragment(ext):
    name='market.'+ext
    return ((old if ext=='css' else root)/'overlay/support/browser'/name).read_text()
anchor='  <h1>Personal Green</h1>'
patch(assets+'index.html',anchor,anchor+'\n'+fragment('html'))
anchor='function renderHome(view){'
patch(assets+'cockpit.js',anchor,fragment('js')+'\n'+anchor+'\n  renderMarketEntry(view);')
write(assets+'cockpit.css',(original/(assets+'cockpit.css')).read_bytes()+b'\n'+fragment('css').encode())
print(json.dumps({p.relative_to(out).as_posix():sha(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()},
                 indent=2,sort_keys=True))
