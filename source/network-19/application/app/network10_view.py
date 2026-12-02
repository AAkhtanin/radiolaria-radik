"""Separate Green views using the admitted local cockpit request boundary."""
from contextlib import contextmanager
from http.server import HTTPServer
import secrets
import json
from socketserver import TCPServer
from threading import RLock

from config import pilot_genesis as genesis
from .pilot_browser import handler


class LocalView(HTTPServer):
    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

@contextmanager
def open_view(build, cockpit):
    routes = cockpit.routes
    genesis.require(type(routes) is tuple and bool(routes), 'network10_explicit_view_routes')
    cockpit.lock = RLock()
    filenames = {'index.html': 'network10.html', 'cockpit.css': 'network10.css', 'cockpit.js': 'network10.js'}
    pins = json.loads(build.manifest_bytes)['pins']
    assets = {}
    for key, value in filenames.items():
        name = 'support/browser/' + value
        raw = genesis.read(build.code_root, name)
        genesis.require(genesis.digest(raw) == pins[name], 'network10_view_source_changed')
        assets[key] = raw
    token = secrets.token_urlsafe(32)
    with LocalView(('127.0.0.1', 0), handler(cockpit, assets, token, scene_actions=routes)) as server:
        print(f'Green {cockpit.role}: http://127.0.0.1:{server.server_port}/#{token}', flush=True)
        yield server
