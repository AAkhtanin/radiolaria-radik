"""Versioned loopback-only network and existing owned-file boundary."""
import os
from pathlib import Path
import stat
import sys
import socket
from config.menu_cli import ROOT


class Network:
    def __init__(self):self.connects=set()
    def audit(self,event,args):
        if event=='socket.__new__':
            if args[1]!=socket.AF_INET or args[2]!=socket.SOCK_STREAM or args[3] not in (0,socket.IPPROTO_TCP):
                raise PermissionError('tcp_only_ipv4_stream')
        elif event=='socket.bind':
            address=args[1]
            if type(address) is not tuple or len(address)!=2 or address[0]!='127.0.0.1' or address[1]!=0:
                raise PermissionError('tcp_loopback_ephemeral_bind_only')
        elif event=='socket.connect':
            if args[1] not in self.connects:raise PermissionError('tcp_unprovisioned_destination')
        elif event in ('socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.getnameinfo','socket.sendto'):
            raise PermissionError('tcp_no_dns_datagram_or_public_network')
        elif event not in ('socket.gethostname',):
            raise PermissionError('tcp_unadmitted_socket_operation')


def fence(folder,allowed_fds,network):
    """Code/runtime reads, own store and narrowly admitted loopback TCP only."""
    import fcntl
    from config import pilot_genesis as g
    anchored={g._parent.__wrapped__.__code__:'fd',g.read.__code__:'parent',
        g.exclusive.__code__:'parent'}
    roots=(ROOT/'app',ROOT/'config',ROOT/'review',ROOT/'support',ROOT/'.venv-pilot')
    exact={ROOT/'BUILD.json',ROOT/'REVIEW.json',ROOT/'pilot_environment.json',ROOT/'examples',
        ROOT/'examples/flight_cedar.txt',ROOT/'examples/flight_harbor.txt',ROOT/'examples/flight_harbor_v2.txt'}
    # The store is outside the source kit, preventing code-realm access to peers.
    if folder.is_relative_to(ROOT):raise ValueError('menu_store_must_be_outside_code_kit')
    def path(value,caller):
        if type(value) is int:
            if value in allowed_fds:return None
            value=fcntl.fcntl(value,50,b'\0'*1024).split(b'\0',1)[0].decode()
        target=Path(os.fsdecode(value))
        if not target.is_absolute() and caller.f_code in anchored:
            descriptor=caller.f_locals.get(anchored[caller.f_code])
            if type(descriptor) is not int or not stat.S_ISDIR(os.fstat(descriptor).st_mode):
                raise PermissionError('menu_anchored_parent')
            parent=fcntl.fcntl(descriptor,50,b'\0'*1024).split(b'\0',1)[0].decode()
            target=Path(parent)/target
        return target.absolute()
    def audit(event,args):
        if event.startswith('socket.'):
            network.audit(event,args);return
        if event in ('subprocess.Popen','os.system','os.fork','os.posix_spawn'):
            raise PermissionError('tcp_owner_no_spawn')
        if event not in ('open','os.listdir','os.scandir','os.mkdir','os.remove','os.rmdir','os.rename','os.link','os.symlink','os.chmod','os.truncate','os.chdir'):
            return
        values=args[:2] if event in ('os.rename','os.link','os.symlink') else args[:1]
        for value in values:
            if value is None:continue
            target=path(value,sys._getframe(1))
            if target is None:continue
            resolved=target.resolve(strict=False)
            own=target.is_relative_to(folder) and resolved == target
            writing=event not in ('open','os.listdir','os.scandir')
            if event=='open':
                mode=args[1];flags=args[2]
                writing=(type(mode) is str and any(c in mode for c in 'wax+')) or (type(flags) is int and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)))
            root_open=event=='open' and target==ROOT and type(args[2]) is int and bool(args[2]&os.O_DIRECTORY)
            code=not writing and resolved==target and (root_open or target in exact or any(target.is_relative_to(r) for r in roots))
            if not (own or code):raise PermissionError('menu_owner_file_scope')
    sys.addaudithook(audit)

