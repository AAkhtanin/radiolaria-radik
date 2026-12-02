"""Versioned owner-pinned private-network network and existing owned-file boundary."""
import os
from pathlib import Path
import stat
import sys
import socket
from config.menu_cli import ROOT


class Network:
    def __init__(self,role,bind,*,menu_scene=False,kitchen_progress=False):
        self.connects=set();self.role=role;self.bind=bind;self.menu_scene=menu_scene;self.kitchen_progress=kitchen_progress
    def audit(self,event,args):
        if event=='socket.__new__':
            if args[1]!=socket.AF_INET or args[2]!=socket.SOCK_STREAM or args[3] not in (0,socket.IPPROTO_TCP):
                raise PermissionError('portable_only_ipv4_stream')
        elif event=='socket.bind':
            address=args[1]
            allowed=self.bind is not None and address==(self.bind['host'],self.bind['port'])
            if address==('127.0.0.1',0):
                frame=sys._getframe(1)
                while frame is not None:
                    cockpit = self.role == 'customer' and frame.f_code.co_filename == str(ROOT/'app/pilot_browser.py') and frame.f_code.co_name in ('run_browser', 'server_bind')
                    scene = self.menu_scene and self.role in ('pizzeria', 'customer') and frame.f_code.co_filename == str(ROOT/'app/network10_view.py') and frame.f_code.co_name == 'open_view'
                    owner = self.kitchen_progress and self.role=='kitchen' and frame.f_code.co_filename==str(ROOT/'app/network10_view.py') and frame.f_code.co_name=='open_view'
                    if cockpit or scene or owner:
                        allowed=True;break
                    frame=frame.f_back
            if not allowed:raise PermissionError('portable_unapproved_bind_or_nonlocal_cockpit')
        elif event=='socket.connect':
            if args[1] not in self.connects:raise PermissionError('portable_unprovisioned_destination')
        elif event in ('socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.getnameinfo','socket.sendto'):
            raise PermissionError('portable_no_dns_datagram_or_public_network')
        elif event not in ('socket.gethostname',):
            raise PermissionError('portable_unadmitted_socket_operation')


def fence(folder,allowed_fds,network,*,fee_routes=None):
    """Code/runtime reads, own store and owner-approved numeric private endpoints and local cockpit only."""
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
        if event=='subprocess.Popen' and fee_routes is not None and fee_routes.permits(args):
            return
        if event in ('subprocess.Popen','os.system','os.fork','os.posix_spawn'):
            raise PermissionError('tcp_owner_no_spawn')
        if event not in ('open','os.listdir','os.scandir','os.mkdir','os.remove','os.rmdir','os.rename','os.link','os.symlink','os.chmod','os.truncate','os.chdir'):
            return
        values=args[:2] if event in ('os.rename','os.link','os.symlink') else args[:1]
        for value in values:
            if value is None:continue
            target=path(value,sys._getframe(1))
            if fee_routes is not None and event in ('os.remove','os.rmdir') and type(value) in (str,bytes) and not Path(os.fsdecode(value)).is_absolute():
                # shutil removes worker files by basename against its held directory descriptor.
                fd=args[1]
                if type(fd) is int and fd>=0 and stat.S_ISDIR(os.fstat(fd).st_mode):
                    parent=Path(fcntl.fcntl(fd,50,b'\0'*1024).split(b'\0',1)[0].decode())
                    leaf=Path(os.fsdecode(value))
                    if len(leaf.parts)==1 and leaf.name not in ('.','..') and parent.is_relative_to(fee_routes.root):
                        target=parent/leaf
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

