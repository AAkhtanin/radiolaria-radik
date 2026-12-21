"""Additional read-only public catalogue profile for the Green DRS process.

The roster-bound service.py continues serving private rooms. This listener
accepts self-identified local publishers. Display names do not confer identity.
"""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import signal
import sqlite3
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
for name, pin in json.loads((HERE/'service-inventory.json').read_bytes()).items():
    path = HERE/name
    if path.resolve() != path or not path.is_relative_to(HERE) or hashlib.sha256(path.read_bytes()).hexdigest() != pin:
        raise SystemExit('hosted_source_inventory_changed')
sys.path.insert(0,str(HERE))
from app import public_documents as p
import directory_root as native
from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver


class Catalogue:
    def __init__(self, store):
        self.store = store
        self.db = store/'listings.sqlite'
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE IF NOT EXISTS withdrawn(signer TEXT PRIMARY KEY,digest TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS ads(signer TEXT PRIMARY KEY,revision INTEGER NOT NULL,body BLOB NOT NULL)')

    def handle(self, op, data):
        with sqlite3.connect(self.db) as db:
            if op == 'PUBLISH':
                p.shape(data,'ad')
                ad = p.advertisement(data['ad'])
                signer = ad['endpoint']['signer']
                prior = db.execute('SELECT revision,body FROM ads WHERE signer=?',(signer,)).fetchone()
                body = p.raw(data['ad'])
                p.require(not prior or prior[0] < ad['revision'] or prior==(ad['revision'],body),
                          'public_revision_conflict')
                p.require(prior or db.execute('SELECT count(*) FROM ads').fetchone()[0] < 32,
                          'public_catalogue_capacity')
                review = native.root_review('root:green:portable_discovery','transaction:public_service:listing',
                    'candidate:listing:'+p.digest(data['ad']),'source:public_service:descriptor',
                    dict(signed_owner=True,metadata_only=True),dict(signer=signer,policy=ad['policy'],
                    revision=ad['revision'],digest=p.digest(data['ad'])),int(time.time()),
                    predicate='owner_signed_public_listing',window=(ad['issued'],ad['until']))
                p.require(review[2].decision=='ACCEPT','public_directory_root_refused')
                db.execute('INSERT OR REPLACE INTO ads VALUES(?,?,?)',(signer,ad['revision'],body))
                return dict(advertisement=p.digest(data['ad']),decision=review[2].decision_id)
            if op == 'WITHDRAW':
                p.shape(data,'card request')
                card=data['card']
                value=p.verify(card,'owner.withdraw_listing',data['request'])
                p.shape(value,'advertisement signer')
                prior=db.execute('SELECT body FROM ads WHERE signer=?',(card['signer'],)).fetchone()
                p.digest_format(value['advertisement'])
                p.require(value['signer']==card['signer'] and (prior is None or value['advertisement']==p.digest(json.loads(prior[0]))),
                          'public_withdrawal_join')
                # Retain the generation as a replay tombstone until the next signed revision.
                db.execute('INSERT OR REPLACE INTO withdrawn VALUES(?,?)',(card['signer'],value['advertisement']))
                return dict(withdrawn=value['advertisement'])
            p.require(op in ('INDEX','SEARCH','DOMAIN_SEARCH'),'public_operation_refused')
            rows=[]
            for body, in db.execute('SELECT body FROM ads ORDER BY signer'):
                entry = json.loads(body)
                descriptor = p.advertisement(entry,current=False)
                if db.execute('SELECT 1 FROM withdrawn WHERE signer=? AND digest=?',(descriptor['endpoint']['signer'],p.digest(entry))).fetchone():
                    continue
                capability=p.DOMAIN_CAPABILITY if op=='DOMAIN_SEARCH' else p.CAPABILITY
                if descriptor['capability']==capability and descriptor['issued']<=time.time()<descriptor['until']:
                    rows.append((entry,descriptor))
            if op == 'INDEX':
                p.shape(data,'')
                return dict(terms=sorted({term for _,v in rows for term in v['terms']}))
            p.shape(data,'terms')
            terms = data['terms']
            p.require(type(terms) is list and len(terms)<=24 and all(p.words(p.label(t,64))==[t] for t in terms),
                      'public_lookup_terms')
            # The native resolver receives hashes of advertised terms. The caller's
            # utterance and attachments never enter the directory or the seller.
            query_id='query:public_service:'+p.secrets.token_hex(16)
            with tempfile.TemporaryDirectory(dir=self.store) as tmp:
                drs=LocalDRS(Path(tmp))
                by_id={}
                for signed, record in rows:
                    key='offer:'+p.digest(signed)
                    resolver.write_semantic_record(drs,resolver.SemanticDRSRecordInput(record_id=key,
                        domain='GREEN_PUBLIC_SERVICE',content={'kind':'public_capability'},
                        semantic_keys=tuple(p.tag(term) for term in record['terms'])))
                    by_id[key]=signed
                result=resolver.resolve_semantic_candidates(drs,resolver.SemanticResolveQuery(query_id=query_id,
                    domain='GREEN_PUBLIC_SERVICE',semantic_terms=tuple(p.tag(t) for t in terms) or ('unmatched',),
                    content_filters={'kind':'public_capability'},require_root_review=True,max_candidates=32),layers=('work',))
                ids=[candidate.record_id for candidate in result.candidates]
                p.require(all(set(terms).intersection(by_id[key]['value']['terms']) for key in ids),'public_term_join')
            return dict(advertisements=[by_id[key] for key in ids],resolution=dict(query=query_id,records=ids,
                        report_sha256=p.digest(native.plain(result))))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--store',type=Path,required=True)
    args=parser.parse_args()
    root=args.store.absolute()
    p.require(root.resolve()==root and not root.is_relative_to(HERE),'public_directory_store')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/'owner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        card_file=root/'PUBLIC.json'
        port=json.loads(p.ident.read(card_file))['port'] if card_file.exists() else 0
        server=p.Listener(root/'identity','drs',Catalogue(root).handle,HERE,port=port)
        if card_file.exists():
            p.require(json.loads(p.ident.read(card_file))==server.card,'public_directory_binding')
        else:
            p.ident.save(card_file,server.card)
        stopped=threading.Event()
        signal.signal(signal.SIGTERM,lambda *_:stopped.set())
        signal.signal(signal.SIGINT,lambda *_:stopped.set())
        server.start()
        try:
            print(str(card_file),flush=True)
            stopped.wait()
        finally:
            server.close()


if __name__=='__main__':
    main()
