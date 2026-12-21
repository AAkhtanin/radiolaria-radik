"""Single local SAVE against one owner's ordered terms and explicit exact decisions."""
import json
import time
from contextlib import contextmanager
from contextvars import ContextVar

from . import native_authority as auth, native_document as doc
from .revision_book import transaction, now, raw, digest, require

_ACTIVE = ContextVar('document_owner_release', default=None)


def material(value):
    return [dict(text=s,source_ref='revision:'+name,revision=value['revision'],sha256=digest_bytes(s))
            for name,s in (('terms',value['content']),('recipient',value['recipient']))]


def digest_bytes(text):
    return auth.digest(text.encode('utf-8'))


def policy(row):
    return dict(revision=row['revision'],save_allowed=row['consent_ref'] is not None,
                workspace_ref='radik:owned:output',consent_ref=row['consent_ref'],valid_to=row['valid_to'])


def expected(row):
    return dict(content=row['content'],result_ref='result:quote:'+digest(row),
                source_scope_sha256=auth.digest(doc.descriptors(material(row))),target=row['recipient'])


class Owner:
    """Trusted application owner. One local task and one destination per history."""
    def __init__(self, directory, task, root, target):
        require(directory.resolve(strict=True)==directory and not directory.is_symlink(), 'owned_directory')
        self.online=True
        self.path=directory/'authority.sqlite'
        self.task,self.root,self.target=task,root,target
        self.output=directory/'recipient'
        self.output.mkdir(mode=0o700)
        self.evidence=directory/'receipts'
        self.evidence.mkdir(mode=0o700)
        with transaction(self.path) as db:
            db.execute('CREATE TABLE revisions(n INTEGER PRIMARY KEY, decision TEXT UNIQUE, body BLOB)')
            db.execute('CREATE TABLE installs(n INTEGER PRIMARY KEY, packet TEXT UNIQUE, binding BLOB)')
            db.execute('CREATE TABLE history(seq INTEGER PRIMARY KEY, event BLOB)')
            db.execute('CREATE TABLE result(id INTEGER PRIMARY KEY CHECK(id=1), receipt BLOB)')
        st=self.path.stat()
        self.identity=(st.st_dev,st.st_ino)

    @contextmanager
    def locked(self):
        require(self.online and self.path.is_file() and not self.path.is_symlink(), 'owner_unavailable')
        with transaction(self.path) as db:
            st=self.path.stat()
            require((st.st_dev,st.st_ino)==self.identity, 'changed_owner')
            yield db

    def current(self,db):
        row=db.execute('SELECT n,body FROM revisions ORDER BY n DESC LIMIT 1').fetchone()
        require(row,'owner_head_missing')
        v=json.loads(row[1])
        require(v['task']==self.task and v['revision']==row[0] and v['recipient']==self.target,'head_binding')
        return v

    def log(self,db,event,**fields):
        value=dict(at=time.time_ns(),event=event,**fields)
        db.execute('INSERT INTO history(event) VALUES(?)',(raw(value),))

    def revise(self, prior, months, content, until, decision=None):
        """The owner supplies the text and term as an indivisible record. No text inference."""
        require(type(months) is int and months>0 and type(content) is str and type(until) is int
                and now()<until and (decision is None or (type(decision) is str and decision)),
                'revision_input')
        with self.locked() as db:
            old=self.current(db) if db.execute('SELECT 1 FROM revisions').fetchone() else None
            require(prior==(digest(old) if old else None) and not db.execute('SELECT 1 FROM result').fetchone(),
                    'revision_conflict')
            rev=old['revision']+1 if old else 1
            row=dict(task=self.task,root=self.root,revision=rev,supersedes=prior,months=months,
                     classification='UPDATED_TERMS' if old else 'INITIAL',recipient=self.target,
                     content=content,content_sha256=digest_bytes(content),consent_ref=decision,
                     at=time.time_ns(),valid_to=until)
            doc.normalize_sources(material(row))
            db.execute('INSERT INTO revisions VALUES(?,?,?)',(rev,decision,raw(row)))
            self.log(db,'HEAD',head=row,identity=digest(row),approved=decision is not None)
            return row

    def install(self,row,source):
        """Install only against the owner's current record. Retain Root identity before handoff."""
        with self.locked() as db:
            live=self.current(db)
            require(row==live and row['consent_ref'] and now()<row['valid_to'] and
                    source.task_id==self.task, 'not_current_decision')
            current=source.current()
            require(current['full_sources']==doc.normalize_sources(material(live)) and
                    current['policy']==policy(live),'different_owner_inputs')
            data=expected(live)
            cap=auth.admit_save('host:'+self.root+':effect:'+digest(live)[:16])
            job=dict(inputs=data,sources=current['sources'],consent_ref=live['consent_ref'],
                     expires=live['valid_to'],current=source.current,directory=self.output,
                     directory_identity=self.output.resolve(strict=True),root_id=self.root,
                     definition=cap.definition,packet_id=None)
            inputs=auth.records({k:('REFERENCE' if k=='result_ref' else 'TEXT',v) for k,v in data.items()})
            clock=source.sample()
            host=doc.hosts.build_root_work_execution_host_v01(owning_root_id=self.root,
                registry=doc.action.build_empty_action_commit_packet_registry_v02(),catalogue=(cap,),
                packet_bindings=(),current_dependency_observations=clock.observations,
                logical_time_bridge=clock.logical_time_bridge,trusted_source=source)
            token=auth.CURRENT_SAVE.set(job)
            try:
                pack,review,dep,expires=auth.prepare_save(cap,inputs,source,dict(accepted_result=True,
                    exact_current_sources=True,owner_policy=True),root_id=self.root,task_id=self.task,
                    transaction_id='transaction:desk:'+digest(live)[:32],consent_ref=live['consent_ref'])
                clock=source.sample()
                packet,_=doc.hosts.install_current_action_v01(host,**pack,expected_revision=host.revision,
                    evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,
                    evaluation_context_id=clock.evaluation_context_id)
                job.update(packet_id=packet,expires=expires)
            finally:
                auth.CURRENT_SAVE.reset(token)
            binding=dict(version=live['revision'],task=self.task,head=digest(live),root=auth.root_plain(review),
                         decision=live['consent_ref'],packet=packet,inputs=data,dependency=dep.content_sha256,
                         admission=cap.admission_id,expires=expires,installed_ns=time.time_ns())
            db.execute('INSERT INTO installs VALUES(?,?,?)',(live['revision'],packet,raw(binding)))
            self.log(db,'INSTALL',binding=binding)
            source.bind_release(self.guard)
            return Pending(self,source,dict(job=job,review=review,dependency=dep,
                           effect_host=host,packet_id=packet),binding)

    def guard(self,job):
        scope=_ACTIVE.get()
        require(scope is not None and scope[0] is self and scope[1] is job and scope[2].in_transaction
                and scope[3]==job['packet_id'], 'owner_release_required')

    @contextmanager
    def authorize(self,task,pending):
        with self.locked() as db:
            job=pending['job']
            observed=task.source.current()
            live=self.current(db)
            b=task.binding
            hit=db.execute('SELECT binding FROM installs WHERE n=? AND packet=?',
                           (live['revision'],pending['packet_id'])).fetchone()
            require(hit and hit[0]==raw(b) and b['head']==digest(live)
                    and b['task']==self.task==task.task_id and b['root']==auth.root_plain(pending['review'])
                    and b['dependency']==pending['dependency'].content_sha256 and job['root_id']==live['root']
                    and job['packet_id']==b['packet'] and b['decision']==job['consent_ref']==live['consent_ref']
                    and b['inputs']==job['inputs']==expected(live) and job['directory']==self.output
                    and b['expires']==job['expires'] and now()<min(live['valid_to'],b['expires']),
                    'superseded_or_unconfirmed')
            require(observed['full_sources']==doc.normalize_sources(material(live)) and
                    observed['policy']==policy(live) and job['current']==task.source.current,
                    'owner_view_mismatch')
            require(not db.execute('SELECT 1 FROM result').fetchone() and
                    not (self.output/self.target).exists(),'already_released')
            self.log(db,'RELEASE',head=digest(live),packet=b['packet'],root=pending['review'][2].decision_id,
                     decision=b['decision'],attempt=task.attempt)
            token=_ACTIVE.set((self,job,db,b['packet']))
            try:
                yield
                require(job['readback']['sha256']==live['content_sha256'],'recipient_mismatch')
                db.execute('INSERT INTO result VALUES(1,?)',(raw(job['readback']),))
                self.log(db,'RETURN',packet=b['packet'],readback=job['readback'])
            finally:
                _ACTIVE.reset(token)

    def history(self):
        with self.locked() as db:
            return [json.loads(row[0]) for row in db.execute('SELECT event FROM history ORDER BY seq')]


class Pending:
    def __init__(self,owner,source,pending,binding):
        self.owner,self.source,self.pending,self.binding=owner,source,pending,binding
        self.task_id=owner.task
        self.evidence_directory=owner.evidence
        self.evidence_refs=[]
        self.events=[]

    def emit(self,event,**fields):
        self.events.append(dict(event=event,at=time.time_ns(),**fields))

    def release(self,attempt):
        self.attempt=attempt
        return doc.dispatch_pending(self,self.pending)
