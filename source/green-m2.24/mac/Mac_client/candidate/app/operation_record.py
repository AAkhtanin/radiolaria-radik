"""Shared transport invariants. Each domain validates authority and effects independently."""
import json
from .public_documents import require, digest, raw


def stage(book,key,wire,**fields):
    op=wire['value']['operation']
    require(key not in book['journal'] and op not in book['queue'] and key not in book['sends'],'already_staged')
    row=dict(operation=op,body=wire,sha256=digest(wire),state='PREPARED',**fields)
    book['journal'][key]=row
    book['queue'].append(op)
    return row


def release(book,key,now,*,actor=None,account=None):
    """Caller commits this transition before returning the body to the transport."""
    row=book['journal'][key]
    require(row['state']=='PREPARED' and book['queue']==[row['operation']] and key not in book['sends']
            and row['body']['value']['operation']==row['operation'] and digest(row['body'])==row['sha256'],
            'not_prepared')
    if row['body']['value'].get('kind') in ('print_debit','delivery_debit'):
        from . import funds
        require(actor is not None,'account_read_required')
        row['allocation']=funds.allocate(actor,row['body'],account)
    row.update(state='UNKNOWN',released_at=now)
    book['queue'].remove(row['operation'])
    book['sends'].append(key)
    return row['body']


def answer(last,response,kind,row):
    q=last['query']
    require(last['state']=='WAITING' and response['query']==digest(q)
            and response['kind']==kind and response['operation']==row['operation']
            and response['body_sha256']==row['sha256'] and
            q['value']['at']<=response['at']<q['value']['until'],'other_answer')


def replay(stored,wire):
    require(stored[0]==raw(wire),'original_body_conflict')
    return json.loads(stored[1])


def settled(state,closed):
    require(state==closed,'existing_obligation')
