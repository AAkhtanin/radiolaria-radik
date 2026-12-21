"""Private Debian arm64 Green M2.24. Offline installer and operator entry."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
IMAGE='python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56'
PYTHON='/usr/local/bin/python3.14'
OLD='17e954bd9b92878fbc74113df4a10952c850d40799dac7c5da861c91dc190909'
NEW='b3e90910956d918bd0b03dabef11ca8b495c6f47d9b8d41fed6da7080bb30f32'
UID='10001:10001'
LABEL='green.private.m224'
VOLUME=r'green224[a-f0-9]{24}'
HEX=r'[a-f0-9]{64}'
BASE=['--pull=never','--platform=linux/arm64','--network=none','--ipc=private','--read-only',
      '--cap-drop=ALL','--security-opt=no-new-privileges','--env=HOME=/tmp','--env=TMPDIR=/tmp']
INIT="import os,sys;sys.exit(2) if os.listdir('/state') else None;os.chmod('/state',0o700);os.chown('/state',10001,10001)"
def need(ok,name):
    if not ok:
        raise ValueError(name)
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def files(root):
    need(root.resolve(strict=True)==root and root.is_dir(),'absolute_release')
    result={}
    for f in sorted(root.rglob('*')):
        need(not f.is_symlink() and (f.is_dir() or f.is_file()) and not f.stat().st_mode&0o022,'unsafe_payload')
        if f.is_file():
            need(f.stat().st_nlink==1,'unsafe_payload_link')
            result[str(f.relative_to(root))]=sha(f)
    return result

def package(root=HERE):
    need(files(root)==dict(json.loads((root/'release.json').read_bytes()),**{'release.json':sha(root/'release.json')}),'release_changed')
    inputs=root/'inputs'
    pin=sha(inputs/'pins.json')
    need(files(inputs)==dict(json.loads((inputs/'pins.json').read_bytes()),**{'pins.json':pin}),'inventory_changed')
    return pin

def run(*args,ok=True):
    home=Path.home()
    if sys.platform=='darwin':
        binary=Path('/Applications/Docker.app/Contents/Resources/bin/docker')
        sock=home/'.docker/run/docker.sock'
    else:
        binary=Path('/usr/bin/docker')
        sock=Path('/var/run/docker.sock')
    need(sock.is_socket() and binary.is_file(),'local_docker_required')
    with tempfile.TemporaryDirectory() as temp:
        result=subprocess.run([str(binary),'--config',temp,'--host','unix://'+str(sock),*args],
            stdin=subprocess.DEVNULL,capture_output=True,env=dict(HOME=temp,PATH='/usr/bin:/bin'),timeout=120)
    if ok:
        need(result.returncode==0,'local_engine_'+args[0]+'_'+str(result.returncode))
        return result.stdout.decode().strip()
    return result

def root(name):
    need(re.fullmatch(VOLUME,name),'volume_name')
    need(run('volume','inspect','--format','{{.Driver}} {{index .Labels "purpose"}}',name)=='local '+LABEL,
         'private_volume_required')
    return 'type=volume,src='+name+',dst=/state'
def create():
    name='green224'+secrets.token_hex(12)
    need(run('volume','create','--driver','local','--label','purpose='+LABEL,name)==name,'new_volume')
    run('run','--rm',*BASE,'--cap-add=CHOWN','--mount',root(name),IMAGE,PYTHON,'-ISB','-c',INIT)
    return name
def instance(cid):
    need(re.fullmatch(HEX,cid),'container_id')
    line=run('inspect','--format','{{.Id}} {{index .Config.Labels "purpose"}} {{.Config.Image}} {{.HostConfig.NetworkMode}} {{.Config.User}} {{.HostConfig.ReadonlyRootfs}} {{.State.Running}}',cid)
    need(line==f'{cid} {LABEL} {IMAGE} none {UID} true true','isolated_instance')
    return cid
def launch(name,folder,pin,verb='serve',*params):
    need(sha(folder/'pins.json')==pin and ',' not in str(folder),'bound_source')
    need(verb in ('serve','upgrade','audit'),'operation')
    cid=verb=='serve'
    file={'serve':'serve.py','upgrade':'upgrade.py','audit':'audit.py'}[verb]
    command=['run','-d' if cid else '--rm',*BASE,'--user',UID,'--label','purpose='+LABEL,
        '--tmpfs','/tmp:rw,exec,nosuid,nodev,mode=1777','--mount','type=bind,src='+str(folder)+',dst=/inputs,readonly',
        '--mount',root(name)+(',readonly' if verb=='audit' else ''),
        IMAGE,PYTHON,'-ISB','/inputs/'+file,pin,*params]
    result=run(*command)
    if cid:need(re.fullmatch(HEX,result),'container_id')
    return result

def visit(cid,signer,words):
    need(re.fullmatch(HEX,signer) and 1<=len(words.encode())<=256,'visitor_scope')
    return run('exec','--user',UID,instance(cid),PYTHON,'-ISB','/inputs/visit.py',package(),signer,words)
def stop(cid):
    need(run('stop','--timeout','30',instance(cid))==cid,'operator_stop')
def main(op,*args):
    pin=package()
    if op=='check' and not args:
        print('Green M2.24 inputs',pin,'build',NEW)
    elif op=='init' and not args:
        print(create())
    elif op=='start' and len(args)==1:
        print(launch(args[0],HERE/'inputs',pin))
    elif op=='upgrade' and len(args)==1:
        approval=input('Review the current state. Enter APPROVE BUILD '+NEW+' to change only the code: ')
        need(approval=='APPROVE BUILD '+NEW,'explicit_build_approval')
        print(launch(args[0],HERE/'inputs',pin,'upgrade',approval))
    elif op=='audit' and len(args)==1:
        print(launch(args[0],HERE/'inputs',pin,'audit'))
    elif op=='status' and len(args)==1:
        cid=instance(args[0])
        records=[json.loads(row) for row in run('logs',cid).splitlines()]
        for e in records:
            if e['event'] in ('ready','installed','listed','closed','withdrawn'):
                print(json.dumps({k:v for k,v in e.items() if k in ('ns','event','server','directory','signer','build','until','configured','listing')}))
    elif op=='visit' and len(args)==3:
        print(visit(*args))
    elif op=='stop' and len(args)==1:
        stop(args[0])
    else:
        raise SystemExit('check | init | start VOLUME | upgrade VOLUME | audit VOLUME | status CID | visit CID SELLER TERMS | stop CID')
if __name__=='__main__':
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and __debug__,'use_python3_-ISB')
    main(*sys.argv[1:])
