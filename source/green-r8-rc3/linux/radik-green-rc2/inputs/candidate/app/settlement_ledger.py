"""One bank transaction records the fee allocation and its signed disposition."""
import json
import sqlite3
from . import checkout_protocol as p
c=p.c


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS tariff_scope(id INTEGER PRIMARY KEY CHECK(id=1), active TEXT);
    CREATE TABLE IF NOT EXISTS settlements(order_id TEXT PRIMARY KEY REFERENCES orders(id), applied TEXT NOT NULL,
        native TEXT NOT NULL, gross INTEGER NOT NULL, fee INTEGER NOT NULL, net INTEGER NOT NULL, signed TEXT,
        CHECK(gross>0 AND fee>=0 AND net>=0 AND gross=fee+net));
    CREATE TABLE IF NOT EXISTS movements(order_id TEXT NOT NULL REFERENCES settlements(order_id),
        account TEXT NOT NULL CHECK(account IN ('customer','merchant_payable','bank_fee_revenue')),
        minor INTEGER NOT NULL, PRIMARY KEY(order_id,account));
    """)


def write(db,order,scope,native):
    c.require(db.in_transaction and native['order_sha256']==c.sha(order) and order['amount_minor']==native['gross'],'tariff_atomic_subject')
    db.execute('INSERT INTO settlements VALUES(?,?,?,?,?,?,NULL)',(order['order_id'],c.canonical(scope).decode(),
        c.canonical(native).decode(),native['gross'],native['fee'],native['net']))
    entries=(('customer',-native['gross']),('merchant_payable',native['net']),('bank_fee_revenue',native['fee']))
    try:
        db.executemany('INSERT INTO movements VALUES(?,?,?)',[(order['order_id'],k,v) for k,v in entries])
    except sqlite3.IntegrityError as error:
        raise ValueError('tariff_posting_integrity_refused') from error
    check(db,order)


def check(db,order):
    row=db.execute('SELECT gross,fee,net FROM settlements WHERE order_id=?',(order['order_id'],)).fetchone()
    c.require(row is not None,'tariff_settlement_absent')
    gross,fee,net=row
    account=dict(db.execute('SELECT account,minor FROM movements WHERE order_id=?',(order['order_id'],)))
    debit=db.execute('SELECT amount FROM debits WHERE order_id=?',(order['order_id'],)).fetchone()
    c.require(debit==(gross,) and account==dict(customer=-gross,merchant_payable=net,bank_fee_revenue=fee)
              and gross==order['amount_minor'] and sum(account.values())==0,'tariff_unbalanced_posting')


def committed(db,order):
    check(db,order)
    row=db.execute('SELECT signed FROM settlements WHERE order_id=?',(order['order_id'],)).fetchone()
    c.require(row is not None and row[0] is not None,'tariff_signed_outcome_missing')
    return json.loads(row[0])
