"""Pre-action assessment for the original freight remedy only."""
from . import buyer_step as bs, freight_refund as fr, h11_finance
from .public_documents import require, digest, raw


def propose(recovery,job,subject,rights,record,*,claim=None,price=None):
    home,a=recovery.home,recovery.a
    book=job['checkout']
    basis=fr.clearance(a,book)
    require(raw(subject)==raw(dict(job=digest(job),case=job['id'],operation=basis['operation'])),
            'wrong_case')
    row=book['journal'][fr.BOOK]
    if job['state']=='PAID_REFUSED':
        require(recovery.live,'no_preparation')
        route='refund'
        terms=bs.anchor(home.domains.build)['preparation_terms']
        require(type(price) is int and price in terms['allowed_fees_minor'] and
                type(claim) is dict,'unknown_charge')
        expiry=row['receipt']['value']['permit']['value']['until']
        schedule=a.sign('administration',contract=terms['version'],case=job['id'],fee_minor=price,
                        currency=basis['currency'],until=expiry,scope='prepare_original_only')
        assessed=h11_finance.assess(home,a,row['body'],row['receipt'],claim)
    else:
        require(job['state']=='CREDIT_UNKNOWN' and not recovery.live,'not_outstanding')
        route='recovery'
        expiry=book['scope']['deadline']

    def read(permissions):
        current=home.prior_job(job['turn'],'personal')
        require(digest(current)==subject['job'] and not current.get('stop') and
                fr.clearance(a,current['checkout'])==basis and a.now()<expiry,'case_changed')
        if route=='refund':
            terms_now=a.read('buyer','administration',schedule)
            require(a.now()<terms_now['until'] and terms_now['case']==job['id'] and
                    terms_now['contract']==terms['version'] and terms_now['scope']=='prepare_original_only',
                    'schedule_changed')
            decision=a.read('buyer','h11_finding',assessed['receipt'])
            require(decision['context']['reference']==digest(row['body']) and
                    decision['material']==digest(assessed['material']) and
                    assessed['source']==dict(original=digest(basis),claim=digest(claim)),
                    'wrong_assessment')
            return dict(disputed=decision['selection']!='PREPARE_ONLY',full=claim['amount']==basis['amount'],
                        price=terms_now['fee_minor']),dict(schedule=schedule,basis=basis,claim=claim,assessment=assessed)
        remedy=current['remedy']
        credit=remedy['journal'][fr.CREDIT]
        require(credit['operation']==basis['operation'] and credit['state']=='UNKNOWN' and
                credit['sha256']==digest(credit['body']) and remedy['sends']==[fr.CREDIT] and
                not remedy['queue'] and 'answer' not in remedy and 'query' not in remedy,'not_original')
        return dict(unknown=True,read=permissions==dict(read=fr.READ)),dict(operation=credit['operation'],
                    wire=credit['sha256'],state=credit['state'],sends=remedy['sends'])
    return bs.Step(home,route,subject,expiry,rights,read,record)


def consume(recovery,job,action):
    desk=recovery.home.estimate_desk
    pair=getattr(desk,'next_review',None)
    require(pair,'missing_preference_decision')
    step,ticket=pair
    require(step.home is recovery.home and step.subject['job']==digest(job),'changed_job')
    if action=='PREPARE':
        require(step.rights()==dict(review='ORIGINAL_ONLY') and
                step.read(step.rights())[0]==dict(disputed=False,full=True,price=0),'preparation_not_free')
    else:
        require(action=='CHECK_ORIGINAL' and step.rights()==dict(read=fr.READ),'no_status_right')
    step.use(ticket,action)
    desk.next_review=None
