"""Signed continuation on the two local M5 ledgers."""
import time, json
from . import math5_owner as m5, math7_bridge as bridge, public_documents as doc
from .public_documents import digest, require, raw

SCOPE = 'green.lab.7'
FACT, ASK, STATE, EVENT, PAPER, ROOT = [SCOPE+'.'+s for s in (
    'fact','free','state','event','source','allow')]
COVER = 'serves.Rye'
tick = time.perf_counter_ns


def install(h):
    m5.install(h)
    with h.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS continuity(c TEXT PRIMARY KEY, body BLOB)')


def release_cost(ledger):
    hold = sum(r[2] for r in ledger if r[3]=='pending')
    settled = sum(r[2] for r in ledger if r[3]=='observed')
    require(hold+settled == sum(r[2] for r in ledger) <= 2 and
            len({r[1] for r in ledger})==len(ledger), 'duplicate_charge')
    return dict(allocated=hold+settled, pending=hold, confirmed=settled)


class Party(m5.Owner):
    def __init__(self,h,side,peer,grants):
        super().__init__(h,side,peer,grants)
        self.card=h.domains.card()
        bridge.install(self)

    def valid(self,c):
        g=self.grants[c]
        other='buyer' if self.role=='printer' else 'printer'
        require(g['case']==c and g['buyer']!=g['printer'] and g['purpose']==SCOPE
                and g[self.role]==self.me and g[other]==self.peer['signer'] and g['cap']==2
                and g['issued']<=time.time()<g['until'], 'authority')
        return g

    def save(self,db):
        token=doc.sign(self.keys,STATE,self.s)
        db.execute('INSERT INTO continuity VALUES (?,?) ON CONFLICT(c) DO UPDATE SET body=excluded.body',
                   (self.c,raw(token)))

    def command(self,x):
        t=tick()
        c=self.c=x['case']
        g=self.valid(c)
        with self.h.db() as db:
            row=db.execute('SELECT body FROM continuity WHERE c=?',(c,)).fetchone()
        if not row:
            self.open(c,{})
            self.s=dict(case=c,grant=digest(g),step=0,rev=0,previous=None,post=None,book=None)
        else:
            self.s=doc.verify(self.card,STATE,json.loads(row[0]))
        s=self.s
        require(s['case']==c and s['grant']==digest(self.check(c)), 'history')
        self.event=dict(command=x['op'],case=c,local=self.me,parent=s['previous'],step=s['step']+1,
                        work=[],fields=[],map_ns=0,check_ns=0,permits_purchase=False)
        turn,fresh=self.h.submit(dict(text='Local continuation '+c+' '+x['op'],files=[],
                                      submission_id=m5.uid()),kind='M7_LAB')
        require(fresh,'turn')
        status=self.step(x)
        self.close(c,status)
        s['step']+=1
        info=self.history(c)
        self.event.update(history=info,status=status,rev=s['rev'],balance=release_cost(info['attempts']),
                          turn=turn,elapsed_ns=tick()-t)
        signed=doc.sign(self.keys,EVENT,self.event)
        job=dict(id=digest(dict(turn=turn,actor=SCOPE)),turn=turn,actor=SCOPE,
                 state='M7_RECORD',entry=signed)
        self.h.save_job(job,new=True)
        require(self.h.prior_job(turn,SCOPE)==job and doc.verify(self.card,EVENT,signed)==self.event,'saved')
        s['previous']=digest(job)
        with self.h.db() as db:
            self.save(db)
            stored=db.execute('SELECT length(body) FROM continuity WHERE c=?',(c,)).fetchone()[0]
            receipts=db.execute('SELECT coalesce(sum(length(raw)+coalesce(length(evidence),0)),0) FROM attempts WHERE case_id=?',(c,)).fetchone()[0]
        self.last=dict(record=self.event,job=s['previous'],state_bytes=stored,
                       receipt_bytes=receipts,job_bytes=len(raw(job)),total_ns=tick()-t)
        return job


class Issuer(Party):
    def step(self,x):
        wire=x['wire']
        d=self.stock[self.c]
        g=self.check(self.c)
        self.event.update(request=digest(wire),reply=None,burden=0)
        self.reply=None
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if wire['purpose']==ASK:
                v=doc.verify(self.peer,ASK,wire)
                require(v['case']==self.c and v['grant']==digest(g) and v['field']==COVER
                        and v['version']==g['version'] and d['share'],'compatibility')
                bank=dict(g['bank'],fee=v['fee'],serves=dict(Oak=True,Rye=d['coverage']))
                a=dict(case=self.c,until=g['until'],facts=bank,grant=digest(g),
                       ticket=v['ticket'],version=g['version'],request=digest(wire))
                self.s['post']=self.reply=doc.sign(self.keys,FACT,a)
                self.event['fields']=['X.serves.Rye']
                field,amount,status=COVER,0,'STATED'
            elif wire['purpose']==bridge.hr.P+'request':
                v=bridge.hr.check(self.peer,'request',wire,self.c)
                require(self.s['post'] and d['cost']<=2 and d['fee']==v['item']['subject']['fee'],'issuer_terms')
                if not d['consent']:
                    return 'OWNER_DENIED'
                self.reply=bridge.respond(self,db,wire,self.s['post'],d['minimum'],d['consent'],d['fee'])
                self.event.update(fields=['X.minimum','X.fee','X.expense'],burden=d['cost'])
                field,amount,status='processor',2,'RECORDED'
            else:
                require(wire['purpose']==bridge.hr.P+'query','kind')
                if not d['read']:
                    return 'READ_DENIED'
                try:
                    self.reply=bridge.lookup(self,db,wire,True)
                except ValueError as e:
                    if str(e)!='wrong_read':
                        raise
                    return 'NO_EVIDENCE'
                self.event.update(fields=['research_answers.original'],reply=digest(self.reply),
                                  original=digest(self.reply['value']['original']))
                return 'FOUND'
            self.check(self.c)
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?)',
                       (v['ticket'],self.c,field,amount,raw(wire),raw(self.reply),'observed'))
            self.event['reply']=digest(self.reply)
            self.save(db)
        return status
