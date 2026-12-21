"""Local owner actions for a single wheat bag. The relay can only present or read back."""
import json
import secrets
import sys
import time

from . import anchored, outbound, public_documents as p, home_handoff_wire as wire
from . import home_pickup_wire as bag
from .home_pickup import local, now
from .kitchen_stock import BAG


def current(m, lease):
    p.require(m['issued'] <= time.time() < min(m['until'], lease), 'public_pickup_expired')


class Handoff:
    def __init__(self, domains):
        self.d = domains
        self.store = domains.home.folder / 'domain-visitor'
        with self.d.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS handoff_addresses(id TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS handoff_approvals(id TEXT PRIMARY KEY, read TEXT UNIQUE, packet BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS handoff_queries(id TEXT, kind TEXT, nonce TEXT PRIMARY KEY, data BLOB NOT NULL, proof BLOB);
                CREATE UNIQUE INDEX IF NOT EXISTS handoff_send_once ON handoff_queries(id) WHERE kind='PRESENT';
                CREATE TABLE IF NOT EXISTS handoff_inbox(id TEXT PRIMARY KEY, domain TEXT NOT NULL, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS handoff_decisions(id TEXT PRIMARY KEY, lot TEXT, choice TEXT, receipt BLOB NOT NULL);
                CREATE UNIQUE INDEX IF NOT EXISTS handoff_one_lot ON handoff_decisions(lot) WHERE choice='RELEASE';
            """)

    def planning(self, role, roster, approval):
        from .home_plan import Planner
        return Planner(self, role, roster, approval)

    def lab(self):
        p.require(anchored.laboratory(self.d.discovery.settings()), 'public_handoff_lab')

    def review(self, purpose, fields, until, store):
        subject, checks = wire.PROFILES[purpose]
        m = dict(**self.d.owner(), **fields, issued=now(), until=min(until, self.d.lease()))
        current(m, self.d.lease())
        review = self.d.worker.decision(subject, m, dict.fromkeys(checks.split(), True))
        statement = p.sign(store, purpose, dict(material=m, decision=review['result']['decision_id'],
                                                 root_sha256=p.digest(review)))
        local(m, self.d.owner())
        current(m, self.d.lease())
        return dict(statement=statement, review=review)

    def address(self):
        card = self.d.card()
        signed = self.review(wire.ADDRESS, dict(signer=card['signer'], profile=BAG['version']), now()+3600, self.store)
        receiver = dict(card=card, address=signed)
        wire.receiver(receiver)
        key = p.digest(receiver)
        with self.d.db() as db:
            db.execute('INSERT OR IGNORE INTO handoff_addresses VALUES(?,?)', (key, p.raw(receiver)))
        return dict(id=key, receiver=receiver)

    def address_record(self, db, key):
        row = db.execute('SELECT body FROM handoff_addresses WHERE id=?', (p.digest_format(key),)).fetchone()
        p.require(row, 'public_handoff_address')
        addr = json.loads(row[0])
        m = wire.receiver(addr)
        local(m, self.d.owner())
        p.require(p.digest(addr) == key and p.certificate_for(self.store) == addr['card']['certificate'],
                  'public_handoff_address')
        return addr, m

    def from_history(self, read, rule):
        history = self.d.discovery.history(read)
        start, end = history['opened'], history['read']
        p.require(start['route'] == 'DIRECTORY' and start['reading'] == 'PUBLIC_ONLY'
                  and start['listing']['value']['endpoint']['port'] == outbound.ROUTE
                  and end['verdict']['reason'] == 'PUBLIC_INFORMATION_ONLY' and end['verdict']['action'] is False,
                  'public_handoff_terms')
        q = dict(listing=start['listing'], data=start['data'], response=end['proof'], rule=rule, read=p.digest(history))
        return start, q

    def route(self, start, *, original=False):
        directory = start['directory']
        scope = start['scope']
        if not original:
            # A fresh, explicit browse can restore the same directory route for a status check.
            scope = self.d.discovery.live.get((directory['signer'], 'SEARCH'), (None,))[0]
            p.require(scope, 'public_directory_scope')
        src = self.d.discovery.source(scope, 'SEARCH')
        profile = self.d.discovery.route_for(src)
        p.require(src['card'] == directory and profile and profile['profile'] == anchored.VERSION
                  and profile['release'] == self.d.discovery.settings(), 'public_directory_identity')
        return profile

    def approve(self, v):
        p.shape(v, 'address read lot seller document ceiling_minor')
        rule = dict(profile=wire.RULE, seller=v['seller'], document=v['document'], ceiling_minor=v['ceiling_minor'])
        start, q = self.from_history(v['read'], rule)
        self.route(start, original=True)
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            addr, address = self.address_record(db, v['address'])
            packet = dict(quote=q, receiver=addr)
            fields = wire.fields(packet, v['lot'])
            prior = db.execute('SELECT id,packet FROM handoff_approvals WHERE read=?', (v['read'],)).fetchone()
            if prior:
                old = json.loads(prior[1])
                p.require(bag.same(wire.approval(old)[1], fields) and prior[0] == p.digest(old['approval']),
                          'public_handoff_conflict')
                return dict(id=prior[0], packet=old)
            until = min(address['until'], q['listing']['value']['until'])
            packet['approval'] = self.review(wire.APPROVAL, fields, until, self.store)
            m, _ = wire.approval(packet)
            self.route(start, original=True)
            current(m, self.d.lease())
            key = p.digest(packet['approval'])
            db.execute('INSERT INTO handoff_approvals VALUES(?,?,?)', (key, v['read'], p.raw(packet)))
        return dict(id=key, packet=packet)

    def owned(self, db, key):
        row = db.execute('SELECT read,packet FROM handoff_approvals WHERE id=?', (p.digest_format(key),)).fetchone()
        p.require(row, 'public_handoff_approval')
        packet = json.loads(row[1])
        m, _ = wire.approval(packet)
        local(m, self.d.owner())
        start, quote = self.from_history(row[0], packet['quote']['rule'])
        addr, _ = self.address_record(db, m['receiver'])
        p.require(bag.same(addr, packet['receiver']) and bag.same(quote, packet['quote'])
                  and p.digest(packet['approval']) == key, 'public_handoff_approval')
        return packet, m, start

    def state(self, db, key, packet):
        row = db.execute('SELECT kind,nonce,data,proof FROM handoff_queries WHERE id=? ORDER BY rowid DESC LIMIT 1',
                         (key,)).fetchone()
        if not row:
            return dict(status='APPROVED', receipt=None)
        kind, nonce, raw, proof = row
        data = json.loads(raw)
        cmd = wire.query(data, packet['quote']['listing'])
        p.require(cmd['approval'] == key and cmd['nonce'] == nonce and cmd['action'] == kind
                  and bag.same(data['card'], packet['receiver']['card']), 'public_handoff_target')
        if proof is None:
            return dict(status='UNKNOWN', receipt=None)
        return wire.reply(packet, data, json.loads(proof))

    def exchange(self, key, kind):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            packet, m, start = self.owned(db, key)
            state = self.state(db, key, packet)
            if kind == 'PRESENT':
                p.require(state['status'] == 'APPROVED', 'public_handoff_check_first')
            else:
                p.require(state['status'] != 'APPROVED', 'public_handoff_not_sent')
                if state['receipt']:
                    prior = db.execute('SELECT proof FROM handoff_queries WHERE id=? ORDER BY rowid DESC LIMIT 1',
                                       (key,)).fetchone()
                    return dict(state, proof=json.loads(prior[0]))
            profile = self.route(start, original=kind == 'PRESENT')
            current(m, self.d.lease())
            nonce = secrets.token_hex(32)
            query = dict(action=kind, target=m['seller'], listing=p.digest(packet['quote']['listing']),
                         approval=key, nonce=nonce, packet=packet if kind == 'PRESENT' else None)
            data = dict(card=packet['receiver']['card'], request=p.sign(self.store, wire.QUERY, query))
            wire.query(data, packet['quote']['listing'])
            # Commit the exact intent first. An unconfirmed send can only be checked.
            db.execute('INSERT INTO handoff_queries VALUES(?,?,?,?,NULL)', (key, kind, nonce, p.raw(data)))
        seller = packet['quote']['listing']['value']['endpoint']
        try:
            result, proof = outbound.handoff(profile, seller, data)
            p.require(bag.same(result, wire.reply(packet, data, proof)), 'public_handoff_decision')
            self.route(start, original=kind == 'PRESENT')
        except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            return dict(status='UNKNOWN', receipt=None, proof=None)
        with self.d.db() as db:
            saved = db.execute('UPDATE handoff_queries SET proof=? WHERE nonce=? AND id=? AND proof IS NULL',
                               (p.raw(proof), nonce, key))
            p.require(saved.rowcount == 1, 'public_handoff_conflict')
        return dict(result, proof=proof)

    def offer(self, db, domain, packet):
        active = self.d.active.get(domain)
        grant = self.d.current(db, active)[0]
        q = packet['quote']
        result, doc, seller, _ = wire.quote(q)
        p.require(isinstance(active['server'], outbound.Owner) and active['listing'] == q['listing']
                  and grant['reserve'] is None and active.get('document') == result['document']
                  and active['credential'] is None and active['server'].card == seller
                  and grant['terms'] == doc['terms'], 'public_handoff_seller')
        row = db.execute('SELECT body FROM domain_offers WHERE case_id=?',
                         (result['offer']['value']['case'],)).fetchone()
        p.require(row and row[0] == p.raw(dict(**q['data'], offer=result['offer'], listing=q['listing'], native=None)),
                  'public_pickup_original')
        return active

    def inbound(self, db, key):
        row = db.execute('SELECT domain,body FROM handoff_inbox WHERE id=?', (p.digest_format(key),)).fetchone()
        p.require(row, 'public_handoff_missing')
        domain, raw = row
        data = json.loads(raw)
        packet = data['request']['value']['packet']
        q = packet['quote']
        query = wire.query(data, q['listing'])
        m, fields = wire.approval(packet)
        p.require(query['approval'] == key and m['installation'] != self.d.owner()['installation']
                  and p.certificate_for(self.d.home.folder / 'domain-services' / domain)
                  == q['listing']['value']['endpoint']['certificate'], 'public_handoff_seller')
        return domain, packet, m, fields

    def original(self, db, key, packet):
        row = db.execute('SELECT lot,choice,receipt FROM handoff_decisions WHERE id=?', (key,)).fetchone()
        if not row:
            return dict(status='PENDING', receipt=None)
        receipt = json.loads(row[2])
        m = wire.decision(packet, receipt)
        local(m, self.d.owner())
        p.require(m['choice'] == row[1] and p.digest([m['seller'], m['lot']]) == row[0], 'public_handoff_decision')
        return dict(status=wire.STATUS[m['choice']], receipt=receipt)

    def serve(self, domain, data):
        self.lab()
        with self.d.lock, self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            active = self.d.active.get(domain)
            self.d.current(db, active)
            p.require(isinstance(active['server'], outbound.Owner), 'public_handoff_target')
            cmd = wire.query(data, active['listing'])
            key = cmd['approval']
            exists = db.execute('SELECT 1 FROM handoff_inbox WHERE id=?', (key,)).fetchone()
            if not exists:
                if cmd['action'] == 'CHECK':
                    return dict(status='UNKNOWN', receipt=None)
                packet = cmd['packet']
                grant, _ = wire.approval(packet)
                current(grant, self.d.lease())
                self.offer(db, domain, packet)
                p.require(db.execute('SELECT count(*) FROM handoff_inbox').fetchone()[0] < 32,
                          'public_handoff_capacity')
                db.execute('INSERT INTO handoff_inbox VALUES(?,?,?)', (key, domain, p.raw(data)))
            saved_domain, packet, _, _ = self.inbound(db, key)
            p.require(domain == saved_domain and packet['quote']['listing'] == active['listing']
                      and bag.same(data['card'], packet['receiver']['card'])
                      and (cmd['packet'] is None or bag.same(packet, cmd['packet'])), 'public_handoff_target')
            return self.original(db, key, packet)

    def decide(self, v):
        p.shape(v, 'id choice reason')
        choice = wire.choice(v['choice'], v['reason'])
        key = p.digest_format(v['id'])
        with self.d.lock, self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            domain, packet, grant, fields = self.inbound(db, key)
            previous = self.original(db, key, packet)
            if previous['receipt']:
                m = previous['receipt']['statement']['value']['material']
                p.require(all(m[k] == value for k, value in choice.items()), 'public_handoff_conflict')
                return dict(previous, id=key, duplicate=True)
            current(grant, self.d.lease())
            active = self.offer(db, domain, packet)
            lot = p.digest([fields['seller'], fields['lot']])
            if v['choice'] == 'RELEASE':
                p.require(not db.execute("SELECT 1 FROM handoff_decisions WHERE lot=? AND choice='RELEASE'",
                                         (lot,)).fetchone(), 'public_pickup_lot_used')
            details = dict(bag.handoff_fields(packet, fields), **choice)
            receipt = self.review(wire.RECEIPT, details, grant['until'], active['server'].store)
            m = wire.decision(packet, receipt)
            self.offer(db, domain, packet)
            current(m, self.d.lease())
            db.execute('INSERT INTO handoff_decisions VALUES(?,?,?,?)', (key, lot, v['choice'], p.raw(receipt)))
            original = self.original(db, key, packet)
            db.commit()
            sys.audit('radik.handoff.committed', key, p.digest(receipt))
            return dict(original, id=key, duplicate=False)

    def released(self, key):
        with self.d.db() as db:
            order, _, _ = self.owned(db, key)
            result = self.state(db, key, order)
            p.require(result['status'] == 'RELEASED', 'public_handoff_release_required')
            return dict(order=order, handoff=result['receipt'])

    def verify_received(self, packet):
        key = p.digest(packet['order']['approval'])
        p.require(bag.same(self.released(key), packet), 'public_handoff_approval')
        return wire.decision(packet['order'], packet['handoff'])

    def receive(self, key):
        packet = self.released(key)
        m = self.verify_received(packet)
        current(m, self.d.lease())
        saved = self.d.pickup.register_verified(packet, m)
        return dict(saved, transfer=m['transfer'])

    def inbox(self, db):
        rows = []
        for key, in db.execute('SELECT id FROM handoff_inbox ORDER BY rowid DESC'):
            _, packet, grant, detail = self.inbound(db, key)
            original = self.original(db, key, packet)
            rows.append(dict(detail, id=key, status=original['status'], until=grant['until']))
        return rows

    def snapshot(self, db):
        outgoing = []
        for key, read in db.execute('SELECT id,read FROM handoff_approvals ORDER BY rowid DESC LIMIT 32'):
            packet, m, _ = self.owned(db, key)
            status = self.state(db, key, packet)['status']
            outgoing.append(dict(id=key, read=read, status=status, **m))
        row = db.execute('SELECT id FROM handoff_addresses ORDER BY rowid DESC LIMIT 1').fetchone()
        addr = dict(id=row[0], **self.address_record(db, row[0])[1]) if row else None
        return dict(address=addr, incoming=self.inbox(db), outgoing=outgoing)

    def command(self, op, v):
        self.lab()
        if op == 'address':
            p.shape(v, '')
            return self.address()
        if op == 'approve':
            return self.approve(v)
        if op == 'decide':
            return self.decide(v)
        if op == 'inbox':
            p.shape(v, '')
            with self.d.db() as db:
                return self.inbox(db)
        p.shape(v, 'id')
        key = p.digest_format(v['id'])
        if op == 'original':
            with self.d.db() as db:
                packet = self.inbound(db, key)[1]
                result = self.original(db, key, packet)
                p.require(result['receipt'], 'public_handoff_missing')
                return dict(result, id=key)
        if op in ('present', 'check'):
            return self.exchange(key, op.upper())
        if op == 'receive':
            return self.receive(key)
        raise ValueError('public_handoff_operation')
