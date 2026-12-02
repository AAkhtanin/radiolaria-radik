"""Public, order-bound progress records and read-only wire contracts."""
import secrets
from . import checkout_protocol as checkout

c=checkout.c
STAGES=('ACCEPTED','PREPARING','READY')
EVENT='NETWORK12_KITCHEN_PROGRESS'
READ='NETWORK12_KITCHEN_PROGRESS_READ'
RESULT='NETWORK12_KITCHEN_PROGRESS_RESULT'
WIRE='green.network08_kitchen_wire.v01'
ADVANCE='RECORD_SIMULATED_KITCHEN_PROGRESS'
READ_CAP='READ_KITCHEN_OUTCOME'


def target(run_id,order_id,ticket_id):
    for ref,prefix in ((run_id,'portable:'),(order_id,'gameorder:'),(ticket_id,'kitchenticket:')):
        c.ref(ref)
        c.require(ref.startswith(prefix),'network12_progress_target_domain')
    return dict(run_id=run_id,order_id=order_id,ticket_id=ticket_id)


def verify_chain(chain,subject,issuer,now):
    c.require(type(chain) is list and len(chain)<=2,'network12_progress_chain_bound')
    previous=subject['ticket_id']
    recorded_at=0
    for index,envelope in enumerate(chain,1):
        body=c.verify(envelope,issuer['public_keys'],EVENT,c.sha(subject))
        c.shape(body,('version','subject','issuer','instance','epoch','previous_ref','sequence','stage',
            'recorded_at','root_decision_ref','simulated','event_id'))
        c.require(body['version']=='green.network12_kitchen_progress.v01' and body['subject']==subject
            and body['issuer']==checkout.PIZZERIA and body['instance']==issuer['instance'] and body['epoch']==1
            and body['simulated'] is True and type(body['sequence']) is int and body['sequence']==index
            and body['stage']==STAGES[index] and body['previous_ref']==previous
            and type(body['recorded_at']) is int and recorded_at<=body['recorded_at']<=now,
            'network12_progress_chain_binding')
        c.ref(body['root_decision_ref'])
        c.require(body['event_id']=='kitchenprogress:'+c.sha({k:v for k,v in body.items() if k!='event_id'}),
            'network12_progress_event_identity')
        previous=body['event_id']
        recorded_at=body['recorded_at']
    return previous


def read_request(subject,sender,receiver,now):
    request=dict(version='green.network12_progress_request.v01',subject=subject,
        sender=sender['instance'],receiver=receiver['instance'],issued_at=now,deadline=now+60,nonce=secrets.token_hex(32))
    request['request_id']='progressread:'+c.sha(request)
    return request


def check_request(request,sender,receiver,now):
    c.shape(request,('version','subject','sender','receiver','issued_at','deadline','nonce','request_id'))
    subject=request['subject']
    c.shape(subject,('order_id','ticket_id','run_id'))
    target(subject['run_id'],subject['order_id'],subject['ticket_id'])
    c.hash_value(request['nonce'])
    c.require(request['version']=='green.network12_progress_request.v01'
        and subject['run_id']==sender['run_id']==receiver['run_id']
        and (request['sender'],request['receiver'])==(sender['instance'],receiver['instance'])
        and type(request['issued_at']) is int and type(request['deadline']) is int
        and request['issued_at']<=now<request['deadline']<=request['issued_at']+60
        and request['request_id']=='progressread:'+c.sha({k:v for k,v in request.items() if k!='request_id'}),
        'network12_progress_request_binding')
    return subject


def check_response(envelope,request,receiver,original,commitment,received_at):
    body=c.verify(envelope,receiver['public_keys'],RESULT,commitment)
    c.shape(body,('version','subject','request_id','issuer_instance','checked_at','chain'))
    c.require(body['version']=='green.network12_progress_response.v01'
        and body['subject']==request['subject'] and body['request_id']==request['request_id']
        and body['issuer_instance']==receiver['instance']
        and type(body['checked_at']) is int and request['issued_at']<=body['checked_at']<=received_at<request['deadline'],
        'network12_progress_response_binding')
    verify_chain(body['chain'],body['subject'],original,body['checked_at'])
    return body


def require_extension(previous,new):
    c.require(len(previous)<=len(new) and previous==new[:len(previous)],'network12_progress_stale_or_conflicting')


def view(subject,chain,*,observed_at,received_at=None):
    event=None if not chain else chain[-1]['value']
    return dict(subject=subject,stage=STAGES[len(chain)],sequence=len(chain),
        event_id=subject['ticket_id'] if not event else event['event_id'],
        issuer_instance=None if not event else event['instance'],
        event_recorded_at=None if not event else event['recorded_at'],
        observed_at=observed_at,received_at=received_at,simulated=True)
