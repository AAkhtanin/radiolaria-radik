"""Check the source stage only. No approvals or executable distribution are issued."""
import tempfile,subprocess
import hashlib,json,os,platform,re,stat,sys,zipfile,zlib
from pathlib import Path
assert __debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
os.umask(0o077)

OLD='Green-M2.24-Mac-arm64'
TITLE='Green-M3.0-Preview-1-Mac-arm64'
SOURCE='e7f54b083bbcec22cb72c4b08023ab74d73b02c5302e8464e4c4b76571b4e197'
PREVIOUS='3259323469f84ba1d1bc825e5d2e74cf41412e73b027835e6e72e99ed468a96a'
HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def canon(d):return json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def read(p):return json.loads(p.read_bytes())
def put(p,b,mode=0o644):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    p.write_bytes(b)
    p.chmod(mode)
def save(p,v):put(p,canon(v)+b'\n')
def clean(n):
    assert all(p and p not in ('.','..','.git','__pycache__','.venv-pilot','.DS_Store') for p in n.split('/'))
    assert n.isascii() and n.isprintable() and not set(n)&set(':\\')
    assert not n.lower().endswith(('.pem','.pyc','.db','.key','.p12','.sqlite','.log'))
    return n.casefold()
def index(folder):
    paths={}
    seen=set()
    for p in sorted(folder.rglob('*')):
        n=p.relative_to(folder).as_posix()
        k=clean(n)
        assert k not in seen and not p.is_symlink()
        seen.add(k)
        if p.is_dir():continue
        assert p.is_file() and p.stat().st_nlink==1
        mode=stat.S_IMODE(p.stat().st_mode)
        assert mode in (0o600,0o644,0o700,0o755)
        paths[n]=[digest(p),mode]
    return paths
def inventory(folder):
    return ''.join(f'{v[0]}\t{v[1]:04o}\t{(folder/n).stat().st_size}\t{n}\n' for n,v in index(folder).items()).encode()
def checked_zip(path,title,destination=None):
    paths={}
    seen=set()
    with zipfile.ZipFile(path) as z:
        assert 0<len(z.filelist)<5000 and sum(e.file_size for e in z.filelist)<512*1024**2
        for item in z.infolist():
            assert item.filename.startswith(title+'/') and item.filename==item.orig_filename
            n=item.filename[len(title)+1:]
            k=clean(n)
            assert k not in seen
            seen.add(k)
            v=item.external_attr>>16
            mode=stat.S_IMODE(v)
            assert item.create_system==3 and stat.S_ISREG(v) and mode in (0o600,0o644,0o700,0o755)
            data=z.read(item)
            paths[n]=[sha(data),mode]
            if destination:put(destination/n,data,mode)
    return paths
def replace_manager(text,identity):
    # Preserve the existing M2.24 lock, selected-build and immutable journal checks.
    a=text.index('OLD=')
    b=text.index('def need',a)
    text=text[:a]+f"OLD='{PREVIOUS}'\nNEW='{identity}'\n"+text[b:]
    for old,new in [('.en1','.green224'),('.green24','.green30'),
            ("matches(old,seal['old'])","matches(old,seal['old'])\n            if not previous.exists():\n                need(digest(base/'CONTROL_REVIEW.json')==seal['old_control'],'predecessor control mismatch')"),
            ("if sibling.exists() and not (base/'seal.json').exists():","if sibling.exists():"),
            ("if op=='rollback':","if op=='rollback':\n                need(previous.is_dir() or next_code.is_dir(),'no predecessor available')"),
            ("print('Green Mac arm64 source verified',NEW)","print('Green M3.0 Preview 1 Mac arm64 source verified',NEW)")]:
        assert old in text
        text=text.replace(old,new)
    compile(text,'manage.py','exec')
    return text.encode()
def prepare(source,overlay,dest):
    assert digest(source)==SOURCE and overlay.is_dir()
    dest.mkdir(mode=0o700,parents=True)
    stage=dest/'stage'
    original=checked_zip(source,OLD,stage)
    assert original==index(stage)
    base=stage/'Mac_client'
    code=base/'candidate'
    manifest=read(code/'BUILD.json')
    old=read(stage/'seal.json')
    pins=manifest['pins']
    assert index(code)==old['new'] and index(stage/'linux-drs')==old['directory']
    assert len(pins)==638 and read(code/'REVIEW.json')['source_inputs']==pins
    assert digest(base/'CONTROL_REVIEW.json')==old['control'] and digest(code/'BUILD.json')==PREVIOUS
    assert all(digest(code/n)==h for n,h in pins.items())
    delta={}
    for rel,(h,m) in index(overlay).items():
        assert re.fullmatch(r'(?:(?:app|config)/[A-Za-z0-9_]+\.py|support/browser/[A-Za-z0-9_.-]+\.(?:css|html|js))',rel),rel
        data=(overlay/rel).read_bytes()
        prior=pins.get(rel)
        assert prior!=h and sha(data)==h and ('Mac_client/candidate/'+rel in original)==(prior is not None),rel
        assert not re.search('[\u0400-\u052f]',data.decode('utf-8'))
        assert b'-----BEGIN PRIVATE KEY' not in data and not re.search(rb'/Users/[^/\s]+/',data)
        if rel.endswith('.py'):compile(data,rel,'exec')
        delta[rel]=dict(before=prior,after=h)
        put(code/rel,data,original.get('Mac_client/candidate/'+rel,[None,0o644])[1])
        pins[rel]=h
    assert 'app/math8.py' in delta and 'app/math8_market.py' in delta and 'app/home_services.py' in delta
    assert any(n.startswith('support/browser/') for n in delta)
    put(code/'BUILD.json',canon(manifest))
    identity=digest(code/'BUILD.json')
    put(dest/'BUILD.json',(code/'BUILD.json').read_bytes())
    for p in (code/'REVIEW.json',base/'CONTROL_REVIEW.json',stage/'seal.json'):
        p.unlink()  # Remove stale decisions only in a new, throwaway staging directory.
    put(stage/'manage.py',replace_manager((stage/'manage.py').read_text(),identity))
    guide=(HERE/'GUIDE.md').read_text().replace('@@BUILD@@',identity)
    put(stage/'README.md',guide.encode())
    put(dest/'files.tsv',inventory(stage))

    return stage,identity

def verify():
    assert len(sys.argv) in (2,3), 'Supply the original M2.24 ZIP and optionally the exact Preview ZIP'
    old=Path(sys.argv[1]).resolve(strict=True)
    assert digest(old)==SOURCE
    with tempfile.TemporaryDirectory(prefix='green-source-check-') as folder:
        t=Path(folder)
        base=t/'stock'
        checked_zip(old,OLD,base)
        source=HERE/'inputs/math3-09-rc2/compose.py'
        overlay=t/'overlay'
        info=subprocess.check_output([sys.executable,'-ISB',source,base/'Mac_client/candidate',overlay])
        assert info==(HERE/'overlay.json').read_bytes()
        p,identity=prepare(old,overlay,t/'check')
        assert identity=='916fb08f50a0c31be42329a2664e9dfb2547c71a0992af4480b4884656adc4ab'
        assert sha(inventory(p))=='5199f4a3411a68bde9a247eb17a0477ac369c7462bfccd5563df301aa6ec7d0a'
        assert len(index(p))==1345 and len(json.loads(info))==21
        print('SOURCE_STAGE_OK 1345 paths, 21 overlays, BUILD',identity)
        if len(sys.argv)==3:
            supplied=Path(sys.argv[2]).resolve(strict=True)
            assert digest(supplied)=='0b38228d031d94ec0f86807d74b2407a0c319664b9508b4a7b63a9c6bf64cafa'
            issued=checked_zip(supplied,TITLE)
            staged=index(p)
            assert set(issued)-set(staged)=={'Mac_client/CONTROL_REVIEW.json','Mac_client/candidate/REVIEW.json','seal.json'}
            assert all(issued[name]==row for name,row in staged.items())
            print('PREVIEW_COMPARISON_OK all staged bytes and modes agree')
if __name__=='__main__':verify()
