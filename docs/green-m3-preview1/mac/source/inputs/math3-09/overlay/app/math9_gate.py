"""One explicit local Home panel. No alternate caller, imported profile or live exchange."""
from .public_documents import digest, require
from .home_services import owned_folder

FIELDS={'view':(), 'enable':(), 'disable':(), 'new':('coverage',),
        'plan':('goal','fee','caption'), 'root':('approve','head'),
        'send':('head','delivery'), 'status':()}


def reply(snapshot):
    return dict(market=snapshot,stamp=digest(snapshot))


def command(home,payload):
    require(type(payload) is dict and type(payload.get('op')) is str,'public_market_request')
    op=payload['op']
    require(op in FIELDS and set(payload)==({'op'} if op=='view' else {'op','stamp',*FIELDS[op]}),
            'public_market_contract')
    if op=='plan':
        require(payload['goal'] in ('g4','price_one','price_all','risk')
                and type(payload['fee']) is int and payload['fee'] in (5,51,52,75)
                and (payload['goal']!='risk' or payload['fee']==5)
                and payload['caption'] in ('Offer','Reworded offer'), 'public_market_profile')
    if op=='new':
        require(type(payload['coverage']) is bool,'public_market_world')
    if op=='root':
        require(type(payload['approve']) is bool,'public_market_approval')
    if op=='send':
        require(payload['delivery'] in ('direct','lost','absent'),'public_market_delivery')
    # Never create peers or import the selectors for the untouched, disabled panel.
    folder=home.folder/'Training market'
    if not folder.exists():
        first=dict(enabled=False,status='IDLE',case=None,allowed=['enable'],history=[])
        if op=='view':
            return reply(first)
        require(op=='enable' and payload['stamp']==digest(first),'public_market_disabled')
    else:
        first=None
    if not hasattr(home,'market9'):
        from .math9_service import Market
        home.market9=Market(owned_folder(folder),home.domains.project,home.domains.build)
    market=home.market9
    state=market.snapshot()
    if op=='view':
        return reply(state)
    require((first is not None or payload['stamp']==digest(state)) and op in state['allowed'],
            'public_market_changed')
    result=market.command(op,expected=digest(state),**{name:payload[name] for name in FIELDS[op]})
    return reply(result)
