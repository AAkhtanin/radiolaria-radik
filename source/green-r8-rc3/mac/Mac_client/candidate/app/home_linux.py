"""Debian arm64 adaptation for the two public-listing Root decisions."""
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from config import pilot_genesis as g

PINS={'guest.py':'d386dd1db1ef8889602dedb7ade6a50d2d77b27d039b71e95ef8c1d90db61802',
      'delivery_sandbox.py':'c0894305a5ccd88a2edee97b963a510110e32e2ccdfc10051388fddf46011886',
      'linux-wheels.txt':'d0393ad066e8f35306076aa31d9ff69dc7728e22b37d978d7477352a68bcfefb'}

def platform_input(name):
    path=Path('/inputs')/name
    body=path.read_bytes()
    g.require(path.resolve()==path and hashlib.sha256(body).hexdigest()==PINS[name],'linux_domain_platform')
    return path,body

def module(name):
    path,body=platform_input(name)
    scope=dict(__file__=str(path),__name__='domain_'+path.stem)
    exec(compile(body,str(path),'exec',dont_inherit=True),scope)
    return SimpleNamespace(**scope)

def enter(build,project):
    """Apply the existing Linux kernel boundary before reading the Root message."""
    root=Path('/state')
    bundle=root/'Radik Online Pizzeria/Mac_client'
    scratch=Path.cwd()
    g.require(build.code_root==bundle/'candidate' and project==bundle/'Green Station data'
              and scratch.parent==project and scratch.name.startswith('home-domain-root-')
              and not any(scratch.iterdir()),'linux_domain_layout')
    runtime=module('guest.py')
    runtime.verify_runtime()
    platform_input('linux-wheels.txt')
    g.require((root/'wheel-environment/lib/python3.14/site-packages').is_dir(),'linux_domain_wheels')
    runtime.verify_wheels({'raw':lambda name:g.read(build.code_root,name)},build,root)
    boundary=module('delivery_sandbox.py')
    files=['pilot_setup_intent.json','state/pilot_genesis.json','state/pilot_genesis_committed.json',
           'state/pilot_owner_policy.json','state/pilot_installation_index.json']
    views=[build.code_root,root/'wheel-environment',Path('/usr/local'),Path('/usr/lib')]
    if (project/'review/pilot_installation').is_dir():views.append(project/'review/pilot_installation')
    rules=[(path,boundary.READ_DIR|boundary.READ_FILE) for path in views]
    rules.extend((project/n,boundary.READ_FILE) for n in files if (project/n).is_file())
    rules.extend([(scratch,boundary.REQUEST),(project,boundary.READ_DIR)])
    fds=sorted(int(f.name) for f in Path('/proc/self/fd').iterdir() if f.exists())
    g.require(fds==[0,1,2],'linux_domain_fds')
    abi=boundary.restrict(rules,runtime.sha)
    proof=boundary.probe_request(scratch,abi)
    return dict(proof,inherited_fds=fds,entry='home_domain_root',build=build.identity)

