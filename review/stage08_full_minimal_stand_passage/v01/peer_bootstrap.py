"""Exact-source native-only producer child; private peer state stays local."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import types

PROJECT=Path('/Users/admin/Projects/RadiolariaRadik')
CANDIDATE=PROJECT/'review/stage08_full_minimal_stand_passage/candidate_checkout'


def require(value,code):
    if not value:raise ValueError(code)


def read(path,sha256,size=None):
    path=Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path and not path.is_symlink(),
        'stage08_peer_source_path')
    with path.open('rb')as stream:
        info=os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=64*1024*1024,
            'stage08_peer_source_bound')
        raw=stream.read(info.st_size+1)
    require(len(raw)==info.st_size and (size is None or len(raw)==size)
        and hashlib.sha256(raw).hexdigest()==sha256,'stage08_peer_source_changed')
    return raw


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--folder',required=True)
    parser.add_argument('--read-fd',required=True,type=int)
    parser.add_argument('--write-fd',required=True,type=int)
    parser.add_argument('--parent-pid',required=True,type=int)
    parser.add_argument('--engineering-grant')
    parser.add_argument('--engineering-grant-sha256')
    parser.add_argument('--regular-admission')
    parser.add_argument('--regular-admission-sha256')
    args=parser.parse_args()
    require(os.getppid()==args.parent_pid and sys.flags.isolated and sys.flags.no_site
        and sys.dont_write_bytecode,'stage08_peer_parent_bootstrap')
    manifest=json.loads(read(PROJECT/args.manifest,args.manifest_sha256))
    engineering = None
    require((args.engineering_grant is None) == (args.engineering_grant_sha256 is None),
        'stage08_peer_engineering_grant_pair')
    if args.engineering_grant is not None:
        engineering=json.loads(read(PROJECT/args.engineering_grant,args.engineering_grant_sha256))
        require(engineering.get('schema')=='radik.stage08.isolated_peer_grant.v01'
            and engineering.get('reviewer')=='/root/step2a_recovery_reviewer'
            and engineering.get('author')!=engineering.get('reviewer')
            and engineering.get('status')=='SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_PEER_CHECK'
            and engineering.get('native_peer_Work_allowed')is True
            and engineering.get('AUTH_model_E_production_SAVE_allowed')is False
            and engineering.get('pins')==manifest['pins']
            and engineering.get('profile_ref',{}).get('path')==args.manifest
            and engineering['profile_ref'].get('sha256')==args.manifest_sha256,
            'stage08_peer_engineering_independent_admission')
    source=manifest['source_review_ref']
    review=json.loads(read(PROJECT/source['path'],source['sha256'],source['size_bytes']))
    require(review.get('reviewer')==('/root/step2a_recovery_reviewer' if engineering is not None else '/root/source52_contract_reviewer')
        and review.get('author')!=review.get('reviewer')
        and (review.get('status')=='STAGE08_SOURCE_READY_FOR_BOUNDED_OWNER_OPERATION'
            or engineering is not None and review.get('status')=='SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_CHECKS')
        and review.get('pins')==manifest['pins'],'stage08_peer_source_admission')
    reads=set()
    for name,pin in manifest['pins'].items():
        read(PROJECT/name,pin);reads.add(str(PROJECT/name))
    regular = None
    require((args.regular_admission is None) == (args.regular_admission_sha256 is None)
        and not (engineering is not None and args.regular_admission is not None),
        'stage08_peer_regular_admission_pair')
    if args.regular_admission is not None:
        helper_path = 'review/stage08_full_minimal_stand_passage/candidate_checkout/config/stage08_regular.py'
        helper = types.ModuleType('stage08_peer_regular_gate')
        helper.__file__ = str(PROJECT/helper_path)
        exec(compile(read(PROJECT/helper_path, manifest['pins'][helper_path]), helper.__file__, 'exec'), helper.__dict__)
        raw_admission = read(PROJECT/args.regular_admission, args.regular_admission_sha256)
        admission_ref = dict(path=args.regular_admission, sha256=args.regular_admission_sha256,
            size_bytes=len(raw_admission))
        admission = json.loads(raw_admission)
        def regular_ref(ref):
            return json.loads(read(PROJECT/ref['path'], ref['sha256'], ref['size_bytes']))
        def regular_bytes(name):
            # The reference hash is independently checked by the regular gate.
            path = PROJECT/name
            require(path.resolve(strict=True) == path and not path.is_symlink(), 'stage08_peer_regular_input_path')
            raw = path.read_bytes()
            require(len(raw) <= 16384, 'stage08_peer_regular_input_bound')
            return raw
        regular = helper.validate(admission, admission_ref, read_ref=regular_ref,
            read_bytes=regular_bytes, now=int(time.time()))
        require(admission['profile_ref']['path'] == args.manifest
            and admission['profile_ref']['sha256'] == args.manifest_sha256, 'stage08_peer_regular_profile')
    inventory_ref=manifest['source_inventory_ref']
    inventory=json.loads(read(PROJECT/inventory_ref['path'],inventory_ref['sha256'],inventory_ref['size_bytes']))
    for item in inventory['files']:
        name=Path(item['path'])
        name=name if name.is_absolute() else PROJECT/name
        read(name,item['sha256'],item['size_bytes']);reads.add(str(name))
    folder=Path(args.folder)
    require(folder.resolve(strict=True)==folder and not folder.is_symlink() and folder.name=='producer',
        'stage08_peer_private_folder')
    if engineering is None:
        expected = (PROJECT/'workspace/stage08_e6eb5722d4734cbebac45e068fc67273/peer/producer'
            if regular is None else PROJECT/regular['workspace']/'peer/producer')
        require(folder == expected,
            'stage08_peer_private_folder')
    else:
        require(str(folder)==engineering['allowed_producer_directory']
            and folder.is_relative_to(PROJECT/'review/stage08_full_minimal_stand_passage/isolated'),
            'stage08_peer_engineering_folder')
    dirs=set(inventory['directory_paths'])
    dirs.update(str(Path(p).parent) for p in reads)
    def own(name):
        return isinstance(name,(str,bytes,os.PathLike)) and Path(os.fsdecode(name)).resolve().is_relative_to(folder)
    def audit(event,values):
        if event=='open':
            name,mode,flags=values
            if type(name)is int:
                if name in (0,1,2,args.read_fd,args.write_fd):return
                require(stat.S_ISREG(os.fstat(name).st_mode),'stage08_peer_unknown_descriptor')
                name=fcntl.fcntl(name,50,b'\0'*1024).split(b'\0',1)[0]
            absolute=str(Path(os.fsdecode(name)).absolute())
            write=bool(flags&(os.O_CREAT|os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_APPEND))
            require(own(name)or not write and absolute in reads,'stage08_peer_file_scope')
        elif event in ('os.listdir','os.scandir'):
            name=values[0]
            require(type(name)is not int and (own(name)or str(Path(os.fsdecode(name)).absolute())in dirs),
                'stage08_peer_directory_scope')
        elif event in ('os.mkdir','os.remove','os.rmdir','os.chmod','os.utime','os.truncate'):
            require(own(values[0]),'stage08_peer_write_scope')
        elif event in ('os.rename','os.link','os.symlink'):
            require(event=='os.rename'and own(values[0])and own(values[1]),'stage08_peer_write_scope')
        elif event.startswith(('socket.','subprocess.'))or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('stage08_peer_external_or_process_refused')
        elif event=='ctypes.dlopen'and values[0]is not None:
            require(str(Path(os.fsdecode(values[0])).absolute())in reads,'stage08_peer_library_scope')
    cache=folder/'bytecode_absent'
    require(not cache.exists() and not cache.is_symlink(),'stage08_peer_cache_must_be_absent')
    sys.pycache_prefix=str(cache)
    sys.addaudithook(audit)
    sys.path.insert(0,str(CANDIDATE))
    sys.path.insert(1,str(PROJECT/manifest['native_root']))
    sys.path.insert(2,str(PROJECT/'.venv-plan/lib/python3.14/site-packages'))
    from app.stage08_peer import child_main
    return child_main(folder=folder,read_fd=args.read_fd,write_fd=args.write_fd,event_sink=None)


if __name__=='__main__':
    raise SystemExit(main())
