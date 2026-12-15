"""Guest-owned transport for one explicitly imported shared-world offer."""
import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess

from config import pilot_genesis as g

CHANNELS = ('drs', 'pizzeria', 'bank', 'kitchen')
REMOTE = dict(zip(CHANNELS, range(29443, 29447)))


def check_public(value):
    g.require(type(value) is str and re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', value),
              'guest_ed25519_public_key')
    raw = base64.b64decode(value.split()[1], validate=True)
    g.require(raw.startswith(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20') and len(raw) == 51,
              'guest_ed25519_key_encoding')
    return value


def descriptor(value):
    g.require(type(value) is dict and set(value) == {'version', 'offer', 'relay_ipv4', 'guest_port', 'host_key'}
              and value['version'] == 'green.guest_offer.v01', 'guest_offer_format')
    ip = ipaddress.IPv4Address(value['relay_ipv4'])
    g.require(str(ip) == value['relay_ipv4'] and not (ip.is_multicast or ip.is_unspecified or ip.is_link_local),
              'guest_relay_address')
    g.require(type(value['guest_port']) is int and 1024 <= value['guest_port'] <= 65535, 'guest_relay_port')
    check_public(value['host_key'])
    return value


class GuestLink:
    def __init__(self, store, offer):
        import uuid
        self.offer = descriptor(offer)
        self.folder = store / ('guest-link-' + uuid.uuid4().hex)
        self.folder.mkdir(mode=0o700)
        self.key = self.folder / 'identity'
        self.process = None
        self.ports = {}
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-C', 'green-guest',
                        '-N', '', '-f', str(self.key)], check=True, stdin=subprocess.DEVNULL)
        self.public = check_public(' '.join(self.key.with_suffix('.pub').read_text().split()[:2]))
        g.exclusive(self.folder, 'known_hosts', ('green-guest-relay ' + offer['host_key'] + '\n').encode())
        with __import__('contextlib').ExitStack() as stack:
            for role in CHANNELS:
                sock = stack.enter_context(socket.socket())
                sock.bind(('127.0.0.1', 0))
                self.ports[role] = sock.getsockname()[1]

    def request(self, peer):
        return dict(version='green.guest_request.v01', offer_sha256=g.digest(g.canonical(self.offer)),
                    peer=peer, ssh_public=self.public)

    def connect(self):
        g.require(self.process is None, 'guest_link_already_started')
        options = ['BatchMode=yes', 'ExitOnForwardFailure=yes', 'IdentitiesOnly=yes', 'IdentityAgent=none',
                   'LogLevel=DEBUG1', 'ConnectTimeout=15', 'PreferredAuthentications=publickey', 'PasswordAuthentication=no', 'ControlMaster=no',
                   'GlobalKnownHostsFile=/dev/null', 'StrictHostKeyChecking=yes', 'UpdateHostKeys=no',
                   'HostKeyAlias=green-guest-relay', 'UserKnownHostsFile='+json.dumps(str(self.folder/'known_hosts'))]
        command = ['/usr/bin/ssh', '-4', '-F', '/dev/null', '-nNT', '-i', str(self.key)]
        for option in options:
            command.extend(['-o', option])
        for role in CHANNELS:
            command.extend(['-L', f'127.0.0.1:{self.ports[role]}:127.0.0.1:{REMOTE[role]}'])
        command.extend(['-p', str(self.offer['guest_port']), 'guest@'+self.offer['relay_ipv4']])
        with (self.folder/'ssh.log').open('ab') as log:
            self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=log, start_new_session=True)
    def state(self):
        if self.process is None:
            return 'IDLE'
        if self.process.poll() is not None:
            return 'REFUSED'
        with (self.folder/'ssh.log').open('rb') as log:
            text=log.read(128*1024)
        ready=b'Entering interactive session.' in text and all(
            f'Local forwarding listening on 127.0.0.1 port {port}.'.encode() in text for port in self.ports.values())
        return 'READY' if ready else 'CONNECTING'

    def close(self):
        if self.process is not None and not (self.folder/'ssh-closure.json').exists():
            if self.process.poll() is None:
                self.process.terminate()
            status=self.process.wait()
            try:
                os.killpg(self.process.pid,0)
            except ProcessLookupError:
                group_gone=True
            else:
                group_gone=False
            g.exclusive(self.folder,'ssh-closure.json',g.canonical(dict(
                version='green.guest_transport_closure.v01',reaped=True,exit_code=status,group_gone=group_gone)))
            g.require(group_gone,'guest_transport_group_not_closed')
