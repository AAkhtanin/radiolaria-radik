"""Evidence of completed originals. No sender, receiver store or capability."""
from . import freight_refund as rr, freight, print_journal as j, funds
from .public_documents import require, digest, raw
from .home_estimate import now


class Reader:
    read = j.Identity.read

    def __init__(self, cards):
        require(set(cards)=={'buyer','bank','printer','carrier'} and
                len({v['signer'] for v in cards.values()})==4, 'historical_parties')
        self.cards=cards

    def now(self):
        return now()


def reconstruct(record):
    actor=Reader(record['cards'])
    b=record['book']
    m=record['remedy']
    journal=b['journal']
    require(set(journal)=={j.DEBIT,j.ORDER,j.PAY,j.BOOK} and
            b['sends']==[j.DEBIT,j.ORDER,j.PAY,j.BOOK] and set(m['journal'])=={rr.CREDIT},
            'historical_sequence')
    signed=[]
    for key in b['sends']:
        row=journal[key]
        v=actor.read('buyer','command',row['body'])
        decision=actor.read('buyer','decision',v['decision'])
        receipt=actor.read(j.TARGET[key],'receipt',row['receipt'])
        require(v['kind']==key and decision['approved'] is True and decision['actor']=='simulated_owner'
            and v['receiver']==actor.cards[j.TARGET[key]]['signer']
            and v['operation']==row['operation']==b['scope']['refs'][key]
            and row['sha256']==digest(row['body']) and row['case']==b['scope']['case']
            and row['revision']==b['scope']['revision']
            and all(j.same(value,decision['scope'][k]) for k,value in b['scope'].items()),
            'historical_binding')
        j.valid(decision,v['at'])
        signed.extend((v['at'],receipt['at']))
    debit=journal[j.DEBIT]
    production=journal[j.ORDER]['body']['value']
    require(j.same(production['payment'],dict(request=debit['body'],receipt=debit['receipt']))
            and j.same(production['decision'],debit['body']['value']['decision'])
            and j.same(journal[j.BOOK]['body']['value']['terms']['production_request'],journal[j.ORDER]['body']),
            'historical_print')
    posted=j.check_receipt(actor,debit['body'],debit['receipt'])['effect']
    payment=journal[j.PAY]
    require(freight.check(actor,payment['body'],payment['receipt'])=='POSTED','delivery_not_posted')
    available=rr.settled(actor,b,m)
    credit=m['journal'][rr.CREDIT]
    wire=credit['body']['value']
    response=m['answer']['value']
    effect=credit['receipt']['value']['effect']
    account=response['account']
    funds.check(account)
    require(account['opening']==posted['before'] and posted['posted']==payment['receipt']['value']['effect']['before']
        and credit['operation']==wire['operation']==response['operation']
        and j.same(wire['booking'],journal[j.BOOK]['body']) and j.same(wire['refusal'],journal[j.BOOK]['receipt'])
        and j.same(m['basis'],effect['basis']) and digest(credit['body'])==credit['sha256']==response['body_sha256'],
        'historical_conservation')
    signed.extend([wire['at'],credit['receipt']['value']['at'],m['query']['value']['at'],response['at']])
    require(all(type(t) is int for t in signed) and signed==sorted(signed),'signed_sequence')
    return dict(case=b['scope']['case'],revision=b['scope']['revision'],window=b['scope']['timing'],
        times=signed,account=account,available_minor=available,credit=effect,original=credit['receipt'],
        status=digest(m['answer']),authority=False,operation=credit['operation'],sends=0)
