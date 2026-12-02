"""Add forbidden read roots during a clean-extraction acceptance run."""
import errno
import json
import os
from pathlib import Path
import socket
import sys


def read_roots():
    roots=json.loads(os.environ.get('RADIK_PORTABLE_ACCEPTANCE_DENY','[]'))
    if (type(roots) is not list or len(roots)>16 or
        any(type(p) is not str or not Path(p).is_absolute() or Path(p)==Path('/') or
            Path(p).resolve()!=Path(p) for p in roots)):
        raise ValueError('portable_acceptance_roots')
    return tuple(map(Path,roots))


def rules():
    return ''.join('(deny file-read* (subpath '+json.dumps(str(p))+'))\n' for p in read_roots())


def install():
    roots=read_roots()
    if not roots:return
    def audit(event,args):
        if event in ('open','os.listdir','os.scandir') and isinstance(args[0],(str,bytes)):
            path=Path(os.fsdecode(args[0])).resolve()
            if any(path.is_relative_to(p) for p in roots):
                raise PermissionError(errno.EACCES,'portable_acceptance_read_scope')
        if event in ('socket.connect','socket.bind','socket.sendto'):
            if type(args[1]) is not tuple or args[1][0] not in ('127.0.0.1','::1'):
                raise PermissionError(errno.EACCES,'portable_acceptance_network_scope')
        if event in ('socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr'):
            if args[0] not in ('127.0.0.1','::1'):
                raise PermissionError(errno.EACCES,'portable_acceptance_DNS_scope')
    sys.addaudithook(audit)
    for p in roots:
        try:
            fd=os.open(p,os.O_RDONLY)
        except PermissionError as error:
            if error.strerror=='portable_acceptance_read_scope':
                continue
            raise
        os.close(fd)
        raise RuntimeError('portable_acceptance_read_probe')
    with socket.socket() as probe:
        try:
            probe.connect(('192.0.2.1',443))
        except PermissionError as error:
            if error.strerror!='portable_acceptance_network_scope':
                raise
        else:raise RuntimeError('portable_acceptance_network_probe')
    print('Portable acceptance boundary active: source and account reads denied, loopback only.',flush=True)
