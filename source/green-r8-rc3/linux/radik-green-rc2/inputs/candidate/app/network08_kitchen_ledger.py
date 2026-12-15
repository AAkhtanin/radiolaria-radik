"""Pizzeria-owned atomic simulated ticket, native proof and receipt ledger."""
import json
import os
import sqlite3
import stat
import time
from pathlib import Path
from . import network08_kitchen_protocol as k
c=k.c
text=lambda value:c.canonical(value).decode()


class Ledger:
    def __init__(self,folder,run_id,initial_keys,*,require_existing=False,second_order=False,quote_cart=False,shared=False):
        self.policy=k.policy(second_order,quote_cart=quote_cart,shared=shared)
        self.folder=Path(folder);self.path=self.folder/'kitchen_ledger.sqlite'
        c.require(not self.path.is_symlink(),'kitchen_ledger_symlink')
        c.require(not require_existing or self.path.is_file(),'kitchen_restart_missing_no_reset')
        if self.path.exists():
            info=self.path.stat()
            c.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid(),'kitchen_ledger_owned')
        self.db=sqlite3.connect(self.path,isolation_level=None)
        self.db.execute('PRAGMA journal_mode=DELETE');self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS genesis(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,fingerprint TEXT NOT NULL,body TEXT NOT NULL,
            bank_receipt TEXT NOT NULL,state TEXT NOT NULL,receipt TEXT,native_proof TEXT,reservation TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY,order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY,kind TEXT NOT NULL,order_id TEXT,body TEXT NOT NULL);''')
        genesis=dict(version='green.checkout_kitchen_ledger.v01',run_id=run_id,policy=self.policy,initial_kitchen_keys=initial_keys)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT body FROM genesis WHERE id=1').fetchone()
            if row is None:
                c.require(not require_existing,'kitchen_restart_genesis_missing')
                c.require(self.db.execute('SELECT count(*) FROM orders').fetchone()[0]==0,'kitchen_missing_genesis')
                self.db.execute('INSERT INTO genesis VALUES(1,?)',(text(genesis),))
            else:c.require(row[0]==text(genesis),'kitchen_genesis_changed')
            self.validate();self.db.commit()
        except BaseException:self.db.rollback();raise
        fd=os.open(self.folder,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    def validate(self):
        count=self.db.execute('SELECT count(*) FROM tickets').fetchone()[0]
        c.require(0<=count<=self.policy['max_tickets'],'kitchen_ticket_limit')
        c.require(not self.db.execute("SELECT 1 FROM tickets t JOIN orders o ON t.order_id=o.id WHERE o.state!='TICKET_ISSUED'").fetchone(),
            'kitchen_ticket_state_join')
        return dict(tickets=count,reservations=self.db.execute('SELECT count(*) FROM orders').fetchone()[0])
    def event(self,kind,order,body):
        self.db.execute('INSERT INTO events(kind,order_id,body) VALUES(?,?,?)',(kind,order['order_id'],text(body)))
    def lookup(self,order,bank_receipt):
        row=self.db.execute('SELECT fingerprint,body,bank_receipt,state,receipt,native_proof,reservation FROM orders WHERE id=?',
            (order['order_id'],)).fetchone()
        if row is None:return None
        c.require(row[:3]==(c.sha(dict(order=order,bank_receipt=bank_receipt)),text(order),text(bank_receipt)),
            'kitchen_order_id_conflict')
        return dict(state=row[3],receipt=None if row[4] is None else json.loads(row[4]),
            native_proof=None if row[5] is None else json.loads(row[5]),reservation=row[6])
    def reserve(self,order,bank_receipt):
        c.require(not self.db.in_transaction,'kitchen_reserve_transaction');self.db.execute('BEGIN IMMEDIATE')
        try:
            self.validate();old=self.lookup(order,bank_receipt)
            if old:self.db.commit();return old
            c.require(self.db.execute('SELECT count(*) FROM orders').fetchone()[0]<self.policy['max_tickets'],
                'kitchen_order_capacity')
            ref='kitchenreservation:'+c.sha(dict(order=order,bank_receipt=bank_receipt))
            self.db.execute('INSERT INTO orders VALUES(?,?,?,?,?,NULL,NULL,?)',
                (order['order_id'],c.sha(dict(order=order,bank_receipt=bank_receipt)),text(order),text(bank_receipt),'RESERVED',ref))
            self.event('RESERVED',order,dict(reservation=ref,at=int(time.time())));self.db.commit();return None
        except BaseException:self.db.rollback();raise
    def ticket_provisional(self,job,body):
        c.require(self.db.in_transaction and self.validate()==job['before'],'kitchen_executor_state')
        row=self.lookup(job['order'],job['bank_receipt']);c.require(row and row['state']=='RESERVED','kitchen_executor_reservation')
        c.require(self.validate()['tickets']<self.policy['max_tickets'],'kitchen_executor_limit')
        self.db.execute('INSERT INTO tickets VALUES(?,?,?)',(body['ticket_id'],job['order']['order_id'],text(body)))
        self.db.execute("UPDATE orders SET state='TICKET_ISSUED' WHERE id=?",(job['order']['order_id'],))
        self.event('PROVISIONAL_TICKET',job['order'],body);return self.validate()
    def finish(self,order,receipt,proof):
        c.require(self.db.in_transaction,'kitchen_finish_atomic')
        self.db.execute('UPDATE orders SET receipt=?,native_proof=? WHERE id=?',(text(receipt),text(proof),order['order_id']))
        self.event('DURABLE_TICKET_RECEIPT',order,dict(receipt_sha256=c.sha(receipt)));self.validate()
    def unknown(self,order,bank_receipt,reason):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self.lookup(order,bank_receipt)
            if old and old['state']=='RESERVED':
                self.db.execute("UPDATE orders SET state='UNKNOWN' WHERE id=?",(order['order_id'],))
                self.event('UNKNOWN_NO_RETRY',order,dict(reason=reason))
            self.db.commit()
        except BaseException:self.db.rollback();raise
    def snapshot(self):
        return dict(version='green.kitchen_ledger_snapshot.v01',counts=self.validate(),
            orders=[dict(order=json.loads(o),bank_receipt=json.loads(b),state=s,
                receipt=None if r is None else json.loads(r),native_proof=None if n is None else json.loads(n))
                for o,b,s,r,n in self.db.execute('SELECT body,bank_receipt,state,receipt,native_proof FROM orders ORDER BY rowid')],
            tickets=[dict(ticket_id=i,order_id=o,body=json.loads(b)) for i,o,b in self.db.execute('SELECT id,order_id,body FROM tickets')],
            events=[dict(sequence=i,kind=t,order_id=o,body=json.loads(b)) for i,t,o,b in self.db.execute('SELECT sequence,kind,order_id,body FROM events ORDER BY sequence')])
    def close(self):self.db.close()
