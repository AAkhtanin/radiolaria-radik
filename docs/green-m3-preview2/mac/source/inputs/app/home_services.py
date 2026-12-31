"""An installation's personal conversation and owner-scoped public responder."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
from contextlib import contextmanager
import time

from . import public_documents as p


def owned_folder(folder):
    folder.mkdir(exist_ok=True,mode=0o700)
    info=folder.lstat()
    p.require(folder.resolve()==folder and folder.is_dir() and info.st_uid==os.getuid()
              and info.st_mode & 0o022 == 0,'public_owned_folder')
    return folder


class Home:
    def __init__(self, parent, code):
        self.folder=owned_folder(parent/'Personal Green')
        self.code=code
        self.lock=threading.RLock()
        self.commands=threading.RLock()
        self.lookup_lock=threading.RLock()
        self.lookup_policy=None
        self.server=None
        self.active=None
        self.private_menu=None
        self.path=self.folder/'home.sqlite'
        p.require(not self.path.is_symlink(),'public_owned_database')
        with self.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS directory_reads(id TEXT PRIMARY KEY, action TEXT, started_ns INTEGER, ended_ns INTEGER, result TEXT);
                CREATE TABLE IF NOT EXISTS submissions(id TEXT PRIMARY KEY, digest TEXT NOT NULL, turn TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS config(name TEXT PRIMARY KEY,body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS turns(n INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS policy(revision INTEGER PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS carts(id TEXT PRIMARY KEY,body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS menu_reads(id TEXT PRIMARY KEY, binding BLOB NOT NULL, result TEXT);
                CREATE TABLE IF NOT EXISTS listed(id INTEGER PRIMARY KEY CHECK(id=1),ad BLOB NOT NULL);
            ''')
            db.execute("INSERT OR IGNORE INTO config VALUES('owner',?)",(p.raw(secrets.token_hex(16)),))
            db.execute("INSERT OR IGNORE INTO config VALUES('conversation',?)",(p.raw(secrets.token_hex(16)),))

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            yield db

    def setting(self,name):
        with self.db() as db:
            row=db.execute('SELECT body FROM config WHERE name=?',(name,)).fetchone()
        return json.loads(row[0]) if row else None

    def configure(self,card):
        p.endpoint(card)
        with self.db() as db:
            prior=self.setting('directory')
            p.require(not prior or prior==card,'public_directory_already_trusted')
            db.execute("INSERT OR IGNORE INTO config VALUES('directory',?)",(p.raw(card),))

    def directory(self,operation,data):
        card=self.setting('directory')
        p.require(card is not None,'public_directory_setup_required')
        entry=secrets.token_hex(16)
        with self.db() as db:
            db.execute('INSERT INTO directory_reads VALUES(?,?,?,NULL,NULL)',(entry,operation,time.time_ns()))
        outcome='UNCONFIRMED'
        try:
            result=p.request(card,operation,data)
            outcome='SIGNED_REPLY'
            return result
        except (OSError,EOFError) as error:
            outcome=type(error).__name__
            raise ValueError('public_directory_unreachable') from error
        finally:
            with self.db() as db:
                db.execute('UPDATE directory_reads SET ended_ns=?,result=? WHERE id=?',(time.time_ns(),outcome,entry))

    def listener(self):
        with self.lock:
            if self.server is None:
                self.server=p.Listener(self.folder/'merchant','pizzeria',self.serve,self.code)
                self.server.start()
            return self.server

    def start(self,value,*,sale=None):
        p.shape(value,'owner terms items list release duration_minutes')
        p.require(type(value['list']) is bool and type(value['release']) is bool and
                  type(value['duration_minutes']) is int and 1<=value['duration_minutes']<=720,
                  'public_owner_policy')
        owner=p.label(value['owner'],96)
        terms=sorted(set(p.words(p.label(value['terms'],256))))
        p.require(1<=len(terms)<=24,'public_service_terms')
        p.inventory(value['items'])
        if value['list']:
            p.require(self.setting('directory') is not None,'public_directory_setup_required')
        with self.lock, self.db() as db:
            self.listener()
            revision=db.execute('SELECT coalesce(max(revision),0)+1 FROM policy').fetchone()[0]
            doc=dict(revision=revision,currency='GAME_EUR',items=value['items'])
            if sale is not None:
                doc['sale']=sale
            now=int(time.time())
            decision=dict(owner_id=self.setting('owner'),revision=revision,scope=p.CAPABILITY,
                          list=value['list'],release=value['release'],issued=now,until=now+value['duration_minutes']*60,
                          menu_sha256=p.digest(doc),issuer=self.server.card['signer'])
            ad=p.sign(self.server.store,'owner.public_listing',dict(owner=owner,terms=terms,capability=p.CAPABILITY,
                      policy=p.digest(decision),endpoint=self.server.card,revision=revision,menu_sha256=p.digest(doc),
                      issued=now,until=decision['until']))
            p.advertisement(ad)
            # Reserve the revision durably before either external operation. An
            # uncertain publish must remain withdrawable under this owner key.
            state=dict(decision=decision,advertisement=ad,publication=None)
            db.execute('INSERT INTO policy VALUES(?,?)',(revision,p.raw(state)))
            # Immediately revoke the old direct read under the same responder lock.
            self.active=None
            self.private_menu=None
        self.withdraw_listed()
        if value['list']:
            with self.db() as db:
                db.execute('INSERT INTO listed VALUES(1,?)',(p.raw(ad),))
            result,receipt=self.directory('PUBLISH',dict(ad=ad))
            p.require(result['advertisement']==p.digest(ad),'public_publish_ack')
            state['publication']=receipt
            with self.db() as db:
                db.execute('UPDATE policy SET body=? WHERE revision=?',(p.raw(state),revision))
        with self.lock:
            self.private_menu=doc
            self.active=state

    def withdraw_listed(self):
        with self.db() as db:
            row=db.execute('SELECT ad FROM listed WHERE id=1').fetchone()
        if not row:
            return
        ad=json.loads(row[0])
        card=ad['value']['endpoint']
        request=p.sign(self.folder/'merchant','owner.withdraw_listing',dict(advertisement=p.digest(ad),
                       signer=card['signer']))
        result,_=self.directory('WITHDRAW',dict(card=card,request=request))
        p.require(result.get('withdrawn')==p.digest(ad),'public_withdrawal_join')
        with self.db() as db:
            db.execute('DELETE FROM listed WHERE id=1 AND ad=?',row)

    def serve(self,op,data):
        with self.lock:
            p.require(op=='READ' and self.active is not None,'public_service_stopped')
            active=self.active
            p.shape(data,'advertisement capability')
            ad=p.advertisement(active['advertisement'])
            p.require(active['decision']['release'] and data['capability']==ad['capability']
                      and data['advertisement']==p.digest(active['advertisement']),'public_read_not_granted')
            p.require(p.digest(self.private_menu)==ad['menu_sha256'],'public_current_menu_changed')
            return dict(document=self.private_menu)

    def stop(self):
        with self.lock:
            self.active=None
            self.private_menu=None
            server,self.server=self.server,None
        if server:
            server.close()
        self.withdraw_listed()

    def append(self,text,status,*,menu_read=None,**facts):
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute("SELECT id,body FROM turns WHERE json_extract(CAST(body AS TEXT),'$.thread') IS NULL ORDER BY n DESC LIMIT 1").fetchone()
            body=dict(conversation=self.setting('conversation'),owner=self.setting('owner'),text=text,status=status,
                      predecessor=prior[0] if prior else None,observed_ns=time.time_ns(),**facts)
            row_id=p.digest(body)
            if menu_read is not None:
                body['request']=menu_read
                row_id=p.digest(body)
                changed=db.execute('UPDATE menu_reads SET result=? WHERE id=? AND result IS NULL',
                                   (row_id,menu_read)).rowcount
                p.require(changed==1,'public_menu_request_already_closed')
            db.execute('INSERT INTO turns(id,body) VALUES(?,?)',(row_id,p.raw(body)))
        return row_id

    def turn(self,identity):
        with self.db() as db:
            row=db.execute('SELECT body FROM turns WHERE id=?',(p.digest_format(identity),)).fetchone()
        p.require(row is not None and p.ident.sha(row[0])==identity,'public_conversation_turn')
        return json.loads(row[0])

    def submit(self, value, *, kind="HOME_MESSAGE", thread=None, scope=None, personal_job=None):
        import uuid
        from .pilot_browser import clean_text, decode_draft
        p.shape(value, 'text files submission_id')
        text = clean_text(value['text'], 2048)
        ident = value['submission_id']
        p.require(str(uuid.UUID(ident)) == ident, 'public_submission_identity')
        files = value['files']
        p.require(type(files) is list and len(files) <= 3, 'public_attachments')
        if files:
            decode_draft(dict(goal=text, profile='explain', criterion='Review the local sources.',
                              candidate=None, files=files))
        key=dict(text=text, files=files, kind=kind)
        if thread is not None:
            p.require(kind=='HOME_MESSAGE' and type(thread) is str and len(thread)==36 and
                      str(uuid.UUID(thread,version=4))==thread,'personal_thread_id')
            key['thread']=thread
        if scope is not None:
            key.update(scope=scope, draft=personal_job['draft'])
        fingerprint = p.digest(key)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT digest,turn FROM submissions WHERE id=?', (ident,)).fetchone()
            if old:
                p.require(old[0] == fingerprint, 'public_submission_changed')
                return old[1], False
            pred = db.execute("SELECT id FROM turns WHERE json_extract(CAST(body AS TEXT),'$.thread') IS ? ORDER BY n DESC LIMIT 1",(thread,)).fetchone()
            record = dict(owner=self.setting('owner'), conversation=self.setting('conversation'),
                          text=text, files=files, status=kind, submission=ident,
                          predecessor=pred[0] if pred else None, observed_ns=time.time_ns())
            if thread is not None:
                record['thread']=thread
            if kind=='HOME_MESSAGE':
                previous=db.execute("SELECT t.id FROM turns t JOIN jobs j ON json_extract(j.body,'$.turn')=t.id WHERE json_extract(j.body,'$.actor')='personal' AND json_extract(j.body,'$.state')='ANSWER_SAVED' AND json_extract(CAST(t.body AS TEXT),'$.thread') IS ? ORDER BY t.n DESC LIMIT 1",(thread,)).fetchone()
                record['previous_personal']=previous[0] if previous else None
                if scope is not None:
                    p.require(scope['previous']==record['previous_personal'] and
                              scope['owner']==record['owner'] and scope['conversation']==record['conversation']
                              and scope['thread']==thread, 'public_conversation_changed')
            turn = p.digest(record)
            db.execute('INSERT INTO turns(id,body) VALUES(?,?)', (turn,p.raw(record)))
            db.execute('INSERT INTO submissions VALUES(?,?,?)', (ident,fingerprint,turn))
            # A saved personal turn must never outlive a failed initial job insert.
            if personal_job is not None:
                job=dict(personal_job,actor='personal',turn=turn,id=p.digest(dict(turn=turn,actor='personal')))
                db.execute('INSERT INTO jobs VALUES(?,?)',(job['id'],p.raw(job)))
            return turn, True

    def refresh_menu(self,value):
        """Bind a deliberate read to its original selection and current lookup decision."""
        import uuid
        p.shape(value,'turn offer request')
        request=value['request']
        p.require(type(request) is str and str(uuid.UUID(request))==request,'public_submission_identity')
        prior=self.turn(value['turn'])
        ad=next((a for a in prior.get('offers',[]) if p.digest(a)==value['offer']),None)
        p.require(ad is not None,'public_conversation_selection')
        seller=p.advertisement(ad,current=False)
        selection=dict(turn=value['turn'],offer=value['offer'])
        subject=dict(selection=selection,owner=self.setting('owner'),conversation=prior['conversation'],
                     domain=p.CAPABILITY,actor='visitor',signer=seller['endpoint']['signer'])
        with self.lookup_lock,self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            previous=db.execute('SELECT binding FROM menu_reads WHERE id=?',(request,)).fetchone()
            if previous:
                p.require(json.loads(previous[0])['subject']==subject,'public_menu_request_conflict')
                return
            decision=self.lookup_policy
            p.require(decision and time.time()<decision['until'],'public_lookup_permission_required')
            pending=db.execute("SELECT 1 FROM menu_reads WHERE result IS NULL AND json_extract(binding,'$.subject.signer')=?",
                               (subject['signer'],)).fetchone()
            p.require(not pending,'public_menu_request_unconfirmed')
            db.execute('INSERT INTO menu_reads VALUES(?,?,NULL)',
                       (request,p.raw(dict(subject=subject,decision=decision,opened_ns=time.time_ns()))))

        def gate():
            p.require(self.lookup_policy==decision and time.time()<decision['until']
                      and decision['directory']==(self.setting('directory') or {}).get('signer'),
                      'public_lookup_permission_required')

        return self.discover(prior['text'],[],selection,origin=selection['turn'],gate=gate,menu_read=request)

    def menu_evidence(self,turn):
        body=self.turn(turn)
        p.require(body['status'] in ('DOCUMENT_RECEIVED','READ_UNAVAILABLE','CHOOSE_SERVICE','NO_MATCH'),
                  'public_menu_evidence_required')
        with self.db() as db:
            row=db.execute('SELECT binding FROM menu_reads WHERE result=?',(turn,)).fetchone()
        return dict(turn=turn,request=json.loads(row[0]) if row else None,
                    **{key:body[key] for key in ('offers','spans','document','status','observed_ns','origin','reason')
                       if key in body})

    def discover(self, text, files, selected=None, *, origin=None, gate=None, menu_read=None):
        from .pilot_browser import clean_text
        text=clean_text(text,2048)
        p.require(type(files) is list and len(files)<=3,'public_attachments')
        if files:
            from .pilot_browser import decode_draft
            decode_draft(dict(goal=text,profile='explain',criterion='Answer the owner question.',candidate=None,files=files))
        def checked(fn,*args,**kwargs):
            if gate is None:return fn(*args,**kwargs)
            with self.lookup_lock:
                gate()
                return fn(*args,**kwargs)
        def record(status,**facts):
            return self.append(text,status,files=files,origin=origin,menu_read=menu_read,**facts)

        spans=[]
        choices=[]
        try:
            if selected:
                prior=self.turn(selected['turn'])
                p.shape(selected,'turn offer')
                ad=next((ad for ad in prior['offers'] if p.digest(ad)==selected['offer']),None)
                p.require(ad is not None,'public_conversation_selection')
                old=p.advertisement(ad,current=False)
                terms=old['terms']
            else:
                vocab,span=checked(self.directory,'INDEX',{})
                spans.append(span)
                terms=sorted(set(p.words(text)).intersection(vocab['terms']))[:24]
            reply,span=checked(self.directory,'SEARCH',dict(terms=terms))
            spans.append(span)
            choices=reply['advertisements']
            p.require(type(choices) is list and len(choices)<=32,'public_catalogue_capacity')
            for ad in choices:
                descriptor=p.advertisement(ad)
                p.require(bool(set(terms)&set(descriptor['terms'])),'public_service_query_join')
            if selected:
                choices=[ad for ad in choices if ad['value']['endpoint']['signer']==old['endpoint']['signer']]
            if selected and not choices:
                return checked(record,'READ_UNAVAILABLE',reason='public_previous_service_withdrawn',offers=[],spans=spans)
            if len(choices)!=1:
                return checked(record,'CHOOSE_SERVICE' if choices else 'NO_MATCH',offers=choices,spans=spans)
            try:
                doc,span=checked(p.fetch,choices[0])
            except (OSError,EOFError) as error:
                raise ValueError('public_responder_unreachable') from error
            spans.append(span)
            return checked(record,'DOCUMENT_RECEIVED',document=doc,offers=choices,spans=spans)
        except ValueError as error:
            reason=str(error)
            return record('READ_UNAVAILABLE',reason=reason if reason.startswith('public_') else
                          'public_invalid_response',offers=choices,spans=spans)

    def material(self,identity):
        """Locally reviewed evidence for the ordinary Green task composer."""
        import base64
        turn=self.turn(identity)
        p.require(turn['owner']==self.setting('owner') and turn['conversation']==self.setting('conversation'),
                  'personal_owner_mismatch')
        files=list(turn.get('files',[]))
        evidence={k:turn[k] for k in ('conversation','owner','text','predecessor','status')}
        from .home_routing import VERSION
        evidence.update(schema=VERSION if turn['status']=='HOME_MESSAGE' else 'green.personal_turn_material.v01',turn_id=identity)
        if turn['status']=='HOME_MESSAGE':
            evidence['current_attachment_count']=len(files)
            evidence['supplier_contract']='green.stock.delivery.v01'
            if len(files)==1 and hasattr(self,'domains'):
                from . import home_domain_package as package
                source=base64.b64decode(files[0]['content'],validate=True)
                try:
                    package.owner_inventory(source)
                except ValueError:
                    pass
                else:
                    evidence['domain_package_input']=package.FORMAT
            if not files:
                evidence['supplier_document_contract']='mushroom_stock_delivery'
        if turn.get('document'):
            evidence.update(document=turn['document'],advertisement=turn['offers'][0],
                            request_sha256=p.digest(turn['spans'][-1]['request']),
                            reply_sha256=p.digest(turn['spans'][-1]['reply']))
        prior_id=turn.get('previous_personal') if turn['status']=='HOME_MESSAGE' else turn['predecessor']
        if prior_id:
            parent=self.turn(prior_id)
            p.require(parent.get('thread')==turn.get('thread') and
                      parent['owner']==turn['owner'] and parent['conversation']==turn['conversation'],
                      'personal_context_mismatch')
        if turn.get('thread') and turn.get('predecessor'):
            previous=self.turn(turn['predecessor'])
            p.require(previous.get('thread')==turn['thread'] and previous['owner']==turn['owner']
                      and previous['conversation']==turn['conversation'], 'personal_context_mismatch')
        if prior_id and parent['status']=='HOME_MESSAGE':
            earlier=self.prior_job(prior_id,'personal')
            if earlier:
                p.require(earlier['turn']==prior_id and earlier['actor']=='personal'
                          and earlier['id']==p.digest(dict(turn=prior_id,actor='personal')),
                          'personal_context_mismatch')
            if not earlier or earlier['state']!='ANSWER_SAVED':
                prior_id=None
        if prior_id:
            prior=self.turn(prior_id)
            evidence['previous_turn']={k:prior[k] for k in ('text','status','document') if k in prior}
            evidence['previous_turn']['turn_id']=prior_id
            prior_job=self.prior_job(prior_id,'personal')
            if prior_job and prior_job['state']=='ANSWER_SAVED':
                evidence['previous_turn']['accepted_answer']={k:prior_job[k] for k in ('task','statement','receipt_sha256')}
        # The regular task contract has four reviewed source slots. Reserve one
        # for the exact conversation provenance.
        p.require(len(files)<4,'public_evidence_requires_one_task_source')
        if len(files)<4:
            body=p.raw(evidence)
            p.require(len(body)<=16384,'public_task_material_limit')
            files.insert(0,dict(name='home-'+identity[:16]+'.json',content=base64.b64encode(body).decode()))
        return dict(goal=turn['text'],files=files)

    @staticmethod
    def _history_page(db, before=None):
        # Immutable row numbers, not offsets. A writer in another window can append
        # without moving the cursor. The client never receives raw attachment bytes.
        ceiling=''
        args=()
        if before is not None:
            found=db.execute('SELECT n FROM turns WHERE id=?',(p.digest_format(before),)).fetchone()
            p.require(found is not None, 'public_history_cursor')
            ceiling='WHERE n < ?'
            args=found
        batch=db.execute('SELECT id,body FROM turns '+ceiling+' ORDER BY n DESC LIMIT 121',args).fetchall()
        recent=batch[:120]
        rows=[]
        for identity,raw in reversed(recent):
            p.require(p.ident.sha(raw)==identity,'public_conversation_history_changed')
            value=json.loads(raw)
            rows.append(dict(id=identity,previous_personal=value.get('previous_personal'),**({'thread':value['thread']} if 'thread' in value else {}),**{k:value[k] for k in ('text','status','predecessor','observed_ns')},
                attachments=[f['name'] for f in value.get('files',[])],
                share=p.digest(value['files']) if value.get('files') else None,
                origin=value.get('origin'),document_text=value.get('document_text'),document_id=value.get('document_id'),issuer=value.get('issuer'),reason=value.get('reason'),document=({k:v for k,v in value['document'].items() if k!='sale'} if 'document' in value else None),
                sale_available='sale' in value.get('document',{}),
                offers=[dict(id=p.digest(a),owner=a['value']['owner'],signer=a['value']['endpoint']['signer'],
                             revision=a['value']['revision']) for a in value.get('offers',[])]))
        ids=[row['id'] for row in rows]
        jobs=[]
        if ids:
            marks=','.join('?' for _ in ids)
            jobs=[json.loads(raw) for raw, in db.execute(
                "SELECT body FROM jobs WHERE json_extract(CAST(body AS TEXT),'$.turn') IN ("+
                marks+") ORDER BY rowid DESC",ids)]
        contexts={}
        # An accepted parent may be far older than the visible messages.
        threads={r.get('thread') or 'original' for r in rows}|{'original'}
        for tid,parent in db.execute("""
                SELECT coalesce(json_extract(CAST(t.body AS TEXT),'$.thread'),'original'),t.id
                FROM jobs j JOIN turns t ON t.id=json_extract(CAST(j.body AS TEXT),'$.turn')
                WHERE json_extract(CAST(j.body AS TEXT),'$.actor')='personal'
                  AND json_extract(CAST(j.body AS TEXT),'$.state')='ANSWER_SAVED'
                ORDER BY t.n DESC"""):
            if tid in threads and tid not in contexts:
                contexts[tid]=parent
        return dict(turns=rows,jobs=jobs,contexts=contexts,
                    history_before=recent[-1][0] if len(batch)>120 else None)

    def history(self,before):
        with self.db() as db:
            db.execute('BEGIN')
            return dict(owner=self.setting('owner'),conversation=self.setting('conversation'),
                        **self._history_page(db,before))

    def snapshot(self,world=None):
        if world is not None:
            self.update_carts(world)
        with self.db() as db:
            db.execute('BEGIN')
            page=self._history_page(db)
            # Preserve the installation-wide job view used by the other service panels.
            jobs=[json.loads(raw) for raw, in db.execute('SELECT body FROM jobs ORDER BY rowid DESC LIMIT 120')]
            present={job['id'] for job in jobs}
            jobs.extend(job for job in page.pop('jobs') if job['id'] not in present)
            rows=db.execute('SELECT body FROM carts ORDER BY rowid DESC LIMIT 12').fetchall()
            orders=[{k:v for k,v in json.loads(row[0]).items() if k not in
                     ('discovery_spans','refresh','fresh_confirmation','prior_sequence','seat')} for row in rows]
            listed=db.execute('SELECT 1 FROM listed').fetchone() is not None
            unresolved=[dict(id=key,**json.loads(body)) for key,body in
                        db.execute('SELECT id,binding FROM menu_reads WHERE result IS NULL ORDER BY rowid DESC LIMIT 24')]
        with self.db() as db:
            last=db.execute('SELECT body FROM policy ORDER BY revision DESC LIMIT 1').fetchone()
        historical_policy=json.loads(last[0])['decision'] if last else None
        with self.lock:
            state=self.active and self.active['decision']
        return dict(owner=self.setting('owner'),conversation=self.setting('conversation'),**page,
                    directory=(self.setting('directory') or {}).get('signer'),lookup=self.lookup_policy,menu_reads=unresolved,
                    domains=self.domains.snapshot() if hasattr(self,'domains') else None,
                    stock=self.stock.snapshot() if hasattr(self,'stock') else None,
                    supplier=self.supplier.snapshot() if hasattr(self,'supplier') else None,
                    lab=self.lab.snapshot() if hasattr(self,'lab') else None,last_menu_policy=historical_policy,jobs=jobs,carts=orders,service=state,withdrawal_pending=bool(listed and not state),serving=bool(state and state['issued']<=time.time()<state['until']))

    def save_job(self,job,*,new=False):
        with self.db() as db:
            if new:
                db.execute('INSERT INTO jobs VALUES(?,?)',(job['id'],p.raw(job)))
            else:
                db.execute("UPDATE jobs SET body=? WHERE id=? AND json_extract(body,'$.stop') IS NULL",
                           (p.raw(job),job['id']))

    def prior_job(self,turn,actor):
        identity=p.digest(dict(turn=turn,actor=actor))
        with self.db() as db:
            row=db.execute('SELECT body FROM jobs WHERE id=?',(identity,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_cart(self,cart):
        with self.db() as db:
            db.execute('INSERT OR REPLACE INTO carts VALUES(?,?)',(cart['id'],p.raw(cart)))

    def cart(self,identity):
        with self.db() as db:
            row=db.execute('SELECT body FROM carts WHERE id=?',(p.digest_format(identity),)).fetchone()
        p.require(row is not None,'public_checkout_unknown')
        return json.loads(row[0])

    def quote(self,value,world):
        p.shape(value,'turn quantities')
        turn=self.turn(value['turn'])
        p.require(turn['status']=='DOCUMENT_RECEIVED','public_checkout_requires_document')
        ad=turn['offers'][0]
        doc=turn['document']
        items={i['item']:i['unit_price_minor'] for i in doc['items'] if i['available']}
        q=value['quantities']
        p.require(type(q) is dict and 1<=len(q)<=len(items) and set(q)<=set(items) and
                  all(type(v) is int and 1<=v<=6 for v in q.values()),'public_checkout_quantities')
        identity=p.digest(dict(turn=value['turn'],quantities=q,conversation=self.setting('conversation')))
        with self.db() as db:
            prior=db.execute('SELECT body FROM carts WHERE id=?',(identity,)).fetchone()
        cart=json.loads(prior[0]) if prior else dict(id=identity,turn=value['turn'],quantities=q,
            amount_minor=sum(items[k]*v for k,v in q.items()),seller=ad['value']['endpoint']['signer'],
            state='REVIEW',revision=doc['revision'],conversation=self.setting('conversation'))
        if cart['state'] not in ('REVIEW','SELLER_SALE_LINK_REQUIRED','BUYER_ADMISSION_REQUIRED'):
            return
        if 'sale' not in doc:
            cart['state']='SELLER_SALE_LINK_REQUIRED'
            self.save_cart(cart)
            return
        if world.role!='customer' or not world.seats.get('customer'):
            cart['state']='BUYER_ADMISSION_REQUIRED'
            self.save_cart(cart)
            return
        # Capture the actual peer view generation before enqueueing local work.
        view=world.view(world.seats['customer'])
        sale=doc['sale']['value']
        if view['world']!=sale['world'] or not view.get('tariff'):
            cart['state']='BUYER_ADMISSION_REQUIRED'
            self.save_cart(cart)
            return
        fresh,span=p.fetch(ad)
        p.require(fresh==doc,'public_checkout_menu_changed')
        proof=dict(turn=value['turn'],offer=ad,request=span['request'],response=span['reply'],quantities=q)
        cart.update(state='PREPARING',world=view['world'],seat=world.seats['customer'][0].name,
                    prior_sequence=view['completed'],discovery_spans=turn['spans'],refresh=span)
        self.save_cart(cart)
        world.home_action('home_cart',dict(selection=proof,directory=self.setting('directory'),history=turn['spans']))

    def update_carts(self,world):
        if world.role!='customer' or not world.seats.get('customer'):
            return
        view=world.view(world.seats['customer'])
        if view.get('pending'):
            return
        with self.db() as db:
            rows=db.execute('SELECT body FROM carts ORDER BY rowid DESC LIMIT 32').fetchall()
        for body, in rows:
            cart=json.loads(body)
            if cart.get('seat')!=world.seats['customer'][0].name:
                continue
            stopped_preparation=cart['state']=='PREPARING' and view.get('stage')=='FAILED'
            if not stopped_preparation and view.get('completed',0)<=cart.get('prior_sequence',0):
                continue
            before=p.digest(cart)
            if cart['state']=='PREPARING':
                proposal=view.get('proposal') or {}
                if stopped_preparation:
                    cart.update(state='PREPARATION_REFUSED',reason='The private buyer process stopped before confirmation.')
                elif proposal.get('author',{}).get('turn')==cart['turn'] and proposal['author'].get('quantities')==cart['quantities']:
                    p.require(proposal['cart']['total_minor']==cart['amount_minor'],'public_checkout_total_changed')
                    cart.update(state='READY_TO_CONFIRM',proposal=proposal['proposal_sha256'],
                                native_work=proposal['work_ref'],tariff_sha256=proposal['tariff_sha256'])
                elif view.get('error'):
                    cart.update(state='PREPARATION_REFUSED',reason=view['error'])
            elif cart['state'] in ('CONFIRMATION_SUBMITTED','BANK_DELIVERY_UNKNOWN','RECONCILIATION_SUBMITTED',
                                    'PAYMENT_CONFIRMED','TICKET_SUBMITTED','STOCK_RESERVATION_UNKNOWN'):
                stage=view.get('stage')
                if stage in ('STOCK_RESERVATION_UNKNOWN','STOCK_REFUSED','STOCK_RESERVED_NO_PAYMENT'):
                    order_id=view.get('order_id')
                    if order_id and cart.get('order_id',order_id)==order_id:
                        cart.update(state=stage,order_id=order_id)
                elif stage in ('BANK_DELIVERY_UNKNOWN','PAYMENT_CONFIRMED','TICKET_RECEIVED','KITCHEN_DELIVERY_UNKNOWN'):
                    cart.update(state=stage,order_id=view.get('order_id'))
                    if stage=='TICKET_RECEIVED':
                        cart['result']=view.get('result')
                        cart['trace']=next((row.get('trace') for row in view.get('orders',[]) if row['order_id']==cart['order_id']),None)
                elif view.get('error'):
                    cart.update(state='CHECK_ORIGINAL_OPERATION',reason=view['error'])
            if p.digest(cart)!=before:
                # A read-side refresh must never overwrite a later committed action.
                with self.db() as db:
                    db.execute('UPDATE carts SET body=? WHERE id=? AND body=?',
                               (p.raw(cart),cart['id'],body))

    def purchase_action(self,world,action,value):
        cart=self.cart(value)
        self.update_carts(world)
        cart=self.cart(value)
        if cart['state'] in ('BUYER_ADMISSION_REQUIRED','SELLER_SALE_LINK_REQUIRED') and action=='resume':
            return self.quote(dict(turn=cart['turn'],quantities=cart['quantities']),world)
        p.require(world.role=='customer' and world.seats['customer'][0].name==cart['seat'],'public_checkout_original_owner')
        view=world.view(world.seats['customer'])
        if action=='confirm':
            p.require(cart['state']=='READY_TO_CONFIRM' and view.get('stage')=='PROPOSAL' and not view.get('pending')
                      and view['proposal']['proposal_sha256']==cart['proposal'],
                      'public_confirm_once')
            turn=self.turn(cart['turn'])
            # Search again and compare the signed source, then let the private peer
            # renew its Gate5 bundle and recheck its wallet, tariff and current authority.
            prior=turn['offers'][0]
            record=prior['value']
            reply,search_span=self.directory('SEARCH',dict(terms=record['terms']))
            ad=next((a for a in reply['advertisements'] if a['value']['endpoint']['signer']==cart['seller']),None)
            if ad is None or p.digest(ad)!=p.digest(prior):
                cart.update(state='REVIEW_CHANGED_MENU',reason='The original offer is no longer listed.')
                if ad is not None:
                    revised,read_span=p.fetch(ad)
                    available={r['item']:r['unit_price_minor'] for r in revised['items'] if r['available']}
                    missing=sorted(set(cart['quantities'])-available.keys())
                    new_amount=None if missing else sum(available[k]*v for k,v in cart['quantities'].items())
                    successor=self.append(turn['text'],'DOCUMENT_RECEIVED',document=revised,offers=[ad],
                        spans=[search_span,read_span],files=[],replaces=cart['turn'])
                    cart.update(revised_turn=successor,revised_amount_minor=new_amount,missing_items=missing,
                                reason='Review the new signed menu and choose your basket again.')
                self.save_cart(cart)
                world.command(dict(action='decline',value=cart['proposal']))
                return
            now,proof=p.fetch(ad)
            p.require(now==turn['document'],'public_checkout_menu_changed')
            cart.update(state='CONFIRMATION_SUBMITTED',confirmed_ns=time.time_ns(),fresh_confirmation=proof)
            cmd,argument='home_confirm',dict(proposal=cart['proposal'],proof=dict(turn=cart['turn'],
                offer=ad,response=proof['reply'],request=proof['request'],quantities=cart['quantities']))
        elif action=='reconcile':
            p.require(cart['state'] in ('BANK_DELIVERY_UNKNOWN','STOCK_RESERVATION_UNKNOWN') and view.get('stage')==cart['state'] and view.get('order_id')==cart['order_id'],'public_check_original_only')
            cart['state']='RECONCILIATION_SUBMITTED'
            cmd,argument='reconcile',None
        else:
            p.require(action=='ticket' and cart['state']=='PAYMENT_CONFIRMED' and view.get('order_id')==cart['order_id'],
                      'public_ticket_requires_original_payment')
            cart['state']='TICKET_SUBMITTED'
            cmd,argument='ticket',None
        cart['prior_sequence']=view['completed']
        self.save_cart(cart)
        if cmd=='home_confirm':
            world.home_action(cmd,argument)
        else:
            world.command(dict(action=cmd,value=argument))

    def command(self,data,world):
        p.shape(data,'action value')
        action,value=data['action'],data['value']
        mode=getattr(getattr(self,'domains',None),'profile',None)
        if action=='training_market':
            p.require(mode=='ordinary' and getattr(self,'market_entry',False)
                      and not hasattr(self,'comparison') and world is None,'public_market_profile')
            from . import math9_gate
            with self.commands:
                return math9_gate.command(self,value)
        if action=='sentinel':
            p.require(mode=='ordinary' and world is None and not hasattr(self,'comparison'),'separate_home_profile')
            from . import home_sentinel
            with self.commands:
                return home_sentinel.command(self,value)
        if action=='compare_local':
            p.require(mode=='ordinary' and world is None and hasattr(self,'comparison'),'separate_home_profile')
            with self.commands:
                self.comparison.command(value)
            return None
        if action=='estimate_choice' and hasattr(self,'estimate_desk'):
            p.require(mode in ('estimate','live-estimate'),'separate_home_profile')
            return self.estimate_desk.command(value)
        if mode=='estimate':
            desk=self.estimate_desk
            p.require(world is None and ((action=='estimate' and desk.internal) or
                      (action=='trust' and desk.engine is None and value==dict(card=desk.directory,minutes=60))),
                      'estimate_isolated')
        if mode in ('bag','research','planning'):
            p.require(world is None and action.startswith('domain_'),'separate_home_profile')
            return self.domains.command(action,value)
        if hasattr(self,'sampling'):
            p.require(mode=='sampling','isolated_sampling_only')
            p.require(action=='sampling' and world is None,'isolated_sampling_only')
            with self.commands:
                return self.sampling.command(value)
        if hasattr(self,'clarification'):
            p.require(mode in ('questions','language') and action=='clarification','clarification_isolated')
            return self.clarification.command(value)
        p.require(mode not in ('questions','language','sampling'),'separate_home_profile')
        if action=='quote':
            self.quote(value,world)
        elif action in ('confirm','reconcile','ticket','resume'):
            self.purchase_action(world,action,value)
        elif action=='link_sale':
            p.require(world.role=='pizzeria','public_current_merchant_required')
            world.home_action('home_link',self.listener().card['signer'])
        elif action=='publish_sale':
            p.require(world.role=='pizzeria','public_current_merchant_required')
            view=world.view(world.seats['pizzeria'])
            link=view.get('home_sale')
            p.require(link and not view.get('pending') and link['delegation']['value']['public_signer']==self.listener().card['signer']
                      and link['delegation']['value']['revision']==view['menu']['revision'],'public_link_current_menu_first')
            self.start(dict(value,items=link['items']),sale=link['delegation'])
        elif action=='trust':
            p.shape(value,'card minutes')
            minutes=value['minutes']
            p.require(type(minutes) is int and 1<=minutes<=720,'public_lookup_duration')
            self.configure(value['card'])
            with self.lookup_lock,self.db() as db:
                self.lookup_policy=dict(directory=value['card']['signer'],issued_ns=time.time_ns(),until=int(time.time())+minutes*60)
                db.execute("INSERT OR REPLACE INTO config VALUES('public_lookup',?)",(p.raw(self.lookup_policy),))
        elif action=='stop_lookup' and value is None:
            with self.lookup_lock:self.lookup_policy=None
        elif action=='estimate' and hasattr(self,'training_estimate'):
            return self.training_estimate.command(value)
        elif action=='terms_fact':
            from . import home_terms
            home_terms.answer(self,value)
        elif action=='publish':
            self.start(value)
        elif action=='stop':
            self.stop()
        elif action=='select':
            self.refresh_menu(value)
        else:
            raise ValueError('public_operation_refused')
