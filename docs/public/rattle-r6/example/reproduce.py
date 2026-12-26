"""Candidate R5 two-function Rattle Direct reproducer, Python 3.11+, local sources only."""
from pathlib import Path
import argparse, difflib, hashlib, json, os, re, shutil, subprocess, sys, time

HERE = Path(__file__).resolve().parent
REVISION = '3237c1496bb7566637d2bacf51c67d8c984d4e56'
TREE = '9493ee9075eac51400db09d3dbdb5c37357a0a0f'
SEED = 'f744c7531567c68846780c42ee33c8f347e6a32d3af0247751a2170f151009b0'
TARGET = '1ffc8a9d3c42edc0523a2dd1119cdd9dbd18e386fe09e47763e74bc14a2361b4'
def require(ok, label):
    if not ok: raise ValueError(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def encode(x): return (json.dumps(x, sort_keys=True, separators=(',', ':'))+'\n').encode()
def emit(path, data): path.write_bytes(encode(data))
def inventory(root):
    found = {}
    for p in sorted(root.rglob('*')):
        require(not p.is_symlink(), 'unexpected link')
        if p.is_file():
            with p.open('rb') as f:
                found[p.relative_to(root).as_posix()] = [p.stat().st_size, hashlib.file_digest(f,'sha256').hexdigest()]
    return found
def digest(x): return sha(encode(x))
def put(root, name, payload):
    file = root / name
    file.parent.mkdir(exist_ok=True, parents=True)
    with file.open('xb') as f: f.write(payload)

# Mirrors this revision's generated call table and bazel/hash_library.sh layout.
def table(root):
    # Derive the modules using the checked-in model.lock and x86-model.
    modules={}; children={}
    for line in (root/'logic/linux/table/model.lock').read_text().splitlines():
        checksum,n=line.split('  ')
        if n.startswith('/') or '..' in n:raise ValueError('model name')
        name=n.split('/',3)[3]
        require(not Path(name).is_absolute(), 'model relative name')
        b=(root.parent/'x86-model'/n).read_bytes()
        if b.startswith(b'-- Copyright '):
            parts=b.split(b'\n')
            for i,v in enumerate(parts):
                if v.startswith((b'-- SPDX-License-Identifier: ',b'-- Modified by ')):
                    b=b'\n'.join(parts[i+1:]);break
                if not v.startswith(b'--'):break
        if sha(b)!=checksum:raise ValueError(name)
        modules[name]=re.sub(rb'(?<![A-Za-z0-9_])X86(?:User)?\.(?=[A-Z])',b'RattleCallTable.',b)
        parent=''
        for part in name.removesuffix('.antt').split('/'):
            children.setdefault(parent, {})[part]=None
            parent+=part+'/'
    for parent,parts in children.items():
        if parent.rstrip('/')+'.antt' not in modules:
            modules[parent+'Lib.antt']=''.join('pub mod '+part+'\n' for part in parts).encode()
    if len(modules)!=27:raise ValueError('module count')
    return modules

def stage(repo, work):
    def git(expr):
        return subprocess.check_output(['git','-C',str(repo),'rev-parse',expr],env=dict(os.environ, GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1')).decode().strip()
    require(git('HEAD') == REVISION and git('HEAD^{tree}') == TREE, 'checkout must match pinned commit')
    root = repo/'rattle'
    header = (root/'bazel/BUILD.bazel').read_text().split('name = "linux_logic"')[0]
    entries = re.findall(r'"(//[^"]+)": "(\w+)"', header)
    dirs = dict(re.findall(r'antt_own_library\(\s*name = "(\w+)",\s*folder = "([^"]+)"', (root/'antt/BUILD.bazel').read_text()))
    roots, hashes, count = [], b'', 0
    for target, name in entries:
        path = target[2:] if ':' not in target else 'antt/'+dirs[name]
        prefix = path+'/src' if name != 'RattleCallTable' else 'external/call_table/src'
        require(not Path(prefix).is_absolute() and '..' not in Path(prefix).parts, 'invalid root')
        roots.append(name+'='+prefix)
        folder = root/prefix
        files = table(root) if name=='RattleCallTable' else {p.relative_to(folder).as_posix():p.read_bytes() for p in folder.rglob('*.antt')}
        body = bytearray()
        for rel in sorted(files):
            put(work, prefix+'/'+rel, files[rel])
            body.extend(files[rel])
            body.append(0)
            count += 1
        checksum = sha(len(body).to_bytes(8,'little')+body)
        hashes += (' '.join([name,checksum]+sorted(files))+'\n').encode()
    require(len(roots)==41 and count==1749, 'logic count')
    put(work,'logic.hashes',hashes)
    put(work,'roots.json',json.dumps(roots).encode())
    core = 0
    for sub in ('src','specs','proofs'):
        for p in (root/'library/core'/sub).rglob('*'):
            if p.is_file() and p.suffix in ('.rt','.antt'):
                put(work, p.relative_to(root), p.read_bytes())
                core += 1
    require(core==1363, 'core count')
    return inventory(work)

def arguments(base, phase):
    roots = json.loads((base/'roots.json').read_bytes())
    logic = ['--logic-hashes','logic.hashes']+[item for root in roots for item in ('--logic',root)]
    if phase=='common':
        yield 'logic', ['./rattle','logic','--crate-name','checked_logic','--output','out/logic.checked','--threads','4']+logic
        def core(stage, out):
            return ['./rattle',stage,'--crate-name','core','--library-crates','core','--output','out/'+out,'--threads','4']
        yield 'interface', core('interface','core.rti')+['library/core/src/lib.rt']
        cmd = core('contracts','core.contracts')+logic+['--checked-logic','out/logic.checked','--max-type-depth','2']
        lib = base/'library/core'
        for p in sorted((lib/'specs').rglob('*.antt')):
            cmd+=['--antt',p.relative_to(lib/'specs').as_posix()+'='+p.relative_to(base).as_posix()]
        for p in sorted((lib/'proofs/Impls').rglob('*.antt'))+[lib/'proofs/Impls.antt']:
            cmd+=['--antt','../'+p.relative_to(lib).as_posix()+'='+p.relative_to(base).as_posix()]
        yield 'contracts', cmd+['--untracked','library/core/src/lib.rt']
        return
    for step in ('contracts','theorem','typing'):
        cmd=['./rattle',step,'--crate-name','radik_r5']
        if step=='contracts': cmd+=['--library-crates','core']
        cmd+=['--output','out/radik_r5.'+step,'--threads','4']+logic+['--checked-logic','logic.checked']
        if step!='typing': cmd+=['--interface','core.rti']
        cmd+=['--contracts','core.contracts']
        if step=='theorem': cmd+=['--contracts','out/radik_r5.contracts']
        if step=='typing': cmd+=['out/radik_r5.theorem']
        else:
            folder='specs' if step=='contracts' else 'proofs'
            cmd+=['--antt','Lib.antt=target/'+folder+'/Lib.antt','--untracked','target/src/lib.rt']
        yield step,cmd

def patched(source):
    orig = b'let chosen = (alpha, beta);'
    require(source.count(orig)==1,'patch anchor')
    changed = source.replace(orig,b'let chosen = (beta, alpha);')
    patch = ''.join(difflib.unified_diff(source.decode().splitlines(True), changed.decode().splitlines(True), 'a/src/lib.rt','b/src/lib.rt')).encode()
    require(patch == (HERE/'intentional-error.patch').read_bytes(),'patch bytes')
    return changed

def expected_failure(stderr):
    for part in ("error: `assign` has goals", 'goal returns-clause-attribution, line ', 'assign-ensures-attribution' , 'found 1 error', 'the goal does not follow'):
        require(part.encode() in stderr, 'unrelated compiler failure')
    require(stderr.count(b'error: ')==1, 'unexpected error count')
    require(stderr.count(b'goal returns-clause-')==1,'require sole named return failure')
    require(b'goal returns-clause-aggregate' not in stderr and b'goal returns-clause-remaining' not in stderr,'other goal')

def run(repo, compiler, dest, image):
    require(sys.version_info >= (3,11),'Python >= 3.11')
    require(not dest.exists() and dest.parent.is_dir(),'supply a new directory in an existing parent')
    require(not dest.is_relative_to(repo) and not dest.is_relative_to(HERE),'keep outputs separate')
    with compiler.open('rb') as f: require(f.read(4)==b'\x7fELF','Linux compiler required')
    dest.mkdir(mode=0o700)
    base = dest/'stage'
    inputs = stage(repo,base)
    require(digest(inputs)==SEED, 'unexpected public source bytes')
    require(digest(inventory(HERE/'minimal'))==TARGET, 'minimal source mismatch')
    shutil.copyfile(compiler,base/'rattle')
    (base/'rattle').chmod(0o555)
    (base/'target').mkdir()
    (base/'out').mkdir()
    logs = dest/'logs'
    logs.mkdir()
    compiler_hash = sha((base/'rattle').read_bytes())
    stats = dict(revision=REVISION, tree=TREE, compiler=compiler_hash, inputs=SEED,
                 driver=sha(Path(__file__).read_bytes()), minimal=TARGET, image=image, phases={})
    source = (HERE/'minimal/src/lib.rt').read_bytes()
    alt = patched(source)
    for phase in ('common','A','B','A2'):
        prefix = []
        if phase!='common':
            shutil.copytree(HERE/'minimal',base/'target',dirs_exist_ok=True)
            if phase=='B': (base/'target/src/lib.rt').write_bytes(alt)
        if image:
            require(re.fullmatch(r'sha256:[0-9a-f]{64}',image),'local image ID required')
            # Only the fresh output directory is mounted writable.
            prefix = ['docker','run','--rm','--pull=never','--network=none','--read-only','--memory=6g','--cpus=5',
                      '--cap-drop=ALL','--security-opt=no-new-privileges','--user',str(os.getuid())+':'+str(os.getgid()),
                      '--tmpfs','/tmp:rw,nosuid,nodev,size=256m','-w','/lab','-v',str(base)+':/lab:ro',
                      '-v',str(base/'out')+':/lab/out:rw',image]
        calls = []
        for label, cmd in arguments(base,phase):
            print(phase, label, flush=True)
            products = base/cmd[cmd.index('--output')+1]
            require(not products.exists(),'stale output')
            start = time.monotonic_ns()
            result = subprocess.run(prefix+cmd,cwd=base,stdin=subprocess.DEVNULL,capture_output=True)
            ns = time.monotonic_ns()-start
            name = phase+'-'+label
            (logs/(name+'.stderr')).write_bytes(result.stderr)
            (logs/(name+'.stdout')).write_bytes(result.stdout)
            calls.append(dict(argv=cmd,duration_ns=ns,exit=result.returncode,
                              stderr=sha(result.stderr),stdout=sha(result.stdout)))
            if phase=='B' and label=='theorem':
                require(result.returncode==1,'expected failed B theorem')
                expected_failure(result.stderr)
                break
            require(result.returncode==0 and products.exists(), 'see logs for '+name)
        out = inventory(base/'out')
        stats['phases'][phase]=dict(count=len(out),outputs=digest(out),calls=calls,target=inventory(base/'target'))
        if phase=='common':
            for f in (base/'out').iterdir():
                if not f.name.endswith('.cache'): f.rename(base/f.name)
        (base/'out').rename(dest/phase)
        (base/'out').mkdir()
    require(stats['phases']['A']['target']==stats['phases']['A2']['target'],'restored target')
    require(inventory(dest/'A')==inventory(dest/'A2'),'restored products')
    post = inventory(base)
    require(all(post.get(k)==v for k,v in inputs.items()) and post['rattle'][1]==compiler_hash,'staged sources changed')
    stats['result']='PASS_R5_MINIMAL_A_B_A2'
    emit(logs/'report.json',stats)
    print(stats['result'],flush=True)

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout',type=Path)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('fresh',type=Path)
    parser.add_argument('--docker',metavar='LOCAL_IMAGE_ID')
    args=parser.parse_args()
    run(args.checkout.resolve(), args.compiler.resolve(), args.fresh.resolve(), args.docker)
