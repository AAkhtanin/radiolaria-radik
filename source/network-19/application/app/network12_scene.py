"""Customer-side observations of signed kitchen progress, with no write route."""
import time
from . import network11_scene as base, network12_progress as progress
from .network08_kitchen_channel import Context, Enrollment

c=progress.c


def receiver_roster(folder,original,epoch):
    c.require(type(epoch) is int and epoch in (1,2),'network12_progress_epoch_binding')
    if epoch==1:
        return original
    peer=original['peers']['kitchen']
    receipt=base.base.read(folder,'kitchen_enrollment_receipt.json')
    value=c.verify(receipt,original['peers']['customer']['public_keys'],
        'NETWORK08_KITCHEN_REENROLLMENT_RECORD',c.sha(original))
    c.shape(value,('previous_export_sha256','peer'))
    receiver=base.identity.public(value['peer'],original['source_build'])
    c.require(value['previous_export_sha256']==c.sha(peer) and receiver['role']=='kitchen'
        and receiver['run_id']==peer['run_id'] and receiver['instance']!=peer['instance'],
        'network12_progress_recovered_peer')
    return dict(original,peers=dict(original['peers'],kitchen=receiver))


def check_observation(row,subject,folder,original):
    c.shape(row,('version','epoch','request','response','received_at'))
    c.require(row['version']=='green.network12_customer_observation.v01'
        and type(row['received_at']) is int and row['received_at']<=int(time.time()),
        'network12_observation_record')
    cfg=receiver_roster(folder,original,row['epoch'])
    sender=cfg['peers']['customer']
    receiver=cfg['peers']['kitchen']
    commitment=c.sha(cfg)
    request=c.verify(row['request'],sender['public_keys'],progress.READ,commitment)
    c.require(progress.check_request(request,sender,receiver,row['received_at'])==subject,
        'network12_observation_ticket')
    response=progress.check_response(row['response'],request,receiver,
        original['peers']['kitchen'],commitment,row['received_at'])
    return request['request_id'],response


def read_history(folder,original,purchases):
    result={}
    known={row['order_id']:row for row in purchases if row and row['ticket_id'] is not None}
    path=folder/'network12_observations'
    if not path.exists():
        return result
    for directory in sorted(path.iterdir()):
        identifier='gameorder:'+directory.name
        c.require(identifier in known and directory.is_dir(),'network12_observation_foreign_order')
        order=known[identifier]
        subject=progress.target(original['run_id'],identifier,order['ticket_id'])
        previous=[]
        seen=set()
        for index,file in enumerate(sorted(directory.iterdir(),key=lambda p:int(p.stem)),1):
            c.require(file.name==f'{index}.json','network12_observation_sequence')
            row=base.base.read(directory,file.name)
            request,response=check_observation(row,subject,folder,original)
            c.require(request not in seen,'network12_observation_duplicate_request')
            seen.add(request)
            progress.require_extension(previous,response['chain'])
            previous=response['chain']
            result[identifier]=progress.view(subject,previous,observed_at=response['checked_at'],received_at=row['received_at'])
    return result


class CustomerScene(base.CustomerScene):
    routes=base.CustomerScene.routes+('refresh_progress',)

    def __init__(self,*args,scene='kitchen_progress'):
        super().__init__(*args,scene=scene)
        self.observations={}
        self.chains={}
        self.read_counts={}

    def snapshot(self):
        return dict(super().snapshot(),progress_reads_enabled=True,kitchen_progress=self.observations)

    def refresh_progress(self,body):
        c.shape(body,('order_id','ticket_id'))
        matches=[row for row in (self.received,self.cart_result) if row and row['ticket_id'] is not None
            and (row['order_id'],row['ticket_id'])==(body['order_id'],body['ticket_id'])]
        c.require(len(matches)==1,'network12_customer_known_ticket')
        grant=base.action.current_owner()
        c.require('READ_KITCHEN_PROGRESS' in grant['capabilities'],'network12_customer_progress_permission')
        subject=progress.target(self.game_boot['run_id'],body['order_id'],body['ticket_id'])
        client=self.kitchen_client
        enrolled=Enrollment.acquire(client.folder,client.original,recovery=client.recovery)
        cfg=c.decode(enrolled.config_bytes)
        epoch=2 if client.recovery else 1
        c.require(cfg==receiver_roster(self.folder,self.context.config,epoch),'network12_receiver_roster_consistent')
        if client.recovery:
            client.network.admit_kitchen(enrolled)
        ctx=Context(client.folder,cfg,client.own,client.cap,client.keys,enrolled)
        sender=cfg['peers']['customer']; receiver=cfg['peers']['kitchen']
        request=progress.read_request(subject,sender,receiver,int(time.time()))
        signed=c.sign(client.cap,client.keys,progress.READ,request,ctx.sha)
        frame=ctx.connect('kitchen')
        try:
            frame.send(progress.WIRE,'PROGRESS_READ',signed)
            message=frame.receive(progress.WIRE,('PROGRESS_RESULT','PROGRESS_REFUSED'))
            c.require(message['kind']=='PROGRESS_RESULT','network12_progress_read_refused')
            response=message['value']
            ctx.current()
            c.require(base.action.current_owner()==grant,'network12_customer_current_grant')
            received_at=int(time.time())
            observation=dict(version='green.network12_customer_observation.v01',epoch=epoch,request=signed,
                response=response,received_at=received_at)
            _,checked=check_observation(observation,subject,self.folder,self.context.config)
        finally:
            frame.close()
            client.secondary_reporting.extend(ctx.secondary_reporting)
        order=subject['order_id']
        chain=checked['chain']
        progress.require_extension(self.chains.get(order,[]),chain)
        index=self.read_counts.get(order,0)+1
        folder=self.folder/'network12_observations'/order.split(':')[1]
        folder.mkdir(parents=True,exist_ok=True)
        base.identity.save(folder/f'{index}.json',observation)
        self.read_counts[order]=index
        self.chains[order]=chain
        self.observations[order]=progress.view(subject,chain,observed_at=checked['checked_at'],received_at=received_at)

    def command(self,name,body):
        if name=='refresh_progress':
            self.refresh_progress(body)
        else:
            return super().command(name,body)
