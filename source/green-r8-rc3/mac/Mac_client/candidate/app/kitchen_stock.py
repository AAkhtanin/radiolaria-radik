"""Installation-owned mushroom inventory, signed receipts and atomic prepayment reservations."""
from contextlib import closing, contextmanager
import fcntl
import json
import os
import secrets
import sqlite3
import stat
import sys
import threading
import time
import uuid
from config import pilot_genesis as g
from . import public_documents as p

RECIPE = dict(version='green.kitchen.recipe.v01', item='mushroom', ingredient='mushrooms',
              unit='portion', per_item=2)
RECIPE_SHA = p.digest(RECIPE)
VERSION = 'green.kitchen_stock.receipt.v01'
BAG = dict(version='green.kitchen.bag.v01',product='Wheat flour',unit='1 kg bag')
BAG_SHA = p.digest(BAG)
LIMIT = 2**31-1

def require(test, reason):
    p.require(test, 'stock_'+reason)

def owned(path):
    info=path.lstat()
    require(path.resolve()==path and stat.S_ISREG(info.st_mode) and info.st_nlink==1
            and info.st_uid==os.getuid() and not info.st_mode & 0o022,'unsafe_file')

def trace_span(kind, sequence, receipt_sha, start, end):
    attr=lambda k,v:dict(key=k,value=dict(stringValue=v))
    span=dict(traceId=secrets.token_hex(16),spanId=secrets.token_hex(8),name='kitchen.stock.'+kind.lower(),
              kind=1,startTimeUnixNano=str(start),endTimeUnixNano=str(end),attributes=[
                  attr('radik.receipt.sha256',receipt_sha),attr('radik.stock.sequence',str(sequence)),
                  attr('radik.observation.boundary','SQL transaction and signed receipt, before COMMIT')])
    return dict(resourceSpans=[dict(resource=dict(attributes=[attr('service.name','green.kitchen.stock')]),
                scopeSpans=[dict(scope=dict(name='green.kitchen.stock'),spans=[span])])])

class KitchenStock:
    def __init__(self,home,project,build,supplier_peer):
        self.home,self.project,self.build,self.peer=home,project,build,supplier_peer
        self.path=home.folder/'kitchen-stock.sqlite'
        self.lock_path=home.folder/'kitchen-stock-admission.lock'
        self.checked={}
        self.cache_lock=threading.Lock()

    def admission_lock(self,exclusive=False):
        fd=os.open(self.lock_path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            owned(self.lock_path)
            require(os.path.samestat(os.fstat(fd),self.lock_path.stat()),'lock_identity_changed')
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB if exclusive else fcntl.LOCK_SH)
        except BaseException:
            os.close(fd)
            raise
        return fd

    @contextmanager
    def db(self):
        require(self.path.is_file(),'not_enrolled')
        owned(self.path)
        with closing(sqlite3.connect(self.path,timeout=15,isolation_level=None)) as db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA trusted_schema=OFF')
            yield db

    def binding(self):
        require(not self.path.is_symlink(),'unsafe_file')
        if not self.path.exists():return None
        with self.db() as db:
            row=db.execute('SELECT installation,recipe FROM management WHERE id=1').fetchone()
        local=json.loads(g.read(self.project,g.GENESIS))['installation_id']
        if row==(local,BAG_SHA):
            # Bag-only enrollment must never create mushroom checkout permission.
            with self.db() as db:
                require(not db.execute('SELECT 1 FROM entries').fetchone(),'unexpected_checkout_history')
            return None
        require(row==(local,RECIPE_SHA),'managed_installation_or_recipe_changed')
        return dict(version='green.kitchen_stock.binding.v01',installation=row[0],recipe_sha256=row[1])

    def grant(self):
        identity=self.peer.kitchen_identity()
        local=json.loads(g.read(self.project,g.GENESIS))['installation_id']
        require(identity['installation']==local,'foreign_kitchen')
        current=self.binding()
        if current:return current
        try:fd=self.admission_lock(exclusive=True)
        except BlockingIOError:raise ValueError('stock_close_unmanaged_pizzeria_before_enrollment') from None
        try:
            if self.path.exists() and self.binding():return self.binding()
            # Earlier merchant invitations can outlive their local UI. Do not enroll
            # while a bank can still accept an outstanding unmanaged membership.
            for room in (self.home.folder.parent/'shared_training_worlds').glob('*/admission.json'):
                folder=room.parent
                if (folder/'view.json').is_file() and json.loads(g.read(folder,'view.json'))['role']=='pizzeria':
                    previous=json.loads(g.read(folder,'admission.json'))['invitation']['value']
                    require(previous['until']<=int(time.time()),'prior_merchant_membership_still_current')
            if self.path.exists():
                with self.db() as db,self.peer.lock:
                    db.execute('BEGIN IMMEDIATE')
                    require(self.peer.kitchen_identity()==identity and not db.execute('SELECT 1 FROM entries').fetchone(),
                            'current_owner_changed')
                    require(db.execute('UPDATE management SET recipe=? WHERE id=1 AND installation=? AND recipe=?',
                                       (RECIPE_SHA,local,BAG_SHA)).rowcount==1,'managed_installation_or_recipe_changed')
                    db.commit()
                return self.binding()
            tmp=self.path.with_name('kitchen-stock-init-'+uuid.uuid4().hex+'.sqlite')
            handle=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(handle)
            try:
                with closing(sqlite3.connect(tmp,isolation_level=None)) as db:
                    db.execute('PRAGMA synchronous=FULL')
                    db.execute('BEGIN IMMEDIATE')
                    self.create_store(db,local,RECIPE_SHA)
                    db.commit()
                sys.audit('radik.kitchen_stock.before_publish','GRANT',identity['installation'])
                with self.peer.lock:
                    require(self.peer.kitchen_identity()==identity,'current_owner_changed')
                    os.replace(tmp,self.path)
                directory=os.open(self.path.parent,os.O_DIRECTORY|os.O_RDONLY)
                try:os.fsync(directory)
                finally:os.close(directory)
            finally:tmp.unlink(missing_ok=True)
        finally:os.close(fd)
        return self.binding()

    def enable_bags(self,owner):
        local=json.loads(g.read(self.project,g.GENESIS))['installation_id']
        require(owner['installation']==local,'foreign_kitchen')
        fd=self.admission_lock(exclusive=True)
        try:
            if not self.path.exists():
                tmp=self.path.with_name('kitchen-stock-init-'+uuid.uuid4().hex+'.sqlite')
                handle=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                os.close(handle)
                try:
                    with closing(sqlite3.connect(tmp,isolation_level=None)) as db:
                        db.execute('PRAGMA synchronous=FULL')
                        db.execute('BEGIN IMMEDIATE')
                        self.create_store(db,local,BAG_SHA)
                        db.commit()
                    require(not self.path.exists() and not self.path.is_symlink(),'unsafe_file')
                    os.replace(tmp,self.path)
                    directory=os.open(self.path.parent,os.O_DIRECTORY|os.O_RDONLY)
                    try:os.fsync(directory)
                    finally:os.close(directory)
                finally:tmp.unlink(missing_ok=True)
            self.binding()
            with self.db() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('CREATE TABLE IF NOT EXISTS pickup_transfers(id TEXT PRIMARY KEY, lot TEXT UNIQUE, body BLOB NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS pickup_steps(seq INTEGER PRIMARY KEY, id TEXT, kind TEXT, body BLOB NOT NULL, digest TEXT UNIQUE)')
                db.execute('CREATE TABLE IF NOT EXISTS pickup_entries(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, input BLOB NOT NULL, receipt BLOB NOT NULL, digest TEXT UNIQUE, delta INTEGER, received INTEGER, trace BLOB NOT NULL)')
                db.commit()
        finally:os.close(fd)

    @staticmethod
    def create_store(db,local,recipe):
        db.execute('CREATE TABLE management(id INTEGER PRIMARY KEY CHECK(id=1),installation TEXT NOT NULL,recipe TEXT NOT NULL)')
        db.execute('CREATE TABLE entries(seq INTEGER PRIMARY KEY,kind TEXT NOT NULL,id TEXT NOT NULL,input BLOB NOT NULL,receipt BLOB NOT NULL,receipt_sha TEXT NOT NULL UNIQUE,received INTEGER NOT NULL,reserved INTEGER NOT NULL,trace BLOB NOT NULL,UNIQUE(kind,id))')
        db.execute('INSERT INTO management VALUES(1,?,?)',(local,recipe))

    def verified_receipt(self,enc,sha):
        require(p.digest(enc)==sha,'receipt_bytes_changed')
        with self.cache_lock:
            previous=self.checked.get(sha)
        if previous is None:
            body=self.peer.verify_kitchen_receipt(enc)
            require(body['version']==VERSION and body['recipe_sha256']==RECIPE_SHA,'receipt_policy_changed')
            previous=p.raw(body)
            with self.cache_lock:self.checked[sha]=previous
        return json.loads(previous)

    def entry(self,row):
        original,encoded,digest=row
        receipt=json.loads(encoded)
        body=self.verified_receipt(receipt,digest)
        require(p.digest(json.loads(original))==body['input_sha256'],'receipt_input_changed')
        return dict(input=json.loads(original),receipt=receipt,receipt_sha256=digest,body=body)

    def accept(self,delivery_id, *, current=None):
        p.digest_format(delivery_id)
        original=self.peer.verified(delivery_id)
        require(original['delivery_id']==delivery_id and original['ingredient']==RECIPE['ingredient']
                and original['unit']==RECIPE['unit'] and type(original['quantity']) is int and 0<original['quantity']<=LIMIT,
                'delivery_material')
        p.digest_format(original['document_sha256'])
        return self.record('ACCEPT_DELIVERY',delivery_id,original,original['quantity'],current=current)

    def reserve(self,order_id,quantity=1):
        require(type(order_id) is str and str(uuid.UUID(order_id))==order_id and type(quantity) is int and 1<=quantity<=6,
                'local_order')
        original=dict(version='green.kitchen_stock.local_order.v01',order_id=order_id,item=RECIPE['item'],quantity=quantity)
        return self.record('RESERVE_ORDER',order_id,original,RECIPE['per_item']*quantity)

    def reserve_shared(self,order,source_sha,binding):
        from . import checkout_protocol as pay
        pay.validate_order(order)
        require(order['version']==pay.SHARED_CART_VERSION and self.binding()==binding,'managed_checkout_binding')
        p.digest_format(source_sha)
        portions=shared_portions(order)
        original=dict(version='green.kitchen_stock.confirmed_order.v01',order=order,source_sha256=source_sha)
        return self.record('RESERVE_ORDER',order['order_id'],original,portions)

    def record(self,kind,ident,original,portions, *, current=None):
        require(type(portions) is int and 0<portions<=LIMIT,'portion_count')
        binding=self.binding()
        require(binding is not None,'not_enrolled')
        with self.db() as db:
            known=db.execute('SELECT input,receipt,receipt_sha FROM entries WHERE kind=? AND id=?',(kind,ident)).fetchone()
            if known:
                require(bytes(known[0])==p.raw(original),'same_event_changed_content')
                row=self.entry(known)
                require(row['body']['kitchen_installation']==binding['installation'] and row['body']['event_id']==ident and
                        row['body']['operation']==kind,'original_receipt_binding')
                return row
        who=self.peer.kitchen_identity()
        with self.db() as db:
            sys.audit('radik.kitchen_stock.before_begin',kind,ident)
            start=time.time_ns()
            db.execute('BEGIN IMMEDIATE')
            try:
                if current is not None:current()
                managed=db.execute('SELECT installation,recipe FROM management WHERE id=1').fetchone()
                require(managed==(who['installation'],RECIPE_SHA),'foreign_kitchen')
                old=db.execute('SELECT input,receipt,receipt_sha FROM entries WHERE kind=? AND id=?',(kind,ident)).fetchone()
                if old is not None:
                    require(bytes(old[0])==p.raw(original),'same_event_changed_content')
                    result=self.entry(old)
                    db.commit()
                    return result
                previous=db.execute('SELECT seq,received,reserved,input,receipt,receipt_sha FROM entries ORDER BY seq DESC LIMIT 1').fetchone()
                seq,received,reserved=previous[:3] if previous else (0,0,0)
                if previous:
                    head=self.entry(previous[3:])['body']
                    require((head['sequence'],head['received'],head['reserved'])==(seq,received,reserved),'changed_ledger_head')
                require(0<=reserved<=received<=LIMIT,'invalid_totals')
                reason=None
                if kind=='ACCEPT_DELIVERY':
                    require(original['kitchen_installation']==who['installation'] and original['kitchen_root']==who['root'],
                            'foreign_delivery')
                    received+=portions;require(received<=LIMIT,'portion_overflow')
                    state='DELIVERY_ACCEPTED'
                elif received-reserved>=portions:
                    reserved+=portions;state='RESERVED'
                else:
                    state='REFUSED';reason='insufficient_mushroom_portions'
                body=dict(version=VERSION,operation=kind,state=state,event_id=ident,input_sha256=p.digest(original),
                          kitchen_installation=who['installation'],kitchen_root=who['root'],recipe_sha256=RECIPE_SHA,
                          ingredient=RECIPE['ingredient'],unit=RECIPE['unit'],portions=portions,received=received,
                          available=received-reserved,reserved=reserved,reason=reason,sequence=seq+1)
                require(self.peer.kitchen_identity()==who,'current_owner_changed')
                receipt=self.peer.sign_kitchen_receipt(body)
                digest=p.digest(receipt)
                require(self.verified_receipt(receipt,digest)==body,'signer_changed_body')
                record=(p.raw(original),p.raw(receipt),digest)
                span=trace_span(kind,seq+1,digest,start,time.time_ns())
                db.execute('INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?)',(seq+1,kind,ident,*record,received,reserved,p.raw(span)))
                sys.audit('radik.kitchen_stock.before_commit',kind,ident)
                with self.peer.lock:
                    require(self.peer.kitchen_identity()==who,'current_owner_changed')
                    if original.get('version')=='green.kitchen_stock.confirmed_order.v01':
                        require(int(time.time())<original['order']['valid_until'],'confirmed_order_expired')
                    if kind=='ACCEPT_DELIVERY':
                        self.peer.require_checked_receive(ident)
                    if current is not None:current()
                    db.commit()
            except BaseException:db.rollback();raise
        sys.audit('radik.kitchen_stock.after_commit',kind,ident)
        return self.entry(record)

    def lookup_delivery(self,delivery_id):
        p.digest_format(delivery_id)
        if not self.binding():
            return None
        with self.db() as db:
            row=db.execute("SELECT input,receipt,receipt_sha FROM entries WHERE kind='ACCEPT_DELIVERY' AND id=?",
                           (delivery_id,)).fetchone()
        if row is None:
            return None
        result=self.entry(row)
        require(result['body']['event_id']==delivery_id and result['body']['operation']=='ACCEPT_DELIVERY'
                and result['body']['kitchen_installation']==self.binding()['installation'],'original_receipt_binding')
        return result

    def lookup_order(self,order_id):
        with self.db() as db:
            row=db.execute("SELECT input,receipt,receipt_sha FROM entries WHERE kind='RESERVE_ORDER' AND id=?",(order_id,)).fetchone()
        require(row is not None,'order_not_found')
        result=self.entry(row)
        require(result['body']['event_id']==order_id and result['body']['operation']=='RESERVE_ORDER'
                and result['body']['kitchen_installation']==self.binding()['installation'],'original_receipt_binding')
        return result

    def snapshot(self):
        binding=self.binding()
        out=dict(managed=bool(binding),kitchen=binding,recipe=RECIPE.copy(),received=0,available=0,reserved=0,
                 deliveries=[],orders=[],traces=[])
        if binding:
            with self.db() as db:
                for seq,kind,key,source,receipt,digest,received,reserved,span in db.execute('SELECT * FROM entries ORDER BY seq'):
                    row=self.entry((source,receipt,digest));body=row['body']
                    expected_received=out['received']+(body['portions'] if body['state']=='DELIVERY_ACCEPTED' else 0)
                    expected_reserved=out['reserved']+(body['portions'] if body['state']=='RESERVED' else 0)
                    require((received,reserved)==(expected_received,expected_reserved) and body['available']==received-reserved
                            and seq==len(out['traces'])+1,'stored_balance_changed')
                    require(body['sequence']==seq and body['operation']==kind and body['event_id']==key
                            and body['kitchen_installation']==binding['installation'] and (received,reserved)==(body['received'],body['reserved']),
                            'stored_history_changed')
                    out['deliveries' if kind=='ACCEPT_DELIVERY' else 'orders'].append(row)
                    out.update(received=received,reserved=reserved,available=received-reserved)
                    out['traces'].append(json.loads(span))
        return out

def shared_portions(order):
    quantity=sum(line['quantity'] for line in order['lines'] if line['item']=='mushroom')
    return RECIPE['per_item']*quantity
