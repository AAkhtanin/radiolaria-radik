"""A buyer's next step is distinct from a receiver's veto or disposition."""
from . import funds, freight, print_journal as j, buyer_step
from .public_documents import require, digest, raw


class Decision:
    def __init__(self,home,actor,wire,transport,stops,follow,log):
        self.home,self.actor,self.wire=home,actor,wire
        self.transport,self.stops,self.follow,self.log=transport,stops,follow,log
        self.held=self.need=None
        self.subject=dict(operation=wire['value']['operation'],body=digest(wire))
        self.until=wire['value']['decision']['value']['expires']

    def inspect(self,rights):
        a=self.actor
        body=a.read('buyer','command',self.wire)
        op=body['operation']
        require(self.subject==dict(operation=op,body=digest(self.wire)) and
                body['kind']==j.PAY and a.now()<self.until,'other_delivery')
        book=self.transport()
        matches=[(k,r) for k,r in book['journal'].items() if r['operation']==op]
        require(len(matches)==1,'ambiguous_operation')
        key,row=matches[0]
        sent=key in book['sends']
        with funds.journal(a) as db:
            allocated=db.execute('SELECT wire FROM allocations WHERE op=?',(op,)).fetchone()
        require(row['sha256']==digest(self.wire) and row['body']==self.wire and
                row['state']==('UNKNOWN' if sent else 'PREPARED') and
                book['sends'].count(key)==int(sent) and book['queue'].count(op)==int(not sent)
                and allocated==((raw(self.wire),) if sent else None),'handoff_conflict')
        opinion=self.follow['receipt']
        role=opinion['value']['context']['role']
        require(role in ('buyer','bank'),'veto_issuer')
        finding=a.read(role,'h11_finding',opinion)
        context=finding['context']
        stops=self.stops()
        stop=stops[role]
        require(not any(v for k,v in stops.items() if k!=role),'other_stop')
        if stop:
            v=a.read(role,'finance_stop',stop)
            require(v['role']==role and v['scope']==funds.STOP and v['choice']=='STOP_NEW_DEBITS'
                    and v['executor']==a.action_pin,'wrong_veto')
        require(context['route']=='veto' and context['reference']==digest(self.wire) and
                context['source']==digest(dict(veto=digest(stop) if stop else None)) and
                a.now()<finding['until'] and not finding['permission'] and
                finding['selection']==('STATUS_ONLY' if stop else 'ORDINARY_GUARDS'),'stop_changed')
        if self.held:
            require(sent and freight.check(a,self.wire,self.held)=='HELD','not_held')
        if self.need:
            need=a.read('buyer','delivery_need',self.need)
            require(self.held and need['operation']==op and need['receipt']==digest(self.held)
                    and need['needed'] is False and a.now()<need['until'],'need_not_established')
        facts=dict(transmitted=sent,held=bool(self.held),stopped=bool(stop),
                   read=rights==dict(read=j.READ),unneeded=bool(self.need))
        return facts,dict(transport=row,veto=stop,opinion=opinion,held=self.held,need=self.need)

    def review(self,rights):
        return buyer_step.Step(self.home,'stop',self.subject,self.until,rights,self.inspect,self.log)

    def confirm(self,answer):
        require(freight.check(self.actor,self.wire,answer)=='HELD','other_outcome')
        self.held=answer

    def take(self,step,ticket):
        chosen=ticket['value']['selection']
        if chosen is None:
            step.revoke()
            return None
        return step.use(ticket,chosen)
