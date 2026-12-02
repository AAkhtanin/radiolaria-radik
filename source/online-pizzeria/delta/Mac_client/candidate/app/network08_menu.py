"""Explicit loopback TCP menu profile through unchanged public Gate5 contracts.

The ordinary owner launcher supplies independent public trust anchors. Neither
wire data nor retained evidence reconstructs a live signer, Root or Host.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import time

from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver
from hedgehog.external_drs import gate5_contracts_v01 as c, gate5_exchange_v01 as exchange
from hedgehog.external_drs import gate5_native_v01 as native, gate5_lifecycle_v01 as lifecycle
from hedgehog.external_drs.gate5_body_profile_v01 import ReviewedBodyProfileV01, COMMON_BODY_FIELDS
from . import game_menu_work as pure

ROOT_A, ROOT_B = 'root:radik:pizzeria', 'root:radik:customer'
SCHEMA = 'GreenGameMenuOfferV02'
SUMMARY = 'Simulated game-menu reference; addressed terms require pizzeria release; no real payment authority.'
SOURCE_REF = 'source:game_menu02:pizzeria_menu'
OBJECT = 'object:game_menu02:pizzeria_menu'
INTEGRATED = 'integrated16'
QUOTE_ONLY = 'free_play_quote_v1'
WALLET_QUOTE = 'wallet_quote_cart_v2'
SHARED_SALE = 'shared_training_sale_v01'
GAME_LIFETIME = 2700

TASKS = {key:'task:game_menu02:' + key for key in ('revision1', 'revision2', 'denied', 'restart')}


_OWNER_SCOPE = None


def bind_owner_scope(folder, grant, *, transport_material):
    """Called once by the source-admitted local entry, never by wire/replay data."""
    global _OWNER_SCOPE
    c.require(_OWNER_SCOPE is None and grant['process_id'] == os.getpid(), 'menu_owner_scope_origin')
    from .network08_identity import CheckedTransportMaterial
    c.require(type(transport_material) is CheckedTransportMaterial and transport_material.folder==Path(folder) and transport_material.root==grant['root'] and transport_material.key_id==grant['key_id'] and transport_material.config_sha256==grant['public_config_sha256'],'portable_current_transport_guard_origin')
    _OWNER_SCOPE=(Path(folder), c.canonical(grant), os.getpid(),transport_material)
    current_owner_scope()


def current_owner_scope():
    c.require(_OWNER_SCOPE is not None and _OWNER_SCOPE[2] == os.getpid(),'menu_owner_scope_missing')
    folder, held, _, transport_material = _OWNER_SCOPE
    transport_material.check()
    c.require((folder/'grant.json').read_bytes() == held,'menu_owner_grant_changed')
    c.require(not(folder/'owner_stop.json').exists(),'portable_owner_scope_stopped')
    grant=c.decode(held)
    c.require(grant['issued_at'] <= int(time.time()) < grant['valid_until'], 'menu_owner_grant_expired')
    c.require(grant['provider_calls_allowed'] == grant['orders_allowed'] == grant['payments_allowed'] == 0,
        'menu_owner_grant_scope')
    return grant


def _read(path):
    return json.loads(Path(path).read_bytes())


def _save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    raw = c.canonical(value)
    if path.exists():
        c.require(not path.is_symlink() and path.read_bytes() == raw, 'game_menu02_immutable_replacement')
    else:
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    c.require(path.read_bytes() == raw, 'game_menu02_evidence_readback')
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))


def _state(path, value):
    exchange.state_write(Path(path), value)
    c.require(Path(path).read_bytes() == c.canonical(value), 'game_menu02_state_readback')


def _line(kind, role, session, **value):
    print(json.dumps(dict(kind=kind, role=role, session=session, **value), sort_keys=True), flush=True)


def _event(callback, label, value):
    if callback is not None:
        return callback(label, value)
    return None


SHARED_MENU_REVISIONS=range(2,7)
MENU_TASKS = {revision: 'task:network10:menu:' + str(revision) for revision in (1,*SHARED_MENU_REVISIONS)}
MENU_QUOTE_TASKS = {revision: 'task:network10:quote:' + str(revision) for revision in SHARED_MENU_REVISIONS}
CART_ORDER_TASK = 'task:network11:confirmed_cart'
WALLET_QUOTE_ORDER_TASK = 'task:wallet_quote:confirmed_cart'
SHARED_ORDER_TASK = 'task:shared_sale:confirmed_cart'
def shared_order_task(revision,ordinal):
    c.require(type(revision) is int and revision in SHARED_MENU_REVISIONS and type(ordinal) is int and 1<=ordinal<=8,
              'shared_order_disclosure_scope')
    if revision==3 and ordinal==1:
        return SHARED_ORDER_TASK
    return f'task:shared_sale:revision:{revision}:order:{ordinal}'


WALLET_QUOTE_CORRECTIONS = {n: f'task:wallet_quote:correction:{n}' for n in range(1,10)}


def contexts(*, issuance_profile=pure.LEGACY_ISSUANCE, scene=False):
    pure.work_lifetime(issuance_profile)
    if scene:
        selected = {task: dict(requester=ROOT_B, object_id=OBJECT, source_revision=revision,
            uses=['LOCAL_CONTEXT', 'GAME_ORDER'] if revision == 1 and scene not in (QUOTE_ONLY,WALLET_QUOTE,SHARED_SALE) else ['LOCAL_CONTEXT'],
            purpose='NETWORK10_MENU_SCENE', owner_epoch='green.network10.menu.v01')
            for revision, task in (*MENU_TASKS.items(), *MENU_QUOTE_TASKS.items()) if scene==SHARED_SALE or revision<=3}
        if scene in ('second_order','kitchen_progress',INTEGRATED):
            selected[CART_ORDER_TASK]=dict(requester=ROOT_B,object_id=OBJECT,source_revision=3,
                uses=['GAME_ORDER'],purpose='NETWORK11_EXPLICIT_CART_CONFIRMATION',owner_epoch='green.network11.menu.v01')
        if scene == SHARED_SALE:
            for revision in SHARED_MENU_REVISIONS:
                for ordinal in range(1,9):
                    selected[shared_order_task(revision,ordinal)]=dict(requester=ROOT_B,object_id=OBJECT,source_revision=revision,
                        uses=['GAME_ORDER'],purpose='SHARED_WORLD_EXACT_CART_CONFIRMATION',owner_epoch='green.shared_training_sale.v01')
        if scene == WALLET_QUOTE:
            for correction in WALLET_QUOTE_CORRECTIONS.values():
                selected[correction]=dict(requester=ROOT_B,object_id=OBJECT,source_revision=2,
                    uses=['LOCAL_CONTEXT'],purpose='WALLET_QUOTE_CORRECTION_PRICE_ONLY',owner_epoch='green.wallet_quote.menu.v02')
            selected[WALLET_QUOTE_ORDER_TASK]=dict(requester=ROOT_B,object_id=OBJECT,source_revision=2,
                uses=['GAME_ORDER'],purpose='WALLET_QUOTE_EXACT_CART_CONFIRMATION',owner_epoch='green.wallet_quote.menu.v02')
        return selected
    return {TASKS[key]:dict(requester=ROOT_B, object_id=OBJECT,
        source_revision=1 if key in ('revision1','denied') else 2,
        uses=['AUDIT'] if key == 'denied' else ['LOCAL_CONTEXT','GAME_ORDER'],
        purpose='MENU01_' + key.upper(), owner_epoch='green.game_menu02.fresh.v01') for key in TASKS}


def policies(a_public_keys, *, issuance_profile=pure.LEGACY_ISSUANCE, transport_binding, scene=False):
    pure.work_lifetime(issuance_profile)
    lifetime = GAME_LIFETIME if scene in (INTEGRATED, QUOTE_ONLY, WALLET_QUOTE, SHARED_SALE, 'wallet_v1') else 300
    allowed_uses = ['LOCAL_CONTEXT'] if scene == QUOTE_ONLY else ['LOCAL_CONTEXT', 'GAME_ORDER']
    recipient_uses = allowed_uses if scene == QUOTE_ONLY else allowed_uses + ['AUDIT']
    base = dict(source_record_ref=SOURCE_REF, source_policy_ref='policy:game_menu02:pizzeria',
        transport_binding_sha256=transport_binding,max_source_age=lifetime, max_validity_horizon=lifetime, domain='GREEN_GAME_MENU', currency='GAME_EUR',bank_root='root:radik:game_bank')
    if scene==SHARED_SALE:
        base=dict(base,shared_sale=True)
    return dict(producer=dict(base, policy_version='green.network08.publisher.v01', local_root=ROOT_A,
        peer_root=ROOT_B, publish_enabled=True, recipients=[ROOT_B], release_uses=allowed_uses),
        recipient=dict(base, policy_version='green.network08.recipient.v01', peer_root=ROOT_A, local_root=ROOT_B,
            peer_keys=a_public_keys, endpoint='endpoint:gate5:A', object_id=OBJECT,
            transport_scope='owner:network08:mtls', schemas=[SCHEMA], uses=recipient_uses,
            accept_game_menu_offer=True, status_max_age=60))


def validate_body(body):
    c.ref(body['publisher']); c.ref(body['recipient']); c.hash_value(body['document_sha256'])
    offer = body['offer']
    source = {k:v for k,v in offer.items() if k != 'document_sha256'}
    c.require(pure.compute('catalogue_offer' if 'items' in source else 'producer', source) == offer and offer['revision'] == body['source_revision']
        and offer['document_sha256'] == body['document_sha256'], 'menu_body_values')


def validate_pointer(pointer):
    c.require(pointer['safe_summary'] == SUMMARY, 'game_menu02_metadata_summary')


def validate_binding(body, policy, pointer):
    c.require((body['publisher'], body['recipient']) == (policy['peer_root'], policy['local_root']), 'game_menu02_body_audience')
    c.require(body['offer']['currency'] == policy['currency'] and body['offer']['bank_root'] == policy['bank_root'] and pointer['published_scope'] ==
        dict(domain=policy['domain'], currency=policy['currency'],bank_root=policy['bank_root']), 'game_menu02_body_policy_scope')


def profile():
    return ReviewedBodyProfileV01(SCHEMA, COMMON_BODY_FIELDS + ('publisher','recipient','document_sha256','offer'),
        ('domain','currency','bank_root'), 'accept_game_menu_offer', validate_body, validate_pointer, validate_binding)


def check_source_revision(pointer, state):
    """Persistent monotone source guard; this function creates no authority."""
    key = c.canonical([pointer['publisher_root_id'],pointer['source_record_ref']]).decode()
    row = state.get(key)
    c.require(row is None or pointer['source_revision'] >= row['revision'],'game_menu02_source_revision_rollback')
    return pointer


def _review(root, label, value, checks, *, window=None):
    scope=current_owner_scope()
    c.require(scope['root'] == root, 'menu_root_owner_binding')
    if window is not None:window=(window[0],min(window[1],scope['valid_until']))
    now = int(time.time())
    result = native.root_review(root, 'transaction:game_menu02:' + label, 'candidate:game_menu02:' + c.sha(value),
        SOURCE_REF, checks, value, now, predicate='radik_game_menu02_current_context', window=window)
    return result


def _work(root, task, operation, material, reader, folder, callback, *, issuance_profile=pure.LEGACY_ISSUANCE):
    span = 'game_menu02:' + operation + ':' + c.sha(dict(root=root, task=task))
    _event(callback, 'native_enter', dict(span_id=span, root=root, task=task, operation=operation))
    started = time.monotonic_ns()
    scope=current_owner_scope()
    c.require(scope['root'] == root,'menu_work_owner_binding')
    original_reader=reader
    def checked_reader():
        current_owner_scope()
        return original_reader()
    try:
        value = pure.perform(root, task, operation, material, checked_reader, folder, issuance_profile=issuance_profile,
            expected_source_sha256=scope['menu_work_source_sha256'])
    except BaseException:
        try:_event(callback, 'native_exit', dict(span_id=span, completed=False, wall_ns=time.monotonic_ns()-started))
        except BaseException:pass
        raise
    _event(callback, 'native_exit', dict(span_id=span, completed=True, wall_ns=time.monotonic_ns()-started,
        work_artifact_ref=value['artifact']['artifact_id']))
    return value


def _request(policy, operation, task, pointer=None, *, use='LOCAL_CONTEXT', subject=None, nonce=None):
    now = int(time.time())
    value = c.with_id('request', dict(version='g51.request.v01', op=operation, requester=ROOT_B, publisher=ROOT_A,
        task_ref=task, request_revision=1, pointer_ref=None if pointer is None else pointer['pointer_id'],
        trust_profile_hash=c.sha(policy), use_class=use, object_id=OBJECT, allowed_size=c.BODY_MAX,
        nonce=nonce or secrets.token_hex(32), issued_at=now, deadline=now+60,
        subject_request_ref=subject, owner_transport_scope=policy['transport_scope']))
    c.validate('request', value)
    return value


class Producer:
    def __init__(self, folder, cap, keys, scenario, callback, *, issuance_profile=pure.LEGACY_ISSUANCE, scene=False):
        self.folder, self.cap, self.keys, self.scenario, self.callback = folder, cap, keys, scenario, callback
        pure.work_lifetime(issuance_profile)
        self.issuance_profile = issuance_profile
        self.sources = {}
        self.scene = scene

    def build(self, revision, policy, *, confirmation_guard=None):
        if revision in self.sources:
            return self.sources[revision]
        required = self.scene == INTEGRATED and revision == 2
        c.require(callable(confirmation_guard) if required else confirmation_guard is None,
            'network16_current_merchant_confirmation_required')
        c.require(revision == len(self.sources) + 1 and revision in ((1,*SHARED_MENU_REVISIONS) if self.scene==SHARED_SALE else (1, 2, 3) if self.scene else (1, 2)),
            'game_menu02_source_sequence')
        source = self.read_source(revision)
        operation = 'catalogue_offer' if self.scene and revision > 1 else 'producer'
        c.require(source['revision'] == revision, 'game_menu02_source_revision')
        source_bytes = c.canonical(source)
        def reader():
            if confirmation_guard is not None:
                confirmation_guard()
            current = self.read_source(revision)
            c.require(c.canonical(current) == source_bytes, 'game_menu02_producer_source_changed')
            return dict(source_sha256=c.sha(current), source_revision=revision, policy_sha256=c.sha(policy))
        target = self.folder/('revision_' + str(revision)); target.mkdir()
        task = MENU_TASKS[revision] if self.scene else TASKS['revision'+str(revision)]
        work = _work(ROOT_A, task + ':producer', operation, source, reader, target, self.callback,
            issuance_profile=self.issuance_profile)
        lifetime = GAME_LIFETIME if self.scene in (INTEGRATED, QUOTE_ONLY, WALLET_QUOTE, SHARED_SALE, 'wallet_v1') else 300
        c.require(policy['max_source_age'] == policy['max_validity_horizon'] == lifetime, 'peer_fresh_issuance_policy')
        now = int(time.time()); offer = work['output']
        source_review = _review(ROOT_A, 'source', dict(offer=offer, work_ref=work['artifact']['artifact_id'], input_sha256=c.sha(source)),
            dict(actual_native=work['attempts'] == 1, current_source=reader()['source_sha256'] == c.sha(source)))
        c.require(source_review[2].decision == 'ACCEPT', 'game_menu02_source_root_refused')
        env = c.drs.drs_time_envelope_to_plain_data_v01(c.drs.build_drs_time_envelope_v01(pt_created_at=now,
            kt_as_of=now, et_observed_at=now, ct_context_anchor=now, ttl_seconds=lifetime, valid_from=now, valid_to=now+lifetime,
            source_observed_at=now, source_reported_at=now, system_ingested_at=now, system_verified_at=now,
            freshness_policy_id='freshness:game_menu02:source'))
        previous = [self.sources[i]['body']['source_work_ref'] for i in range(1, revision)]
        body = dict(version='g51.body.v01', source_record_ref=SOURCE_REF, source_revision=revision,
            source_work_ref=work['artifact']['artifact_id'], source_review_ref=source_review[2].decision_id,
            time_envelope=env, ttl_base='pt_created_at', source_lineage_refs=previous+[work['artifact']['artifact_id']],
            publisher=ROOT_A, recipient=ROOT_B, document_sha256=offer['document_sha256'], offer=offer)
        c.validate('body', body, profile=profile())
        manifest = c.with_id('manifest', dict(version='g51.manifest.v01', publisher=ROOT_A, source_revision=revision,
            source_refs=[SOURCE_REF,body['source_work_ref'],body['source_review_ref']], declared_schema=SCHEMA,
            files=[dict(path='body.json', bytes=len(c.canonical(body)), sha256=c.sha(body))]))
        c.validate('manifest', manifest, profile=profile())
        pointer = c.with_id('pointer', dict(version='g51.pointer.v01', publisher_root_id=ROOT_A, publisher_key_id=self.cap.key_id,
            semantic_address=dict(namespace='radik', domain='GREEN_GAME_MENU', subject_class='menu_offer',
                intent_class='context_lookup', schema_id=SCHEMA, schema_version='v01'), source_record_ref=SOURCE_REF,
            source_revision=revision, source_review_ref=body['source_review_ref'], body_sha256=c.sha(body),
            body_bytes=len(c.canonical(body)), media_type='application/json', artifact_manifest_ref=manifest['manifest_id'],
            safe_summary=SUMMARY, published_scope=dict(domain='GREEN_GAME_MENU', currency='GAME_EUR',bank_root='root:radik:game_bank'),
            allowed_use_classes=policy['release_uses'], forbidden_use_classes=['ACTION','REAL_PAYMENT'], recipient_scope=[ROOT_B],
            time_envelope=env, source_lineage_refs=body['source_lineage_refs'], access_policy_ref=policy['source_policy_ref'],
            revocation_stream_id='stream:game_menu02:pizzeria:' + str(revision), transport_object_id=OBJECT,
            creates_authority=False, creates_permission=False))
        c.validate('pointer', pointer, profile=profile())
        publication = _review(ROOT_A, 'publication', pointer, dict(owner_publication=policy['publish_enabled'],
            source_review=source_review[2].decision == 'ACCEPT', current_source=reader()['source_sha256'] == c.sha(source)), window=(now,now+lifetime))
        c.require(publication[2].decision == 'ACCEPT', 'game_menu02_publication_refused')
        descriptor = c.sign(self.cap, self.keys, 'POINTER', pointer, manifest['manifest_id'].split(':')[1])
        entry = dict(version='g51.entry.v01', pointer_id=pointer['pointer_id'], publisher_root_id=ROOT_A,
            stream_id=pointer['revocation_stream_id'], revision=1, state='ACTIVE', effective_at=now,
            reason_ref='reason:game_menu02:owner_published')
        entry['entry_hash'] = c.sha(entry); c.validate('entry', entry)
        value = dict(body=body, manifest=manifest, descriptor=descriptor, entry=entry,
            source_input_sha256=c.sha(source))
        self.sources[revision] = value
        for name, data in [('body',body),('manifest',manifest),('pointer',descriptor),('source_review',native.root_plain(source_review)),
                           ('publication_review',native.root_plain(publication))]:_save(target/(name+'.json'), data)
        self.status_state()
        if revision > 1:self.terminal(revision - 1, 'SUPERSEDED')
        self.discovery.send('PUBLISH', dict(descriptor=descriptor))
        acknowledgement=self.discovery.receive()
        c.require(acknowledgement['kind'] == 'ACK' and acknowledgement['value'] ==
            dict(pointer_ref=pointer['pointer_id']), 'menu_publication_ack')
        _event(self.callback, 'source_published', dict(revision=revision, pointer_ref=pointer['pointer_id'], work_ref=body['source_work_ref']))
        return value

    def status_state(self):
        _state(self.folder/'status_state.json', {str(k):v['entry'] for k,v in self.sources.items()})

    def read_source(self, revision):
        if self.scene:
            return _read(self.folder/'menu_inputs'/f'{revision}.json')
        return _read(self.folder/'scenario.json')['revisions'][revision-1]

    def current_source(self, source):
        revision = source['body']['source_revision']
        current = self.read_source(revision)
        return current['revision'] == revision and c.sha(current) == source['source_input_sha256']

    def terminal(self, revision, state):
        old = self.sources[revision]['entry']
        c.require(old['state'] == 'ACTIVE', 'game_menu02_source_terminal_revival')
        entry = dict(old, revision=old['revision']+1, state=state, effective_at=int(time.time()), reason_ref='reason:game_menu02:owner_' + state.lower())
        entry['entry_hash'] = c.sha({k:v for k,v in entry.items() if k != 'entry_hash'})
        c.validate('entry', entry); self.sources[revision]['entry'] = entry; self.status_state()

    def serve(self, channel, bootstrap, session):
        policy, recipient_policy = bootstrap['own_policy'], bootstrap['requester_policy']
        trusted_contexts = contexts(issuance_profile=self.issuance_profile, scene=self.scene)
        c.require(bootstrap['contexts'] == trusted_contexts, 'game_menu02_publisher_context_binding')
        budget = exchange.PublisherBudget(self.folder/'publisher_budget.json', trusted_contexts)
        self.build(1, policy)
        _line('READY', 'pizzeria', session)
        for _ in range(192 if self.scene==SHARED_SALE else 32):
            msg = channel.receive()
            if msg['kind']=='OWNER_PUBLISH_NEXT':
                c.require(not self.scene, 'network10_preset_edit_refused')
                current_owner_scope();self.build(2,policy)
                _line('PUBLISHER_REVISION_UPDATED','pizzeria',session,revision=2)
                continue
            c.require(msg['kind'] == 'REQUEST', 'game_menu02_expected_request')
            req = c.verify(msg['value'], bootstrap['peer_keys'], 'REQUEST', c.sha(recipient_policy)); c.validate('request',req)
            c.require(req['requester'] == ROOT_B and req['publisher'] == ROOT_A and req['issued_at'] <= int(time.time()) < req['deadline'], 'game_menu02_request_identity_or_time')
            c.require(req['trust_profile_hash'] == c.sha(recipient_policy) and req['owner_transport_scope'] == recipient_policy['transport_scope'], 'game_menu02_request_policy')
            reserved = budget.reserve(req)
            if req['op'] == 'CLOSE':
                c.require(reserved, 'game_menu02_publisher_attempt_budget')
                channel.send('CLOSED', c.sign(self.cap,self.keys,'CLOSE',dict(request_ref=req['request_id'],session=session),c.sha(recipient_policy)))
                _line('SESSION_CLOSED','pizzeria',session);return
            if req['op'] == 'DESCRIBE':
                revision = trusted_contexts[req['task_ref']]['source_revision']
                c.require(reserved, 'game_menu02_publisher_attempt_budget')
                source = self.build(revision, policy)
                channel.send('POINTER',source['descriptor']);continue
            match = [s for s in self.sources.values() if s['descriptor']['value']['pointer_id'] == req['pointer_ref']]
            c.require(len(match) == 1, 'game_menu02_pointer_lookup')
            source = match[0]; body, pointer, manifest = source['body'], source['descriptor']['value'], source['manifest']
            manifest_hash = manifest['manifest_id'].split(':')[1]
            if req['op'] == 'STATUS':
                c.require(reserved and budget.matches_source(req,body['source_revision']), 'game_menu02_status_context')
                c.require(self.current_source(source), 'game_menu02_producer_source_changed')
                now = int(time.time())
                status = dict(version='g51.status.v01', entry=source['entry'], requested_pointer_hash=c.sha(pointer), requester=ROOT_B,
                    subject_request_ref=req['subject_request_ref'], request_revision=req['request_revision'], nonce=req['nonce'], checked_at=now, valid_until=now+60)
                c.validate('status',status);channel.send('STATUS',c.sign(self.cap,self.keys,'STATUS',status,manifest_hash));continue
            c.require(req['op'] == 'FETCH', 'game_menu02_fetch_operation')
            now = int(time.time()); end = c.temporal(body['time_envelope'],now,policy)
            review = _review(ROOT_A,'disclosure',dict(request=req,pointer_ref=pointer['pointer_id']),
                dict(reserved=reserved, source_revision=budget.matches_source(req,body['source_revision']),
                    source_document_current=self.current_source(source),
                    audience=req['requester'] in policy['recipients'], owner_use=req['use_class'] in policy['release_uses'],
                    active=source['entry']['state'] == 'ACTIVE', size=pointer['body_bytes'] <= req['allowed_size']),
                window=(body['time_envelope']['valid_from'],min(end,req['deadline'])))
            allowed = review[2].decision == 'ACCEPT'
            if allowed:budget.disclosure(req,len(c.canonical(body)))
            release = dict(version='g51.release.v01',state='RELEASED' if allowed else 'REFUSED',request_ref=req['request_id'],
                request_revision=req['request_revision'],pointer_ref=pointer['pointer_id'],manifest_ref=manifest['manifest_id'],
                body_hash=c.sha(body),recipient=ROOT_B,use_class=req['use_class'],nonce=req['nonce'],deadline=req['deadline'],release_review_ref=review[2].decision_id)
            c.validate('release',release)
            response = dict(release=c.sign(self.cap,self.keys,'RELEASE',release,manifest_hash),manifest=manifest if allowed else None,body=body if allowed else None)
            budget.response(req,allowed)
            _save(self.folder/'releases'/(c.sha(req)+'.json'),dict(request=req,review=native.root_plain(review),response=response,budget=budget.read()))
            channel.send('BUNDLE',response)
        raise ValueError('game_menu02_finite_session_limit')


class Recipient:
    def __init__(self, folder, cap, keys, bootstrap, channel, session, callback, *, issuance_profile=pure.LEGACY_ISSUANCE, scene=False):
        self.folder,self.cap,self.keys,self.bootstrap,self.channel,self.session,self.callback = folder,cap,keys,bootstrap,channel,session,callback
        pure.work_lifetime(issuance_profile)
        self.issuance_profile = issuance_profile
        self.policy = bootstrap['own_policy']; self.scenario = _read(folder/'scenario.json')
        c.shape(self.scenario,('quantity',))
        self.store = lifecycle.ImportStore(folder)
        self.current_path = folder/'current_source_revisions.json'
        if not self.current_path.exists():_state(self.current_path,{})
        self.controls = []
        self.scene = scene

    def io(self, req):
        trusted_contexts = contexts(issuance_profile=self.issuance_profile, scene=self.scene)
        c.require(req['task_ref'] in trusted_contexts and req['use_class'] in trusted_contexts[req['task_ref']]['uses'], 'game_menu02_receiver_context')
        review = _review(ROOT_B,'retrieval',req,dict(pinned_endpoint=self.policy['endpoint'] == 'endpoint:gate5:A',
            admitted_use=req['use_class'] in self.policy['uses'], owner_transport=req['owner_transport_scope'] == self.policy['transport_scope']),
            window=(req['issued_at'],req['deadline']))
        c.require(review[2].decision == 'ACCEPT','game_menu02_retrieval_refused')
        _save(self.folder/'requests'/(c.sha(req)+'.json'),dict(request=req,review=native.root_plain(review)))
        exchange.Budget(self.folder/'budgets'/(req['task_ref']+'.json'),req['task_ref']).reserve(req)
        self.channel.send('REQUEST',c.sign(self.cap,self.keys,'REQUEST',req,c.sha(self.policy)))
        return self.channel.receive()

    def current_pointer(self, descriptor):
        pointer = c.check_pointer(descriptor,self.policy,int(time.time()),profile=profile())
        c.check_route(pointer,self.policy)
        return check_source_revision(pointer,_read(self.current_path))

    def remember_current(self,pointer):
        state = _read(self.current_path); key = c.canonical([pointer['publisher_root_id'],pointer['source_record_ref']]).decode()
        prior = state.get(key)
        c.require(prior is None or pointer['source_revision'] >= prior['revision'],'game_menu02_source_revision_rollback')
        if prior is not None and prior['revision'] == pointer['source_revision']:
            c.require(prior['body_sha256'] == pointer['body_sha256'],'game_menu02_source_revision_equivocation')
        state[key] = dict(revision=pointer['source_revision'],body_sha256=pointer['body_sha256'],pointer_ref=pointer['pointer_id'])
        _state(self.current_path,state)

    def describe(self,task):
        revision=contexts()[task]['source_revision']
        self.discovery.send('DISCOVER',dict(revision=revision))
        found=self.discovery.receive();c.require(found['kind']=='FOUND','tcp_discovery_reference_unavailable')
        descriptor=found['value']['descriptor'];pointer=self.current_pointer(descriptor)
        c.require(pointer['source_revision']==revision,'tcp_discovery_revision_binding')
        review=_review(ROOT_B,'tcp_discovery_first',found['value'],
            dict(signed_discovery=True,signed_publisher_pointer=True,metadata_only=True,
                owner_pinned_route=True,independent_discovery=True))
        c.require(review[2].decision=='ACCEPT','tcp_discovered_pointer_root')
        _save(self.folder/('pointer_'+str(revision)+'.json'),dict(descriptor=descriptor,
            discovery=found['value'],review=native.root_plain(review)))
        return descriptor

    def status(self,descriptor,task,*,use='LOCAL_CONTEXT'):
        pointer = self.current_pointer(descriptor)
        fetch = _request(self.policy,'FETCH',task,pointer,use=use)
        query = _request(self.policy,'STATUS',task,pointer,use=use,subject=fetch['request_id'],nonce=fetch['nonce'])
        response = self.io(query);c.require(response['kind'] == 'STATUS','game_menu02_expected_status')
        self.store.observe(response['value'],pointer,fetch,self.policy,int(time.time()))
        return fetch,response['value']

    def check(self,record):
        pointer = self.current_pointer(record['descriptor'])
        checked = c.check_bundle(record['bundle'],record['descriptor'],record['request'],record['status'],self.policy,int(time.time()),
            _read(self.store.path)['highwater'],self.store.conflicts(),profile=profile())
        c.require(c.sha(_read(self.folder/'scenario.json')) == c.sha(self.scenario),'game_menu02_recipient_source_changed')
        return dict(body_sha256=c.sha(checked['body']),source_revision=pointer['source_revision'],
            effective_end=min(checked['source_end'],record['request']['deadline'],
                record['status']['value']['valid_until'],current_owner_scope()['valid_until']),
            status_entry_hash=checked['status_entry']['entry_hash'],local_input_sha256=c.sha(self.scenario),policy_sha256=c.sha(self.policy))

    def consume(self,descriptor,task):
        request,status = self.status(descriptor,task)
        c.check_status(status,descriptor['value'],request,self.policy,int(time.time()),_read(self.store.path)['highwater'])
        response = self.io(request);c.require(response['kind'] == 'BUNDLE','game_menu02_expected_bundle')
        bundle = response['value']
        checked = c.check_bundle(bundle,descriptor,request,status,self.policy,int(time.time()),
            _read(self.store.path)['highwater'],self.store.conflicts(),profile=profile())
        budget = exchange.Budget(self.folder/'budgets'/(task+'.json'),task);budget.received_body(len(c.canonical(bundle['body'])))
        kind = self.store.import_body(checked,descriptor['value']);c.require(kind == 'NEW_SOURCE','game_menu02_new_source_required')
        self.remember_current(descriptor['value'])
        body = checked['body']; revision = body['source_revision'];target = self.folder/('revision_'+str(revision));target.mkdir()
        candidate = c.with_id('import',dict(version='g51.import.v01',local_request_ref=request['request_id'],pointer_ref=descriptor['value']['pointer_id'],
            foreign_publisher=ROOT_A,foreign_source_ref=SOURCE_REF,foreign_revision=revision,received_manifest_hash=c.sha(bundle['manifest']),
            body_hash=c.sha(body),receive_event_ref='receive:'+c.sha(bundle),validation_results={k:True for k in
                ('shape','signature','integrity','arithmetic','provenance','temporal','scope','status','conflict','local_policy')},
            status_entry_hash=checked['status_entry']['entry_hash'],dependency_fingerprint=c.sha(self.scenario),policy_hash=c.sha(self.policy),creates_permission=False))
        c.validate('import',candidate)
        record = dict(descriptor=descriptor,request=request,status=status,bundle=bundle,candidate=candidate)
        acceptance = _review(ROOT_B,'import',candidate,dict(checked_current=self.check(record)['body_sha256'] == c.sha(body),
            local_task_scope=body['offer'].get('item') == ('pepperoni' if self.scene else 'margherita')),
            window=(body['time_envelope']['valid_from'],min(checked['source_end'],request['deadline'],status['value']['valid_until'])))
        c.require(acceptance[2].decision == 'ACCEPT','game_menu02_local_import_refused')
        record['review'] = native.root_plain(acceptance);_save(target/'import.json',record)
        adaptation = dict(version='radik.game_menu02.current_menu_adaptation.v01',import_ref=candidate['import_id'],
            body_sha256=c.sha(body),source_work_ref=body['source_work_ref'],source_review_ref=body['source_review_ref'],
            local_acceptance_ref=acceptance[2].decision_id,local_task_ref=task,offer=body['offer'])
        material = dict(self.scenario,offer=body['offer'],import_ref=candidate['import_id'],body_sha256=c.sha(body),local_acceptance_ref=acceptance[2].decision_id)
        result = _work(ROOT_B,task+':consumer','consumer',material,lambda:self.check(record),target,self.callback,issuance_profile=self.issuance_profile)
        # This owned segment contains only the three source-admitted PURE
        # callbacks and own witness writes. No external callback, IPC or relevant
        # dependency mutation occurs after FETCH. Revalidate the signed envelope,
        # current local inputs/grant and real UTC; reuse no authorization verdict.
        # A future untrusted callback/IPC or relevant mutation must end this scope.
        current = self.check(record)
        decision = _review(ROOT_B,'draft',dict(output=result['output'],current=current,
            offer_ref=descriptor['value']['pointer_id'],work_ref=result['artifact']['artifact_id']),
            dict(current_offer=True, exact_output=result['output'] == pure.compute('consumer',material),
                draft_only=result['output']['state'] == 'DRAFT_NOT_SUBMITTED'),
            window=(body['time_envelope']['valid_from'], current['effective_end']))
        c.require(decision[2].decision == 'ACCEPT','menu_final_draft_refused')
        accepted = dict(import_record=record,adaptation=adaptation,work=result,
            actual_output=result['output'],use_time=int(time.time()),final_draft_root=native.root_plain(decision))
        witness_ref = _save(target/'accepted.json',accepted)
        draft = dict(version='green.game_menu_draft.v02', customer_root=ROOT_B,
            output=result['output'],offer_pointer_ref=descriptor['value']['pointer_id'],
            offer_body_sha256=c.sha(body),import_ref=candidate['import_id'],
            consumed_work_ref=result['artifact']['artifact_id'], witness_ref=witness_ref,
            root_decision_ref=decision[2].decision_id,request_ref=request['request_id'],
            remaining_validity_seconds=request['deadline']-int(time.time()),
            order_submitted=False,payment_requested=False)
        draft['draft_id']='draft:'+c.sha(draft)
        _save(self.folder/'drafts'/(draft['draft_id'].split(':')[1]+'.json'),draft)
        _event(self.callback,'draft_saved',dict(draft_id=draft['draft_id'], output=draft['output'],
            consumed_work_ref=draft['consumed_work_ref'],offer_ref=draft['offer_pointer_ref']))
        return record,draft

    def refuse(self,label,expected,call,*,clock='ACTUAL_INTEGER_UTC'):
        before = len(list(self.folder.glob('revision_*/native_work.json')))
        try:call()
        except ValueError as exc:
            c.require(type(exc.args[0]) is str and exc.args[0] == expected,'game_menu02_refusal_reason_mismatch')
        else:raise ValueError('game_menu02_expected_refusal_missing')
        review = _review(ROOT_B,'refusal_'+label,dict(reason=expected,control=label,clock=clock),dict(current_use_allowed=False))
        c.require(review[2].decision != 'ACCEPT','game_menu02_refusal_root_accepted')
        after = len(list(self.folder.glob('revision_*/native_work.json')));c.require(before == after,'game_menu02_refusal_dispatched_work')
        row = dict(label=label,reason=expected,clock=clock,work_before=before,work_after=after,root=native.root_plain(review))
        self.controls.append(row);_save(self.folder/'controls'/(label+'.json'),row)
        return row
