"""Owner-operated service exchange in Home. All commitments belong to the provider."""
import json
import secrets
import threading

from . import public_documents as p, public_reader, shared_client as wire

SCHEMA = """
CREATE TABLE IF NOT EXISTS sd_identity(owner TEXT PRIMARY KEY, card BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sd_cards(
 owner TEXT, listing TEXT, signed BLOB NOT NULL, mine INTEGER NOT NULL,
 state TEXT NOT NULL, found INTEGER NOT NULL, PRIMARY KEY(owner,listing));
CREATE TABLE IF NOT EXISTS sd_inbound(owner TEXT, seq INTEGER, digest TEXT, accepted INTEGER, PRIMARY KEY(owner,seq));
CREATE TABLE IF NOT EXISTS sd_mail(
 owner TEXT, mid TEXT, thread TEXT NOT NULL, stage TEXT NOT NULL, outgoing INTEGER NOT NULL,
 signed BLOB NOT NULL, status TEXT NOT NULL, cursor INTEGER, PRIMARY KEY(owner,mid));
CREATE UNIQUE INDEX IF NOT EXISTS sd_stage ON sd_mail(owner,thread,stage) WHERE stage!='MESSAGE';
CREATE UNIQUE INDEX IF NOT EXISTS sd_recv ON sd_mail(owner,cursor) WHERE outgoing=0;
"""


def fresh():
    return secrets.token_hex(16)


def stage(body):
    kind = body['kind']
    if kind == 'MESSAGE':
        if 'quote' in body:
            p.shape(body, 'kind text quote')
            return 'QUOTE'
        if 'accept' in body:
            p.shape(body, 'kind text accept')
            return 'ACCEPT'
        p.shape(body, 'kind text')
    elif kind == 'REQUEST':
        p.shape(body, 'kind text quantity')
    return kind


def validate(ad, events, signed):
    """Join original signatures locally. Text and DRS delivery status never grant a hold."""
    v = wire.verify_message(signed)
    body = v['body']
    role = stage(body)
    if role == 'REQUEST':
        wire.verify_request(ad, signed)
        return role
    p.require('REQUEST' in events, 'shared_missing_request')
    root = events['REQUEST']
    q = wire.verify_request(ad, root)
    seller, buyer = q['recipient'], q['sender']['signer']
    pair = (v['sender']['signer'], v['recipient'])
    p.require(pair in ((seller,buyer),(buyer,seller)) and q['listing']==v['listing']
              and q['case']==v['case'], 'shared_thread')
    priced = ad['value']['descriptor'].get('quote_required', False)
    if role == 'QUOTE':
        offer = body['quote']
        p.shape(offer, 'request quantity total_minor currency')
        p.require(priced and pair==(seller,buyer) and offer['request']==p.digest(root)
                  and type(offer['quantity']) is int and offer['quantity']==q['body']['quantity']
                  and type(offer['total_minor']) is int and offer['total_minor']>0
                  and offer['currency']=='GAME_EUR', 'shared_quote')
    if role == 'ACCEPT':
        p.require(priced and pair==(buyer,seller) and 'QUOTE' in events
                  and body['accept']==p.digest(events['QUOTE']), 'shared_approval')
    if role == 'CONFIRMED':
        wire.verify_confirmation(ad,root,signed)
        if priced:
            p.shape(body,'kind text request quantity approval')
            p.require('ACCEPT' in events and body['approval']==p.digest(events['ACCEPT']), 'shared_no_approval')
        else:
            p.shape(body,'kind text request quantity')
    return role


class SharedHome:
    def __init__(self, domains, *, laboratory=None):
        self.d = domains
        self.lock = threading.RLock()
        self.store = domains.home.folder/'domain-visitor'
        self.notice = ''
        self.available = False
        self.lab = laboratory
        if laboratory is not None:
            public_reader.check_profile(laboratory,laboratory=True)
        with self.d.db() as db:
            db.executescript(SCHEMA)

    def client(self):
        # No addresses from browser requests or listing data.
        profile = self.lab if self.lab is not None else self.d.discovery.settings()
        laboratory = self.lab is not None or profile.get('address') == '127.0.0.1'
        public_reader.check_profile(profile,laboratory=laboratory)
        current = self.d.card()
        p.endpoint(current)
        who = current['signer']
        with self.d.db() as db:
            db.execute('INSERT OR IGNORE INTO sd_identity VALUES(?,?)',(who,p.raw(current)))
            card = json.loads(db.execute('SELECT card FROM sd_identity WHERE owner=?',(who,)).fetchone()[0])
            # The local UI port can change across launches. It is never dialled.
            p.require(card['signer']==who and card['certificate']==current['certificate'], 'shared_identity')
        return wire.Client(profile, self.store, card, laboratory=laboratory)

    @staticmethod
    def listing(db, who, key, *, own=None):
        row = db.execute('SELECT signed,mine,found FROM sd_cards WHERE owner=? AND listing=?',(who,key)).fetchone()
        p.require(row and (own is None or (own and row[1]) or (not own and not row[1] and row[2])),
                  'shared_listing')
        ad = json.loads(row[0])
        p.require(p.digest(ad)==key and (wire.verify_listing(ad)['owner']['signer']==who)==bool(row[1]),
                  'shared_card_owner')
        return ad

    def history(self, db, who, thread):
        rows = db.execute('SELECT signed,stage,outgoing FROM sd_mail WHERE owner=? AND thread=? ORDER BY rowid',
                          (who,thread)).fetchall()
        p.require(rows, 'shared_unknown_thread')
        ad = self.listing(db,who,json.loads(rows[0][0])['value']['listing'])
        events = {}
        for raw, action, outgoing in rows:
            signed = json.loads(raw)
            v = signed['value']
            p.require(validate(ad,events,signed)==action and v['case']==thread
                      and (v['sender']['signer'] if outgoing else v['recipient'])==who, 'shared_local_join')
            events[action] = signed
        return ad, events

    def snapshot(self):
        result = dict(available=self.available, identity='', notice=self.notice,
                      results=[],own=[],inbox=[],sent=[])
        if not self.store.exists():
            return result
        who = self.d.card()['signer']
        result['identity'] = who
        with self.d.db() as db:
            db.execute('BEGIN')
            priced = {}
            for key,raw,mine,state,found in db.execute(
                    'SELECT listing,signed,mine,state,found FROM sd_cards WHERE owner=? ORDER BY rowid',(who,)):
                value = json.loads(raw)['value']
                desc = value['descriptor']
                priced[key] = desc.get('quote_required', False)
                public = dict(listing=key,owner=value['owner']['signer'],title=value['title'],
                              terms=value['terms'],descriptor=desc)
                if mine:
                    result['own'].append(dict(public,state=state))
                if found and state=='LISTED':
                    result['results'].append(public)
            for number,raw,outgoing,status in db.execute(
                    'SELECT rowid,signed,outgoing,status FROM sd_mail WHERE owner=? ORDER BY rowid',(who,)):
                signed = json.loads(raw)
                v = signed['value']
                row = dict(sequence=number,listing=v['listing'],case=v['case'],id=p.digest(signed),
                           body=v['body'],quote_required=priced[v['listing']])
                if outgoing:
                    result['sent'].append(dict(row,recipient=v['recipient'],status=status))
                else:
                    result['inbox'].append(dict(row,sender=v['sender']['signer']))
        return result

    def catalogue(self, client, op, value):
        who = client.card['signer']
        if op=='shared_search':
            p.shape(value,'action words')
            terms = list(dict.fromkeys(p.words(value['words'])))
            p.require(terms or not value['words'].strip(), 'shared_terms')
            rows, after = [], ''
            while True:
                r = client.call('SEARCH',dict(terms=terms,after=after))
                rows.extend(r['ads'])
                after = r['next']
                if not after:
                    break
            with self.d.db() as db:
                db.execute('UPDATE sd_cards SET found=0 WHERE owner=?',(who,))
                for ad in rows:
                    mine = ad['value']['owner']['signer']==who
                    db.execute("INSERT INTO sd_cards VALUES(?,?,?,?,'LISTED',1) "
                               "ON CONFLICT(owner,listing) DO UPDATE SET found=1,state='LISTED'",
                               (who,p.digest(ad),p.raw(ad),mine))
            return f'Found {len(rows)} matching services.'
        if op=='shared_publish':
            value = dict({'quote_required':True}, **value)
            p.shape(value,'action title keywords minimum quantity maximum description quote_required')
            spec = dict(minimum=value['minimum'],default=value['quantity'],maximum=value['maximum'],
                        description=value['description'].strip(),quote_required=value['quote_required'])
            p.require(type(spec['quote_required']) is bool, 'shared_price_policy')
            title = value['title'].strip()
            terms = list(dict.fromkeys(p.words(title+' '+value['keywords'])))
            ad = p.sign(self.store,wire.LISTING,dict(owner=client.card,id=fresh(),revision=1,
                        title=title,terms=terms,descriptor=spec))
            wire.verify_listing(ad)
            key = p.digest(ad)
            with self.d.db() as db:
                db.execute("INSERT INTO sd_cards VALUES(?,?,?,1,'UNKNOWN',0)",(who,key,p.raw(ad)))
            result = client.call('PUBLISH',dict(ad=ad))
        else:
            p.shape(value,'action listing')
            key = value['listing']
            with self.d.db() as db:
                self.listing(db,who,key,own=True)
                if op=='shared_withdraw':
                    db.execute("UPDATE sd_cards SET state='UNKNOWN',found=0 WHERE owner=? AND listing=?",(who,key))
            if op=='shared_withdraw':
                client.call('WITHDRAW',dict(listing=key))
            # Read status over a new connection even when withdrawal was acknowledged.
            result = client.call('STATUS',dict(listing=key))
        state = result['state']
        with self.d.db() as db:
            db.execute('UPDATE sd_cards SET state=? WHERE owner=? AND listing=?',(state,who,key))
        return {'LISTED':'Listing active.', 'REMOVED':'Listing removed. Prior conversations are retained.',
                'UNKNOWN':'No active listing verified. Check status before publishing again.'}[state]

    def inbox(self, client):
        who = client.card['signer']
        received = ignored = 0
        while True:
            with self.d.db() as db:
                after = db.execute('SELECT coalesce(max(seq),0) FROM sd_inbound WHERE owner=?',(who,)).fetchone()[0]
            page = client.call('INBOX',dict(after=after))
            with self.d.db() as db:
                db.execute('BEGIN IMMEDIATE')
                for row in page['messages']:
                    doc,seq = row['message'],row['sequence']
                    p.require(seq==after+1,'shared_delivery_gap')
                    after = seq
                    v = doc['value']
                    thread = v['case']
                    try:
                        if v['body']['kind']=='REQUEST':
                            ad = self.listing(db,who,v['listing'],own=True)
                            events = {}
                        else:
                            ad,events = self.history(db,who,thread)
                        kind = validate(ad,events,doc)
                        if kind!='MESSAGE':
                            p.require(not db.execute('SELECT 1 FROM sd_mail WHERE owner=? AND thread=? AND stage=?',
                                                     (who,thread,kind)).fetchone(), 'shared_stage_repeated')
                    except (ValueError, KeyError, TypeError):
                        # An incompatible but signed message cannot starve other conversations.
                        db.execute('INSERT INTO sd_inbound VALUES(?,?,?,0)',(who,seq,p.digest(doc)))
                        ignored += 1
                        continue
                    db.execute('INSERT INTO sd_mail VALUES(?,?,?,?,0,?,?,?)',
                               (who,p.digest(doc),thread,kind,p.raw(doc),'RECEIVED',seq))
                    db.execute('INSERT INTO sd_inbound VALUES(?,?,?,1)',(who,seq,p.digest(doc)))
                    received += 1
            if not page['next']:
                break
        return f'New verified messages: {received}. Incompatible messages ignored: {ignored}.'

    def prepare(self,db,client,op,value):
        who = client.card['signer']
        if op=='shared_retry':
            p.shape(value,'action id')
            row = db.execute("SELECT signed,thread FROM sd_mail WHERE owner=? AND mid=? AND outgoing=1 "
                             "AND status='UNKNOWN'",(who,value['id'])).fetchone()
            p.require(row, 'shared_no_pending')
            self.history(db,who,row[1])
            doc = json.loads(row[0])
            p.require(p.digest(doc)==value['id'], 'shared_original')
            return doc
        if op=='shared_send':
            p.shape(value,'action listing quantity text')
            key = value['listing']
            ad = self.listing(db,who,key,own=False)
            events = {}
            thread = fresh()
            peer = ad['value']['owner']['signer']
            for raw, in db.execute("SELECT signed FROM sd_mail WHERE owner=? AND stage='REQUEST' "
                                   "AND outgoing=1 AND status='UNKNOWN'",(who,)):
                p.require(json.loads(raw)['value']['listing']!=key, 'shared_resolve_first')
            body = dict(kind='REQUEST',quantity=value['quantity'],text=value['text'].strip())
        else:
            thread = value['case']
            ad,events = self.history(db,who,thread)
            req = events['REQUEST']
            q = req['value']
            key = q['listing']
            seller = q['recipient']
            selling = seller==who
            peer = q['sender']['signer'] if selling else seller
            units = q['body']['quantity']
            if op=='shared_reply':
                p.shape(value,'action case text')
                body = dict(kind='MESSAGE',text=value['text'].strip())
            elif op=='shared_quote':
                p.shape(value,'action case total_minor')
                cents = value['total_minor']
                p.require(selling and type(cents) is int and cents>0, 'shared_seller_quote')
                quote = dict(request=p.digest(req),quantity=units,total_minor=cents,currency='GAME_EUR')
                body = dict(kind='MESSAGE',text=f'Total: {cents//100}.{cents%100:02} GAME EUR.',quote=quote)
            elif op=='shared_approve':
                p.shape(value,'action case quote')
                p.require(not selling and 'QUOTE' in events and value['quote']==p.digest(events['QUOTE']),
                          'shared_quote_changed')
                body = dict(kind='MESSAGE',accept=value['quote'],text='Quote approved. Please confirm availability.')
            else:
                p.shape(value,'action case')
                p.require(op=='shared_confirm' and selling, 'shared_seller_only')
                body = dict(kind='CONFIRMED',text='Reservation confirmed by the provider.',
                            quantity=units,request=p.digest(req))
                if ad['value']['descriptor'].get('quote_required'):
                    p.require('ACCEPT' in events, 'shared_no_approval')
                    body['approval'] = p.digest(events['ACCEPT'])
        signed = p.sign(self.store,wire.DOCUMENT,dict(sender=client.card,recipient=peer,
                        listing=key,case=thread,id=fresh(),body=body))
        kind = validate(ad,events,signed)
        p.require(kind=='MESSAGE' or kind not in events, 'shared_stage_complete')
        # This unique, durable seller record is the reservation. Delivery is a separate event.
        db.execute("INSERT INTO sd_mail VALUES(?,?,?,?,1,?,'UNKNOWN',NULL)",
                   (who,p.digest(signed),thread,kind,p.raw(signed)))
        return signed

    def deliver(self, client, op, value):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            signed = self.prepare(db,client,op,value)
        status = 'UNKNOWN'
        try:
            client.call('SEND',dict(message=signed))
            status = 'DELIVERED'
        except ValueError as exc:
            if exc.args==('shared_refused',):
                status = 'REFUSED'
            raise
        finally:
            if status!='UNKNOWN':
                with self.d.db() as db:
                    db.execute('UPDATE sd_mail SET status=? WHERE owner=? AND mid=?',
                               (status,client.card['signer'],p.digest(signed)))
        return ('Signed provider confirmation delivered.' if stage(signed['value']['body'])=='CONFIRMED'
                else 'Delivered to the recipient’s mailbox. Delivery alone does not reserve anything.')

    def command(self,value):
        with self.lock:
            try:
                client = self.client()
                op = value['action']
                if op in ('shared_search','shared_publish','shared_status','shared_withdraw'):
                    self.notice = self.catalogue(client,op,value)
                elif op=='shared_inbox':
                    p.shape(value,'action')
                    self.notice = self.inbox(client)
                else:
                    self.notice = self.deliver(client,op,value)
                self.available = True
            except (OSError,EOFError,ValueError,KeyError,TypeError,AttributeError) as exc:
                self.available = False
                self.notice = ('Directory declined the request.' if exc.args==('shared_refused',)
                               else 'No new result verified. Review saved documents and listing status.')
                raise ValueError('public_shared_directory') from exc
