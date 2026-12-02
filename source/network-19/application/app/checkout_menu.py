"""Explicit extra metadata-only review context; unchanged offer/native consumer."""
from . import game_menu as base
from .game_menu import *
_save,_read,_state,_line,_request,_review=base._save,base._read,base._state,base._line,base._request,base._review
APPLICABILITY_STATUS='task:checkout:O2_status'


def contexts(*,issuance_profile=pure.LEGACY_ISSUANCE):
    value=base.contexts(issuance_profile=issuance_profile)
    value[APPLICABILITY_STATUS]=dict(requester=ROOT_B,object_id=OBJECT,source_revision=1,uses=['GAME_ORDER'],
        purpose='CHECKOUT_INDEPENDENT_INTENT_METADATA_ONLY',owner_epoch='green.private_checkout.v01')
    return value


class Producer(base.Producer):
    def serve(self, channel, bootstrap, session):
        policy, recipient_policy = bootstrap['own_policy'], bootstrap['requester_policy']
        trusted_contexts = contexts(issuance_profile=self.issuance_profile)
        c.require(bootstrap['contexts'] == trusted_contexts, 'game_menu02_publisher_context_binding')
        budget = exchange.PublisherBudget(self.folder/'publisher_budget.json', trusted_contexts)
        self.build(1, policy)
        _line('READY', 'pizzeria', session)
        for _ in range(32):
            msg = channel.receive(); c.require(msg['kind'] == 'REQUEST', 'game_menu02_expected_request')
            req = c.verify(msg['value'], bootstrap['peer_keys'], 'REQUEST', c.sha(recipient_policy)); c.validate('request',req)
            c.require(req['requester'] == ROOT_B and req['publisher'] == ROOT_A and req['issued_at'] <= int(time.time()) < req['deadline'], 'game_menu02_request_identity_or_time')
            c.require(req['trust_profile_hash'] == c.sha(recipient_policy) and req['owner_transport_scope'] == recipient_policy['transport_scope'], 'game_menu02_request_policy')
            if req['task_ref']==APPLICABILITY_STATUS:
                c.require(req['op']=='STATUS' and budget.read()['tasks'].get(APPLICABILITY_STATUS,{}).get('metadata',0)<1,
                    'checkout_one_metadata_only_review')
            reserved = budget.reserve(req)
            if req['op'] == 'CLOSE':
                c.require(reserved, 'game_menu02_publisher_attempt_budget')
                channel.send('CLOSED', c.sign(self.cap,self.keys,'CLOSE',dict(request_ref=req['request_id'],session=session),c.sha(recipient_policy)))
                _line('SESSION_CLOSED','pizzeria',session);return
            revision = trusted_contexts[req['task_ref']]['source_revision']
            if req['op'] == 'DESCRIBE':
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


class Recipient(base.Recipient):
    def io(self,req):
        if req['task_ref']!=APPLICABILITY_STATUS:return super().io(req)
        grant=current_owner_scope()
        c.require(grant['contexts']==contexts(issuance_profile=self.issuance_profile)
            and req['op']=='STATUS' and req['use_class']=='GAME_ORDER','checkout_admitted_metadata_context')
        c.validate('request',req)
        review=_review(ROOT_B,'retrieval',req,dict(pinned_endpoint=self.policy['endpoint']=='endpoint:gate5:A',
            admitted_use=req['use_class'] in self.policy['uses'],owner_transport=req['owner_transport_scope']==self.policy['transport_scope']),
            window=(req['issued_at'],req['deadline']))
        c.require(review[2].decision=='ACCEPT','game_menu02_retrieval_refused')
        _save(self.folder/'requests'/(c.sha(req)+'.json'),dict(request=req,review=native.root_plain(review)))
        budget=exchange.Budget(self.folder/'budgets'/(req['task_ref']+'.json'),req['task_ref'])
        c.require(budget.read()['metadata']==0,'checkout_one_metadata_only_review')
        budget.reserve(req)
        self.channel.send('REQUEST',c.sign(self.cap,self.keys,'REQUEST',req,c.sha(self.policy)))
        return self.channel.receive()
