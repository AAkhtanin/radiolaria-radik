"""Refuse a different container even when it shares the service name."""
import json
from pathlib import Path
import re
import subprocess
import sys

def expect(ok):
    if not ok:
        raise SystemExit("Green instance does not match")

base = Path('/opt/radik-green-rc2')
expect(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
pin = (base/'inputs.sha256').read_text().strip()
expect(re.fullmatch('[a-f0-9]{64}',pin))
command = ['/usr/bin/docker','--host','unix:///var/run/docker.sock','inspect','--type','container','radik-green-rc2']
instance, = json.loads(subprocess.check_output(command,stdin=subprocess.DEVNULL))
c = instance['Config']
host = instance['HostConfig']
expect(instance['State']['Running'] and re.fullmatch('[a-f0-9]{64}',instance['Id']))
expect(c['Image']=='python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56')
expect(instance['Path']=='/usr/local/bin/python3.14' and instance['Args']==['-ISB','/inputs/serve.py',pin])
expect(c['User']=='10001:10001' and not host['Privileged'] and host['ReadonlyRootfs'])
expect(host['CapDrop']==['ALL'] and not host['CapAdd'] and not host['Devices'])
expect(host['SecurityOpt'] in (['no-new-privileges'], ['no-new-privileges=true']))
expect(set(instance['NetworkSettings']['Networks'])=={'bridge'})
image, = json.loads(subprocess.check_output(command[:-2]+['image',c['Image']],stdin=subprocess.DEVNULL))
expect(instance['Image']==image['Id'] and image['Architecture']=='arm64' and image['Os']=='linux')
expect(sorted(c['Env'])==sorted(image['Config']['Env']+['HOME=/tmp','TMPDIR=/tmp']))
expect(not host['VolumesFrom'] and not host['Binds'] and not host.get('DeviceRequests'))
expect(not host['PidMode'] and host['IpcMode']=='private' and not host['UTSMode'])
expect(not host['PortBindings'] and not host['PublishAllPorts'] and host['NetworkMode']=='bridge')
expect(host['Tmpfs']=={'/tmp':'rw,exec,nosuid,nodev,mode=1777'})
expect(len(instance['Mounts'])==2)
for target,rw in (('inputs',False),('state',True)):
    path = base/target
    expect(path.resolve(strict=True)==path)
    mount, = [m for m in instance['Mounts'] if m['Destination']=='/'+target]
    expect(mount['Type']=='bind' and mount['RW'] is rw and mount['Source']==str(path))
print(instance['Id'])
