"""Owner-specific bindings for existing informational Work. No order or booking capability."""
import secrets

from . import public_documents as p
from .revision_book import digest, now, raw, require

INPUT='finding.input.v01'
LINK='finding.intent.v01'
PROBE='finding.confirm.v01'


def proof(goal,query,subject,owner,until):
    require(query['goal']==goal and len(query['nonce'])==64 and now()<until,'finding_probe')
    return dict(query=query,subject=subject,owner=owner,at=now(),until=until)


def confirm(send,verify,goal,subject,owner):
    query=dict(goal=goal,nonce=secrets.token_hex(32))
    reply=send(dict(op='confirm',query=query))
    if reply is None:
        return dict(valid=False,query=query,reason='confirmation_unavailable')
    value=verify(reply)
    require(value['query']==query and value['owner']==owner and value['at']<=now(),'finding_challenge')
    return dict(valid=value['subject']==subject and now()<value['until'],query=query,
                expected=subject,reply=reply,as_of=value['at'],until=value['until'])


def merchant_confirmation(ctx,folder,query):
    from .checked_tariff import c, tariff, DOMAIN
    ctx.current()
    acceptance=tariff.get(folder,'tariff_acceptance.json')
    accepted=c.verify(acceptance,ctx.config['peers']['pizzeria']['public_keys'],
                      'MERCHANT_TARIFF_ACCEPTANCE',tariff.OWNER_DOMAIN)
    require(accepted['world']==ctx.config['run_id'] and accepted['actor']==ctx.identity['root'],
            'finding_merchant_scope')
    material=proof(query['goal'],query,c.sha(acceptance),accepted['actor'],ctx.current()['valid_until'])
    return c.sign(ctx.cap,ctx.keys,PROBE,material,DOMAIN)


class Amount:
    field='/amount_minor'

    def __init__(self,machine,send):
        from . import checked_tariff
        self.code=checked_tariff
        self.path=machine.folder/'revisions.sqlite'
        self.m=machine
        self.send=send

    def scope(self):
        m=self.m
        return dict(kind='fee',owner=m.context.identity['root'],role='bank',world=m.pool.world,
                    purpose='ASSESS_ONLY',profile=digest(m.registry),rules=m.scope(),
                    until=m.offer['valid_until'],peers={role:m.context.config['peers'][role]['public_keys']
                    for role in ('bank','pizzeria')})

    def sign(self,purpose,body):
        return self.m.sign(purpose,body)

    def verify(self,purpose,item):
        return self.code.verify(item,self.m.trust,purpose)

    def revise(self,goal,revision,amount):
        return self.sign(INPUT,dict(goal=goal,revision=revision,amount_minor=amount,
                         unit=self.code.UNIT,until=self.m.offer['valid_until']))

    def validate_source(self,goal,source):
        value=self.verify(INPUT,source)
        n=value['amount_minor']
        require(value['goal']==goal and value['unit']==self.code.UNIT and type(n) is int
                and 1<=n<=self.code.bank.cart.PRICE and value['until']==self.m.offer['valid_until'],
                'finding_amount')
        return value

    def confirm(self,goal,source):
        c=self.code.c
        keys=self.m.context.config['peers']['pizzeria']['public_keys']
        merchant=self.m.offer['merchant']
        def check(reply):
            value=c.verify(reply,keys,PROBE,self.code.DOMAIN)
            require(reply['commitment']['owner_root_id']==merchant,'finding_merchant')
            return value
        return confirm(self.send,check,goal,self.m.registry['value']['agreement']['acceptance_sha256'],merchant)

    def execute(self,binding,basis):
        m=self.m
        gross=self.validate_source(binding['goal'],basis)['amount_minor']
        receipt=m.assess('assessment:'+digest(binding)[:32],gross,m.scope())
        read=self.code.tariff.get
        return dict(receipt=receipt,request=m.request,claim=m.claim,use=read(m.routes.root,'order_use.json'),
                    qualification=read(m.routes.root,'exact_sale_qualification.json'))

    def consume(self,binding,basis,w):
        a=self.validate_source(binding['goal'],basis)
        approved=self.code.read_history(self.m.trust,w['request'],w['claim'],w['receipt'],w['use'])
        output=approved['outcome']
        require(approved['case']=='assessment:'+digest(binding)[:32] and output['gross']==a['amount_minor']
                and w['claim']['value']['exam']==digest(w['qualification'])
                and w['claim']['value']['profile']==digest(self.m.registry),'finding_assessment_binding')
        return dict(case=approved['case'],task=output['task'],parent=output['parent'],
                    field='/outcome/net',value=output['net'],unit=a['unit'],origin=None,
                    receipt_sha256=digest(w['receipt']),until=a['until'])


class Issuer:
    """The mill answers only for its own active schedule in this admitted session."""
    def __init__(self,planner):
        planner.check()
        require(planner.role=='mill','finding_issuer')
        self.p=planner
        self.goal=None
        self.event=None

    def latest(self):
        self.p.check()
        item=self.p.d.home.turn(self.event)['declaration']
        value=p.verify(self.p.d.card(),INPUT,item)
        require(value['goal']==self.goal and now()<value['until'],'finding_mill_revision')
        return item

    def answer(self,msg):
        from . import plan_contract as contract
        self.p.check()
        store=self.p.handoff.store
        if msg['op']=='revise':
            schedule=msg['schedule']
            contract.validate_schedule(schedule)
            previous=self.latest() if self.event else None
            require(schedule['revision']==(1 if not previous else previous['value']['revision']+1)
                    and self.goal in (None,msg['goal']),'finding_issuer_sequence')
            self.goal=msg['goal']
            item=p.sign(store,INPUT,dict(goal=self.goal,schedule=schedule,revision=schedule['revision'],
                previous=digest(previous) if previous else None,until=self.p.d.lease()))
            self.event=self.p.d.home.append('Issue schedule','ISSUE_REVISION',declaration=item)
            return self.latest()
        source=self.latest()
        if msg['op']=='confirm':
            return p.sign(store,PROBE,proof(self.goal,msg['query'],digest(source),self.p.d.owner(),
                                           source['value']['until']))
        require(msg['op']=='availability','finding_issuer_command')
        link=p.verify(self.p.roster()['kitchen']['card'],LINK,msg['link'])
        require(link['binding']['goal']==self.goal and link['declaration']==digest(source)
                and link['request']==digest(msg['request']),'finding_link')
        return self.p.availability(msg['request'],source['value']['schedule'])


class Pickup:
    field='/schedule/opens'

    def __init__(self,planner,send,terms):
        from . import plan_contract
        self.p=planner
        self.send=send
        self.path=planner.d.home.path
        self.terms=terms
        plan_contract.validate_need(terms['need'])
        plan_contract.validate_schedule(terms['kitchen'])
        require(planner.role=='kitchen' and type(terms['origin']) is int,'finding_kitchen')

    def scope(self):
        self.p.check()
        return dict(kind='pickup',authority=self.p.authority,roster=self.p.roster(),terms=self.terms,
                    role='kitchen',owner=self.p.d.owner(),until=self.p.d.lease())

    def sign(self,purpose,value):
        self.p.check()
        return p.sign(self.p.handoff.store,purpose,value)

    def verify(self,purpose,item):
        return p.verify(self.p.roster()['kitchen']['card'],purpose,item)

    def validate_source(self,goal,source):
        from . import plan_contract
        value=p.verify(self.p.roster()['mill']['card'],INPUT,source)
        plan_contract.validate_schedule(value['schedule'])
        require(value['goal']==goal and value['schedule']['revision']==value['revision'],'finding_schedule')
        return value

    def confirm(self,goal,source):
        mill=self.p.roster()['mill']
        return confirm(self.send,lambda reply:p.verify(mill['card'],PROBE,reply),
                       goal,digest(source),mill['actor'])

    def execute(self,binding,basis):
        self.validate_source(binding['goal'],basis)
        request=self.p.start(self.terms['need'])
        case=request['statement']['value']['material']['case']
        link=self.sign(LINK,dict(request=digest(request),binding=binding,declaration=digest(basis)))
        mill=self.send(dict(op='availability',link=link,request=request))
        own=self.p.availability(request,self.terms['kitchen'])
        prepared=self.p.prepare(case,[mill,own])
        require(prepared['computed'],'finding_no_calculation')
        saved=self.p.accept(case,prepared['proposed'])
        return dict(case=case,turn=saved['turn'],link=link,proof=prepared['proof'],
                    start=self.p.d.home.turn(case),end=self.p.d.home.turn(saved['turn']))

    def consume(self,binding,basis,w):
        from . import home_plan
        approved=home_plan.original(self.p.d.home,w['case'],w['turn'],self.p.roster())
        out=self.p.d.home.turn(w['turn'])
        answer=approved['finding']['statement']['value']['material']
        mill,own=(d['statement']['value']['material'] for d in out['documents'])
        source=self.validate_source(binding['goal'],basis)
        require(raw(out)==raw(w['end']) and raw(w['start'])==raw(self.p.d.home.turn(w['case']))
                and w['start']['need']==self.terms['need'] and answer['proof']==digest(w['proof'])
                and home_plan.answer_of(w['proof'])==answer['answer'] and mill['role']=='mill'
                and mill['schedule']==source['schedule'] and own['schedule']==self.terms['kitchen']
                and self.verify(LINK,w['link'])==dict(request=digest(out['request']),binding=binding,
                                                    declaration=digest(basis)),'finding_pickup_binding')
        start=answer['answer'].get('start')
        origin=self.terms['origin']
        return dict(case=w['case'],turn=w['turn'],task=w['proof']['task'],parent=answer['result'],
                    field='/answer/start',origin=origin,unit='UTC_SECOND_OFFSET',
                    value=start-origin if start is not None else None,answer=answer['answer'],
                    receipt_sha256=digest(approved['finding']),
                    until=min(answer['until'],source['until'],start+1 if start is not None else answer['until']))

