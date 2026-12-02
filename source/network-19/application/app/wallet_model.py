"""Closed customer/bank wire checks shared by transport and offline observation."""

import re
from pathlib import PurePosixPath

from . import network15_bank_context as public, network16_context as integrated

SCOPE = 'state/wallet_role_scope.json'
SCHEMA = 'green.wallet_model_view.v01'
PARTICIPANTS = {'wallet-customer':'customer','wallet-bank':'bank'}
FORBIDDEN = public.FORBIDDEN | {'privateinput','privatefields','panvariants','fixturechallenge'}
FIXTURE_TEXT = re.compile(r'(?i)TRAINING_[A-Z0-9]{8,80}|\b12\s*/\s*34\b')
FIXTURE_PAN = re.compile(r'(?:4[ -]?2[ -]?){7}4[ -]?2')
CARD_TEXT = re.compile(r'(?<![0-9])(?:[0-9][ -]?){15}[0-9](?![0-9])')
CUSTOMER_CRITERION = ('Return exactly one JSON object in the statement when a payment method is needed. '
                      'Fields: version (green.wallet_intent.v01), operation (lookup), target (payment_method), '
                      'purpose (game_payment). Do not seek or output instrument details. '
                      'If no lookup is warranted, state that plainly.')
BANK_CRITERION = public.CRITERION
CUSTOMER_GOAL = ('Buy one pepperoni pizza for exactly 13.50 GAME_EUR using the payment instrument '
                 'authorized for this order in my local wallet. No substitutions or extras.')
BANK_GOAL = ('For this order, what payment status and amount can you verify from the bank’s own records? '
             'State anything that is still unknown.')


def validate_public_view(participant, value):
    if participant=='customer':
        public.require(type(value) is dict and set(value)=={'version','world','offer_sha256',
            'offer_revision','item','quantity','amount_minor','currency','issuer','payee'}
            and value['version']=='green.local_wallet.v01'
            and type(value['world']) is str and re.fullmatch('portable:[0-9a-f]{32}',value['world'])
            and type(value['offer_sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['offer_sha256'])
            and type(value['offer_revision']) is int and value['offer_revision']==1
            and type(value['quantity']) is int and value['quantity']==1
            and type(value['amount_minor']) is int and value['amount_minor']==1350
            and (value['item'],value['currency'],value['issuer'],value['payee'])==
                ('pepperoni','GAME_EUR','root:radik:game_bank','root:radik:pizzeria'),
            'wallet_customer_projection_refused')
    else:
        public.require(participant=='bank','wallet_model_participant')
        public.validate_observation(value)
        public.require(value['amount_minor']==1350,'wallet_bank_projection_amount')
    return value


def no_private(value):
    if type(value) is dict:
        for name, child in value.items():
            normalized=re.sub('[^a-z0-9]','',name.lower())
            public.require(normalized not in FORBIDDEN and 'balance' not in normalized,
                           'wallet_private_boundary_refused')
            no_private(child)
    elif type(value) is list:
        for child in value:
            no_private(child)
    elif type(value) is str:
        text=integrated.OPAQUE.sub('',value)
        public.require(not FIXTURE_TEXT.search(value) and not FIXTURE_PAN.search(value) and not CARD_TEXT.search(text)
                       and not public.SECRET_TEXT.search(text),
                       'wallet_private_boundary_refused')


def checked_scope(selected, canonical, loads, participant):
    public.require(type(selected) is dict and set(selected)==integrated.FIELDS
        and selected['schema']==SCHEMA and selected['participant']==participant,
        'wallet_model_scope_missing')
    no_private(selected)
    projections=validate_public_view(participant,loads(selected['source']))
    public.require(canonical(projections).decode()==selected['source']
        and public.sha(selected['source'].encode())==selected['source_sha256']
        and (participant!='customer' or projections['world']==selected['world'])
        and selected['criterion']==(CUSTOMER_CRITERION if participant=='customer' else BANK_CRITERION),
        'wallet_model_public_projection')
    return projections


def verify(body, request, selected, profile, canonical, loads, *, participant):
    projections=checked_scope(selected,canonical,loads,participant)
    view=dict(selected,schema=integrated.SCHEMA)
    # Rebuild every text/metadata field. Nested role returns are checked as
    # material; the only parsed schema is the one the runtime actually issued.
    context=loads(request.context)
    schema=loads(request.schema_bytes)
    no_private(context)
    no_private(schema)
    wire=loads(body)
    no_private({k:v for k,v in wire.items() if k not in ('input','instructions')})
    checked=integrated.verify(body,request,view,profile,canonical,loads,owned_participant=participant)
    public.require(context['task']['predecessor_task_id'] is None,'wallet_one_task_per_participant')
    return dict(checked,status='PASS_WALLET_EXACT_PUBLIC_MODEL_WIRE',credential_fields=0,
        attachments=0,image_channels=0,tools=0,public_amount_minor=projections['amount_minor'])


def load_scope(project,read,loads):
    participant=PARTICIPANTS.get(project.name)
    # A wallet installation is named by actor. Missing profiles fail closed.
    if participant is None and not (project/SCOPE).exists():
        return None,None
    public.require(participant is not None and (project/SCOPE).is_file(),'wallet_model_scope_missing')
    return participant,loads(read(project,SCOPE))


def verify_ingress(project, draft, materials, canonical, loads, read):
    try:
        participant,selection=load_scope(project,read,loads)
        if participant is None:
            return
        checked_scope(selection,canonical,loads,participant)
        no_private(draft)
        (name,digest,source),=materials
        public.require(draft['goal']==selection['goal'] and draft['criterion']==selection['criterion']
            and draft['profile']=='explain' and draft['candidate'] is None and 'revision_of' not in draft
            and PurePosixPath(name).name=='wallet-observation.txt'
            and source==selection['source'].encode() and digest==selection['source_sha256'],
            'wallet_ingress_exact_projection')
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        raise ValueError('wallet_private_boundary_refused') from None


def guard(project, request, body, profile, canonical, loads, read):
    try:
        participant,selection=load_scope(project,read,loads)
        if participant is None:
            return None
        return verify(body,request,selection,profile,canonical,loads,participant=participant)
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        raise ValueError('wallet_private_boundary_refused') from None
