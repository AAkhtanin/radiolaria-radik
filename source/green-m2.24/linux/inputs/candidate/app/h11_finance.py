"""Read-only local review above the existing buyer and bank journals."""
from . import funds, freight_refund, home_continuation as hc, h11_work, h11_terms
from .public_documents import digest, require, raw


def evaluate(home, actor, route, reference, current_source, until, retained=None):
    require(route in ('veto','refund') and home.domains.card()==actor.cards[actor.role],'review_owner')
    owner=home.domains.owner()
    source=current_source()
    context=dict(scope=h11_terms.SCOPE,role=actor.role,owner=owner,route=route,reference=reference,
                 executor=actor.action_pin,source=digest(source))
    if retained is not None:
        old=actor.read(actor.role,'h11_finding',retained)
        require(old['context']==context and old['until']==until and old['permission'] is False and
                old['at']<=actor.now()<until,'inapplicable_history')
    case=dict(route=route,context=context,retained=digest(retained) if retained else None)
    def current():
        require(actor.now()<until and home.domains.owner()==owner and raw(current_source())==raw(source),
                'stale_evidence')
    proof=h11_work.run(home.domains.build,current,owner,case,route,source,until)
    current()
    report=proof['result']
    result=report['result']
    if route=='veto':
        clear=source['veto'] is None
        expected='ORDINARY_GUARDS' if clear else 'STATUS_ONLY'
    else:
        clear=source['claim']==source['original']
        expected='PREPARE_ONLY' if clear else 'HOLD'
    material=dict(case=case,report=report,native=digest(proof))
    root=hc.check_root(owner,material,dict(current=report['check']['source']==digest(source),
        correct=result['selection']==expected,advisory=result['creates_permission'] is False,
        retained=retained is None or old['selection']==expected))
    current()
    receipt=actor.sign('h11_finding',context=context,until=until,selection=result['selection'],
                       material=digest(material),root=digest(root),permission=False)
    return dict(source=source,material=material,root=root,receipt=receipt,proof=proof,prior=retained)


def status(home, actor, bank, wire, until, retained=None):
    require(actor.role in ('bank','buyer'),'stop_store')
    def read():
        if actor.role=='buyer':
            with funds.journal(actor) as db:
                doc=funds.stopped(db,actor)
        else:
            require(bank.actor is actor,'incorrect_receiver')
            with bank.db() as db:
                db.execute('BEGIN')
                doc=funds.stopped(db,actor)
        return dict(veto=digest(doc) if doc else None)
    return evaluate(home,actor,'veto',digest(wire),read,until,retained)


def assess(home,buyer,booking,refusal,claim,retained=None):
    require(buyer.role=='buyer','refund_payer')
    def read():
        basis=freight_refund.refused(buyer,booking,refusal)
        require(basis['payer']==buyer.cards['buyer']['signer'],'another_payer')
        return dict(original=digest(basis),claim=digest(claim))
    return evaluate(home,buyer,'refund',digest(booking),read,refusal['value']['permit']['value']['until'],retained)


def prepare(home,buyer,booking,refusal,claim,choice,retained):
    report=assess(home,buyer,booking,refusal,claim,retained)
    require(report['material']['report']['result']['selection']=='PREPARE_ONLY' and
            choice==dict(basis=digest(claim),confirm=True),'no_refund_authority')
    until=refusal['value']['permit']['value']['until']
    grant=buyer.sign('refund_authority',scope=claim,actor='simulated_owner',confirm=True,until=until)
    wire=buyer.sign('refund_request',operation=claim['operation'],kind=freight_refund.CREDIT,
                    receiver=claim['bank'],decision=grant,booking=booking,refusal=refusal)
    freight_refund.validate(buyer,wire)
    return report,wire
