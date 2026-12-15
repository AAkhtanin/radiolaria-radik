"""Single-need paid pickup. A comparison documents a selection, never a spend right."""
import time
from . import public_documents as p, home_public_terms as terms, home_pickup_wire as pickup
from .print_journal import reference, same
from .public_documents import require, digest

P='green.training.mill.v01.'
TARGET={'pay':'bank','credit':'bank','supply':'mill','refund':'mill','replace':'mill'}
PRIOR={'pay':None,'supply':'pay','refund':'supply','replace':'supply','credit':'refund'}
STATE={'pay':'POSTED','credit':'REVERSED','supply':'LOT_COMMITTED','refund':'CLOSED_FOR_REFUND',
       'replace':'REPLACEMENT_COMMITTED'}
OPTIONS=['refund','replace']


def now():
    return int(time.time())


def read(card,kind,doc):
    v=p.verify(card,P+kind,doc)
    require(v['issuer']==card['signer'] and type(v['at']) is int and v['at']<=now(),'mill_signer')
    return v


def match(old,new):
    require(old['schema']==terms.ALL_IN_PURPOSE and new['schema']==terms.PURPOSE
            and old['revision']<new['revision'] and old['issued']<=new['issued']
            and all(same(old[k],new[k]) for k in ('issuer','owner','inventory','package','item','product'))
            and same(old['terms'],dict(new['terms'],basis=terms.ALL_IN)),'reconsider_offer')


def eligibility(cfg,proposal):
    q=proposal['quote']
    bundle,doc,seller,buyer=pickup.quote(q)
    original=p.verify(seller,terms.ALL_IN_PURPOSE,proposal['public'])
    match(original,doc)
    require(seller==cfg['mills'][doc['issuer']] and buyer==cfg['buyer'] and q['rule']==cfg['policy']
            and proposal['need']==cfg['need'] and proposal['comparison']==cfg['comparison']
            and proposal['receiver']==cfg['receiver'] and proposal['bank']==cfg['bank']['signer']
            and cfg['public'][doc['issuer']]==digest(proposal['public']),'purchase_scope')
    pickup.batch(proposal['lot'])
    verdict=terms.check_response(q['listing'],buyer,q['data']['request'],bundle,q['rule'],now())
    require(verdict['reason']=='FITS' and now()<min(cfg['until'],original['until'],
            pickup.receiver(proposal['receiver'])['until'],bundle['offer']['value']['until']),'offer_expired')
    return doc


def firm(cfg,proposal,offer):
    doc=eligibility(cfg,proposal)
    seller=doc['issuer']
    m=read(cfg['mills'][seller],'firm',offer)
    require(m['request']==digest(proposal) and m['amount']==doc['terms']['price_minor']
            and m['currency']==doc['terms']['currency']=='GAME_EUR' and m['basis']==terms.ALL_IN
            and m['options']==OPTIONS and m['replacement_extra']==0 and m['lot']==proposal['lot']
            and now()<m['until']<=min(doc['until'],cfg['until']),'changed_firm')
    return m


def disposition(packet,receipt,choice):
    t=pickup.inspect(packet)
    card=packet['order']['receiver']['card']
    m=pickup.reviewed(card,pickup.RECEIPT,receipt)
    require(m['id']==pickup.decision_id(t) and m['packet']==digest(packet) and m['transfer']==t['transfer']
            and m['lot']==t['lot'] and m['cook']==t['recipient'] and m['choice']==choice
            and t['issued']<=m['issued']<m['until']<=t['until'] and
            m['after']-m['before']==m['delta']==int(choice=='ACCEPT'),'different_disposition')
    return m


def recipient(cfg,kind,seller):
    return cfg['bank'] if TARGET[kind]=='bank' else cfg['mills'][seller]


def outcome(cfg,kind,seller,receipt):
    r=read(recipient(cfg,kind,seller),'receipt',receipt)
    e=r['effect']
    require(e['kind']==kind and e['seller']==seller and e['buyer']==cfg['buyer']['signer']
            and e['need']==cfg['need'] and e['currency']=='GAME_EUR' and e['state']==STATE[kind],
            'foreign_receipt')
    return e


def effect(cfg,request):
    v=read(cfg['buyer'],'operation',request)
    k=v['kind']
    c=read(cfg['buyer'],'choice',v['choice'])
    data={x:v[x] for x in ('kind','order','proposal','firm','prior','disposition','receiver')}
    require(c['scope']==digest(data) and c['kind']==k and c['confirmed'] is True and c['need']==cfg['need']
            and v['operation']==reference(cfg['need'],c['intent'],c['scope'],k)
            and c['at']<=v['at']<=now()<c['until']<=cfg['until'],'purchase_authority')
    proposal=v['proposal']
    m=firm(cfg,proposal,v['firm'])
    seller=m['issuer']
    order=v['order']
    approval,fields=pickup.pack(order)
    require(same(order['quote'],proposal['quote']) and order['receiver']==proposal['receiver']
            and fields['lot']==m['lot'] and approval['issued']<=c['at'] and c['until']<=min(approval['until'],m['until'])
            and v['receiver']==recipient(cfg,k,seller)['signer'],'wrong_beneficiary')
    prior=v['prior']
    debit=v['operation']
    first=fields['lot']
    if k=='pay':
        require(prior is None and v['disposition'] is None,'other_purchase')
    else:
        e=outcome(cfg,PRIOR[k],seller,prior)
        debit=e['debit']
        first=e['first_lot']
        require(prior['value']['at']<=c['at'] and e['price']==m['amount'],'other_obligation')
        if k=='replace':
            require(fields['lot']!=first and e['order']!=digest(order),'same_lot')
        else:
            require(e['order']==digest(order) and e['offer']==digest(v['firm']),'different_order')
        if k in OPTIONS:
            disposition(prior['value']['handoff'],v['disposition'],'REFUSE')
        else:
            require(v['disposition'] is None,'unexpected_disposition')
    amount=m['amount'] if k in ('pay','credit') else 0
    delta={'pay':-amount,'credit':amount,'supply':-1,'replace':-1,'refund':0}[k]
    return dict(kind=k,need=cfg['need'],buyer=c['issuer'],seller=seller,first_lot=first,
          order=digest(order),offer=digest(v['firm']),lot=fields['lot'],debit=debit,state=STATE[k],
          disposition=digest(v['disposition']),price=m['amount'],amount=amount,currency=m['currency'],
          delta=delta,predecessor=digest(prior),operation=v['operation'])


def check(cfg,wire,receipt):
    v=wire['value']
    seller=v['firm']['value']['issuer']
    e=outcome(cfg,v['kind'],seller,receipt)
    r=receipt['value']
    require(r['wire']==digest(wire) and e['operation']==v['operation'] and e['order']==digest(v['order'])
            and e['offer']==digest(v['firm']) and e['predecessor']==digest(v['prior'])
            and v['at']<=r['at']<v['choice']['value']['until'],'different_original')
    if v['kind'] in ('supply','replace'):
        t=pickup.inspect(r['handoff'])
        require(r['handoff']['order']==v['order'] and t['lot']==e['lot'],'other_handoff')
    else:
        require(r['handoff'] is None,'unexpected_handoff')
    return e
