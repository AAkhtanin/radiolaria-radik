"""Owner-scoped, exact-byte supplier package installation and active selection."""
import base64
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from . import public_documents as p, supplier_package as package


def initialize(home):
    with home.db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS supplier_packages(
                archive_sha256 TEXT PRIMARY KEY, archive BLOB NOT NULL, receipt BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS supplier_package_preview(
                id INTEGER PRIMARY KEY CHECK(id=1), archive BLOB NOT NULL, info BLOB NOT NULL, exam BLOB);
        """)


def active(db):
    row = db.execute("SELECT body FROM config WHERE name='supplier_package_active'").fetchone()
    return json.loads(row[0]) if row else 'builtin'


def read_approved(db, digest, installation):
    p.digest_format(digest)
    row = db.execute('SELECT archive,receipt FROM supplier_packages WHERE archive_sha256=?', (digest,)).fetchone()
    p.require(row is not None, 'supplier_package_not_admitted')
    owner = db.execute("SELECT body FROM config WHERE name='owner'").fetchone()
    raw, receipt = row[0], json.loads(row[1])
    info = package.inspect_package(raw)
    p.require(owner and receipt['home_owner'] == json.loads(owner[0]) and receipt['installation'] == installation
              and receipt['schema'] == 'green.supplier.package_admission.v01' and receipt['implementation'] == info
              and receipt['owning_root'] == 'root:green:installation:'+installation
              and receipt['root_review']['result']['decision'] == 'ACCEPT'
              and receipt['root_review']['result']['decision_id'] == receipt['decision_id']
              and info['archive_sha256'] == digest and receipt['decision_id'] and receipt['exam']['passed'] is True
              and all(receipt['exam'][k] == v for k, v in info.items()), 'supplier_package_admission_changed')
    return raw, receipt


def serving_archive(path, installation, policy):
    path = Path(path)
    p.require(path.resolve(strict=True) == path and path.name == 'home.sqlite', 'supplier_package_store')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        digest = policy['implementation']['archive_sha256']
        p.require(active(db) == digest, 'supplier_package_selection_changed')
        raw, receipt = read_approved(db, digest, installation)
        p.require(receipt['implementation'] == policy['implementation'] and
                  p.digest(receipt) == policy['admission_sha256'], 'supplier_package_admission_changed')
        return raw


def preview(home, value):
    p.require(type(value) is str and 0 < len(value) <= 43692, 'supplier_package_size')
    raw = base64.b64decode(value, validate=True)
    info = package.inspect_package(raw)
    with home.db() as db:
        db.execute('INSERT OR REPLACE INTO supplier_package_preview VALUES(1,?,?,NULL)', (raw, p.raw(info)))
    return info


def pending(db, digest):
    p.digest_format(digest)
    row = db.execute('SELECT archive,info,exam FROM supplier_package_preview WHERE id=1').fetchone()
    p.require(row is not None, 'supplier_package_preview_required')
    info = package.inspect_package(row[0])
    p.require(info['archive_sha256'] == digest and row[1] == p.raw(info), 'supplier_package_preview_changed')
    return row[0], info, json.loads(row[2]) if row[2] else None


def examine(home, digest):
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        raw, _, _ = pending(db, digest)
        result = package.exam_package(raw)
        p.require(result.get('passed') is True, 'supplier_package_exam_refused')
        db.execute('UPDATE supplier_package_preview SET exam=? WHERE id=1', (p.raw(result),))
    return result


def admit(peer, digest):
    p.require((peer.project/'state/pilot_genesis_committed.json').is_file(), 'public_setup_required')
    installation = peer.installation()
    owner = peer.home.setting('owner')
    with peer.home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        raw, info, exam = pending(db, digest)
        p.require(exam and exam.get('passed') is True, 'supplier_package_exam_required')
        if db.execute('SELECT 1 FROM supplier_packages WHERE archive_sha256=?', (digest,)).fetchone():
            return read_approved(db, digest, installation)[1]
        review = peer._verify('package_admission', None, dict(archive=base64.b64encode(raw).decode('ascii'),
                            installation=installation, home_owner=owner, implementation=info, exam=exam))
        p.require(review['implementation']==info and review['exam']==exam and review['installation']==installation
                  and review['home_owner']==owner and review['decision_id'], 'supplier_package_review_binding')
        db.execute('INSERT INTO supplier_packages VALUES(?,?,?)', (digest, raw, p.raw(review)))
        return review


def activate(peer, digest):
    p.require(peer.process is None, 'supplier_disconnect_before_selection')
    with peer.home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        if digest != 'builtin':
            read_approved(db, digest, peer.installation())
        db.execute("INSERT OR REPLACE INTO config VALUES('supplier_package_active',?)", (p.raw(digest),))


def snapshot(home):
    with home.db() as db:
        db.execute('BEGIN')
        row = db.execute('SELECT info,exam FROM supplier_package_preview WHERE id=1').fetchone()
        installed = []
        for row_receipt, in db.execute('SELECT receipt FROM supplier_packages ORDER BY rowid'):
            receipt = json.loads(row_receipt)
            installed.append({k:receipt[k] for k in ('implementation','installation','home_owner','decision_id','owning_root')})
        return dict(preview=json.loads(row[0]) if row else None, exam=json.loads(row[1]) if row and row[1] else None,
                    installed=installed, active=active(db))
