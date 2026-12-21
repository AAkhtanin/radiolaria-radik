"""Two-owner Green menu exchange through public Gate5 contracts.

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
from . import menu_work as pure

ROOT_A, ROOT_B = 'root:radik:pizzeria', 'root:radik:customer'
SCHEMA = 'GreenMenuOfferV01'
SUMMARY = 'Menu item reference only; addressed price requires pizzeria release.'
SOURCE_REF = 'source:menu01:pizzeria_menu'
OBJECT = 'object:menu01:pizzeria_menu'
TASKS = {key:'task:menu01:' + key for key in ('revision1', 'revision2', 'denied', 'restart')}


_OWNER_SCOPE = None


def bind_owner_scope(folder, grant):
    """Called once by the source-admitted local entry, never by wire/replay data."""
    global _OWNER_SCOPE
    c.require(_OWNER_SCOPE is None and grant['process_id'] == os.getpid(), 'menu_owner_scope_origin')
    _OWNER_SCOPE=(Path(folder), c.canonical(grant), os.getpid())
    current_owner_scope()


def current_owner_scope():
    c.require(_OWNER_SCOPE is not None and _OWNER_SCOPE[2] == os.getpid(),'menu_owner_scope_missing')
    folder, held, _ = _OWNER_SCOPE
    c.require((folder/'grant.json').read_bytes() == held,'menu_owner_grant_changed')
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
        c.require(not path.is_symlink() and path.read_bytes() == raw, 'menu01_immutable_replacement')
    else:
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    c.require(path.read_bytes() == raw, 'menu01_evidence_readback')
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))


def _state(path, value):
    exchange.state_write(Path(path), value)
    c.require(Path(path).read_bytes() == c.canonical(value), 'menu01_state_readback')


def _line(kind, role, session, **value):
    print(json.dumps(dict(kind=kind, role=role, session=session, **value), sort_keys=True), flush=True)


def _event(callback, label, value):
    if callback is not None:
        return callback(label, value)
    return None


def contexts(*, issuance_profile=pure.LEGACY_ISSUANCE):
    pure.work_lifetime(issuance_profile)
    return {TASKS[key]:dict(requester=ROOT_B, object_id=OBJECT,
        source_revision=1 if key in ('revision1','denied') else 2,
        uses=['AUDIT'] if key == 'denied' else ['LOCAL_CONTEXT'],
        purpose='MENU01_' + key.upper(), owner_epoch='green.menu01.fresh.v01') for key in TASKS}


def policies(a_public_keys, *, issuance_profile=pure.LEGACY_ISSUANCE):
    pure.work_lifetime(issuance_profile)
    base = dict(source_record_ref=SOURCE_REF, source_policy_ref='policy:menu01:pizzeria',
        max_source_age=300, max_validity_horizon=300, domain='GREEN_MENU', currency='EUR')
    return dict(producer=dict(base, policy_version='green.menu01.publisher.v01', local_root=ROOT_A,
        peer_root=ROOT_B, publish_enabled=True, recipients=[ROOT_B], release_uses=['LOCAL_CONTEXT']),
        recipient=dict(base, policy_version='green.menu01.recipient.v01', peer_root=ROOT_A, local_root=ROOT_B,
            peer_keys=a_public_keys, endpoint='endpoint:gate5:A', object_id=OBJECT,
            transport_scope='owner:menu01:inherited_pipes', schemas=[SCHEMA], uses=['LOCAL_CONTEXT','AUDIT'],
            accept_menu_offer=True, status_max_age=60))


def validate_body(body):
    c.ref(body['publisher']); c.ref(body['recipient']); c.hash_value(body['document_sha256'])
    offer = body['offer']
    source = {k:v for k,v in offer.items() if k != 'document_sha256'}
    c.require(pure.compute('producer', source) == offer and offer['revision'] == body['source_revision']
        and offer['document_sha256'] == body['document_sha256'], 'menu_body_values')


def validate_pointer(pointer):
    c.require(pointer['safe_summary'] == SUMMARY, 'menu01_metadata_summary')


def validate_binding(body, policy, pointer):
    c.require((body['publisher'], body['recipient']) == (policy['peer_root'], policy['local_root']), 'menu01_body_audience')
    c.require(body['offer']['currency'] == policy['currency'] and pointer['published_scope'] ==
        dict(domain=policy['domain'], currency=policy['currency']), 'menu01_body_policy_scope')


def profile():
    return ReviewedBodyProfileV01(SCHEMA, COMMON_BODY_FIELDS + ('publisher','recipient','document_sha256','offer'),
        ('domain','currency'), 'accept_menu_offer', validate_body, validate_pointer, validate_binding)


def check_source_revision(pointer, state):
    """Persistent monotone source guard; this function creates no authority."""
    key = c.canonical([pointer['publisher_root_id'],pointer['source_record_ref']]).decode()
    row = state.get(key)
    c.require(row is None or pointer['source_revision'] >= row['revision'],'menu01_source_revision_rollback')
    return pointer


def _review(root, label, value, checks, *, window=None):
    scope=current_owner_scope()
    c.require(scope['root'] == root, 'menu_root_owner_binding')
    if window is not None:window=(window[0],min(window[1],scope['valid_until']))
    now = int(time.time())
    result = native.root_review(root, 'transaction:menu01:' + label, 'candidate:menu01:' + c.sha(value),
        SOURCE_REF, checks, value, now, predicate='radik_menu01_current_context', window=window)
    return result


def _work(root, task, operation, material, reader, folder, callback, *, issuance_profile=pure.LEGACY_ISSUANCE):
    span = 'menu01:' + operation + ':' + c.sha(dict(root=root, task=task))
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
    def __init__(self, folder, cap, keys, scenario, callback, *, issuance_profile=pure.LEGACY_ISSUANCE):
        self.folder, self.cap, self.keys, self.scenario, self.callback = folder, cap, keys, scenario, callback
        pure.work_lifetime(issuance_profile)
        self.issuance_profile = issuance_profile
        self.sources = {}

    def build(self, revision, policy):
        if revision in self.sources:return self.sources[revision]
        c.require(revision in (1,2) and (revision == 1 or 1 in self.sources), 'menu01_source_sequence')
        source = self.scenario['revisions'][revision-1]
        c.shape(source, ('item','revision','currency','unit_price_minor'))
        c.require(source['revision'] == revision, 'menu01_source_revision')
        source_bytes = c.canonical(source)
        def reader():
            current = _read(self.folder/'scenario.json')['revisions'][revision-1]
            c.require(c.canonical(current) == source_bytes, 'menu01_producer_source_changed')
            return dict(source_sha256=c.sha(current), source_revision=revision, policy_sha256=c.sha(policy))
        target = self.folder/('revision_' + str(revision)); target.mkdir()
        work = _work(ROOT_A, TASKS['revision'+str(revision)] + ':producer', 'producer', source, reader, target, self.callback, issuance_profile=self.issuance_profile)
        lifetime = 300
        c.require(policy['max_source_age'] == policy['max_validity_horizon'] == lifetime, 'peer_fresh_issuance_policy')
        now = int(time.time()); offer = work['output']
        source_review = _review(ROOT_A, 'source', dict(offer=offer, work_ref=work['artifact']['artifact_id'], input_sha256=c.sha(source)),
            dict(actual_native=work['attempts'] == 1, current_source=reader()['source_sha256'] == c.sha(source)))
        c.require(source_review[2].decision == 'ACCEPT', 'menu01_source_root_refused')
        env = c.drs.drs_time_envelope_to_plain_data_v01(c.drs.build_drs_time_envelope_v01(pt_created_at=now,
            kt_as_of=now, et_observed_at=now, ct_context_anchor=now, ttl_seconds=lifetime, valid_from=now, valid_to=now+lifetime,
            source_observed_at=now, source_reported_at=now, system_ingested_at=now, system_verified_at=now,
            freshness_policy_id='freshness:menu01:source'))
        previous = [] if revision == 1 else [self.sources[1]['body']['source_work_ref']]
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
            semantic_address=dict(namespace='radik', domain='GREEN_MENU', subject_class='menu_offer',
                intent_class='context_lookup', schema_id=SCHEMA, schema_version='v01'), source_record_ref=SOURCE_REF,
            source_revision=revision, source_review_ref=body['source_review_ref'], body_sha256=c.sha(body),
            body_bytes=len(c.canonical(body)), media_type='application/json', artifact_manifest_ref=manifest['manifest_id'],
            safe_summary=SUMMARY, published_scope=dict(domain='GREEN_MENU', currency='EUR'),
            allowed_use_classes=['LOCAL_CONTEXT'], forbidden_use_classes=['ACTION'], recipient_scope=[ROOT_B],
            time_envelope=env, source_lineage_refs=body['source_lineage_refs'], access_policy_ref=policy['source_policy_ref'],
            revocation_stream_id='stream:menu01:pizzeria:' + str(revision), transport_object_id=OBJECT,
            creates_authority=False, creates_permission=False))
        c.validate('pointer', pointer, profile=profile())
        publication = _review(ROOT_A, 'publication', pointer, dict(owner_publication=policy['publish_enabled'],
            source_review=source_review[2].decision == 'ACCEPT', current_source=reader()['source_sha256'] == c.sha(source)), window=(now,now+lifetime))
        c.require(publication[2].decision == 'ACCEPT', 'menu01_publication_refused')
        descriptor = c.sign(self.cap, self.keys, 'POINTER', pointer, manifest['manifest_id'].split(':')[1])
        entry = dict(version='g51.entry.v01', pointer_id=pointer['pointer_id'], publisher_root_id=ROOT_A,
            stream_id=pointer['revocation_stream_id'], revision=1, state='ACTIVE', effective_at=now,
            reason_ref='reason:menu01:owner_published')
        entry['entry_hash'] = c.sha(entry); c.validate('entry', entry)
        value = dict(body=body, manifest=manifest, descriptor=descriptor, entry=entry,
            source_input_sha256=c.sha(source))
        self.sources[revision] = value
        for name, data in [('body',body),('manifest',manifest),('pointer',descriptor),('source_review',native.root_plain(source_review)),
                           ('publication_review',native.root_plain(publication))]:_save(target/(name+'.json'), data)
        self.status_state()
        if revision == 2:self.terminal(1, 'SUPERSEDED')
        self.discovery.send('PUBLISH', dict(descriptor=descriptor))
        acknowledgement=self.discovery.receive()
        c.require(acknowledgement['kind'] == 'ACK' and acknowledgement['value'] ==
            dict(pointer_ref=pointer['pointer_id']), 'menu_publication_ack')
        _event(self.callback, 'source_published', dict(revision=revision, pointer_ref=pointer['pointer_id'], work_ref=body['source_work_ref']))
        return value

    def status_state(self):
        _state(self.folder/'status_state.json', {str(k):v['entry'] for k,v in self.sources.items()})

    def current_source(self, source):
        revision = source['body']['source_revision']
        current = _read(self.folder/'scenario.json')['revisions'][revision-1]
        return current['revision'] == revision and c.sha(current) == source['source_input_sha256']

    def terminal(self, revision, state):
        old = self.sources[revision]['entry']
        c.require(old['state'] == 'ACTIVE', 'menu01_source_terminal_revival')
        entry = dict(old, revision=old['revision']+1, state=state, effective_at=int(time.time()), reason_ref='reason:menu01:owner_' + state.lower())
        entry['entry_hash'] = c.sha({k:v for k,v in entry.items() if k != 'entry_hash'})
        c.validate('entry', entry); self.sources[revision]['entry'] = entry; self.status_state()

    def serve(self, channel, bootstrap, session):
        policy, recipient_policy = bootstrap['own_policy'], bootstrap['requester_policy']
        trusted_contexts = contexts(issuance_profile=self.issuance_profile)
        c.require(bootstrap['contexts'] == trusted_contexts, 'menu01_publisher_context_binding')
        budget = exchange.PublisherBudget(self.folder/'publisher_budget.json', trusted_contexts)
        self.build(1, policy)
        _line('READY', 'pizzeria', session)
        for _ in range(32):
            msg = channel.receive(); c.require(msg['kind'] == 'REQUEST', 'menu01_expected_request')
            req = c.verify(msg['value'], bootstrap['peer_keys'], 'REQUEST', c.sha(recipient_policy)); c.validate('request',req)
            c.require(req['requester'] == ROOT_B and req['publisher'] == ROOT_A and req['issued_at'] <= int(time.time()) < req['deadline'], 'menu01_request_identity_or_time')
            c.require(req['trust_profile_hash'] == c.sha(recipient_policy) and req['owner_transport_scope'] == recipient_policy['transport_scope'], 'menu01_request_policy')
            reserved = budget.reserve(req)
            if req['op'] == 'CLOSE':
                c.require(reserved, 'menu01_publisher_attempt_budget')
                channel.send('CLOSED', c.sign(self.cap,self.keys,'CLOSE',dict(request_ref=req['request_id'],session=session),c.sha(recipient_policy)))
                _line('SESSION_CLOSED','pizzeria',session);return
            revision = trusted_contexts[req['task_ref']]['source_revision']
            if req['op'] == 'DESCRIBE':
                c.require(reserved, 'menu01_publisher_attempt_budget')
                source = self.build(revision, policy)
                channel.send('POINTER',source['descriptor']);continue
            match = [s for s in self.sources.values() if s['descriptor']['value']['pointer_id'] == req['pointer_ref']]
            c.require(len(match) == 1, 'menu01_pointer_lookup')
            source = match[0]; body, pointer, manifest = source['body'], source['descriptor']['value'], source['manifest']
            manifest_hash = manifest['manifest_id'].split(':')[1]
            if req['op'] == 'STATUS':
                c.require(reserved and budget.matches_source(req,body['source_revision']), 'menu01_status_context')
                c.require(self.current_source(source), 'menu01_producer_source_changed')
                now = int(time.time())
                status = dict(version='g51.status.v01', entry=source['entry'], requested_pointer_hash=c.sha(pointer), requester=ROOT_B,
                    subject_request_ref=req['subject_request_ref'], request_revision=req['request_revision'], nonce=req['nonce'], checked_at=now, valid_until=now+60)
                c.validate('status',status);channel.send('STATUS',c.sign(self.cap,self.keys,'STATUS',status,manifest_hash));continue
            c.require(req['op'] == 'FETCH', 'menu01_fetch_operation')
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
        raise ValueError('menu01_finite_session_limit')


class Recipient:
    def __init__(self, folder, cap, keys, bootstrap, channel, session, callback, *, issuance_profile=pure.LEGACY_ISSUANCE):
        self.folder,self.cap,self.keys,self.bootstrap,self.channel,self.session,self.callback = folder,cap,keys,bootstrap,channel,session,callback
        pure.work_lifetime(issuance_profile)
        self.issuance_profile = issuance_profile
        self.policy = bootstrap['own_policy']; self.scenario = _read(folder/'scenario.json')
        c.shape(self.scenario,('quantity',))
        self.store = lifecycle.ImportStore(folder)
        self.current_path = folder/'current_source_revisions.json'
        if not self.current_path.exists():_state(self.current_path,{})
        self.controls = []

    def io(self, req):
        trusted_contexts = contexts(issuance_profile=self.issuance_profile)
        c.require(req['task_ref'] in trusted_contexts and req['use_class'] in trusted_contexts[req['task_ref']]['uses'], 'menu01_receiver_context')
        review = _review(ROOT_B,'retrieval',req,dict(pinned_endpoint=self.policy['endpoint'] == 'endpoint:gate5:A',
            admitted_use=req['use_class'] in self.policy['uses'], owner_transport=req['owner_transport_scope'] == self.policy['transport_scope']),
            window=(req['issued_at'],req['deadline']))
        c.require(review[2].decision == 'ACCEPT','menu01_retrieval_refused')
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
        c.require(prior is None or pointer['source_revision'] >= prior['revision'],'menu01_source_revision_rollback')
        if prior is not None and prior['revision'] == pointer['source_revision']:
            c.require(prior['body_sha256'] == pointer['body_sha256'],'menu01_source_revision_equivocation')
        state[key] = dict(revision=pointer['source_revision'],body_sha256=pointer['body_sha256'],pointer_ref=pointer['pointer_id'])
        _state(self.current_path,state)

    def describe(self,task):
        response = self.io(_request(self.policy,'DESCRIBE',task)); c.require(response['kind'] == 'POINTER','menu01_expected_pointer')
        descriptor = response['value']; pointer = self.current_pointer(descriptor)
        revision=contexts()[task]['source_revision']
        c.require(pointer['source_revision']==revision,'menu_discovery_task_revision')
        self.discovery.send('DISCOVER',dict(revision=revision))
        found = self.discovery.receive()
        c.require(found['kind'] == 'FOUND' and found['value']['descriptor'] == descriptor,
            'menu_discovery_delivery_join')
        review = _review(ROOT_B,'pointer_lookup',found['value'],
            dict(current_pointer=self.current_pointer(found['value']['descriptor']) == pointer,
                metadata_only=True, independent_discovery=True))
        c.require(review[2].decision == 'ACCEPT','menu_pointer_root_refused')
        _save(self.folder/('pointer_'+str(pointer['source_revision'])+'.json'),dict(
            descriptor=descriptor, discovery=found['value'],review=native.root_plain(review)))
        return found['value']['descriptor']

    def status(self,descriptor,task):
        pointer = self.current_pointer(descriptor)
        fetch = _request(self.policy,'FETCH',task,pointer)
        query = _request(self.policy,'STATUS',task,pointer,subject=fetch['request_id'],nonce=fetch['nonce'])
        response = self.io(query);c.require(response['kind'] == 'STATUS','menu01_expected_status')
        self.store.observe(response['value'],pointer,fetch,self.policy,int(time.time()))
        return fetch,response['value']

    def check(self,record):
        pointer = self.current_pointer(record['descriptor'])
        checked = c.check_bundle(record['bundle'],record['descriptor'],record['request'],record['status'],self.policy,int(time.time()),
            _read(self.store.path)['highwater'],self.store.conflicts(),profile=profile())
        c.require(c.sha(_read(self.folder/'scenario.json')) == c.sha(self.scenario),'menu01_recipient_source_changed')
        return dict(body_sha256=c.sha(checked['body']),source_revision=pointer['source_revision'],
            effective_end=min(checked['source_end'],record['request']['deadline'],
                record['status']['value']['valid_until'],current_owner_scope()['valid_until']),
            status_entry_hash=checked['status_entry']['entry_hash'],local_input_sha256=c.sha(self.scenario),policy_sha256=c.sha(self.policy))

    def consume(self,descriptor,task):
        request,status = self.status(descriptor,task)
        c.check_status(status,descriptor['value'],request,self.policy,int(time.time()),_read(self.store.path)['highwater'])
        response = self.io(request);c.require(response['kind'] == 'BUNDLE','menu01_expected_bundle')
        bundle = response['value']
        checked = c.check_bundle(bundle,descriptor,request,status,self.policy,int(time.time()),
            _read(self.store.path)['highwater'],self.store.conflicts(),profile=profile())
        budget = exchange.Budget(self.folder/'budgets'/(task+'.json'),task);budget.received_body(len(c.canonical(bundle['body'])))
        kind = self.store.import_body(checked,descriptor['value']);c.require(kind == 'NEW_SOURCE','menu01_new_source_required')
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
            local_task_scope=body['offer']['item'] == 'margherita'),
            window=(body['time_envelope']['valid_from'],min(checked['source_end'],request['deadline'],status['value']['valid_until'])))
        c.require(acceptance[2].decision == 'ACCEPT','menu01_local_import_refused')
        record['review'] = native.root_plain(acceptance);_save(target/'import.json',record)
        adaptation = dict(version='radik.menu01.current_menu_adaptation.v01',import_ref=candidate['import_id'],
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
        draft = dict(version='green.menu_draft.v01', customer_root=ROOT_B,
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
            c.require(type(exc.args[0]) is str and exc.args[0] == expected,'menu01_refusal_reason_mismatch')
        else:raise ValueError('menu01_expected_refusal_missing')
        review = _review(ROOT_B,'refusal_'+label,dict(reason=expected,control=label,clock=clock),dict(current_use_allowed=False))
        c.require(review[2].decision != 'ACCEPT','menu01_refusal_root_accepted')
        after = len(list(self.folder.glob('revision_*/native_work.json')));c.require(before == after,'menu01_refusal_dispatched_work')
        row = dict(label=label,reason=expected,clock=clock,work_before=before,work_after=after,root=native.root_plain(review))
        self.controls.append(row);_save(self.folder/'controls'/(label+'.json'),row)
        return row

    def run(self):
        private_path = Path(self.bootstrap['forbidden_peer_private_path'])
        try: private_path.read_bytes()
        except PermissionError:
            _save(self.folder/'peer_private_read_refused.json',dict(status='REFUSED_BEFORE_READ',bytes_read=0))
        else: raise ValueError('menu_private_boundary_missing')
        first = self.describe(TASKS['revision1'])
        record1, one = self.consume(first,TASKS['revision1'])
        newer = self.describe(TASKS['revision2'])
        record2, two = self.consume(newer,TASKS['revision2'])
        c.require(one['output']['amount_minor'] == 2400 and two['output']['amount_minor'] == 3000,
            'menu_price_revision_not_consumed')
        before = len(list((self.folder/'drafts').glob('*.json')))
        denied = _request(self.policy,'FETCH',TASKS['denied'],first['value'],use='AUDIT')
        response = self.io(denied);c.require(response['kind'] == 'BUNDLE','menu_denied_bundle')
        release = c.verify(response['value']['release'],self.policy['peer_keys'],'RELEASE',
            first['value']['artifact_manifest_ref'].split(':')[1])
        c.validate('release',release)
        expected = dict(state='REFUSED',request_ref=denied['request_id'],request_revision=denied['request_revision'],
            pointer_ref=first['value']['pointer_id'],manifest_ref=first['value']['artifact_manifest_ref'],
            body_hash=first['value']['body_sha256'],recipient=ROOT_B,use_class='AUDIT',
            nonce=denied['nonce'],deadline=denied['deadline'],version='g51.release.v01',
            release_review_ref=release['release_review_ref'])
        c.require(release == expected and response['value']['body'] is None
            and response['value']['manifest'] is None,'menu_denial_exact_binding')
        # This separate request has no Work or accepted draft. Both audience/use
        # and the old source's terminal state are genuine publisher predicates.
        after = len(list((self.folder/'drafts').glob('*.json')))
        c.require(before == after == 2,'menu_refusal_created_draft')
        refusal = dict(request=denied,response=response,accepted_drafts_for_request=0,
            draft_count_before=before,draft_count_after=after)
        _save(self.folder/'disclosure_refusal.json',refusal)
        changed = json.loads(c.canonical(newer));changed['value']=c.with_id('pointer',dict(changed['value'],body_sha256='0'*64))
        self.refuse('altered_signed_pointer','signed_content_binding',lambda:c.check_pointer(
            changed,self.policy,int(time.time()),profile=profile()))
        changed_bundle=json.loads(c.canonical(record2['bundle']))
        changed_bundle['body']['offer']['unit_price_minor'] += 1
        self.refuse('altered_offer_bytes','menu_body_values',lambda:c.check_bundle(changed_bundle,
            newer,record2['request'],record2['status'],self.policy,int(time.time()),
            _read(self.store.path)['highwater'],self.store.conflicts(),profile=profile()))
        # Exact persisted readback is historical evidence, never another order.
        replay=[]
        for draft in (one,two):
            opened=_read(self.folder/'drafts'/(draft['draft_id'].split(':')[1]+'.json'))
            c.require(opened == draft,'menu_draft_readback')
            raw=Path(draft['witness_ref']['path']).read_bytes();witness=json.loads(raw)
            c.require(len(raw)==draft['witness_ref']['size_bytes'] and hashlib.sha256(raw).hexdigest()==draft['witness_ref']['sha256'] and witness['actual_output']==draft['output'],
                'menu_draft_witness_readback')
            replay.append(draft['draft_id'])
        c.require(len(list((self.folder/'drafts').glob('*.json'))) == after,'menu_replay_effect')
        close=_request(self.policy,'CLOSE',TASKS['restart'])
        reply=self.io(close);c.require(reply['kind']=='CLOSED','menu_closed')
        c.require(c.verify(reply['value'],self.policy['peer_keys'],'CLOSE',c.sha(self.policy)) ==
            dict(request_ref=close['request_id'],session=1),'menu_close_binding')
        report=dict(status='PASS_MENU_EXCHANGE',process_id=os.getpid(),drafts=[one,two],
            refusal=refusal,controls=self.controls,replayed_draft_ids=replay,
            orders_submitted=0,payments=0,provider_calls=0,wire=self.channel.counters())
        _save(self.folder/'result.json',report)
        return report
