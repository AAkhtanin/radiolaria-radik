"""Review-bound buyer advice. Local credentials remain inside the synthetic Home."""
import json
import secrets
import time
from config import pilot_genesis
from . import home_continuation as hc, public_documents as p
from . import buyer_order as rule, ordinal_work
from .public_documents import digest, raw, require


def anchor(build):
    review=pilot_genesis.build_facts(build)[1]
    require(review.get('h11_ordinal')==rule.SCOPE and review.get('buyer_order')==rule.TRANSCRIPT and
            review['review_decision_sha256'] and review['reviewer']!=review['author'] and
            not review['model_or_effect_execution_allowed'],'wrong_study')
    return review


def profile_for(home,subject):
    return dict(owner=home.domains.owner(),issuer=home.domains.card()['signer'],subject=subject,
                role='training buyer',version=rule.VERSION,source=rule.TRANSCRIPT,
                purpose='one local next step',authority=False)


def sign(home,label,value):
    return p.sign(home.folder/'domain-visitor',rule.SCOPE+'.'+label,value)


class Step:
    """A bound action requires separate fresh consent and re-reading its operational inputs."""
    def __init__(self,home,route,subject,expires,authority,read,record):
        self.home,self.route,self.read,self.record=home,route,read,record
        anchor(home.domains.build)
        self.card=home.domains.card()
        self.owner=home.domains.owner()
        self.subject=subject
        self.until=min(home.domains.lease(),expires)
        self.active=None
        self.spent=False
        self.serial=secrets.token_hex(16)
        self.mandate=sign(home,'mandate',dict(subject=subject,owner=self.owner,route=route,
            session=self.serial,expires=self.until,rights=authority,issuer=self.card['signer']))
        self.bound=digest(self.mandate)

    def rights(self):
        grant=p.verify(self.card,rule.SCOPE+'.mandate',self.mandate)
        require(self.bound==digest(self.mandate) and self.serial==grant['session'] and
                not self.spent and grant['issuer']==self.card['signer'] and
                self.home.domains.owner()==grant['owner']==self.owner and
                self.card==self.home.domains.card() and self.route==grant['route'] and
                grant['subject']==self.subject and int(time.time())<self.until==grant['expires'],'inactive_step')
        return grant['rights']

    def propose(self,profile):
        self.active=None
        rights=self.rights()
        if profile is not None:
            supplied=p.verify(self.card,rule.SCOPE+'.profile',profile)
            require(raw(supplied)==raw(profile_for(self.home,self.subject)),'inapplicable_profile')
        facts,evidence=self.read(rights)
        case=dict(route=self.route,subject=self.subject,owner=self.owner,profile=digest(profile),
                  applicable=profile is not None,mandate=digest(self.mandate),evidence=digest(evidence))
        def current():
            require(raw([facts,evidence])==raw(self.read(self.rights())),'changed_precondition')
        work=ordinal_work.run(self.home.domains.build,current,self.owner,case,self.route,facts,self.until)
        finding=work['result']
        result=finding['result']
        allowed=finding['check']['menu']['allowed']
        selected=result['selection']
        material=dict(case=case,finding=finding,native=digest(work))
        root=hc.check_root(self.owner,material,dict(allowed=selected in allowed or
            (selected is None and result['status']=='UNESTABLISHED'),
            bound=finding['check']['facts']==facts and finding['check']['basis']==digest(case),
            advisory=not result['creates_permission'],separate=not result['order'] or profile is not None))
        current()
        decision=dict(case=case,field='/finding/result/selection',selection=selected,work=digest(work),
                      root=digest(root),issuer=self.card['signer'],authority=False)
        ticket=sign(self.home,'ticket',decision)
        self.record(dict(event='evaluated',profile=profile,mandate=self.mandate,source=facts,evidence=evidence,
                         work=work,root=root,ticket=ticket))
        if profile is not None and selected:
            self.active=(digest(ticket),current)
        return ticket

    def revoke(self):
        self.spent=True
        self.active=None
        self.record(dict(event='revoked',mandate=self.bound))

    def use(self,ticket,requested):
        require(self.active and self.active[0]==digest(ticket),'inactive_ticket')
        decision=p.verify(self.card,rule.SCOPE+'.ticket',ticket)
        require(decision['selection']==requested and decision['case']['mandate']==self.bound,
                'different_continuation')
        self.active[1]()
        self.spent=True
        self.active=None
        receipt=sign(self.home,'use',dict(subject=self.subject,ticket=digest(ticket),
                    selected=requested,issuer=self.card['signer'],authority=False))
        self.record(dict(event='consumed',ticket=digest(ticket),selected=requested,receipt=receipt))
        return requested

    def advise(self,declared):
        require(type(declared) is bool,'explicit_profile')
        if not declared:
            return self.propose(None)
        return self.propose(sign(self.home,'profile',profile_for(self.home,self.subject)))
