"""Single-owner kitchen progress transactions and authenticated read projection."""
import json
import time

from . import kitchen_action as root, network12_progress as progress

c=progress.c
EVENT_KIND='SIMULATED_KITCHEN_PROGRESS'


class KitchenProgress:
    role='kitchen'
    routes=('advance_progress',)

    def __init__(self,kitchen,initial):
        self.kitchen=kitchen
        self.context=kitchen.context
        self.original=initial['peers']['kitchen']
        self.db=kitchen.ledger.db

    def accepted(self,order_id,ticket_id):
        row=self.db.execute("""SELECT o.body,o.bank_receipt,o.receipt,o.native_proof
            FROM orders o JOIN tickets t ON t.order_id=o.id
            WHERE o.id=? AND t.id=? AND o.state='TICKET_ISSUED'""",(order_id,ticket_id)).fetchone()
        c.require(row is not None,'network12_progress_wrong_ticket')
        order,bank_receipt,receipt,native_proof=map(json.loads,row)
        body=self.kitchen.old_receipt(dict(receipt=receipt,native_proof=native_proof),order,bank_receipt)
        c.require((body['order_id'],body['ticket_id'])==(order_id,ticket_id),'network12_progress_ticket_binding')
        return progress.target(order['run_id'],order_id,ticket_id)

    def chain(self,subject,now):
        rows=self.db.execute('SELECT body FROM events WHERE kind=? AND order_id=? ORDER BY sequence',
            (EVENT_KIND,subject['order_id'])).fetchall()
        c.require(len(rows)<=2,'network12_owner_progress_bound')
        chain=[]
        for (raw,) in rows:
            record=json.loads(raw)
            c.shape(record,('event','review'))
            event=record['event']
            c.require(record['review']['result']['decision']=='ACCEPT'
                and record['review']['result']['decision_id']==event['value']['root_decision_ref'],
                'network12_owner_progress_review_binding')
            chain.append(event)
        progress.verify_chain(chain,subject,self.original,now)
        return chain

    def snapshot(self):
        self.kitchen.current(progress.READ_CAP)
        rows=self.db.execute('SELECT order_id,id FROM tickets ORDER BY rowid').fetchall()
        now=int(time.time())
        return dict(role=self.role,tickets=[
            progress.view(subject,self.chain(subject,now),observed_at=now)
            for subject in (self.accepted(order,ticket) for order,ticket in rows)])

    def command(self,name,body):
        c.shape(body,('order_id','ticket_id','stage','previous_ref'))
        c.require(name=='advance_progress' and self.kitchen.epoch==1,'network12_progress_epoch')
        grant=self.kitchen.current(progress.ADVANCE)
        c.require(body['stage'] in progress.STAGES[1:],'network12_progress_stage')
        index=progress.STAGES.index(body['stage'])
        self.db.execute('BEGIN IMMEDIATE')
        try:
            subject=self.accepted(body['order_id'],body['ticket_id'])
            now=int(time.time())
            chain=self.chain(subject,now)
            c.require(index<=len(chain)+1,'network12_progress_out_of_sequence')
            predecessor=subject['ticket_id'] if index==1 else chain[index-2]['value']['event_id']
            c.require(body['previous_ref']==predecessor,'network12_progress_predecessor')
            if index<=len(chain):
                c.require(self.kitchen.current(progress.ADVANCE)==grant,'network12_progress_current_grant')
                self.db.commit()
                return dict(self.snapshot(),last_operation=dict(disposition='ALREADY_RECORDED',event=chain[index-1]['value']))
            facts=dict(subject=subject,stage=body['stage'],previous_ref=predecessor,sequence=index)
            review=root.scoped_review('network12:progress:'+c.sha(facts),facts,
                dict(current_kitchen_permission=True,exact_accepted_ticket=True,required_predecessor=True,simulated_only=True),
                root=progress.checkout.PIZZERIA,task=subject['order_id'],
                consent_ref='permission:network12_progress:'+c.sha(grant))
            c.require(review[2].decision=='ACCEPT','network12_progress_root')
            event=dict(facts,version='green.network12_kitchen_progress.v01',issuer=grant['root'],
                instance=self.context.identity['instance'],epoch=grant['epoch'],recorded_at=int(time.time()),
                root_decision_ref=review[2].decision_id,simulated=True)
            event['event_id']='kitchenprogress:'+c.sha(event)
            signed=c.sign(self.kitchen.cap,self.kitchen.keys,progress.EVENT,event,c.sha(subject))
            progress.verify_chain([*chain,signed],subject,self.original,int(time.time()))
            c.require(self.kitchen.current(progress.ADVANCE)==grant and self.db.in_transaction,
                'network12_progress_commit_permission')
            self.kitchen.ledger.event(EVENT_KIND,dict(order_id=subject['order_id']),dict(event=signed,review=root.root_plain(review)))
            c.require(self.chain(subject,int(time.time()))==[*chain,signed],'network12_progress_commit_readback')
            self.db.commit()
            return dict(self.snapshot(),last_operation=dict(disposition='RECORDED',event=event))
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def serve_read(self,frame,envelope):
        self.kitchen.current(progress.READ_CAP)
        customer=self.context.config['peers']['customer']
        request=c.verify(envelope,customer['public_keys'],progress.READ,self.context.sha)
        subject=progress.check_request(request,customer,self.context.identity,int(time.time()))
        c.require(frame.peer=='customer' and self.accepted(subject['order_id'],subject['ticket_id'])==subject,
            'network12_read_ticket_binding')
        now=int(time.time())
        reply=dict(version='green.network12_progress_response.v01',subject=subject,request_id=request['request_id'],
            issuer_instance=self.context.identity['instance'],checked_at=now,chain=self.chain(subject,now))
        self.kitchen.current(progress.READ_CAP)
        c.require(now<request['deadline'],'network12_progress_read_expired')
        frame.send(progress.WIRE,'PROGRESS_RESULT',c.sign(self.kitchen.cap,self.kitchen.keys,
            progress.RESULT,reply,self.context.sha))
