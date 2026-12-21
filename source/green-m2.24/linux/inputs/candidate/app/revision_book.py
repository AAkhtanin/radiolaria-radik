"""Local current-result index. Signed evidence is append-only, the head is conditional."""
from contextlib import closing, contextmanager
import json
import secrets
import sqlite3
import time

from .public_documents import digest, raw, require

PROFILE = 'green.local.finding.v01'
PURPOSE = 'finding.record.v01'


def now():
    return int(time.time())


@contextmanager
def transaction(path, *, cold=False):
    uri=path.as_uri()+('?mode=ro&immutable=1' if cold else '?mode=rwc')
    with closing(sqlite3.connect(uri,uri=True)) as db, db:
        db.execute('PRAGMA query_only=ON' if cold else 'BEGIN IMMEDIATE')
        yield db


def head(db,goal):
    row=db.execute('SELECT generation,source,current FROM finding_head WHERE goal=?',(goal,)).fetchone()
    require(row is not None,'finding_goal_unknown')
    return dict(generation=row[0],source=row[1],current=row[2])


def envelope(db,key):
    row=db.execute('SELECT body FROM finding_log WHERE id=?',(key,)).fetchone()
    require(row and digest(json.loads(row[0]))==key,'finding_record_changed')
    return json.loads(row[0])


class Book:
    """Owned by one admitted Home or bank instance. No caller-provided result values."""
    def __init__(self,adapter):
        self.adapter=adapter
        self.path=adapter.path
        self.scope=raw(adapter.scope())
        self.goal=digest(json.loads(self.scope))
        with transaction(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS finding_head(goal TEXT PRIMARY KEY, generation INTEGER NOT NULL, source TEXT, current TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS finding_log(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, goal TEXT, kind TEXT, body BLOB)')
            for op in ('UPDATE','DELETE'):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_{op} BEFORE {op} ON finding_log
                    BEGIN SELECT RAISE(ABORT,'immutable finding'); END""")
            db.execute('INSERT INTO finding_head VALUES(?,0,NULL,NULL)',(self.goal,))
            self.log(db,'GOAL',json.loads(self.scope))

    def log(self,db,kind,facts):
        prev=db.execute('SELECT id FROM finding_log WHERE goal=? ORDER BY seq DESC LIMIT 1',(self.goal,)).fetchone()
        body=dict(profile=PROFILE,goal=self.goal,previous=prev[0] if prev else None,
                  kind=kind,observed=now(),facts=facts)
        item=self.adapter.sign(PURPOSE,body)
        require(self.adapter.verify(PURPOSE,item)==body,'finding_local_signature')
        key=digest(item)
        db.execute('INSERT INTO finding_log(id,goal,kind,body) VALUES(?,?,?,?)',(key,self.goal,kind,raw(item)))
        return key

    def get(self,db,key,kind):
        record=self.adapter.verify(PURPOSE,envelope(db,key))
        require(record['profile']==PROFILE and record['kind']==kind and record['goal']==self.goal,'finding_scope')
        return record['facts']

    def update(self,source):
        """Only an authenticated local input or a declaration from its actual owner advances this goal."""
        with transaction(self.path) as db:
            old=head(db,self.goal)
            value=self.adapter.validate_source(self.goal,source)
            require(type(value['revision']) is int and value['revision']==old['generation']+1
                    and now()<value['until'],'finding_source_sequence')
            if 'previous' in value:
                prior=digest(self.get(db,old['source'],'VERSION')['source']) if old['source'] else None
                require(value['previous']==prior,'finding_owner_predecessor')
            record=self.log(db,'VERSION',dict(source=source,prior=old,changed=self.adapter.field))
            db.execute('UPDATE finding_head SET generation=generation+1,source=?,current=NULL WHERE goal=?',
                       (record,self.goal))
            return head(db,self.goal)

    def unrelated(self,note):
        with transaction(self.path) as db:
            before=head(db,self.goal)
            event=self.log(db,'NOTE',dict(text=note,head=before))
            return dict(id=event,head=head(db,self.goal))

    def begin(self):
        with transaction(self.path) as db:
            expected=head(db,self.goal)
            basis=self.get(db,expected['source'],'VERSION')['source']
            self.adapter.validate_source(self.goal,basis)
            return self.log(db,'START',dict(expected=expected,nonce=secrets.token_hex(16)))

    def calculate(self,start):
        """Claim once before Work. An interrupted claim cannot silently launch another calculation."""
        with transaction(self.path) as db:
            ticket=self.get(db,start,'START')
            require(not db.execute('SELECT 1 FROM finding_log WHERE goal=? AND kind=?',
                    (self.goal,'RUN:'+start)).fetchone(),'finding_already_started')
            version=ticket['expected']['source']
            basis=self.get(db,version,'VERSION')['source']
            binding=dict(goal=self.goal,source=version,job=start)
            self.log(db,'RUN:'+start,binding)
        witness=self.adapter.execute(binding,basis)
        with transaction(self.path) as db:
            projection=self.adapter.consume(binding,basis,witness)
            result=self.log(db,'CHECKED',dict(binding=binding,projection=projection,witness=witness))
            return dict(id=result,projection=projection,expected=ticket['expected'])

    def resolve(self,db,key):
        item=self.get(db,key,'CHECKED')
        b=item['binding']
        ticket=self.get(db,b['job'],'START')
        require(b['goal']==self.goal and ticket['expected']['source']==b['source'],'finding_foreign_result')
        basis=self.get(db,b['source'],'VERSION')['source']
        actual=self.adapter.consume(b,basis,item['witness'])
        require(raw(actual)==raw(item['projection']),'finding_projection_mismatch')
        return actual,basis,ticket['expected']

    def eligible(self,source):
        try:
            require(raw(self.adapter.scope())==self.scope,'finding_owner_changed')
            self.adapter.validate_source(self.goal,source)
            return self.adapter.confirm(self.goal,source)
        except (ValueError,OSError,EOFError):
            return dict(valid=False,reason='owner_or_confirmation_unavailable')

    def publish(self,key):
        """compare and publish with a single writer reservation and a conditional update."""
        with transaction(self.path) as db:
            result,source,expected=self.resolve(db,key)
            actual=head(db,self.goal)
            confirmation=self.eligible(source)
            reason='CURRENT'
            if (actual['generation'],actual['source'])!=(expected['generation'],expected['source']):
                reason='SUPERSEDED'
            elif actual['current']!=expected['current']:
                reason='POINTER_MOVED'
            elif not confirmation['valid'] or now()>=min(confirmation['until'],result['until']):
                reason='UNCONFIRMED'
            if reason=='CURRENT':
                changed=db.execute('''UPDATE finding_head SET current=?
                  WHERE goal=? AND generation=? AND source=? AND current IS ?''',
                  (key,self.goal,expected['generation'],expected['source'],expected['current'])).rowcount
                require(changed==1,'finding_compare_failed')
            facts=dict(candidate=key,expected=expected,before=actual,after=head(db,self.goal),
                       status=reason,confirmation=confirmation)
            self.log(db,'PUBLISH',facts)
            return facts

    def current(self,db):
        row=head(db,self.goal)
        if row['current'] is None:
            return dict(status='AWAITING_RESULT',head=row)
        result,source,expected=self.resolve(db,row['current'])
        require(row==dict(expected,current=row['current']),'finding_head_invalid')
        confirmation=self.eligible(source)
        if not confirmation['valid'] or now()>=min(confirmation['until'],result['until']):
            return dict(status='UNCONFIRMED',head=row,confirmation=confirmation)
        return dict(status='CURRENT',head=row,confirmation=confirmation,projection=result)

    def read(self):
        with transaction(self.path) as db:
            value=self.current(db)
            self.log(db,'READ',dict(view=value,challenge=None))
            return value

    def offer_locked(self,challenge,handoff):
        # The receiving desk must finish or abort before releasing this owner's write lock.
        with transaction(self.path) as db:
            view=self.current(db)
            require(view['status']=='CURRENT','finding_not_current')
            key=self.log(db,'READ',dict(view=view,challenge=challenge))
            ack=handoff(envelope(db,key))
            require(ack['read']==key,'finding_wrong_dispatch')
            self.log(db,'DESK_RETURN',ack)
            return ack

    def difference(self,left,right,*,mode):
        """Two explicit roles or one current scalar twice. No external values or conversion."""
        require(mode in ('ONE_STATE','HISTORY_NEW_MINUS_OLD'),'finding_question')
        with transaction(self.path) as db:
            before=head(db,self.goal)
            a,_,sa=self.resolve(db,left)
            b,_,sb=self.resolve(db,right)
            require(a['unit']==b['unit'] and a['field']==b['field'] and a['origin']==b['origin'],
                    'finding_incommensurable')
            require(type(a['value']) is type(b['value']) is int,'finding_not_numeric')
            if mode=='ONE_STATE':
                view=self.current(db)
                if left!=right or sa!=sb or view['status']!='CURRENT' or before['current']!=left:
                    return self.record_refusal(db,left,right,before)
                roles=['same','same']
            else:
                require(sa['generation']>sb['generation'],'finding_historical_order')
                roles=['newer','older']
            operands=[dict(role=role,record=key,source=h['source'],revision=h['generation'],projection=v)
                      for role,key,v,h in zip(roles,(left,right),(a,b),(sa,sb))]
            answer=dict(mode=mode,operands=operands,value=a['value']-b['value'],unit=a['unit'],head=before)
            self.log(db,'DIFFERENCE',answer)
            return answer

    def record_refusal(self,db,left,right,before):
        facts=dict(status='MIXED_STATE_REFUSED',left=left,right=right,before=before,after=head(db,self.goal))
        self.log(db,'REFUSED',facts)
        return facts


def history(path,goal,verify):
    """Check the persisted lineage without signing, consulting a peer or granting permission."""
    with transaction(path,cold=True) as db:
        current=dict(generation=0,source=None,current=None)
        previous=None
        rows=[]
        for key,kind,blob in db.execute('SELECT id,kind,body FROM finding_log WHERE goal=? ORDER BY seq',(goal,)):
            item=json.loads(blob)
            body=verify(PURPOSE,item)
            require(key==digest(item) and body['previous']==previous and body['kind']==kind
                    and body['goal']==goal and body['profile']==PROFILE,'finding_history_chain')
            fact=body['facts']
            if previous is None:
                require(kind=='GOAL' and digest(fact)==goal,'finding_history_goal')
            if kind=='VERSION':
                require(current==fact['prior'],'finding_history_version')
                current=dict(generation=current['generation']+1,source=key,current=None)
            if kind=='PUBLISH':
                require(current==fact['before'],'finding_history_previous')
                if fact['status']=='CURRENT':
                    require(fact['expected']==current and fact['confirmation']['valid'],'finding_history_applicability')
                    current['current']=fact['candidate']
                require(current==fact['after'],'finding_history_pointer')
            previous=key
            rows.append(item)
        require(rows and current==head(db,goal),'finding_history_head')
        return dict(head=current,records=rows,historical=True,permission=False)

def admit(build):
    """Check the assembled overlay and live entry points before serving any command."""
    from config import pilot_genesis as g
    from . import revision_sources as s, revision_delivery as d
    g.recheck_build(build)
    pins,review=g.build_facts(build)
    require(review['author']!=review['reviewer'] and review['revisions']==PROFILE,'finding_review')
    import sys
    from . import public_documents as p
    from pathlib import Path
    from types import CodeType

    for module,functions in (
        ('revision_book',(Book.calculate,Book.current,Book.publish,Book.update,Book.difference,Book.offer_locked,history)),
        ('revision_sources',(s.Amount.execute,s.Amount.consume,s.Pickup.execute,s.Pickup.consume,
                             s.Issuer.answer,s.merchant_confirmation,s.confirm)),
        ('revision_delivery',(d.Desk.issue,d.authenticated,d.past))):
        loaded=sys.modules['app.'+module]
        path=Path(loaded.__file__)
        source=path.read_bytes()
        require(p.ident.sha(source)==pins['pins']['app/'+module+'.py'],'finding_callback_source')
        compiled=compile(source,str(path),'exec',dont_inherit=True,optimize=sys.flags.optimize)
        for fn in functions:
            if fn.__name__==fn.__qualname__:
                require(d.hosts.observe_local_capability_code_v01(fn).source_sha256==
                        pins['pins']['app/'+module+'.py'],'finding_callback_changed')
            else:
                name,member=fn.__qualname__.split('.')
                cls,=(x for x in compiled.co_consts if isinstance(x,CodeType) and x.co_name==name)
                method,=(x for x in cls.co_consts if isinstance(x,CodeType) and x.co_name==member)
                require(fn is getattr(getattr(loaded,name),member) and method==fn.__code__
                        and fn.__globals__ is vars(loaded)
                        and fn.__module__==getattr(loaded,name).__module__==loaded.__name__,'finding_method_changed')
