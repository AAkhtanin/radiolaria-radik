"""Green Home owner presence. The only peer is the release-pinned directory."""
import secrets
from . import handoff_frame as frame
import socket
import sys
import threading
import time
from types import SimpleNamespace
from . import anchored, public_documents as p, home_domain_wire as wire, home_public_terms as terms

ROUTE = 38565  # protocol selector, never a TCP destination
PROOF = "owner.live_listing.v01"


def connect(release, directory):
    anchored.settings(release)
    conn, card, _ = anchored.reader.connect(release, laboratory=anchored.laboratory(release))
    if card != directory or conn.selected_alpn_protocol() not in ['green-handoff/1', 'green-listing/1']:
        conn.close()
        raise ValueError("public_directory_identity")
    return conn


def exchange(conn, card, op, data, *, owner=None, authority=None, command=None):
    start = time.time_ns()
    msg = command or dict(version=p.VERSION, operation=op, nonce=secrets.token_hex(32), data=data)
    p.require(msg == dict(version=p.VERSION, operation=op, nonce=p.digest_format(msg["nonce"]), data=data),
              "public_request_profile")
    p.send(conn, msg)
    if op in ("PUBLISH","REJOIN","LISTING_STATUS"):
        challenge = p.receive(conn)
        p.shape(challenge, "challenge directory request_sha256")
        p.digest_format(challenge["challenge"])
        p.require(challenge["request_sha256"] == p.digest(msg) and
                  challenge["directory"] == card["signer"], "public_directory_identity")
        if op != "LISTING_STATUS":
            anchored.validate(authority, live=True)
        p.advertisement(data["ad"],current=op!="LISTING_STATUS")
        p.send(conn, p.sign(owner.store, PROOF, challenge))
    reply = p.receive(conn)
    end = time.time_ns()
    body = p.verify(card, "reply." + op, reply)
    p.shape(body, "nonce request_sha256 received_ns finished_ns result")
    p.require(body["nonce"] == msg["nonce"] and body["request_sha256"] == p.digest(msg)
              and type(body["received_ns"]) is int and type(body["finished_ns"]) is int
              and body["received_ns"] <= body["finished_ns"], "public_reply_join")
    return body["result"], dict(operation=op, request=msg, reply=reply, signer=card["signer"],
                                started_ns=start, ended_ns=end)


def quote(profile, card, data, *, listing=None):
    anchored.validate(profile, live=True)
    p.require(card["port"] == ROUTE and data["request"]["value"]["target"] == card["signer"]
              and card["signer"] != profile["card"]["signer"], "public_quote_binding")
    quantity=data['request']['value']['quantity']
    p.require(type(quantity) is int and (quantity==1 or listing is not None),'public_fixed_offer')
    if listing is not None:
        ask=wire.question(data['card'],data['request'],listing)
        ad=listing['value']
        p.require(ad['endpoint']==card and ad['descriptor']['reserve'] is None
                  and ask['quantity']==terms.fixed_quantity(ad['descriptor']),'public_fixed_offer')
    with connect(profile["release"], profile["card"]) as conn:
        anchored.validate(profile, live=True)
        result,span=exchange(conn, card, "DOMAIN_QUOTE", data)
    if quantity>1 and 'error' not in result:
        terms.first_read(listing,data['card'],data['request'],result,span['ended_ns']//10**9)
    return result,span


def handoff(profile, card, data):
    anchored.validate(profile, live=True)
    p.endpoint(card)
    p.require(card["signer"] != profile["card"]["signer"], "public_directory_role")
    frame.question(data, card)
    with connect(profile["release"], profile["card"]) as conn:
        p.require(conn.selected_alpn_protocol() == frame.MODE, "public_handoff_mode")
        anchored.validate(profile, live=True)
        result, span = exchange(conn, card, frame.OP, data)
    frame.answer(data, card, result)
    return result, span


class Owner:
    """No ingress. The owner signs a unit or fixed-lot total at home."""
    def __init__(self, store, code, serve):
        self.store, self.serve = store, serve
        self.thread = self.conn = None
        self.stop = threading.Event()
        if not store.exists():
            p.ident.initialize(store, "pizzeria", "portable:" + secrets.token_hex(16), "127.0.0.1", 0,
                               SimpleNamespace(identity=p.VERSION, code_root=code))
        identity = p.ident.load_setup(store, p.VERSION)
        p.require(identity["role"] == "pizzeria", "public_service_owner_role")
        self.card = dict(port=ROUTE, certificate=p.certificate_for(store), signer=identity["tls_sha256"])

    def start(self):
        # Activation is separate from the recorded PUBLISH decision.
        p.require(not self.stop.is_set() and self.conn is None, "public_service_stopped")

    def publish(self, profile, data, command):
        anchored.validate(profile, live=True)
        ad = p.advertisement(data["ad"])
        terms.fixed_quantity(ad["descriptor"])
        p.require(ad["endpoint"] == self.card and ad["descriptor"]["reserve"] is None
                  and ad["until"] <= profile["expires"] and not self.stop.is_set()
                  and self.conn is None, "public_directory_scope")
        conn = connect(profile["release"], profile["card"])
        try:
            result, span = exchange(conn, profile["card"], "PUBLISH", data,
                                    owner=self, authority=profile, command=command)
            p.require(result["advertisement"] == p.digest(data["ad"]) and result["decision"],
                      "public_domain_listing_ack")
            self.conn = conn
            self.thread = threading.Thread(target=self.work, args=(conn, data["ad"]),
                                           daemon=True, name="green-outbound-offers")
            self.thread.start()
            return result, span
        except BaseException:
            conn.close()
            raise

    def work(self, conn, listing):
        try:
            while not self.stop.is_set():
                remains = listing["value"]["until"] - time.time()
                if remains <= 0:
                    break
                conn.settimeout(remains)
                msg = p.receive(conn)
                start = time.time_ns()
                p.shape(msg, "version nonce operation data")
                p.digest_format(msg["nonce"])
                op, data = msg["operation"], msg["data"]
                p.require(msg["version"] == p.VERSION and op in ("DOMAIN_QUOTE", frame.OP),
                          "public_request_profile")
                if op == frame.OP:
                    p.require(conn.selected_alpn_protocol() == frame.MODE, "public_handoff_mode")
                    try:
                        frame.question(data, self.card, listing)
                        p.require(not self.stop.is_set(), "public_service_stopped")
                        result = self.serve(op, data)
                        frame.answer(data, self.card, result)
                    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, IndexError):
                        result = dict(status="REJECTED", receipt=None)
                else:
                    p.shape(data, "card request")
                    ask = wire.question(data["card"], data["request"], listing)
                    p.require(ask["quantity"] == terms.fixed_quantity(listing['value']['descriptor'])
                              and not self.stop.is_set(), "public_read_only")
                    result = self.serve(op, data)
                    wire.offer(data["card"], data["request"], listing, result["offer"])
                    if ask['quantity']>1:
                        terms.first_read(listing,data['card'],data['request'],result,int(time.time()))
                response = p.sign(self.store, "reply." + op,
                    dict(nonce=msg["nonce"], request_sha256=p.digest(msg), received_ns=start,
                         finished_ns=time.time_ns(), result=result))
                p.advertisement(listing)
                if self.stop.is_set():
                    break
                conn.settimeout(5)
                p.send(conn, response)
                sys.audit("green.domain.reply", dict(operation=op,
                    request=p.digest(msg), reply=p.digest(response), source="OWNER_OUTBOUND"))
        except (ValueError, TypeError, KeyError, EOFError, OSError, AttributeError, OverflowError):
            if not self.stop.is_set():
                sys.audit("green.owner.disconnected", self.card["signer"])
        finally:
            conn.close()

    def close(self):
        self.stop.set()
        if self.conn:
            try:
                self.conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.conn.close()
        if self.thread:
            self.thread.join(timeout=6)
            p.require(not self.thread.is_alive(), "public_service_stopping")


def placement(discovery, domain, listing, card, op, data, consent):
    release = discovery.settings()
    if op == "PUBLISH":
        grant = discovery.source(consent["scope"], "PLACE")
        active = discovery.d.active[domain]
        p.require(grant["card"] == card and active["listing"] == listing
                  and grant["profile"]["release"] == release and active["policy"]["material"]["directory"]
                  == p.digest(card), "public_directory_scope")
        return active["server"].publish(grant["profile"], data, active["envelope"])
    # Checking and withdrawing are allowed after the local service has stopped.
    p.require(op in ("CHECK", "WITHDRAW"), "public_directory_placement")
    with connect(release, card) as conn:
        return exchange(conn, card, "DOMAIN_SEARCH" if op == "CHECK" else op, data)

def search(card, op, data, *, profile):
    explicit='quantity' in data
    if explicit:
        from . import lot_reader, field_profile
        p.require(profile and profile.get('profile') in (anchored.VERSION,field_profile.VERSION)
                  and op=='DOMAIN_SEARCH' and card==profile['card'],
                  'public_fixed_offer')
        p.shape(data,'terms quantity')
        data=lot_reader.query(data['terms'],data['quantity'])
    if not profile or profile.get('profile') != anchored.VERSION:
        result,span=p.request(card, op, data, profile=profile)
        if explicit:lot_reader.read(card,data['terms'],data['quantity'],span)
        return result,span
    p.require(op == 'DOMAIN_SEARCH' and card == profile['card'], 'public_directory_identity')
    anchored.validate(profile,live=True)
    with connect(profile['release'],card) as conn:
        anchored.validate(profile,live=True)
        result,span=exchange(conn, card, op, data)
    if explicit:
        lot_reader.read(card,data['terms'],data['quantity'],span)
    else:
        rows=terms.search(card,data['terms'],span)
        p.require(all(ad['value']['endpoint']['port']!=ROUTE or ad['value']['descriptor']['default']==1
                      for ad in rows),'public_fixed_offer')
    return result,span
