"""Private enrollment in the built-in room service. No game decisions run here."""
import http.client
import ipaddress
import json
import re
import secrets
import ssl
import time
from pathlib import Path

from config import pilot_genesis as g
from config.guest_link import check_public

CODE = Path(__file__).resolve().parent.parent
ENDPOINT = 'config/room_endpoint.json'
INTENT = 'pending_lobby.json'
JOIN_WINDOW = 40 * 60
CODES = {
    'invalid_invite': 'Check the invitation code your room creator sent you.',
    'invite_unavailable': 'This invitation has expired, is full, or was not recognized.',
    'wrong_session': 'This enrollment is bound to a different installation.',
    'public_ipv4_required': 'The room service needs a public IPv4 connection.',
    'unknown_session': 'The service no longer has this enrollment. Return to room selection.',
    'session_bound': 'This installation already has a different enrollment for this session.',
    'seat_unavailable': 'This installation cannot take another place in this room.',
    'room_capacity': 'All available rooms are in use. Try again later.',
    'rate_limited': 'The room service is busy. Check again shortly.',
    'service_unavailable': 'The room service is temporarily unavailable.',
}


class RoomError(ValueError):
    def __init__(self, message, retry=False):
        super().__init__(message)
        self.retry = retry


def code(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{48}', value) is not None


class Endpoint:
    def __init__(self, build):
        manifest, _ = g.build_facts(build)
        raw = g.read(CODE, ENDPOINT, cap=16384)
        g.require(g.digest(raw) == manifest['pins'].get(ENDPOINT), 'room_endpoint_pin')
        value = json.loads(raw)
        g.require(set(value) == {'host', 'port', 'tls_ca_pem', 'ssh_port', 'ssh_host_key'}, 'room_endpoint_fields')
        addr = ipaddress.IPv4Address(value['host'])
        g.require(str(addr)=='127.0.0.1' and str(addr) == value['host'], 'room_endpoint_address')
        for field in ('port', 'ssh_port'):
            g.require(type(value[field]) is int and 1 <= value[field] <= 65535, 'room_endpoint_port')
        self.host = str(addr)
        self.port = value['port']
        self.ssh_port = value['ssh_port']
        self.ssh_host_key = check_public(value['ssh_host_key'])
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.context.load_verify_locations(cadata=value['tls_ca_pem'])

    def post(self, action, request):
        connection = http.client.HTTPSConnection(self.host, self.port, timeout=8, context=self.context)
        try:
            connection.request('POST', '/v1/' + action, body=g.canonical(request), headers={
                'Content-Type': 'application/json', 'Accept': 'application/json', 'Connection': 'close'})
            response = connection.getresponse()
            raw = response.read(8193)
            if len(raw) > 8192 or response.headers.get_content_type() != 'application/json':
                raise RoomError('The room service returned an unrecognized response.')
            value = json.loads(raw)
            if type(value) is not dict:
                raise RoomError('The room service returned an unrecognized response.')
            if response.status != 200:
                reason = value.get('error')
                message = CODES.get(reason, 'The room service refused this request.') if isinstance(reason, str) else 'The room service refused this request.'
                raise RoomError(message, response.status in (429, 503))
            return value
        except ssl.SSLCertVerificationError:
            raise RoomError('Green could not verify the identity of its room service.') from None
        except (OSError, http.client.HTTPException):
            raise RoomError('The room service could not be reached. Check your connection and retry.', True) from None
        except (UnicodeError, json.JSONDecodeError):
            raise RoomError('The room service returned an unreadable response.') from None
        finally:
            connection.close()


class Lobby:
    def __init__(self, player, build, admit):
        self.admit = admit
        self.player = player
        self.build = build
        self.endpoint = None
        self.result = {}
        self.retry = False
        self.error = None

    @property
    def pending(self):
        return (self.player.folder / INTENT).is_file()

    def intent(self):
        try:
            value = json.loads(g.read(self.player.folder, INTENT, cap=1024))
        except (ValueError, OSError):
            value = None
        return value if isinstance(value, dict) else {}

    def expired(self, intent):
        created, deadline = intent.get('created'), intent.get('deadline')
        if (type(created) is int and type(deadline) is int and deadline == created + JOIN_WINDOW
            and created <= time.time() < deadline):
            return False
        self.result = dict(state='expired')
        self.error = None
        self.retry = False
        return True

    def snapshot(self):
        pending = self.pending
        if pending:
            self.expired(self.intent())
        return dict(pending=pending, auto_check=self.retry, error=self.error, **self.result)

    def clear(self):
        (self.player.folder / INTENT).unlink(missing_ok=True)
        self.result = {}
        self.retry = False
        self.error = None

    def start(self, action, invite):
        g.require(action in ('create', 'join') and not self.pending, 'room_enrollment_already_pending')
        if action == 'join' and not code(invite):
            self.error = 'Enter the 48-character invitation code from the room creator.'
            return
        key = self.player.card()['key']
        created = int(time.time())
        intent = dict(action=action, key=key, session=secrets.token_hex(32), created=created, deadline=created + JOIN_WINDOW)
        if action == 'join':
            intent['invite'] = invite
        g.exclusive(self.player.folder, INTENT, g.canonical(intent))
        # Only this explicit click may create or join. All later attempts read the original session.
        self.exchange(action, intent)

    def check(self):
        g.require(self.pending, 'no_pending_room_enrollment')
        self.exchange('status', self.intent())

    def exchange(self, action, intent):
        self.error = None
        self.retry = False
        if self.expired(intent):
            return
        g.require(intent.get('key') == self.player.card()['key'], 'lobby_changed_player_card')
        request = dict(key=intent['key'], session=intent['session'])
        if action == 'join':
            request['invite'] = intent['invite']
        try:
            if self.endpoint is None:
                self.endpoint = Endpoint(self.build)
            reply = self.endpoint.post(action, request)
            state = reply.get('state')
            players = reply.get('players')
            if state not in ('waiting','ready','closed') or type(players) is not int or not 1 <= players <= 3:
                raise RoomError('The room service returned an invalid enrollment.')
            if self.expired(intent):
                return
            self.result = dict(state=state, players=players)
            if state == 'waiting':
                if intent['action'] == 'create':
                    token = reply.get('invite')
                    if not code(token):
                        raise RoomError('The room service did not return a valid invitation code.')
                    self.result['invite'] = token
                self.retry = True
            elif state == 'ready':
                invitation = reply.get('invitation')
                if (not isinstance(invitation, dict) or invitation.get('key') != intent['key']
                    or invitation.get('host') != self.endpoint.host or invitation.get('port') != self.endpoint.ssh_port
                    or invitation.get('host_key') != self.endpoint.ssh_host_key):
                    raise RoomError('Green rejected a room invitation with a different player or gateway.')
                self.admit()
                self.player.open(invitation)
                self.clear()
        except RoomError as error:
            self.error = str(error)
            self.retry = error.retry
        except (ValueError, OSError):
            self.error = 'Green could not open the verified room route. Check the room again.'
            self.retry = True
