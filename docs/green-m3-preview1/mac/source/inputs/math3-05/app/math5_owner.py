"""Two conditional Home roles, each with its own SQLite history. No effect capability."""
import json, time, uuid
from . import math5_plan as plan, public_documents as p, estimate_contract as contract
from . import math3_ask as ask, math3_tariff as tariff
from .math5_plan import COST, SCOPE

REQ,REP,MARK=[SCOPE+s for s in ('.question','.receipt','.boundary')]
require=p.require
uid=lambda:str(uuid.uuid4())


def install(h):
    with h.db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS joint(case_id TEXT PRIMARY KEY, terms TEXT, local TEXT, phase TEXT);
        CREATE TABLE IF NOT EXISTS attempts(ticket TEXT PRIMARY KEY, case_id TEXT, field TEXT,
        charge INTEGER, raw BLOB, evidence BLOB, state TEXT, UNIQUE(case_id,field));
        CREATE TABLE IF NOT EXISTS endings(case_id TEXT PRIMARY KEY, body BLOB);
        """)


class Owner:
    def __init__(self,h,role,peer,grants):
        self.h,self.role,self.peer,self.grants=h,role,peer,grants
        self.me=h.domains.card()['signer']
        self.keys=h.folder/'domain-visitor'
        self.events=[]

    def valid(self,c):
        g=self.grants[c]
        p.shape(g,'case buyer printer n T mode allow cap issued until purpose stock')
        require(g['case']==c and g['purpose']==SCOPE and g['stock']==1 and g['cap']==6
                and g[self.role]==self.me and g['printer' if self.role=='buyer' else 'buyer']==self.peer['signer']
                and g['issued']<=time.time()<g['until'],'scope')
        return g

    def open(self,c,local):
        g=self.valid(c)
        with self.h.db() as db:
            db.execute('INSERT INTO joint VALUES (?,?,?,?)',(c,p.digest(g),json.dumps(local),'ready'))

    def check(self,c):
        g=self.valid(c)
        with self.h.db() as db:
            row,=db.execute('SELECT terms FROM joint WHERE case_id=?',(c,))
            require(row[0]==p.digest(g),'grant')
        return g

    def ledger(self,c):
        with self.h.db() as db:
            return list(db.execute('SELECT ticket,field,charge,state FROM attempts WHERE case_id=? ORDER BY rowid',(c,)))

    def close(self,c,phase):
        with self.h.db() as db:
            db.execute('UPDATE joint SET phase=? WHERE case_id=?',(phase,c))
        return phase

    def history(self,c):
        with self.h.db() as db:
            row=db.execute('SELECT terms,phase FROM joint WHERE case_id=?',(c,)).fetchone()
            mark=db.execute('SELECT body FROM endings WHERE case_id=?',(c,)).fetchone()
        rows=self.ledger(c)
        return dict(case=c,grant=row[0],phase=row[1],attempts=list(map(list,rows)),spent=sum(v[2] for v in rows),
                    end=p.digest(json.loads(mark[0])) if mark else None)

    def command(self,c):
        require(self.role in ('buyer','printer') and self.valid(c),'owner')
        turn,fresh=self.h.submit(dict(text='Local conditional exchange '+c,files=[],submission_id=uid()),kind='M5_CHECK')
        require(fresh,'submission')
        start=time.perf_counter_ns()
        self.act(c)
        info=self.history(c)
        job=dict(turn=turn,actor=SCOPE,id=p.digest(dict(turn=turn,actor=SCOPE)),state='M5_RECORD',entry=info)
        self.h.save_job(job,new=True)
        require(self.h.prior_job(turn,SCOPE)==job,'record')
        self.events.append(dict(info=info,job=p.digest(job),elapsed_ns=time.perf_counter_ns()-start))
        return job


class Printer(Owner):
    def receive(self,packet):
        kind=packet['purpose']
        require(kind in (REQ,MARK),'operation')
        data=p.verify(self.peer,kind,packet)
        c=data['case']
        g=self.valid(c)
        require(data['grant']==p.digest(g),'scope')
        return c,kind,data,g

    def act(self,c):
        kind,data,g=self.inbound
        with self.h.db() as db:
            row=db.execute('SELECT terms FROM joint WHERE case_id=?',(c,)).fetchone()
        if not row:
            self.open(c,{})
        self.check(c)
        ledger=self.ledger(c)
        before=sum(v[2] for v in ledger)
        if kind==MARK:
            p.shape(data,'case grant tickets spent')
            require(data['tickets']==[v[0] for v in ledger] and data['spent']==before,'receipt boundary')
            with self.h.db() as db:
                db.execute('INSERT OR IGNORE INTO endings VALUES(?,?)',(c,p.raw(data)))
                stored,=db.execute('SELECT body FROM endings WHERE case_id=?',(c,)).fetchone()
                require(stored==p.raw(data),'changed boundary')
            self.reply=None
            return self.close(c,'acknowledged')
        p.shape(data,'case grant field ticket before')
        k,ticket=data['field'],data['ticket']
        require(k in ('b','k') and k in g['allow'],'field')
        with self.h.db() as db:
            old=db.execute('SELECT raw,evidence FROM attempts WHERE ticket=?',(ticket,)).fetchone()
            ended=db.execute('SELECT 1 FROM endings WHERE case_id=?',(c,)).fetchone()
        if old:
            require(old[0]==p.raw(data),'same invocation')
            self.reply=json.loads(old[1])
            return
        require(not ended and data['before']==before and before+COST[k]<=6 and
                all(v[1]!=k for v in ledger),'budget')
        if self.lookup:
            self.reply=None
            return self.close(c,'missing')
        n=g['n']
        d=self.stock(c)
        f=contract.fields(contract.project(contract.encode(n,d,contract.PAPER,contract.BOX),ask.code(n,d)))
        value=f['places'] if k=='b' else tariff.started_kg(f['total_gross_dmg'])
        claim=dict(ticket=ticket,request=p.digest(data),case=c,field=k,value=value,attempt=uid())
        bodies=[claim]
        if self.injection in ('conflict_left','conflict_right'):
            other=dict(claim,value=value+1)
            bodies=[claim,other] if self.injection=='conflict_left' else [other,claim]
        envelope=dict(ticket=ticket,commit=claim['attempt'],claims=bodies)
        if self.injection=='rolled':
            envelope['commit']=uid()
        if self.injection=='foreign':
            envelope['claims']=[dict(claim,case=uid())]
        raw=p.sign(self.keys,REP,envelope)
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check_time(g)
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                       (ticket,c,k,COST[k],p.raw(data),p.raw(raw),'issued'))
            if self.injection=='supplier_rollback':
                db.rollback()
                self.reply=None
                return
        self.reply=raw
        self.close(c,'issued')

    @staticmethod
    def check_time(g):
        require(g['issued']<=time.time()<g['until'],'time')

def inspect(peer,doc,q):
    value=p.verify(peer,REP,doc)
    p.shape(value,'ticket commit claims')
    claims=value['claims']
    require(type(claims) is list and 1<=len(claims)<=2,'list')
    for f in claims:
        p.shape(f,'ticket request case field value attempt')
        if (f['ticket']!=q['ticket'] or value['ticket']!=q['ticket'] or f['case']!=q['case']
            or f['field']!=q['field'] or f['request']!=p.digest(q)):
            return 'binding',None
        if f['attempt']!=value['commit']:
            return 'attempt',None
        require(type(f['value']) is int and 1<=f['value']<=1920,'projection')
    if len({p.digest(f) for f in claims})!=1:
        return 'conflict',None
    return 'accepted',claims[0]['value']


class Buyer(Owner):
    def choose(self,g,B,known,left):
        result=plan.step(self.tables,g['n'],B,g['T'],g['mode'],g['allow'],known,left)
        self.plans.append(dict(known=known.copy(),left=left,step=result))
        return result

    def question(self,c,k):
        g=self.check(c)
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            before,unknown=db.execute("SELECT coalesce(sum(charge),0),count(*)-count(evidence) FROM attempts WHERE case_id=?",(c,)).fetchone()
            require(not unknown and k in g['allow'] and before+COST[k]<=g['cap'],'cap')
            q=dict(ticket=uid(),case=c,grant=p.digest(g),field=k,before=before)
            raw=p.sign(self.keys,REQ,q)
            require(self.valid(c) and self.right('send'),'send')
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,NULL,?)',
                       (q['ticket'],c,k,COST[k],p.raw(raw),'pending'))
        return raw

    def consume(self,c,q,reply):
        if reply is None:
            return 'uncertain',None
        self.check(c)
        status,v=inspect(self.peer,reply,q)
        if status=='accepted' and not self.right('consume'):
            status,v='revoked',None
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            prior,=db.execute('SELECT evidence FROM attempts WHERE case_id=? AND ticket=?',(c,q['ticket'])).fetchone()
            require(not prior or prior==p.raw(reply),'different envelope')
            db.execute('UPDATE attempts SET evidence=?,state=? WHERE ticket=?',(p.raw(reply),status,q['ticket']))
            if self.rollback:
                db.rollback()
                return 'uncertain',None
            require(self.valid(c),'save')
        return status,v

    def boundary(self,c,g):
        rows=self.ledger(c)
        mark=dict(case=c,grant=p.digest(g),tickets=[r[0] for r in rows],spent=sum(r[2] for r in rows))
        with self.h.db() as db:
            db.execute('INSERT OR IGNORE INTO endings VALUES(?,?)',(c,p.raw(mark)))
            stored,=db.execute('SELECT body FROM endings WHERE case_id=?',(c,)).fetchone()
            require(stored==p.raw(mark),'unchanged')
        if self.right('ack'):
            self.exchange('end',p.sign(self.keys,MARK,mark))

    def act(self,c):
        self.plans=[]
        known={}
        if self.recovering:
            g=self.check(c)
            with self.h.db() as db:
                terms,phase=db.execute('SELECT local,phase FROM joint WHERE case_id=?',(c,)).fetchone()
                docs=list(db.execute('SELECT raw,evidence,state FROM attempts WHERE case_id=? ORDER BY rowid',(c,)))
            B=json.loads(terms)['B']
            if not self.right('restore'):
                return
            if phase in ('yes','no'):
                if self.retry_ack:
                    self.boundary(c,g)
                return
            if phase!='uncertain':
                return
            for original,reply,state in docs:
                request=json.loads(original)
                q=p.verify(self.card,REQ,request)
                if reply:
                    require(state=='accepted','prior')
                    status,v=inspect(self.peer,json.loads(reply),q)
                else:
                    status,v=self.consume(c,q,self.exchange('lookup',request))
                if status!='accepted':
                    return self.close(c,status)
                known[q['field']]=v
        else:
            g=self.valid(c)
            B=self.budget
            self.open(c,dict(B=B))
        for _ in range(3):
            self.check(c)
            spent=sum(x[2] for x in self.ledger(c))
            step=self.choose(g,B,known,g['cap']-spent)
            if step in ('yes','no'):
                # A revoked right to finalize leaves an explicit local hold.
                # Keep existing receipts and fees. Do not issue a boundary.
                if not self.right('save'):
                    return self.close(c,'revoked')
                self.valid(c)
                self.close(c,step)
                if self.ledger(c):
                    self.boundary(c,g)
                return
            if step not in ('b','k'):
                return self.close(c,step)
            if self.recovering:
                return self.close(c,'new_permission_required')
            if not self.right('send'):
                return self.close(c,'blocked')
            raw=self.question(c,step)
            q=raw['value']
            reply=self.exchange('ask',raw)
            status,v=self.consume(c,q,reply)
            if status!='accepted':
                return self.close(c,status)
            known[step]=v
        raise AssertionError('too many questions')
