"""Independently admitted read-only route to the first real AUTH boundary.

This is an isolated engineering check. It never consumes the future owner
reservation, creates a normal operation, or activates production state.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import signal

PROJECT = Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE = PROJECT/'review/stage08_full_minimal_stand_passage/candidate_checkout'
REVIEWER = '/root/hop7_reviewer'


def require(value, code):
    if not value:raise ValueError(code)


def checked(path, sha256, size=None):
    path=Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path and not path.is_symlink(),
        'stage08_preflight_path')
    with path.open('rb') as stream:
        info=os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=64*1024*1024,
            'stage08_preflight_file_bound')
        raw=stream.read(info.st_size+1)
    require(len(raw)==info.st_size and (size is None or len(raw)==size)
        and hashlib.sha256(raw).hexdigest()==sha256,'stage08_preflight_bytes_changed')
    return raw


def checked_alias(entry):
    """Admit only this reviewed spelling of one exact canonical public file."""
    require(type(entry) is dict and set(entry)=={'path','target_ref'},
        'stage08_preflight_alias_shape')
    alias=Path(entry['path']);reference=entry['target_ref'];target=Path(reference['path'])
    require(alias.is_absolute() and target.is_absolute()
        and str(alias)==entry['path'] and '..' not in alias.parts
        and alias.resolve(strict=True)==target,'stage08_preflight_alias_target')
    expected=checked(target,reference['sha256'],reference['size_bytes'])
    with alias.open('rb') as stream:
        before=os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
            and before.st_size==len(expected),'stage08_preflight_alias_file')
        data=stream.read(before.st_size+1);after=os.fstat(stream.fileno())
    identity=lambda item:(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
        item.st_size,item.st_mtime_ns,item.st_ctime_ns)
    require(data==expected and identity(before)==identity(after)==identity(target.stat())
        and alias.resolve(strict=True)==target,'stage08_preflight_alias_changed')
    return str(alias),str(target)


def fence(read_paths, directories, output, read_aliases=None):
    reads={str(Path(p)) for p in read_paths}
    dirs={str(Path(p)) for p in directories}
    aliases=dict(read_aliases or {})
    output=Path(output)
    def own(value):
        if not isinstance(value,(str,bytes,os.PathLike)):return False
        return Path(os.fsdecode(value)).resolve().is_relative_to(output)
    def audit(event,args):
        if event=='open':
            name,mode,flags=args
            if type(name)is int:
                if name in (0,1,2):return
                require(stat.S_ISREG(os.fstat(name).st_mode),'stage08_preflight_unknown_descriptor')
                name=fcntl.fcntl(name,50,b'\0'*1024).split(b'\0',1)[0]
            absolute=str(Path(os.fsdecode(name)).absolute())
            writing=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if absolute in aliases:
                require(not writing and Path(absolute).resolve(strict=True)==Path(aliases[absolute]),
                    'stage08_preflight_alias_changed')
            require(own(absolute) or not writing and absolute in reads,'stage08_preflight_open_refused')
        elif event in ('os.listdir','os.scandir'):
            name=args[0]
            require(type(name)is not int and (str(Path(os.fsdecode(name)).absolute())in dirs or own(name)),
                'stage08_preflight_directory_refused')
        elif event in ('os.mkdir','os.remove','os.rmdir','os.chmod','os.utime','os.truncate'):
            require(own(args[0]),'stage08_preflight_mutation_refused')
        elif event in ('os.rename','os.link','os.symlink'):
            require(own(args[0]) and own(args[1]) and event=='os.rename','stage08_preflight_mutation_refused')
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('stage08_preflight_external_process_or_network_refused')
        elif event=='ctypes.dlopen' and args[0] is not None:
            require(str(Path(os.fsdecode(args[0])).absolute()) in reads,'stage08_preflight_library_refused')
    sys.addaudithook(audit)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--grant',required=True)
    parser.add_argument('--sha256',required=True)
    args=parser.parse_args()
    require(sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
        'stage08_preflight_interpreter_flags')
    grant_path=PROJECT/args.grant
    require(grant_path.is_relative_to(PROJECT/'review/stage08_full_minimal_stand_passage'),
        'stage08_preflight_grant_path')
    raw=checked(grant_path,args.sha256)
    grant=json.loads(raw)
    require(grant.get('reviewer')==REVIEWER and grant.get('author')!=REVIEWER
        and grant.get('status')=='SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_ROUTE_CHECK'
        and grant.get('AUTH_model_Work_E_SAVE_allowed')is False,
        'stage08_preflight_independent_grant')
    require(type(grant.get('max_wall_seconds')) is int and 0 < grant['max_wall_seconds'] <= 300,
        'stage08_preflight_wall_limit')
    def timed_out(_signum,_frame):
        raise TimeoutError('stage08_preflight_wall_limit')
    signal.signal(signal.SIGALRM,timed_out)
    signal.setitimer(signal.ITIMER_REAL,grant['max_wall_seconds'])
    reads={str(grant_path)}
    for name,pin in grant['pins'].items():
        checked(PROJECT/name,pin);reads.add(str(PROJECT/name))
    for reference in grant['read_refs']:
        name=Path(reference['path'])
        name=name if name.is_absolute() else PROJECT/name
        checked(name,reference['sha256'],reference['size_bytes']);reads.add(str(name))
    aliases={}
    require(type(grant.get('read_aliases',[])) is list and len(grant.get('read_aliases',[]))<=64,
        'stage08_preflight_alias_count')
    for entry in grant.get('read_aliases',[]):
        alias,target=checked_alias(entry)
        require(alias not in aliases,'stage08_preflight_alias_duplicate')
        aliases[alias]=target
        # Do not whitelist other spellings or every path resolving to target.
        reads.add(alias)
    output=PROJECT/grant['evidence_directory']
    require(output.is_relative_to(PROJECT/'review/stage08_full_minimal_stand_passage/isolated')
        and not output.exists(),'stage08_preflight_output_scope')
    sys.pycache_prefix=str(output/'bytecode_absent')
    directories=set(grant['directory_paths'])
    directories.update(str(p.parent) for p in map(Path,reads))
    fence(reads,directories,output,aliases)
    sys.path.insert(0,str(CANDIDATE))
    sys.path.insert(1,str(PROJECT/'.venv-plan/lib/python3.14/site-packages'))
    from config.stage08_profile import prepare_source
    context,_grant=prepare_source(dict(path=args.grant,sha256=args.sha256,size_bytes=len(raw)))
    from app.stage08_entry import run
    try:
        return run(context)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':
    raise SystemExit(main())
