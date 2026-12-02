"""Bank-owned SQLite reservation/outcome ledger. Contains only simulated game data."""
import json
import os
from pathlib import Path
import sqlite3
import stat
import time
from . import checkout_protocol as p
c=p.c


def text(value):return c.canonical(value).decode()


class Ledger:
    def __init__(self,folder,run_id,initial_bank_keys,*,initial_balance_minor,require_existing=False,quote_cart=False,shared=False):
        self.folder,self.run_id,self.initial_bank_keys=Path(folder),run_id,initial_bank_keys
        self.initial_balance_minor=initial_balance_minor
        self.policy=p.SHARED_CART_POLICY if shared else p.QUOTE_CART_POLICY if quote_cart else p.POLICY
        self.quote_cart=quote_cart
        self.path=self.folder/'game_ledger.sqlite'
        c.require(not self.path.is_symlink(),'game_ledger_symlink')
        c.require(not require_existing or self.path.is_file(),'game_restart_ledger_missing_no_reset')
        if self.path.exists():
            info=self.path.stat()
            c.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid(),'game_ledger_owned_regular')
        self.db=sqlite3.connect(self.path,isolation_level=None)
        self.db.execute('PRAGMA journal_mode=DELETE');self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS genesis(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY CHECK(id=1),balance INTEGER NOT NULL CHECK(balance>=0));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,sha TEXT NOT NULL,body TEXT NOT NULL,state TEXT NOT NULL,
            receipt TEXT,native_proof TEXT,decision TEXT,reservation TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS debits(order_id TEXT PRIMARY KEY REFERENCES orders(id),amount INTEGER NOT NULL CHECK(amount>0));
        CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY,kind TEXT NOT NULL,order_id TEXT,body TEXT NOT NULL);''')
        genesis=dict(version='green.checkout_private_ledger.v01',run_id=run_id,policy=self.policy,initial_bank_keys=initial_bank_keys,initial_balance_minor=initial_balance_minor)
        self.db.execute('CREATE TABLE IF NOT EXISTS merchant_statements(order_id TEXT PRIMARY KEY REFERENCES orders(id),body TEXT NOT NULL)')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT body FROM genesis WHERE id=1').fetchone()
            if row is None:
                c.require(not require_existing,'game_restart_genesis_missing_no_reset')
                c.require(self.db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]==0,'game_missing_genesis')
                self.db.execute('INSERT INTO genesis VALUES(1,?)',(text(genesis),))
                self.db.execute('INSERT INTO account VALUES(1,?)',(self.initial_balance_minor,))
            else:c.require(row[0]==text(genesis),'game_ledger_genesis_changed')
            self.validate();self.db.commit()
        except BaseException:self.db.rollback();raise
        fd=os.open(self.folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    def validate(self):
        balance=self.db.execute('SELECT balance FROM account WHERE id=1').fetchone()[0]
        total,count=self.db.execute('SELECT COALESCE(SUM(amount),0),COUNT(*) FROM debits').fetchone()
        c.require(balance==self.initial_balance_minor-total and 0<=count<=self.policy['max_debits']
            and 0<=total<=self.policy['max_total_debit_minor'],'game_ledger_accounting')
        c.require(not self.db.execute("SELECT 1 FROM debits d JOIN orders o ON o.id=d.order_id WHERE o.state!='POSTED'").fetchone(),
            'game_debit_outcome_join')
        return dict(balance_minor=balance,debits=count,total_debit_minor=total,currency=self.policy['currency'])
    def event(self,kind,order_id,body):
        self.db.execute('INSERT INTO events(kind,order_id,body) VALUES(?,?,?)',(kind,order_id,text(body)))
    def lookup(self,order):
        row=self.db.execute('SELECT sha,body,state,receipt,native_proof,decision,reservation FROM orders WHERE id=?',(order['order_id'],)).fetchone()
        if row is None:return None
        c.require(row[0]==c.sha(order) and row[1]==text(order),'game_order_id_conflict')
        return dict(state=row[2],receipt=None if row[3] is None else json.loads(row[3]),
            native_proof=None if row[4] is None else json.loads(row[4]),decision=row[5],reservation=row[6])
    def reserve(self,order):
        c.require(not self.db.in_transaction,'game_reservation_transaction')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.validate();existing=self.lookup(order)
            if existing is not None:self.db.commit();return existing
            p.validate_order(order)
            c.require(p.is_quote_cart(order)==self.quote_cart,'game_ledger_order_profile')
            c.require(self.db.execute('SELECT COUNT(*) FROM orders').fetchone()[0]<self.policy['max_orders'],'game_order_count_limit')
            ref='gamereservation:'+c.sha(dict(order=order,ledger=self.run_id))
            self.db.execute('INSERT INTO orders VALUES(?,?,?,?,NULL,NULL,NULL,?)',
                (order['order_id'],c.sha(order),text(order),'RESERVED',ref))
            self.event('RESERVED',order['order_id'],dict(reservation=ref,at=int(time.time())))
            self.db.commit();return None
        except BaseException:self.db.rollback();raise
    def post_provisional(self,job,body):
        c.require(self.db.in_transaction,'game_effect_requires_transaction')
        state=self.validate();c.require(state==job['before'],'game_executor_account_changed')
        order=job['order'];row=self.lookup(order)
        c.require(row and row['state']=='RESERVED','game_executor_reservation')
        c.require(state['balance_minor']>=order['amount_minor'] and state['debits']<self.policy['max_debits']
            and state['total_debit_minor']+order['amount_minor']<=self.policy['max_total_debit_minor'],'game_executor_funds_or_limits')
        self.db.execute('UPDATE account SET balance=balance-? WHERE id=1',(order['amount_minor'],))
        self.db.execute('INSERT INTO debits VALUES(?,?)',(order['order_id'],order['amount_minor']))
        self.db.execute("UPDATE orders SET state='POSTED',decision=? WHERE id=?",(body['root_decision_ref'],order['order_id']))
        if 'tariff_native' in job:
            from . import settlement_ledger
            settlement_ledger.write(self.db,order,job['tariff_scope'],job['tariff_native'])
        after=self.validate();c.require(after['balance_minor']==body['balance_after_minor'],'game_effect_readback')
        self.event('PROVISIONAL_DEBIT',order['order_id'],body)
        return after
    def finish(self,order,receipt,native_proof,decision):
        c.require(self.db.in_transaction,'game_outcome_atomic_transaction')
        state=receipt['value']['state']
        c.require(state in ('POSTED','REFUSED'),'game_outcome_state')
        self.db.execute('UPDATE orders SET state=?,receipt=?,native_proof=?,decision=? WHERE id=?',
            (state,text(receipt),None if native_proof is None else text(native_proof),decision,order['order_id']))
        self.event('DURABLE_OUTCOME',order['order_id'],dict(receipt_sha256=c.sha(receipt),state=state))
        self.validate()
    def unknown(self,order,code):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.lookup(order)
            if row is not None and row['state']=='RESERVED':
                self.db.execute("UPDATE orders SET state='UNKNOWN' WHERE id=?",(order['order_id'],))
                self.event('UNKNOWN_NO_RETRY',order['order_id'],dict(code=code))
            self.db.commit()
        except BaseException:self.db.rollback();raise
    def snapshot(self):
        state=self.validate()
        orders=[dict(order=json.loads(b),state=s,receipt=None if r is None else json.loads(r),
            native_proof=None if n is None else json.loads(n),reservation=z) for b,s,r,n,z in
            self.db.execute('SELECT body,state,receipt,native_proof,reservation FROM orders ORDER BY rowid')]
        return dict(version='green.game_ledger_snapshot.v01',run_id=self.run_id,account=state,orders=orders,
            events=[dict(sequence=i,kind=k,order_id=o,body=json.loads(b)) for i,k,o,b in
                self.db.execute('SELECT sequence,kind,order_id,body FROM events ORDER BY sequence')])
    def close(self):self.db.close()
