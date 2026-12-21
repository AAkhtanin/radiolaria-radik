"""Offline Green edition switch. Payloads move. Installed roots never move."""
from pathlib import Path
import fcntl, hashlib, json, os, shutil, sqlite3, subprocess, sys, stat, contextlib

OLD='46bf2ded8f94d357b0b78dd5ac67d662addac3763bc7b437b70d1b95b608f78d'
NEW='3259323469f84ba1d1bc825e5d2e74cf41412e73b027835e6e72e99ed468a96a'
def need(value,reason):
    if not value:raise SystemExit('Stopped: '+reason)
def safe(p):
    need(p.resolve(strict=True)==p and p.stat().st_uid==os.getuid() and not p.stat().st_mode&0o022,'unsafe local path: '+p.name)
    return p
def read(p):
    need(stat.S_ISREG(safe(p).stat().st_mode) and p.stat().st_nlink==1,'not a private regular file')
    return p.read_bytes()
def load(p):return json.loads(read(p))
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(read(p))
def matches(base,files):
    safe(base)
    for name,(pin,mode) in files.items():
        p=base/name
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and digest(p)==pin and p.stat().st_mode&511==mode,'file mismatch: '+name)
def write(target,body,mode=0o600):
    need(not target.is_symlink(),'link in code destination')
    temp=target.with_name('.partial-'+target.name)
    if temp.exists():
        read(temp)
        temp.unlink()
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as out:
        out.write(body)
        os.fchmod(fd,mode)
        out.flush()
        os.fsync(fd)
    os.replace(temp,target)
def fill(source,target,files):
    target.mkdir(mode=0o700,exist_ok=True)
    safe(target)
    for name,(pin,mode) in files.items():
        p=target/name
        parent=target
        for part in Path(name).parts[:-1]:
            parent=parent/part
            if not parent.exists():parent.mkdir(mode=0o700)
            safe(parent)
        if p.exists() and digest(p)==pin and p.stat().st_mode&511==mode:continue
        body=read(source/name)
        need(sha(body)==pin,'source changed')
        write(p,body,mode)
    matches(target,files)
def selection(data):
    safe(data)
    info=data.stat()
    intent=load(data/'pilot_setup_intent.json')
    need(intent['root_anchor']==dict(device=info.st_dev,inode=info.st_ino,uid=info.st_uid),'station root moved')
    state=data/'state'
    original=state/'pilot_genesis.json'
    index=load(state/'pilot_installation_index.json')
    need(not (state/'pilot_installation_index.json.pending').exists(),'unfinished station journal')
    need(index['genesis_ref']['sha256']==digest(original),'genesis mismatch')
    chosen=index['initial_build']
    for ref in index['decisions']:
        rel=Path(ref['path'])
        need(not rel.is_absolute() and '..' not in rel.parts and rel.parts[:3]==('review','pilot_installation','decisions'),'decision path')
        need(digest(data/rel)==ref['sha256'],'decision changed')
        chosen=load(data/rel)['build']
    return chosen
def quiet(data):
    ledger=load(data/'state/console_model_turns.json')
    tasks=load(data/'workspace/owner_documents/state/dynamic_tasks.json')
    need(ledger['active_attempt_id'] is None and tasks['active_task_id'] is None and
         not (data/'state/normal_session_active.json').exists(),'active or unknown operation')
def journal(base):
    folder=safe(base/'Online Pizzeria data/Personal Green')
    p=safe(folder/'home.sqlite')
    need(not any(folder.glob('home.sqlite-*')),'database busy or recovery required')
    with contextlib.closing(sqlite3.connect(p.as_uri()+'?immutable=1',uri=True)) as con:
        con.execute('PRAGMA trusted_schema=OFF')
        need(con.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'invalid Home database')
        for table,columns in [('domain_reservations','operation held receipt'),('domain_admissions','id receipt'),('domain_preview','id package source exam')]:
            need(set(columns.split())<={v[1] for v in con.execute('PRAGMA table_info('+table+')')},'unknown Home schema')
        return digest(p)
def guard(base,seal):
    code=base/'candidate'
    data=base/'Green Station data'
    chosen=selection(data)
    need(digest(code/'BUILD.json')==chosen['build_id']==NEW,'incompatible reader. Restore current code. No Home write.')
    need(digest(code/'REVIEW.json')==chosen['review_ref']['sha256'],'review mismatch')
    matches(code,seal['new'])
    matches(base.parent/'linux-drs',seal['directory'])
    need(digest(base/'Home.sh')==seal['launcher'] and digest(base/'CONTROL_REVIEW.json')==seal['control'],'launcher mismatch')
def main():
    os.umask(0o077)
    op=sys.argv[1]
    if op=='guard':
        root=Path(__file__).absolute().parent
        guard(safe(root),load(root/'seal.json'))
        return
    kit=safe(Path(__file__).absolute().parent)
    seal=load(kit/'seal.json')
    source=kit/'Mac_client'
    matches(source/'candidate',seal['new'])
    matches(kit/'linux-drs',seal['directory'])
    need(digest(source/'Open Green.command')==seal['launcher'] and digest(source/'CONTROL_REVIEW.json')==seal['control'],'kit launcher')
    if op=='verify':
        print('Green Mac arm64 source verified',NEW)
        return
    need(op in ('stage','upgrade','rollback','restore','history'),'unknown command')
    where=sys.argv[2] if len(sys.argv)>2 else input('Path to the installed Mac_client directory: ').strip()
    base=safe(Path(where).expanduser().absolute())
    need(base.name=='Mac_client' and base!=source and not base.is_relative_to(kit) and not kit.is_relative_to(base.parent),'use a separate installer folder')
    data=base/'Green Station data'
    with safe(base/'Green Station data.service.lock').open('rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        selected=selection(data)
        quiet(data)
        before=journal(base)
        code=base/'candidate'
        previous=base/'.en1'
        next_code=base/'.green24'
        if op in ('stage','upgrade'):
            if selected['build_id']==NEW:
                guard(base,seal)
                write(base/'Open Green.command',read(source/'Open Green.command'),0o755)
                print('Existing approval retained.')
                return
            need(selected['build_id']==OLD,'unrecognized predecessor')
            old=previous if previous.exists() else code
            matches(old,seal['old'])
            need(digest(old/'REVIEW.json')==selected['review_ref']['sha256'],'previous approval mismatch')
            if not previous.exists():
                need(digest(base/'Open Green.command') in (seal['launcher'],digest(kit/'Managed.command')),'unexpected previous launcher')
            if not previous.exists() or not code.exists():
                fill(source/'candidate',next_code,seal['new'])
            sibling=base.parent/'linux-drs'
            if sibling.exists() and not (base/'seal.json').exists():matches(sibling,seal['directory'])
            write(base/'seal.json',read(kit/'seal.json'))
            fill(kit/'linux-drs',sibling,seal['directory'])
            write(base/'Green Managed.py',read(kit/'manage.py'))
            write(base/'Home.sh',read(source/'Open Green.command'),0o755)
            write(base/'Open Green.command',read(kit/'Managed.command'),0o755)
            if not previous.exists():
                write(base/'.en1-control',read(base/'CONTROL_REVIEW.json'))
                code.rename(previous)
            if not code.exists():next_code.rename(code)
            matches(code,seal['new'])
            write(base/'CONTROL_REVIEW.json',read(source/'CONTROL_REVIEW.json'),0o644)
            if op=='stage':
                print('Staged. Home disabled until build approval. Run upgrade to resume.')
                return
            need(journal(base)==before,'concurrent modification')
            print('Existing identity and accounting stay in place. This changes the local reader only.',flush=True)
            subprocess.run([str(code/'INSTALL'),'--data-root',str(data)],check=True,cwd=base)
            guard(base,seal)
        else:
            need(selected['build_id']==NEW,'complete the update first')
            if op=='rollback':
                matches(previous if previous.exists() else code,seal['old'])
                if not next_code.exists():
                    guard(base,seal)
                    write(base/'Open Green.command',read(kit/'Managed.command'),0o755)
                    code.rename(next_code)
                if not code.exists():previous.rename(code)
                matches(code,seal['old'])
                write(base/'CONTROL_REVIEW.json',read(base/'.en1-control'),0o644)
                print('Previous program installed. Its reader is blocked on the newer station. Restore to continue.')
            elif op=='restore':
                if next_code.exists():
                    matches(next_code,seal['new'])
                    if code.exists():
                        matches(code,seal['old'])
                        code.rename(previous)
                    next_code.rename(code)
                write(base/'CONTROL_REVIEW.json',read(source/'CONTROL_REVIEW.json'),0o644)
                guard(base,seal)
            else:guard(base,seal)
        if op in ('upgrade','restore'):
            write(base/'Open Green.command',read(source/'Open Green.command'),0o755)
        need(journal(base)==before,'Home journal changed during switch')
        print('Preserved Home database',before)
if __name__=='__main__':main()
