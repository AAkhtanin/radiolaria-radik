"""Owner controls and retained independent enrollment for the supplier document exchange."""
import json
import re
import http.client
import time
import subprocess
import uuid
from . import public_documents as p, supplier_peer_contract as stock
from . import supplier_package_store as packages
from .home_peer_manager import Laboratory, PINNED_ENTRY, local, validate_roster


class SupplierPeer(Laboratory):
    contract,package,archive=stock.CONTRACT,stock.PACKAGE,stock.ARCHIVE
    domain_folder,archive_file='domain-supplier','supplier.tar'

    def __init__(self,home,project,build):
        super().__init__(home,project,build)
        self.implementation=None
        packages.initialize(home)
        with home.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS supplier_enrollment(digest TEXT PRIMARY KEY,role TEXT NOT NULL,body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS supplier_delivery(id TEXT PRIMARY KEY,enrollment TEXT NOT NULL,body BLOB NOT NULL,summary BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS supplier_home_requests(turn TEXT PRIMARY KEY,delivery TEXT NOT NULL,enrollment TEXT NOT NULL,body BLOB NOT NULL);
            """)

            # SQLite DDL and the byte-for-byte copy share one writer transaction.
            # Preserve row order and every R3D state, including unanswered requests.
            db.execute('BEGIN IMMEDIATE')
            columns=[r[1] for r in db.execute('PRAGMA table_info(supplier_receives)')]
            old='id provider enrollment epoch question origin saved delivery state'.split()
            p.require(columns in ([],old,old+['proof']),'supplier_receive_schema')
            if columns==old:
                db.execute('ALTER TABLE supplier_receives RENAME TO migrating_receives')
            db.execute("""CREATE TABLE IF NOT EXISTS supplier_receives(
                id TEXT PRIMARY KEY, provider TEXT NOT NULL, enrollment TEXT NOT NULL, epoch TEXT NOT NULL,
                question BLOB NOT NULL, origin TEXT NOT NULL, saved BLOB, delivery TEXT,
                state TEXT NOT NULL CHECK(state IN ('UNKNOWN','VERIFIED','NOT_SENT','REFUSED')), proof BLOB,
                CHECK((saved IS NULL)=(delivery IS NULL)), CHECK(state!='VERIFIED' OR saved IS NOT NULL),
                CHECK((proof IS NOT NULL)=(state IN ('NOT_SENT','REFUSED'))),
                CHECK(proof IS NULL OR saved IS NULL))""")
            if columns==old:
                db.execute('INSERT INTO supplier_receives(rowid,'+','.join(old)+') SELECT rowid,* FROM migrating_receives')
                db.execute('DROP TABLE migrating_receives')
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS supplier_unresolved ON supplier_receives(provider)
                          WHERE state='UNKNOWN'""")

    def record(self,name,value):
        super().record(name.replace('last_lab_','supplier_'),value)

    def policy(self):
        return self.home.setting('supplier_policy')

    def installation(self):
        path=self.project/'state/pilot_genesis.json'
        p.require(path.resolve(strict=True)==path,'supplier_installation')
        return json.loads(path.read_bytes())['installation_id']

    def start(self,role,value):
        p.require(role in ('station','provider'),'supplier_role')
        value=dict(value)
        with self.lock:
            self._pair={}
            if 'pair' in value:
                pair=value.pop('pair')
                p.require(role=='provider' and pair['build']==self.build.identity and
                          pair['agreement']['supplier']['body']['supplier']['installation']==self.installation()
                          and value['release'] is False and value['list'] is True,'supplier_pair_policy')
                self._pair=dict(pair=pair)
            try:
                return super().start(role,value)
            finally:
                self._pair={}

    def package_action(self,op,value):
        with self.lock:
            if op=='stock_package_preview':return packages.preview(self.home,value)
            if op=='stock_package_exam':return packages.examine(self.home,value)
            if op=='stock_package_admit':return packages.admit(self,value)
            if op=='stock_package_activate':return packages.activate(self,value)
            raise ValueError('supplier_package_operation')

    def prepare_start(self,role,code):
        self.implementation=None
        self.package=stock.PACKAGE
        if role=='provider':
            with self.home.db() as db:
                db.execute('BEGIN')
                active=packages.active(db)
                if active!='builtin':
                    _,receipt=packages.read_approved(db,active,self.installation())
                    self.implementation=receipt['implementation']
                    self.package=self.implementation['package']
                    return dict(implementation=self.implementation,admission_sha256=p.digest(receipt),
                                package_store=str(self.home.path),**self._pair)
        p.require(not self._pair,'supplier_pair_independent_only')
        return super().prepare_start(role,code)

    def stop(self):
        with self.lock:
            super().stop()
            self.implementation=None
            self.package=stock.PACKAGE

    def enroll(self,roster):
        with self.lock:
            p.require(self.process is not None and self.roster is None,'supplier_peer_not_waiting')
            package=roster['package'] if self.role=='station' else self.package
            validate_roster(roster,self.role,self.card,self.until,contract=self.contract,package=package)
            if self.role=='provider':
                p.require(roster.get('implementation')==self.implementation,'supplier_provider_package_changed')
            self.package=package
            p.require(roster['peers'][self.role]['installation']==self.installation(),'supplier_own_card')
            super().enroll(roster)
            try:
                with self.home.db() as db:
                    db.execute('INSERT INTO supplier_enrollment VALUES(?,?,?)',(p.digest(roster),self.role,p.raw(roster)))
            except BaseException:
                self.stop()
                raise

    def _anchor(self,ref,role):
        with self.home.db() as db:
            row=db.execute('SELECT body FROM supplier_enrollment WHERE digest=? AND role=?',(ref,role)).fetchone()
        p.require(row is not None,'supplier_no_trusted_enrollment')
        roster=json.loads(row[0])
        p.require(p.digest(roster)==ref and roster['peers'][role]['installation']==self.installation(),'supplier_anchor_changed')
        stock.address(roster)
        return roster

    def _verify(self,kind,roster,body,*args):
        code=self.build.code_root
        script=code/'app/home_peer/supplier_readback.py'
        command=[str(code/'.venv-pilot/bin/python'),'-I','-S','-B','-c',PINNED_ENTRY,str(script),
                 json.loads(self.build.manifest_bytes)['pins']['app/home_peer/supplier_readback.py'],self.build.identity]
        data=p.raw(dict(check=kind,roster=roster,body=body,args=args))
        p.require(len(data)<=131072,'supplier_readback_size')
        result=subprocess.run(command,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              cwd=code,env=dict(PATH='/usr/bin:/bin',LANG='C',HOME=str(self.project)),close_fds=True)
        p.require(result.returncode==0 and len(result.stdout)<=131072,'supplier_readback_failed')
        checked=json.loads(result.stdout)
        p.require('verified' in checked,'supplier_invalid_original')
        return checked['verified']

    def _ready(self,role):
        p.require(self.role==role and self.process is not None and self.process.poll() is None and self.roster is not None
                  and time.time()<self.roster['until'],'supplier_peer_not_ready')
        return self._anchor(p.digest(self.roster),role)

    def kitchen_identity(self):
        with self.lock:
            station=self._ready('station')['peers']['station']
            return {key:station[key] for key in ('installation','root')}

    def issue(self,grant=None):
        with self.lock:
            roster=self._ready('provider')
            issued=local(self.folder,'issue' if grant is None else 'issue-pair',{} if grant is None else grant,roster['until'])
            summary=self._verify('original',roster,issued)
            p.require(self._ready('provider')==roster,'supplier_enrollment_changed')
            self.record('supplier_issued',summary)
            return summary

    def revoke_release(self):
        with self.lock:
            roster=self._ready('provider')
            policy=self.policy()
            pin=p.digest(policy)
            result=local(self.folder,'revoke-release',dict(policy_sha256=pin),roster['until'])
            p.require(result['policy_sha256']==pin and result['epoch']==policy['epoch']
                      and result['root']==roster['peers']['provider']['root'],'supplier_release_binding')
            self.record('supplier_release_revocation',result)

    def home_question(self, turn_id):
        turn = self.home.turn(turn_id)
        p.require(turn['status']=='HOME_MESSAGE' and turn['owner']==self.home.setting('owner')
                  and not turn['files'], 'supplier_home_question')
        return self.question(turn['submission'], turn_id, turn_id)

    def question(self, submission, case, message):
        return dict(schema='green.home.peer_question.v01', id=uuid.UUID(submission).hex,
                    case=case, message=message, quantity=2,
                    question_sha256=p.digest(dict(message=message, quantity=2, contract=self.contract)))

    def receive_home(self, turn_id, gate):
        question=self.home_question(turn_id)
        with self.lock:
            gate()
            roster=self._ready('station')
            with self.home.db() as db:
                self._no_pending(db, roster)
            result=self._receive(roster, question, home_turn=turn_id, gate=gate)
            return result, roster.get('implementation', {}).get('publisher') or 'Built-in mushroom supplier'

    def home_exchange(self, turn_id):
        question=self.home_question(turn_id)
        with self.home.db() as db:
            row=db.execute('SELECT delivery,enrollment,body FROM supplier_home_requests WHERE turn=?',
                           (turn_id,)).fetchone()
        p.require(row is not None,'supplier_home_document_missing')
        identity, enrollment, raw=row
        saved=json.loads(raw)
        roster=self._anchor(enrollment,'station')
        p.require(all(saved['request']['value'].get(k)==v for k,v in question.items()),'supplier_home_request_binding')
        summary=self._verify('exchange',roster,saved,self.installation())
        p.require(summary['delivery_id']==identity,'supplier_home_delivery_binding')
        return summary,saved

    def home_publisher(self, saved):
        roster=self._anchor(saved['request']['commitment']['manifest_hash'],'station')
        return roster.get('implementation', {}).get('publisher') or 'Built-in mushroom supplier'

    def require_current_home(self, saved):
        roster=self._ready('station')
        p.require(p.digest(roster)==saved['request']['commitment']['manifest_hash']
                  and time.time()<saved['offer']['value']['until'], 'supplier_home_offer_expired')

    @staticmethod
    def _request_id(value):
        p.require(type(value) is str and len(value) in (32,36),'supplier_receive_id')
        try:
            return uuid.UUID(value).hex
        except ValueError:
            raise ValueError('supplier_receive_id') from None

    def _stock_question(self, ident):
        case=p.digest(dict(owner=self.home.setting('owner'),conversation=self.home.setting('conversation')))
        message=p.digest(dict(case=case,submission=ident,contract=self.contract))
        return self.question(ident,case,message)

    @staticmethod
    def _no_pending(db, roster):
        previous=db.execute("SELECT 1 FROM supplier_receives WHERE provider=? AND state='UNKNOWN'",
                            (roster['peers']['provider']['installation'],)).fetchone()
        p.require(previous is None,'supplier_receive_unknown_no_retry')

    def receive(self,submission_id):
        # The operation belongs to Home. Neither an HTTP caller nor an epoch owns its retry policy.
        with self.lock:
            ident=self._request_id(submission_id)
            question=self._stock_question(ident)
            with self.home.db() as db:
                prior=db.execute('SELECT question,state,enrollment FROM supplier_receives WHERE id=?',(ident,)).fetchone()
            if prior:
                p.require(prior[0]==p.raw(question),'supplier_receive_conflict')
                p.require(prior[1]!='UNKNOWN','supplier_receive_unknown_no_retry')
                if prior[1] in ('REFUSED','NOT_SENT'):
                    self.check_receive(ident)
                    raise ValueError('supplier_receive_already_closed')
                p.require(not self.roster or p.digest(self.roster)==prior[2],'supplier_enrollment_changed')
                return self.check_receive(ident)
            roster=self._ready('station')
            provider=roster['peers']['provider']['installation']
            with self.home.db() as db:
                db.execute('BEGIN IMMEDIATE')
                self._no_pending(db,roster)
                # Commit uncertainty before handing the request to another process. A crash
                # anywhere past this boundary must never create a second right to dispatch.
                db.execute("""INSERT INTO supplier_receives
                          (id,provider,enrollment,epoch,question,origin,state)
                          VALUES(?,?,?,?,?,?,'UNKNOWN')""",
                          (ident,provider,p.digest(roster),self.folder.name,p.raw(question),self.build.identity))
            try:
                result=self._receive(roster,question,manual=True)
            except (OSError,http.client.HTTPException,ValueError) as error:
                raise ValueError('supplier_receive_unknown_no_retry') from error

            return result

    def _finish_stop(self, roster, question, proof, origin, previous='UNKNOWN'):
        result=self._verify('outcome',roster,proof,self.installation(),question,origin)
        state=result['state']
        p.require(state in ('REFUSED','NOT_SENT'),'supplier_invalid_stop')
        if previous!='UNKNOWN':
            p.require(previous==state,'supplier_receive_conflict')
            return result
        with self.home.db() as db:
            db.execute('BEGIN IMMEDIATE')
            changed=db.execute("""UPDATE supplier_receives SET state=?,proof=?
                                WHERE id=? AND question=? AND origin=? AND enrollment=? AND provider=?
                                AND state='UNKNOWN' AND saved IS NULL AND proof IS NULL""",
                               (state,p.raw(proof),question['id'],p.raw(question),origin,p.digest(roster),
                                roster['peers']['provider']['installation']))
            p.require(changed.rowcount==1,'supplier_receive_conflict')
        return result

    def check_receive(self,submission_id):
        """Reconcile only the original, locally retained signed exchange. Never call ask."""
        with self.lock:
            ident=self._request_id(submission_id)
            question=self._stock_question(ident)
            with self.home.db() as db:
                row=db.execute("""SELECT provider,enrollment,epoch,question,saved,delivery,state,origin,proof
                                  FROM supplier_receives WHERE id=?""",(ident,)).fetchone()
            p.require(row is not None,'supplier_receive_missing')
            provider,ref,epoch,body,raw,delivery,state,origin,proof=row
            roster=self._anchor(ref,'station')
            p.require(provider==roster['peers']['provider']['installation'] and body==p.raw(question),
                      'supplier_receive_conflict')
            if proof is not None:
                return self._finish_stop(roster,question,json.loads(proof),origin,state)
            if raw is None:
                # The station may have committed before its reply reached Home.
                # The path is reconstructed from the sealed question, never the caller.
                p.require(re.fullmatch('home-peer-[a-f0-9]{32}',epoch),'supplier_receive_epoch')
                path=self.project/epoch/('case-'+question['case'])/(ident+'.json')
                stop=path.with_suffix('.outcome')
                if stop.exists():
                    p.require(not path.exists() and stop.resolve()==stop and stop.is_file()
                              and stop.stat().st_size<=131072,'supplier_receive_conflict')
                    return self._finish_stop(roster,question,json.loads(p.ident.read(stop)),origin,state)
                p.require(path.resolve()==path and path.is_file() and path.stat().st_size<=131072,
                          'supplier_receive_original_unavailable')
                raw=p.ident.read(path)
                p.require(len(raw)<=131072,'supplier_receive_original_unavailable')
            saved=json.loads(raw)
            p.require(all(saved['request']['value'].get(k)==v for k,v in question.items()),'supplier_receive_binding')
            summary=self._verify('exchange',roster,saved,self.installation())
            p.require(delivery in (None,summary['delivery_id']),'supplier_receive_conflict')
            with self.home.db() as db:
                db.execute('BEGIN IMMEDIATE')
                if state=='VERIFIED':
                    old=db.execute('SELECT enrollment,summary FROM supplier_delivery WHERE id=?',(delivery,)).fetchone()
                    p.require(old==(ref,p.raw(summary)),'supplier_receive_conflict')
                    return summary
                self._retain(db,ref,saved,summary)
                changed=db.execute("""UPDATE supplier_receives SET state='VERIFIED',saved=?,delivery=?
                                      WHERE id=? AND provider=? AND enrollment=? AND question=?
                                      AND state='UNKNOWN' AND saved IS ?""",
                                   (p.raw(saved),summary['delivery_id'],ident,provider,ref,body,row[4]))
                p.require(changed.rowcount==1,'supplier_receive_conflict')
            return summary

    @staticmethod
    def _retain(db, enrollment, saved, summary):
        delivery=summary['delivery_id']
        db.execute('INSERT OR IGNORE INTO supplier_delivery VALUES(?,?,?,?)',
                   (delivery,enrollment,p.raw(saved),p.raw(summary)))
        row=db.execute('SELECT enrollment,summary FROM supplier_delivery WHERE id=?',(delivery,)).fetchone()
        p.require(row==(enrollment,p.raw(summary)),'supplier_conflicting_delivery')

    def _receive(self, roster, question, *, home_turn=None, gate=None, manual=False):
        saved=local(self.folder,'ask',dict(manual=question) if manual else question,roster['until'])
        if manual and 'outcome' in saved:
            return self._finish_stop(roster,question,saved,self.build.identity)
        p.require(all(saved['request']['value'][key]==v for key,v in question.items()),'supplier_receive_binding')
        summary=self._verify('exchange',roster,saved,self.installation())
        p.require(self._ready('station')==roster,'supplier_enrollment_changed')
        if gate:
            gate()
        delivery, enrollment=summary['delivery_id'],p.digest(roster)
        with self.home.db() as db:
            self._retain(db,enrollment,saved,summary)
            if manual:
                # A verified answer is durable; acknowledgement at the Home boundary is
                # separate. Losing the HTTP response must leave the operation unresolved.
                changed=db.execute("""UPDATE supplier_receives SET saved=?,delivery=?
                                      WHERE id=? AND enrollment=? AND question=? AND state='UNKNOWN'
                                      AND saved IS NULL""",
                                   (p.raw(saved),delivery,question['id'],enrollment,p.raw(question)))
                p.require(changed.rowcount==1,'supplier_receive_conflict')
            if home_turn:
                db.execute('INSERT OR IGNORE INTO supplier_home_requests VALUES(?,?,?,?)',
                           (home_turn,delivery,enrollment,p.raw(saved)))
                exact=db.execute('SELECT delivery,enrollment,body FROM supplier_home_requests WHERE turn=?',
                                 (home_turn,)).fetchone()
                p.require(exact==(delivery,enrollment,p.raw(saved)),'supplier_home_conflicting_answer')
        return summary

    def _retained(self,delivery_id):
        p.digest_format(delivery_id)
        with self.home.db() as db:
            row=db.execute('SELECT enrollment,body,summary FROM supplier_delivery WHERE id=?',(delivery_id,)).fetchone()
        p.require(row is not None,'supplier_delivery_missing')
        saved=json.loads(row[1])
        summary=self._verify('exchange',self._anchor(row[0],'station'),saved,self.installation())
        p.require(summary['delivery_id']==delivery_id and p.raw(summary)==row[2],'supplier_retained_delivery_changed')
        return summary,saved['offer']['value']['document']['delivery']

    def require_checked_receive(self, delivery_id):
        # One issued delivery per roster. An unresolved second read cannot
        # authorize a stock write, even if another tab already has the ID.
        with self.home.db() as db:
            blocked=db.execute('''SELECT 1 FROM supplier_receives r JOIN supplier_delivery d
                              ON r.enrollment=d.enrollment WHERE r.state='UNKNOWN' AND d.id=?''',
                              (delivery_id,)).fetchone()
        p.require(blocked is None,'supplier_receive_check_required')

    def verified(self,delivery_id):
        with self.lock:
            self.require_checked_receive(delivery_id)
            return self._retained(delivery_id)[0]

    def original(self,delivery_id):
        return self._retained(delivery_id)[1]

    def sign_kitchen_receipt(self,body):
        with self.lock:
            roster=self._ready('station')
            stock.receipt_value(roster,body)
            return local(self.folder,'stock-receipt',body,roster['until'])

    def verify_kitchen_receipt(self,envelope):
        ref=envelope['commitment']['manifest_hash']
        return self._verify('receipt',self._anchor(ref,'station'),envelope,self.installation())

    def snapshot(self):
        with self.lock:
            result=super().snapshot()
            with self.home.db() as db:
                rows=db.execute('SELECT summary FROM supplier_delivery ORDER BY rowid').fetchall()
                requests=db.execute("""SELECT id,provider,origin,delivery,state,proof,enrollment FROM supplier_receives
                    WHERE state='UNKNOWN' OR rowid IN (SELECT max(rowid) FROM supplier_receives GROUP BY provider)
                    ORDER BY rowid""").fetchall()
            result['receive_provider']=(self.roster['peers']['provider']['installation']
                                        if self.roster and self.role=='station' else None)
            result['receive_journal']=[dict(id=uid,provider=prov,origin=origin,delivery=did,state=status,
                   current=bool(self.roster and p.digest(self.roster)==ref),
                   reason=json.loads(proof)['outcome']['value']['reason'] if proof else None)
                   for uid,prov,origin,did,status,proof,ref in requests]
            revoked=self.home.setting('supplier_release_revocation')
            result['release_revocation']=revoked if revoked and revoked['epoch']==(result['policy'] or {}).get('epoch') else None
            result.update(packages=packages.snapshot(self.home),implementation=self.implementation,issued=self.home.setting('supplier_issued'),received=[json.loads(row[0]) for row in rows],
                          stop=self.home.setting('supplier_stop'))
            return result
