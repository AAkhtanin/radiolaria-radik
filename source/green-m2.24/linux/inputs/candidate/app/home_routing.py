"""A consumed informational proposal may request a separate public document read."""
import json


CRITERION = 'Answer the current Home message and determine the information source it requires.'
VERSION = 'green.home.message.v02'


def allowed_choices(message):
    count = message['current_attachment_count']
    if message.get('supplier_contract') != 'green.stock.delivery.v01':
        return ['personal'] if count else ['personal','public_document','clarify']
    options = ['personal','supplier_lookup','clarify','service_terms']
    if count == 0:
        options.append('public_document')
        if message.get('supplier_document_contract') == 'mushroom_stock_delivery':
            options.append('supplier_document')
    if count == 1:
        options.append('supplier_authoring')
        if message.get('domain_package_input')=='green.home.domain_package.v01':
            options.append('domain_authoring')
    return options


def source_choice_schema(material, spec):
    if not spec.criterion.startswith(CRITERION):
        return None
    from config import pilot_genesis as g
    digest = spec.criterion.removeprefix(CRITERION+' Source ')
    rows = [row for row in material['sources'] if row['sha256']==digest]
    g.require(len(rows)==1, 'home_routing_exact_review_source')
    message=json.loads(rows[0]['text'])
    g.require(isinstance(message,dict) and message.get('schema')==VERSION and
              message.get('text')==spec.goal and type(message.get('current_attachment_count')) is int,
              'home_routing_reviewed_message')
    if 'supplier_contract' in message:
        delivery = (' Use supplier_document when the owner requests a signed two-portion mushroom delivery for the enrolled kitchen. The choice authorizes only a request, and conveys no authority to accept stock.' if 'supplier_document' in allowed_choices(message) else '')
        choices=allowed_choices(message)
        domain=(' Use domain_authoring to propose a new local listing and reservation package from a compatible owner inventory.'
                if 'domain_authoring' in choices else '')
        return dict(enum=choices, description='Distinguish answering a personal question, finding an existing stock-delivery implementation (supplier_lookup), and creating a new implementation from the attached inventory (supplier_authoring). Use service_terms to read complementary terms from independent services named by purpose in the message. Only public descriptors are queried. Attachments stay local to the task. Use public_document for a single current external offer and clarify if uncertain. If the owner asks to create a local domain but no compatible inventory is attached, choose clarify and identify the missing inventory. Selection proposes work only.'+delivery+domain)
    return {'enum': allowed_choices(message),
            'description': 'Use personal for explanation, reasoning or local records. Use public_document when the owner asks for a currently offered external service. Use clarify only when the distinction is genuinely ambiguous. A document lookup is informational.'}


def consumed_choice(live, task, draft, turn):
    from . import public_documents as p
    from .pilot_terminal_view import trace_material
    choices = []
    for key, descriptor in live.role_traces.items():
        if descriptor['task_id'] != task or descriptor['role'] != 'orchestrator':
            continue
        accepted = live.outcome.get('home_orchestrator')
        p.require(isinstance(accepted,dict), 'home_accepted_orchestrator_required')
        if any(descriptor[k] != accepted[k] for k in ('reservation_id','product_sha256')):
            continue
        body, literal, event = trace_material(descriptor, live.reader)
        from .mixed_wire import local_context
        ctx = local_context(body,descriptor,live.reader)
        source_digest = draft['criterion'].removeprefix(CRITERION+' Source ')
        records = [json.loads(row['text']) for row in ctx['sources'] if row['sha256']==source_digest]
        p.require(len(records) == 1 and records[0]['schema']==VERSION and records[0]['turn_id'] == turn and
                  records[0]['text'] == draft['goal'] and ctx['task']['criterion']==draft['criterion'] and
                  (event or key in live.consumer_events), 'public_source_decision_join')
        choice = json.loads(literal)['home_source']
        p.require(choice in allowed_choices(records[0]), 'public_source_decision_scope')
        choices.append(dict(choice=choice, task=task, reservation=descriptor['reservation_id'],
                            product=descriptor['product_sha256'], observation=descriptor['observation_sha256'],
                            transport=descriptor['transport_ref'], response=descriptor['public_output_ref']))
    p.require(len(choices) == 1, 'public_unique_source_decision_required')
    return choices[0]


def intent(text):
    """Conservative Home distinction. Keep explicit claim verification intact."""
    import re
    from .task_spec import classify_intent, normalized_text
    s=normalized_text(text).casefold()
    if re.search(r'\b(verify|validate|is it true|check (whether|that|if)|claim|assertion|statement|fact|accuracy|correct|true|false)\b',s):
        return 'verify'
    if re.search(r'\bcheck\b',s):
        if (re.fullmatch(r'(?:(?:please|can you|could you|would you|please could you) )?check (?:the )?(?:[a-z-]+ ){0,6}(?:terms|conditions|requirements)(?: for (?:[a-z-]+ ?){1,8})?[.?!]?(?: (?:just the conditions, please|information only|terms only)[.!]?)?',s)
                and not re.search(r'\b(is|are|was|were|must|can|shall|does|has|include|includes|costs?|charge|price|free|should|will|not|agree|matches|compare|comparison|contrast)\b',s)):
            return 'lookup'
        return 'clarify'
    return 'verify' if classify_intent(text)=='verify' else 'ordinary'


def lookup_profile(goal,criterion,rows):
    """Resolve an informational Home intent against its exact reviewed envelope."""
    from config import pilot_genesis as g
    prefix=CRITERION+' Source '
    if not criterion.startswith(prefix) or not rows or g.digest(rows[0]['raw'])!=criterion[len(prefix):]:
        return False
    message=json.loads(rows[0]['raw'])
    return (message.get('schema')==VERSION and message.get('status')=='HOME_MESSAGE' and
            message.get('text')==goal and (intent(goal)=='lookup' or
            (intent(goal)=='clarify' and message.get('intent_resolution')=='information')))
