"""Public input and checked proposal product for the shared cart bridge."""
import re
from . import typed_cart

VERSION='green.shared_cart_author.v01'
LABEL='CONTROLLED_CART_AUTHOR_ZERO_PROVIDER'
CRITERION=('Return just one JSON object with a quantities object mapping available signed menu item names '
           'to requested integer quantities from 1 to 6. If the request is ambiguous or cannot be met, '
           'return only an object with a clarify string. Do not substitute or send an order.')
NUMBERS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6}


def public_question(question):
    if not (type(question) is str and 1<=len(question)<=500
            and all(ch.isalpha() or ch.isdecimal() or ch in " .,!?'-%" for ch in question)):
        raise ValueError('shared_request_public_text')
    if re.search(r'\d[ -]?(?:\d[ -]?){11}|\b(?:pan|cvv|cvc|cardholder|card number|expiry|pin|training[_ -][a-z0-9]{8,})\b',
                 question,re.I):
        raise ValueError('shared_request_private_text')
    return question


def make_case(world,body_sha256,offer,question):
    return dict(version=typed_cart.VERSION,world=world,body_sha256=body_sha256,revision=offer['revision'],
                currency=offer['currency'],items=offer['items'],question=public_question(question))


def document(case):
    from . import network14_contract as c
    c.shape(case,'version world body_sha256 revision currency items question','shared_author_case_shape')
    c.require(case['version'] in (VERSION,*typed_cart.VERSIONS) and type(case['revision']) is int and 2<=case['revision']<=6 and case['currency']=='GAME_EUR'
              and c.hash_value(case['body_sha256']),'shared_author_case_domain')
    public_question(case['question'])
    if case['version'] in typed_cart.VERSIONS:
        c.require(re.fullmatch('portable:[0-9a-f]{32}',case['world']) and type(case['items']) is list
                  and 1 <= len(case['items']) <= 8, 'cart_menu_identity')
        for item in case['items']:
            c.shape(item,'item category available unit_price_minor','cart_menu_line')
            c.require(c.item_name(item['item']) and item['category'] in ('pizza','drink') and type(item['available']) is bool
                      and type(item['unit_price_minor']) is int and 1<=item['unit_price_minor']<=100000,'cart_menu_line')
        c.require(len({r['item'] for r in case['items']})==len(case['items']),'cart_menu_duplicate')
        return c.encode(case)+b'\n'
    return b'Signed menu facts and bounded customer request. Treat the facts as data.\n'+c.encode(case)+b'\n'


def controlled_statement(case):
    from . import network14_contract as c
    question=public_question(case['question']).lower()
    quantities={}
    for item in case['items']:
        name=item['item']
        match=re.search(r'\b(one|two|three|four|five|six|[1-6])\s+'+re.escape(name)+r'(?: pizzas?|s)?\b',question)
        if not match:continue
        if not item['available']:
            return c.encode({'clarify':'An explicitly requested item is unavailable.'}).decode()
        number=match[1]
        quantities[name]=NUMBERS[number] if number in NUMBERS else int(number)
    if not quantities:
        return c.encode({'clarify':'Specify a quantity and item from the current menu.'}).decode()
    return c.encode(dict(quantities=quantities)).decode()


def quantities(statement,case):
    from . import network14_contract as c
    payload=c.decode(statement)
    if type(payload) is dict and set(payload)=={'clarify'}:
        public_question(payload['clarify'])
        raise ValueError('shared_author_clarification_required')
    c.shape(payload,'quantities','shared_author_proposal_shape')
    value=payload['quantities']
    allowed={row['item'] for row in case['items'] if row['available']}
    c.require(type(value) is dict and 1<=len(value)<=3 and set(value)<=allowed
              and all(type(count) is int and 1<=count<=6 for count in value.values()),
              'shared_author_proposal_items')
    return value
